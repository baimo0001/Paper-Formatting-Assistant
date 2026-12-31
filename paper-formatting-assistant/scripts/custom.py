"""Explicit per-manuscript rules. No inherited settings from the built-in school profile."""

import json
import math
import re
from collections import Counter

from baselines import CODE, field_runs, reason
from layout import TITLE, classify, latin_for
from ooxml import DOC, E, M, W, add, content, para_runs, prop, run_text, text_color, val
from pages import sections

MARGINS = ("left", "right", "top", "bottom", "header", "footer", "gutter")
PAGE = {k + "_mm" for k in MARGINS} | {"width_mm", "height_mm", "columns", "gap_mm"}
ALIGN = {"left": "left", "right": "right", "center": "center", "justify": "both", "both": "both"}
FONT = {"latin", "east_asia", "size_pt", "color", "bold", "italic"}
PARA = {
    "align",
    "before_pt",
    "after_pt",
    "first_line_chars",
    "first_line_pt",
    "hanging_pt",
    "left_pt",
    "right_pt",
    "line_pt",
    "line_multiple",
    "keep_next",
    "page_break_before",
    "clear_borders",
}
HEADING_ROLES = {
    "title",
    "subtitle",
    "abstract_heading",
    "reference_heading",
    "toc",
    "appendix",
    "thanks",
    "figure_caption",
    "table_caption",
    "caption",
    *(f"h{i}" for i in range(1, 10)),
}
ROLES = HEADING_ROLES | {
    "author",
    "affiliation",
    "abstract",
    "keywords",
    "body",
    "table",
    "reference",
    "toc1",
    "toc2",
    "toc3",
    "item",
    "equation",
    "note",
    "header",
    "footer",
    "skip",
}
PROTECTED = {W + "sdt", W + "txbxContent", W + "ins", W + "del", W + "moveFrom", W + "moveTo"}
ALIASES = {
    "zh": "abstract_heading",
    "en": "abstract_heading",
    "kw": "keywords",
    "key": "keywords",
    "fc": "figure_caption",
    "tc": "table_caption",
    "refs": "reference_heading",
    "eq": "equation",
    "blank": "skip",
    "picture": "skip",
}
TOP = {
    "name",
    "source",
    "page",
    "sections",
    "roles",
    "style_map",
    "paragraph_map",
    "manual_checks",
    "use_english_defaults",
    "use_black_headings",
}


def unique_pairs(pairs):
    result = {}
    for key, v in pairs:
        if key in result:
            raise ValueError(f"规则键重复 {key}")
        result[key] = v
    return result


def keys(d, allowed, where):
    if not isinstance(d, dict):
        raise TypeError(f"{where} 需要 JSON 对象。")
    bad = set(d) - allowed
    if bad:
        raise ValueError(f"{where} 未知项 {', '.join(sorted(bad))}。请修正规则，不会改套默认规范。")


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate_style(s, role):
    keys(s, FONT | PARA, role)
    if sum(k in s for k in ("first_line_chars", "first_line_pt", "hanging_pt")) > 1 or (
        "line_pt" in s and "line_multiple" in s
    ):
        raise ValueError(f"{role} 的缩进或行距存在互斥设置。")
    for k, v in s.items():
        if k in ("bold", "italic", "page_break_before", "keep_next", "clear_borders"):
            ok = type(v) is bool
        elif k in ("latin", "east_asia"):
            ok = isinstance(v, str) and bool(v.strip())
        elif k == "color":
            ok = isinstance(v, str) and bool(re.fullmatch(r"[0-9A-Fa-f]{6}", v))
        elif k == "align":
            ok = isinstance(v, str) and v in ALIGN
        else:
            ok = number(v) and 0 <= v <= 1584
            if ok and k == "size_pt":
                ok = 1 <= v <= 1638 and v * 2 == round(v * 2)
            if ok and k in ("line_pt", "line_multiple"):
                ok = v > 0
        if not ok:
            raise ValueError(f"{role}.{k} 值无效 {v!r}")


