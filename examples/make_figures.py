"""Reproduce a one-page Word example with two Python figures. No measured data."""

import argparse
import math
import subprocess
import sys
from pathlib import Path

from docx import Document
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

SCRIPTS = Path(__file__).resolve().parents[1] / "paper-formatting-assistant" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from author import add_figure, frac, math_inline, term, write
from figures import canvas, export, paper_style

# Assumptions for a purely analytical illustration. Time in min, volume in L.
VOLUME = 10.0
C0 = 1.0
FLOWS = (1.0, 2.0)


def concentration(t, q):
    return C0 * math.exp(-q * t / VOLUME)


def schematic(design):
    fig = canvas(146.6, 43, layout="none")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 146.6), ylim=(0, 43), aspect="equal")
    ax.axis("off")
    ink = "#263D4A"
    water = design.colors[0]
    solution = design.colors[2]

    def line(xs, ys, width, color=ink):
        ax.plot(xs, ys, color=color, linestyle="solid", lw=width, solid_joinstyle="round")

    def arrow(start, end, color):
        ax.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="-|>",
                shrinkA=0,
                shrinkB=0,
                mutation_scale=12,
                lw=1.35,
                color=color,
            )
        )

    # A section through a constant-volume stirred tank. Distances are in page millimetres.
    ax.add_patch(Rectangle((46, 4), 54, 22, facecolor="#E3F3F3", edgecolor="none"))
    line([46, 100], [26, 26], 0.8, solution)
    line([46, 46, 100, 100], [33, 4, 4, 33], 1.2)
    ax.add_patch(Rectangle((68, 33), 10, 8, facecolor="#ECF0F3", edgecolor=ink, lw=1.0))
    line([73, 73], [33, 12], 1.2)
    for direction in (-1, 1):
        blade = [(73 + direction * x, y) for x, y in [(0, 11), (0, 13), (8, 14.5), (8, 11.5)]]
        ax.add_patch(Polygon(blade, color=ink, linewidth=0))
    # Inlet and outlet. The fill and outlet use the same hue for the well-mixed solution.
    line([14, 55, 55], [37, 37, 33], 1.35, water)
    arrow((55, 33.2), (55, 27.3), water)
    arrow((100, 11), (132, 11), solution)
    ax.text(30, 28, "清水入口", ha="center")
    ax.text(30, 20, r"$Q$,  $c_{\mathrm{in}}=0$", ha="center")
    ax.text(116, 24, "溶液出口", ha="center")
    ax.text(116, 16, r"$Q$,  $c(t)$", ha="center")
    ax.text(73, 37, "M", ha="center", va="center", size=10)
    ax.text(59.5, 18.5, rf"$V={VOLUME:g}$ L", ha="center")
    ax.text(87, 18.5, r"$c(t)$", ha="center")
    return fig


def draw_model(ax, design, *, compact=False):
    times = [i / 10 for i in range(301)]
    for i, q in enumerate(FLOWS):
        concentrations = [concentration(t, q) for t in times]
        ax.plot(times, concentrations, **design.series(i), label=rf"$Q = {q:g}$ L·min$^{{-1}}$")
    ax.set(
        xlim=(0, 30),
        ylim=(0, 1.03),
        xticks=list(range(0, 31, 10 if compact else 5)),
        yticks=[i / 5 for i in range(6)],
        xlabel=r"时间 $t$ / min",
    )
    ax.legend(loc="upper right", handlelength=2.3 if compact else 3.2, borderaxespad=0.3)


def curves(design):
    fig = canvas(146.6, 69)
    ax = fig.subplots()
    draw_model(ax, design)
    ax.set_ylabel(r"示踪剂浓度 $c$ / (mmol·L$^{-1}$)")
    # Highlight the two calculated values discussed below the figure.
    t = 10
    values = [concentration(t, q) for q in FLOWS]
    ax.vlines(t, 0, max(values), color="#797979", lw=0.7, linestyles="dotted")
    for i, value in enumerate(values):
        ax.plot(
            [t], [value], **design.series(i, kind="scatter"), markerfacecolor="white", markeredgewidth=1.1
        )
        ax.annotate(
            f"{value:.3f}", (t, value), xytext=(7, 2), textcoords="offset points", ha="left", va="bottom"
        )
    return fig


