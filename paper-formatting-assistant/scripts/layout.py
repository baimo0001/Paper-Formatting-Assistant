"""TJU undergraduate guide §§3.4, 4.4–4.9. Work on manuscript paragraphs, not the cover."""

import re
from collections import Counter
from copy import deepcopy

from baselines import CODE, SUP, field_runs, mark, reason
from ooxml import (
    DOC,
    STYLES,
    TEXT_FILL,
    E,
    M,
    W,
    add,
    content,
    para_runs,
    prop,
    run_text,
    set_attrs,
    split_run,
    text_color,
    text_node,
    val,
)

TNR, SONG, HEI = "Times New Roman", "宋体", "黑体"
CHAPTER = re.compile(r"^第[一二三四五六七八九十百零〇\d]+章")
LEVEL = re.compile(r"^(\d+\.\d+(?:\.\d+)?)(?=\s+\S)")
TITLE = re.compile(r"(?:title|subtitle|标题|副标题|题名|论文题目|论文标题|论文题名)", re.IGNORECASE)
HEADING = re.compile(r"(?:heading|标题)\s*([1-9])", re.IGNORECASE)
HEADING_NAME = re.compile(
    r"toc\s*heading|目录标题|[一二三四五六七八九]级标题|大标题|标题一（无序号）|英文无编号章标题",
    re.IGNORECASE,
)
CAPTION_NAME = re.compile(r"(?:table |figure )?caption|题注|表题|图题", re.IGNORECASE)
CAPTION_SUFFIX = re.compile(r"(?:caption|题注|表题|图题)\s*\d*$", re.IGNORECASE)
TABLE_NOTE = re.compile(
    r"^(?:(?:表注|注释?|说明|(?:数据|资料)?来源)\s*\d*\s*[:：]|(?:Notes?|Source)[.:]\s|[a-z][)）、.]\s*|[a-z]\s+[\u4e00-\u9fff])"
)
CAP_NUMBER = re.compile(r"^(图|表)\s*([A-Z]?\d+[-–－]\d+|[A-Z]-?\d+)")
CAP = re.compile(CAP_NUMBER.pattern + r"(?=\s|$)")
FIGURE_LABEL = re.compile(
    r"^(?:图|fig(?:ure)?\.?)\s*(?:[A-Z]?\d+|[IVX]+)(?=[.：:\s、\-–－]|$)", re.IGNORECASE
)
TABLE_LABEL = re.compile(r"^(?:表|table)\s*(?:[A-Z]?\d+|[IVX]+)(?=[.：:\s、\-–－]|$)", re.IGNORECASE)
EQUATION_NUMBER = re.compile(r"[（(]\s*(?:[A-Z]?\d+|[A-Z])(?:[-–.]\d+)*\s*[）)]")
KEY = re.compile(r"^(关键词\s*[:：]|key\s*words\s*[:：])", re.IGNORECASE)
REF = re.compile(r"^\s*\[\d+\]")
LABELS = {"摘要": "zh", "ABSTRACT": "en", "目录": "toc", "参考文献": "refs", "致谢": "thanks"}
LABEL_TEXT = {"zh": "摘　要", "en": "ABSTRACT", "toc": "目　录", "thanks": "致　谢", "appendix": "附　录"}
L1 = {"h1", "refs", "appendix", "thanks", "toc"}
FRONT = {"zh", "en", "toc"}
START = L1 | FRONT
HEADS = START | {"h2", "h3"}
OUTLINE = {"h1": 0, "h2": 1, "h3": 2, "refs": 0, "appendix": 0, "thanks": 0}
# point size, East Asian font, alignment, before and after in pt, first-line chars
RULES = {
    "body": (12, SONG, "both", 0, 0, 2),
    "english": (12, TNR, "both", 0, 0, 2),
    "h1": (16, HEI, "center", 33, 33, 0),
    "h2": (14, HEI, "left", 21, 21, 0),
    "h3": (14, HEI, "left", 14, 14, 0),
    "zh": (22, SONG, "center", 0, 0, 0),
    "en": (22, TNR, "center", 0, 0, 0),
    "kw": (12, SONG, "left", 20, 0, 0),
    "key": (12, TNR, "left", 20, 0, 0),
    "table": (10.5, SONG, None, 0, 0, 0),
    "tc": (10.5, SONG, "center", 0, 0, 0),
    "table_note": (10.5, SONG, "left", 0, 0, 0),
    "fc": (10.5, SONG, "center", 0, 20, 0),
    "note": (10.5, SONG, "both", 0, 0, 2),
    "ref": (12, SONG, "both", 0, 0, 2),
    "item": (12, SONG, None, 0, 0, None),
    "tocentry": (12, SONG, "left", 0, 0, 0),
    "picture": (12, SONG, "center", 20, 0, 0),
    "eq": (12, SONG, "left", 0, 0, 0),
}
for key in L1:
    RULES[key] = RULES["h1"]