def load_profile(path):
    cfg = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)
    keys(cfg, TOP, "profile")
    if not isinstance(cfg.get("name"), str) or not cfg["name"].strip():
        raise ValueError("外部规则需要 name 标明来源。")
    if "source" in cfg and not isinstance(cfg["source"], str):
        raise ValueError("source 应是来源说明。")
    for key in ("use_english_defaults", "use_black_headings"):
        if type(cfg.get(key, True)) is not bool:
            raise ValueError(f"{key} 必须是布尔值。")
    if not isinstance(cfg.get("manual_checks", []), list) or any(
        not isinstance(c, str) for c in cfg.get("manual_checks", [])
    ):
        raise ValueError("manual_checks 应是字符串列表。")
    for k in ("page", "sections", "roles", "style_map", "paragraph_map"):
        if not isinstance(cfg.setdefault(k, {}), dict):
            raise TypeError(f"{k} 应是 JSON 对象。")
    if not any(cfg["roles"].values()) and not cfg["page"] and not any(cfg["sections"].values()):
        raise ValueError("未设置任何可执行的外部版式规则。仅需保留模板样式时请用 fix。")
    for i in cfg["sections"]:
        if not re.fullmatch(r"[1-9]\d*", i):
            raise ValueError("sections 使用从 1 开始的节号。")
    for page in [cfg["page"], *cfg["sections"].values()]:
        keys(page, PAGE, "page")
        if ("width_mm" in page) != ("height_mm" in page):
            raise ValueError("纸宽和纸高必须同时给出。")
        for key, v in page.items():
            if key == "columns":
                ok = type(v) is int and 1 <= v <= 45
            else:
                ok = number(v) and 0 <= v <= 558.8 and (key not in ("width_mm", "height_mm") or v > 0)
            if not ok:
                raise ValueError(f"无效页面设置 {key}={v!r}")
    for r, s in cfg["roles"].items():
        if not r.strip() or r == "skip":
            raise ValueError("不能为 skip 或空角色设置版式。")
        validate_style(s, r)
    for k in ["style_map", "paragraph_map"]:
        for name, r in cfg[k].items():
            if not isinstance(r, str) or (r not in ROLES and r not in cfg["roles"]):
                raise ValueError(f"{k} 目标角色未定义 {r}")
            if k == "paragraph_map" and not re.fullmatch(r"p[1-9]\d*", name):
                raise ValueError("paragraph_map 仅接受 p1、p2 等段落编号。")
    return cfg


def apply_page(sec, s):
    def tw(mm):
        return round(mm * 1440 / 25.4)

    if "width_mm" in s:
        w, h = tw(s["width_mm"]), tw(s["height_mm"])
        prop(sec, "pgSz", w=w, h=h, orient="landscape" if w > h else "portrait", code=None)
    margins = {k: tw(s[k + "_mm"]) for k in MARGINS if k + "_mm" in s}
    if margins:
        prop(sec, "pgMar", **margins)
    if "columns" in s or "gap_mm" in s:
        cols = prop(sec, "cols", equalWidth=1)
        for c in cols.findall(W + "col"):
            cols.remove(c)
        if "columns" in s:
            cols.set(W + "num", str(s["columns"]))
        if "gap_mm" in s:
            cols.set(W + "space", str(tw(s["gap_mm"])))
    size, mar = sec.find(W + "pgSz"), sec.find(W + "pgMar")
    if size is not None and mar is not None:
        for dim, left, right in [("w", "left", "right"), ("h", "top", "bottom")]:
            room = (
                int(size.get(W + dim, "0")) - int(mar.get(W + left, "0")) - int(mar.get(W + right, "0"))
            )
            if dim == "w" and (cols := sec.find(W + "cols")) is not None:
                room -= (int(cols.get(W + "num", "1")) - 1) * int(cols.get(W + "space", "0"))
            if size.get(W + dim) and room <= 0:
                raise ValueError("纸型、页边距或栏距不相容。")


def style_font(rp, s):
    if "latin" in s:
        prop(rp, "rFonts", ascii=s["latin"], hAnsi=s["latin"], asciiTheme=None, hAnsiTheme=None)
    if "east_asia" in s:
        prop(rp, "rFonts", eastAsia=s["east_asia"], eastAsiaTheme=None)
    if "size_pt" in s:
        for name in ("sz", "szCs"):
            prop(rp, name, val=round(s["size_pt"] * 2))
    if "color" in s:
        text_color(rp, s["color"].upper())
    for k, tag in [("bold", "b"), ("italic", "i")]:
        if k in s:
            prop(rp, tag, val=int(s[k]))


