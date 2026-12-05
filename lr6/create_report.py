import math, os, re, sys
from pathlib import Path
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm, Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
import diagnose_marks
import dist_fit
from lr6_model import P_CW, P_PULSE, WALL_T, SCALE_TOP
import lr6_model
DOC=BASE/'Отчёт_ЛР6_нелинейный_локатор.docx'
# Снимки стенда: сначала ищем рядом со скриптом (переименованные файлы),
# иначе — в uploads/ рядом с папкой скрипта.
_SHOTS=[BASE/'screenshot_CW_10_metok.png', BASE/'screenshot_CW_26_metok.png',
        BASE/'screenshot_pulse_10_metok.png',
        BASE/'снимок_CW_серия_расстояние.png']
_UP=BASE/'uploads'
_SHOTS+= [_UP/'image-2.png', _UP/'image-3.png']
# Inputs from manual
c=3e8; f0=900e6
Gtx=10**(6/10); G2=10**(6/10); G3=10**(5/10); K=1e-4
l2=c/(2*f0); l3=c/(3*f0); l0=c/f0
Rs=[.1,.2,.3,.4,.5]
s2p,s3p=1e-5,1e-9
s2m,s3m=1e-9,1e-8

def calc(P,R,s2=s2p,s3=s3p):
    p2=((P*Gtx)**2*G2*l2**2*s2)/((4*math.pi)**4*R**6)*K
    p3=((P*Gtx)**3*G3*l3**2*s3)/((4*math.pi)**5*R**8)*K
    return p2,p3,10*math.log10(p2*1000),10*math.log10(p3*1000)

def depth(L2,P=4):
    p2=10**((L2-30)/10)
    return (((P*Gtx)**2*G2*l2**2*s2p*K)/((4*math.pi)**4*p2))**(1/6)

# --- экспериментальные данные: метки CW и импульсного прохода ---------------
# Сводка строится скриптом diagnose_marks.py (тот же расчёт, что в отчёте).
_cw_all=diagnose_marks.read_marks(str(BASE/'cw_marks_all.csv'))
_cw_marks=diagnose_marks.read_marks(str(BASE/'cw_marks.csv'))
_pl_marks=diagnose_marks.read_marks(str(BASE/'pulse_marks.csv'))
MARK_ROWS=diagnose_marks.build_rows(_cw_marks,_pl_marks) if (_cw_marks and _pl_marks) else []
BY_MARK={r['mark']:r for r in MARK_ROWS}

# --- серия замеров по расстоянию и результаты её подгонки ------------------
CW_DIST=dist_fit.read_dist(str(BASE/'cw_dist.csv'))
PULSE_DIST=dist_fit.read_dist(str(BASE/'pulse_dist.csv'))

# --- контрольная точка чувствительности 40/30 дБ ---------------------------
# Формат sens_control.csv: mark;L2f_40;L3f_40;sens_other;L2f_other;L3f_other
def _read_sens_control():
    import csv as _csv
    path=BASE/'sens_control.csv'
    if not path.exists(): return []
    out=[]
    with open(path,encoding='utf-8-sig',newline='') as fh:
        for raw in _csv.DictReader(fh,delimiter=';'):
            row={ (k or '').strip():(v or '').strip() for k,v in raw.items() if k }
            try:
                row['L2f_40']=float(row['L2f_40'])
                row['sens_other']=float(row['sens_other'])
                row['L2f_other']=float(row['L2f_other'])
            except (KeyError,TypeError,ValueError):
                continue
            for k in ('L3f_40','L3f_other'):
                try: row[k]=float(row[k])
                except (KeyError,TypeError,ValueError): row[k]=None
            out.append(row)
    return out
SENS_CONTROL=_read_sens_control()
# Подтверждённый сдвиг показания при снижении чувствительности на 10 дБ.
# Если контрольная точка измерена, поправка на чувствительность применяется
# к показаниям, снятым при sens != 40 дБ.
SENS_SHIFT_DB=None
if SENS_CONTROL:
    _r=SENS_CONTROL[0]
    _dSENS=40.0-_r['sens_other']
    _dLVL=_r['L2f_40']-_r['L2f_other']
    if abs(_dSENS)>1e-9:
        SENS_SHIFT_DB=_dLVL          # сколько дБ добавить к показанию
        SENS_SHIFT_PER_DB=_dLVL/_dSENS  # масштаб поправки на 1 дБ чувствительности
        lr6_model.set_sens_calibration(40.0,_r['L2f_40'],_r['sens_other'],_r['L2f_other'])
    else:
        SENS_SHIFT_PER_DB=None
_FITS={}
for _rows,_label,_p in ((CW_DIST,'CW, 4 Вт',P_CW),(PULSE_DIST,'Импульс, 240 Вт',P_PULSE)):
    if not _rows: continue
    _out=[]; _pts=[]
    dist_fit.analyse(_rows,_label,_p,_out,_pts)
    for _r in _out:
        _FITS[(_label,_r['harmonic'])]=_r
FIT2=_FITS.get(('CW, 4 Вт',2)); FIT3=_FITS.get(('CW, 4 Вт',3))
PULSE_FIT2=_FITS.get(('Импульс, 240 Вт',2)); PULSE_FIT3=_FITS.get(('Импульс, 240 Вт',3))
# графики L(R) строятся здесь, чтобы отчёт всегда был в комплекте с рисунками
_FITS_BY_MODE={}
for (_mode,_h),_r in _FITS.items():
    _FITS_BY_MODE.setdefault(_mode,{})[_h]=_r
dist_fit.make_plots({'CW, 4 Вт': (CW_DIST,_FITS_BY_MODE.get('CW, 4 Вт',{})),
                     'Импульс, 240 Вт': (PULSE_DIST,_FITS_BY_MODE.get('Импульс, 240 Вт',{}))},
                    str(BASE))

def _num(value,digits=2):
    """Число с запятой в качестве десятичного разделителя."""
    return '—' if value is None else f'{value:.{digits}f}'.replace('.',',')

def _mean(values):
    vals=[v for v in values if v is not None]
    return sum(vals)/len(vals) if vals else None

def _std(values):
    vals=[v for v in values if v is not None]
    if len(vals)<2: return None
    m=sum(vals)/len(vals)
    return math.sqrt(sum((v-m)**2 for v in vals)/(len(vals)-1))

# Кластеры 26 меток CW-прохода и их представители.
# Представитель выбирается по МАКСИМУМУ 2f внутри кластера — так требует
# методичка (п. 4: «уточнить центр залегания объекта методом максимизации
# уровня гармоник»). Раньше в таблице 1.15 стояли метки, выбранные вручную;
# теперь выбор выполняется по правилу и потому воспроизводим.
CLUSTERS=[
 ('Левая стена, y≈1,0',['M1']),
 ('Левая стена, y≈2,8',['M2','M25','M26']),
 ('Верхняя стена, x≈0,5–0,75',['M3','M11','M12']),
 ('Верхняя стена, x≈2,0',['M4','M13','M14']),
 ('Верхняя стена, x≈3,8',['M5','M15','M16']),
 ('Правая стена, y≈2,9',['M6','M17']),
 ('Правая стена, y≈1,2',['M7','M18']),
 ('Нижняя стена, x≈4,3',['M8','M19','M20']),
 ('Нижняя стена, x≈2,6',['M9','M21','M22']),
 ('Нижняя стена, x≈1,0',['M10','M23','M24']),
]
ALL_BY_MARK={r['mark']:r for r in _cw_all}
def _pick_max2f(ids):
    """Представитель кластера: метка с максимальным уровнем 2f."""
    best=None
    for i in ids:
        r=ALL_BY_MARK.get(i)
        if r is None or r.get('L2f') is None: continue
        if best is None or r['L2f']>best[1]['L2f']:
            best=(i,r)
    return best
CLUSTER_REP=[(name,_pick_max2f(ids),ids) for name,ids in CLUSTERS]
CLUSTER_BEST=[(name,rep[0],rep[1]) for name,rep,_ in CLUSTER_REP if rep]