def classify(p, styles, section):
    s = content(p).strip()
    name = styles.get(val(p, "pPr/pStyle"), val(p, "pPr/pStyle"))
    if CODE.search(name) or p.find(W + "pPr/" + W + "pPrChange") is not None:
        return "skip"
    if TITLE.fullmatch(name):
        return "skip"
    toc = re.fullmatch(r"(?:toc|目录)\s*([1-3])", name, re.IGNORECASE)
    if toc:
        return "toc" + toc[1]
    if not s:
        if p.find(".//" + M + "oMath") is not None:
            return "eq"
        if any(p.find(".//" + W + x) is not None for x in ("drawing", "pict", "object")):
            return "picture"
        return "blank"
    compact = re.sub(r"\s", "", s).upper()
    if compact in LABELS:
        return LABELS[compact]
    if re.fullmatch(r"附\s*录(?:\s*[A-Z](?:\s+.{1,60})?)?", s):
        return "appendix"
    match = HEADING.fullmatch(name)
    if match:
        return "h" + match[1] if int(match[1]) <= 3 else "skip"
    if name in ("一级标题", "二级标题", "三级标题"):
        return "h" + str("一二三".index(name[0]) + 1)
    level = val(p, "pPr/outlineLvl")
    if level in ("0", "1", "2"):
        return "h" + str(int(level) + 1)
    if len(s) <= 80 and not re.search(r"[。！？；，：,!?;]|\t", s) and p.find(".//" + W + "tab") is None:
        if CHAPTER.match(s) and not re.match(r"^第\S+?章(?:中|所|的|将|介绍了|讨论了|给出)", s):
            return "h1"
        num = LEVEL.match(s)
        if num and re.match(r"[\u4e00-\u9fff]|[A-Z][a-zA-Z]", s[num.end() :].lstrip()):
            return "h" + str(num[1].count(".") + 1)
    if KEY.match(s):
        return "kw" if s.startswith("关键词") else "key"
    if CAPTION_SUFFIX.search(name):
        if FIGURE_LABEL.match(s):
            return "fc"
        if TABLE_LABEL.match(s):
            return "tc"
    if CAP.match(s) and len(s) < 100 and not s.endswith(("。", "；", "！", "？")):
        return "tc" if s.startswith("表") else "fc"
    if section == "toc":
        return "skip"
    if section == "refs":
        return "ref"
    if p.find(".//" + M + "oMath") is not None and EQUATION_NUMBER.fullmatch(s):
        return "eq"
    if p.find(W + "pPr/" + W + "numPr") is not None or re.match(r"(list|列表)", name, re.IGNORECASE):
        return "item"
    if re.match(r"题名|副标题|quote|引文|题注|caption|署名|bibliography", name, re.IGNORECASE):
        return "skip"
    return "english" if section == "en" else "body"


def table_caption(p, role, styles):
    """Recognize a Word caption or a short table label immediately above a table."""
    if role not in ("body", "english", "skip") or p.find(W + "pPr/" + W + "pPrChange") is not None:
        return False
    name = styles.get(val(p, "pPr/pStyle"), "")
    if CAPTION_NAME.fullmatch(name):
        return True
    s = content(p).strip()
    return (
        role != "skip"
        and len(s) < 100
        and (not s.endswith(("。", "！", "？", "；", ".")) or CAP.match(s))
        and re.match(
            r"^(?:表\s*[A-Z]?\d+|Table\s+(?:\d+|[IVX]+))(?=[\s.：:\-－–]|$)",
            s,
            re.IGNORECASE,
        )
    )


def table_note(p, styles):
    name = styles.get(val(p, "pPr/pStyle"), "")
    s = content(p).strip()
    if TABLE_NOTE.match(s) or re.fullmatch("Table Note|表注", name, re.IGNORECASE):
        return True
    first = next((r for r in para_runs(p) if run_text(r).strip()), None)
    return (
        first is not None
        and re.fullmatch("[a-z]", run_text(first).strip())
        and val(first, "rPr/vertAlign") == SUP
    )


