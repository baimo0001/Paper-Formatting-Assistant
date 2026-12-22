"""Section layout and genuine PAGE fields; never overwrite source header/footer parts."""

from copy import deepcopy

from layout import FRONT, OUTLINE, SONG, font
from ooxml import DOC, SETTINGS, SPACE, E, R, W, add, prop, val

RELS = "word/_rels/document.xml.rels"
TYPES = "[Content_Types].xml"
LINK = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
OVERRIDE = "{http://schemas.openxmlformats.org/package/2006/content-types}Override"
MARGINS = {
    "top": 1559,
    "bottom": 1440,
    "left": 2024,
    "right": 1570,
    "header": 850,
    "footer": 992,
    "gutter": 0,
}


def sections(body):
    ss = body.findall(W + "p/" + W + "pPr/" + W + "sectPr")
    last = body.find(W + "sectPr")
    return ss + ([last] if last is not None else [])


def furniture(pkg, kind, year):
    """Add or reuse a generated part. Existing links and unrelated parts remain available."""
    rels = pkg.get(RELS)
    types = pkg.get(TYPES)
    is_header = kind == "header"
    root = E.Element(W + ("hdr" if is_header else "ftr"), nsmap={"w": W[1:-1]})
    p = add(root, "p")
    pp = prop(p, "pPr")
    prop(pp, "jc", val="center")
    prop(pp, "ind", left=0, right=0, firstLine=0, firstLineChars=0)
    prop(pp, "snapToGrid", val=0)
    prop(pp, "spacing", line=400, lineRule="exact", before=0, after=0)
    size = 10.5 if is_header else 9
    font(prop(pp, "rPr"), size, SONG, bold=False)

    def run():
        r = add(p, "r")
        font(prop(r, "rPr"), size, SONG, bold=False)
        return r

    if is_header and year:
        add(run(), "t").text = f"天津大学{year}届本科生毕业设计（论文）"
    elif not is_header:
        add(run(), "fldChar", fldCharType="begin")
        t = add(run(), "instrText")
        t.set(SPACE, "preserve")
        t.text = " PAGE "
        add(run(), "fldChar", fldCharType="separate")
        add(run(), "t").text = "1"
        add(run(), "fldChar", fldCharType="end")
    index = 1
    while True:
        target = f"{kind}TJU{index}.xml"
        name = "word/" + target
        if name not in pkg.names and name not in pkg.xml:
            break
        if E.tostring(pkg.get(name)) == E.tostring(root):
            existing = next((x.get("Id") for x in rels if x.get("Target") == target), None)
            if existing:
                return existing
        index += 1
    rid = "rIdTJU" + kind + str(index)
    while any(x.get("Id") == rid for x in rels):
        rid += "A"
    pkg.xml[name] = root
    E.SubElement(rels, LINK, Id=rid, Type=R[1:-1] + "/" + kind, Target=target)
    E.SubElement(
        types,
        OVERRIDE,
        PartName="/" + name,
        ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml." + kind + "+xml",
    )
    return rid


def new_break(p):
    # Word can store bookmark ends and range markers *between* two paragraphs.
    prev = next(
        (
            x
            for x in p.itersiblings(preceding=True)
            if x.tag in (W + "p", W + "tbl", W + "sdt", W + "altChunk", W + "customXml")
        ),
        None,
    )
    if prev is None:
        return
    if prev.tag != W + "p":
        prev = E.Element(W + "p")
        p.addprevious(prev)
    if prev.find(W + "pPr/" + W + "sectPr") is not None:
        return
    following = next(
        (
            x
            for x in p.itersiblings(preceding=False)
            if x.tag == W + "sectPr" or x.find(W + "pPr/" + W + "sectPr") is not None
        ),
        None,
    )
    # The requested paragraph may itself be the end of its section.
    src = p.find(W + "pPr/" + W + "sectPr")
    if src is None and following is not None:
        src = following if following.tag == W + "sectPr" else following.find(W + "pPr/" + W + "sectPr")
    if src is None:
        raise ValueError("未找到可用的节属性。")
    sec = deepcopy(src)
    prop(sec, "type", val="nextPage")
    prop(prev, "pPr").append(sec)
    # Replace a redundant manual page break, never remove printed characters.
    if prev.tag == W + "p":
        nodes = list(prev.iter(W + "br", W + "t", W + "drawing", W + "object"))
        if nodes and nodes[-1].get(W + "type") == "page" and nodes[-1].tag == W + "br":
            br = nodes[-1]
            br.getparent().remove(br)
    if p.find(W + "pPr/" + W + "pageBreakBefore") is not None:
        prop(prop(p, "pPr"), "pageBreakBefore", val=0)


