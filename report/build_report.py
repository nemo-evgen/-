#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сборщик отчёта: Markdown -> DOCX по требованиям ГОСТ-подобного оформления.

Использование:
    python3 report/build_report.py [входной.md] [выходной.docx]

Разметка (расширения Markdown):
    --- ... ---          front matter (титульные данные)
    [[TITLEPAGE]]        титульный лист из front matter
    [[TOC]]              поле оглавления Word (обновляется по F9)
    [[PAGEBREAK]]        разрыв страницы
    [[IMG:путь|подпись]] рисунок + автоматическая подпись "Рисунок N — ..."
    | a | b |            таблицы (первая строка — заголовок)
    ```код```            монospace-блок с серой заливкой
    > текст              врезка (ответ/примечание), отступ без красной строки

Оформление: A4, поля 3/1.5/2/2 см, Times New Roman 14, интервал 1.5,
красная строка 1.25 см, выравнивание по ширине, нумерация страниц снизу по центру.
"""

import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = 'Times New Roman'
MONO = 'Consolas'
FIG_DASH = '—'      # разделитель в подписи рисунка: «Рисунок 1 — ...»

# ------------------------------------------------------------------ утилиты

def set_run_font(run, name=FONT, size=14, bold=None, italic=None, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        rfonts.set(qn(attr), name)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def shade(element, fill='F2F2F2'):
    """Заливка абзаца или ячейки."""
    if hasattr(element, '_p'):
        pr = element._p.get_or_add_pPr()
    elif hasattr(element, '_tc'):
        pr = element._tc.get_or_add_tcPr()
    else:
        pr = element.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill)
    pr.append(shd)


def add_field(paragraph, instruction, placeholder=None):
    run = paragraph.add_run()
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve')
    instr.text = instruction
    sep = OxmlElement('w:fldChar'); sep.set(qn('w:fldCharType'), 'separate')
    end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end')
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(sep)
    if placeholder:
        run._r.append(OxmlElement('w:t'))
        run._r[-1].text = placeholder
    run._r.append(end)
    return run


# ------------------------------------------------------------------ стили

def setup_styles(doc):
    st = doc.styles['Normal']
    st.font.name = FONT
    st.font.size = Pt(14)
    rpr = st.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts'); rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        rfonts.set(qn(attr), FONT)
    pf = st.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)
    pf.first_line_indent = Cm(1.25)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, bold, align, before, after, indent in [
        ('Heading 1', 16, True, WD_ALIGN_PARAGRAPH.LEFT, 0, 12, 1.25),
        ('Heading 2', 14, True, WD_ALIGN_PARAGRAPH.LEFT, 12, 6, 1.25),
        ('Heading 3', 14, True, WD_ALIGN_PARAGRAPH.LEFT, 12, 6, 1.25),
    ]:
        s = doc.styles[name]
        s.font.name = FONT
        s.font.size = Pt(size)
        s.font.bold = bold
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.paragraph_format.alignment = align
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.first_line_indent = Cm(indent)
        s.paragraph_format.line_spacing = 1.5
        s.paragraph_format.keep_with_next = True


def setup_section(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(1.5)
    sec.different_first_page_header_footer = True

    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    add_field(p, ' PAGE ')
    for run in p.runs:
        set_run_font(run, size=12)


# ------------------------------------------------------------------ разметка

INLINE_RE = re.compile(r'(\*\*.+?\*\*|`[^`]+?`)')


def add_inline(paragraph, text, size=14, bold=False):
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith('**') and chunk.endswith('**') and len(chunk) > 4:
            r = paragraph.add_run(chunk[2:-2]); set_run_font(r, size=size, bold=True)
        elif chunk.startswith('`') and chunk.endswith('`') and len(chunk) > 2:
            r = paragraph.add_run(chunk[1:-1]); set_run_font(r, name=MONO, size=size - 2)
        else:
            r = paragraph.add_run(chunk); set_run_font(r, size=size, bold=bold)


def parse_front_matter(lines):
    meta = {}
    if lines and lines[0].strip() == '---':
        for i in range(1, len(lines)):
            if lines[i].strip() == '---':
                return meta, lines[i + 1:]
            if ':' in lines[i]:
                k, v = lines[i].split(':', 1)
                meta[k.strip()] = v.strip()
    return meta, lines


def title_page(doc, meta):
    def para(text, size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, before=0):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(before)
        r = p.add_run(text)
        set_run_font(r, size=size, bold=bold)
        return p

    para(meta.get('vuz', ''), 12)
    para(meta.get('organization', ''), 12, after=18)
    para(meta.get('kafedra', ''), 12, after=48)
    para('ОТЧЁТ', 20, bold=True, after=6)
    para(meta.get('lab', 'Лабораторная работа'), 16, bold=True, after=6)
    para('по дисциплине «' + meta.get('disciplina', '') + '»', 14, after=6)
    para('Тема: ' + meta.get('theme', ''), 14, bold=True, after=6)
    para('Вариант: ' + meta.get('variant', ''), 14, after=60)

    for line in ['Выполнил: ' + meta.get('student', ''),
                 'Группа: ' + meta.get('group', ''),
                 'Проверил: ' + meta.get('teacher', '')]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(line)
        set_run_font(r, size=14)

    for _ in range(4):
        para('', 14)
    para(meta.get('city', ''), 14, after=0)
    para(meta.get('year', ''), 14)

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def resolve(path, src):
    return path if os.path.isabs(path) else os.path.join(os.path.dirname(os.path.abspath(src)), path)


IMGCELL_RE = re.compile(r'^\[\[IMGCELL:([^:\]]+)(?::([\d.]+))?\]\]\s*(.*)$', re.S)


def add_table(doc, rows, src='.', widths=None):
    header, body = rows[0], rows[1:]
    table = doc.add_table(rows=1, cols=len(header))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    if widths:
        table.autofit = False
    def cell_para(cell, first):
        """Абзац ячейки: первый уже существует, остальные добавляются."""
        if first[0]:
            p = cell.paragraphs[0]
            first[0] = False
        else:
            p = cell.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        return p

    def fill(cell, cell_text, bold, align):
        cell.text = ''
        first = [True]
        text = str(cell_text).strip()

        for part in text.split('<br>'):
            part = part.strip()
            m = IMGCELL_RE.match(part)
            if m:  # картинка внутри ячейки (свидетельство в протоколе проверок)
                path, width, rest = m.group(1).strip(), float(m.group(2) or 8.0), m.group(3).strip()
                p = cell_para(cell, first)
                p.alignment = align
                full = resolve(path, src)
                if os.path.exists(full):
                    p.add_run().add_picture(full, width=Cm(width))
                else:
                    r = p.add_run(f'[нет файла: {path}]')
                    set_run_font(r, size=10, italic=True, color=RGBColor(0xC0, 0x00, 0x00))
                if rest:
                    p2 = cell_para(cell, first)
                    add_inline(p2, rest, size=10)
                continue

            p = cell_para(cell, first)
            p.alignment = align
            add_inline(p, part, size=12, bold=bold)
            if bold:
                for r in p.runs:
                    r.bold = True

    hdr = table.rows[0].cells
    for i, cell_text in enumerate(header):
        fill(hdr[i], cell_text, True, WD_ALIGN_PARAGRAPH.CENTER)
    for row in body:
        cells = table.add_row().cells
        for i, cell_text in enumerate(row[:len(header)]):
            fill(cells[i], cell_text, False, WD_ALIGN_PARAGRAPH.LEFT)
    if widths:
        for row in table.rows:
            for idx, cell in enumerate(row.cells):
                if idx < len(widths):
                    cell.width = Cm(widths[idx])
    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    return table


# ------------------------------------------------------------------ сборка

def render(doc, lines, src, start_image=0, meta=None):
    """Отрисовывает разметку Markdown в уже подготовленный документ.

    Используется и build() (свой титульный лист), и сборщиками отдельных
    отчётов (build_lr1.py), у которых титульный лист свой.
    Возвращает номер последнего рисунка.
    """
    img_counter = [start_image]
    i = 0
    n = len(lines)

    cols = [None]   # ширины колонок для следующей таблицы, [[COLS:2,3,4]]

    def flush_table(buf):
        if buf:
            add_table(doc, buf, src, cols[0])
            buf.clear()
            cols[0] = None
        return buf

    table_buf = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # --- таблица
        if stripped.startswith('|') and stripped.endswith('|'):
            cells = [c.strip() for c in stripped.strip('|').split('|')]
            if not all(re.fullmatch(r':?-{2,}:?', c) for c in cells):
                table_buf.append(cells)
            i += 1
            continue
        flush_table(table_buf)

        # --- пустая строка
        if not stripped:
            i += 1
            continue

        # --- маркеры
        if stripped == '[[TITLEPAGE]]':
            title_page(doc, meta or {})
            i += 1
            continue
        if stripped.startswith('[[COLS:'):
            cols[0] = [float(x) for x in stripped[7:].rstrip(']').split(',')]
            i += 1
            continue
        if stripped == '[[PAGEBREAK]]':
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            i += 1
            continue
        if stripped == '[[TOC]]':
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            add_field(p, r'TOC \o "1-2" \h \z \u',
                      placeholder='Оглавление: обновите поле (Ctrl+A, F9)')
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            i += 1
            continue

        m = re.match(r'\[\[IMG:([^|\]]+)(?:\|([^\]]*))?\]\]', stripped)
        if m:
            path, caption = m.group(1).strip(), (m.group(2) or '').strip()
            img_counter[0] += 1
            num = img_counter[0]
            full = resolve(path, src)
            if os.path.exists(full):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Cm(0)
                p.add_run().add_picture(full, width=Cm(15.5))
            else:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Cm(0)
                r = p.add_run(f'[нет файла: {path}]')
                set_run_font(r, size=12, italic=True, color=RGBColor(0xC0, 0x00, 0x00))
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.first_line_indent = Cm(0)
            cap.paragraph_format.space_after = Pt(12)
            add_inline(cap, f'Рисунок {num} {FIG_DASH} {caption}', size=12)
            i += 1
            continue

        # --- код
        if stripped.startswith('```'):
            i += 1
            block = []
            while i < n and not lines[i].strip().startswith('```'):
                block.append(lines[i])
                i += 1
            i += 1
            for code_line in block:
                p = doc.add_paragraph()
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.left_indent = Cm(0.75)
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_after = Pt(0)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(code_line if code_line else ' ')
                set_run_font(r, name=MONO, size=10)
                shade(p)
            doc.add_paragraph().paragraph_format.space_after = Pt(6)
            continue

        # --- заголовки
        m = re.match(r'^(#{1,3})\s+(.*)$', stripped)
        if m:
            level = len(m.group(1))
            text = m.group(2).strip()
            p = doc.add_heading('', level=level)
            add_inline(p, text, size={1: 16, 2: 14, 3: 14}[level], bold=True)
            for r in p.runs:
                r.bold = True
                r.font.color.rgb = RGBColor(0, 0, 0)
            i += 1
            continue

        # --- врезка
        if stripped.startswith('>'):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(0)
            add_inline(p, stripped.lstrip('> ').strip())
            i += 1
            continue

        # --- списки
        m = re.match(r'^[-*]\s+(.*)$', stripped)
        if m:
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.5
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_inline(p, m.group(1).strip())
            i += 1
            continue

        m = re.match(r'^(\d+)[.)]\s+(.*)$', stripped)
        if m:
            # нумерация задаётся вручную: стиль List Number продолжает счёт
            # между разными списками документа
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(1.25)
            p.paragraph_format.line_spacing = 1.5
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_inline(p, f'{m.group(1)}. {m.group(2).strip()}')
            i += 1
            continue

        # --- обычный абзац (склейка переносов строк)
        buf = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith('#') or nxt.startswith('|') or nxt.startswith('```')
                    or nxt.startswith('[[') or nxt.startswith('>') or re.match(r'^[-*]\s', nxt)
                    or re.match(r'^\d+[.)]\s', nxt)):
                break
            buf.append(nxt)
            i += 1
        p = doc.add_paragraph()
        add_inline(p, ' '.join(buf))

    flush_table(table_buf)
    return img_counter[0]


def build(src, dst):
    with open(src, encoding='utf-8') as f:
        raw = f.read().splitlines()

    meta, lines = parse_front_matter(raw)

    doc = Document()
    setup_styles(doc)
    setup_section(doc)

    images = render(doc, lines, src, meta=meta)
    doc.save(dst)
    return images


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'Отчет_ЛР2.md')
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + '.docx'
    images = build(src, dst)
    print(f'Готово: {dst} (рисунков: {images})')


if __name__ == '__main__':
    main()