def unpaged_intro(body, styles):
    """An index table with prose can precede the first chapter. Keep ambiguous covers intact."""
    prose = exhibit = False
    prev = None
    for node in body:
        if node.tag == W + "tbl":
            exhibit |= prev == "tc"
            prev = "tbl"
            continue
        if node.tag != W + "p":
            continue
        kind = classify(node, styles, "front")
        if kind in START:
            return kind == "h1" and prose and exhibit
        s = content(node).strip()
        if (
            re.search(
                r"封面|扉页|独创性声明|学位论文|毕业设计|毕业论文|指导教师|学号|学院[：:]|学生姓名",
                s,
            )
            or re.search(r"cover|封面", styles.get(val(node, "pPr/pStyle"), ""), re.IGNORECASE)
            or node.find(W + "pPr/" + W + "sectPr") is not None
            or node.find(".//" + W + "br[@" + W + 'type="page"]') is not None
        ):
            return False
        if (
            kind == "body"
            and TABLE_LABEL.match(s)
            and len(s) < 100
            and not s.endswith(("。", "！", "？", "."))
        ):
            kind = "tc"
        elif kind == "body" and s and not CAP_NUMBER.match(s):
            prose = True
        if prev == "picture" and kind == "fc":
            exhibit = True
        prev = kind
    return prose and exhibit


def blocks_for(pkg, body_only=False, *, detect_intro=True):
    body = pkg.get(DOC).find(W + "body")
    blocks = []
    state = "body" if body_only or (detect_intro and unpaged_intro(body, pkg.styles)) else "front"
    for x in body:
        if x.tag == W + "p":
            role = classify(x, pkg.styles, state)
            if role in START:
                state = role
            if state == "front":
                role = "cover"
        elif x.tag == W + "tbl":
            role = "tbl" if state != "front" else "cover"
        else:
            continue
        if blocks and blocks[-1][0].getnext() == x:
            prev, kind = blocks[-1]
            # Punctuation alone cannot distinguish a complete caption from a prose reference.
            if kind == "picture" and role in ("body", "english"):
                label = content(x).strip()
                if (
                    FIGURE_LABEL.match(label)
                    and len(label) < 160
                    and (CAP.match(label) or not label.endswith(("。", "！", "？", ".")))
                ):
                    role = "fc"
            if role == "tbl" and table_caption(prev, kind, pkg.styles):
                blocks[-1] = (prev, "tc")
            if kind in ("tbl", "table_note") and role in ("body", "english") and table_note(x, pkg.styles):
                role = "table_note"
        blocks.append((x, role))
    return blocks


def latin_for(role):
    """User's English font defaults. The ABSTRACT heading has its own explicit rule."""
    if role in {
        "title",
        "subtitle",
        "reference_heading",
        "refs",
        "appendix",
        "thanks",
        "toc",
    } or re.fullmatch("h[1-9]", role):
        return HEI
    return TNR


def heading_name(name):
    return TITLE.fullmatch(name) or HEADING.fullmatch(name) or HEADING_NAME.fullmatch(name)


def black_borders(pp):
    """Keep the shape and weight of any title rules but remove accent colors."""
    for edge in pp.findall(W + "pBdr/*"):
        if edge.get(W + "color") or edge.get(W + "themeColor"):
            set_attrs(edge, color="000000", themeColor=None, themeTint=None, themeShade=None)


def black_heading_styles(pkg):
    """Keep headings black when editing, including Word's linked character styles."""
    ids = {sid for sid, name in pkg.styles.items() if heading_name(name) or CAPTION_NAME.fullmatch(name)}
    for part in (STYLES, "word/stylesWithEffects.xml"):
        if part not in pkg.names:
            continue
        for style in pkg.get(part).findall(W + "style"):
            sid = style.get(W + "styleId")
            linked = style.get(W + "type") == "character" and val(style, "link") in ids
            if sid in ids or linked:
                text_color(prop(style, "rPr"))
                if (pp := style.find(W + "pPr")) is not None:
                    black_borders(pp)
    if "word/numbering.xml" in pkg.names:
        for level in pkg.get("word/numbering.xml").iter(W + "lvl"):
            rp = level.find(W + "rPr")
            if val(level, "pStyle") in ids and rp is not None:
                color = rp.find(W + "color")
                if color is not None and (
                    val(rp, "color") not in ("auto", "000000") or color.get(W + "themeColor")
                ):
                    text_color(rp)