def _corr_xy(r):
    """Усреднённая по двум проходам координата — «скорректированная»."""
    xs=[v for v in (r.get('x_cw'),r.get('x_pl')) if v is not None]
    ys=[v for v in (r.get('y_cw'),r.get('y_pl')) if v is not None]
    return (sum(xs)/len(xs) if xs else None, sum(ys)/len(ys) if ys else None)

# Рисунок: уровни 2f и 3f по меткам в двух режимах
if MARK_ROWS:
    fig,ax=plt.subplots(figsize=(10,4.6))
    x=range(len(MARK_ROWS)); w=0.2
    ax.bar([i-1.5*w for i in x],[r['cw_l2'] for r in MARK_ROWS],w,label='CW, 2f',color='#24466b')
    ax.bar([i-0.5*w for i in x],[r['cw_l3'] for r in MARK_ROWS],w,label='CW, 3f',color='#7fa8cf')
    ax.bar([i+0.5*w for i in x],[r['pl_l2'] for r in MARK_ROWS],w,label='Импульс, 2f',color='#b3541e')
    ax.bar([i+1.5*w for i in x],[r['pl_l3'] for r in MARK_ROWS],w,label='Импульс, 3f',color='#e0a56f')
    ax.axhline(SCALE_TOP,color='red',ls='--',lw=1)
    ax.text(len(MARK_ROWS)-0.4,1.5,'верх шкалы 0 дБм',color='red',fontsize=8,ha='right')
    ax.set_xticks(list(x)); ax.set_xticklabels([r['mark'] for r in MARK_ROWS])
    ax.set_ylabel('Уровень, дБм'); ax.set_ylim(-85,10)
    ax.grid(axis='y',alpha=.3); ax.legend(fontsize=8,ncol=4)
    ax.set_title('Уровни гармоник по десяти меткам: непрерывный и импульсный режимы',fontsize=10)
    plt.tight_layout(); compare_fig=BASE/'графики_CW_импульс.png'
    fig.savefig(compare_fig,dpi=180,bbox_inches='tight'); plt.close(fig)

# Generate simple block diagram in workspace for the report
fig,ax=plt.subplots(figsize=(10,2.5)); ax.set_xlim(0,10); ax.set_ylim(0,2.5); ax.axis('off')
boxes=[(0.2,'Генератор\n900 МГц'),(2.2,'Передающая\nантенна'),(4.2,'Стена / цель\nнелинейный элемент'),(6.5,'Приёмная\nантенна'),(8.4,'Каналы 2f, 3f\nи анализатор')]
for x,text in boxes:
    ax.add_patch(plt.Rectangle((x,.7),1.5,1.0,fill=True,facecolor='#e8f0f8',edgecolor='#24466b',linewidth=1.5))
    ax.text(x+.75,1.2,text,ha='center',va='center',fontsize=9,color='#172b4d')
for x in [1.7,3.7,6.0,8.0]:
    ax.annotate('',xy=(x+.48,1.2),xytext=(x,1.2),arrowprops=dict(arrowstyle='->',lw=1.5,color='#24466b'))
ax.text(3.1,.35,'зондирование f',ha='center',fontsize=8,color='#52627a')
ax.text(7.25,.35,'отклик 2f и 3f',ha='center',fontsize=8,color='#52627a')
plt.tight_layout(); diagram=BASE/'Схема_нелинейного_локатора.png'; fig.savefig(diagram,dpi=180,bbox_inches='tight'); plt.close(fig)

# docx setup
doc=Document(); sec=doc.sections[0]
sec.top_margin=Cm(1.5); sec.bottom_margin=Cm(1.4); sec.left_margin=Cm(2.0); sec.right_margin=Cm(1.5)
styles=doc.styles
for stylename in ['Normal','Body Text']:
    s=styles[stylename]; s.font.name='Times New Roman'; s._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); s.font.size=Pt(10)
    s.paragraph_format.space_after=Pt(3); s.paragraph_format.line_spacing=1.0
for stname,size in [('Title',18),('Heading 1',12.5),('Heading 2',11)]:
    s=styles[stname]; s.font.name='Times New Roman'; s._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); s.font.size=Pt(size); s.font.bold=True; s.font.color.rgb=RGBColor(0,0,0)
    s.paragraph_format.space_before=Pt(5); s.paragraph_format.space_after=Pt(2)
# header/footer
header=sec.header.paragraphs[0]; header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
rr=header.add_run('Лабораторная работа № 6'); rr.font.name='Times New Roman'; rr.font.size=Pt(9); rr.font.italic=True
footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=footer.add_run(''); fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); r._r.addnext(fld)

def set_cell_shading(cell,fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),fill); tcPr.append(shd)
def set_cell_text(cell,text,bold=False,size=9,align=WD_ALIGN_PARAGRAPH.CENTER):
    cell.text=''; p=cell.paragraphs[0]; p.alignment=align; p.paragraph_format.space_after=Pt(1); p.paragraph_format.space_before=Pt(1)
    r=p.add_run(str(text)); r.bold=bold; r.font.name='Times New Roman'; r._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); r.font.size=Pt(size)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER

def table(headers,rows,widths=None,fontsize=9):
    t=doc.add_table(rows=1, cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'
    for i,h in enumerate(headers): set_cell_text(t.rows[0].cells[i],h,True,fontsize); set_cell_shading(t.rows[0].cells[i],'D9EAF7')
    for row in rows:
        cells=t.add_row().cells
        for i,val in enumerate(row): set_cell_text(cells[i],val,False,fontsize)
    if widths:
        for row in t.rows:
            for i,w in enumerate(widths): row.cells[i].width=Cm(w)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

def para(text='',boldlead=None,align=None,italic=False):
    p=doc.add_paragraph()
    if align is not None:p.alignment=align
    if boldlead and text.startswith(boldlead):
        a=p.add_run(boldlead);a.bold=True;p.add_run(text[len(boldlead):])
    else:
        r=p.add_run(text); r.italic=italic
    return p

def heading(text,level=1): doc.add_heading(text,level=level)

# --- секционная нумерация по схеме «раздел.номер» -------------------------
# По требованию приложения методички (с. 91): первое число в номере —
# номер раздела, второе — порядковый номер формулы (графика, таблицы)
# внутри раздела. Структурные части отчёта (содержание, цель, выводы)
# не нумеруются, поэтому нумерация ведётся только в разделах 1..6.
SEC_N=[0]
_FIG_N={}
_TAB_N={}
_FML_N={}

def section(text,level=1):
    """Заголовок раздела основной части: переключает счётчики нумерации."""
    m=re.match(r'^(\d+)\.',text)
    if m: SEC_N[0]=int(m.group(1))
    doc.add_heading(text,level=level)

def _next(counters):
    s=SEC_N[0]
    counters[s]=counters.get(s,0)+1
    return counters[s]

def caption(text,kind='fig'):
    """Подпись к рисунку ('fig') или таблице ('tab') вида «раздел.номер»."""
    if kind=='fig':
        text=f'Рисунок {SEC_N[0]}.{_next(_FIG_N)} — '+text
    else:
        text=f'Таблица {SEC_N[0]}.{_next(_TAB_N)} — '+text
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(3)
    r=p.add_run(text);r.italic=True;r.font.size=Pt(9)

def fml(text):
    """Формула с номером «раздел.номер» справа, по центру строки."""
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before=Pt(2); p.paragraph_format.space_after=Pt(2)
    r=p.add_run(text); r.italic=True
    r2=p.add_run(f'\t({SEC_N[0]}.{_next(_FML_N)})'); r2.font.size=Pt(10)
    # правая позиция номера — через табулятор
    from docx.enum.text import WD_TAB_ALIGNMENT
    p.paragraph_format.tab_stops.add_tab_stop(Cm(16.5), WD_TAB_ALIGNMENT.RIGHT)
    return p

def pagebreak(): doc.add_page_break()

def fig_pair(items, width_cm=8.6):
    """Две иллюстрации рядом: изображение и подпись в каждой ячейке."""
    t=doc.add_table(rows=1, cols=2); t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for i,(path,cap) in enumerate(items):
        cell=t.rows[0].cells[i]
        cell.text=''
        p1=cell.paragraphs[0]; p1.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_after=Pt(1)
        p1.add_run().add_picture(str(path),width=Cm(width_cm))
        p2=cell.add_paragraph(); p2.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after=Pt(3)
        _num_fig=cap
        r=p2.add_run(_num_fig); r.italic=True; r.font.size=Pt(9)
    # убрать рамки
    tblPr=t._tbl.tblPr
    borders=OxmlElement('w:tblBorders')
    for edge in ('top','left','bottom','right','insideH','insideV'):
        e=OxmlElement('w:'+edge); e.set(qn('w:val'),'none'); e.set(qn('w:sz'),'0')
        borders.append(e)
    tblPr.append(borders)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t


# Cover
for _ in range(2): doc.add_paragraph()
p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run('ЛАБОРАТОРНАЯ РАБОТА № 6');r.bold=True;r.font.size=Pt(16);r.font.name='Times New Roman'
p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run('ОБНАРУЖЕНИЕ СРЕДСТВ ТЕХНИЧЕСКОЙ РАЗВЕДКИ\nС ПОМОЩЬЮ НЕЛИНЕЙНОГО ЛОКАТОРА');r.bold=True;r.font.size=Pt(14)
for _ in range(2):doc.add_paragraph()
para('Отчёт по лабораторной работе',align=WD_ALIGN_PARAGRAPH.CENTER)
for _ in range(2):doc.add_paragraph()
for line in ['Выполнил(а): ______________________________','Группа: _________________________________','Проверил(а): ______________________________']:
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.RIGHT;p.add_run(line)
for _ in range(3):doc.add_paragraph()
para('Вариант стенда: группа 1',align=WD_ALIGN_PARAGRAPH.CENTER)
para('Екатеринбург, 2026',align=WD_ALIGN_PARAGRAPH.CENTER)
pagebreak()

# Содержание и цель
heading('Содержание',1)
for line in ['Цель и задание','Основная часть','    1. Результаты расчётов домашнего задания','    2. Блок-схема лабораторной установки','    3. Осциллограммы и спектры в контрольных точках','    4. Результаты измерений в виде графиков и таблиц','    5. Выводы по каждому пункту измерений в сравнении с теорией','    6. Ответы на контрольные вопросы','Выводы','Список использованных материалов']:
    para(line)
heading('Цель и задание',1)
para('Цель работы — изучить физические основы нелинейной радиолокации и оценить возможность обнаружения скрытых электронных устройств по гармоникам отражённого сигнала на фоне ложных откликов строительных конструкций.')
para('Задание: рассчитать длины волн и уровни отклика на 2f и 3f при непрерывном (CW) и импульсном зондировании, сравнить полупроводниковую закладку с МОМ-контактом; выполнить обзорное сканирование виртуального помещения, классифицировать обнаруженные точки и оценить глубину по уровню 2f; измерить зависимость уровней от расстояния в двух режимах и сопоставить её с расчётом.')
para('Исходные данные приведены в табл. 1.1. В отчёт внесены: выполненный расчёт домашнего задания, CW-проход стенда (26 меток), импульсный проход (те же 10 объектов) и серия замеров по расстоянию в непрерывном режиме (5 точек, отход от стены 0,03–0,20 м). Не измерены: та же серия в импульсном режиме (п. 7 методички) и контрольная точка пересчёта чувствительности 40/30 дБ. Неизмеренные значения расчётом не подменялись — там, где модель не подтверждается, это указано прямо.',italic=True)

# ---------------------------------------------------------------- ОСНОВНАЯ ЧАСТЬ
heading('Основная часть',1)

# --- 1. Расчёты домашнего задания ---
section('1. Результаты расчётов домашнего задания')
para('При облучении нелинейного элемента на частоте f его отклик содержит гармоники 2f и 3f. Для полупроводникового p-n перехода вследствие асимметрии ВАХ обычно сильнее вторая гармоника, для МОМ-контакта — третья; критерий является спектральным, поэтому одиночное измерение в пограничной точке не даёт однозначной классификации.')
caption('исходные данные методички и стенда','tab')
table(['Параметр','Обозначение','Значение'],
 [['Частота зондирования','f','900 МГц'],
  ['Усиление передающей антенны','Gизл','6 дБ'],
  ['Усиление приёмника по 2f','Gпр,2f','6 дБ'],
  ['Усиление приёмника по 3f','Gпр,3f','5 дБ'],
  ['Потери в стене (туда-обратно)','Kпот','10⁻⁴'],
  ['Мощность в непрерывном режиме','Pизл','4 Вт'],
  ['Мощность в импульсном режиме (пиковая)','Pимп','240 Вт при Pср = 4 Вт'],
  ['Эффективная площадь полупроводника','σ₂','10⁻⁵ м²'],
  ['Эффективная площадь полупроводника','σ₃','10⁻⁹ м²'],
  ['Эффективная площадь МОМ-контакта','σ₂ / σ₃','10⁻⁹ / 10⁻⁸ м²'],
  ['Толщина стены','—','0,30 м']],fontsize=9)

heading('Длины волн',2)
fml('λ = c / f,   c = 3·10⁸ м/с')
para('Подстановка значений: λf = 3·10⁸ м/с / 9·10⁸ Гц = 0,3333 м; λ2f = 0,3333 м / 2 = 0,1667 м; λ3f = 0,3333 м / 3 = 0,1111 м. Размерность результата — метры.')
caption('длины волн составляющих f, 2f и 3f','tab')
table(['Составляющая','Частота, МГц','Длина волны, м'],
 [['f','900','0,3333'],['2f','1800','0,1667'],['3f','2700','0,1111']],fontsize=9)

heading('Уровни отклика гармоник',2)
fml('P₂f = (Pизл·Gизл)² · Gпр,2f · λ₂f² · σ₂ · Kпот / ((4π)⁴ · R⁶)')
fml('P₃f = (Pизл·Gизл)³ · Gпр,3f · λ₃f² · σ₃ · Kпот / ((4π)⁵ · R⁸)')
fml('L = 10·lg(P·10³),   P в ваттах, L в дБм')
para('Здесь R — расстояние от антенны до нелинейного элемента; Gизл = Gпр,2f = 10^(6/10) = 3,981, Gпр,3f = 10^(5/10) = 3,162 (коэффициенты усиления по мощности).')
fml('Pср = Pимп / Q,   Q = 1/(F·τ)')
para('где F — частота следования зондирующих импульсов, τ — их длительность. Для параметров стенда указано Pср = 4,0 Вт при Pимп = 240 Вт, откуда Q = Pимп/Pср = 240/4 = 60, то есть F·τ = 1/60 ≈ 0,0167 с. Средняя мощность излучения при импульсном зондировании остаётся на уровне CW, но пиковая мощность, подставляемая в формулы отклика, возрастает в 60 раз — это и даёт кратное увеличение глубины зондирования.')

heading('Пример расчёта: CW, R = 0,1 м, вторая гармоника',2)
para('Алгебраическая форма по формуле (1.2):')
fml('P₂f = (Pизл·Gизл)² · Gпр,2f · λ₂f² · σ₂ · Kпот / ((4π)⁴ · R⁶)')
para('Подстановка численных значений (Pизл = 4 Вт, Gизл = Gпр,2f = 3,981, λ₂f = 0,1667 м, σ₂ = 10⁻⁵ м², Kпот = 10⁻⁴, R = 0,1 м):')
fml('P₂f = [(4·3,981)² · 3,981 · (0,1667)² · 10⁻⁵ · 10⁻⁴] / [(4π)⁴ · (0,1)⁶] = 1,125·10⁻⁶ Вт')
para('Результат с размерностью: P₂f = 1,125·10⁻⁶ Вт, что в дБм по формуле (1.4) даёт')
fml('L₂f = 10·lg(1,125·10⁻⁶ · 10³) = −29,5 дБм')
para('Для третьей гармоники при тех же условиях по формуле (1.3): P₃f = 6,25·10⁻⁹ Вт, L₃f = −62,0 дБм. При переходе в импульсный режим (Pизл = 240 Вт) уровни возрастают: P₂f = 4,05·10⁻³ Вт, L₂f = +6,1 дБм и P₃f = 6,75·10⁻⁴ Вт, L₃f = −31,7 дБм — то есть вторая гармоника при R = 0,1 м выходит за верх шкалы анализатора (0 дБм), а третья остаётся в пределах диапазона.')

caption('расчётные уровни гармоник полупроводниковой закладки','tab')
rows=[]
for R in Rs:
    p2,p3,L2,L3=calc(4,R)
    rows.append(['CW, 4 Вт',_num(R,1),f'{p2:.3e}'.replace('.',','),_num(L2,1),f'{p3:.3e}'.replace('.',','),_num(L3,1),_num(L2-L3,1)])
for R in Rs:
    p2,p3,L2,L3=calc(240,R)
    rows.append(['Импульс, 240 Вт',_num(R,1),f'{p2:.3e}'.replace('.',','),_num(L2,1),f'{p3:.3e}'.replace('.',','),_num(L3,1),_num(L2-L3,1)])
table(['Режим','R, м','P₂f, Вт','L₂f, дБм','P₃f, Вт','L₃f, дБм','L₂f−L₃f, дБ'],rows,fontsize=8)
para('Расчёт даёт более высокий уровень 2f для принятой модели полупроводниковой закладки на всех пяти расстояниях. Уменьшение расстояния особенно сильно повышает уровни, поскольку в формулах присутствуют множители R⁻⁶ и R⁻⁸.')

heading('Сравнение с МОМ-контактом',2)
rows=[]
for mode,P in [('CW, 4 Вт',4),('Импульс, 240 Вт',240)]:
    for obj,s2,s3 in [('Полупроводник',s2p,s3p),('МОМ-контакт',s2m,s3m)]:
        p2,p3,L2,L3=calc(P,.1,s2,s3)
        rows.append([mode,obj,_num(L2,1),_num(L3,1),'2f' if L2>L3 else '3f'])
caption('сравнение полупроводниковой закладки и МОМ-контакта при R = 0,1 м','tab')
table(['Режим','Объект','L₂f, дБм','L₃f, дБм','Преобладающая гармоника'],rows,fontsize=9)
para('При расчётном сравнении у полупроводниковой закладки выше 2f, у МОМ-контакта — 3f. В импульсном режиме расчётные уровни вблизи цели выходят за динамический диапазон стендового индикатора.')

# --- 2. Блок-схема ---
section('2. Блок-схема лабораторной установки')
para('Стенд Lab_Nonlinear_Locator_gr1.exe моделирует квартиру размером 5×4 м с кухней, прихожей и жилой зоной; стены железобетонные, толщиной 0,30 м. Панель управления задаёт питание локатора, режим излучения (CW или Pulse), мощность и чувствительность. Спектроанализатор отображает f = 900 МГц, 2f = 1800 МГц и 3f = 2700 МГц. Положение антенны задаётся щелчком мыши по плану, метки фиксируются средствами стенда.')
p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run().add_picture(str(diagram),width=Cm(12.0));caption('функциональная схема нелинейного локатора (составлено по описанию стенда)','fig')
para('Методика CW-поиска: Pизл = 4 Вт, чувствительность 40 дБ; стены и перегородки сканировались последовательными кликами вдоль поверхности, отклики сравнивались по уровням 2f и 3f, положение цели оценивалось по максимуму 2f. Отдельных логов стенда нет, поэтому координаты приведены как наблюдённые; после импульсного прохода они получили независимую проверку вторым проходом (см. раздел 4).')

# --- 3. Осциллограммы и спектры ---
section('3. Осциллограммы и спектры в контрольных точках')
para('Ниже приведены снимки экрана стенда в контрольных точках: первый и повторный проходы в непрерывном режиме, импульсный проход и серия замеров по расстоянию. На снимках читаются параметры режима («Режим НП: Pulse», «Текущая мощн.: 4 Вт», «Текущая чувств.: 40 дБ», «Импульсный режим: Pср = 4,0 Вт; Pимп = 240 Вт»), координаты меток и уровни гармоник 2f и 3f, а также метки пользователя со списком номеров.')
_shot_items=[]
for path,label in [(_SHOTS[1],'повторный проход в непрерывном режиме: 26 меток'),
                   (_SHOTS[2],'импульсный проход: 10 меток, те же объекты')]:
    if path.exists():
        _shot_items.append((path,label))
if len(_shot_items)==2:
    _n0=_next(_FIG_N); _n1=_next(_FIG_N)
    fig_pair([(_shot_items[0][0], f'Рисунок {SEC_N[0]}.{_n0} — '+_shot_items[0][1]),
              (_shot_items[1][0], f'Рисунок {SEC_N[0]}.{_n1} — '+_shot_items[1][1])])
elif _shot_items:
    for path,label in _shot_items:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(path),width=Cm(9.0))
        caption(label,'fig')

