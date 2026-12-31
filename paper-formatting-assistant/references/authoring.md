# 生成新段落时直接写入 Word 格式

使用 `python-docx`。将本技能 `scripts/` 加入 Python 模块搜索路径即可导入 `author.py`。以下片段演示默认版式的新正文。若有外部规范，按实际模板设置标题、栏宽、编号等。已有稿件用 `paper.py` 定点处理，不要重建原稿。需要绘制插图时，按 [Python 绘图与插图](figures.md) 运行作图代码，再用 `add_figure` 插入图片与独立图题。

```python
from docx import Document
from author import write, term, frac, math_inline, display, three_line

doc = Document()
doc.add_heading("第一章　符号说明", level=1)
doc.add_heading("1.1　组分与浓度", level=2)
p = doc.add_paragraph()
write(p, "CO_{2}、NH_{4}^{+}、SO_{4}^{2−} 和 10^{−3} mol·L^{−1}。")
p = doc.add_paragraph("组分")
math_inline(p, term("i"))
p.add_run("的浓度由该组分的物质的量与溶液体积之比给出。")
display(doc, "1-1", term("c","i"), term("=",upright=True),
        frac(term("n","i"), term("V")))
doc.add_paragraph("表1-1　符号及含义")
three_line(doc, [["符号", "含义"], ["CO_{2}", "二氧化碳"],
                 ["SO_{4}^{2−}", "硫酸根离子"]], [53, 93.6])
doc.save("草稿.docx")
```

新建的草稿仍需执行一次 `paper.py format`。默认用 Word 的 Title 和 Heading 样式标明题名与标题，再分别检查英文标题的黑体和正文的 Times New Roman。使用指定期刊或学校的模板时，保留模板的样式名称，在本次规则中标明其角色和字体。

- `write` 接受普通文本以及显式 `_{…}`、`^{…}`，仅处理单层，不推测裸数字，写入后标记消失。符号用数学负号 `−`，电荷数字在前、符号在后。电荷、同位素、单位与指数需由内容决定。不要把程序、原始数据或嵌套公式交给它。数值和单位之间可用不换行空格避免拆行。
- `term` 创建数学变量，可传 `sub` 或 `sup` 或同时传入两者。数字下标自动正体，文字说明型下标可传 `term("in",upright=True)`。`math_inline`、`frac`、`display` 生成原生 OMML。每次创建新元素，重复使用同一个 XML 节点会把它从先前公式中移走。`display` 的默认可用宽度 146.6 mm 取自内置版式。外部稿件显式传 `width_mm`（当前正文或栏宽）、`latin`、`size_pt` 和 `wrap`（如 `"({})"` 或 `"[{}]"`）。编号可用 `1`、`2.1`、`B-3` 等。长式需核对换行和编号有无遮挡。复杂表达式应另用经验证的数学排版方法。
- `three_line` 第一行是表头，参数为字符串矩阵和以毫米计的列宽。列宽合计不得超过参数 `width_mm`（内置默认 146.6 mm）。外部版式使用目标栏宽，仅在适用时创建三线表。使用外部规范时，运行 `format` 必带 `--profile`。原模板已有表格时优先填单元格，保留合并关系。
- 已有编号模板要沿用多级列表，不重复写编号。无模板时使用标题 1–3 或相应大纲级别，显式写好章节序号；章名称中避免 Markdown 井号。仅内置规范要求的目录使用 Word 的三级目录域，含正文及其后章节，排除摘要和目录自身。需要目录但模板没有时，在指定位置插入原生目录并更新。期刊稿件不自行添加目录。没有真实页码时不要编造。
- 若需独立处理普通数字错误，先确定局部含义。在已知普通段落中新写该短语，或仅切开相应文字片段、继承原属性、对数字设置 `font.subscript=True` 或 `font.superscript=True`。单位、型号、文献号、公式编号不能一并转换。对 `SO4^{2-}` 一类歧义混合写法逐个核对后再生成，禁止通篇正则猜测。