def named_title_style(p, pkg):
    if p.tag != W + "p" or p.find(W + "pPr/" + W + "pPrChange") is not None:
        return None
    sid = val(p, "pPr/pStyle")
    style = pkg.styles.get(sid, sid)
    return style if heading_name(style) or CAPTION_NAME.fullmatch(style) else None


def heading_color_checks(pkg, blocks):
    """Report missing explicit black or protected heading text without editing it."""
    root = pkg.get(DOC)
    fields = field_runs(root)
    loc = {p: f"{DOC}#p{i}" for i, p in enumerate(root.iter(W + "p"), 1)}
    changes, protected = [], []
    for p, role in blocks:
        if role not in HEADS | {"tc", "fc"} and not (
            role in ("cover", "skip") and named_title_style(p, pkg)
        ):
            continue
        checks = [p.find(W + "pPr/" + W + "rPr")]
        for r in para_runs(p):
            if not run_text(r):
                continue
            if reason(r, fields, pkg.styles):
                if loc[p] not in protected:
                    protected.append(loc[p])
            else:
                checks.append(r.find(W + "rPr"))
        for rp in checks:
            if (
                rp is None
                or rp.find(TEXT_FILL) is not None
                or val(rp, "color") != "000000"
                or any(
                    W + k in rp.find(W + "color").attrib
                    for k in ("themeColor", "themeTint", "themeShade")
                )
            ):
                changes.append(loc[p])
                break
    return {"heading_color_changes": changes, "protected_headings": protected}


def named_title(p, pkg, fields):
    """Preserve cover layout and higher heading levels, including Chinese-only titles."""
    style = named_title_style(p, pkg)
    if not style:
        return False
    pp = prop(p, "pPr")
    black_borders(pp)
    latin = TNR if CAPTION_NAME.fullmatch(style) else HEI
    has_latin = re.search("[A-Za-z0-9]", content(p))

    def apply(rp):
        text_color(rp)
        prop(rp, "rFonts", eastAsia=SONG if latin == TNR else HEI, eastAsiaTheme=None)
        if has_latin:
            prop(rp, "rFonts", ascii=latin, hAnsi=latin, asciiTheme=None, hAnsiTheme=None)

    apply(prop(pp, "rPr"))
    for r in para_runs(p):
        if run_text(r) and not reason(r, fields, pkg.styles):
            apply(prop(r, "rPr"))
    return True


def font(rp, size, east, latin=TNR, bold=None):
    prop(
        rp,
        "rFonts",
        ascii=latin,
        hAnsi=latin,
        eastAsia=east,
        cs=latin,
        asciiTheme=None,
        hAnsiTheme=None,
        eastAsiaTheme=None,
        cstheme=None,
        csTheme=None,
    )
    text_color(rp)
    prop(rp, "sz", val=int(size * 2))
    prop(rp, "szCs", val=int(size * 2))
    prop(rp, "spacing", val=0)
    prop(rp, "w", val=100)
    if bold is not None:
        prop(rp, "b", val=int(bold))
        prop(rp, "bCs", val=int(bold))


def paragraph(pp, role, blank_before=False, single=False, blank_after=False):
    kind = "tocentry" if role in ("toc1", "toc2", "toc3") else role
    size, east, align, before, after, indent = RULES[kind]
    if blank_before and role in ("kw", "key", "picture"):
        before = 0
    if blank_after and role == "fc":
        after = 0
    if role in HEADS or role in ("tc", "picture"):
        prop(pp, "keepNext", val=1)
    if role in HEADS or role in ("tc", "fc"):
        black_borders(pp)
    if role in HEADS:
        prop(pp, "keepLines", val=1)
    if role in OUTLINE:
        prop(pp, "outlineLvl", val=OUTLINE[role])
    elif role in FRONT:
        prop(pp, "outlineLvl", val=9)
    prop(pp, "snapToGrid", val=0)
    if align:
        prop(pp, "jc", val=align)
    prop(pp, "contextualSpacing", val=0)
    if indent is not None:
        left = (int(role[-1]) - 1) * 2 if kind == "tocentry" else 0
        prop(
            pp,
            "ind",
            firstLineChars=indent * 100,
            firstLine=int(indent * size * 20),
            hanging=None,
            hangingChars=None,
            leftChars=left * 100,
            left=left * 480,
            right=0,
            rightChars=0,
            start=None,
            end=None,
            startChars=None,
            endChars=None,
        )
    if kind == "tocentry":
        tabs = prop(pp, "tabs")
        for el in list(tabs):
            tabs.remove(el)
        add(tabs, "tab", val="right", leader="dot", pos=8311)
    if role in HEADS or role in ("eq", "picture"):
        single = True
    prop(
        pp,
        "spacing",
        before=before * 20,
        after=after * 20,
        beforeLines=None,
        afterLines=None,
        beforeAutospacing=0,
        afterAutospacing=0,
        line=240 if single else 400,
        lineRule="auto" if single else "exact",
    )
    font(prop(pp, "rPr"), size, east, latin_for(role))