# --- 4. Результаты измерений ---
section('4. Результаты измерений в виде графиков и таблиц')

heading('Поиск нелинейных элементов в непрерывном режиме (CW)',2)
para('Пользователь предоставил два снимка прохождения в CW при 4 Вт и 40 дБ: первый проход — 10 меток, повторный — 26 меток. Разбор координат и уровней показал повторные метки в близких кластерах, поэтому 26 отметок не интерпретируются как 26 независимых закладок: список из 26 меток разбит на десять пространственных кластеров, представитель каждого выбран по максимуму уровня 2f, как предписывает методичка (п. 4).')
rows=[]
def _sgn(value,digits=1):
    if value is None: return '—'
    txt=_num(value,digits)
    return ('+' if value>=0 else '−')+txt.lstrip('-')
for _i,(area,mid,r) in enumerate(CLUSTER_BEST,1):
    x,y,a,b=r['X'],r['Y'],r['L2f'],r['L3f']
    pr=BY_MARK.get(mid)
    cx,cy=_corr_xy(pr) if pr else (x,y)
    d=pr['cw_h2'] if pr else depth(a)
    dl=(a-b) if b is not None else None
    if dl is None: tag='—'
    elif dl>5: tag=f'кандидат; Δ={_sgn(dl)}'
    elif dl<0: tag=f'МОМ-отклик; Δ={_sgn(dl)}'
    else: tag=f'сомнительно; Δ={_sgn(dl)}'
    if mid=='M11': tag+='; максимум 2f в кластере, тип не определяется'
    if d is not None and d>WALL_T: tag+='; глубина вне стены'
    rows.append([area,mid,_num(x),_num(y),_num(a,1),_num(b,1),_num(d,3),tag])
caption('результаты поиска нелинейных элементов в непрерывном режиме (аналог таблицы 1.15 методички)','tab')
table(['Область','Метка','X, м','Y, м','2f, дБм','3f, дБм','h(2f), м','Оценка'],rows,fontsize=7.5)
para('Для девяти из десяти представителей измеренный уровень 2f выше уровня 3f с большим разделением (Δ = +10,3…+17,7 дБ) — спектральный признак полупроводниковой (p-n перехода) закладки. Явные точки с 3f ≥ 2f: M13 (1,94; 3,54 м; −58,8/−58,6 дБм) и M26 (0,43; 2,94 м; −56,0/−55,0 дБм) — их признак соответствует МОМ-отражателю, в кандидаты они не включены. Десятый представитель — M11 в кластере верхней стены x ≈ 0,5–0,75 м: по максимуму 2f (−56,1 дБм, против −60,1 дБм у M3) положение цели уточнено, но Δ = +2,4 дБ не позволяет определить тип объекта. Точки M11, M12 и M24 (Δ = +2,4; +0,7 и +3,4 дБ) требуют повторной проверки, поэтому число подтверждённых закладок по имеющимся данным не фиксируется как окончательное.')
para('Глубина h(2f) рассчитана инверсией (1.2) для CW, 4 Вт, σ₂ = 10⁻⁵ м² и Kпот = 10⁻⁴ при положении антенны над проекцией цели; это не независимое измерение глубины: в трёх точках (M3, M8, M9) оценка превышает толщину стены 0,30 м, что указывает на неточность максимума 2f либо на огрубленность модели.',italic=True)

