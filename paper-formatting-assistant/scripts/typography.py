"""Read-only checks on effective paragraph and text properties, excluding protected content."""

import re
from collections import Counter

from baselines import CODE, field_runs, reason
from layout import HEADS, HEI, L1, RULES, SONG, TITLE, TNR, latin_for
from ooxml import DOC, STYLES, M, W, para_runs, run_text, val

ALIASES = {"simsun": SONG, "simhei": HEI, "times new roman": TNR}
RANGES = {"h2": (18, 24), "h3": (12, 15), **{role: (30, 36) for role in L1}}
EAST = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
WEST = re.compile(r"[a-zA-Z0-9]")


def properties(pr, inherited):
    out = inherited.copy()
    if pr is None:
        return out
    for tag in ("spacing", "ind", "rFonts"):
        obj = pr.find(W + tag)
        if obj is None:
            continue
        for key, value in obj.attrib.items():
            if key.startswith(W):
                key = key[len(W) :]
                out[key] = value
                if tag == "rFonts" and not key.endswith("Theme") and W + key + "Theme" not in obj.attrib:
                    out.pop(key + "Theme", None)
    for key in ("sz", "jc"):
        value = val(pr, key)
        if value:
            out[key] = value
    return out


class Styles:
    def __init__(self, pkg):
        root = pkg.get(STYLES) if STYLES in pkg.names else None
        self.styles, self.defaults, self.cache = {}, {}, {}
        self.normal = "Normal"
        if root is not None:
            for style in root.findall(W + "style"):
                sid = style.get(W + "styleId")
                self.styles[sid] = style
                if style.get(W + "type") == "paragraph" and style.get(W + "default") in ("1", "true", "on"):
                    self.normal = sid
            for tag in ("pPr", "rPr"):
                self.defaults[tag] = properties(
                    root.find(W + "docDefaults/" + W + tag + "Default/" + W + tag), {}
                )

    def resolve(self, sid, tag, *, character=False):
        key = (sid, tag, character)
        if key in self.cache:
            return self.cache[key]
        chain, seen = [], set()
        while sid and sid in self.styles and sid not in seen:
            seen.add(sid)
            style = self.styles[sid]
            chain.append(style.find(W + tag))
            sid = val(style, "basedOn")
        attrs = {} if character else self.defaults.get(tag, {})
        for node in reversed(chain):
            attrs = properties(node, attrs)
        self.cache[key] = attrs
        return attrs


def paragraph_issues(p, role, fmt):
    issues = {}
    size, _, align, before, after, indent = RULES[role]
    if role in HEADS and fmt.get("jc", "left") != align:
        issues["align"] = [fmt.get("jc", "left"), align]
    if role in HEADS | {"body", "english"}:
        for key, expected in (("before", before), ("after", after)):
            lo, hi = RANGES.get(role, (expected, expected))
            pt = int(fmt.get(key, 0)) / 20
            if fmt.get(key + "Autospacing") in ("true", "on", "1") or int(fmt.get(key + "Lines", 0)):
                issues[key + "_pt"] = ["auto/lines", [lo, hi]]
            elif not lo <= pt <= hi:
                issues[key + "_pt"] = [pt, [lo, hi]]
        if "firstLineChars" in fmt:
            chars = int(fmt["firstLineChars"]) / 100
        else:
            chars = int(fmt.get("firstLine", 0)) / (20 * size)
        if int(fmt.get("hanging", 0)) or int(fmt.get("hangingChars", 0)):
            chars = "hanging"
        if chars != indent:
            issues["first_line_chars"] = [chars, indent]
        if role in HEADS and any(int(fmt.get(k, 0)) for k in ("start", "left", "startChars", "leftChars")):
            issues["left_indent"] = ["nonzero", 0]
    if role in ("body", "english"):
        rule = fmt.get("lineRule", "auto")
        n = int(fmt.get("line", 240))
        if (rule, n) != ("exact", 400) and not (
            n == 240 and rule == "auto" and p.find(".//" + M + "oMath") is not None
        ):
            issues["line"] = [
                [rule, n / (240 if rule == "auto" else 20)],
                ["exact", 20],
            ]
    return issues


def text_issues(p, sid, role, pkg, styles, fields, handout):
    issues = {}
    size, east = (None, HEI) if role == "title" else RULES[role][:2]
    base = styles.resolve(sid, "rPr")
    for r in para_runs(p):
        text = run_text(r)
        if not text.strip() or reason(r, fields, pkg.styles):
            continue
        char = styles.resolve(val(r, "rPr/rStyle"), "rPr", character=True)
        attrs = properties(r.find(W + "rPr"), base | char)
        if re.search("symbol|ding[s]?|math", attrs.get("ascii", ""), re.IGNORECASE) and role not in HEADS:
            continue
        if not handout and size and int(attrs.get("sz", 0)) != size * 2:
            issues["size_pt"] = [int(attrs["sz"]) / 2 if "sz" in attrs else None, size]
        for key, expected, chars in (
            ("eastAsia", east, EAST),
            ("ascii", latin_for(role), WEST),
            ("hAnsi", latin_for(role), WEST),
        ):
            if not chars.search(text):
                continue
            actual = attrs.get(key, "")
            if key + "Theme" in attrs:
                actual = "theme/" + attrs[key + "Theme"]
            if ALIASES.get(actual.casefold(), actual) != expected:
                issues[key] = [actual or None, expected]
    return issues


def inspect_text(pkg, blocks, handout=False):
    root = pkg.get(DOC)
    styles, fields = Styles(pkg), field_runs(root)
    loc = {p: i for i, p in enumerate(root.iter(W + "p"), 1)}
    issues, counts = [], Counter()
    for block, role in blocks:
        group = block.iter(W + "p") if role == "tbl" else [block]
        for p in group:
            sid = val(p, "pPr/pStyle", styles.normal)
            name = pkg.styles.get(sid, sid)
            kind = "table" if role == "tbl" else role
            if role in ("skip", "cover") and TITLE.fullmatch(name):
                kind = "title"
            if kind not in HEADS | {
                "title",
                "body",
                "english",
                "tc",
                "fc",
                "table",
                "table_note",
            }:
                continue
            if (
                CODE.search(name)
                or p.find(W + "pPr/" + W + "pPrChange") is not None
                or any(
                    a.tag in (W + "ins", W + "del", W + "sdt", W + "txbxContent") for a in p.iterancestors()
                )
            ):
                continue
            diff = text_issues(p, sid, kind, pkg, styles, fields, handout)
            if not handout and kind != "title":
                fmt = properties(p.find(W + "pPr"), styles.resolve(sid, "pPr"))
                diff.update(paragraph_issues(p, kind, fmt))
            if diff:
                issues.append({"location": f"{DOC}#p{loc[p]}", "role": kind, "changes": diff})
                counts.update(diff.keys())
    return {"typography": issues, "typography_counts": dict(counts)}
