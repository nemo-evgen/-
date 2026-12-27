#!/usr/bin/env python3
"""Сборка отчёта повторного прогона ЛР2; изображения отдельно от таблиц."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_BREAK
import build_report as R

HERE = Path(__file__).resolve().parent
SRC = HERE / 'Отчет_ЛР2_новый_прогон.md'
DST = HERE / 'Отчет_ЛР2_новый_прогон.docx'

def main():
    # Титульный лист ЛР3 ранее скопирован из титульного образца ЛР2.
    doc = Document(str(HERE / 'Отчет_ЛР3.docx'))
    body = doc._element.body
    keep = {p._element for p in doc.paragraphs[:20]}
    for el in list(body):
        if el.tag.endswith('}sectPr') or el in keep:
            continue
        body.remove(el)
    p = doc.paragraphs[6]
    p.runs[0].text = 'Тема: Управление доступом к объектам в Windows: ACL, привилегии, мандатный контроль целостности'
    for r in p.runs[1:]: r.text = ''
    R.setup_styles(doc)
    R.setup_section(doc)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    R.FIG_DASH = '–'
    n = R.render(doc, SRC.read_text(encoding='utf-8').splitlines(), str(SRC))
    doc.save(str(DST))
    print(f'{DST}: {n} изображений')

if __name__ == '__main__': main()
