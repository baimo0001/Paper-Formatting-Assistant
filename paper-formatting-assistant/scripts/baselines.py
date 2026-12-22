"""Convert unambiguous raised/lowered characters locally. Do not normalise whole strings."""

import re
from collections import Counter
from itertools import groupby
from unicodedata import normalize

from ooxml import M, W, para_runs, prop, run_text, split_run, val

SUB, SUP = "subscript", "superscript"
SUBSET = "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₔₕₖₗₘₙₚₛₜᵢᵣᵤᵥᵦᵧᵨᵩᵪⱼ"
SUPSET = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁱⁿ"
# IPA/modifier letters can represent sounds, not indices. Only use this extension by request.
MODIFIERS = "ᵃᵇᶜᵈᵉᶠᵍʰʲᵏˡᵐᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᵅᵝᵞᵟᵋᶿᵠᵡ"
KIND = {ch: SUB for ch in SUBSET}
KIND.update({ch: SUP for ch in SUPSET + MODIFIERS})
BASE = {ch: normalize("NFKC", ch) for ch in KIND}
STORY = re.compile(r"word/(?:document|footnotes|endnotes|header[^/]*|footer[^/]*)\.xml$")
CODE = re.compile(r"code|程序|源码|代码|preformatted|verbatim|source\s*text", re.IGNORECASE)
IDENT = re.compile(
    r"(?:https?://|ftp://|www\.|doi:\s*|10\.\d{4,9}/)[^\s，。；、（）]+|"
    r"\S+@\S+\.\w+|" + chr(96) + r"[^" + chr(96) + r"]*" + chr(96),
    re.IGNORECASE,
)
MAYBE = re.compile(
    r"(?<![a-zA-Z0-9])(?:(?:CO2|H2O2?|SO[23]|NO[2x]|CH4|N2|O2|H2|NH[34]|H2SO4|"
    r"CaCO3|Na2SO4|C6H12O6|NaHCO3|Fe[23]\+|Al2O3|SiO2|B12|(?:[mck]m|m)[23])"
    r"(?![a-zA-Z0-9])|[A-Za-z0-9]+[_^](?:\{[^{}]+\}|[A-Za-z0-9+\-−]+))|</?su[bp]>"
)
FROZEN = {
    W + "ins",
    W + "del",
    W + "moveFrom",
    W + "moveTo",
    W + "fldSimple",
    W + "hyperlink",
    W + "sdt",
    W + "ruby",
    M + "oMath",
    M + "oMathPara",
}


def field_runs(root):
    """Honor nested fields, including TOCs spanning paragraphs. Exclude instructions AND results."""
    frozen = set()
    depth = 0
    for r in root.iter(W + "r"):
        if depth or r.find(W + "instrText") is not None:
            frozen.add(r)
        for f in r.findall(W + "fldChar"):
            frozen.add(r)
            typ = f.get(W + "fldCharType")
            depth = max(0, depth + (typ == "begin") - (typ == "end"))
    return frozen


def reason(r, fields, styles):
    if r in fields or any(a.tag in FROZEN for a in r.iterancestors()):
        return "域、控件、链接、修订或公式"
    rs = val(r, "rPr/rStyle")
    if CODE.search(rs + " " + styles.get(rs, "")) or r.find(W + "rPr/" + W + "rPrChange") is not None:
        return "代码或格式修订"
    return ""


def mark(r, kind):
    rp = prop(r, "rPr")
    for tag in ("position", "fitText"):
        for el in rp.findall(W + tag):
            rp.remove(el)
    prop(rp, "vertAlign", val=kind)


def process(pkg, apply=False, modifiers=False):
    counts = Counter()
    locations = []
    hints = []
    for name in sorted(set(pkg.xml) | pkg.names):
        if not STORY.fullmatch(name):
            continue
        root = pkg.get(name)
        fields = field_runs(root)
        for number, p in enumerate(root.iter(W + "p"), 1):
            ps = val(p, "pPr/pStyle")
            code = CODE.search(ps + " " + pkg.styles.get(ps, ""))
            runs = para_runs(p)
            full = "".join(map(run_text, runs))
            at = f"{name}#p{number}"
            spans = [(m.start(), m.end()) for m in IDENT.finditer(full)]
            if not code and MAYBE.search(full):
                ignore = spans.copy()
                start = 0
                for r in runs:
                    end = start + len(run_text(r))
                    if val(r, "rPr/vertAlign") in (SUB, SUP) or reason(r, fields, pkg.styles):
                        ignore.append((start, end))
                    start = end
                if any(
                    not any(a < m.end() and b > m.start() for a, b in ignore)
                    for m in MAYBE.finditer(full)
                ):
                    hints.append(at)
            cursor = 0
            for r in runs:
                s = run_text(r)
                start = cursor
                cursor += len(s)
                existing = val(r, "rPr/vertAlign")
                if existing in (SUB, SUP):
                    counts["native_" + existing] += len(s)
                if not any(ch in KIND for ch in s):
                    continue
                lock = "代码段" if code else reason(r, fields, pkg.styles)
                kinds = []
                for i, ch in enumerate(s):
                    k = KIND.get(ch)
                    if k:
                        why = lock
                        if not why and any(a <= start + i < b for a, b in spans):
                            why = "网址、标识符或行内代码"
                        if not why and ch in MODIFIERS and not modifiers:
                            why = "可能是音标的修饰字母"
                        if not why and existing in (SUB, SUP) and k != existing:
                            why = "已有相反方向的上下标"
                        if why:
                            k = None
                            counts["protected"] += 1
                        else:
                            counts["convertible_" + k] += 1
                        locations.append([at, start + i + 1, ch, why or k])
                    kinds.append(k)
                if apply and any(kinds):

                    def chunks(value, offset, kinds=kinds):
                        for kind, items in groupby(
                            enumerate(value, offset), lambda entry: kinds[entry[0]]
                        ):
                            yield "".join(BASE[c] if kind else c for _, c in items), kind

                    split_run(r, chunks, mark)
            for t in p.iter(M + "t", W + "delText"):
                if next(t.iterancestors(W + "p"), None) != p:
                    continue
                for i, ch in enumerate(t.text or "", 1):
                    if ch in KIND:
                        counts["protected"] += 1
                        locations.append([at, i, ch, "原生公式或删除记录"])
    return {
        key: counts[key]
        for key in (
            "convertible_subscript",
            "convertible_superscript",
            "native_subscript",
            "native_superscript",
            "protected",
        )
    } | {"positions": locations, "check_ascii": hints}