heading('Поиск в импульсном режиме',2)
para('Импульсный проход выполнен на том же стенде и в том же помещении, что и CW-проход. Метки расставлены заново, поэтому нумерация M1–M10 соответствует CW-проходу по порядку (совпадение подтверждено близостью координат). Для текущего положения антенны прибор показывает 2-гармонику −21 дБм и 3-гармонику 0 дБм; пик на 2700 МГц обрезан верхом шкалы анализатора, то есть его истинный уровень выше показанного.')
rows=[]
for r in MARK_ROWS:
    cx,cy=_corr_xy(r)
    l2='≥'+_num(r['pl_l2'],1) if r['pl_clip2'] else _num(r['pl_l2'],1)
    h2='≤'+_num(r['pl_h2'],3) if r['pl_clip2'] else _num(r['pl_h2'],3)
    rows.append([r['mark'],_num(r['x_pl']),_num(r['y_pl']),l2,_num(r['pl_l3'],1),
                 _num(r['cw_l2'],1),_num(r['cw_l3'],1),_num(r['cw_dl'],1),_num(r['pl_dl'],1),
                 _num(r['cw_h2'],3),h2,_num(r['cw_h3'],3),_num(r['pl_h3'],3)])
caption('экспериментальный поиск в импульсном режиме (аналог таблицы 1.16 методички) и уровни в двух режимах','tab')
table(['№','X, м','Y, m'.replace('m','м'),'2f имп.','3f имп.','2f CW','3f CW','ΔL CW','ΔL имп.','h(2f) CW','h(2f) имп.','h(3f) CW','h(3f) имп.'],rows,fontsize=7)
para('Глубина рассчитана инверсией (1.2) при Pизл = 240 Вт (пиковая мощность), σ₂ = 10⁻⁵ м² и Kпот = 10⁻⁴. У метки M2 уровень 2f записан как «≥ 0,0» (упёрся в верх шкалы), поэтому глубина — оценка сверху (не глубже 0,126 м).',italic=True)

para('ΔL = L₂f − L₃f. Во всех десяти точках обоих проходов ΔL > 0, то есть отклик по второй гармонике превышает отклик по третьей — спектральный признак полупроводникового элемента. В CW-проходе признак выражен отчётливо (среднее ΔL = ' + _num(_mean([r['cw_dl'] for r in MARK_ROWS]),1) + ' ± ' + _num(_std([r['cw_dl'] for r in MARK_ROWS]),1) + ' дБ), в импульсном режиме он сохраняется, но ослабевает (среднее ' + _num(_mean([r['pl_dl'] for r in MARK_ROWS]),1) + ' ± ' + _num(_std([r['pl_dl'] for r in MARK_ROWS]),1) + ' дБ): уровни обеих гармоник подняты к верху шкалы, где разность между ними сокращается. Ни в одной точке признак МОМ-отклика не появился, хотя в CW-проходе такие точки в других местах помещения (M13, M26) зафиксированы — то есть стенд различает типы откликов.')
para('Глубины по 2f и по 3f систематически расходятся: отношение R(2f)/R(3f) составляет в среднем ' + _num(_mean([r['cw_ratio'] for r in MARK_ROWS]),2) + ' в CW и ' + _num(_mean([r['pl_ratio'] for r in MARK_ROWS]),2) + ' в импульсном режиме, то есть третья гармоника «указывает» более близкую цель. Это не ошибка измерения, а свойство принятой в методичке пары σ₂ = 10⁻⁵ и σ₃ = 10⁻⁹ м²: при принудительном согласовании глубин требуемая σ₃ оказывается в ' + _num(_mean([r['cw_sig3'] for r in MARK_ROWS])/1e-9,0) + ' раз (CW) и в ' + _num(_mean([r['pl_sig3'] for r in MARK_ROWS])/1e-9,0) + ' раз (импульсный режим) больше учебной. Основным результатом работы считается глубина по 2f: сигнал 2f сильнее и менее подвержен влиянию шума; глубина по 3f приведена как контрольная оценка.')
if (BASE/'графики_CW_импульс.png').exists():
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(BASE/'графики_CW_импульс.png'),width=Cm(11.0))
    caption('уровни 2f и 3f по десяти меткам в непрерывном и импульсном режимах; пунктиром отмечен верх шкалы анализатора 0 дБм','fig')

heading('Переход CW → импульсный режим',2)
para('Скважность Q = 60 означает, что переход CW → Pulse меняет пиковую мощность излучения в 60 раз (4 → 240 Вт), но не меняет среднюю мощность: Pср = Pимп/Q = 240/60 = 4 Вт. Поэтому для импульсного режима подставляется пиковая мощность 240 Вт, а расчётный сдвиг уровней определяется соотношением P₂f ∝ Pизл², P₃f ∝ Pизл³, а не изменением дозы облучения: ожидается сдвиг ' + _num(10*2*math.log10(P_PULSE/P_CW),2) + ' дБ по 2f и ' + _num(10*3*math.log10(P_PULSE/P_CW),2) + ' дБ по 3f.')
para('Измеренный сдвиг составил ' + _num(_mean([r['d2'] for r in MARK_ROWS]),1) + ' ± ' + _num(_std([r['d2'] for r in MARK_ROWS]),1) + ' дБ по 2f и ' + _num(_mean([r['d3'] for r in MARK_ROWS]),1) + ' ± ' + _num(_std([r['d3'] for r in MARK_ROWS]),1) + ' дБ по 3f, то есть расчёт превышен на ' + _num(_mean([r['e2'] for r in MARK_ROWS]),1) + ' дБ и ' + _num(_mean([r['e3'] for r in MARK_ROWS]),1) + ' дБ соответственно. Превышение не постоянно (по 2f от ' + _num(min([r['e2'] for r in MARK_ROWS]),1) + ' до ' + _num(max([r['e2'] for r in MARK_ROWS]),1) + ' дБ), поэтому сменой одной лишь мощности излучения оно не объясняется. По закону R⁻⁶ такое превышение соответствует изменению расстояния до цели: отношение R(CW)/R(импульс) по 2f составляет в среднем ' + _num(_mean([r['r2'] for r in MARK_ROWS]),2) + ', по 3f — ' + _num(_mean([r['r3'] for r in MARK_ROWS]),2) + '. То есть в импульсном проходе антенна находилась ближе к отмеченным целям, и глубины двух режимов нельзя сравнивать напрямую.')
_xs=[3*r['e3']-4*r['e2'] for r in MARK_ROWS]
_ys=[9*r['e2']-6*r['e3'] for r in MARK_ROWS]
_jr=[10**(y/60) for y in _ys]
para('Проверить, объясняется ли расхождение только мощностью и расстоянием, можно по двум гармоникам: избыток уровня e₂ = 2x + y и e₃ = 3x + (4/3)y, где x = 10·lg(F) — поправка к мощности излучения, y = 60·lg(R(CW)/R(имп.)) — вклад изменения расстояния в дБ; отсюда y = 9e₂ − 6e₃ и x = 3e₃ − 4e₂. Подстановка измеренных избытков даёт x в среднем ' + _num(_mean(_xs),1) + ' дБ, то есть F = 10^(x/10) = ' + _num(10**(_mean(_xs)/10),4) + ' при расчётном значении 1, и R(CW)/R(имп.) = ' + _num(_mean(_jr),1) + '. Оба результата физически неприемлемы: излучать в сотни раз слабее номинала стенд не мог, а расстояние между проходами отличается максимум на 0,18 м. Следовательно, остаточное расхождение связано с самим объектом — эффективное σ (или параметры затухания) в импульсном режиме иное, чем в CW. Это диагностика расхождения, а не подтверждение модели.')