def adjust_label(p, role, fields, styles):
    # Change only spacing/case of known labels, never flatten fields or bookmarks.
    runs = para_runs(p)
    if not runs or any(reason(r, fields, styles) for r in runs):
        return
    s = content(p)
    if s != s.strip() or any(
        p.find(".//" + W + t) is not None for t in ("tab", "br", "drawing", "object")
    ):
        return
    start = end = 0
    if role in LABEL_TEXT and (role != "appendix" or re.sub(r"\s", "", s) == "附录"):
        end = len(s)
        new = LABEL_TEXT[role]
    elif role in ("key", "kw") and KEY.match(s):
        end = KEY.match(s).end()
        new = "KEY WORDS:" if role == "key" else "关键词："
    elif role == "appendix" and (m := re.match(r"附\s*录", s)):
        end = m.end()
        new = "附　录"
    else:
        pat = {"h1": CHAPTER, "h2": LEVEL, "h3": LEVEL, "fc": CAP_NUMBER, "tc": CAP_NUMBER}.get(role)
        if not pat or not (m := pat.match(s)):
            return
        start = m.end()
        end = start + len(s[start:]) - len(s[start:].lstrip())
        if end == len(s) or s[start:end] in ("　", "  "):
            return
        new = "　"
    if s[start:end] == new:
        return
    # Range edit over separate text nodes; unrelated runs retain their properties.
    offset = 0
    placed = False
    for r in runs:
        for t in r.findall(W + "t"):
            old = t.text or ""
            finish = offset + len(old)
            if not placed and offset <= start <= finish:
                text_node(t, old[: start - offset] + new + old[max(0, end - offset) :])
                placed = True
            elif offset < end and finish > start:
                text_node(t, old[max(0, end - offset) :])
            offset = finish


def prefix_style(p, role, fields, styles):
    s = content(p)
    m = (REF if role == "ref" else KEY).match(s)
    if not m:
        return
    limit = m.end()
    for r in para_runs(p):
        if limit <= 0:
            break
        length = len(run_text(r))
        if length and not reason(r, fields, styles):

            def pick(value, offset, limit=limit):
                n = max(0, min(limit - offset, len(value)))
                if n:
                    yield value[:n], True
                if n < len(value):
                    yield value[n:], None

            def style(out, kind):
                if role == "ref":
                    font(prop(out, "rPr"), 12, SONG, SONG)
                else:
                    font(prop(out, "rPr"), 14, SONG if role == "kw" else TNR, bold=True)

            split_run(r, pick, style)
        limit -= length


def style_p(p, role, pkg, fields, before="", after=""):
    if role in HEADS | {"kw", "key", "fc", "tc"}:
        adjust_label(p, role, fields, pkg.styles)
    pp = prop(p, "pPr")
    math = p.find(".//" + M + "oMath") is not None
    image = any(p.find(".//" + W + t) is not None for t in ("drawing", "object", "pict"))
    paragraph(pp, role, before == "blank", math or image, after == "blank")
    kind = "tocentry" if role in ("toc1", "toc2", "toc3") else role
    size, east, *_ = RULES[kind]
    for r in para_runs(p):
        if reason(r, fields, pkg.styles):
            continue
        if r.find(W + "footnoteReference") is not None or r.find(W + "footnoteRef") is not None:
            font(prop(r, "rPr"), 10.5, TNR)
            mark(r, SUP)
            continue
        if not run_text(r):
            continue
        rp = prop(r, "rPr")
        fonts = rp.find(W + "rFonts")
        if val(rp, "rStyle").lower().startswith(("symbol", "公式")) or (
            fonts is not None
            and re.search("symbol|ding[s]?|math", fonts.get(W + "ascii", ""), re.IGNORECASE)
        ):
            if role in HEADS or role in ("tc", "fc"):
                text_color(rp)
            continue
        bold = True if role in ("zh", "en") else (False if role in ("kw", "key") else None)
        if role in ("tc", "fc") and CAPTION_NAME.fullmatch(pkg.styles.get(val(p, "pPr/pStyle"), "")):
            bold = False
        font(rp, size, east, latin_for(role), bold)
    if role in ("kw", "key", "ref"):
        prefix_style(p, role, fields, pkg.styles)


