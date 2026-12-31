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
from lxml import etree as E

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
        headings = [p for p in doc.paragraphs if p.style.name.startswith("Heading ")]
        self.assertEqual(len(headings), 4)
        for p in headings:
            self.check_font(p, HEI)
        self.assertEqual([p.text for p in doc.paragraphs].count(""), 2)
        self.assertEqual(len(report["layout"]["table_gap_changes"]), 2)
        self.assertEqual(report["result_layout"]["table_gap_changes"], [])
        self.check_font(doc.paragraphs[1], TIMES)
        self.assertTrue(doc.paragraphs[1].runs[1].font.subscript)
        self.assertEqual(doc.paragraphs[1].runs[1].text, "2")
        self.assertEqual(doc.paragraphs[1].runs[0]._r.rPr.rFonts.get(qn("w:eastAsia")), "宋体")
        self.assertTrue(doc.tables[0].cell(3, 0).paragraphs[0].runs[-1].font.superscript)
        with ZipFile(self.out) as actual, ZipFile(ROOT / "examples/formatted.docx") as expected:
            for part in ("word/document.xml", "word/styles.xml", "word/stylesWithEffects.xml"):
                self.assertEqual(actual.read(part), expected.read(part))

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

    def test_black_titles_keep_styles_and_clear_theme_overrides(self):
        d = Document()
        d.add_heading("研究题名", 0)
        d.add_paragraph("副标题 CO₂", style="Subtitle")
        for level in range(1, 10):
            d.add_heading("蓝色主题下的标题", level)
        d.add_paragraph("表1-1　单位", style="Caption")
        for p in d.paragraphs:
            rp = p.runs[0]._r.get_or_add_rPr()
            color = OxmlElement("w:color")
            for key, value in {"val": "3366FF", "themeColor": "accent1", "themeTint": "AA"}.items():
                color.set(qn("w:" + key), value)
            rp.append(color)
            rp.append(OxmlElement("w14:textFill"))
        d.save(self.src)
        source_styles = [p.style.style_id for p in d.paragraphs]
        doc, report = self.format_doc()
        self.assertEqual(source_styles, [p.style.style_id for p in doc.paragraphs])
        self.assertEqual(len(report["layout"]["heading_color_changes"]), len(source_styles))
        self.assertFalse(report["result_layout"]["heading_color_changes"])
        for p in doc.paragraphs:
            for props in [p._p.pPr.find(qn("w:rPr")), *[r._r.rPr for r in p.runs]]:
                self.assertIsNone(props.find(qn("w14:textFill")))
                self.assertEqual(dict(props.find(qn("w:color")).attrib), {qn("w:val"): "000000"})
        with ZipFile(self.out) as package:
            for name in ("word/styles.xml", "word/stylesWithEffects.xml"):
                styles = E.fromstring(package.read(name))
                for sid in [*source_styles, "TitleChar", "Heading1Char", "TOCHeading"]:
                    style = styles.find(f"./{qn('w:style')}[@{qn('w:styleId')}='{sid}']")
                    color = style.find(qn("w:rPr") + "/" + qn("w:color"))
                    self.assertEqual(dict(color.attrib), {qn("w:val"): "000000"}, sid)
                edge = styles.find(f"./{qn('w:style')}[@{qn('w:styleId')}='Title']/.//{qn('w:bottom')}")
                self.assertEqual(edge.get(qn("w:color")), "000000")
                self.assertIsNone(edge.get(qn("w:themeColor")))
        self.assertTrue(doc.paragraphs[1].runs[-1].font.subscript)

    def test_table_gaps_outside_caption_and_notes(self):
        d = Document()
        d.add_heading("第一章　单位", 1)
        d.add_paragraph("正文甲。")
        d.add_paragraph("表1-1　单位", style="Caption")
        d.add_table(2, 2).cell(0, 0).text = "时间"
        d.add_paragraph("注：时间以秒计。")
        d.add_paragraph("a) 数值取整。")
        d.add_paragraph("正文乙。")
        d.add_table(2, 2).cell(0, 0).text = "流量"
        d.add_paragraph("正文丙。")
        d.save(self.src)
        doc, report = self.format_doc()
        self.assertEqual(len(report["layout"]["table_gap_changes"]), 4)
        self.assertEqual(report["result_layout"]["table_gap_changes"], [])
        layout = [
            ("table" if x.tag == qn("w:tbl") else x.text)
            for x in doc._element.body
            if x.tag in (qn("w:p"), qn("w:tbl"))
        ]
        self.assertEqual(
            layout,
            [
                "第一章　单位",
                "正文甲。",
                "",
                "表1-1　单位",
                "table",
                "注：时间以秒计。",
                "a) 数值取整。",
                "",
                "正文乙。",
                "",
                "table",
                "",
                "正文丙。",
            ],
        )
        for p in doc.paragraphs[1:]:
            fmt = p.paragraph_format
            self.assertEqual((fmt.space_before.pt, fmt.space_after.pt), (0, 0))
            self.assertEqual(fmt.line_spacing.pt, 20)
            if p.text.startswith("表"):
                self.assertTrue(fmt.keep_with_next)
        self.assertEqual(len(doc.tables[0].cell(0, 0).paragraphs), 1)
        again = self.folder / "second.docx"
        self.invoke("format", self.out, "-o", again)
        self.assertEqual(self.out.read_bytes(), again.read_bytes())

    def test_existing_spaces_and_breaks(self):
        d = Document()
        d.add_paragraph("正文甲。")
        d.add_paragraph()
        d.add_paragraph()
        d.add_paragraph("表 1　参数", style="Caption")
        d.add_table(2, 2)
        d.add_paragraph().paragraph_format.space_before = Pt(12)
        d.add_paragraph("正文乙。")
        d.add_page_break()
        d.add_table(2, 2)
        d.add_paragraph("下一节", style="Heading 2")
        d.save(self.src)
        doc, report = self.format_doc("--body")
        self.assertEqual(
            [item["existing_lines"] for item in report["layout"]["table_gap_changes"]], [2, 1]
        )
        self.assertEqual(len(doc.paragraphs), 7)
        self.assertEqual(doc.paragraphs[1].paragraph_format.line_spacing.pt, 20)
        self.assertEqual(doc.paragraphs[3].paragraph_format.space_before.pt, 0)
        self.assertEqual(len(doc._element.findall(".//" + qn("w:br"))), 1)
        self.assertEqual(doc.paragraphs[-1].paragraph_format.space_before.pt, 21)

    def test_no_layout_edits_in_audit_or_fix(self):
        d = Document()
        d.add_heading("第一章　单位", 1)
        d.add_paragraph("正文。")
        d.add_table(2, 2)
        d.add_paragraph("正文。")
        d.save(self.src)
        before = self.src.read_bytes()
        self.invoke("audit", self.src, "--report", self.report)
        self.assertEqual(before, self.src.read_bytes())
        layout = json.loads(self.report.read_text(encoding="utf-8"))["layout"]
        self.assertEqual(len(layout["table_gap_changes"]), 2)
        self.assertEqual(layout["heading_color_changes"], ["word/document.xml#p1"])
        self.invoke("fix", self.src, "-o", self.out)
        self.assertEqual(before, self.out.read_bytes())

    def test_journal_can_override_heading_color_and_table_spacing(self):
        d = Document()
        d.add_heading("论文题名", 0)
        d.add_heading("研究方法", 1)
        d.add_paragraph("正文。")
        d.add_table(2, 2)
        d.add_paragraph("正文。")
        d.save(self.src)
        opts = self.config(roles={"h1": {"color": "AB5511"}, "body": {"before_pt": 4, "after_pt": 6}})
        doc, report = self.format_doc(*opts)
        self.assertEqual(str(doc.paragraphs[0].runs[0].font.color.rgb), "000000")
        self.assertEqual(str(doc.paragraphs[1].runs[0].font.color.rgb), "AB5511")
        self.assertEqual(len(doc.paragraphs), 4)
        self.assertEqual(doc.paragraphs[2].paragraph_format.space_after.pt, 6)
        self.assertEqual(doc.paragraphs[3].paragraph_format.space_before.pt, 4)
        self.assertFalse(report["result_layout"]["paragraph_changes"])

    def test_chapter_numbering_color_and_protected_text(self):
        d = Document()
        h = d.add_heading("第一章　研究方法", 1)
        link = OxmlElement("w:hyperlink")
        link.set(qn("w:anchor"), "source")
        link.append(h.add_run("（链接）")._r)
        h._p.append(link)
        lvl = d.part.numbering_part.element.find(".//" + qn("w:lvl"))
        sid = lvl.find(qn("w:pStyle"))
        if sid is None:
            sid = OxmlElement("w:pStyle")
            lvl.find(qn("w:numFmt")).addnext(sid)
        sid.set(qn("w:val"), "Heading1")
        rp = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "4472C4")
        color.set(qn("w:themeColor"), "accent1")
        rp.append(color)
        lvl.append(rp)
        d.save(self.src)
        doc, report = self.format_doc()
        self.assertEqual(report["result_layout"]["protected_headings"], ["word/document.xml#p1"])
        self.assertEqual(doc.paragraphs[0]._p.find(qn("w:hyperlink")).get(qn("w:anchor")), "source")
        out = doc.part.numbering_part.element.find(
            ".//" + qn("w:lvl") + "/" + qn("w:rPr") + "/" + qn("w:color")
        )
        self.assertEqual(dict(out.attrib), {qn("w:val"): "000000"})

    def test_table_note_marker_and_chapter_caption(self):
        d = Document()
        d.add_paragraph("正文甲。")
        d.add_paragraph("表1-1流量单位", style="Caption")
        d.add_table(2, 2)
        p = d.add_paragraph()
        p.add_run("a").font.superscript = True
        p.add_run("流量按标准状态计。")
        d.add_paragraph("正文乙。")
        d.save(self.src)
        doc, _ = self.format_doc("--body")
        self.assertEqual(
            [p.text for p in doc.paragraphs],
            ["正文甲。", "", "表1-1　流量单位", "a流量按标准状态计。", "", "正文乙。"],
        )
        self.assertTrue(doc.paragraphs[3].runs[0].font.superscript)
        self.assertEqual(doc.paragraphs[2].runs[0].font.size.pt, 10.5)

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
