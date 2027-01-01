"""Review an exported PDF against its DOCX without opening any external destinations."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from layout import EQUATION_NUMBER
from ooxml import DOC, M, Package, W, content
from pages import sections


def numeric_links(page, numbers):
    """PDF annotation order need not match reading order. Use the text inside each link."""
    for annot in page.annots:
        data = annot.get("data") or {}
        action = data.get("A")
        if hasattr(action, "resolve"):
            action = action.resolve()
        dest = data.get("Dest") or (action.get("D") if isinstance(action, dict) else None)
        if not dest:
            continue
        text = "".join(
            c["text"]
            for c in page.chars
            if annot["x0"] <= (c["x0"] + c["x1"]) / 2 <= annot["x1"]
            and annot["top"] <= (c["top"] + c["bottom"]) / 2 <= annot["bottom"]
        ).strip()
        if not re.fullmatch(r"[0-9]{1,6}", text):
            continue
        target = numbers.get(getattr(dest[0], "objid", None)) if isinstance(dest, list) and dest else None
        yield {"page": page.page_number, "display": int(text), "target": target}


def limits(root):
    secs = sections(root.find(W + "body"))
    if len(secs) == 1:
        margins = secs[0].find(W + "pgMar")
        if margins is not None and all(margins.get(W + k) for k in ("top", "bottom", "left", "right")):
            return {k: abs(int(margins.get(W + k))) / 20 for k in ("top", "bottom", "left", "right")}
    return None


def scan(docx, pdf, before=None, expect=None):
    import pdfplumber

    root = Package(docx).get(DOC)
    labels = Counter()
    for link in root.iter(W + "hyperlink"):
        text = "".join(t.text or "" for t in link.iter(W + "t")).strip()
        if link.get(W + "anchor") and re.fullmatch(r"[0-9]{1,6}", text):
            labels[int(text)] += 1

    # Detect unrelated exports / broken text extraction before relying on the page count.
    def compact(s):
        return re.sub(r"\s+", "", s)

    def equation_label(s):
        return compact(s).translate(str.maketrans("（）−–", "()--"))

    equations = Counter(
        equation_label(content(p))
        for p in root.find(W + "body").findall(W + "p")
        if p.find(".//" + M + "oMath") is not None and EQUATION_NUMBER.fullmatch(content(p).strip())
    )
    samples = [
        compact(content(p))[:10]
        for p in root.find(W + "body").findall(W + "p")
        if len(compact(content(p))) >= 6
    ]
    margins = limits(root)
    issues = []
    links, text = [], []
    if before:
        with pdfplumber.open(before) as original:
            baseline = len(original.pages)
    else:
        baseline = None
    with pdfplumber.open(pdf) as rendered:
        count = len(rendered.pages)
        if not count:
            raise ValueError("PDF 没有页面。")
        if expect is not None and expect != count:
            issues.append({"kind": "page_count", "expected": expect, "actual": count})
        if baseline and abs(count - baseline) / baseline > 0.2:
            issues.append({"kind": "page_count_change", "before": baseline, "actual": count})
        numbers = {p.page_obj.pageid: p.page_number for p in rendered.pages}
        for p in rendered.pages:
            num = p.page_number
            if p.rotation:
                issues.append({"kind": "rotated_page", "page": num})
                continue
            links.extend(numeric_links(p, numbers))
            top = margins["top"] if margins else p.height * 0.07
            bottom = p.height - (margins["bottom"] if margins else p.height * 0.07)
            items = [
                c
                for c in p.chars + p.images
                if c.get("text", "x").strip() and top - 4 <= (c["top"] + c["bottom"]) / 2 <= bottom + 4
            ]
            text.append(compact("".join(c.get("text", "") for c in items)))
            if not items:
                issues.append({"kind": "empty_body", "page": num})
            elif num != count and max(c["bottom"] for c in items) < top + 0.4 * (bottom - top):
                issues.append({"kind": "sparse_page", "page": num})
            if margins and any(
                c["x0"] < margins["left"] - 4 or c["x1"] > p.width - margins["right"] + 4 for c in items
            ):
                issues.append({"kind": "outside_margins", "page": num})
            p.close()
    if samples:
        full = "".join(text)
        if sum(s in full for s in samples) < len(samples) * 0.4:
            issues.append({"kind": "check_source_or_fonts"})
    else:
        issues.append({"kind": "insufficient_text_to_match"})
    if equations:
        exported = equation_label("".join(text))
        for label, required in equations.items():
            if exported.count(label) < required:
                issues.append({"kind": "check_equation_label", "label": label})
    if not margins:
        issues.append({"kind": "check_section_margins_manually"})
    if labels:
        found = Counter(link["display"] for link in links)
        if labels != found:
            issues.append(
                {
                    "kind": "check_link_coverage",
                    "expected": sum(labels.values()),
                    "found": len(links),
                }
            )
        for link in links:
            if link["display"] != link["target"]:
                issues.append({"kind": "page_link", **link})
    return {
        "pages": count,
        "before": baseline,
        "numbered_equations": sum(equations.values()),
        "numeric_links": sum(labels.values()),
        "pdf_links": links,
        "issues": issues,
        "requires_visual_review": True,
    }


def main():
    parser = argparse.ArgumentParser(description="检查同一 DOCX 导出的 PDF，核对物理页码和版心")
    parser.add_argument("docx", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--before", type=Path, help="排版前同一渲染器导出的 PDF")
    parser.add_argument("--expect-pages", type=int, help="仅在明确需要固定页数时指定")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report and args.report.suffix.lower() != ".json":
        parser.error("报告请使用 .json 扩展名。")
    try:
        report = scan(args.docx, args.pdf, args.before, args.expect_pages)
        if args.report:
            with args.report.open("x", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
    except ImportError:
        parser.error("分页检查需要 pdfplumber，请先安装 requirements.txt 中的依赖。")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(
        "总页数",
        report["pages"],
        "数字链接",
        report["numeric_links"],
        "PDF 中检出",
        len(report["pdf_links"]),
        "待复核",
        len(report["issues"]),
    )
    for item in report["issues"][:8]:
        print(item)
    print("请逐页检查公式、跨页图表、字体和页码。分节重编号需核对实际印刷页码。")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
