"""End-to-end checks with disposable manuscripts. No university files required."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "paper-formatting-assistant"
PAPER = SKILL / "scripts/paper.py"
TIMES = "Times New Roman"
HEI = "黑体"


class SkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.src = self.folder / "原稿.docx"
        self.out = self.folder / "排版.docx"
        self.cfg = self.folder / "profile.json"
        self.report = self.folder / "audit.json"

    def invoke(self, *args, success=True, script=PAPER):
        cmd = [sys.executable, "-B", str(script), *map(str, args)]
        p = subprocess.run(
            cmd, check=False, cwd=self.folder, capture_output=True, text=True, encoding="utf-8"
        )
        self.assertEqual(p.returncode == 0, success, p.stderr or p.stdout)

    def config(self, **rules):
        self.cfg.write_text(json.dumps(dict(name="test", **rules)), encoding="utf-8")
        return ["--profile", self.cfg]

    def format_doc(self, *options):
        initial = self.src.read_bytes()
        self.invoke("format", self.src, "-o", self.out, "--report", self.report, *options)
        self.assertEqual(initial, self.src.read_bytes())
        return Document(self.out), json.loads(self.report.read_text(encoding="utf-8"))

    def check_font(self, p, expected):
        self.assertTrue(p.runs)
        for run in p.runs:
            fonts = run._r.rPr.rFonts
            for slot in ["ascii", "hAnsi"]:
                self.assertEqual(fonts.get(qn("w:" + slot)), expected)
                self.assertIsNone(fonts.get(qn("w:" + slot + "Theme")))

    def test_published_example(self):
        self.invoke(self.src, script=ROOT / "examples/make_demo.py")
        doc, report = self.format_doc()
        self.assertEqual(
            (report["after"]["native_subscript"], report["after"]["native_superscript"]), (8, 13)
        )
        self.assertFalse(report["after"]["positions"])
        self.assertEqual(len(report["after"]["check_ascii"]), 1)
        self.assertIn("B12", doc.paragraphs[-1].text)
        self.assertAlmostEqual(doc.sections[0].left_margin.mm, 35.7, delta=0.02)
        self.assertEqual(doc.paragraphs[1].paragraph_format.line_spacing.pt, 20)
        self.assertEqual(doc.paragraphs[1]._p.pPr.ind.get(qn("w:firstLineChars")), "200")
        for j in (0, 2, 5, 7):
            self.check_font(doc.paragraphs[j], HEI)
        self.check_font(doc.paragraphs[1], TIMES)
        self.assertTrue(doc.paragraphs[1].runs[1].font.subscript)
        self.assertEqual(doc.paragraphs[1].runs[1].text, "2")
        self.assertEqual(doc.paragraphs[1].runs[0]._r.rPr.rFonts.get(qn("w:eastAsia")), "宋体")
        self.assertTrue(doc.tables[0].cell(3, 0).paragraphs[0].runs[-1].font.superscript)
        with ZipFile(self.out) as actual, ZipFile(ROOT / "examples/formatted.docx") as expected:
            self.assertEqual(actual.read("word/document.xml"), expected.read("word/document.xml"))

    def test_title_and_english_abstract(self):
        doc = Document()
        doc.add_paragraph("CO₂ Capture", style="Title")
        doc.add_paragraph("Abstract")
        doc.add_paragraph("A study of CO₂.")
        doc.add_paragraph("Keywords: Test; Gas; Flow")
        doc.add_heading("第一章 AI 与 CO₂", level=1)
        doc.add_paragraph("1.1 CFD 模型")
        doc.add_paragraph("模型 CFD 与数据 CO₂")
        for p in doc.paragraphs:
            p.runs[0].font.name = "Calibri"
            p.runs[0]._r.rPr.rFonts.set(qn("w:asciiTheme"), "majorAscii")
        doc.save(self.src)
        d, _ = self.format_doc()
        for j in (0, 4, 5):
            self.check_font(d.paragraphs[j], HEI)
        for j in (1, 2, 3, 6):
            self.check_font(d.paragraphs[j], TIMES)
        self.assertEqual(d.paragraphs[1].text, "ABSTRACT")
        self.assertEqual(d.paragraphs[3].runs[0].text, "KEY WORDS:")
        self.assertEqual(d.paragraphs[4].runs[0].font.size.pt, 16)
        self.assertEqual(d.paragraphs[5].runs[0].font.size.pt, 14)

    def test_only_scripts_and_idempotence(self):
        doc = Document()
        r = doc.add_paragraph().add_run(" CO₂ SO₄²⁻ NH₄⁺ 10⁻³ m²\nB12")
        r.font.name = "Arial"
        r.italic = True
        doc.save(self.src)
        self.invoke("fix", self.src, "-o", self.out)
        p = Document(self.out).paragraphs[0]
        self.assertEqual(p.text, " CO2 SO42− NH4+ 10−3 m2\nB12")
        self.assertEqual([r.text for r in p.runs if r.font.subscript], ["2", "4", "4"])
        self.assertEqual([r.text for r in p.runs if r.font.superscript], ["2−", "+", "−3", "2"])
        self.assertTrue(all(r.italic and r.font.name == "Arial" for r in p.runs))
        second = self.folder / "second.docx"
        self.invoke("fix", self.out, "-o", second)
        self.assertEqual(second.read_bytes(), self.out.read_bytes())

    def test_audit_and_protected_content(self):
        d = Document()
        p = d.add_paragraph("https://example.org/CO₂ 10.1000/H₂O B12 ")
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), " REF test ")
        field.append(p.add_run("O₂")._r)
        p._p.append(field)
        d.sections[0].header.paragraphs[0].add_run("H₂O")
        d.sections[0].footer.paragraphs[0].add_run("m³")
        d.save(self.src)
        before = self.src.read_bytes()
        self.invoke("audit", self.src, "--report", self.report)
        self.assertEqual(before, self.src.read_bytes())
        data = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(data["before"]["protected"], 3)
        self.assertIn("test", data["missing_bookmarks"])
        self.invoke("fix", self.src, "-o", self.out)
        with ZipFile(self.src) as z, ZipFile(self.out) as out:
            self.assertEqual(z.read("word/document.xml"), out.read("word/document.xml"))
        doc = Document(self.out)
        self.assertTrue(doc.sections[0].header.paragraphs[0].runs[1].font.subscript)
        self.assertTrue(doc.sections[0].footer.paragraphs[0].runs[1].font.superscript)

    def test_external_style_overrides(self):
        d = Document()
        d.add_paragraph("A heading in English", style="Title")
        d.add_heading("Methods", 1)
        d.add_paragraph("CO₂ in the sample.").paragraph_format.space_after = Pt(4)
        d.sections[0].header.paragraphs[0].add_run("Example journal")
        d.save(self.src)
        original_width = d.sections[0].page_width
        opts = self.config(
            roles={
                "title": {"latin": "Arial"},
                "body": {"size_pt": 11, "latin": "Georgia", "line_multiple": 1.5},
            }
        )
        doc, report = self.format_doc(*opts)
        self.check_font(doc.paragraphs[0], "Arial")
        self.check_font(doc.paragraphs[1], HEI)
        self.check_font(doc.paragraphs[2], "Georgia")
        self.assertEqual(doc.paragraphs[2].paragraph_format.line_spacing, 1.5)
        self.assertEqual(doc.paragraphs[2].paragraph_format.space_after.pt, 4)
        self.assertEqual(doc.sections[0].page_width, original_width)
        self.assertEqual(doc.sections[0].header.paragraphs[0].text, "Example journal")
        self.assertFalse(report["result_layout"]["paragraph_changes"])
        self.assertEqual(report["layout"]["english_defaults"], {"word/document.xml#p2": HEI})
        second = self.folder / "second.docx"
        self.invoke("format", self.out, *opts, "-o", second)
        self.assertEqual(second.read_bytes(), self.out.read_bytes())

    def test_preserve_template_and_map_paragraph(self):
        doc = Document()
        doc.add_paragraph("Synthetic manuscript").runs[0].font.name = "Georgia"
        doc.add_paragraph("Sample text.")
        doc.save(self.src)
        self.invoke(self.src, "--report", self.cfg, script=SKILL / "scripts/template_info.py")
        info = self.cfg.read_text(encoding="utf-8")
        self.assertNotIn("Synthetic manuscript", info)
        self.assertEqual(json.loads(info)["paragraphs"]["p1"]["runs"][0]["direct"]["latin"], "Georgia")
        d, _ = self.format_doc(
            *self.config(
                use_english_defaults=False,
                paragraph_map={"p1": "title"},
                roles={"title": {"size_pt": 15}},
            )
        )
        self.assertEqual(d.paragraphs[0].runs[0].font.size.pt, 15)
        self.assertEqual(d.paragraphs[0].runs[0].font.name, "Georgia")
        self.assertIsNone(d.paragraphs[1].runs[0].font.name)

    def test_external_columns(self):
        d = Document()
        d.add_paragraph("Testing", style="Title")
        d.add_paragraph("Abstract")
        d.add_paragraph("Sample abstract.")
        d.add_section(WD_SECTION.CONTINUOUS)
        d.add_heading("Methods", 1)
        d.add_paragraph("H₂O in the sample.")
        d.add_heading("References", 1)
        d.add_paragraph("[1] Placeholder for formatting only.")
        d.save(self.src)
        d, report = self.format_doc("--profile", SKILL / "references/journal-example.json")
        self.assertEqual([s._sectPr.find(qn("w:cols")).get(qn("w:num")) for s in d.sections], ["1", "2"])
        self.assertAlmostEqual(d.sections[0].page_width.mm, 215.9, delta=0.02)
        self.assertEqual(d.paragraphs[1].text, "Abstract")
        self.assertEqual(d.paragraphs[-1].paragraph_format.first_line_indent.pt, -12)
        self.assertFalse(report["result_layout"]["section_changes"])
        self.assertEqual(report["profile"]["type"], "external")

    def test_invalid_inputs_never_overwrite(self):
        d = Document()
        d.add_paragraph("Sample CO₂.")
        d.save(self.src)
        initial = self.src.read_bytes()
        self.invoke("fix", self.src, "-o", self.src, success=False)
        self.assertEqual(self.src.read_bytes(), initial)
        for rules in [
            {"page": {"unknown": 1}},
            {"roles": {"body": {"line_pt": 20, "line_multiple": 1}}},
            {"sections": {"2": {"columns": 2}}},
        ]:
            self.invoke("format", self.src, *self.config(**rules), "-o", self.out, success=False)
        self.invoke(
            "format",
            self.src,
            *self.config(page={"columns": 1}),
            "--year",
            2026,
            "-o",
            self.out,
            success=False,
        )
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
