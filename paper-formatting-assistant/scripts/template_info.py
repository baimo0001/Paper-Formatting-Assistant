"""Read a DOCX template. Return style evidence, without copying its content or assigning semantics."""

import argparse
import json
from collections import Counter
from pathlib import Path

from custom import MARGINS
from ooxml import DOC, STYLES, Package, W, para_runs, run_text, val
from pages import sections


def settings(ppr, rpr):
    result = {}
    if ppr is not None:
        align = val(ppr, "jc")
        if align in ("left", "center", "right", "both"):
            result["align"] = align
        for tag, key in [("keepNext", "keep_next"), ("pageBreakBefore", "page_break_before")]:
            x = ppr.find(W + tag)
            if x is not None:
                result[key] = x.get(W + "val", "1") not in ("0", "false", "off")
        sp = ppr.find(W + "spacing")
        if sp is not None:
            for k in ("before", "after"):
                if W + k in sp.attrib:
                    result[k + "_pt"] = int(sp.get(W + k)) / 20
            rule = sp.get(W + "lineRule", "auto")
            if W + "line" in sp.attrib and rule in ("auto", "exact"):
                k, unit = ("line_pt", 20) if rule == "exact" else ("line_multiple", 240)
                result[k] = round(int(sp.get(W + "line")) / unit, 5)
        ind = ppr.find(W + "ind")
        if ind is not None:
            for k in ("left", "right"):
                if W + k in ind.attrib:
                    result[k + "_pt"] = int(ind.get(W + k)) / 20
            for k, alias, factor in [
                ("hanging", "hanging_pt", 20),
                ("firstLineChars", "first_line_chars", 100),
                ("firstLine", "first_line_pt", 20),
            ]:
                if W + k in ind.attrib:
                    result[alias] = int(ind.get(W + k)) / factor
                    break
    if rpr is not None:
        f = rpr.find(W + "rFonts")
        if f is not None:
            for k, key in [("ascii", "latin"), ("eastAsia", "east_asia")]:
                if W + k in f.attrib and W + k + "Theme" not in f.attrib:
                    result[key] = f.get(W + k)
        if val(rpr, "sz").isdigit():
            result["size_pt"] = int(val(rpr, "sz")) / 2
        for tag, key in [("b", "bold"), ("i", "italic")]:
            if rpr.find(W + tag) is not None:
                result[key] = val(rpr, tag, "1") not in ("0", "false", "off")
        color = val(rpr, "color")
        if len(color) == 6:
            result["color"] = color
    return result


def inspect(pkg, include_text=False):
    doc = pkg.get(DOC)
    info = {"sections": {}, "styles": {}, "paragraphs": {}}
    for num, sec in enumerate(sections(doc.find(W + "body")), 1):
        page = {}
        for obj, attrs in [
            ("pgSz", {"w": "width", "h": "height"}),
            ("pgMar", {k: k for k in MARGINS}),
            ("cols", {"space": "gap"}),
        ]:
            node = sec.find(W + obj)
            if node is not None:
                for k, alias in attrs.items():
                    if W + k in node.attrib:
                        page[alias + "_mm"] = round(int(node.get(W + k)) * 25.4 / 1440, 3)
                if obj == "cols":
                    page["columns"] = int(node.get(W + "num", "1"))
        info["sections"][str(num)] = page
    defaults = {}
    if STYLES in pkg.names:
        styles = pkg.get(STYLES)
        for s in styles.findall(W + "style"):
            if s.get(W + "default") in ("true", "1", "on"):
                defaults[s.get(W + "type")] = s.get(W + "styleId")
        info["defaults"] = settings(
            styles.find(W + "docDefaults/" + W + "pPrDefault/" + W + "pPr"),
            styles.find(W + "docDefaults/" + W + "rPrDefault/" + W + "rPr"),
        )
    used = set()
    for i, p in enumerate(doc.iter(W + "p"), 1):
        sid = val(p, "pPr/pStyle", defaults.get("paragraph", ""))
        used.add(sid)
        entry = {"style_id": sid, "direct": settings(p.find(W + "pPr"), None)}
        # Keep alternate run formats visible; never turn the first bold word into a rule for the whole paragraph.
        types = Counter()
        runs = para_runs(p)
        for r in runs:
            if not run_text(r).strip():
                continue
            rs = val(r, "rPr/rStyle")
            used.add(rs)
            attrs = settings(None, r.find(W + "rPr"))
            types[(rs, tuple(attrs.items()))] += len(run_text(r))
        entry["runs"] = [
            {"style_id": rs, "direct": dict(attrs), "characters": n}
            for (rs, attrs), n in types.most_common(4)
        ]
        if include_text:
            entry["excerpt"] = "".join(run_text(r) for r in runs)[:64]
        info["paragraphs"][f"p{i}"] = entry
    if STYLES in pkg.names:
        by_id = {s.get(W + "styleId"): s for s in styles.findall(W + "style")}
        while used:
            sid = used.pop()
            if sid not in by_id or sid in info["styles"]:
                continue
            s = by_id[sid]
            parent = val(s, "basedOn")
            info["styles"][sid] = {
                "name": val(s, "name"),
                "based_on": parent,
                "direct": settings(s.find(W + "pPr"), s.find(W + "rPr")),
            }
            if parent:
                used.add(parent)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="读取 Word 模板的栏宽、边距、样式继承、段落与字符直接格式。"
    )
    parser.add_argument("template", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--excerpts", action="store_true", help="同时提取段首 64 字，仅供本地定位")
    args = parser.parse_args()
    data = inspect(Package(args.template), args.excerpts)
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(
        "已读模板",
        len(data["sections"]),
        "节，",
        len(data["paragraphs"]),
        "段，",
        len(data["styles"]),
        "种样式。",
    )
