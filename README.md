# Paper Formatting Assistant · 论文排版助手

一个用于 Word 论文的 Codex Skill。把 `CO₂` 中的特殊字符 `₂` 换成普通数字 `2`，再应用 Word 原生下标。离子电荷、单位指数也能直接选中、修改和取消上下标。支持按照学校或期刊规范整理全文，也可以只做检查。

[查看技能说明](paper-formatting-assistant/SKILL.md) · [下载 Word 实测样稿](https://github.com/baimo0001/Paper-Formatting-Assistant/raw/refs/heads/main/examples/formatted.docx) · [查看外部规范示例](paper-formatting-assistant/references/journal-example.json)

## 在 Word 里验证效果

打开[示例文档](examples/formatted.docx)，选中第一章标题里 CO 右下方的数字 2。在 Word 的“开始”选项卡里，下标按钮应处于启用状态。取消下标，数字会回到基线。再分别选中标题和第一段中的 CO，对比两处字体。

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

## 规范如何选择

1. 先执行本次明确的修改范围和要求。只修上下标时，保留现有排版。
2. 有学校、学院、期刊或会议规范时，以这些要求为准。助手阅读指南或模板，整理成本次专用的规则，再检查、应用和复核。可处理不同纸张、分节分栏、字体字号、行距、首行或悬挂缩进等。遇到特定模板，优先在副本中保留其结构。用户无需编写 JSON。
3. 没有其他规范时，使用[天津大学本科生毕业设计（论文）2025 修订版排版核对表](paper-formatting-assistant/references/tju-2025.md)。默认正文为宋体小四、英文 Times New Roman，固定行距 20 磅，首行缩进 2 字符。论文题名和章节标题中的英文用黑体（SimHei）。英文摘要及其标签用 Times New Roman。只有明确指定天津大学本科届别时才新设学校页眉和分节页码。

外部规范明确指定的字体优先。需要完整保留模板中的西文字体时，可在本次规则中关闭 `use_english_defaults`。示例双栏参数仅演示用法。具体要求见[外部规范操作说明](paper-formatting-assistant/references/external.md)。

## 不使用 Skill 也能运行

在仓库根目录运行以下命令。处理已有 DOCX 只需 `lxml`。生成样稿、新写论文段落或运行测试还需 `python-docx`。脚本拒绝覆盖原稿和已存在的输出文件。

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
- 遇到域、链接、代码、修订、内容控件和原生公式中的特殊上下标时，保留并报告。已有图片和嵌入对象中的文字需另查。新稿可使用[可编辑公式与三线表示例](paper-formatting-assistant/references/authoring.md)。
- 标题识别依赖样式、编号和上下文。封面、无样式题名、参考文献体例、目录刷新、跨页图表、引文对应关系等需结合原稿复核。字体未安装时阅读器可能替换字体。交付前请在目标环境确认分页。
- 仓库只包含规则摘要、工具和自制示例。各校或期刊的正式要求以适用于该稿件的版本为准。字符格式无法判断文本由谁撰写。

[MIT License](LICENSE)