def phases(blocks, body_only):
    phase = "body" if body_only else "cover"
    starts = {}
    for x, role in blocks:
        new = (
            "front"
            if role in FRONT
            else ("body" if role in OUTLINE and role not in ("h2", "h3") else phase)
        )
        if new != phase:
            if new == "front" and phase == "body":
                raise ValueError("正文后又识别到摘要或目录，分节有歧义。先检查标题或省略 --year。")
            starts[x] = new
            phase = new
    return starts


def reset_furniture(pkg, body, blocks, year, body_only, report):
    starts = phases(blocks, body_only)
    for p in starts:
        new_break(p)
    stage = "body" if body_only else "cover"
    previous = "cover"
    ids = {}
    for x in body:
        if x in starts:
            stage = starts[x]
        sec = x if x.tag == W + "sectPr" else x.find(W + "pPr/" + W + "sectPr")
        if sec is None or stage == "cover":
            continue
        first = stage != previous
        previous = stage
        if first and sec.find(W + "type") is not None and val(sec, "type") == "continuous":
            prop(sec, "type", val="nextPage")
        prop(
            sec,
            "pgNumType",
            fmt="upperRoman" if stage == "front" else "decimal",
            start=1 if first else None,
            chapStyle=None,
            chapSep=None,
        )
        for kind in ("header", "footer"):
            if kind == "header" and stage == "front":
                # Unlink any cover header with a blank part, not a literal year.
                label = "empty"
            else:
                label = kind
            if label not in ids:
                ids[label] = furniture(pkg, kind, None if label == "empty" else year)
            for old in sec.findall(W + kind + "Reference"):
                sec.remove(old)
            for variant in ("default", "first", "even"):
                add(sec, kind + "Reference", type=variant).set(R + "id", ids[label])
    report["pagination"] = {
        "front": "upperRoman" if "front" in starts.values() else None,
        "body": "decimal" if previous == "body" else None,
        "year": year,
    }


def layout_pages(pkg, blocks, year, body_only, report):
    body = pkg.get(DOC).find(W + "body")
    if body.find(W + "sectPr") is None:
        add(body, "sectPr")
    if year:
        reset_furniture(pkg, body, blocks, year, body_only, report)
    else:
        report["warnings"].append("未给 --year，沿用原页眉、页脚与分节页码。")
    for i, sec in enumerate(sections(body), 1):
        size = prop(sec, "pgSz")
        if size.get(W + "orient") == "landscape":
            report["warnings"].append(f"第 {i} 节为横向，保留原纸型与边距，请检查宽表或图纸。")
            continue
        prop(sec, "pgSz", w=11906, h=16838, code=None)
        prop(sec, "pgMar", **MARGINS)
        if "word/footnotes.xml" in pkg.names:
            notes = prop(sec, "footnotePr")
            prop(notes, "numFmt", val="decimal")
            prop(notes, "numStart", val=1)
            prop(notes, "numRestart", val="eachPage")
    if SETTINGS in pkg.names:
        root = pkg.get(SETTINGS)
        for tag in ("mirrorMargins", "gutterAtTop"):
            for x in root.findall(W + tag):
                x.set(W + "val", "0")
    report["sections"] = len(sections(body))
