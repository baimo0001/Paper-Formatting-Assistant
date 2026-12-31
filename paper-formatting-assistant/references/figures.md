# 用 Python 绘制论文插图

先确定图要说明什么、原始依据、最终栏宽和投稿限制。新绘和重绘均运行 Python 代码。禁止向图像生成模型发出绘图请求，禁止把生成图作为背景或素材后用 Python 转存。只调整已有图片的尺寸、位置和图题时保留原图。

## 先定风格

1. 提取用户本次指定的色号、样图、标记、字体、版芯和输出格式。只指定某一项就只覆盖该项。参考图只用于分析视觉属性，图形仍从本稿数据与关系重新绘制。指定色较浅时保留色值，提示对比度风险，可用深色描边、不同点形或直接标注辅助阅读。
2. 其余项目按目标刊物、学校或模板执行，再与文稿已有图保持一致。若与用户明确指定的效果有冲突，按用户要求绘制并说明偏离条款。用户要求严格投稿时，查该刊当前相关稿型和阶段的正式指南。
3. 没有其他要求时用 `journal`。视觉取舍参考 [Nature 制图规范](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/)、[Nature 分图组合与导出](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/) 和 [Science 初投稿指南](https://www.science.org/content/page/instructions-preparing-initial-manuscript)。内置颜色、尺寸和线宽均为本工具的设计选择。仅参考风格时保留本稿的中英文字体。

### 让读者在最终栏宽下读清图

- 先用一句话确定比较对象。整篇固定组名、颜色、线型和点形的对应关系。默认蓝 `#185FA0`、橙 `#CE581B`，需要时再用青绿 `#007D74`、紫 `#8055A5`、赭黄 `#9C7100` 和莓红 `#AB4270`。只用所需的颜色，多组难以区分时拆成对齐的小图。避免只靠红绿区分。
- 白底、黑字、简洁轴线、向外的主刻度。默认去掉上右边框和网格。需要读数时加少量浅灰参考线。标签就近放在空白处，图例顺序对应图中数据。避免阴影、立体装饰、重复图题和过密小数。
- 散点用不同点形，连续曲线用不同线型。用空心标记强调特定计算点时在图注或正文解释。柱形长度表示数值时从零起，黑白印刷加边线或纹理。误差线注明统计量、样本数和区间含义。
- 连续量热图选亮度有序的色图，如 `viridis`。有正负意义的偏差图可用以零为中心的发散色图。可比面板统一归一化范围，标明色标和单位，缺失值与零值分开。避免用彩虹色制造假分界。
- 流程图和示意图对齐节点，统一箭头、描边与留白，尽量避免交叉。组合图按阅读顺序排布，按规范统一分图标号位置。可比数据尽量共享坐标和图例，不强求不同量纲共用坐标。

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

同一横坐标可带多个同量纲数值列。以下命令演示按用户要求采用紫色点划线和青绿色实线，保留横向辅助线。

```bash
python -B scripts/figures.py model.csv --x time --y model_a model_b \
  --labels '模型 A' '模型 B' --kind curve --colors '#7541A9' '#007F73' \
  --linestyles dashdot solid --grid y --xlabel '时间 $t$ / min' \
  --ylabel '浓度 $c$ / (mmol·L$^{-1}$)' --out figures/fig-1-2
```

- 默认散点。`--kind line` 带点形，`--kind curve` 无点形，均按文件顺序连接，不插值、不平滑。缺列、非有限值或重名列会报错。复杂缺测另写 Python 脚本，避免跨缺测连线。
- `--style journal` 为默认，`--style mono` 用于黑白印刷。`--colors`、`--linestyles`、`--markers` 分别覆盖对应属性，按给定顺序循环。`--linewidth`、`--marker-size` 单位为磅。`--grid` 可选 `none`、`x`、`y`、`both`。有多个系列时自动显示图例，`--labels` 需与列数相同。
- 默认正文宽 146.6 mm，图内五号 10.5 磅，中文宋体，西文 Times New Roman。双栏稿取实际栏宽。按规范用 `--width-mm`、`--height-mm`、`--size-pt`、`--latin` 和 `--east-asia` 覆盖。纯西文图可传 `--east-asia ''`。字体缺失时从已安装的字体目录加载，必要时在脚本里用 `font_manager.fontManager.addfont` 注册合法可用的字体，不能默默换字体。
- 默认白底、黑色文字，使用线型或标记区分系列。坐标轴标明变量和单位，刻度不得误导。图内上下标用 Matplotlib MathText，例如 `r"SO$_{4}^{2-}$"`、`r"m$^{2}$"`，避免把整句中文放入数学模式。图题、正文仍用 Word 原生上下标。
- 工具默认导出 600 dpi PNG 与矢量 PDF，也支持 SVG、TIFF。600 dpi 为工具默认值。按目标指南调整，不用上采样充当高分辨率。PNG 适合内嵌 Word，另存矢量图供投稿。无需在图内重复图号和长图题。

## 自定义 Python 与插入 Word

将本技能的 `scripts` 目录加入模块搜索路径。在 `paper_style` 上下文中完成绘图和导出。把同一研究对象的索引固定下来，某一张图少一组时其余组不换色。可将 `style="journal"` 改为 `style="mono"`，或传入 `colors=["#7541A9", "#007F73"]` 等本稿指定属性。

```python
from figures import canvas, export, paper_style

# time、control、trial 来自已核对的原始表格
with paper_style(style="journal") as design:
    fig = canvas()
    ax = fig.subplots()
    for i, (name, y) in enumerate([("对照组", control), ("试验组", trial)]):
        ax.plot(time, y, label=name, **design.series(i, kind="scatter"))
    ax.set(xlabel=r"时间 $t$ / min", ylabel=r"浓度 $c$ / (mmol·L$^{-1}$)")
    ax.legend()
    export(fig, "figures/groups")
```

以下代码展示一段简单的有向关系，替换为文稿里的实际节点和连接。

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
2. 按成稿尺寸预览原图和灰度效果，核对点形、线型、色标、字号、分图间距和用户指定色号。弱对比提示仅检查数据颜色与白底，仍要人工检查相邻颜色和遮挡。若难以辨认，先调整标记、留白、布局或分图，再导出复核。按绘图时的物理宽度插入 Word，检查图题同页、图文引用与编号、有效分辨率及双栏缩放。
3. 一并交付实际使用的 `.py`、运行命令、依赖、必要的输入映射和成图。若直接使用 CLI，记录完整参数。引用用户私有数据用相对路径，未经许可不上传原始数据、稿件或研究图。