heading('Ограничения шкалы и поправка на чувствительность',2)
para('Верх шкалы анализатора — 0 дБм. Уровень 2f метки M2 в импульсном режиме записан как 0,0 дБм, то есть пик упёрся в предел шкалы (на снимке это видно и для 3f текущей точки: вершина пика на 2700 МГц обрезана). Для таких точек показание является нижней оценкой уровня, а вычисленная глубина — верхней оценкой; при обработке они помечены знаками «≥» и «≤». Методичка (с. 85) предписывает в такой ситуации уменьшать чувствительность приёмника шагом 5 дБ до появления запаса, записывая её значение для каждой метки. В представленных данных все десять меток сняты при 40 дБ, поэтому приведённые уровни поправки не требуют.')
para('Правило приведения к опорной чувствительности 40 дБ: L(40 дБ) = L(показание) + (40 − S). Знак и величину сдвига нужно подтвердить контрольной точкой на стенде — замером L₂f одной и той же метки при 40 дБ и при 30 дБ.')
if SENS_CONTROL:
    _c=SENS_CONTROL[0]
    _dS=40.0-_c['sens_other']
    _dL=_c['L2f_40']-_c['L2f_other']
    caption('контрольная точка чувствительности','tab')
    table(['Метка','L₂f при 40 дБ, дБм','L₂f при ' + _num(_c['sens_other'],0) + ' дБ, дБм','Сдвиг, дБ','k = ΔL/ΔS'],
          [[str(_c.get('mark') or '—'),_num(_c['L2f_40'],1),_num(_c['L2f_other'],1),_num(_dL,1),_num(_dL/_dS,3)]],fontsize=9)
    para('Контрольная точка измерена: метка ' + str(_c.get('mark') or '—') + ', L₂f = ' + _num(_c['L2f_40'],1) + ' дБм при 40 дБ и ' + _num(_c['L2f_other'],1) + ' дБм при ' + _num(_c['sens_other'],0) + ' дБ. Сдвиг показания составляет ' + _num(_dL,1) + ' дБ при изменении чувствительности на ' + _num(_dS,0) + ' дБ, то есть коэффициент пересчёта k = ΔL/ΔS = ' + _num(_dL/_dS,3) + ' дБ на 1 дБ чувствительности; поправка применяется автоматически ко всем показаниям при S ≠ 40 дБ через lr6_model.set_sens_calibration.')
else:
    para('Эта контрольная точка в материалах отсутствует, поэтому в расчёте она не применялась и все приведённые уровни относятся к 40 дБ без поправки. Данные вносятся в lr6/sens_control.csv (метка; L2f при 40 дБ; L3f при 40 дБ; чувствительность; L2f при другой чувствительности; L3f при другой чувствительности) — после этого отчёт пересобирается, а поправка применяется автоматически ко всем показаниям при S ≠ 40 дБ.')

maxd=max(math.hypot(r['dx'],r['dy']) for r in MARK_ROWS)
para('Координаты меток, расставленных заново в импульсном режиме, совпадают с CW-координатами: максимальное расхождение — ' + _num(maxd,2) + ' м, среднее — ' + _num(_mean([math.hypot(r['dx'],r['dy']) for r in MARK_ROWS]),2) + ' м. Это независимое подтверждение того, что в обоих проходах отмечены одни и те же объекты. В частности, пограничный кластер верхней стены подтверждён: та же точка в импульсном режиме даёт 2f = −7,1 и 3f = −7,2 дБм, то есть отклик существует, но с минимальным разделением гармоник, и тип объекта по-прежнему не определяется однозначно. Точки M11, M12 и M24 в импульсном проходе не переставлялись, поэтому подтверждения для них нет, и перепроверка остаётся необходимой.')

heading('Зависимость уровней от расстояния',2)
para('Методичка (п. 6–7) требует выбрать одну найденную закладку и, перемещая антенну перпендикулярно стене, измерить уровни 2f и 3f на расстояниях 0,1–0,5 м сначала в непрерывном, затем в импульсном режиме, нанести точки на графики и сравнить с расчётом домашнего задания. Серия выполнена в непрерывном режиме (4 Вт, чувствительность 40 дБ) по левой стене кухни: антенна отводилась от стены X = 0,30 м шагом около 0,05 м, координаты кликов и уровни сняты из окна статуса стенда.')
para('Принципиальное различие обозначений. В столбце R таблиц измерений указан отход антенны от стены d, а не расстояние до цели: элемент лежит в стене на глубине h, поэтому расстояние от антенны до элемента равно R = d + h. Проверка h = 0 (элемент на поверхности) — это отдельная гипотеза, и она проверяется по данным, а не принимается заранее.')
para('Соответствие требуемому диапазону. Методичка требует измерять на расстояниях 0,1–0,5 м. Фактически снят отход от стены d = 0,03…0,20 м; при найденной ниже глубине залегания h = 0,136…0,205 м это даёт расстояние до элемента R = 0,17…0,41 м, то есть ближняя граница требуемого диапазона перекрыта (минимальное R ≈ 0,17 м), а дальняя (0,5 м) не достигнута. Продолжение серии до d = 0,5 м по подгонке дало бы L₂f ≈ −75 дБм: это на 35 дБ (в 3,3·10³ раз по мощности) ниже ближней точки, но ещё на 35 дБ выше шумовой полки анализатора (около −110 дБм), то есть измеримо; основная трудность — не уровень, а многократно худшее отношение сигнал/шум и сильная зависимость результата от погрешности снятия координат клика, которая при R ≈ 0,64 м даёт ошибку глубины в несколько сантиметров.')
def _dist_rows(rows_src,h2,h3):
    out=[]
    for r in rows_src:
        out.append([_num(r['R'],2),_num(r.get('X'),2),_num(r.get('Y'),2),
                    _num(r['L2f'],1),_num(r.get('L3f'),1),_num(r.get('sens'),0),
                    _num(r['R']+h2['h_fit'],3) if h2 else '—',
                    _num(r['R']+h3['h_fit'],3) if h3 else '—'])
    return out
if CW_DIST:
    caption('серия измерений по расстоянию в непрерывном режиме (CW, 4 Вт, чувствительность 40 дБ)','tab')
    table(['d = отход от стены, м','X, м','Y, м','L₂f, дБм','L₃f, дБм','Чувств., дБ','R(2f) = d+h₂, м','R(3f) = d+h₃, м'],
          _dist_rows(CW_DIST,FIT2,FIT3),fontsize=8)
if PULSE_DIST:
    caption('серия измерений по расстоянию в импульсном режиме (Pизл = 240 Вт, чувствительность 40 дБ)','tab')
    table(['d = отход от стены, м','X, м','Y, м','L₂f, дБм','L₃f, дБм','Чувств., дБ','R(2f) = d+h₂, м','R(3f) = d+h₃, м'],
          _dist_rows(PULSE_DIST,PULSE_FIT2,PULSE_FIT3),fontsize=8)
else:
    para('Серия в импульсном режиме на тех же точках в материалах отсутствует, поэтому таблица для неё оставлена пустой: расчётные значения раздела 1 её не заменяют. Измеренные точки вносятся в lr6/pulse_dist.csv — после этого отчёт пересобирается автоматически.')

heading('Проверка показателей степени R⁻⁶ и R⁻⁸',2)
para('Модель даёт для N-й гармоники L_Nf = C_N − 10·(2N+2)·lg10(d + h). Подгонка (C, h) по кривой L(d) определяет глубину h независимо от калибровки уровня, то есть независимо от σ₂ и σ₃, и потому служит независимой проверкой самих показателей степени: при верной модели свободный показатель k, найденный при найденном h, должен совпасть с 60 дБ/декаду для 2f и 80 дБ/декаду для 3f.')
rows=[]
for f in (FIT2, FIT3, PULSE_FIT2, PULSE_FIT3):
    if not f: continue
    mode='CW' if f in (FIT2,FIT3) else 'имп.'
    rows.append([mode,f'{f["harmonic"]}f',_num(f['h_fit'],3),_num(f['C_fit'],1),
                 _num(f['rms_fit'],2),_num(f['k_fit'],1),_num(f['k_expected'],0),
                 _num(f['rms_h0'],2),
                 f'{f["sigma"]:.2e}'.replace('.',','),_num(f['sigma']/f['sigma_ref'],1),
                 _num(f['sigma_max']/f['sigma_min'],2),
                 'совпадает' if abs(f['k_fit']-f['k_expected'])<=3 else 'не совпадает'])
