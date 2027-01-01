"""Helpers for new python-docx content. Do not rebuild existing paragraphs with these."""

import re

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

TOKEN = re.compile(r"([_^])\{([^{}]+)\}")


def write(p, source):
    """Add explicitly marked chemical formulae/units; prose and bare numbers pass through."""
    pos = 0
    for m in TOKEN.finditer(source):
        if m.start() > pos:
            p.add_run(source[pos : m.start()])
        r = p.add_run(m[2])
        if m[1] == "_":
            r.font.subscript = True
        else:
            r.font.superscript = True
        pos = m.end()
    if pos < len(source):
        p.add_run(source[pos:])
    return p


def _el(tag, *children):
    item = OxmlElement("m:" + tag)
    for c in children:
        item.append(c)
    return item


def term(text, sub=None, sup=None, *, upright=False):
    """Build an OMML atom. Use upright for descriptive labels or operators."""
    t = _el("t")
    t.text = str(text)
    style = _el("sty")
    style.set(qn("m:val"), "p" if upright else "i")
    atom = _el("r", _el("rPr", style), t)
    if sub is None and sup is None:
        return atom
    tag = "sSubSup" if sub is not None and sup is not None else ("sSub" if sub is not None else "sSup")
    node = _el(tag, _el("e", atom))
    for name, value in (("sub", sub), ("sup", sup)):
        if value is not None:
            child = (
                term(str(value), upright=str(value).isnumeric())
                if isinstance(value, (str, int))
                else value
            )
            node.append(_el(name, child))
    return node


def frac(top, bottom):
    return _el("f", _el("num", top), _el("den", bottom))


def math_inline(p, *parts):
    """Each call consumes the supplied XML elements. Create new atoms for the next equation."""
    p._p.append(_el("oMath", *parts))
    return p


def display(doc, number, *parts, width_mm=146.6, latin="Times New Roman", size_pt=12, wrap="({})"):
    """Centered editable equation. Pass the actual column width for external styles."""
    if (
        width_mm <= 0
        or not re.fullmatch(r"[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)*", str(number))
        or wrap.count("{}") != 1
    ):
        raise ValueError("检查栏宽、公式编号和含一个 {} 的括号格式。")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt = p.paragraph_format
    fmt.first_line_indent = Pt(0)
    fmt.space_before = fmt.space_after = Pt(0)
    fmt.line_spacing = 1.0
    fmt.tab_stops.add_tab_stop(Mm(width_mm / 2), WD_TAB_ALIGNMENT.CENTER)
    fmt.tab_stops.add_tab_stop(Mm(width_mm), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    math_inline(p, *parts)
    r = p.add_run("\t" + wrap.replace("{}", str(number)))
    r.font.name = latin
    r.font.size = Pt(size_pt)
    return p


def add_figure(doc, png, caption, *, width_mm=146.6, alt="", caption_style=None):
    """Append an inline figure and a separate editable caption to a new manuscript."""
    if not width_mm > 0 or not caption.strip():
        raise ValueError("图宽应为正数，图题不能为空。")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt = p.paragraph_format
    fmt.first_line_indent = Pt(0)
    fmt.keep_with_next = True
    fmt.line_spacing = 1.0
    fmt.space_after = Pt(0)
    shape = p.add_run().add_picture(str(png), width=Mm(width_mm))
    shape._inline.set("distL", "0")
    shape._inline.set("distR", "0")
    if alt:
        shape._inline.docPr.set("descr", alt)
    label = doc.add_paragraph(style=caption_style)
    if not caption_style:
        label.alignment = WD_ALIGN_PARAGRAPH.CENTER
        label.paragraph_format.first_line_indent = Pt(0)
        label.paragraph_format.space_before = Pt(0)
    label.paragraph_format.keep_together = True
    write(label, caption)
    return shape, label


def three_line(doc, rows, widths, *, width_mm=146.6):
    """Create one simple table with a repeating header row. Widths are in millimetres."""
    if (
        not rows
        or not widths
        or min(widths) <= 0
        or any(len(row) != len(widths) for row in rows)
        or sum(widths) > width_mm + 0.01
    ):
        raise ValueError(f"请检查列数和总宽度（至多 {width_mm} mm）")
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for col, w in zip(t.columns, widths, strict=True):
        col.width = Mm(w)
    for i, row in enumerate(t.rows):
        if i == 0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell, width, text in zip(row.cells, widths, rows[i], strict=True):
            cell.width = Mm(width)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            write(p, text)
            borders = OxmlElement("w:tcBorders")
            for side, sz in (
                ("top", 12 if i == 0 else 0),
                ("bottom", 12 if i == len(rows) - 1 else (6 if i == 0 else 0)),
                ("left", 0),
                ("right", 0),
            ):
                edge = OxmlElement("w:" + side)
                edge.set(qn("w:val"), "single" if sz else "nil")
                if sz:
                    edge.set(qn("w:sz"), str(sz))
                    edge.set(qn("w:color"), "000000")
                borders.append(edge)
            cell._tc.get_or_add_tcPr().append(borders)
    return t
