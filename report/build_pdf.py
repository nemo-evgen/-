# -*- coding: utf-8 -*-
"""Сборка отчёта в формате PDF (reportlab, шрифт DejaVu Serif — кириллица)."""

import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content  # noqa: E402

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("Serif", os.path.join(FONT_DIR, "DejaVuSerif.ttf")))
pdfmetrics.registerFont(TTFont("Serif-Bold", os.path.join(FONT_DIR, "DejaVuSerif-Bold.ttf")))
pdfmetrics.registerFont(TTFont("Mono", os.path.join(FONT_DIR, "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                              italic="Serif", boldItalic="Serif-Bold")

PAGE_W, PAGE_H = A4
LEFT, RIGHT, TOP, BOTTOM = 3.0 * cm, 1.5 * cm, 2.0 * cm, 2.0 * cm
TEXT_W = PAGE_W - LEFT - RIGHT

BODY = ParagraphStyle("body", fontName="Serif", fontSize=11.5, leading=17,
                      alignment=TA_JUSTIFY, firstLineIndent=1.25 * cm, spaceAfter=0)
BODY_NOIND = ParagraphStyle("body_noind", parent=BODY, firstLineIndent=0)
H1 = ParagraphStyle("h1", fontName="Serif-Bold", fontSize=14, leading=20,
                    spaceBefore=14, spaceAfter=8, alignment=TA_LEFT)
H2 = ParagraphStyle("h2", fontName="Serif-Bold", fontSize=12.5, leading=18,
                    spaceBefore=12, spaceAfter=6, alignment=TA_LEFT)
CAPTION = ParagraphStyle("caption", fontName="Serif", fontSize=9.5, leading=13,
                         spaceBefore=8, spaceAfter=4, alignment=TA_LEFT)
CELL = ParagraphStyle("cell", fontName="Serif", fontSize=7.8, leading=10.2,
                      alignment=TA_LEFT)
CELL_C = ParagraphStyle("cell_c", parent=CELL, alignment=TA_CENTER)
CELL_H = ParagraphStyle("cell_h", parent=CELL, fontName="Serif-Bold")
CELL_MONO = ParagraphStyle("cell_mono", parent=CELL, fontName="Mono", fontSize=6.6, leading=8.6)
NOTE = ParagraphStyle("note", parent=BODY, fontName="Serif", fontSize=10.5,
                      leading=15, leftIndent=0.5 * cm, rightIndent=0.5 * cm)


class Doc(BaseDocTemplate):
    def __init__(self, filename):
        BaseDocTemplate.__init__(self, filename, pagesize=A4, leftMargin=LEFT,
                                 rightMargin=RIGHT, topMargin=TOP, bottomMargin=BOTTOM,
                                 title="Отчёт по лабораторной работе №2",
                                 author="", subject="Защита операционных систем")
        frame = Frame(LEFT, BOTTOM, TEXT_W, PAGE_H - TOP - BOTTOM, id="main")
        self.addPageTemplates([PageTemplate(id="all", frames=[frame], onPage=self.footer)])

    @staticmethod
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Serif", 9)
        canvas.drawCentredString(PAGE_W / 2.0, 1.1 * cm, str(doc.page))
        canvas.restoreState()


def table_flowable(spec, number):
    header = [Paragraph(str(h), CELL_H) for h in spec["header"]]
    data = [header]
    for row in spec["rows"]:
        cells = []
        for value in row:
            if isinstance(value, tuple) and value and value[0] == "placeholder":
                cells.append(Paragraph(f"[ скриншот {value[1]} ]", CELL_C))
            else:
                text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                text = text.replace("\n", "<br/>")
                style = CELL_MONO if ("icacls" in str(value) or str(value).startswith("chml")) else CELL
                cells.append(Paragraph(text, style))
        data.append(cells)

    widths = spec.get("widths")
    if widths:
        scale = TEXT_W / float(sum(widths))
        widths = [w * scale for w in widths]      # значения уже в пунктах
    else:
        widths = [TEXT_W / len(header)] * len(header)

    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#808080")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6E6E6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    for i, row in enumerate(spec["rows"], start=1):
        for j, value in enumerate(row):
            if isinstance(value, tuple) and value and value[0] == "placeholder":
                style.append(("BACKGROUND", (j, i), (j, i), colors.HexColor("#F2F2F2")))
    t.setStyle(TableStyle(style))

    caption = spec.get("caption")
    if caption:
        cap = Paragraph(f"Таблица {number} — {caption}", CAPTION)
        if len(spec["rows"]) <= 10:          # короткие таблицы не разрываем
            return KeepTogether([cap, t, Spacer(1, 8)])
        return [cap, t, Spacer(1, 8)]
    return t


def build(out_path):
    doc = Doc(out_path)
    story = []
    table_no = 0

    # ------------------------------------------------------------ титул
    def center(text, size=11.5, bold=False, space_after=0):
        st = ParagraphStyle("t", parent=BODY_NOIND, alignment=TA_CENTER,
                            fontName="Serif-Bold" if bold else "Serif", fontSize=size,
                            leading=size * 1.4, spaceAfter=space_after)
        story.append(Paragraph(text, st))

    center("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ", 10.5)
    center("РОССИЙСКОЙ ФЕДЕРАЦИИ", 10.5)
    center("_________________________________________________", 10.5)
    center("(наименование образовательной организации)", 8.5, space_after=24)
    story.append(Paragraph("Кафедра _________________________________", BODY_NOIND))
    story.append(Spacer(1, 3.5 * cm))
    center("ОТЧЁТ", 20, bold=True, space_after=8)
    center("по лабораторной работе № 2", 12, space_after=6)
    center("по курсу «Защита операционных систем»", 12, space_after=20)
    center("Управление доступом к объектам:", 12, bold=True, space_after=4)
    center("ACL, привилегии, Mandatory Integrity Control", 12, bold=True)
    story.append(Spacer(1, 3.5 * cm))
    for label in ("Выполнил студент: ______________________ / ____________________ /",
                  "Группа: ______________________________________",
                  "Проверил: ____________________________ / ____________________ /",
                  "Оценка: ____________  «____» ______________ 20____ г."):
        story.append(Paragraph(label, BODY_NOIND))
        story.append(Spacer(1, 10))
    story.append(PageBreak())

    # ------------------------------------------------------------ содержание
    story.append(Paragraph("Содержание", H1))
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
        indent = 0.8 * cm if item[:3] in ("5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7") else 0
        st = ParagraphStyle("toc", parent=BODY_NOIND, fontSize=11, leading=16, leftIndent=indent)
        story.append(Paragraph(item, st))
    story.append(PageBreak())

    # ------------------------------------------------------------ тело
    for block in content.build():
        kind = block[0]
        if kind == "h1":
            story.append(Paragraph(block[1].replace("&", "&amp;"), H1))
        elif kind == "h2":
            story.append(Paragraph(block[1].replace("&", "&amp;"), H2))
        elif kind == "p":
            text = (block[1].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            story.append(Paragraph(text, BODY))
        elif kind == "note":
            text = (block[1].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"<i>{text}</i>", NOTE))
            story.append(Spacer(1, 6))
        elif kind == "pn":
            for i, item in enumerate(block[1], start=1):
                text = (f"{i}) {item}").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(text, BODY))
        elif kind == "bul":
            for item in block[1]:
                text = ("\u2013 " + item).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(text, BODY))
        elif kind == "code":
            st = ParagraphStyle("code", fontName="Mono", fontSize=8, leading=11,
                                leftIndent=0.75 * cm, spaceBefore=4, spaceAfter=4)
            story.append(Paragraph(block[1].replace("&", "&amp;"), st))
        elif kind == "table":
            table_no += 1
            result = table_flowable(block[1], table_no)
            if isinstance(result, list):
                story.extend(result)
            else:
                story.append(result)
            story.append(Spacer(1, 6))
        elif kind == "pagebreak":
            story.append(PageBreak())

    doc.build(story)
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "Отчёт_ЛР2_ACL_и_привилегии.pdf"
    print(build(out))
