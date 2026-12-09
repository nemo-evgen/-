#!/usr/bin/env python3
"""Build LR3 from Markdown and the user's LR2 title-page template."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_BREAK
import build_report as R

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT.parent / 'google_drive' / 'Отчет_ЛР2 (1).docx'
SRC = ROOT / 'Отчет_ЛР3.md'
DST = ROOT / 'Отчет_ЛР3.docx'

def main():
    doc = Document(str(TEMPLATE))
    # Preserve the original title page and its formatting, replacing only its topic.
    body = doc._element.body
    paragraphs = doc.paragraphs
    keep = {p._element for p in paragraphs[:20]}
    for element in list(body):
        if element.tag.endswith('}sectPr') or element in keep:
            continue
        body.remove(element)
    p = doc.paragraphs[6]
    text = 'Тема: Непрерывный контроль целостности'
    if p.runs:
        p.runs[0].text = text
        for run in p.runs[1:]:
            run.text = ''
    else:
        p.add_run(text)
    R.setup_styles(doc)
    R.setup_section(doc)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    R.FIG_DASH = '–'
    last = R.render(doc, SRC.read_text(encoding='utf-8').splitlines(), str(SRC))
    doc.save(str(DST))
    print(f'{DST}: {last} рисунков')

if __name__ == '__main__':
    main()
