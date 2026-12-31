"""Draw at the final print size. Only figure-producing workflows need Matplotlib."""

import argparse
import csv
import logging
import math
import re
import warnings
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

import matplotlib as mpl
from baselines import KIND
from matplotlib import font_manager as fm
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.text import Text

WIDTH_MM = 146.6
OFFICE = Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts")
OFFICE_FILES = {
    "SimSun": ("Simsun.ttc",),
    "SimHei": ("SimHei.ttf",),
    "Times New Roman": ("times.ttf", "timesi.ttf", "timesbd.ttf", "timesbi.ttf"),
}


def _font(name):
    name = {"宋体": "SimSun", "黑体": "SimHei"}.get(name, name)
    try:
        fm.findfont(fm.FontProperties(family=[name]), fallback_to_default=False)
    except ValueError:
        for filename in OFFICE_FILES.get(name, ()):
            path = OFFICE / filename
            if path.is_file():
                fm.fontManager.addfont(str(path))
        try:
            fm.findfont(fm.FontProperties(family=[name]), fallback_to_default=False)
        except ValueError as exc:
            raise ValueError(f"找不到字体 {name}。请加载所需字体或指定目标规范允许的字体。") from exc
    return name


@contextmanager
def paper_style(*, latin="Times New Roman", east_asia="SimSun", size_pt=10.5):
    """Keep the context active through export. Set east_asia=None for Latin-only figures."""
    latin = _font(latin)
    families = [latin, _font(east_asia)] if east_asia else [latin]
    style = {
        "font.family": families,
        "font.size": size_pt,
        "axes.labelsize": size_pt,
        "xtick.labelsize": size_pt,
        "ytick.labelsize": size_pt,
        "legend.fontsize": size_pt,
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.8,
        "axes.unicode_minus": True,
        "text.usetex": False,
        "mathtext.fontset": "custom",
        "mathtext.rm": latin,
        "mathtext.it": latin + ":italic",
        "mathtext.bf": latin + ":bold",
        "mathtext.cal": latin,
        "mathtext.sf": families[-1],
        "mathtext.tt": latin,
        "mathtext.fallback": "stix",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "text.color": "black",
        "axes.labelcolor": "black",
        "axes.edgecolor": "black",
        "xtick.color": "black",
        "ytick.color": "black",
        "savefig.bbox": None,
        "pdf.fonttype": 42,
        "svg.fonttype": "path",
        "svg.hashsalt": "paper-figure",
    }
    with mpl.rc_context(style):
        yield


def canvas(width_mm=WIDTH_MM, height_mm=82, *, layout="constrained"):
    if not all(math.isfinite(n) and n > 0 for n in (width_mm, height_mm)):
        raise ValueError("图宽和图高应为正数，单位为毫米。")
    fig = Figure(figsize=(width_mm / 25.4, height_mm / 25.4), layout=layout)
    FigureCanvasAgg(fig)
    return fig


def _mixed_label(label):
    """MathText bypasses normal font fallback. Route CJK text outside equations to the CJK font."""
    chunks = re.split(r"(?<!\\)\$", label)
    if len(chunks) == 1 or len(chunks) % 2 == 0:
        return label
    for i in range(0, len(chunks), 2):
        chunks[i] = re.sub(
            r"[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff01-\uff60]+",
            lambda m: r"$\mathsf{" + m[0] + "}$",
            chunks[i],
        )
    return "$".join(chunks)


class _GlyphCheck(logging.Handler):
    def emit(self, record):
        if "does not have a glyph" in record.getMessage():
            raise ValueError(f"图中文字缺字，未导出。{record.getMessage()}")


