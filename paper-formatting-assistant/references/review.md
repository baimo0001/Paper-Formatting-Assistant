# 交稿复核

先在副本上处理，检查实际要交付的 DOCX。不要把检查报告、原稿或渲染中间件发到公开仓库。

## 1. 核对规则和范围

- 默认论文使用天津大学 2025 修订版的适用条款。外部规范沿用 `--profile 同一份规则.json`。无封面、无摘要的正文片段可用 `--body`。明确采用紧凑讲义版式时用 `--handout`，不要与 `--year`、`--profile` 或 `--body` 混用。
- 首次 `audit` 先查角色、表格与图片总数。确认首页的编号表、图题没有被当作封面或正文。封面、域、原生公式、修订、代码和复杂控件需要人工核对。检查前后公式、表格、图片、域、书签和内部链接。保留源数据、公式和链接目标。
- `audit --strict` 只读，发现自动检查范围内的未解决问题时退出码为 1。未加此选项时 `audit` 可用于预检。`review.render_checked` 始终为 false，文字检查不能替代页面检查。

## 2. 阅读 DOCX 报告

`layout` 记录初检，`result_layout` 记录排版后的复查。检查 `review.unresolved` 及各项明细。外部规则单独使用 `paragraph_changes`、`section_changes`、`manual_checks` 和 `warnings`。

| 默认报告字段 | 核查方法 |
| --- | --- |
| `typography`、`typography_counts` | 按段落位置看实际值和目标值。核对样式继承、局部字体、字号、标题对齐、段前后、首行缩进与正文行距。标题段距允许规范区间内的值。含行内公式的正文允许单倍行距。讲义模式不以论文字号、行距和缩进判错。 |
| `page_setup`、`width_changes` | 页边距和宽度以 mm 计。检查表格、图和公式编号位置。`manual` 有说明时按原件复核，尤其注意浮动图表和特殊分栏。 |
| `table_gap_changes`、`figure_gap_changes` | 表题与表格之间不插空行。普通表格整体外侧与相邻正文之间留一行。图与题注紧邻，图组外侧与相邻正文留一行间距。 |
| `heading_color_changes`、`protected_headings` | 检查文字、主题色、链接及自动编号的实际显示。 |
| `math_objects`、`numeric_links`、`missing_bookmarks` | 原生数学对象单独计数。跳转目标存在也可能显示旧页码，检查渲染结果。 |

## 3. 导出并逐页查看

用同一渲染器、相同字体环境导出原件与排版稿。检查 PDF 中文能否正常显示，公式上下标、图片、表格和页码是否完整。只提供 DOCX 时，主动使用本机可用渲染工具。PDF 应对应本次输出，避免使用旧缓存。

```bash
python -B scripts/check_pages.py output.docx output.pdf --before original.pdf --report pages.json
```

没有原稿 PDF 可省略 `--before`。仅在有明确页数要求时加 `--expect-pages N`。脚本根据可提取文字、图片与链接坐标提示问题，存在待核项时返回 1。核对 `issues`，调整后重新渲染，逐页比对页末与下一页开头。

- `page_count_change` 表示页数变化超过 20%。`sparse_page` 表示非末页的可见内容止于正文区前 40%。这是复核提示。检查段前分页、手动分页、连续的与下段同页设置，保留确有需要的分章和分节，不用缩小字号、裁图或删正文凑页数。
- `page_link` 对照可解析的数字链接和物理页。`check_link_coverage` 提示链接可能未完整导出。罗马数字、分节起始页码、非页码的数字链接和正文手写的页码须逐项核对。优先保留或使用 PAGEREF 域。确认目标后才更新显示，不能按页数差整体偏移。
- `outside_margins` 检查单节正文区的左右越界。`check_equation_label` 提示可识别的独立公式编号未完整提取。检查制表位、换行和数学字体。多节、旋转页面、图片型 PDF、文字过少、字体映射异常需要查看原页。缺少清晰依据时说明限制，不将自动检查当作全文合规证明。
