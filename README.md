# Paper Formatting Assistant · 论文排版助手

把 Word 稿件（DOCX）和学校模板或投稿指南发给 Codex，论文排版助手会按要求另存一份排版稿，并列出需要复核的位置。没有提供规范时，默认采用天津大学本科毕业论文的排版要求。你也可以只检查格式、只改上下标，或用 Python 绘制论文插图。

[**下载 Skill 安装包**](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/latest/download/paper-formatting-assistant.zip) · [下载 Word 样稿](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/download/v1.2.2/formatted.docx) · [绘图样稿](examples/mixing-demo.docx) · [使用说明](paper-formatting-assistant/SKILL.md)

> **[v1.2.2 更新说明](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/tag/v1.2.2)** · [安装与升级](#安装与升级)
>
> 现在可以查出标题字号不对、把“固定值 20 磅”设成“最小值 20 磅”、首行少了缩进等问题。排版时会收窄超出栏宽的普通表格和独立图片。导出 PDF 后还能查找大段留白、公式编号缺失和页码链接错位。
>
> 论文仍按学校或期刊要求排版。复习手册需要保留紧凑版式时，可以指定“讲义模式”。

## 在 Word 里查看效果

打开[排版样稿](examples/formatted.docx)，选中第一章标题中 CO 右下角的数字 2。此时，Word“开始”选项卡里的“下标”按钮应处于选中状态。点一下，数字就回到基线。原稿里的 `₂` 是一个独立字符，助手将它换成了带有 Word 下标格式的普通数字 `2`。

再选中标题和第一段里的 `CO`。标题中的英文字母用黑体，正文中的英文字母用 Times New Roman。打开“显示编辑标记”，可以看到表 1-1 的表题上方和表格下方各有一个空段，行距固定为 20 磅。有表注时，空行留在最后一条表注之后。

| 原稿写法 | 排版后的处理 |
| --- | --- |
| `CO₂` | 只把数字 2 设为下标 |
| `SO₄²⁻` | 4 设为下标，2 和数学负号一起设为上标 |
| `10⁻³ mol·L⁻¹` | 两个指数中的负号与各自的数字一起上移 |
| `B12`、`CO2` | 保留原文并提示核对，避免把样品编号当作化学式 |

这份样稿共转换了 **8 个下标字符和 13 个上标字符**，样品编号 `B12` 保持原样。可用[示例脚本](examples/make_demo.py)生成原稿，再按下文的命令复现结果。

<details>
<summary>查看整页排版预览</summary>

![Word 样稿中的黑色标题、原生上下标和三线表前后的空行](examples/preview.png)

</details>

## 安装与升级

**在 Codex 中安装**　发送下面的请求即可。

> 请从 https://github.com/baimo0001/Paper-Formatting-Assistant 安装 `paper-formatting-assistant` 子目录中的 Skill，检查并安装所需的 Python 依赖。

**手动安装**　下载并解压[安装包](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/latest/download/paper-formatting-assistant.zip)，把解压出的 `paper-formatting-assistant` 文件夹放到 `~/.codex/skills/` 下。确认入口文件位于 `~/.codex/skills/paper-formatting-assistant/SKILL.md`。使用 Python 3.10 或更新版本，在放有 `requirements.txt` 的目录中运行 `python -m pip install -r requirements.txt`。

**从旧版升级**　如有自行修改的规则，先备份到技能目录之外。用新版同名文件夹替换旧版，再按手动安装步骤检查依赖。

首次安装或升级后，请重启 Codex。

### 常用请求

附上稿件、规范或数据文件，按需要选择一条。

| 想做的事 | 可以直接发给 Codex 的请求 |
| --- | --- |
| 保留讲义的紧凑版式 | `$paper-formatting-assistant 用讲义模式整理这份复习资料，保留字号和分页设置，检查表格空行，逐页核对速查链接。` |
| 只检查 | `$paper-formatting-assistant 按附件里的规范检查论文，列出问题所在段落和对应条款。先不改文件。` |
| 只修上下标 | `$paper-formatting-assistant 只把特殊上下标字符转成 Word 原生上下标，保留原有字体、字号、颜色和间距，另存副本。` |
| 按默认规范排版 | `$paper-formatting-assistant 按默认规范排版，检查标题颜色、中英文字体、表格空行、化学式和单位。` |
| 按期刊要求排版 | `$paper-formatting-assistant 按附件里的投稿指南和 Word 模板排版，保留引文域和作者信息，另存投稿版。` |
| 绘制插图 | `$paper-formatting-assistant 用附件数据画出浓度随时间变化的曲线，按栏宽插入 Word，并附上 Python 源码和矢量图。` |
| 指定绘图风格 | `$paper-formatting-assistant 对照组用紫色点划线，试验组用青绿色实线。各子图统一颜色和图例顺序，保留浅灰色横向网格。` |

## 用 Python 绘制论文插图

助手用 Python 绘制或重绘数据图、流程图和原理示意图，不调用 AI 生图工具。已有照片和实验原图会保留。数据不足时，助手会指出缺少的列或参数。单独运行 `paper.py format` 只处理文档排版。

如果你指定了颜色、线型或参考图，助手会优先按你的要求绘制。其余细节遵循投稿指南、学校模板和同一篇论文中的配图。默认风格参考 [Nature](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/) 和 [Science](https://www.science.org/content/page/instructions-preparing-initial-manuscript) 的制图建议，采用白底黑字和简洁的坐标轴。颜色由本项目选定，同时用线型或点形区分不同组别。投稿前仍需核对目标期刊的具体要求。

下图用同一组理论曲线比较三种画法。左图采用默认蓝橙配色，中图用实线和虚线区分两组数据，适合黑白印刷。右图按指定要求换成紫色和青绿色，并加上横向网格。

![相同数据在默认配色、黑白印刷和自定义配色下的对比](examples/style-comparison.png)

绘图脚本可读取一列横坐标和多列同量纲数据，绘制散点图、折线图或曲线。默认使用 `--style journal`，黑白印刷用 `--style mono`。颜色、线型、点形、线宽和网格都可以单独调整。

按最终栏宽绘图时，脚本默认输出 600 dpi PNG 和矢量 PDF，也支持 SVG 和 TIFF。图内中文默认用宋体，西文用 Times New Roman，上下标用 MathText。插入 Word 后，图题可以单独编辑。

### 复现绘图样稿

[下载绘图示例包](https://github.com/baimo0001/Paper-Formatting-Assistant/releases/latest/download/python-figure-example.zip) · [查看示例源码](examples/make_figures.py) · [查看 CSV 用法](paper-formatting-assistant/references/figures.md) · [下载绘图样稿](https://github.com/baimo0001/Paper-Formatting-Assistant/raw/refs/heads/main/examples/mixing-demo.docx)

在仓库根目录或解压后的 `python-figure-example` 目录中运行以下命令。示例使用假设参数计算理论浓度曲线，需要本机安装宋体和 Times New Roman。运行后可在新建的 `outputs/mixing-demo` 目录中看到混合槽示意图、浓度曲线、风格对照图和一页 Word 样稿。

```bash
python -m pip install -r requirements.txt
python examples/make_figures.py outputs/mixing-demo
```

<details>
<summary>查看混合槽示意图和浓度曲线在 Word 中的排版</summary>

![恒容混合槽的进出流示意图和两种流量下的理论浓度曲线](examples/mixing-preview.png)

</details>

## 如何选择排版规范

1. **先确定修改范围。** 如果只要求修复上下标，助手会保留原有字体和版式。
2. **提供了学校、学院、期刊或会议规范时，以所给材料为准。** 助手从指南或模板中整理本稿的规则，检查纸张、分节分栏、字体字号、行距和缩进，再排版和复核。已有专用模板时，优先在副本中保留原有结构。通过 Codex 使用时，你无需编写 JSON。
3. **未提供其他规范时，采用[天津大学本科生毕业设计（论文）2025 修订版排版核对表](paper-formatting-assistant/references/tju-2025.md)。** 正文中文用宋体小四，英文用 Times New Roman，行距固定为 20 磅，首行缩进 2 字符。论文题名和章节标题中的英文用黑体（SimHei）。英文摘要及其标签用 Times New Roman。只有明确指定天津大学本科届别时，才新设学校页眉和分节页码。

按其他规范排版时，模板中的表格间距会保留，字体、颜色和段距以所给规范为准。可通过 `use_english_defaults` 和 `use_black_headings` 控制默认英文字体和标题颜色。参见[外部规范操作说明](paper-formatting-assistant/references/external.md)和[双栏期刊规则示例](paper-formatting-assistant/references/journal-example.json)。示例中的期刊和参数仅用于演示。

## 用命令行处理 DOCX

下载[完整源码](https://github.com/baimo0001/Paper-Formatting-Assistant/archive/refs/heads/main.zip)，在仓库根目录运行以下命令。处理已有 DOCX 只需 `lxml`。生成样稿和新写段落还需 `python-docx`，绘图另需 `matplotlib`。分页复查使用 `pdfplumber` 读取本机导出的 PDF。运行全部测试时，`tests/requirements.txt` 还会安装用于生成合成测试页的 `reportlab`。

```bash
python -m pip install -r tests/requirements.txt
python examples/make_demo.py input.docx
python paper-formatting-assistant/scripts/paper.py audit input.docx --report before.json
python paper-formatting-assistant/scripts/paper.py fix input.docx -o fixed.docx
python paper-formatting-assistant/scripts/paper.py format input.docx -o formatted.docx --report after.json
python paper-formatting-assistant/scripts/paper.py audit formatted.docx --strict --report verified.json
python -m unittest discover -s tests -v
```

`audit` 只生成检查报告。`fix` 只修上下标。`format` 同时修复上下标并排版。上面的 `fixed.docx` 和 `formatted.docx` 都从同一份 `input.docx` 生成，便于比较。脚本会保留原稿，遇到同名输出文件时停止写入。

### 讲义模式与分页复查

带有速查页的讲义即使能跳到正确章节，页码数字也可能停留在旧位置。讲义模式保留原稿的纸型、页边距、字号、行高和分页设置，补齐表格空行，收紧部分段距和单元格留白。实际页数仍需在渲染后核对。

```bash
python paper-formatting-assistant/scripts/paper.py format notes.docx --handout -o handout.docx --report layout.json
python paper-formatting-assistant/scripts/paper.py audit handout.docx --handout --strict --report verified-handout.json
```

把排版前后的文档用同一个 Word 或 LibreOffice 环境分别导出为 `notes.pdf` 和 `handout.pdf`，再运行下方命令。论文也可以使用同一套分页检查。

```bash
python paper-formatting-assistant/scripts/check_pages.py handout.docx handout.pdf --before notes.pdf --report pages.json
```

需要固定页数时，另加 `--expect-pages N`。`audit --strict` 遇到尚未解决的格式问题、`check_pages.py` 遇到需要复核的页面时，都会返回退出码 1。数字链接按物理页比较，分节重编号的文档还要核对印刷页码。报告字段和适用限制见[交稿复核](paper-formatting-assistant/references/review.md)。

### 使用其他学校或期刊的规则

请先准备 `template.docx` 和 `manuscript.docx`。第一条命令生成的 `template.json` 列出页面设置、样式继承和文字片段的直接格式，默认不导出段落原文。再结合正式指南，按[规则说明](paper-formatting-assistant/references/external.md)整理 `rules.json`，供后两条命令使用。

```bash
python paper-formatting-assistant/scripts/template_info.py template.docx --report template.json
python paper-formatting-assistant/scripts/paper.py audit manuscript.docx --profile rules.json --report check.json
python paper-formatting-assistant/scripts/paper.py format manuscript.docx --profile rules.json -o submission.docx --report result.json
```

## 交稿前的复核

- **检查报告。** 在 `review.unresolved` 查看待处理项目，按 `result_layout.typography` 中的段落位置核对实际格式和目标值。检查标题纯黑、正文中英文字体、表格前后各一行的间距，复核超宽对象和未能识别的封面表格。排版后还要检查实际页面。
- **上下标和公式。** 脚本会扫描正文、表格、普通文本框、页眉页脚、脚注和尾注。域、链接、代码、修订、内容控件和原生公式中的特殊上下标会保留并报告。图片与嵌入对象中的文字需另查。撰写新稿时可参考[可编辑公式与三线表示例](paper-formatting-assistant/references/authoring.md)。
- **页面与引用。** 标题识别依赖样式、编号和上下文。请在交稿所用的设备上确认字体和分页，检查封面、无样式题名、目录、跨页图表、参考文献体例和引文对应关系。缺少字体时，阅读器可能自动替换。
- **稿件隐私。** 脚本在本地处理常规 DOCX。检查报告可能包含段落位置、样式名和书签等信息，请与原稿一起妥善保管。
- **适用范围。** 仓库仅收录规则摘要、工具和自制示例。学校和期刊的正式要求以适用于当前稿件的版本为准。字符格式不能用于判断文本由谁撰写。

[MIT License](LICENSE)
