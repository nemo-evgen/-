# -*- coding: utf-8 -*-
"""Сборка отчёта в формате DOCX (Times New Roman 14, 1.5 интервала, А4)."""

import os
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content  # noqa: E402

FONT = "Times New Roman"
MONO = "Courier New"


# ------------------------------------------------------------------ утилиты
def set_run_font(run, name=FONT, size=14, bold=None, italic=None, mono=False):
    run.font.name = MONO if mono else name
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), MONO if mono else name)


def shade(element, fill):
    """Заливка ячейки или абзаца."""
    if element.tag.endswith("tc"):
        pr = element.find(qn("w:tcPr"))
    else:
        pr = element.find(qn("w:pPr"))
        if pr is None:
            pr = OxmlElement("w:pPr")
            element.insert(0, pr)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pr.append(shd)


def cell_shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def cell_borders(cell, color="808080", sz=6, dashed=False):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "dashed" if dashed else "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def set_cell_margins(table, top=40, bottom=40, left=70, right=70):
    tblPr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for edge, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), str(value))
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    tblPr.append(margins)


def add_page_number(paragraph):
    run = paragraph.add_run()
    for instr in ("PAGE",):
        fldChar1 = OxmlElement("w:fldChar")
        fldChar1.set(qn("w:fldCharType"), "begin")
        instrText = OxmlElement("w:instrText")
        instrText.set(qn("xml:space"), "preserve")
        instrText.text = instr
        fldChar2 = OxmlElement("w:fldChar")
        fldChar2.set(qn("w:fldCharType"), "end")
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar2)
    set_run_font(run, size=11)


