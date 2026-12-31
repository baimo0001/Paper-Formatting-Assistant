"""Audit or format a Word manuscript using the default or a supplied set of rules."""

import argparse
import json
import re
from collections import Counter
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from baselines import STORY, process
from custom import apply_custom, load_profile
from layout import REF, blocks_for, format_body, heading_color_checks, table_gaps
from lxml import etree as E
from ooxml import DOC, M, Package, W, content
from pages import MARGINS, layout_pages, sections


def inspect_layout(pkg, blocks):
    body = pkg.get(DOC).find(W + "body")
    stats = {
        "roles": dict(Counter(r for _, r in blocks)),
        "page_setup": [],
        "table_gap_changes": table_gaps(blocks),
        **heading_color_checks(pkg, blocks),
    }
    for sec in sections(body):
        size, mar = sec.find(W + "pgSz"), sec.find(W + "pgMar")
        page = sec.find(W + "pgNumType")
        expected = {"w": 11906, "h": 16838}
        ok = all(
            x is not None and abs(int(x.get(W + k, "-99")) - v) <= 1
            for x, attrs in [(size, expected), (mar, MARGINS)]
            for k, v in attrs.items()
        )
        stats["page_setup"].append(
            {
                "a4_margins": ok,
                "page_format": page.get(W + "fmt", "decimal") if page is not None else None,
                "start": page.get(W + "start") if page is not None else None,
            }
        )
    stats["zh_abstract_chars"] = None
    stats["numbered_references"] = sum(1 for p, r in blocks if r == "ref" and REF.match(content(p)))
    stats["body_nonspace_chars"] = 0
    zh = False
    for p, r in blocks:
        if r == "zh":
            zh = True
            stats["zh_abstract_chars"] = 0
        elif r not in ("body", "blank") and zh:
            zh = False
        if r == "body":
            stats["zh_abstract_chars" if zh else "body_nonspace_chars"] += len(
                "".join(content(p).split())
            )
    return stats


def missing_targets(pkg):
    root = pkg.get(DOC)
    bookmarks = {b.get(W + "name") for b in root.iter(W + "bookmarkStart")}
    references = {}
    for i, p in enumerate(root.iter(W + "p"), 1):
        instructions = "".join(t.text or "" for t in p.iter(W + "instrText"))
        instructions += " " + " ".join(f.get(W + "instr", "") for f in p.iter(W + "fldSimple"))
        for target in re.findall(r'\b(?:REF|PAGEREF|NOTEREF)\s+"?([\w.-]+)', instructions, re.IGNORECASE):
            if target not in bookmarks:
                references.setdefault(target, []).append(f"{DOC}#p{i}")
    return references


def inventory(pkg):
    """These structures have no reason to change in the workflow."""
    counts = Counter()
    for name in pkg.names:
        if not STORY.fullmatch(name):
            continue
        root = pkg.get(name)
        for tag in (
            M + "oMath",
            W + "fldChar",
            W + "instrText",
            W + "drawing",
            W + "object",
            W + "footnoteReference",
            W + "hyperlink",
            W + "bookmarkStart",
            W + "bookmarkEnd",
            W + "commentRangeStart",
            W + "tbl",
        ):
            counts[(name, tag)] = sum(1 for _ in root.iter(tag))
    return counts