def plain_table(table):
    """Style only a captioned, rectangular data table with no template styling."""
    rows = table.findall(W + "tr")
    if len(rows) < 2 or len(rows[0].findall(W + "tc")) < 2:
        return False
    skip = (
        "tblStyle",
        "tblBorders",
        "tcBorders",
        "gridSpan",
        "vMerge",
        "hMerge",
        "shd",
        "drawing",
        "pict",
        "tbl",
        "sdt",
        "ins",
        "del",
        "trPrChange",
        "tcPrChange",
    )
    if any(table.find(".//" + W + t) is not None for t in skip):
        return False
    if len({len(r.findall(W + "tc")) for r in rows}) != 1:
        return False
    for i, row in enumerate(rows):
        for cell in row.findall(W + "tc"):
            tc = prop(cell, "tcPr")
            borders = add(tc, "tcBorders")
            for side, width in [
                ("top", 12 if i == 0 else 0),
                ("left", 0),
                ("bottom", 12 if i == len(rows) - 1 else (6 if i == 0 else 0)),
                ("right", 0),
            ]:
                if width:
                    add(borders, side, val="single", sz=width, color="000000")
                else:
                    add(borders, side, val="nil")
    return True


def plain_blank(p):
    """Do not edit breaks, fields, bookmarks, controls or empty list items."""
    return (
        all(c.tag in (W + "pPr", W + "r") for c in p)
        and all(c.tag in (W + "rPr", W + "t") for r in p.findall(W + "r") for c in r)
        and all(
            p.find(W + "pPr/" + W + t) is None
            for t in ("sectPr", "pPrChange", "pageBreakBefore", "numPr")
        )
        and p.find(".//" + W + "rPrChange") is None
    )


def table_edges(blocks):
    """Yield prose adjacent to a top-level table, including its caption and notes."""
    table_no = 0
    for i, (table, role) in enumerate(blocks):
        if role != "tbl":
            continue
        table_no += 1
        if table.find(W + "tblPr/" + W + "tblpPr") is not None:
            continue
        for step, inside in [(-1, "tc"), (1, "table_note")]:
            j = i + step
            while 0 <= j < len(blocks) and blocks[j][1] == inside:
                j += step
            blanks = []
            while 0 <= j < len(blocks) and blocks[j][1] == "blank" and plain_blank(blocks[j][0]):
                blanks.append(blocks[j][0])
                j += step
            if not (0 <= j < len(blocks) and blocks[j][1] in ("body", "english", "item")):
                continue
            lo, hi = sorted((i, j))
            if any(blocks[k][0].getnext() != blocks[k + 1][0] for k in range(lo, hi)):
                continue
            p = blocks[j][0]
            if step < 0 and p.find(W + "pPr/" + W + "sectPr") is not None:
                continue
            if (
                step > 0
                and (br := p.find(W + "pPr/" + W + "pageBreakBefore")) is not None
                and br.get(W + "val", "1") not in ("0", "off", "false")
            ):
                continue
            yield table_no, "before" if step < 0 else "after", p, blanks


def table_gaps(blocks, *, apply=False):
    """One real 20 pt line. The surrounding prose retains zero paragraph spacing."""
    changes = []
    for number, side, prose, blanks in table_edges(blocks):
        gap = blanks[0] if blanks else E.Element(W + "p")
        if not apply and blanks:
            gap = deepcopy(gap)
        original = E.tostring(gap)
        pp = prop(gap, "pPr")
        prop(pp, "snapToGrid", val=0)
        prop(pp, "keepNext", val=int(side == "before"))
        prop(
            pp,
            "spacing",
            before=0,
            after=0,
            beforeLines=None,
            afterLines=None,
            beforeAutospacing=0,
            afterAutospacing=0,
            line=400,
            lineRule="exact",
        )
        if len(blanks) == 1 and original == E.tostring(gap):
            continue
        changes.append({"table": number, "side": side, "existing_lines": len(blanks)})
        if apply:
            if not blanks:
                insert = prose.addnext if side == "before" else prose.addprevious
                insert(gap)
            for extra in blanks[1:]:
                extra.getparent().remove(extra)
    return changes


