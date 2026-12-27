#!/usr/bin/env python3
"""Сборка отчёта по новому прогону ЛР3: титульный лист из Отчет_ЛР3.docx, тело из Markdown."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_BREAK
import build_report as R

HERE = Path(__file__).resolve().parent
SRC = HERE / 'Отчет_ЛР3_новый_прогон.md'
DST = HERE / 'Отчет_ЛР3_новый_прогон.docx'
TITLE_TEMPLATE = HERE / 'Отчет_ЛР3.docx'


def main():
    doc = Document(str(TITLE_TEMPLATE))
    body = doc._element.body
    keep = {p._element for p in doc.paragraphs[:20]}
    for el in list(body):
        if el.tag.endswith('}sectPr') or el in keep:
            continue
        body.remove(el)
    R.setup_styles(doc)
    R.setup_section(doc)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    R.FIG_DASH = '–'
    n = R.render(doc, SRC.read_text(encoding='utf-8').splitlines(), str(SRC))
    doc.save(str(DST))
    print(f'{DST}: {n} изображений')


if __name__ == '__main__':
    main()