def comparison():
    # Each panel uses identical data and scales. The third applies explicit overrides.
    variants = [
        ("默认配色", {}),
        ("黑白印刷", {"style": "mono"}),
        (
            "自定义配色",
            {"colors": ["#7541A9", "#007F73"], "linestyles": ["dashdot", "solid"], "grid": "y"},
        ),
    ]
    fig = canvas(206, 70)
    fig.get_layout_engine().set(w_pad=0.09, h_pad=0.09, wspace=0.09)
    panels = fig.subplots(1, 3, sharey=True)
    for key, ax, (title, options) in zip("abc", panels, variants, strict=True):
        with paper_style(size_pt=9, **options) as design:
            if "grid" in options:
                ax.grid(True, axis=options["grid"])
            draw_model(ax, design, compact=True)
            ax.set_title(key, loc="left", size=11, weight="bold", pad=7)
            ax.set_title(title, size=10.5, pad=7)
    panels[0].set_ylabel(r"浓度 $c$ / (mmol·L$^{-1}$)")
    return fig


def make_demo(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with paper_style() as design:
        fl = export(schematic(design), folder / "fig-1-1", formats=("png", "pdf", "svg"))
        gr = export(curves(design), folder / "fig-1-2", formats=("png", "pdf", "svg"))
    with paper_style(size_pt=9):
        export(comparison(), folder / "style-comparison", dpi=210)
    doc = Document()
    doc.core_properties.author = ""
    doc.core_properties.title = "恒容混合槽中示踪剂的洗出过程"
    doc.core_properties.comments = ""
    doc.styles["Heading 1"].font.bold = False
    doc.add_heading("第一章　恒容混合槽中示踪剂的洗出过程", level=1)
    p = doc.add_paragraph()
    p.add_run(f"设槽内有 {VOLUME:g} L 溶液，示踪剂初始浓度 ")
    math_inline(p, term("c", "0"))
    write(
        p,
        f" 为 {C0:g} mmol·L^{{−1}}。如图1-1 所示，向槽内连续通入清水，同时以相同流量排出溶液。假设槽内始终混合均匀，示踪剂不发生反应。",
    )
    add_figure(
        doc,
        fl["png"],
        "图1-1　恒容混合槽的进出流示意图",
        alt="左侧清水流入搅拌槽，右侧溶液等流量排出，槽内体积保持 10 L。",
    )
    p = doc.add_paragraph("由物料衡算可得 ")
    math_inline(
        p,
        term("c"),
        term("(", upright=True),
        term("t"),
        term(")=", upright=True),
        term("c", "0"),
        term("exp", upright=True),
        term("(−", upright=True),
        frac(term("Qt"), term("V")),
        term(")", upright=True),
    )
    p.add_run("。其中，")
    for name, tail in [
        ("Q", " 为体积流量，"),
        ("V", " 为液体体积，"),
        ("t", " 为冲洗时间。图1-2 为理论曲线，空心标记表示冲洗 10 min 时的计算值。参数仅用于演示。"),
    ]:
        math_inline(p, term(name))
        p.add_run(tail)
    add_figure(
        doc,
        gr["png"],
        "图1-2　两种流量下示踪剂浓度随时间的变化",
        alt="两条曲线均从初始浓度 1 开始指数下降。流量较大时浓度下降更快。",
    )
    p = doc.add_paragraph()
    a, b = FLOWS
    write(
        p,
        f"冲洗 10 min 后，流量为 {a:g} L·min^{{−1}} 时，示踪剂浓度约为 {concentration(10, a):.3f} mmol·L^{{−1}}。"
        f"将流量增至 {b:g} L·min^{{−1}}，相同时间内浓度降至约 {concentration(10, b):.3f} mmol·L^{{−1}}。",
    )
    doc.save(folder / "draft.docx")
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(SCRIPTS / "paper.py"),
            "format",
            str(folder / "draft.docx"),
            "-o",
            str(folder / "demo.docx"),
            "--report",
            str(folder / "check.json"),
        ],
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="新目录，拒绝覆盖已有结果")
    make_demo(parser.parse_args().output)
