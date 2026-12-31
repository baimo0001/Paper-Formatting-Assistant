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
from figures import canvas, export, paper_style, read_columns, read_xy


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

    def test_default_cycle_and_context_restore(self):
        initial = mpl.rcParams["axes.prop_cycle"]
        with sample_style() as design:
            ax = canvas().subplots()
            lines = [ax.plot([0, 1], [i, i + 1])[0] for i in range(2)]
            self.assertEqual([line.get_color() for line in lines], ["#185fa0", "#ce581b"])
            self.assertEqual([line.get_linestyle() for line in lines], ["-", "--"])
            self.assertFalse(ax.spines["right"].get_visible())
            self.assertFalse(any(line.get_visible() for line in ax.get_ygridlines()))
            self.assertEqual(design.series(4), design.series(4, kind="curve"))
            self.assertEqual(design.series(4)["marker"], "none")
            self.assertEqual(design.series(1, kind="scatter")["linestyle"], "none")
            self.assertEqual(len(set(design.markers)), len(design.colors))
            self.assertEqual(mpl.rcParams["image.cmap"], "viridis")
        self.assertEqual(mpl.rcParams["axes.prop_cycle"], initial)

    def test_monochrome_keeps_line_and_point_distinctions(self):
        with paper_style(latin="DejaVu Serif", east_asia=None, style="mono") as design:
            ax = canvas().subplots()
            for i in range(6):
                spec = design.series(i, kind="line")
                self.assertEqual(len(set(mpl.colors.to_rgb(spec["color"]))), 1)
                ax.plot([0, 1], [i, i], **spec)
            self.assertEqual(len(set(design.linestyles)), 6)
            self.assertEqual(len({line.get_marker() for line in ax.lines}), 6)
            self.assertEqual(mpl.rcParams["image.cmap"], "Greys")
            export(ax.figure, self.stem, formats=("svg",))

    def test_custom_styles_take_precedence(self):
        with paper_style(
            latin="DejaVu Serif",
            east_asia=None,
            style="mono",
            colors=["#7541A9", "#007F73"],
            markers=["D", "^"],
            linestyles=["dashdot", "solid"],
            grid="y",
            linewidth=1.8,
            marker_size=4,
        ) as design:
            ax = canvas().subplots()
            line = ax.plot([0, 1], [0, 1], **design.series(0, kind="line"))[0]
            self.assertEqual(line.get_color(), "#7541a9")
            self.assertEqual(line.get_linestyle(), "-.")
            self.assertEqual(line.get_marker(), "D")
            self.assertEqual(line.get_markersize(), 4)
            self.assertEqual(line.get_linewidth(), 1.8)
            self.assertTrue(all(line.get_visible() for line in ax.get_ygridlines()))
            self.assertFalse(any(line.get_visible() for line in ax.get_xgridlines()))
            self.assertEqual(design.series(1, color="navy")["color"], "navy")
            self.assertEqual(design.series(0), design.series(2))

    def test_weak_contrast_is_reported_without_recoloring(self):
        with (
            self.assertWarnsRegex(UserWarning, "对比"),
            paper_style(latin="DejaVu Serif", east_asia=None, colors=["#FFEEBB"]) as design,
        ):
            self.assertEqual(design.series(0)["color"], "#ffeebb")

    def test_reject_invalid_style(self):
        for kw in (
            {"colors": []},
            {"colors": ["bad-color"]},
            {"colors": ["none"]},
            {"grid": "fake"},
            {"markers": ["invalid"]},
            {"linewidth": -1},
            {"marker_size": 0},
            {"style": "invalid"},
        ):
            with (
                self.subTest(kw=kw),
                self.assertRaises(ValueError),
                paper_style(latin="DejaVu Serif", east_asia=None, **kw),
            ):
                pass

    def test_validate_all_series(self):
        self.data.write_text("t,a,b\n2,1,4\n1,3,5\n1,3,7\n", encoding="utf-8")
        self.assertEqual(read_columns(self.data, "t", ["b", "a"]), ([2, 1, 1], [4, 5, 7], [1, 3, 3]))
        with self.assertRaises(ValueError):
            read_columns(self.data, "t", ["a", "a"])
        self.data.write_text("t,a,b\n2,1,4\n1,3,NaN\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "第 3 行"):
            read_columns(self.data, "t", ["a", "b"])

    def test_multi_csv_cli_custom_legend_and_export(self):
        self.data.write_text("t,a,b\n0,1,2\n1,0.5,0.7\n", encoding="utf-8")
        cmd = [
            sys.executable,
            "-B",
            str(SCRIPTS / "figures.py"),
            str(self.data),
            "--x",
            "t",
            "--y",
            "a",
            "b",
            "--xlabel",
            "t",
            "--ylabel",
            "c",
            "--latin",
            "DejaVu Serif",
            "--east-asia",
            "",
            "--formats",
            "svg",
            "--kind",
            "line",
            "--style",
            "mono",
            "--colors",
            "#7541A9",
            "#007F73",
            "--markers",
            "D",
            "^",
            "--linestyles",
            "dashdot",
            "solid",
            "--out",
            str(self.stem),
            "--labels",
            "Control",
        ]
        bad = subprocess.run(cmd, capture_output=True, check=False)
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(self.stem.with_suffix(".svg").exists())
        subprocess.run([*cmd, "Trial"], capture_output=True, check=True)
        svg = self.stem.with_suffix(".svg").read_text(encoding="utf-8")
        for expected in ["#7541a9", "#007f73", "Control", "Trial", "stroke-dasharray"]:
            self.assertIn(expected, svg)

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