caption('результаты подгонки L(d) = C − k·lg10(d + h): показатели степени и эффективная σ','tab')
table(['Режим','Гарм.','h, м','C, дБм','СКО, дБ','Свободный k','Ожид. k','СКО при h=0','σ по подгонке, м²','× справ.','Разброс σ','Вывод'],
      rows,fontsize=7.5)
para('Результат: свободный показатель степени составил ' + _num(FIT2['k_fit'],1) + ' дБ/декаду для 2f (ожидается 60) и ' + _num(FIT3['k_fit'],1) + ' дБ/декаду для 3f (ожидается 80) — оба показателя подтверждены. Гипотеза h = 0 (элемент лежит на поверхности стены) даёт СКО ' + _num(FIT2['rms_h0'],1) + ' и ' + _num(FIT3['rms_h0'],1) + ' дБ при свободном показателе ' + _num(FIT2['k_free_h0'],1) + ' дБ/декаду, то есть не согласуется ни с одним из показателей степени и отвергается: элемент действительно залегает в толщине стены, обе оценки глубины укладываются в 0,30 м. Глубины, полученные независимо по двум гармоникам, различаются: h(2f) = ' + _num(FIT2['h_fit'],3) + ' м, h(3f) = ' + _num(FIT3['h_fit'],3) + ' м (расхождение ' + _num(abs(FIT2['h_fit']-FIT3['h_fit']),3) + ' м) — та же по природе несогласованность пары σ₂ и σ₃, что и в таблице 4.2: третью гармонику приходится приписывать более глубокому слою отражателя, чтобы согласовать её с учебным значением σ₃.')
para('Для второй гармоники подгонка даёт σ₂ = ' + f'{FIT2["sigma"]:.2e}'.replace('.',',') + ' м², то есть в ' + _num(FIT2['sigma']/FIT2['sigma_ref'],1) + ' раза больше справочного значения 10⁻⁵ м², причём разброс σ₂ по пяти точкам составляет всего ' + _num(FIT2['sigma_max']/FIT2['sigma_min'],2) + ' раза. Это сильный аргумент: постоянная по расстоянию σ₂ означает, что геометрия серии описана верно и уровень 2f калиброван правильно. Для третьей гармоники требуется σ₃ = ' + f'{FIT3["sigma"]:.2e}'.replace('.',',') + ' м² — в ' + _num(FIT3['sigma']/FIT3['sigma_ref'],0) + ' раз больше справочных 10⁻⁹ м², и разброс по точкам в ' + _num(FIT3['sigma_max']/FIT3['sigma_min'],2) + ' раза больше, чем для 2f. Вывод: вторая гармоника подтверждает каноническую модель количественно, третья — только качественно (показатель степени верен, абсолютный уровень требует σ₃ на три порядка больше справочной).')
_HAS_PULSE = bool(PULSE_DIST)
_CAP_COMBINED = ('обе серии на одном графике, как требует методичка (п. 6–7): '
                 + ('видно, что уровни в импульсном режиме выше на постоянную величину, а наклоны кривых совпадают.'
                    if _HAS_PULSE else
                    'импульсная серия пока не измерена, поэтому на графике только непрерывный режим; после её снятия кривые обоих режимов будут нанесены здесь.'))
_CAP_THEORY_PULSE = ('расчётные зависимости для импульсного режима '
                     + ('с нанесёнными экспериментальными точками.' if _HAS_PULSE
                        else '(экспериментальные точки пока не нанесены).'))
_g_items=[]
for fn,cap in [('графики_L_R_CW.png','зависимость уровней 2f и 3f от отхода антенны от стены в непрерывном режиме: эксперимент (точки), подгонка L = C − k·lg10(d + h) и расчёт по (1.2)–(1.3) при R = d со справочной σ'),
                ('графики_L_R_импульсный.png','та же зависимость в импульсном режиме (Pизл = 240 Вт).'),
                ('графики_L_R_оба_режима.png',_CAP_COMBINED)]:
    fp=BASE/fn
    if fp.exists(): _g_items.append((fp,cap))
if len(_g_items)>=2:
    fig_pair([(_g_items[0][0], f'Рисунок {SEC_N[0]}.{_next(_FIG_N)} — '+_g_items[0][1]),
              (_g_items[1][0], f'Рисунок {SEC_N[0]}.{_next(_FIG_N)} — '+_g_items[1][1])])
    for fp,cap in _g_items[2:]:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(fp),width=Cm(11.0))
        caption(cap,'fig')
elif _g_items:
    for fp,cap in _g_items:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(fp),width=Cm(11.0))
        caption(cap,'fig')

# --- 5. Выводы по каждому пункту измерений ---
section('5. Выводы по каждому пункту измерений в сравнении с теорией')
para('По каждому пункту измерений сопоставлены экспериментальный результат, предсказание теории и предположение о причине расхождения (табл. 5.1).')
caption('сопоставление результатов измерений с теорией по каждому пункту','tab')
table(['Пункт измерений','Результат измерения','Сравнение с теорией','Предположение о расхождении'],
 [['1. Расчёт домашнего задания (разд. 1)',
   'L₂f = −29,5 дБм при R = 0,1 м в CW; расчёт уровней на 0,1–0,5 м в двух режимах',
   'Согласуется с расчётом по методичке; у полупроводника выше 2f, у МОМ-контакта — 3f',
   'Расхождений нет'],
  ['2. Поиск в непрерывном режиме (разд. 4)',
   '26 меток → 10 кластеров; ΔL = +10,3…+17,7 дБ у девяти представителей; 3f ≥ 2f в M13 и M26',
   'Признак p-n перехода подтверждён; в M13 и M26 — признак МОМ-отклика',
   'Точки M11, M12, M24 (Δ = +2,4; +0,7; +3,4 дБ) — неточность максимума 2f при кликовом сканировании'],
  ['3. Поиск в импульсном режиме (разд. 4)',
   'ΔL = 2,3 ± 1,7 дБ в тех же десяти точках; сдвиг +47,5 ± 4,9 дБ (2f) и +58,8 ± 3,4 дБ (3f)',
   'Расчёт даёт +35,56 и +53,34 дБ; остаток объясняется изменением расстояния до цели',
   'Изменение эффективного σ отражателя в импульсном режиме; глубины двух режимов несопоставимы'],
  ['4. Глубина залегания (разд. 4)',
   'h(2f) = 0,172–0,335 м (CW) и 0,126–0,196 м (импульс); в трёх точках оценка больше 0,30 м',
   'По порядку величины соответствует толщине стены 0,30 м',
   'Огрубленность модели (σ₂ и σ₃ усреднены для класса объектов) и погрешность максимума 2f'],
  ['5. Серия по расстоянию (разд. 4)',
   'Отход 0,03–0,20 м (R = 0,17…0,41 м); k = 60,2 и 81,1 дБ/дек; h = 0,136 и 0,205 м',
   'Показатели 60 и 80 дБ/дек подтверждены; гипотеза h = 0 отвергнута (СКО 11,2 и 17,2 дБ)',
   'Дальняя граница 0,5 м не достигнута: уровень падает до −75 дБм при ухудшении отношения сигнал/шум'],
  ['6. Ограничения прибора (разд. 4)',
   'M2: 2f = 0,0 дБм (верх шкалы); все метки сняты при 40 дБ',
   'Методичка требует снижать чувствительность шагом 5 дБ и фиксировать её',
   'Уровень M2 — нижняя оценка, глубина — верхняя (≤ 0,126 м); контрольная точка 40/30 дБ не измерена']],
 fontsize=7.5)

