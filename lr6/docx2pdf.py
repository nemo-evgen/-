#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — конвертер готового отчёта DOCX в PDF без внешних конвертеров.

В окружении нет LibreOffice/pandoc, поэтому PDF собирается напрямую из
того же файла Отчёт_ЛР6_нелинейный_локатор.docx: разбираются абзацы
(стили, выравнивание, полужирный/курсив), таблицы (сетка, заливка шапки,
ширины колонок) и встроенные изображения. Благодаря этому PDF гарантированно
содержит тот же текст и те же графики, что и DOCX.

Запуск:  python3 docx2pdf.py [путь к docx] [путь к pdf]
"""

import os
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Emu
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

BASE = os.path.dirname(os.path.abspath(__file__))
MPL_FONTS = '/usr/local/lib/python3.11/dist-packages/matplotlib/mpl-data/fonts/ttf'
FONT_DIR = '/usr/share/fonts/truetype/dejavu'


def register_fonts():
    """Регистрирует серифный шрифт с кириллицей (DejaVu Serif)."""
    candidates = [
        (FONT_DIR, 'DejaVuSerif.ttf'),
        (MPL_FONTS, 'DejaVuSerif.ttf'),
    ]
    regular = None
    for folder, name in candidates:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            regular = path
            break
    if regular is None:
        return 'Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique'
    folder = os.path.dirname(regular)
    pdfmetrics.registerFont(TTFont('Serif', regular))
    bold = os.path.join(folder, 'DejaVuSerif-Bold.ttf')
    italic = os.path.join(folder, 'DejaVuSerif-Italic.ttf')
    bi = os.path.join(folder, 'DejaVuSerif-BoldItalic.ttf')
    pdfmetrics.registerFont(TTFont('Serif-Bold', bold if os.path.exists(bold) else regular))
    pdfmetrics.registerFont(TTFont('Serif-Italic', italic if os.path.exists(italic) else regular))
    pdfmetrics.registerFont(TTFont('Serif-BoldItalic', bi if os.path.exists(bi) else regular))
    pdfmetrics.registerFontFamily('Serif', normal='Serif', bold='Serif-Bold',
                                  italic='Serif-Italic', boldItalic='Serif-BoldItalic')
    return 'Serif', 'Serif-Bold', 'Serif-Italic'


FONT, FONT_B, FONT_I = register_fonts()

ALIGN = {WD_ALIGN_PARAGRAPH.CENTER: TA_CENTER,
         WD_ALIGN_PARAGRAPH.RIGHT: TA_RIGHT,
         WD_ALIGN_PARAGRAPH.JUSTIFY: TA_JUSTIFY,
         WD_ALIGN_PARAGRAPH.LEFT: TA_LEFT}


def style_for(name, size, bold=False, italic=False, align=TA_LEFT,
              space_before=0, space_after=4, leading=None):
    return ParagraphStyle(
        name, fontName=(FONT_B if bold else (FONT_I if italic else FONT)),
        fontSize=size, leading=leading or size * 1.25,
        alignment=align, spaceBefore=space_before, spaceAfter=space_after,
        allowWidows=1, allowOrphans=1)


def run_markup(run):
    """Текст run с учётом полужирного и курсивного начертания."""
    text = run.text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    if not text:
        return ''
    if run.bold and run.italic:
        return f'<b><i>{text}</i></b>'
    if run.bold:
        return f'<b>{text}</b>'
    if run.italic:
        return f'<i>{text}</i>'
    return text


def para_style(paragraph, doc):
    """Определяет стиль абзаца по его имени и форматированию.

    Размеры шрифтов и интервалы берутся из DOCX, чтобы PDF повторял
    вёрстку исходного документа, а не собственные значения конвертера.
    """
    name = paragraph.style.name if paragraph.style is not None else 'Normal'
    align = ALIGN.get(paragraph.alignment, TA_LEFT)
    pf = paragraph.paragraph_format
    size = para_size(paragraph, doc)
    if name == 'Title':
        return style_for('title', size, bold=True, align=TA_CENTER,
                         space_before=6, space_after=8)
    if name.startswith('Heading'):
        level = 4 if len(name) < 8 else int(name.split()[-1])
        before, after = {1: (7, 3), 2: (5, 2), 3: (4, 2), 4: (3, 1)}[level]
        return style_for('h%d' % level, size, bold=True, align=TA_LEFT,
                         space_before=before, space_after=after)
    return style_for('body', size, align=align, space_after=2.0,
                     leading=size * 1.10)


DEFAULT_SIZES = {'Title': 18, 'Heading 1': 12, 'Heading 2': 10.5,
                  'Heading 3': 10, 'Normal': 9.5}


def para_size(paragraph, doc):
    """Размер шрифта абзаца: из первого run, иначе из стиля документа."""
    for run in paragraph.runs:
        if run.font.size is not None:
            return run.font.size.pt
    name = paragraph.style.name if paragraph.style is not None else 'Normal'
    try:
        size = doc.styles[name].font.size
        if size is not None:
            return size.pt
    except KeyError:
        pass
    return DEFAULT_SIZES.get(name, 9.5)


def has_page_break(paragraph):
    for br in paragraph._p.findall('.//' + qn('w:br')):
        if br.get(qn('w:type')) == 'page':
            return True
    return False


def cell_fill(cell):
    """Цвет заливки ячейки (заголовок таблиц — D9EAF7)."""
    shd = cell._tc.find('.//' + qn('w:shd'))
    if shd is None:
        return None
    fill = shd.get(qn('w:fill'))
    if not fill or fill.lower() in ('auto', 'ffffff'):
        return None
    return colors.HexColor('#' + fill)


def table_has_borders(tbl):
    """Есть ли у таблицы явные границы.

    Таблицы-подложки для парных иллюстраций в create_report.py имеют
    tblBorders=none — для них рамку рисовать нельзя.
    """
    tblPr = tbl._tbl.tblPr
    if tblPr is None:
        return True
    borders = tblPr.find(qn('w:tblBorders'))
    if borders is None:
        return True
    edges = list(borders)
    if not edges:
        return True
    for edge in edges:
        val = edge.get(qn('w:val'))
        if val not in ('none', 'nil'):
            return True
    return False


def build_table(tbl, doc, avail_width):
    """Собирает таблицу reportlab из таблицы python-docx.

    Ячейка может содержать встроенное изображение (парные иллюстрации
    рядом): такие ячейки собираются как стек [Image, Paragraph].
    """
    data = []
    widths = []
    for row in tbl.rows:
        line = []
        for cell in row.cells:
            chunks = []
            for paragraph in cell.paragraphs:
                text = ''.join(run_markup(r) for r in paragraph.runs)
                images = image_story(paragraph, doc, avail_width)
                if images:
                    for img_path, _w in images:
                        chunks.append((img_path, _w))
                if not text.strip():
                    continue
                size = 9
                for r in paragraph.runs:
                    if r.font.size is not None:
                        size = r.font.size.pt
                        break
                bold = any(r.bold for r in paragraph.runs)
                align = ALIGN.get(paragraph.alignment, TA_CENTER)
                chunks.append(Paragraph(text, style_for(
                    'cell', size, bold=bold, align=align, space_after=1,
                    leading=size * 1.2)))
            if not chunks:
                chunks = [Paragraph('', style_for('cell', 9))]
            line.append(chunks[0] if len(chunks) == 1 else chunks)
            widths.append(cell.width)
        data.append(line)
    ncols = len(tbl.columns)
    # ширины колонок
    col_w = []
    for i in range(ncols):
        vals = [widths[r * ncols + i] for r in range(len(tbl.rows))
                if widths[r * ncols + i] is not None]
        if vals:
            w = float(sum(Emu(v).cm for v in vals)) / len(vals) * cm
        else:
            w = avail_width / ncols
        col_w.append(w)
    total = sum(col_w)
    if total > avail_width:
        col_w = [w * avail_width / total for w in col_w]
    elif total < avail_width:
        col_w = [w + (avail_width - total) / ncols for w in col_w]
    # изображения внутри ячеек: подгоняем под ширину колонки
    for r, row in enumerate(data):
        for c, cell_data in enumerate(row):
            if isinstance(cell_data, list):
                new_cell = []
                for item in cell_data:
                    if isinstance(item, tuple):
                        img_path, _doc_w = item
                        try:
                            from PIL import Image as PILImage
                            with PILImage.open(img_path) as im:
                                iw, ih = im.size
                        except Exception:               # noqa: BLE001
                            iw, ih = 1600, 1000
                        limit = col_w[c] if c < len(col_w) else avail_width
                        w = min(_doc_w * cm, limit) if _doc_w else limit
                        h = w * ih / iw
                        new_cell.append(Image(img_path, width=w, height=h))
                    else:
                        new_cell.append(item)
                row[c] = new_cell
    t = Table(data, colWidths=col_w, repeatRows=1)
    style = []
    if table_has_borders(tbl):
        style.append(
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#7F7F7F')))
    style += [
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('LEFTPADDING', (0, 0), (-1, -1), 2),
        ('RIGHTPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]
    for r, row in enumerate(tbl.rows):
        for c, cell in enumerate(row.cells):
            fill = cell_fill(cell)
            if fill is not None:
                style.append(('BACKGROUND', (c, r), (c, r), fill))
    t.setStyle(TableStyle(style))
    return t


def image_story(paragraph, doc, avail_width):
    """Извлекает встроенные изображения абзаца вместе с их размером.

    Возвращает список пар (путь, ширина_см). Ширина берётся из wp:extent
    документа, чтобы PDF повторял вёрстку DOCX.
    """
    stories = []
    for run in paragraph.runs:
        for blip in run._r.findall('.//' + qn('a:blip')):
            rid = blip.get(qn('r:embed'))
            if not rid:
                continue
            part = doc.part.related_parts[rid]
            blob = part.blob
            ext = part.partname.ext if hasattr(part, 'partname') else 'png'
            tmp = os.path.join(BASE, f'_tmp_img_{rid}.{ext}')
            with open(tmp, 'wb') as fh:
                fh.write(blob)
            stories.append((tmp, _image_width_cm(run)))
    return stories


def _image_width_cm(run):
    """Ширина вставленного изображения в сантиметрах (по wp:extent)."""
    for extent in run._r.findall('.//' + qn('wp:extent')):
        try:
            cx = int(extent.get('cx'))
        except (TypeError, ValueError):
            continue
        if cx > 0:
            return Emu(cx).cm
    return None


def build(docx_path, pdf_path):
    doc = Document(docx_path)
    sec = doc.sections[0]
    left = sec.left_margin.cm if sec.left_margin else 2.0
    right = sec.right_margin.cm if sec.right_margin else 1.5
    top = sec.top_margin.cm if sec.top_margin else 1.8
    bottom = sec.bottom_margin.cm if sec.bottom_margin else 1.7
    avail = A4[0] - (left + right) * cm

    header_text = ''
    for p in sec.header.paragraphs:
        header_text = p.text.strip()
    footer_text = ''
    for p in sec.footer.paragraphs:
        footer_text = p.text.strip()

    def decorate(canvas, document):
        canvas.saveState()
        if header_text:
            canvas.setFont(FONT_I, 9)
            canvas.drawRightString(A4[0] - right * cm, A4[1] - top * cm + 0.55 * cm,
                                   header_text)
        canvas.setFont(FONT, 9)
        canvas.drawCentredString(A4[0] / 2, bottom * cm - 0.75 * cm,
                                 str(canvas.getPageNumber()))
        if footer_text:
            canvas.setFont(FONT, 9)
            canvas.drawCentredString(A4[0] / 2, bottom * cm - 1.5 * cm, footer_text)
        canvas.restoreState()

    pdf = BaseDocTemplate(pdf_path, pagesize=A4,
                          leftMargin=left * cm, rightMargin=right * cm,
                          topMargin=top * cm, bottomMargin=bottom * cm,
                          title='Отчёт по ЛР6 — нелинейный локатор',
                          author='Лабораторная работа № 6')
    frame = Frame(pdf.leftMargin, pdf.bottomMargin, avail, A4[1] - (top + bottom) * cm,
                  id='body', showBoundary=0)
    pdf.addPageTemplates([PageTemplate(id='main', frames=[frame], onPage=decorate)])

    story = []
    body = doc.element.body
    rels = {child.tag.split('}')[-1]: child for child in body}
    tmp_images = []
    for child in body:
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            paragraph = None
            for p in doc.paragraphs:
                if p._p is child:
                    paragraph = p
                    break
            if paragraph is None:
                continue
            if has_page_break(paragraph):
                story.append(PageBreak())
            for img_path, doc_w in image_story(paragraph, doc, avail):
                tmp_images.append(img_path)
                try:
                    from PIL import Image as PILImage
                    with PILImage.open(img_path) as im:
                        w, h = im.size
                except Exception:                       # noqa: BLE001
                    w, h = 1600, 1000
                width = avail
                if doc_w:
                    width = min(doc_w * cm, avail)
                elif paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER:
                    width = min(avail, 15.5 * cm)
                height = width * h / w
                if height > 19 * cm:
                    height = 19 * cm
                    width = height * w / h
                story.append(Image(img_path, width=width, height=height))
                story.append(Spacer(1, 3))
            text = ''.join(run_markup(r) for r in paragraph.runs)
            if not text.strip():
                if not paragraph.runs:
                    story.append(Spacer(1, 4))
                continue
            size = para_size(paragraph, doc)
            st = para_style(paragraph, doc)
            st.fontSize = size
            st.leading = size * 1.10
            # полужирный/курсив внутри абзаца задаётся разметкой run_markup
            if paragraph.alignment is None:
                st.alignment = TA_LEFT
            # межстрочный интервал и отбивки из исходного абзаца
            pf = paragraph.paragraph_format
            if pf.space_after is not None:
                st.spaceAfter = pf.space_after.pt
            if pf.space_before is not None:
                st.spaceBefore = pf.space_before.pt
            p = Paragraph(text, st)
            if paragraph.style.name in ('Heading 1', 'Heading 2', 'Heading 3'):
                story.append(KeepTogether(p))
            else:
                story.append(p)
        elif tag == 'tbl':
            tbl = None
            for t in doc.tables:
                if t._tbl is child:
                    tbl = t
                    break
            if tbl is None:
                continue
            story.append(build_table(tbl, doc, avail))
            story.append(Spacer(1, 6))

    pdf.build(story)
    # временные файлы извлечённых изображений (в т.ч. из ячеек таблиц)
    for tmp in set(tmp_images) | {
            f for f in os.listdir(BASE) if f.startswith('_tmp_img_')}:
        path = tmp if os.path.isabs(tmp) else os.path.join(BASE, tmp)
        try:
            os.remove(path)
        except OSError:
            pass
    return pdf_path


def main():
    docx_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        BASE, 'Отчёт_ЛР6_нелинейный_локатор.docx')
    pdf_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        BASE, 'Отчёт_ЛР6_нелинейный_локатор.pdf')
    build(docx_path, pdf_path)
    print(pdf_path)


if __name__ == '__main__':
    main()
