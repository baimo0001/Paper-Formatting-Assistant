"""Draw at the final print size. Only figure-producing workflows need Matplotlib."""

import argparse
import csv
import logging
import math
import re
import warnings
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import matplotlib as mpl
from baselines import KIND
from matplotlib import font_manager as fm
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_hex, to_rgba
from matplotlib.figure import Figure
from matplotlib.markers import MarkerStyle
from matplotlib.text import Text

WIDTH_MM = 146.6
# Local design choices. These are not publisher-specified colour values.
PALETTES = {
    "journal": ("#185FA0", "#CE581B", "#007D74", "#8055A5", "#9C7100", "#AB4270"),
    "mono": ("#202020", "#525252", "#333333", "#686868", "#101010", "#414141"),
}
LINESTYLES = ("solid", "dashed", "dashdot", "dotted", (0, (6, 2, 1, 2)), (0, (2, 1, 2, 3)))
MARKERS = ("o", "s", "^", "D", "v", "P")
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


def _values(items, defaults):
    if items is None:
        return defaults
    if isinstance(items, str):
        items = (items,)
    items = tuple(items)
    if not items:
        raise ValueError("自定义配色、线型或标记列表不能为空。")
    return items


def _white_contrast(color):
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    *rgb, alpha = to_rgba(color)
    r, g, b = (linear(1 - alpha + alpha * channel) for channel in rgb)
    return 1.05 / (0.05 + 0.2126 * r + 0.7152 * g + 0.0722 * b)


@dataclass(frozen=True)
class SeriesStyle:
    """Use the same series index across panels, including when a group is absent."""

    colors: tuple
    linestyles: tuple
    markers: tuple

    def series(self, index, *, kind="curve", **overrides):
        """Return ax.plot keyword arguments. Curves do not imply sampled observations."""
        if kind not in ("curve", "line", "scatter"):
            raise ValueError("kind 应为 curve、line 或 scatter。")
        options = {
            "color": self.colors[index % len(self.colors)],
            "linestyle": "none" if kind == "scatter" else self.linestyles[index % len(self.linestyles)],
            "marker": "none" if kind == "curve" else self.markers[index % len(self.markers)],
        }
        return options | overrides


@contextmanager
def paper_style(
    *,
    latin="Times New Roman",
    east_asia="SimSun",
    size_pt=10.5,
    style="journal",
    colors=None,
    linestyles=None,
    markers=None,
    linewidth=1.45,
    marker_size=5.0,
    grid="none",
):
    """Keep the context active through export. Set east_asia=None for Latin-only figures."""
    if style not in PALETTES or grid not in ("none", "x", "y", "both"):
        raise ValueError("未知绘图风格或网格方向。")
    if not all(math.isfinite(n) and n > 0 for n in (linewidth, marker_size, size_pt)):
        raise ValueError("线宽、标记尺寸和字号均需为正数。")
    palette = tuple(to_hex(c, keep_alpha=to_rgba(c)[3] < 1) for c in _values(colors, PALETTES[style]))
    for c in palette:
        if to_rgba(c)[3] == 0:
            raise ValueError("数据系列不能使用完全透明的颜色。")
        if _white_contrast(c) < 3:
            warnings.warn(f"保留指定颜色 {c}。它与白底的对比较弱，请复核线宽及标记。", stacklevel=2)
    design = SeriesStyle(palette, _values(linestyles, LINESTYLES), _values(markers, MARKERS))
    for marker in design.markers:
        MarkerStyle(marker)
    n = math.lcm(len(palette), len(design.linestyles))
    cycle = mpl.cycler(
        color=[palette[i % len(palette)] for i in range(n)],
        linestyle=[design.linestyles[i % len(design.linestyles)] for i in range(n)],
    )
    latin = _font(latin)
    families = [latin, _font(east_asia)] if east_asia else [latin]
    settings = {
        "axes.prop_cycle": cycle,
        "lines.linewidth": linewidth,
        "lines.markersize": marker_size,
        "lines.markeredgewidth": 0.75,
        "lines.solid_capstyle": "round",
        "lines.dash_capstyle": "butt",
        "axes.grid": grid != "none",
        "axes.grid.axis": "both" if grid == "none" else grid,
        "axes.axisbelow": True,
        "grid.color": "#E1E1E1",
        "grid.linewidth": 0.5,
        "grid.linestyle": "-",
        "axes.labelpad": 5,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "xtick.minor.visible": False,
        "ytick.minor.visible": False,
        "xtick.top": False,
        "ytick.right": False,
        "axes.spines.left": True,
        "axes.spines.bottom": True,
        "legend.handlelength": 2.6,
        "legend.handletextpad": 0.65,
        "legend.labelspacing": 0.48,
        "legend.labelcolor": "black",
        "image.cmap": "Greys" if style == "mono" else "viridis",
        "font.family": families,
        "font.size": size_pt,
        "axes.labelsize": size_pt,
        "xtick.labelsize": size_pt,
        "ytick.labelsize": size_pt,
        "legend.fontsize": size_pt,
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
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
    with mpl.rc_context(settings):
        yield design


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


def read_columns(path, x, ys):
    """Keep original order and repeated measurements. Do not silently fix missing values."""
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file, strict=True)
        names = rows.fieldnames or []
        keys = [x, *ys]
        if not ys or len(set(keys)) != len(keys) or any(names.count(k) != 1 for k in keys):
            raise ValueError("请指定不同且唯一的 CSV 列名。")
        columns = [[] for _ in keys]
        for row in rows:
            try:
                if None in row or None in row.values():
                    raise ValueError
                values = [float(row[k]) for k in keys]
                if not all(math.isfinite(v) for v in values):
                    raise ValueError
            except (TypeError, ValueError) as exc:
                raise ValueError(f"请核对 CSV 第 {rows.line_num} 行的列数、缺失值或非数值。") from exc
            for column, value in zip(columns, values, strict=True):
                column.append(value)
        if not columns[0]:
            raise ValueError("CSV 缺少数据行。")
        return tuple(columns)