# ------------------------------------------------------------------ документ
def build(out_path):
    doc = Document()

    # --- страница
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    text_width = 21 - 3.0 - 1.5  # 16.5 см

    # --- базовый стиль
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)
    pf.first_line_indent = Cm(1.25)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size in (("Heading 1", 16), ("Heading 2", 14)):
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.paragraph_format.first_line_indent = Cm(0)
        st.paragraph_format.space_before = Pt(12 if size == 16 else 10)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.line_spacing = 1.5
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        st.paragraph_format.keep_with_next = True

    # --- нижний колонтитул с номером страницы
    footer_p = section.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer_p)

    # ---------------------------------------------------------------- титул
    def titled(text, size=14, bold=False, space_before=0, space_after=0, align=WD_ALIGN_PARAGRAPH.CENTER):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold)
        return p

    titled("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ", 12)
    titled("РОССИЙСКОЙ ФЕДЕРАЦИИ", 12)
    titled("_________________________________________________", 12)
    titled("(наименование образовательной организации)", 10, space_after=24)
    titled("Кафедра _________________________________", 12, align=WD_ALIGN_PARAGRAPH.LEFT)

    for _ in range(4):
        titled("", 12)

    titled("ОТЧЁТ", 20, bold=True, space_after=6)
    titled("по лабораторной работе № 2", 14, space_after=6)
    titled("по курсу «Защита операционных систем»", 14, space_after=18)
    titled("Управление доступом к объектам:", 14, bold=True)
    titled("ACL, привилегии, Mandatory Integrity Control", 14, bold=True, space_after=48)

    for label in ("Выполнил студент: ______________________ / ____________________ /",
                  "Группа: ______________________________________",
                  "Проверил: ____________________________ / ____________________ /",
                  "Оценка: ____________  «____» ______________ 20____ г."):
        titled(label, 13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=10)

    for _ in range(6):
        titled("", 12)
    titled("20____ г.", 13)

    # ---------------------------------------------------------------- содержание
    doc.add_page_break()
    titled("Содержание", 16, bold=True, space_after=12, align=WD_ALIGN_PARAGRAPH.LEFT)
    toc = [
        "1 Общие сведения",
        "2 Описание выполненных настроек",
        "3 Описание проверок",
        "4 Результат выполнения проверок (протокол)",
        "5 Ответы на вопросы задания и обоснование результатов",
        "5.1 Порядок применения ACL и эффективные права (п.3.1.1)",
        "5.2 Матрица разрешений и запретов (п.3.1.1)",
        "5.3 Момент проверки ACL (п.3.1.2)",
        "5.4 Соответствие прав маски доступа и операций (п.3.1.3)",
        "5.5 Политика доступа к каталогам (п.3.2)",
        "5.6 Привилегии и обход ограничений ACL (п.3.3)",
        "5.7 Работа с Mandatory Integrity Control (п.3.4)",
        "6 Возникшие проблемы и способы их решения",
        "7 Выводы",
        "Приложение А. Чек-лист съёмки свидетельств",
    ]
    for item in toc:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(4)
        indent = Cm(0.75) if item[0].isdigit() and "." in item[:4] else Cm(0)
        p.paragraph_format.left_indent = indent
        run = p.add_run(item)
        set_run_font(run, size=13)

    doc.add_page_break()

    # ---------------------------------------------------------------- тело
    table_no = 0

    def add_paragraph(text, size=14, bold=False, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                      space_before=0, space_after=0):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(1.25) if indent else Cm(0)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold)
        return p

    def add_table(spec):
        nonlocal table_no
        table_no += 1
        header = spec["header"]
        rows = spec["rows"]
        widths = spec.get("widths")
        font_size = spec.get("font", 9)
        row_height = spec.get("row_height")
        caption = spec.get("caption")

        if caption:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = True
            run = p.add_run(f"Таблица {table_no} — {caption}")
            set_run_font(run, size=11)

        table = doc.add_table(rows=1, cols=len(header))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        set_cell_margins(table)

        # фиксированная разметка
        tblPr = table._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.append(layout)

        if widths:
            scale = text_width / sum(widths)
            widths = [w * scale for w in widths]

        hdr = table.rows[0]
        repeat_header(hdr)
        for i, text in enumerate(header):
            cell = hdr.cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(text))
            set_run_font(run, size=font_size, bold=True)
            cell_shade(cell, "E6E6E6")
            if widths:
                cell.width = Cm(widths[i])

        for row_data in rows:
            row = table.add_row()
            if row_height:
                row.height = Cm(row_height)
            for i, value in enumerate(row_data):
                cell = row.cells[i]
                if widths:
                    cell.width = Cm(widths[i])
                cell.text = ""

                if isinstance(value, tuple) and value and value[0] == "placeholder":
                    code = value[1]
                    cell_shade(cell, "F2F2F2")
                    cell_borders(cell, color="808080", sz=6, dashed=True)
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.first_line_indent = Cm(0)
                    p.paragraph_format.line_spacing = 1.0
                    run = p.add_run(f"[ скриншот {code} ]")
                    set_run_font(run, size=font_size, italic=True)
                    continue

                for j, line in enumerate(str(value).split("\n")):
                    p = cell.paragraphs[0] if j == 0 else cell.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.first_line_indent = Cm(0)
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.space_after = Pt(0)
                    mono = "icacls" in line or line.startswith("chml") or "%" in line
                    run = p.add_run(line)
                    set_run_font(run, size=font_size - 0.5 if mono else font_size, mono=mono)

        # пустой абзац после таблицы
        add_paragraph("", size=8, indent=False)
        return table

    for block in content.build():
        kind = block[0]
        if kind == "h1":
            doc.add_paragraph(block[1], style="Heading 1")
        elif kind == "h2":
            doc.add_paragraph(block[1], style="Heading 2")
        elif kind == "p":
            add_paragraph(block[1])
        elif kind == "note":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(1.25)
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.right_indent = Cm(0.5)
            run = p.add_run(block[1])
            set_run_font(run, size=12, italic=True)
        elif kind == "pn":
            for i, item in enumerate(block[1], start=1):
                add_paragraph(f"{i}) {item}")
        elif kind == "bul":
            for item in block[1]:
                add_paragraph(f"\u2013 {item}")
        elif kind == "code":
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.line_spacing = 1.0
            run = p.add_run(block[1])
            set_run_font(run, size=9, mono=True)
        elif kind == "table":
            add_table(block[1])
        elif kind == "pagebreak":
            doc.add_page_break()

    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "Отчёт_ЛР2_ACL_и_привилегии.docx"
    print(build(out))