def style_para(pp, s):
    if s.get("clear_borders"):
        borders = prop(pp, "pBdr")
        for edge in list(borders):
            borders.remove(edge)
        for side in ("top", "left", "bottom", "right", "between", "bar"):
            add(borders, side, val="nil")
    if "align" in s:
        prop(pp, "jc", val=ALIGN[s["align"]])
    for k, tag in [("keep_next", "keepNext"), ("page_break_before", "pageBreakBefore")]:
        if k in s:
            prop(pp, tag, val=int(s[k]))
    for side in ("before", "after"):
        if side + "_pt" in s:
            prop(
                pp,
                "spacing",
                **{side: round(s[side + "_pt"] * 20), side + "Lines": None, side + "Autospacing": 0},
            )
    if "line_pt" in s or "line_multiple" in s:
        exact = "line_pt" in s
        line = round(s["line_pt"] * 20 if exact else s["line_multiple"] * 240)
        prop(pp, "spacing", line=line, lineRule="exact" if exact else "auto")
        prop(pp, "snapToGrid", val=0)
    for side, alt in [("left", "start"), ("right", "end")]:
        if side + "_pt" in s:
            prop(
                pp,
                "ind",
                **{
                    side: round(s[side + "_pt"] * 20),
                    side + "Chars": None,
                    alt: None,
                    alt + "Chars": None,
                },
            )
    if "first_line_chars" in s:
        chars = s["first_line_chars"]
        prop(
            pp,
            "ind",
            firstLineChars=round(chars * 100),
            firstLine=round(chars * s["size_pt"] * 20) if "size_pt" in s else None,
            hanging=None,
            hangingChars=None,
        )
    elif "first_line_pt" in s:
        prop(
            pp,
            "ind",
            firstLine=round(s["first_line_pt"] * 20),
            firstLineChars=None,
            hanging=None,
            hangingChars=None,
        )
    elif "hanging_pt" in s:
        prop(
            pp,
            "ind",
            hanging=round(s["hanging_pt"] * 20),
            hangingChars=None,
            firstLine=None,
            firstLineChars=None,
        )


def infer(p, pkg, state, part, key, cfg):
    sid = val(p, "pPr/pStyle")
    name = pkg.styles.get(sid, sid)
    if (
        CODE.search(name)
        or p.find(W + "pPr/" + W + "pPrChange") is not None
        or any(a.tag in PROTECTED for a in p.iterancestors())
    ):
        return "skip"
    if part == DOC and key in cfg["paragraph_map"]:
        return cfg["paragraph_map"][key]
    for label in (name, sid):
        if label in cfg["style_map"]:
            return cfg["style_map"][label]
    if part != DOC:
        return "header" if "/header" in part else "footer" if "/footer" in part else "note"
    if next(p.iterancestors(W + "tc"), None) is not None:
        return "table"
    s = content(p).strip()
    if not s and p.find(".//" + M + "oMath") is None:
        return "skip"
    if re.fullmatch(r"(?:references|bibliography|literature cited|参考文献)\s*[:：]?", s, re.IGNORECASE):
        return "reference_heading"
    if re.fullmatch(r"(?:abstract|摘\s*要)\s*[:：]?", s, re.IGNORECASE):
        return "abstract_heading"
    if re.match(r"^(?:abstract|摘\s*要)\s*[:：—]", s, re.IGNORECASE):
        return "abstract"
    if re.match(r"^(?:key\s*words|index terms|关键词)\s*[:：—]", s, re.IGNORECASE):
        return "keywords"
    if (
        re.match(r"^(?:fig(?:ure)?\.?|图)\s*(?:[A-Z]?\d+|[IVX]+)(?:[.:\s、\-]|$)", s, re.IGNORECASE)
        and len(s) < 180
    ):
        return "figure_caption"
    if (
        re.match(r"^(?:table|表)\s*(?:[A-Z]?\d+|[IVX]+)(?:[.:\s、\-]|$)", s, re.IGNORECASE)
        and len(s) < 180
    ):
        return "table_caption"
    special = {
        "title": "title",
        "标题": "title",
        "subtitle": "subtitle",
        "副标题": "subtitle",
        "author": "author",
        "作者": "author",
        "affiliation": "affiliation",
        "作者单位": "affiliation",
        "abstract": "abstract",
        "keywords": "keywords",
        "caption": "caption",
        "题注": "caption",
        "bibliography": "reference",
    }
    if name.lower() in special:
        return special[name.lower()]
    if TITLE.fullmatch(name):
        return "title"
    h = re.fullmatch(r"(?:heading|标题)\s*([1-9])", name, re.IGNORECASE)
    if h:
        return "h" + h[1]
    if re.fullmatch(
        r"(?:introduction|methods|materials and methods|results|discussion|conclusions?|"
        r"acknowledg(?:e)?ments|引言|绪论|研究方法|结论|结果与讨论)",
        s,
        re.IGNORECASE,
    ):
        return "h1"
    numbered = re.fullmatch(
        r"(\d{1,2}(?:\.\d{1,2}){0,5})[.、]?\s+([A-Z\u4e00-\u9fff][^。；！？!?]{0,72})", s
    )
    if (
        numbered
        and not s.endswith(".")
        and name.lower() not in ("list paragraph", "列表段落")
        and state != "reference"
    ):
        return "h" + str(numbered[1].count(".") + 1)
    role = classify(p, pkg.styles, "body")
    if role in ("body", "item") and state == "reference":
        return "reference"
    if role == "body" and state == "abstract":
        return "abstract"
    return ALIASES.get(role, role)


