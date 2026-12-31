"""Generate an intentionally unformatted, synthetic DOCX for the quick start."""

import argparse
from pathlib import Path

from docx import Document
from docx.shared import Mm


def create(path):
    doc = Document()
    doc.core_properties.title = "化学式和计量单位中的上下标"
    doc.core_properties.author = ""
    doc.core_properties.comments = ""
    for level in (1, 2, 3):
        font = doc.styles[f"Heading {level}"].font
        font.bold = False
        font.italic = False
    doc.add_heading("第一章 CO₂ 与离子电荷的排版", 1)
    doc.add_paragraph(
        "二氧化碳的化学式 CO₂ 中，数字 2 表示一个分子含有两个氧原子。选中右下角的数字，"
        "在 Word 的“开始”选项卡中可以看到下标按钮已启用。取消下标后，数字会回到字母所在的基线。"
    )
    doc.add_heading("1.1 SO₄²⁻ 中的两种数字", 2)
    doc.add_paragraph(
        "硫酸根离子 SO₄²⁻ 中，下标 4 表示氧原子个数。右上角的数字 2 和负号一起表示离子带两个单位的负电荷。"
        "编辑时，电荷数和负号应在同一高度，氧原子个数则应留在右下方。"
    )
    doc.add_paragraph("表1-1 化学式与单位中的上下标")
    rows = [
        ["示例", "下标", "上标", "核对要点"],
        ["CO₂", "2", "无", "氧原子个数"],
        ["NH₄⁺", "4", "+", "正号单独上移"],
        ["SO₄²⁻", "4", "2−", "电荷数与负号同高"],
        ["mol·L⁻¹", "无", "−1", "负号和数字一起上移"],
    ]
    table = doc.add_table(rows=len(rows), cols=4)
    table.autofit = False
    for j, mm in enumerate([34, 24, 24, 64.6]):
        table.columns[j].width = Mm(mm)
        for i, row in enumerate(rows):
            cell = table.cell(i, j)
            cell.width = Mm(mm)
            cell.text = row[j]
            cell.paragraphs[0].alignment = 1
    doc.add_paragraph("表1-1中，负号和相邻数字应当同时上移，保持在同一高度。")
    doc.add_heading("1.2 Word 中的英文字体", 2)
    doc.add_paragraph(
        "对比章标题和首段中的 CO₂。选中标题中的字母 CO，字体栏应显示黑体。选中正文中的相同字母，"
        "字体栏应显示 Times New Roman。两处的数字 2 均应保留下标格式。"
    )
    doc.add_heading("1.2.1 单位与样品编号", 3)
    doc.add_paragraph(
        "以样品 B12 为例，若标注的浓度为 2.0 × 10⁻³ mol·L⁻¹，两个负指数都应使用上标。"
        "样品编号中的 12 属于名称，应与字母 B 保持在同一基线上。"
    )
    with path.open("xb") as out:
        doc.save(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    create(parser.parse_args().output)