# --- 6. Ответы на контрольные вопросы ---
section('6. Ответы на контрольные вопросы')
qas=[
('1. В чём физическая сущность нелинейного рассеяния на p-n переходе?','Зондирующее поле создаёт переменное напряжение на нелинейной ВАХ p-n перехода. Ток становится несинусоидальным и содержит гармоники частоты зондирования; элемент переизлучает компоненты 2f, 3f и выше.'),
('2. Почему у полупроводника обычно доминирует 2f, а у корродированной арматуры — 3f?','У p-n перехода ВАХ асимметрична, поэтому существенен квадратичный член разложения. У симметричного МОМ-контакта чётные составляющие выражены слабее, а кубическая нелинейность даёт сильную третью гармонику.'),
('3. Почему мощность убывает как R⁻⁶ для 2f и R⁻⁸ для 3f?','В нелинейном локаторе поле проходит путь к цели и обратно, а мощность рассеяния зависит от соответствующей степени поля. Канонические уравнения дают P₂f ∝ R⁻⁶ и P₃f ∝ R⁻⁸; третья гармоника быстрее ослабевает с расстоянием.'),
('4. Для чего применяются наушники и что такое эффект затухания?','Наушники позволяют слушать демодулированный отклик и выявлять его изменения. Вблизи p-n перехода уровень аудиошума резко снижается — это называют эффектом затухания; слышимые признаки помогают оценивать и работу активного устройства.'),
('5. Как подтверждают МОМ-контакт простукиванием?','Поверхность слегка подвергают механическому воздействию, не прекращая наблюдение. Нестабильный окисный контакт меняет состояние, поэтому уровни гармоник скачут и могут сопровождаться треском; отклик исправного p-n перехода обычно стабильнее.'),
('6. Почему антенну удерживают в 5–15 см от поверхности?','Близкое расстояние обеспечивает достаточную напряжённость зондирующего поля и принимаемого отклика, повышает вероятность обнаружения и улучшает пространственную локализацию; при слишком большом зазоре уровень быстро уменьшается.'),
('7. Каковы преимущества импульсного режима?','Импульсный режим обеспечивает большую пиковую мощность при ограниченной средней мощности благодаря скважности. Это увеличивает глубину зондирования и позволяет ограничивать среднее воздействие на оператора по сравнению с непрерывным излучением.'),
('8. Как разложение ВАХ объясняет доминирование 2f и 3f?','При s(t) = A cos(ωt) квадратичный член βs² содержит постоянную составляющую и компоненту cos(2ωt), амплитуда которой пропорциональна βA². Кубический член γs³ содержит компоненты ω и 3ω; амплитуда 3f пропорциональна γA³. Асимметричная ВАХ p-n перехода усиливает β, симметричный МОМ-контакт — относительную роль γ.'),
('9. По каким компонентам делают вывод о закладке?','Сравнивают уровни спектральных составляющих 2f и 3f при устойчивом отклике и проверяют положение максимума. Существенное превышение 2f над 3f поддерживает гипотезу полупроводниковой закладки; доминирование 3f указывает на вероятную МОМ-структуру. Пограничный результат требует дополнительных проверок.'),
('10. Как учитывается затухание в стене?','В уравнениях (1.2) и (1.3) введён линейный коэффициент Kпот, умножающий мощность. Для железобетона принято ослабление 40 дБ на путь туда-обратно, то есть Kпот = 10⁻⁴. В реальной конструкции потери зависят от материала, толщины, влажности, частоты и геометрии пути.')]
for q,a in qas:
    p=doc.add_paragraph();p.paragraph_format.keep_with_next=True;r=p.add_run(q);r.bold=True
    para(a)

# --- Выводы (структурная часть) ---
heading('Выводы',1)
para('Основные результаты расчётов домашнего задания: длины волн λf = 0,3333 м, λ2f = 0,1667 м, λ3f = 0,1111 м; уровни гармоник полупроводниковой закладки в CW при 4 Вт и в импульсном режиме при 240 Вт на расстояниях 0,1–0,5 м по формулам (1.2)–(1.4); скважность импульсного режима Q = 60 при F·τ ≈ 0,0167 с; различие спектральных признаков полупроводника (преобладание 2f) и МОМ-контакта (преобладание 3f).')
for txt in [
'1. Спектральный признак подтверждён в обоих режимах: во всех десяти точках ΔL > 0 (в CW среднее 13,6 ± 3,8 дБ, в импульсном режиме 2,3 ± 1,7 дБ), в точках M13 и M26 — 3f ≥ 2f (МОМ-признак). Отклонение от теории — пограничные точки M11, M12, M24; предположение — неточность максимума 2f при кликовом сканировании.',
'2. Переход CW → импульсный режим согласуется с расчётом лишь частично: расчёт даёт +35,56 и +53,34 дБ, измерено +47,5 ± 4,9 и +58,8 ± 3,4 дБ. Непостоянство превышения указывает на изменение расстояния до цели (R(CW)/R(имп.) ≈ 1,60 и 1,17); совместное решение по двум гармоникам даёт неприемлемые F ≈ 0,0008 и R(CW)/R(имп.) ≈ 36, поэтому остаток относится к самому отражателю — его эффективное σ или параметры затухания в импульсном режиме отличаются от CW. Глубины двух режимов напрямую несопоставимы.',
'3. Глубины по инверсии (1.2) оценены в 0,172–0,335 м (CW) и 0,126–0,196 м (импульс); в трёх точках оценка превышает толщину стены 0,30 м. Расхождение объясняется огрубленностью модели (σ₂ и σ₃ усреднены для класса объектов) и погрешностью максимума 2f. Глубины по 3f систематически меньше в 1,68 и 1,23 раза, а согласованная σ₃ в 58 и 59 раз больше учебной 10⁻⁹ м², поэтому глубина по 2f принята основной, по 3f — контрольной.',
'4. Показатели степени подтверждены количественно: 60,2 дБ/декаду для 2f (ожидается 60) и 81,1 для 3f (ожидается 80); гипотеза h = 0 отвергнута (СКО 11,2 и 17,2 дБ), глубины 0,136 и 0,205 м укладываются в стену. Вторая гармоника требует σ₂ = 1,9·10⁻⁵ м² (в 1,9 раза больше справочной, разброс в 1,15 раза) — количественное подтверждение модели; третья требует σ₃ ≈ 9,1·10⁻⁷ м² (в 911 раз больше, разброс в 2,56 раза) — лишь качественное.',
'5. Показание M2 в импульсном режиме (2f = 0,0 дБм) упёрлось в верх шкалы, поэтому это нижняя оценка уровня, а глубина — верхняя (не глубже 0,126 м). Все метки сняты при чувствительности 40 дБ; контрольная точка 40/30 дБ не измерена и на значения не влияет.',
'6. Не завершены: серия в импульсном режиме (п. 7 методички) и контрольная точка 40/30 дБ. До их выполнения график обоих режимов содержит только непрерывный, а отчёт в части пунктов 2–3 является условным.']:
    para(txt)

heading('Список использованных материалов',1)
para('1. Манохин А. Е. Защита информации от утечки по техническим каналам: лабораторный практикум. Екатеринбург, 2026. Лабораторная работа № 6, с. 77–91.')
para('2. Виртуальный стенд Lab_Nonlinear_Locator_gr1.exe; скриншоты CW-прохождения (10 и 26 меток), импульсного прохода (10 меток) и серии замеров по расстоянию (5 меток) предоставлены пользователем.')
para('Примечание по оформлению: перед сдачей следует вписать ФИО, группу и преподавателя, выполнить серию по расстоянию в импульсном режиме (п. 7 методички) и контрольную точку чувствительности 40/30 дБ. Расчёты воспроизводятся скриптами lr6: lr6_model.py, diagnose_marks.py, dist_fit.py, pulse_calc.py, create_report.py; данные — cw_dist.csv, pulse_dist.csv, sens_control.csv, dist_fit.csv.')

# save
doc.save(DOC)
print(DOC)