def run(args):
    source = args.source
    profile_path = getattr(args, "profile", None)
    if profile_path and (args.mode == "fix" or args.year is not None or args.body):
        raise ValueError("--profile 适用于 audit 和 format，不能和默认规范的 --year、--body 混用。")
    profile = load_profile(profile_path) if profile_path else None
    if source.suffix.lower() != ".docx":
        raise ValueError("仅处理 DOCX。请先将其他文件另存为 .docx。")
    if args.mode != "audit" and not args.out:
        raise ValueError("写入时请用 -o 指定新文件。")
    if args.out and (args.mode == "audit" or args.out.suffix.lower() != ".docx"):
        raise ValueError("仅 fix 和 format 可输出新的 .docx。")
    if args.year is not None and (args.mode != "format" or not 1900 <= args.year <= 2199):
        raise ValueError("--year 仅适用于 format，请指定四位毕业年份。")
    for f in (args.out, args.report):
        if f and (f.exists() or f.is_symlink() or not f.parent.is_dir()):
            raise ValueError(f"目标已存在或所在目录不可用，请换用新路径 {f}")
    if args.report and args.report.suffix.lower() != ".json":
        raise ValueError("检查报告请用 .json 扩展名。")
    pkg = Package(source)
    if pkg.signed and args.mode != "audit":
        raise ValueError("检测到数字签名。请使用未签名副本。")
    report = {"mode": args.mode, "warnings": []}
    report["profile"] = (
        {"name": profile["name"], "source": profile.get("source"), "type": "external"}
        if profile
        else {"type": "none" if args.mode == "fix" else "default"}
    )
    report["missing_bookmarks"] = missing_targets(pkg)
    if report["missing_bookmarks"]:
        report["warnings"].append(
            f"原稿存在 {len(report['missing_bookmarks'])} 个疑似失效的交叉引用目标，已保留原域。"
        )
    before_inv = inventory(pkg)
    report["before"] = process(pkg, args.mode != "audit", args.modifiers)
    if profile:
        report["layout"] = apply_custom(pkg, profile)
        report["warnings"].extend(report["layout"]["warnings"])
    elif args.mode != "fix":
        blocks = blocks_for(pkg, args.body)
        report["layout"] = inspect_layout(pkg, blocks)
        if report["layout"]["protected_headings"]:
            report["warnings"].append("标题或题注含受保护的域、链接等内容，请复核其显示颜色和编号。")
        if any(r == "tbl" and t.find(W + "tblPr/" + W + "tblpPr") is not None for t, r in blocks):
            report["warnings"].append("存在浮动表格，请按实际锚点和页面复核与正文的间距。")
    if args.mode == "format" and not profile:
        format_body(pkg, blocks, report)
        layout_pages(pkg, blocks, args.year, args.body, report)
    if args.out:
        data = pkg.save_bytes()
        new = Package(BytesIO(data))
        if before_inv != inventory_for_original(new, pkg.names):
            raise ValueError("公式、域或其他结构数量变化，已停止输出。")
        after = process(new, False, args.modifiers)
        if after["convertible_superscript"] + after["convertible_subscript"]:
            raise ValueError("复查仍有可直接转换的上下标，已停止输出。")
        report["after"] = after
        if profile:
            result = apply_custom(new, profile)
            report["result_layout"] = result
            if result["paragraph_changes"] or result["section_changes"]:
                raise ValueError("复查发现外部版式设置未稳定生效，请核对规则及文档结构。")
        elif args.mode == "format":
            report["result_layout"] = inspect_layout(new, blocks_for(new, args.body))
            if report["result_layout"]["heading_color_changes"]:
                raise ValueError("复查发现可编辑的标题或题注仍未明确设为黑色，请检查对应样式。")
            if report["result_layout"]["table_gap_changes"]:
                raise ValueError("复查发现表格与正文的间距未稳定生效，请核对表题、附注和分页。")
        with args.out.open("xb") as out:
            out.write(data)
    if args.report:
        with args.report.open("x", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    return report


def inventory_for_original(pkg, names):
    return Counter({key: n for key, n in inventory(pkg).items() if key[0] in names})


def main():
    p = argparse.ArgumentParser(description="Paper Formatting Assistant | Word 论文排版助手")
    p.add_argument("mode", choices=["audit", "fix", "format"], help="检查 / 只修上下标 / 修上下标并排版")
    p.add_argument("source", type=Path)
    p.add_argument("-o", "--out", type=Path, help="新 DOCX，不覆盖已有文件")
    p.add_argument("--report", type=Path, help="另存 JSON 明细，含部件、段序号和字符位置")
    p.add_argument("--profile", type=Path, help="本稿专用 JSON 规则，完全替代内置规范")
    p.add_argument("--year", type=int, help="仅用于已确认的天津大学本科稿件，重设学校页眉和分节页码")
    p.add_argument(
        "--body", action="store_true", help="从第一个段落开始排正文，仅用于没有封面、摘要、目录的片段"
    )
    p.add_argument("--modifiers", action="store_true", help="同时处理可能用于音标的上标修饰字母")
    args = p.parse_args()
    try:
        result = run(args)
    except (ValueError, TypeError, KeyError, OSError, BadZipFile, E.XMLSyntaxError) as e:
        p.error(str(e))
    a = result["before"]
    b = result.get("after", a)
    print(
        "可转换" if args.mode == "audit" else "已转换",
        f"下标 {a['convertible_subscript']} 字符，上标 {a['convertible_superscript']} 字符。",
    )
    print(
        f"直接设置的原生下标 {b['native_subscript']} 字符，上标 {b['native_superscript']} 字符。"
        f"保留待查 {b['protected']} 字符，疑似普通文本标记 {len(b['check_ascii'])} 段。"
    )
    for entry in b["positions"][:8]:
        print(*entry)
    if b["check_ascii"]:
        print("复核普通数字或源码标记", *b["check_ascii"][:10])
    if args.mode != "fix":
        print("排版依据", result["profile"].get("name", "内置默认规范（2025 修订版）"))
        print("识别结果", dict(result["layout"]["roles"]))
        if not args.profile:
            draft = result["layout"]
            print(
                "标题或题注设为黑色、表格间隔调整"
                + ("（待处理）" if args.mode == "audit" else "（已处理）"),
                len(draft["heading_color_changes"]),
                "段，",
                len(draft["table_gap_changes"]),
                "处。",
            )
        if args.profile:
            draft = result["layout"]
            print(
                "拟调整" if args.mode == "audit" else "已调整",
                len(draft["paragraph_changes"]),
                "段，",
                len(draft["section_changes"]),
                "节。",
            )
            if draft["manual_checks"]:
                print("另行核对", *draft["manual_checks"])
        if result.get("needs_review"):
            print("版式复核", result["needs_review"][:8])
    for msg in result["warnings"]:
        print(msg)
    if args.out:
        print("已另存", args.out)


if __name__ == "__main__":
    main()
