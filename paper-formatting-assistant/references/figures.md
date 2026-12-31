# 用 Python 绘制论文插图

先确定图要说明什么、原始依据、最终栏宽和投稿限制。新绘和重绘均运行 Python 代码。禁止向图像生成模型发出绘图请求，禁止把生成图作为背景或素材后用 Python 转存。只调整已有图片的尺寸、位置和图题时保留原图。

## 输入与图型

| 需求 | 执行方式 | 核对重点 |
|---|---|---|
| 数据图、散点图、折线图 | Python 读取原始表格。对照工作表、列名、单位及数据范围。观测值默认画散点，只有次序有含义时才连线 | 核对行数、极值、重复记录和缺测。不得擅自删点、补齐、平滑或添加不确定度 |
| 多组曲线、拟合、热图、统计图 | 用 Matplotlib，按需要配合 NumPy、Pandas 或 SciPy。写清模型、参数、计算条件及必要的随机种子 | 区分观测、计算和拟合。检查坐标变换、误差定义、图例和色标。误差线须有数据与定义支持 |
| 流程图、技术路线、原理图、设备示意图 | 根据已有描述列出节点、边和方向。用 Python 的 Matplotlib patches、NetworkX 或其他适合的 Python 绘图库编排图元 | 对照文字逐条检查进出口、支路、回路、比例与图例。不要添加未经材料支持的设备或连接 |
| 照片、原始仪器输出、第三方原图 | 原样保留并核对出处。需要从真实数据重绘曲线时先取得数据 | 只有截图时不逆向猜测原始精度。经用户同意的数字化结果单独标明近似，保留原图与处理记录 |

缺数据时先利用用户给的表格、附件或明确的数学模型。仍缺关键输入则指出具体列、参数或关系，先完成其余部分。只有明确要求演示时才可使用演示数据，并标清假设。不得把演示结果写成研究发现。

## 工具与输出

在可用的 Python 3.10+ 环境中按需安装 `lxml`、`matplotlib>=3.8,<4`，写入 Word 时另需 `python-docx`。缺依赖优先在任务工作区创建虚拟环境。已有文字排版和上下标修复不依赖 Matplotlib。以下路径相对技能目录，运行时换成实际文件路径。

两列 UTF-8 CSV 的示例命令如下。请使用真实列名和实际量纲，`-o` 是输出前缀。

```bash
python -B scripts/figures.py data.csv --x time --y concentration \
  --xlabel '时间 $t$ / min' --ylabel 'CO$_{2}$ 浓度 / (mmol·L$^{-1}$)' \
  --kind scatter --width-mm 146.6 --height-mm 82 --dpi 600 \
  --formats png pdf --out figures/fig-1-1
```

- 默认散点，`--kind line` 按文件顺序连接。数值列缺失、非有限、列名重复时停止并定位问题。多系列、分类轴或有缺测的序列另写 Python 脚本，避免跨缺测连线。
- 默认正文宽 146.6 mm，图内五号 10.5 磅，中文宋体，西文 Times New Roman。双栏稿取实际栏宽。按规范用 `--width-mm`、`--height-mm`、`--size-pt`、`--latin` 和 `--east-asia` 覆盖。纯西文图可传 `--east-asia ''`。字体缺失时从已安装的字体目录加载，必要时在脚本里用 `font_manager.fontManager.addfont` 注册合法可用的字体，不能默默换字体。
- 默认白底、黑色文字，使用线型或标记区分系列。坐标轴标明变量和单位，刻度不得误导。图内上下标用 Matplotlib MathText，例如 `r"SO$_{4}^{2-}$"`、`r"m$^{2}$"`，避免把整句中文放入数学模式。图题、正文仍用 Word 原生上下标。
- 工具默认导出 600 dpi PNG 与矢量 PDF，也支持 SVG、TIFF。600 dpi 为工具默认值。按目标指南调整，不用上采样充当高分辨率。PNG 适合内嵌 Word，另存矢量图供投稿。无需在图内重复图号和长图题。

## 自定义 Python 与插入 Word

将本技能的 `scripts` 目录加入模块搜索路径。在 `paper_style` 上下文中完成绘图和导出。以下代码只展示一段简单的有向关系，替换为文稿里的实际节点和连接。

```python
from figures import canvas, export, paper_style
from author import add_figure

with paper_style():
    fig = canvas(width_mm=120, height_mm=26, layout="none")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    for x, label in [(0.22, "输入"), (0.78, "输出")]:
        ax.text(x, 0.5, label, ha="center", va="center",
                bbox=dict(boxstyle="square,pad=0.55", fc="white", ec="black"))
    ax.annotate("", (0.69, 0.5), (0.31, 0.5),
                arrowprops=dict(arrowstyle="-|>", color="black"))
    paths = export(fig, "figures/flow", formats=("png", "pdf", "svg"))

# doc 为当前新稿或模板工作副本，只在需要追加的位置调用。
add_figure(doc, paths["png"], "图1-1　流程示意图", width_mm=120,
           alt="输入由左向右流向输出。")
```

`add_figure` 把图片嵌入新段落，并在下方另建可编辑图题，支持 `CO_{2}` 形式。可用 `caption_style` 指定模板样式。模板已有图片位置、自动编号、交叉引用或不同的题注位置时，应保留模板结构，按原位置插入或替换，避免重建整篇和重复编号。图像本身通过源码修改，Word 图题独立编辑。`paper.py format` 不会根据文字自动生成插图。

## 复核与交付

1. 用实际输入从干净目录重跑脚本，确认能生成目标文件。核对图上若干点、坐标范围、单位与计算结果，或核对每条流程连线。检查缺字、遮挡、图例、边界与长标签。
2. 按绘图时的物理宽度插入 Word，检查图题同页、图文引用与编号、有效分辨率及双栏缩放。使用实际预览检查，不能只检查文件存在。
3. 一并交付实际使用的 `.py`、运行命令、依赖、必要的输入映射和成图。若直接使用 CLI，记录完整参数。引用用户私有数据用相对路径，未经许可不上传原始数据、稿件或研究图。
