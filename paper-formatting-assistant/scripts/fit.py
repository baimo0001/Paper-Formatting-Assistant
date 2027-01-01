"""Inspect available column width and shrink simple objects without changing their content."""

from itertools import pairwise

from baselines import FROZEN, field_runs
from ooxml import DOC, W, prop, set_attrs, val
from pages import MARGINS, sections

WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
PIC = "{http://schemas.openxmlformats.org/drawingml/2006/picture}"
DEFAULT = 11906 - MARGINS["left"] - MARGINS["right"]


def room(sec, current):
    """Twips. With unequal columns the actual column requires a layout engine."""
    width = DEFAULT
    if sec is None:
        return None if current else width
    size, mar, cols = (sec.find(W + tag) for tag in ("pgSz", "pgMar", "cols"))
    if current or (size is not None and size.get(W + "orient") == "landscape"):
        if (
            mar is None
            or size is None
            or not size.get(W + "w")
            or any(mar.get(W + key) is None for key in ("left", "right"))
        ):
            return None
        width = int(size.get(W + "w")) - sum(int(mar.get(W + k, "0")) for k in ("left", "right", "gutter"))
    if cols is not None:
        count = int(cols.get(W + "num", "1"))
        if count > 1:
            if cols.get(W + "equalWidth") in ("false", "off", "0"):
                return None
            width = (width - (count - 1) * int(cols.get(W + "space", "720"))) // count
    return width if width > 0 else None


def fit_table(table, limit, apply):
    grid = table.findall(W + "tblGrid/" + W + "gridCol")
    widths = [int(c.get(W + "w", "0")) for c in grid]
    pref = table.find(W + "tblPr/" + W + "tblW")
    twips = pref is not None and pref.get(W + "type") == "dxa"
    total = sum(widths)
    size = max(total, int(pref.get(W + "w", "0")) if twips else 0)
    if table.find(W + "tblPr/" + W + "tblpPr") is not None:
        return size, "浮动表格"
    if not widths or min(widths) <= 0 or not limit:
        return size, "无法确定网格或栏宽"
    if size <= limit + 1:
        return size, ""
    if (
        any(
            next(table.iter(W + tag), None) is not None
            for tag in (
                "sdt",
                "ins",
                "del",
                "moveFrom",
                "moveTo",
                "noWrap",
                "tblGridChange",
                "tcPrChange",
                "tblPrChange",
                "trPrChange",
                "drawing",
                "object",
                "pict",
                "gridBefore",
                "gridAfter",
                "hMerge",
            )
        )
        or table.find(".//" + W + "tbl") is not None
    ):
        return size, "嵌套、含对象、修订或复杂网格"
    # Round cumulative boundaries so the column widths add up to the exact limit.
    edges = [0]
    acc = 0
    for w in widths:
        acc += w
        edges.append(round(limit * acc / total))
    if any(b <= a for a, b in pairwise(edges)):
        return size, "缩放后列过窄"
    cells = []
    for row in table.findall(W + "tr"):
        i = 0
        for cell in row.findall(W + "tc"):
            end = i + int(val(cell, "tcPr/gridSpan", "1"))
            if end <= i or end >= len(edges):
                return size, "合并单元格与网格不一致"
            cells.append((cell, edges[end] - edges[i]))
            i = end
        if i != len(widths):
            return size, "网格不完整"
    if apply:
        for i, col in enumerate(grid):
            set_attrs(col, w=edges[i + 1] - edges[i])
        for cell, w in cells:
            prop(prop(cell, "tcPr"), "tcW", type="dxa", w=w)
        if pref is not None:
            set_attrs(pref, type="dxa", w=limit)
    return size, None


def widths(pkg, blocks, *, current=False, apply=False):
    """During TJU audit measure against target margins even before changing the section."""
    doc = pkg.get(DOC)
    body = doc.find(W + "body")
    roles = dict(blocks)
    fields = field_runs(doc)
    caps = {}
    for sec in sections(body):
        caps[sec] = room(sec, current)
    limit = room(None, current)
    findings = []
    for i, node in reversed(list(enumerate(body, 1))):
        sec = node if node.tag == W + "sectPr" else node.find(W + "pPr/" + W + "sectPr")
        if sec in caps:
            limit = caps[sec]
        role = roles.get(node)
        if role in (None, "cover", "skip"):
            continue

        def record(kind, size, reason=None, *, i=i, limit=limit):
            findings.append(
                {
                    "block": i,
                    "kind": kind,
                    "width_mm": round(size * 25.4 / 1440, 2),
                    "limit_mm": round(limit * 25.4 / 1440, 2) if limit else None,
                    "manual": reason,
                }
            )

        if role == "tbl":
            size, reason = fit_table(node, limit, apply)
            if reason != "":
                record("table", size, reason)
            continue
        if role == "eq" and limit:
            tabs = node.findall(W + "pPr/" + W + "tabs/" + W + "tab")
            positions = [t.get(W + "val") for t in tabs]
            if positions in (["center", "right"], ["right"]):
                end = int(tabs[-1].get(W + "pos", "0"))
                if end > limit + 1:
                    record("equation_tabs", end)
                    if apply:
                        for t in tabs:
                            set_attrs(t, pos=limit if t.get(W + "val") == "right" else limit // 2)
            elif any(int(t.get(W + "pos", "0")) > limit + 1 for t in tabs):
                record("equation_tabs", max(int(t.get(W + "pos", "0")) for t in tabs), "复杂制表位")
        drawings = node.findall(".//" + W + "drawing")
        for drawing in drawings:
            box = drawing.find(WP + "inline/" + WP + "extent")
            if box is None:
                record("picture", 0, "浮动对象或尺寸不明")
                continue
            cx, cy = (int(box.get(k, "0")) for k in ("cx", "cy"))
            # Some PDF exporters add 9 pt at the start of an inline drawing if
            # distL is absent. Near the full column width this crosses the margin.
            inline = box.getparent()
            fits = limit and 0 < cx <= limit * 635 + 635
            if fits and (
                cx <= (limit - 360) * 635 or all(inline.get(side) == "0" for side in ("distL", "distR"))
            ):
                continue
            transform = drawing.find(".//" + PIC + "spPr/" + A + "xfrm")
            ext = transform.find(A + "ext") if transform is not None else None
            if (
                role != "picture"
                or not limit
                or len(drawings) != 1
                or min(cx, cy) <= 0
                or ext is None
                or transform.get("rot", "0") != "0"
                or any(a.tag in FROZEN or a in fields for a in drawing.iterancestors())
            ):
                record("picture", cx / 635, "非独立图片、受保护、旋转或尺寸不明")
                continue
            record("picture_padding" if fits else "picture", cx / 635)
            if apply:
                inline.set("distL", "0")
                inline.set("distR", "0")
                if fits:
                    continue
                width = limit * 635
                for obj in (box, ext):
                    obj.set("cx", str(width))
                    obj.set("cy", str(round(cy * width / cx)))
    return findings[::-1]
