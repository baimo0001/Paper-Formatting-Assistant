# Paper Formatting Assistant · 论文排版助手

一个用于 Word 论文的 Codex Skill。按学校或期刊规范排版，修复原生上下标，用 Python 绘制论文插图。处理 `CO₂` 时，将特殊字符 `₂` 换成普通数字 `2`，再应用 Word 下标。离子电荷和单位指数也能直接选中、修改和取消上下标。

[下载最新源码及 Skill](https://github.com/baimo0001/Paper-Formatting-Assistant/archive/refs/heads/main.zip) · [查看技能说明](paper-formatting-assistant/SKILL.md) · [排版样稿](examples/formatted.docx) · [绘图样稿](examples/mixing-demo.docx) · [外部规范示例](paper-formatting-assistant/references/journal-example.json)

## 在 Word 里验证效果

打开[示例文档](examples/formatted.docx)，选中第一章标题里 CO 右下方的数字 2。在 Word 的“开始”选项卡里，下标按钮应处于启用状态。取消下标，数字会回到基线。再分别选中标题和第一段中的 CO，对比两处字体。

默认完整排版会把题名、各级标题与题注设为纯黑，并处理 Word 自带的蓝色主题样式。打开 Word 的“显示编辑标记”，可以看到表题前和表格后各有一个空段，均为固定 20 磅。若有附注，空行放在附注之后。重复排版不会累加空行。`fix` 只修上下标，保留原有颜色和间距。

| 输入示例 | 文档中的实际处理 |
| --- | --- |
| CO₂ | 只有数字 2 设为下标 |
| SO₄²⁻ | 4 设为下标，2 和数学负号一起设为上标 |
| 10⁻³ mol·L⁻¹ | 两个指数的负号与数字一起上移 |
| B12、CO2 | 作为待核对项报告，避免把样品编号误改成化学式 |

本页样稿共转换 **8 个下标字符、13 个上标字符**，保留了样品编号 B12。下图由样稿实际渲染。

<details>
<summary>展开查看整页排版预览</summary>

![标题、正文、三线表和单位指数的排版预览](examples/preview.png)
</details>

## 安装和使用

在 Codex 中发送下面的安装请求。

> 请从 https://github.com/baimo0001/Paper-Formatting-Assistant 安装 paper-formatting-assistant 子目录中的 Skill，并检查 Python 依赖。

也可以下载 [仓库压缩包](https://github.com/baimo0001/Paper-Formatting-Assistant/archive/refs/heads/main.zip)，将里面的 `paper-formatting-assistant` 文件夹放到 `~/.codex/skills/` 下。确认 `~/.codex/skills/paper-formatting-assistant/SKILL.md` 存在。使用 Python 3.10 或更新版本，在仓库根目录运行 `python -m pip install -r requirements.txt`。重新启动 Codex 后，附上稿件并任选一种说法。

- **只修上下标**　`$paper-formatting-assistant 请只修复这份 Word 中的特殊上下标字符，保留原有字体、字号和版式，另存副本。`
- **使用默认规范**　`$paper-formatting-assistant 请给论文排版，重点复核英文标题、正文、化学式和单位，列出需要我确认的地方。`
- **按投稿指南排版**　`$paper-formatting-assistant 请按照附件中的投稿指南和 Word 模板排版，保留引文域和作者信息，另存为投稿版。`
- **只检查**　`$paper-formatting-assistant 根据附件检查版式和上下标，列出段落位置与依据，先不改文件。`
- **绘制论文插图**　`$paper-formatting-assistant 请用附件数据绘制浓度随时间变化的曲线，按论文栏宽插入 Word，附上绘图源码和矢量图。`
- **指定图形风格**　`$paper-formatting-assistant 请把对照组画成紫色点划线，试验组用青绿色实线。所有子图的颜色和图例顺序一致，保留浅灰色横向网格。`

## 用 Python 绘制论文插图

所有新绘和重绘的插图都由 Python 代码生成，包括数据图、流程图和原理示意图。技能不调用 AI 生图工具。已有照片和实验原图保留，缺少原始数据时不自动补造。仅运行 `paper.py format` 时不会自动制图。

**绘图优先采用你指定的风格。** 其余细节按投稿指南、学校模板和同稿已有配图处理。没有特别要求时，默认参考 [Nature](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/) 和 [Science](https://www.science.org/content/page/instructions-preparing-initial-manuscript) 的可读性建议，使用白底黑字、简洁坐标轴、少量颜色和可区分的线型或标记。配色由本项目选定。正式投稿时仍需按目标刊物逐项核对。

下图用同一组理论数据展示三种效果。左图为默认蓝橙配色，中图适合黑白印刷，右图指定了紫色、青绿色、线型和横向网格。

![同一组理论曲线的默认、黑白及用户指定风格](examples/style-comparison.png)

内置工具可从一列横坐标和多列同量纲数据绘制散点图、折线图或曲线。默认 `--style journal`，黑白印刷用 `--style mono`，还可单独指定颜色、线型、点形、线宽和网格。按实际栏宽输出 600 dpi PNG 和矢量 PDF，也支持 SVG、TIFF。图内中文默认使用宋体，西文默认使用 Times New Roman，上下标用 MathText。图题在 Word 中独立可编辑。

从仓库根目录安装依赖后，运行下列命令可生成混合槽示意图、理论浓度曲线和一页 Word 样稿。示例参数均为演示假设，需要本机具备宋体和 Times New Roman。

```bash
python -m pip install -r requirements.txt
python examples/make_figures.py outputs/mixing-demo
```

[查看 Python 绘图指南和 CSV 命令](paper-formatting-assistant/references/figures.md) · [查看示例源码](examples/make_figures.py) · [下载绘图示例包](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/latest/download/python-figure-example.zip) · [下载绘图样稿](https://github.com/baimo0001/Paper-Formatting-Assistant/raw/refs/heads/main/examples/mixing-demo.docx)

<details>
<summary>展开查看混合槽示意图和浓度曲线在 Word 中的排版</summary>

![恒容混合槽进出流与两条理论浓度曲线](examples/mixing-preview.png)
</details>

## 规范如何选择

1. 先执行本次明确的修改范围和要求。只修上下标时，保留现有排版。
2. 有学校、学院、期刊或会议规范时，以这些要求为准。助手阅读指南或模板，整理成本次专用的规则，再检查、应用和复核。可处理不同纸张、分节分栏、字体字号、行距、首行或悬挂缩进等。遇到特定模板，优先在副本中保留其结构。用户无需编写 JSON。
3. 没有其他规范时，使用[天津大学本科生毕业设计（论文）2025 修订版排版核对表](paper-formatting-assistant/references/tju-2025.md)。默认正文为宋体小四、英文 Times New Roman，固定行距 20 磅，首行缩进 2 字符。论文题名和章节标题中的英文用黑体（SimHei）。英文摘要及其标签用 Times New Roman。只有明确指定天津大学本科届别时才新设学校页眉和分节页码。

外部规范明确指定的字体、颜色和间距优先。可分别设置 `use_english_defaults` 和 `use_black_headings`。外部模式保留模板的表格间距，按需应用指定段距。示例双栏参数仅演示用法。具体要求见[外部规范操作说明](paper-formatting-assistant/references/external.md)。

## 不使用 Skill 也能运行

在仓库根目录运行以下命令。处理已有 DOCX 只需 `lxml`。生成样稿和新写论文段落还需 `python-docx`，绘图另需 `matplotlib`。运行全部测试请安装依赖清单中的所有软件包。脚本拒绝覆盖原稿和已存在的输出文件。

```bash
python -m pip install -r requirements.txt
python examples/make_demo.py input.docx
python paper-formatting-assistant/scripts/paper.py audit input.docx --report before.json
python paper-formatting-assistant/scripts/paper.py fix input.docx -o fixed.docx
python paper-formatting-assistant/scripts/paper.py format input.docx -o formatted.docx --report after.json
python -m unittest discover -s tests -v
```

有其他学校或期刊规范时，先根据[规则说明](paper-formatting-assistant/references/external.md)整理 `rules.json`。命令行接收整理好的 JSON。DOCX 模板提取工具会列出页面、样式继承和文字片段的直接格式，默认不导出段落原文。

```bash
python paper-formatting-assistant/scripts/template_info.py template.docx --report template.json
python paper-formatting-assistant/scripts/paper.py audit manuscript.docx --profile rules.json --report check.json
python paper-formatting-assistant/scripts/paper.py format manuscript.docx --profile rules.json -o submission.docx --report result.json
```

## 使用边界

- 脚本在本地处理常规 DOCX，扫描正文、表格、普通文本框、页眉页脚、脚注和尾注。检查报告可能含稿件位置、样式名和书签等信息，建议随原稿妥善保管。
- 默认排版报告的 `layout.heading_color_changes` 列出需要显式设黑的段落，`layout.table_gap_changes` 列出需要调整的表格间距。排版后复查 `result_layout` 中这两项应为空。含受保护内容的标题、浮动表格、失效交叉引用和特殊分页仍需结合原稿复核。
- 遇到域、链接、代码、修订、内容控件和原生公式中的特殊上下标时，保留并报告。已有图片和嵌入对象中的文字需另查。新稿可使用[可编辑公式与三线表示例](paper-formatting-assistant/references/authoring.md)。
- 标题识别依赖样式、编号和上下文。封面、无样式题名、参考文献体例、目录刷新、跨页图表、引文对应关系等需结合原稿复核。字体未安装时阅读器可能替换字体。交付前请在目标环境确认分页。
- 仓库只包含规则摘要、工具和自制示例。各校或期刊的正式要求以适用于该稿件的版本为准。字符格式无法判断文本由谁撰写。

[MIT License](LICENSE)