def figure_gaps(blocks, *, apply=False):
    """Measure the outer edges only. Preserve captions next to their pictures."""
    changes = []
    for i, (p, kind) in enumerate(blocks):
        if kind not in ("picture", "fc"):
            continue
        step = -1 if kind == "picture" else 1
        j = i + step
        if j < 0 or j >= len(blocks):
            continue
        adjacent, role = blocks[j]
        if role not in ("body", "english", "item"):
            continue
        if (adjacent.getnext() if step < 0 else p.getnext()) != (p if step < 0 else adjacent):
            continue
        side = "before" if step < 0 else "after"
        spacing = p.find(W + "pPr/" + W + "spacing")
        if spacing is not None and spacing.get(W + side) == "400":
            continue
        changes.append({"block": i + 1, "side": side})
        if apply:
            prop(
                prop(p, "pPr"),
                "spacing",
                **{side: 400, side + "Lines": None, side + "Autospacing": 0},
            )
    return changes


def compact_spacing(node, role):
    """Recover space for the required gaps without reducing type or line height."""
    if role == "tbl":
        for edge in ("top", "bottom"):
            pad = node.find(W + "tblPr/" + W + "tblCellMar/" + W + edge)
            if pad is not None and pad.get(W + "type") == "dxa" and int(pad.get(W + "w", "0")) > 35:
                set_attrs(pad, w=35)
        return
    caps = {
        "body": (40, 0),
        "english": (40, 0),
        "eq": (40, 60),
        "h2": (140, 60),
        "h3": (120, 60),
    }
    if role in caps:
        spacing = node.find(W + "pPr/" + W + "spacing")
        if spacing is not None:
            for key, cap in zip(("before", "after"), caps[role]):
                if int(spacing.get(W + key, "0")) > cap:
                    spacing.set(W + key, str(cap))


def format_handout(pkg, blocks):
    """Keep the existing paper size, font sizes, line heights, headings and page starts."""
    fields = field_runs(pkg.get(DOC))
    black_heading_styles(pkg)
    for block, role in blocks:
        if role == "skip":
            named_title(block, pkg, fields)
            continue
        compact_spacing(block, role)
        if role in ("eq", "blank", "picture", "cover"):
            continue
        kind = "table" if role == "tbl" else role
        heading = kind in HEADS or kind in ("tc", "fc")
        east = RULES.get(kind, RULES["body"])[1]
        for p in block.iter(W + "p") if role == "tbl" else [block]:
            if role == "tbl" and (
                classify(p, pkg.styles, "body") == "skip"
                or any(
                    a.tag
                    in (W + "sdt", W + "txbxContent", W + "ins", W + "del", W + "moveFrom", W + "moveTo")
                    for a in p.iterancestors()
                )
            ):
                continue
            if heading:
                pp = prop(p, "pPr")
                text_color(prop(pp, "rPr"))
                black_borders(pp)
                prop(pp, "keepNext", val=int(kind != "fc"))
            for run in para_runs(p):
                if reason(run, fields, pkg.styles) or not run_text(run):
                    continue
                rp = prop(run, "rPr")
                if heading:
                    text_color(rp)
                fonts = rp.find(W + "rFonts")
                if fonts is not None and re.search(
                    "symbol|ding[s]?|math", fonts.get(W + "ascii", ""), re.IGNORECASE
                ):
                    continue
                latin = latin_for(kind)
                prop(
                    rp,
                    "rFonts",
                    ascii=latin,
                    hAnsi=latin,
                    eastAsia=east,
                    asciiTheme=None,
                    hAnsiTheme=None,
                    eastAsiaTheme=None,
                )
    # Do not stack the existing adjoining paragraph margins on top of the new line.
    for _, side, prose, _ in table_edges(blocks):
        key = "after" if side == "before" else "before"
        prop(
            prop(prose, "pPr"),
            "spacing",
            **{key: 0, key + "Lines": None, key + "Autospacing": 0},
        )
    for p, role in blocks:
        if role == "tc":
            prop(
                prop(p, "pPr"),
                "spacing",
                before=0,
                beforeLines=None,
                beforeAutospacing=0,
            )
        if role == "picture":
            prop(prop(p, "pPr"), "keepNext", val=1)
    table_gaps(blocks, apply=True)
    figure_gaps(blocks, apply=True)


