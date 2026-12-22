"""TJU undergraduate guide §§3.4, 4.4–4.9. Work on manuscript paragraphs, not the cover."""

import re
from collections import Counter

from baselines import CODE, SUP, field_runs, mark, reason
from ooxml import (
    DOC,
    STYLES,
    M,
    W,
    add,
    content,
    para_runs,
    prop,
    run_text,
    split_run,
    text_node,
    val,
)

TNR, SONG, HEI = "Times New Roman", "宋体", "黑体"
CHAPTER = re.compile(r"^第[一二三四五六七八九十百零〇\d]+章")
LEVEL = re.compile(r"^(\d+\.\d+(?:\.\d+)?)(?=\s+\S)")
TITLE = re.compile(r"(?:title|subtitle|标题|副标题|题名|论文题目|论文标题|论文题名)", re.IGNORECASE)
CAP = re.compile(r"^(图|表)\s*([A-Z]?\d+[-–－]\d+|[A-Z]-?\d+)(?=\s|$)")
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
    "tc": (10.5, SONG, "center", 20, 0, 0),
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
    match = re.fullmatch(r"(?:heading|标题)\s*([1-9])", name, re.IGNORECASE)
    if match:
        return "h" + match[1] if int(match[1]) <= 3 else "skip"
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
    if CAP.match(s) and (
        name.lower() in ("caption", "题注") or (len(s) < 100 and not s.endswith(("。", "；", "！", "？")))
    ):
        return "tc" if s.startswith("表") else "fc"
    if section == "toc":
        return "skip"
    if section == "refs":
        return "ref"
    if p.find(".//" + M + "oMath") is not None and re.fullmatch(r"[（(]\d+-\d+[）)]", s):
        return "eq"
    if p.find(W + "pPr/" + W + "numPr") is not None or re.match(r"(list|列表)", name, re.IGNORECASE):
        return "item"
    if re.match(r"题名|副标题|quote|引文|题注|caption|署名|bibliography", name, re.IGNORECASE):
        return "skip"
    return "english" if section == "en" else "body"


def blocks_for(pkg, body_only=False):
    body = pkg.get(DOC).find(W + "body")
    blocks = []
    state = "body" if body_only else "front"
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


def named_title(p, pkg, fields):
    """Keep a template's title layout while fixing the English font on its named title runs."""
    if p.tag != W + "p" or p.find(W + "pPr/" + W + "pPrChange") is not None:
        return False
    sid = val(p, "pPr/pStyle")
    style = pkg.styles.get(sid, sid)
    if not TITLE.fullmatch(style) and not re.fullmatch(r"(?:heading|标题)\s*[1-9]", style, re.IGNORECASE):
        return False
    if not re.search("[A-Za-z]", content(p)):
        return False
    prop(prop(prop(p, "pPr"), "rPr"), "rFonts", ascii=HEI, hAnsi=HEI, asciiTheme=None, hAnsiTheme=None)
    for r in para_runs(p):
        if run_text(r) and not reason(r, fields, pkg.styles):
            prop(prop(r, "rPr"), "rFonts", ascii=HEI, hAnsi=HEI, asciiTheme=None, hAnsiTheme=None)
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
    prop(rp, "color", val="000000", themeColor=None, themeTint=None, themeShade=None)
    prop(rp, "sz", val=int(size * 2))
    prop(rp, "szCs", val=int(size * 2))
    prop(rp, "spacing", val=0)
    prop(rp, "w", val=100)
    if bold is not None:
        prop(rp, "b", val=int(bold))
        prop(rp, "bCs", val=int(bold))


def paragraph(pp, role, blank_before=False, single=False, after_table=False, blank_after=False):
    kind = "tocentry" if role in ("toc1", "toc2", "toc3") else role
    size, east, align, before, after, indent = RULES[kind]
    if blank_before and role in ("kw", "key", "tc", "picture"):
        before = 0
    if after_table and role in ("body", "english"):
        before = 20
    if blank_after and role == "fc":
        after = 0
    if role in HEADS or role in ("tc", "picture"):
        prop(pp, "keepNext", val=1)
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
        pat = {"h1": CHAPTER, "h2": LEVEL, "h3": LEVEL, "fc": CAP, "tc": CAP}.get(role)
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
    paragraph(pp, role, before == "blank", math or image, before == "tbl", after == "blank")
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
        if val(rp, "rStyle").lower().startswith(("symbol", "公式")):
            continue
        if rp.find(W + "rFonts") is not None and re.search(
            "symbol|ding[s]?|math", rp.find(W + "rFonts").get(W + "ascii", ""), re.IGNORECASE
        ):
            continue
        bold = True if role in ("zh", "en") else (False if role in ("kw", "key") else None)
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
            for cp in p.iter(W + "p"):
                if any(
                    a.tag in (W + "txbxContent", W + "sdt", W + "ins", W + "del")
                    for a in cp.iterancestors()
                ):
                    continue
                if classify(cp, pkg.styles, "body") != "skip":
                    style_p(cp, "table", pkg, fields)
            captioned = i > 0 and blocks[i - 1][1] == "tc"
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