def apply_custom(pkg, cfg):
    """Work in memory, both for an audit preview and an actual write."""
    body = pkg.get(DOC).find(W + "body")
    report = {
        "roles": Counter(),
        "section_changes": [],
        "paragraph_changes": [],
        "locations": {},
        "english_defaults": {},
        "manual_checks": cfg.get("manual_checks", []),
        "warnings": [],
    }
    secs = sections(body)
    if not secs and (cfg["page"] or cfg["sections"]):
        secs = [add(body, "sectPr")]
    if any(int(i) > len(secs) for i in cfg["sections"]):
        raise ValueError("指定的节号超出文档范围，先在工作副本上建立所需分节。")
    for i, sec in enumerate(secs, 1):
        rules = cfg["page"] | cfg["sections"].get(str(i), {})
        if not rules:
            continue
        before = E.tostring(sec)
        apply_page(sec, rules)
        if before != E.tostring(sec):
            report["section_changes"].append(i)
    count = sum(1 for _ in body.iter(W + "p"))
    if any(int(k[1:]) > count for k in cfg["paragraph_map"]):
        raise ValueError("指定段落超出文档范围，请重新检查 pN 序号。")
    names = [DOC]
    for part, role in [
        ("header", "header"),
        ("footer", "footer"),
        ("footnotes", "note"),
        ("endnotes", "note"),
    ]:
        if role in cfg["roles"]:
            names.extend(
                sorted(n for n in pkg.names if n.startswith("word/" + part) and n.endswith(".xml"))
            )
    # Preserve legacy partial profiles where template defaults were disabled.
    black = cfg.get("use_black_headings", cfg.get("use_english_defaults", True))
    for name in names:
        root = pkg.get(name)
        fields = field_runs(root)
        state = "body"
        for i, p in enumerate(root.iter(W + "p"), 1):
            loc = f"{name}#p{i}"
            role = infer(p, pkg, state, name, "p" + str(i), cfg)
            if role == "reference_heading":
                state = "reference"
            elif role == "abstract_heading":
                state = "abstract"
            elif role in ("keywords", "appendix", "thanks", "title", "body") or re.fullmatch(
                "h[1-9]", role
            ):
                state = "body"
            report["roles"][role] += 1
            report["locations"][loc] = role
            style = cfg["roles"].get(role, {})
            if black and name == DOC and role in HEADING_ROLES:
                style = {"color": "000000", **style}
            # A supplied font always wins. Otherwise apply the user's two Latin font defaults
            # only where there is English prose in the manuscript, leaving protected parts intact.
            if (
                cfg.get("use_english_defaults", True)
                and name == DOC
                and role not in ("skip", "equation")
                and "latin" not in style
                and re.search(r"[A-Za-z]", content(p))
            ):
                style = {"latin": latin_for(role), **style}
                report["english_defaults"][loc] = style["latin"]
            if not style:
                continue
            before = E.tostring(p)
            if PARA.intersection(style):
                style_para(prop(p, "pPr"), style)
            if FONT.intersection(style):
                style_font(prop(prop(p, "pPr"), "rPr"), style)
                for r in para_runs(p):
                    if not run_text(r) or reason(r, fields, pkg.styles):
                        continue
                    fonts = r.find(W + "rPr/" + W + "rFonts")
                    if fonts is not None and re.search(
                        "symbol|ding[s]?|math", fonts.get(W + "ascii", ""), re.IGNORECASE
                    ):
                        continue
                    style_font(prop(r, "rPr"), style)
            if before != E.tostring(p):
                report["paragraph_changes"].append(loc)
    for role in cfg["roles"]:
        if not report["roles"][role]:
            report["warnings"].append(f"未匹配到指定角色 {role}，请核对原稿样式或段落映射。")
    return report