def format_body(pkg, blocks, report):
    fields = field_runs(pkg.get(DOC))
    report["roles"] = dict(Counter(r for _, r in blocks))
    report["sections_detected"] = [r for _, r in blocks if r in START]
    report["needs_review"] = []
    loc = {p: f"{DOC}#p{i}" for i, p in enumerate(pkg.get(DOC).iter(W + "p"), 1)}
    if report["roles"].get("cover") == 1:
        report["warnings"].append("首页只有一个前置段落或表格，沿用原版式。请确认是否为独立封面。")
    if not any(r not in ("cover", "blank") for _, r in blocks):
        raise ValueError("没有识别到正文。确认是纯正文片段时才使用 --body。")
    black_heading_styles(pkg)
    table_no = 0
    for i, (p, role) in enumerate(blocks):
        if role in ("cover", "skip") and named_title(p, pkg, fields):
            report.setdefault("title_font_adjustments", []).append(loc[p])
            continue
        if role in ("cover", "blank"):
            continue
        if role == "skip":
            report["needs_review"].append([loc[p], "特殊样式或无法判定，保留原版式"])
            continue
        if role == "tbl":
            table_no += 1
            for cp in p.iter(W + "p"):
                if any(
                    a.tag in (W + "txbxContent", W + "sdt", W + "ins", W + "del")
                    for a in cp.iterancestors()
                ):
                    continue
                if classify(cp, pkg.styles, "body") != "skip":
                    style_p(cp, "table", pkg, fields)
            captioned = i > 0 and blocks[i - 1][1] == "tc"
            if not captioned and len(p.findall(W + "tr")) > 1:
                report["needs_review"].append(
                    [f"正文第{table_no}张表", "表格上方未识别到紧邻的表题，请核对位置和分章编号"]
                )
            if captioned and not CAP.match(content(blocks[i - 1][0]).strip()):
                report["needs_review"].append(
                    [loc[blocks[i - 1][0]], "核对表题是否按章编号，编号与表题间空一全角或两半角"]
                )
            if captioned and plain_table(p):
                report.setdefault("three_line_tables", []).append(loc[blocks[i - 1][0]])
            tr = p.find(W + "tr")
            if (
                captioned
                and tr is not None
                and len(p.findall(W + "tr")) > 1
                and tr.find(".//" + M + "oMath") is None
                and not any(
                    tr.find(".//" + W + t) is not None for t in ("gridSpan", "vMerge", "drawing", "pict")
                )
            ):
                prop(prop(tr, "trPr"), "tblHeader", val=1)
            continue
        if role == "eq":
            # Display alignment/number placement is authored explicitly; preserve existing tabs.
            report["needs_review"].append([loc[p], "行间公式，检查右端编号及变量解释"])
            continue
        before = blocks[i - 1][1] if i else ""
        after = blocks[i + 1][1] if i + 1 < len(blocks) else ""
        style_p(p, role, pkg, fields, before, after)
        if (
            role in ("en", "toc", "appendix")
            and i
            and blocks[i - 1][0].find(W + "pPr/" + W + "sectPr") is None
        ) and blocks[i - 1][0].find(".//" + W + "br[@" + W + 'type="page"]') is None:
            prop(prop(p, "pPr"), "pageBreakBefore", val=1)
        if role in ("kw", "key"):
            words = KEY.sub("", content(p), count=1).strip()
            tokens = re.split(r"[,，]" if role == "kw" else r"[;；]", words)
            if not 3 <= len(tokens) <= 8 or any(not w.strip() for w in tokens):
                report["needs_review"].append([loc[p], "关键词数量或分隔符"])
            if role == "key" and any(w.strip()[:1].islower() for w in tokens):
                report["needs_review"].append([loc[p], "英文关键词首字母，保留专有名词大小写"])
    table_gaps(blocks, apply=True)
    if STYLES in pkg.names and ("toc" in report["roles"] or "toc1" in report["roles"]):
        for style in pkg.get(STYLES).findall(W + "style"):
            m = re.fullmatch(r"(?:toc|目录)\s*([1-3])", val(style, "name"), re.IGNORECASE)
            if m:
                paragraph(prop(style, "pPr"), "toc" + m[1])
                font(prop(style, "rPr"), 12, SONG, bold=False)
    if "word/footnotes.xml" in pkg.names:
        notes = pkg.get("word/footnotes.xml")
        protected = field_runs(notes)
        for n in notes.findall(W + "footnote"):
            if n.get(W + "type", "normal") == "normal":
                for p in n.iter(W + "p"):
                    if classify(p, pkg.styles, "body") != "skip":
                        style_p(p, "note", pkg, protected)
