"""Small OOXML operations shared by the word-processing passes. No Office automation."""

from copy import deepcopy
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as E

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TEXT_FILL = "{http://schemas.microsoft.com/office/word/2010/wordml}textFill"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
SPACE = "{http://www.w3.org/XML/1998/namespace}space"
DOC = "word/document.xml"
STYLES = "word/styles.xml"
SETTINGS = "word/settings.xml"
ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange",
    "rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em lang eastAsianLayout specVanish oMath rPrChange",
    "sectPr": "headerReference footerReference footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType pgNumType cols formProt vAlign noEndnote titlePg textDirection bidi rtlGutter docGrid printerSettings sectPrChange",
    "style": "name aliases basedOn next link autoRedefine hidden uiPriority semiHidden unhideWhenUsed qFormat locked personal personalCompose personalReply rsid pPr rPr tblPr trPr tcPr",
    "trPr": "cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden ins del trPrChange",
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark headers cellIns cellDel cellMerge tcPrChange",
    "footnotePr": "pos numFmt numStart numRestart footnote",
}
RANK = {W + k: {W + n: i for i, n in enumerate(order.split())} for k, order in ORDER.items()}


def add(parent, tag, **attrs):
    node = E.Element(W + tag)
    ranks = RANK.get(parent.tag, {})
    rank = ranks.get(node.tag, 999)
    for i, child in enumerate(parent):
        if ranks.get(child.tag, 999) > rank:
            parent.insert(i, node)
            break
    else:
        parent.append(node)
    set_attrs(node, **attrs)
    return node


def set_attrs(node, **attrs):
    for key, val in attrs.items():
        if val is None:
            node.attrib.pop(W + key, None)
        else:
            node.set(W + key, str(val))


def prop(parent, tag, **attrs):
    node = parent.find(W + tag)
    if node is None:
        if tag in ("pPr", "rPr", "trPr", "tcPr") and parent.tag in (W + "p", W + "r", W + "tr", W + "tc"):
            node = E.Element(W + tag)
            parent.insert(0, node)
        else:
            node = add(parent, tag)
    set_attrs(node, **attrs)
    return node


def text_color(rp, rgb="000000"):
    """An Office text fill or theme override can mask the literal RGB value."""
    for old in rp.findall(TEXT_FILL) + rp.findall(W + "color")[1:]:
        rp.remove(old)
    prop(rp, "color", val=rgb, themeColor=None, themeTint=None, themeShade=None)


def val(parent, path, default=""):
    node = parent.find("/".join(W + s for s in path.split("/")))
    return node.get(W + "val", default) if node is not None else default


def text_node(t, s):
    t.text = s
    if s[:1].isspace() or s[-1:].isspace():
        t.set(SPACE, "preserve")


def para_runs(p):
    # Text boxes inside a drawing have their own paragraphs.
    return [r for r in p.iter(W + "r") if next(r.iterancestors(W + "p"), None) == p]


def run_text(r):
    return "".join(t.text or "" for t in r.findall(W + "t"))


def content(p):
    return "".join(run_text(r) for r in para_runs(p))


def split_run(r, chooser, decorate):
    """chooser(text,offset) yields (string, kind). Copy every non-text child exactly once."""
    fragments = []
    offset = 0
    for child in r:
        if child.tag == W + "rPr":
            continue
        if child.tag != W + "t":
            fragments.append((None, deepcopy(child)))
            continue
        value = child.text or ""
        chunks = list(chooser(value, offset))
        if not chunks:
            chunks = [(value, None)]
        for s, kind in chunks:
            t = deepcopy(child)
            text_node(t, s)
            fragments.append((kind, t))
        offset += len(value)
    if not any(k is not None for k, _ in fragments):
        return
    last = object()
    for kind, elt in fragments:
        if kind != last:
            out = E.Element(r.tag, attrib=r.attrib)
            rp = r.find(W + "rPr")
            if rp is not None:
                out.append(deepcopy(rp))
            if kind is not None:
                decorate(out, kind)
            r.addprevious(out)
            last = kind
        out.append(elt)
    out.tail = r.tail
    r.getparent().remove(r)


class Package:
    def __init__(self, path):
        self.source = path.read_bytes() if hasattr(path, "read_bytes") else path.getvalue()
        with ZipFile(BytesIO(self.source)) as z:
            self.names = set(z.namelist())
            if len(self.names) != len(z.namelist()) or DOC not in self.names:
                raise ValueError("需要标准 Word .docx，包中存在重复条目或缺少主文档。")
            self.signed = any(n.lower().startswith("_xmlsignatures/") for n in self.names)
            self.parts = {n: z.read(n) for n in self.names if n.endswith((".xml", ".rels"))}
        self.xml = {}
        self.base = {}
        if self.get(DOC).tag != W + "document":
            raise ValueError("仅支持常规 Word DOCX，请另存为非 Strict 的 .docx。")
        root = self.get(STYLES) if STYLES in self.names else []
        self.styles = {s.get(W + "styleId"): val(s, "name") for s in root if s.tag == W + "style"}

    def get(self, name):
        if name not in self.xml:
            root = E.fromstring(
                self.parts[name], parser=E.XMLParser(resolve_entities=False, no_network=True)
            )
            if root.getroottree().docinfo.doctype:
                raise ValueError("文档包含 DTD，未处理。")
            self.xml[name] = root
            self.base[name] = E.tostring(root)
        return self.xml[name]

    def save_bytes(self):
        changes = {
            n: E.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
            for n, root in self.xml.items()
            if E.tostring(root) != self.base.get(n)
        }
        if not changes:
            return self.source
        buf = BytesIO()
        with ZipFile(BytesIO(self.source)) as zin, ZipFile(buf, "w", ZIP_DEFLATED) as zout:
            zout.comment = zin.comment
            for info in zin.infolist():
                n = info.filename
                zout.writestr(info, changes.pop(n) if n in changes else zin.read(n))
            for n, data in changes.items():
                zout.writestr(n, data)
        return buf.getvalue()
