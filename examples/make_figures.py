"""Reproduce a one-page Word example with two Python figures. No measured data."""

import argparse
import math
import subprocess
import sys
from pathlib import Path

from docx import Document
from matplotlib.patches import FancyArrowPatch, Rectangle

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


def schematic():
    fig = canvas(146.6, 43, layout="none")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 146.6), ylim=(0, 43), aspect="equal")
    ax.axis("off")

    def line(xs, ys, **kw):
        ax.plot(xs, ys, color="black", solid_capstyle="round", **kw)

    def arrow(start, end):
        ax.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="-|>",
                shrinkA=0,
                shrinkB=0,
                mutation_scale=11,
                lw=1.2,
                color="black",
            )
        )

    # Tank, liquid surface, stirrer and inlet / outlet. Coordinates are millimetres.
    ax.add_patch(Rectangle((46, 4), 54, 22, facecolor="#f0f0f0", edgecolor="none"))
    line([46, 46, 100, 100], [33, 4, 4, 33], lw=1.25)
    line([46, 100], [26, 26], lw=0.75)
    ax.add_patch(Rectangle((69, 34), 8, 7, fill=False, lw=1))
    line([73, 73], [34, 12], lw=1.0)
    line([65, 73, 81], [14, 12, 14], lw=1.8)
    line([15, 55, 55], [37, 37, 32], lw=1.2)
    arrow((55, 33), (55, 27.5))
    arrow((100, 11), (132, 11))
    ax.text(30.5, 28, "清水入口", ha="center")
    ax.text(30.5, 20, r"$Q$,  $c_{\mathrm{in}}=0$", ha="center")
    ax.text(115.5, 24, "溶液出口", ha="center")
    ax.text(115.5, 16, r"$Q$,  $c(t)$", ha="center")
    ax.text(73, 37.4, "M", ha="center", va="center", size=10)
    ax.text(59.5, 18.8, rf"$V={VOLUME:g}$ L", ha="center")
    ax.text(87, 18.8, r"$c(t)$", ha="center")
    return fig


def curves():
    fig = canvas(146.6, 69)
    ax = fig.subplots()
    times = [i / 10 for i in range(301)]
    for q, ls in zip(FLOWS, ["-", (0, (5, 3))], strict=True):
        concentrations = [concentration(t, q) for t in times]
        ax.plot(times, concentrations, ls=ls, color="black", lw=1.2, label=rf"$Q = {q:g}$ L·min$^{{-1}}$")
    ax.set(
        xlim=(0, 30),
        ylim=(0, 1.03),
        xticks=list(range(0, 31, 5)),
        yticks=[i / 5 for i in range(6)],
        xlabel=r"时间 $t$ / min",
        ylabel=r"示踪剂浓度 $c$ / (mmol·L$^{-1}$)",
    )
    ax.legend(loc="upper right", handlelength=3.2)
    return fig


def make_demo(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with paper_style():
        fl = export(schematic(), folder / "fig-1-1", formats=("png", "pdf", "svg"))
        gr = export(curves(), folder / "fig-1-2", formats=("png", "pdf", "svg"))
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
        ("t", " 为冲洗时间。图1-2 为理论曲线，参数仅用于演示。"),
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