def read_xy(path, x, y):
    return read_columns(path, x, [y])


def main():
    p = argparse.ArgumentParser(description="由同一横坐标下的一组或多组数值绘制散点图或折线图。")
    p.add_argument("csv", type=Path)
    for name in ("x", "xlabel", "ylabel"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--y", nargs="+", required=True, help="按图例顺序指定同量纲的数据列")
    p.add_argument("--labels", nargs="+", help="与数据列一一对应的图例名称")
    p.add_argument("-o", "--out", type=Path, required=True, help="不含扩展名的输出前缀")
    p.add_argument(
        "--kind",
        choices=("scatter", "line", "curve"),
        default="scatter",
        help="散点、带标记的折线或无标记连线，均不平滑",
    )
    p.add_argument("--style", choices=tuple(PALETTES), default="journal")
    p.add_argument("--colors", nargs="+", help="依次指定颜色，十六进制色值请加引号")
    p.add_argument("--linestyles", nargs="+", choices=("solid", "dashed", "dashdot", "dotted"))
    p.add_argument("--markers", nargs="+", help="散点或折线标记，如 o s ^")
    p.add_argument("--linewidth", type=float, default=1.45)
    p.add_argument("--marker-size", type=float, default=5.0)
    p.add_argument("--grid", choices=("none", "x", "y", "both"), default="none")
    p.add_argument("--width-mm", type=float, default=WIDTH_MM)
    p.add_argument("--height-mm", type=float, default=82)
    p.add_argument("--size-pt", type=float, default=10.5)
    p.add_argument("--latin", default="Times New Roman")
    p.add_argument("--east-asia", default="SimSun", help="仅有西文时可传入空字符串")
    p.add_argument("--dpi", type=int, default=600)
    p.add_argument("--formats", nargs="+", default=["png", "pdf"])
    args = p.parse_args()
    try:
        x, *columns = read_columns(args.csv, args.x, args.y)
        if args.labels and len(args.labels) != len(columns):
            raise ValueError("图例名称数量必须与数据列数量一致。")
        if args.kind != "scatter" and len(x) < 2:
            raise ValueError("连线至少需要两个数据点。")
        if (args.kind == "scatter" and args.linestyles) or (args.kind == "curve" and args.markers):
            raise ValueError("散点图不使用线型，无标记曲线不使用点形。请核对 --kind 选项。")
        if args.kind == "scatter" and any(
            not m.strip() or m.lower() == "none" for m in args.markers or ()
        ):
            raise ValueError("散点图需要可见的点形。")
        if len(columns) > len(MARKERS):
            warnings.warn("系列较多，默认样式将重复，建议分面或另设颜色和标记。")
        with paper_style(
            latin=args.latin,
            east_asia=args.east_asia,
            size_pt=args.size_pt,
            style=args.style,
            colors=args.colors,
            linestyles=args.linestyles,
            markers=args.markers,
            grid=args.grid,
            linewidth=args.linewidth,
            marker_size=args.marker_size,
        ) as design:
            fig = canvas(args.width_mm, args.height_mm)
            ax = fig.subplots()
            labels = args.labels or args.y
            for i, y in enumerate(columns):
                ax.plot(x, y, **design.series(i, kind=args.kind))
            if len(columns) > 1 or args.labels:
                ax.legend(ax.lines, labels, loc="best")
            ax.set(xlabel=args.xlabel, ylabel=args.ylabel)
            written = export(fig, args.out, formats=args.formats, dpi=args.dpi)
    except (OSError, ValueError, csv.Error, UserWarning) as exc:
        p.error(str(exc))
    print(f"已按输入顺序绘制 {len(columns)} 组数据，每组 {len(x)} 个点。", *written.values())


if __name__ == "__main__":
    main()
