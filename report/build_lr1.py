#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сборщик отчёта по лабораторной работе № 1 (UEFI/SecureBoot).

Оформление – по требованиям к отчётному заданию по курсу «Защита операционных
систем»: отчёт состоит из описания настроек (таблица из 4 столбцов), описания
проверок (таблица из 2 столбцов) и протокола выполнения проверок (таблица из
3 столбцов, в столбце «Свидетельство» – снимок экрана).

Титульный лист повторяет образец из отчёта по ЛР2 (УрФУ, ИРИТ-РтФ,
Департамент информационных технологий и автоматики, Екатеринбург, 2026).

Использование:
    python3 report/build_lr1.py
"""

import os
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_report as R  # noqa: E402

CENTER = WD_ALIGN_PARAGRAPH.CENTER
RIGHT = WD_ALIGN_PARAGRAPH.RIGHT

# подписи рисунков в этом отчёте – со средним тире, как в требованиях
R.FIG_DASH = '–'

TITLE = {
    'vuz': 'Министерство науки и высшего образования Российской Федерации',
    'organization': '«Уральский федеральный университет\n\xa0имени первого Президента России Б.Н. Ельцина»',
    'kafedra': 'Институт радиоэлектроники и информационных технологий – РтФ '
               'Департамент информационных технологий и автоматики',
    'lab': 'по лабораторной работе № 1',
    'disciplina': 'Защита операционных систем',
    'theme': 'Среда предзагрузки UEFI и механизм SecureBoot',
    'student': 'Титеев Е.О.',
    'group': 'РИ-341001',
    'teacher': 'Домуховский Николай Анатольевич',
    'city': 'Екатеринбург',
    'year': '2026',
}


def title_page(doc):
    def para(text='', size=14, bold=False, align=CENTER, after=0, before=0):
        p = doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.space_after = Pt(after)
        pf.space_before = Pt(before)
        if text:
            r = p.add_run(text)
            R.set_run_font(r, size=size, bold=bold)
        return p

    para(TITLE['vuz'])
    para(TITLE['organization'], after=18)
    para(TITLE['kafedra'], after=48)
    para('ОТЧЁТ', 20, bold=True, after=6)
    para(TITLE['lab'], 16, bold=True, after=6)
    para('по дисциплине «' + TITLE['disciplina'] + '»', after=6)
    para('Тема: ' + TITLE['theme'], bold=True, after=6)
    para('', after=60)

    for line in ['Выполнил: ' + TITLE['student'],
                 'Группа: ' + TITLE['group'],
                 'Проверил: ' + TITLE['teacher']]:
        para(line, align=RIGHT)

    # отбивка до города и года – как в образце (7 пустых строк)
    for _ in range(7):
        para('')
    para(TITLE['city'])
    para(TITLE['year'])

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def polish_tables(doc):
    """Строка таблицы не разрывается между страницами, шапка повторяется."""
    for table in doc.tables:
        for idx, row in enumerate(table.rows):
            tr_pr = row._tr.get_or_add_trPr()
            cant_split = OxmlElement('w:cantSplit')
            tr_pr.append(cant_split)
            if idx == 0:
                header = OxmlElement('w:tblHeader')
                header.set(qn('w:val'), 'true')
                tr_pr.append(header)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'Отчет_ЛР1.md')
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, 'Отчет_ЛР1.docx')

    with open(src, encoding='utf-8') as f:
        lines = f.read().splitlines()

    doc = Document()
    R.setup_styles(doc)
    R.setup_section(doc)
    title_page(doc)

    last = R.render(doc, lines, src)
    polish_tables(doc)
    doc.save(dst)
    print(f'Готово: {dst} (последний рисунок: {last})')


if __name__ == '__main__':
    main()
