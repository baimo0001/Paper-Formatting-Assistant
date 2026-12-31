"""Offline checks with synthetic fixtures. The mixed-script check needs the target fonts."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import matplotlib as mpl
from docx import Document
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "paper-formatting-assistant" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from author import add_figure
from figures import canvas, export, paper_style, read_xy


def sample_style():
    return paper_style(latin="DejaVu Serif", east_asia=None, size_pt=9)


class FigureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.data = self.folder / "test.csv"
        self.stem = self.folder / "fig-1"

    def test_csv_preserves_order_and_repeats(self):
        self.data.write_text("t,c\n2,0.5\n0,1\n2,0.51\n", encoding="utf-8-sig")
        self.assertEqual(read_xy(self.data, "t", "c"), ([2, 0, 2], [0.5, 1, 0.51]))

    def test_missing_or_invalid_data_is_not_plotted(self):
        for data in [
            "t,c\n",
            "t,c\n0,\n",
            "t,c\n1,NaN\n",
            "t,c\n2,inf\n",
            "t,t,c\n1,2,3\n",
            "t,x\n1,2\n",
            "t,c\n1,2,3\n",
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.data.write_text(data, encoding="utf-8")
                read_xy(self.data, "t", "c")

    def test_number_of_pixels_and_vector_outputs(self):
        initial = mpl.rcParams["font.family"].copy()
        with sample_style():
            fig = canvas(width_mm=76.2, height_mm=50.8)
            ax = fig.subplots()
            ax.plot([1, 2, 3], [3, 2, 1], color="black")
            ax.set_ylabel(r"CO$_{2}$ / mmol·L$^{-1}$")
            self.assertEqual(ax.yaxis.label.get_fontsize(), 9)
            output = export(fig, self.stem, formats=("png", "pdf", "svg", "tiff"), dpi=200)
        self.assertEqual(initial, mpl.rcParams["font.family"])
        for fmt in ["png", "tiff"]:
            with Image.open(output[fmt]) as im:
                self.assertEqual(im.size, (600, 400))
                self.assertAlmostEqual(im.info["dpi"][0], 200, delta=0.05)
        self.assertTrue(output["pdf"].read_bytes().startswith(b"%PDF"))
        self.assertIn("<path", output["svg"].read_text(encoding="utf-8"))
        self.assertNotIn("<image", output["svg"].read_text(encoding="utf-8"))

    def test_no_replace(self):
        original = self.stem.with_suffix(".pdf")
        original.write_bytes(b"original")
        with sample_style(), self.assertRaises(FileExistsError):
            export(canvas(), self.stem)
        self.assertFalse(self.stem.with_suffix(".png").exists())
        self.assertEqual(original.read_bytes(), b"original")

    def test_mixed_script_and_chemical_formula(self):
        try:
            with paper_style():
                fig = canvas()
                ax = fig.subplots()
                label = r"CO$_{2}$浓度 / (mmol·L$^{-1}$)"
                ax.set_ylabel(label)
                out = export(fig, self.stem, formats=("svg", "png"), dpi=120)
        except ValueError as exc:
            if "找不到字体" in str(exc):
                self.skipTest(str(exc))
            raise
        self.assertEqual(ax.get_ylabel(), label)
        svg = out["svg"].read_text(encoding="utf-8")
        self.assertIn("SimSun-", svg)
        self.assertIn("TimesNewRoman", svg)

    def test_reject_special_character_and_missing_font(self):
        with (
            self.assertRaises(ValueError),
            paper_style(latin="Nonexistent Manuscript Font 987", east_asia=None),
        ):
            pass
        with sample_style():
            fig = canvas()
            fig.subplots().set_xlabel("CO₂")
            with self.assertRaisesRegex(ValueError, "MathText"):
                export(fig, self.stem)
        self.assertFalse(list(self.folder.iterdir()))

    def test_csv_cli(self):
        self.data.write_text("t,c\n0,1\n1,0.5\n", encoding="utf-8")
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS / "figures.py"),
                str(self.data),
                "--x",
                "t",
                "--y",
                "c",
                "--kind",
                "line",
                "--xlabel",
                "t / min",
                "--ylabel",
                r"CO$_{2}$",
                "--latin",
                "DejaVu Serif",
                "--east-asia",
                "",
                "--formats",
                "png",
                "--dpi",
                "125",
                "--out",
                str(self.stem),
            ],
            capture_output=True,
            check=True,
        )
        self.assertTrue(self.stem.with_suffix(".png").is_file())
        self.assertFalse(self.stem.with_suffix(".pdf").exists())

    def test_word_image_and_caption_survive_format(self):
        with sample_style():
            fig = canvas(85, 40)
            ax = fig.subplots()
            ax.set_axis_off()
            ax.annotate("in", (0.8, 0.5), (0.1, 0.5), arrowprops={"arrowstyle": "->"})
            path = export(fig, self.stem, formats=("png",), dpi=160)["png"]
        d = Document()
        d.add_heading("第一章　示例", 1)
        add_figure(d, path, "图1-1　CO_{2} 流向", width_mm=85, alt="gas flow")
        src = self.folder / "source.docx"
        dst = self.folder / "result.docx"
        d.save(src)
        subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "paper.py"), "format", str(src), "-o", str(dst)],
            capture_output=True,
            check=True,
        )
        d = Document(dst)
        self.assertEqual(len(d.inline_shapes), 1)
        self.assertAlmostEqual(d.inline_shapes[0].width.mm, 85, delta=0.01)
        self.assertEqual(d.inline_shapes[0]._inline.docPr.get("descr"), "gas flow")
        self.assertTrue(d.paragraphs[-2].paragraph_format.keep_with_next)
        self.assertEqual(d.paragraphs[-1].text, "图1-1　CO2 流向")
        self.assertTrue(d.paragraphs[-1].runs[1].font.subscript)
        with ZipFile(dst) as z:
            self.assertEqual(z.read("word/media/image1.png"), path.read_bytes())


if __name__ == "__main__":
    unittest.main()