def export(fig, stem, *, formats=("png", "pdf"), dpi=600):
    """Render before writing. Never trim the page or overwrite another result."""
    if not formats or len(set(formats)) != len(formats) or set(formats) - {"png", "pdf", "svg", "tiff"}:
        raise ValueError("请选择不重复的 png、pdf、svg 或 tiff 格式。")
    if not math.isfinite(dpi) or dpi <= 0:
        raise ValueError("dpi 必须为正数。")
    targets = {fmt: Path(f"{stem}.{fmt}") for fmt in formats}
    for path in targets.values():
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"已存在 {path}，请使用新文件名。")
    texts = fig.findobj(Text)
    for text in texts:
        if any(ch in KIND for ch in text.get_text()):
            raise ValueError(
                r"图内请使用 MathText 排上下标，如 CO$_{2}$、m$^{2}$，请勿直接输入特殊上下标字符。"
            )
    metadata = {"pdf": {"CreationDate": None}, "svg": {"Date": None}}
    rendered = {}
    log = logging.getLogger("matplotlib")
    check = _GlyphCheck()
    log.addHandler(check)
    originals = {}
    try:
        for text in texts:
            if text.get_parse_math() and "$" in text.get_text():
                originals[text] = text.get_text()
                text.set_text(_mixed_label(originals[text]))
        with warnings.catch_warnings():
            warnings.filterwarnings("error", message="Glyph .* missing from font.*")
            warnings.filterwarnings("error", message="constrained_layout not applied.*")
            for fmt in formats:
                buf = BytesIO()
                kw = {"metadata": metadata[fmt]} if fmt in metadata else {}
                fig.savefig(buf, format=fmt, dpi=dpi, **kw)
                rendered[fmt] = buf.getvalue()
    finally:
        log.removeHandler(check)
        for text, original in originals.items():
            text.set_text(original)
    for fmt, path in targets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(rendered[fmt])
    return targets


def read_xy(path, x, y):
    """Keep original order and repeated measurements. Do not silently fix missing values."""
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file, strict=True)
        names = rows.fieldnames or []
        if x == y or any(names.count(k) != 1 for k in (x, y)):
            raise ValueError("请指定两个不同且唯一的 CSV 列名。")
        xs, ys = [], []
        for row in rows:
            try:
                if None in row or None in row.values():
                    raise ValueError
                a, b = float(row[x]), float(row[y])
                if not math.isfinite(a) or not math.isfinite(b):
                    raise ValueError
            except (TypeError, ValueError) as exc:
                raise ValueError(f"请核对 CSV 第 {rows.line_num} 行的列数、缺失值或非数值。") from exc
            xs.append(a)
            ys.append(b)
        if not xs:
            raise ValueError("CSV 缺少数据行。")
        return xs, ys


def main():
    p = argparse.ArgumentParser(description="由两列数值绘制散点图或折线图，可导入本模块编写其他图。")
    p.add_argument("csv", type=Path)
    for name in ("x", "y", "xlabel", "ylabel"):
        p.add_argument("--" + name, required=True)
    p.add_argument("-o", "--out", type=Path, required=True, help="不含扩展名的输出前缀")
    p.add_argument("--kind", choices=("scatter", "line"), default="scatter")
    p.add_argument("--width-mm", type=float, default=WIDTH_MM)
    p.add_argument("--height-mm", type=float, default=82)
    p.add_argument("--size-pt", type=float, default=10.5)
    p.add_argument("--latin", default="Times New Roman")
    p.add_argument("--east-asia", default="SimSun", help="仅有西文时可传入空字符串")
    p.add_argument("--dpi", type=int, default=600)
    p.add_argument("--formats", nargs="+", default=["png", "pdf"])
    args = p.parse_args()
    try:
        x, y = read_xy(args.csv, args.x, args.y)
        if args.kind == "line" and len(x) < 2:
            raise ValueError("折线图至少需要两个数据点。")
        with paper_style(latin=args.latin, east_asia=args.east_asia, size_pt=args.size_pt):
            fig = canvas(args.width_mm, args.height_mm)
            ax = fig.subplots()
            ax.plot(x, y, "o-" if args.kind == "line" else "o", color="black", ms=4, lw=1.1)
            ax.set(xlabel=args.xlabel, ylabel=args.ylabel)
            written = export(fig, args.out, formats=args.formats, dpi=args.dpi)
    except (OSError, ValueError, csv.Error, UserWarning) as exc:
        p.error(str(exc))
    print(f"已按输入顺序绘制 {len(x)} 个点。", *written.values())


if __name__ == "__main__":
    main()
