"""Disposable mixed-layout fixtures. No private documents or network access."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "paper-formatting-assistant/scripts"
PAPER = SCRIPTS / "paper.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src, self.out = (self.root / f"{name}.docx" for name in ("source", "result"))
        self.report = self.root / "check.json"
        self.image = self.root / "chart.png"
        Image.new("RGB", (160, 40), "white").save(self.image)

    def invoke(self, *args, code=0, script=PAPER):
        result = subprocess.run(
            [sys.executable, "-B", str(script), *map(str, args)],
            cwd=self.root,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, code, result.stderr or result.stdout)
        return result

    def read(self):
        return json.loads(self.report.read_text(encoding="utf-8"))

    def format(self, doc, *args):
        doc.save(self.src)
        original = self.src.read_bytes()
        self.invoke("format", self.src, "-o", self.out, "--report", self.report, *args)
        self.assertEqual(self.src.read_bytes(), original)
        again = self.root / "again.docx"
        self.invoke("format", self.out, "-o", again, *args)
        self.assertEqual(self.out.read_bytes(), again.read_bytes())
        return Document(self.out), self.read()

    def test_index_before_first_heading(self):
        doc = Document()
        doc.add_heading("学习指南", 0)
        doc.add_paragraph("从下表查找对应章节。")
        doc.add_paragraph("表 1-1　索引")
        doc.add_table(rows=2, cols=2)
        doc.add_heading("第一章　试验", 1)
        doc.add_paragraph("Sample.")
        _, report = self.format(doc)
        self.assertEqual(report["layout"]["roles"]["tbl"], 1)
        self.assertEqual(len(report["layout"]["table_gap_changes"]), 1)
        self.assertFalse(report["review"]["unresolved"])
        self.assertFalse(report["review"]["render_checked"])

    def test_cover_with_table_is_preserved(self):
        doc = Document()
        doc.add_heading("学位论文", 0)
        doc.add_paragraph("指导教师")
        doc.add_paragraph("表1-1　登记信息")
        doc.add_table(rows=2, cols=2).cell(0, 0).text = "封面"
        doc.add_heading("第一章　方法", 1)
        out, report = self.format(doc)
        self.assertEqual(report["layout"]["omitted_tables"], 1)
        self.assertEqual(out.tables[0].cell(0, 0).text, "封面")
        self.assertNotIn("tbl", report["layout"]["roles"])
        self.assertTrue(report["review"]["unresolved"]["omitted_tables"])

    def test_inherited_style_and_one_bad_run(self):
        doc = Document()
        p = doc.add_heading("第 1 节　ABC", 1)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.runs[0].font.size = Pt(17)
        body = doc.styles.add_style("TextBlock", WD_STYLE_TYPE.PARAGRAPH)
        body.base_style = doc.styles["Normal"]
        body.paragraph_format.line_spacing = Pt(20)
        body.paragraph_format.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
        body.paragraph_format.space_after = Pt(3)
        body.font.name = "Times New Roman"
        body.font.size = Pt(12)
        q = doc.add_paragraph("ABC ", style=body)
        q.add_run("bad").font.name = "Arial"
        out, report = self.format(doc)
        h, b = report["layout"]["typography"]
        self.assertEqual(h["changes"]["size_pt"], [17, 16])
        self.assertEqual(h["changes"]["align"], ["left", "center"])
        self.assertEqual(b["changes"]["line"][0], ["atLeast", 20])
        self.assertEqual(b["changes"]["after_pt"][0], 3)
        self.assertEqual(b["changes"]["ascii"], ["Arial", "Times New Roman"])
        self.assertEqual(b["changes"]["first_line_chars"], [0, 2])
        self.assertEqual(out.paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertFalse(report["result_layout"]["typography"])
        self.invoke("audit", self.src, "--strict", code=1)
        self.invoke("audit", self.out, "--strict")

    def test_heading_ranges_and_english_font_aliases(self):
        doc = Document()
        h = doc.add_heading("第一章　Data", 1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.space_before = Pt(30)
        h.paragraph_format.space_after = Pt(36)
        r = h.runs[0]
        r.font.size = Pt(16)
        r.font.name = "SimHei"
        r._r.rPr.rFonts.set(qn("w:eastAsia"), "SimHei")
        doc.save(self.src)
        self.invoke("audit", self.src, "--report", self.report)
        self.assertFalse(self.read()["layout"]["typography"])

    def test_caption_styles_and_body_references(self):
        doc = Document()
        style = doc.styles.add_style("NotesCaption", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Caption"]
        doc.add_heading("第一章　示例", 1)
        for caption in ("图 1-1　曲线说明。", "图 2　名称", "Figure 3. Test"):
            doc.add_paragraph("前文")
            doc.add_picture(str(self.image), width=Mm(60))
            doc.add_paragraph(caption, style).runs[0].font.color.rgb = RGBColor(20, 80, 210)
            doc.add_paragraph("图 1-1 说明如何读图。")
        out, report = self.format(doc, "--handout")
        self.assertEqual(report["layout"]["roles"]["fc"], 3)
        self.assertEqual(report["layout"]["roles"]["body"], 6)
        self.assertEqual(len(report["layout"]["figure_gap_changes"]), 6)
        for p in out.paragraphs:
            if p.style.name == "NotesCaption":
                self.assertEqual(p.paragraph_format.space_after.pt, 20)
                self.assertEqual(str(p.runs[0].font.color.rgb), "000000")
        self.assertFalse(report["review"]["unresolved"])

    def test_handout_preserves_page_geometry_and_native_math(self):
        doc = Document()
        doc.sections[0].left_margin = Mm(20)
        h = doc.add_heading("第 1 题　AI", 1)
        h.runs[0].font.size = Pt(17)
        h.paragraph_format.page_break_before = True
        doc.add_paragraph("正文 CO₂")
        doc.add_paragraph("表 1-1　摘要")
        doc.add_table(2, 2)
        doc.add_paragraph("后文")
        p = doc.add_paragraph()
        om = OxmlElement("m:oMath")
        r = OxmlElement("m:r")
        t = OxmlElement("m:t")
        t.text = "x"
        r.append(t)
        om.append(r)
        p._p.append(om)
        out, report = self.format(doc, "--handout")
        self.assertEqual(report["profile"]["type"], "handout")
        self.assertEqual(report["result_layout"]["math_objects"], 1)
        self.assertAlmostEqual(out.sections[0].left_margin.mm, 20, delta=0.02)
        self.assertEqual(out.paragraphs[0].runs[0].font.size.pt, 17)
        self.assertTrue(out.paragraphs[0].paragraph_format.page_break_before)
        self.assertTrue(out.paragraphs[1].runs[-1].font.subscript)
        self.assertEqual(out.paragraphs[2].paragraph_format.line_spacing.pt, 20)
        self.assertEqual(report["result_layout"]["roles"]["blank"], 2)
        self.invoke("audit", self.src, "--handout", "--profile", "test.json", code=2)
        self.invoke("format", self.src, "--handout", "--year", "2026", "-o", "bad.docx", code=2)

    def test_fit_grid_span_image_and_equation_tabs(self):
        doc = Document()
        doc.add_heading("第一章　图表", 1)
        table = doc.add_table(2, 3)
        table.autofit = False
        for col in table.columns:
            col.width = Mm(65)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "合并"
        doc.add_picture(str(self.image), width=Mm(184))
        doc.add_paragraph("图 1-1　分布")
        eq = doc.add_paragraph()
        tabs = eq.paragraph_format.tab_stops
        tabs.add_tab_stop(Mm(90), WD_TAB_ALIGNMENT.CENTER)
        tabs.add_tab_stop(Mm(180), WD_TAB_ALIGNMENT.RIGHT)
        eq._p.append(OxmlElement("m:oMath"))
        eq.add_run("\t(1-1)")
        out, report = self.format(doc)
        self.assertCountEqual(
            [v["kind"] for v in report["width_adjustments"]],
            ["table", "picture", "equation_tabs"],
        )
        self.assertFalse(report["result_layout"]["width_changes"])
        cols = out.tables[0].columns
        self.assertAlmostEqual(sum(c.width.mm for c in cols), 146.6, delta=0.03)
        self.assertAlmostEqual(
            out.tables[0].cell(0, 0).width.mm,
            cols[0].width.mm + cols[1].width.mm,
            delta=0.03,
        )
        shape = out.inline_shapes[0]
        self.assertAlmostEqual(shape.width.mm, 146.6, delta=0.03)
        self.assertAlmostEqual(shape.width / shape.height, 4, places=4)
        self.assertEqual(shape._inline.get("distL"), "0")
        self.assertAlmostEqual(
            out.paragraphs[-1].paragraph_format.tab_stops[1].position.mm,
            146.6,
            delta=0.03,
        )
        with ZipFile(self.src) as a, ZipFile(self.out) as b:
            self.assertEqual(a.read("word/media/image1.png"), b.read("word/media/image1.png"))

    def test_short_equation_numbers(self):
        doc = Document()
        for label in ["(1)", "（2）", "(3.1)", "(A-2)"]:
            eq = doc.add_paragraph()
            tabs = eq.paragraph_format.tab_stops
            tabs.add_tab_stop(Mm(90), WD_TAB_ALIGNMENT.CENTER)
            tabs.add_tab_stop(Mm(180), WD_TAB_ALIGNMENT.RIGHT)
            eq._p.append(OxmlElement("m:oMath"))
            eq.add_run("\t" + label)
        out, report = self.format(doc, "--handout")
        self.assertEqual(report["layout"]["roles"]["eq"], 4)
        self.assertEqual(len(report["width_adjustments"]), 4)
        self.assertEqual(out.paragraphs[0].text.strip(), "(1)")

    def test_handout_two_columns(self):
        doc = Document()
        doc.sections[0]._sectPr.find(qn("w:cols")).set(qn("w:num"), "2")
        doc.add_picture(str(self.image), width=Mm(100))
        out, _ = self.format(doc, "--handout")
        section = out.sections[0]
        width = (section.page_width.pt - section.left_margin.pt - section.right_margin.pt - 36) / 2
        self.assertAlmostEqual(out.inline_shapes[0].width.pt, width, delta=0.1)

    def test_protected_layout_and_external_rules(self):
        doc = Document()
        doc.add_heading("第一章　标题", 1)
        tbl = doc.add_table(2, 2)
        tbl._tbl.tblPr.append(OxmlElement("w:tblpPr"))
        doc.add_picture(str(self.image), width=Mm(180))
        doc.save(self.src)
        self.invoke("audit", self.src, "--strict", "--report", self.report, code=1)
        self.assertTrue(self.read()["layout"]["width_changes"][0]["manual"])
        profile = self.root / "journal.json"
        profile.write_text(
            json.dumps({"name": "custom", "roles": {"h1": {"size_pt": 18, "color": "123456"}}})
        )
        self.invoke("format", self.src, "--profile", profile, "-o", self.out)
        out = Document(self.out)
        self.assertEqual(str(out.paragraphs[0].runs[0].font.color.rgb), "123456")
        self.assertAlmostEqual(out.inline_shapes[0].width.mm, 180, delta=0.02)

    def test_missing_target_and_numeric_label(self):
        doc = Document()
        p = doc.add_paragraph("索引")
        link = OxmlElement("w:hyperlink")
        link.set(qn("w:anchor"), "lost")
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = "03"
        r.append(t)
        link.append(r)
        p._p.append(link)
        doc.save(self.src)
        self.invoke("audit", self.src, "--handout", "--report", self.report, "--strict", code=1)
        self.assertEqual(self.read()["layout"]["numeric_links"], 1)
        self.assertIn("lost", self.read()["missing_bookmarks"])

    def test_render_guard_and_stale_label(self):
        from reportlab.pdfgen.canvas import Canvas

        doc = Document()
        doc.add_paragraph("Sample text")
        p = doc.add_paragraph()
        link = OxmlElement("w:hyperlink")
        link.set(qn("w:anchor"), "destination")
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = "01"
        r.append(t)
        link.append(r)
        p._p.append(link)
        doc.save(self.src)
        pdf = self.root / "render.pdf"
        c = Canvas(str(pdf), pagesize=(612, 792))
        c.drawString(130, 680, "Sample text")
        c.drawString(130, 610, "01")
        c.linkRect("", "destination", (128, 606, 152, 626), relative=0)
        c.showPage()
        c.bookmarkPage("destination")
        c.drawString(130, 650, "Destination")
        c.save()
        self.invoke(
            self.src,
            pdf,
            "--expect-pages",
            "1",
            "--report",
            self.report,
            script=SCRIPTS / "check_pages.py",
            code=1,
        )
        issues = self.read()["issues"]
        self.assertEqual({i["kind"] for i in issues}, {"page_link", "sparse_page", "page_count"})
        link_issue = next(i for i in issues if i["kind"] == "page_link")
        self.assertEqual(link_issue["target"], 2)
        self.assertEqual(link_issue["display"], 1)
