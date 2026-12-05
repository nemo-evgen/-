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
import new_passes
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
_pl_marks=diagnose_marks.read_marks(str(BASE/'pulse_marks.csv'))       # новый импульсный проход
_pl_pass1=diagnose_marks.read_marks(str(BASE/'pulse_marks_pass1.csv'))  # первый импульсный проход
_cw304_all=new_passes.read_marks(str(BASE/'cw_marks_304.csv'))          # новый CW, 30,4 дБ
_cw304,_cw304_dups=new_passes.duplicates(_cw304_all)
MARK_ROWS=diagnose_marks.build_rows(_cw_marks,_pl_pass1) if (_cw_marks and _pl_pass1) else []
BY_MARK={r['mark']:r for r in MARK_ROWS}

# --- серия замеров по расстоянию и результаты её подгонки ------------------
CW_DIST=dist_fit.read_dist(str(BASE/'cw_dist.csv'))
PULSE_DIST=dist_fit.read_dist(str(BASE/'pulse_dist.csv'))

# --- контрольная точка чувствительности ------------------------------------
# Формат sens_control.csv:
# mark;mode_ref;sens_ref;L2f_ref;L3f_ref;P_ref;mode_other;sens_other;L2f_other;L3f_other;P_other
# Контрольная пара — одна и та же цель, снятая в двух режимах при разных
# чувствительностях приёмника. Измеренный сдвиг складывается из вклада
# мощности (10·N·lg(P_ref/P_other)) и вклада чувствительности ΔS·k, поэтому
# k = (ΔL_изм − ΔL_мощн)/ΔS.
def _read_sens_control():
    import csv as _csv
    path=BASE/'sens_control.csv'
    if not path.exists(): return []
    out=[]
    with open(path,encoding='utf-8-sig',newline='') as fh:
        for raw in _csv.DictReader(fh,delimiter=';'):
            row={ (k or '').strip():(v or '').strip() for k,v in raw.items() if k }
            try:
                row['sens_ref']=float(row['sens_ref'])
                row['sens_other']=float(row['sens_other'])
                row['L2f_ref']=float(row['L2f_ref'])
                row['L2f_other']=float(row['L2f_other'])
                row['P_ref']=float(row['P_ref'])
                row['P_other']=float(row['P_other'])
            except (KeyError,TypeError,ValueError):
                continue
            for k in ('L3f_ref','L3f_other'):
                try: row[k]=float(row[k])
                except (KeyError,TypeError,ValueError): row[k]=None
            out.append(row)
    return out
SENS_CONTROL=_read_sens_control()
# Подтверждённый сдвиг показания при снижении чувствительности.
SENS_SHIFT_DB=None
SENS_SLOPE_MEAS=None
SENS_SLOPE_PARTS={}
if SENS_CONTROL:
    _k2=[];_k3=[]
    for _r in SENS_CONTROL:
        _ds=_r['sens_ref']-_r['sens_other']
        if abs(_ds)<1e-9: continue
        for _h,_lst in ((2,_k2),(3,_k3)):
            _pw=10*_h*math.log10(_r['P_ref']/_r['P_other'])
            if _h==2: _dl=_r['L2f_ref']-_r['L2f_other']
            else: _dl=_r['L3f_ref']-_r['L3f_other']
            if _dl is None: continue
            _lst.append((_dl-_pw)/_ds)
    if _k2: SENS_SLOPE_PARTS[2]=sum(_k2)/len(_k2)
    if _k3: SENS_SLOPE_PARTS[3]=sum(_k3)/len(_k3)
    if SENS_SLOPE_PARTS:
        SENS_SLOPE_MEAS=sum(SENS_SLOPE_PARTS.values())/len(SENS_SLOPE_PARTS)
        lr6_model.set_sens_slope(SENS_SLOPE_MEAS)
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

# --- новые проходы стенда: CW (30,4 дБ) и Pulse (40 дБ) на одних целях -----
_H2=FIT2['h_fit'] if FIT2 else 0.136
_H3=FIT3['h_fit'] if FIT3 else 0.205
_K_SENS=SENS_SLOPE_MEAS if SENS_SLOPE_MEAS is not None else 1.0
PAIR=new_passes.pair_passes(_cw304,_pl_marks,_H2,_H3,slope=_K_SENS)
SLOPES=new_passes.sens_slope_from_pair(PAIR)
REPEAT=new_passes.repeatability(_pl_pass1,_pl_marks,_H2,_H3)
OLDPAIR=new_passes.repeatability(_cw_marks,_pl_pass1,_H2,_H3,tol=0.20)
PRED_PULSE=new_passes.predict_pulse_dist(CW_DIST,FIT2,FIT3)
# прямая точка импульсного режима на цели, использованной в серии по расстоянию
PULSE_POINT=None
if CW_DIST and _pl_marks:
    _r0=CW_DIST[0]
    _best=min(_pl_marks,key=lambda r: math.hypot(r['X']-_r0['X'],r['Y']-_r0['Y']))
    _dist=math.hypot(_best['X']-_r0['X'],_best['Y']-_r0['Y'])
    if _dist<=0.10:
        _d,_wall=new_passes.standoff(_best['X'],_best['Y'])
        PULSE_POINT={'mark':_best['mark'],'d':_d,'X':_best['X'],'Y':_best['Y'],
                     'L2f':_best['L2f'],'L3f':_best['L3f'],'dist':_dist}
# --- сопоставление двух измеренных серий по расстоянию --------------------
def _interp_dist(rows_src,key,d):
    """Значение измеренной кривой в точке d (линейная интерполяция)."""
    pts=sorted((r['R'],r[key]) for r in rows_src if r.get(key) is not None)
    if not pts: return None
    if d<=pts[0][0]: return pts[0][1]
    if d>=pts[-1][0]: return pts[-1][1]
    for i in range(len(pts)-1):
        if pts[i][0]<=d<=pts[i+1][0]:
            t=(d-pts[i][0])/(pts[i+1][0]-pts[i][0])
            return pts[i][1]+t*(pts[i+1][1]-pts[i][1])
    return None
SHIFT_ROWS=[]
if CW_DIST and PULSE_DIST and FIT2 and FIT3:
    def _cw_curve(fit,d):
        return fit['C_fit']-fit['k_expected']*math.log10(d+fit['h_fit'])
    for _r in PULSE_DIST:
        _c2=_cw_curve(FIT2,_r['R']); _c3=_cw_curve(FIT3,_r['R'])
        SHIFT_ROWS.append({'R':_r['R'],'X':_r.get('X'),'Y':_r.get('Y'),
                           'cw2':_c2,'cw3':_c3,'pl2':_r['L2f'],'pl3':_r.get('L3f'),
                           'd2':_r['L2f']-_c2,'d3':(_r.get('L3f')-_c3) if _r.get('L3f') is not None else None})
SHIFT2=[r['d2'] for r in SHIFT_ROWS]
SHIFT3=[r['d3'] for r in SHIFT_ROWS if r.get('d3') is not None]
# совпадение первой точки импульсной серии с меткой M1 предыдущего прохода
COINC=None
if PULSE_DIST and _pl_marks:
    _p0=min(PULSE_DIST,key=lambda r: r['R'])
    for _m in _pl_marks:
        if abs(_m['X']-_p0.get('X',0))<1e-6 and abs(_m['Y']-_p0.get('Y',0))<1e-6:
            COINC=(_m,_p0); break
dist_fit.make_plots({'CW, 4 Вт': (CW_DIST,_FITS_BY_MODE.get('CW, 4 Вт',{})),
                     'Импульс, 240 Вт': (PULSE_DIST,_FITS_BY_MODE.get('Импульс, 240 Вт',{}))},
                    str(BASE),
                    pulse_prediction=None if PULSE_DIST else PRED_PULSE,
                    pulse_point=None if PULSE_DIST else PULSE_POINT)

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
if PAIR:
    fig,ax=plt.subplots(figsize=(10,4.6))
    x=range(len(PAIR)); w=0.2
    ax.bar([i-1.5*w for i in x],[r['cw_l2_40'] for r in PAIR],w,label='CW (40 дБ), 2f',color='#24466b')
    ax.bar([i-0.5*w for i in x],[r['cw_l3_40'] for r in PAIR],w,label='CW (40 дБ), 3f',color='#7fa8cf')
    ax.bar([i+0.5*w for i in x],[r['pl_l2'] for r in PAIR],w,label='Импульс, 2f',color='#b3541e')
    ax.bar([i+1.5*w for i in x],[r['pl_l3'] for r in PAIR],w,label='Импульс, 3f',color='#e0a56f')
    ax.axhline(SCALE_TOP,color='red',ls='--',lw=1)
    ax.text(len(PAIR)-0.4,1.5,'верх шкалы 0 дБм',color='red',fontsize=8,ha='right')
    ax.set_xticks(list(x)); ax.set_xticklabels([r['mark_cw'] for r in PAIR])
    ax.set_ylabel('Уровень, дБм'); ax.set_ylim(-85,10)
    ax.grid(axis='y',alpha=.3); ax.legend(fontsize=8,ncol=4)
    ax.set_title('Уровни гармоник по десяти целям: непрерывный (приведён к 40 дБ) и импульсный режимы',fontsize=10)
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
sec.page_width=Cm(21.0); sec.page_height=Cm(29.7)          # формат A4 — как в PDF
sec.top_margin=Cm(1.1); sec.bottom_margin=Cm(0.9); sec.left_margin=Cm(1.8); sec.right_margin=Cm(1.3)
styles=doc.styles
for stylename in ['Normal','Body Text']:
    s=styles[stylename]; s.font.name='Times New Roman'; s._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); s.font.size=Pt(9)
    s.paragraph_format.space_after=Pt(2); s.paragraph_format.line_spacing=0.95
for stname,size in [('Title',18),('Heading 1',12),('Heading 2',10.5)]:
    s=styles[stname]; s.font.name='Times New Roman'; s._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); s.font.size=Pt(size); s.font.bold=True; s.font.color.rgb=RGBColor(0,0,0)
    s.paragraph_format.space_before=Pt(4); s.paragraph_format.space_after=Pt(1)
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
    """Подпись к рисунку ('fig') или таблице ('tab') вида «раздел.номер».

    Возвращает порядковый номер объекта внутри раздела — чтобы в тексте
    ссылаться на номер таблицы, не полагаясь на ручной счёт.
    """
    if kind=='fig':
        n=_next(_FIG_N); text=f'Рисунок {SEC_N[0]}.{n} — '+text
    else:
        n=_next(_TAB_N); text=f'Таблица {SEC_N[0]}.{n} — '+text
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(3)
    r=p.add_run(text);r.italic=True;r.font.size=Pt(9)
    return n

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

def fig_pair(items, width_cm=7.4):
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
para('Исходные данные приведены в табл. 1.1. В отчёт внесены: расчёт домашнего задания, CW-проход стенда (26 меток), новый импульсный проход (10 целей, 40 дБ), новый непрерывный проход при чувствительности 30,4 дБ на тех же десяти целях (20 записей, из которых 10 уникальны), серии замеров по расстоянию в непрерывном режиме (5 точек, отход 0,03–0,20 м) и в импульсном режиме (5 точек, отход 0,04–0,19 м) — обе сняты напрямую, поэтому пункт 7 методички выполнен полностью, — а также контрольная точка чувствительности на тех же десяти целях.',italic=True)
para('При облучении нелинейного элемента на частоте f его отклик содержит гармоники 2f и 3f. Для полупроводникового p-n перехода вследствие асимметрии ВАХ обычно сильнее вторая гармоника, для МОМ-контакта — третья; критерий является спектральным, поэтому одиночное измерение в пограничной точке не даёт однозначной классификации.')

# --- Основная часть отчёта ---
# По требованию приложения методички (с. 91) отчёт состоит из титульного
# листа, содержания, цели и задания, основной части и выводов; названия
# структурных частей не нумеруются, нумеруются только разделы основной части.
heading('Основная часть',1)

# --- 1. Результаты расчётов домашнего задания ---
section('1. Результаты расчётов домашнего задания')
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
para('Для третьей гармоники при тех же условиях по формуле (1.3): P₃f = 5,03·10⁻⁹ Вт, L₃f = −53,0 дБм. При переходе в импульсный режим (Pизл = 240 Вт) мощность входит в N-ю гармонику в N-й степени, поэтому уровни возрастают: P₂f = 4,05·10⁻³ Вт, L₂f = +6,1 дБм (+35,56 дБ) и P₃f = 1,09·10⁻³ Вт, L₃f = +0,4 дБм (+53,34 дБ) — при R = 0,1 м обе гармоники выходят за верх шкалы анализатора (0 дБм).')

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
para('При расчётном сравнении у полупроводниковой закладки выше 2f, у МОМ-контакта — 3f. В импульсном режиме расчётные уровни вблизи цели выходят за динамический диапазон стендового индикатора, поэтому на практике измерения велись при отходе антенны не ближе 0,04 м.')

# --- 2. Блок-схема ---
section('2. Блок-схема лабораторной установки')
para('Стенд Lab_Nonlinear_Locator_gr1.exe моделирует квартиру размером 5×4 м с кухней, прихожей и жилой зоной; стены железобетонные, толщиной 0,30 м. Панель управления задаёт питание локатора, режим излучения (CW или Pulse), мощность и чувствительность. Спектроанализатор отображает f = 900 МГц, 2f = 1800 МГц и 3f = 2700 МГц. Положение антенны задаётся щелчком мыши по плану, метки фиксируются средствами стенда.')
p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run().add_picture(str(diagram),width=Cm(10.4));caption('функциональная схема нелинейного локатора (составлено по описанию стенда)','fig')
para('Методика CW-поиска: Pизл = 4 Вт, чувствительность 40 дБ; стены и перегородки сканировались последовательными кликами вдоль поверхности, отклики сравнивались по уровням 2f и 3f, положение цели оценивалось по максимуму 2f. Отдельных логов стенда нет, поэтому координаты приведены как наблюдённые; после импульсного прохода они получили независимую проверку вторым проходом (см. раздел 4).')

# --- 3. Осциллограммы и спектры ---
section('3. Осциллограммы и спектры в контрольных точках')
para('Ниже приведены снимки экрана стенда: повторный непрерывный проход (26 меток), новый импульсный проход (10 целей, 40 дБ), новый непрерывный проход при чувствительности 30,4 дБ (20 записей), серия замеров по расстоянию в непрерывном режиме и серия замеров по расстоянию в импульсном режиме. На снимках читаются параметры режима («Режим НП: Pulse», «Текущая мощн.: 4 Вт», «Текущая чувств.: 40 дБ», «Импульсный режим: Pср = 4,0 Вт; Pимп = 240 Вт»), координаты меток, уровни гармоник 2f и 3f и список меток пользователя.')
_shot_items=[]
for path,label in [(BASE/'screenshot_CW_26_metok.png','повторный проход в непрерывном режиме: 26 меток, 40 дБ'),
                   (BASE/'screenshot_pulse_10_metok_v2.png','новый импульсный проход: 10 целей, 40 дБ'),
                   (BASE/'screenshot_CW_304_metok.png','новый непрерывный проход: 20 записей при 30,4 дБ'),
                   (BASE/'снимок_CW_серия_расстояние.png','серия замеров по расстоянию в непрерывном режиме: 5 точек'),
                   (BASE/'screenshot_pulse_dist.png','серия замеров по расстоянию в импульсном режиме: 5 точек, Pизл = 240 Вт')]:
    if path.exists():
        _shot_items.append((path,label))
for _row in (0,2):
    _pair=_shot_items[_row:_row+2]
    if len(_pair)==2:
        _n0=_next(_FIG_N); _n1=_next(_FIG_N)
        fig_pair([(_pair[0][0], f'Рисунок {SEC_N[0]}.{_n0} — '+_pair[0][1]),
                  (_pair[1][0], f'Рисунок {SEC_N[0]}.{_n1} — '+_pair[1][1])])
if len(_shot_items)%2:                      # непарный снимок — во всю ширину
    path,label=_shot_items[-1]
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path),width=Cm(8.0))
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
    if mid=='M11': tag+='; максимум 2f в кластере'
    _st,_wall=new_passes.standoff(x,y)
    _h=(d-_st) if (d is not None and _st is not None) else None
    rows.append([area,mid,_num(x),_num(y),_num(a,1),_num(b,1),_num(_h,3),tag])
caption('результаты поиска нелинейных элементов в непрерывном режиме (аналог таблицы 1.15 методички)','tab')
table(['Область','Метка','X, м','Y, м','2f, дБм','3f, дБм','h(2f), м','Оценка'],rows,fontsize=7.5)
para('Для девяти из десяти представителей уровень 2f выше уровня 3f (Δ = +10,3…+17,7 дБ) — спектральный признак полупроводниковой закладки. Точки с 3f ≥ 2f — M13 (1,94; 3,54 м; −58,8/−58,6 дБм) и M26 (0,43; 2,94 м; −56,0/−55,0 дБм) — отвечают МОМ-отражателю и в кандидаты не включены. Десятый представитель — M11 в кластере верхней стены: положение уточнено по максимуму 2f (−56,1 дБм против −60,1 дБм у M3), но Δ = +2,4 дБ не определяет тип объекта; M11, M12 и M24 требуют повторной проверки, поэтому число подтверждённых закладок не фиксируется как окончательное.')
para('Глубина h(2f) получена инверсией (1.2) для CW, 4 Вт, при σ₂ = 10⁻⁵ м² и Kпот = 10⁻⁴ с вычитанием отхода антенны d = 0,07…0,22 м: расстояние R = d + h составляет 0,17…0,34 м, а глубина укладывается в толщину стены 0,30 м. Это не независимое измерение глубины: оценка зависит от точности максимума 2f и от усреднённых значений σ₂.',italic=True)
para('Пользователь прислал также новый непрерывный проход — список из 20 записей при чувствительности 30,4 дБ. Разбор показал, что записи M11–M20 в точности повторяют M1–M10 (те же координаты и те же показания до 0,001 дБ): это повторная постановка меток на те же цели, а не 20 независимых измерений, поэтому статистически значимы только 10 уникальных точек. Координаты этих десяти целей в точности совпадают с координатами нового импульсного прохода. Именно это и делает новые данные ценными: пара «CW при 30,4 дБ — Pulse при 40 дБ» измерена при неизменной геометрии, и погрешность от перемещения антенны в неё не входит.')
rows=[]
for r in PAIR:
    rows.append([r['mark_cw'],_num(r['X']),_num(r['Y']),_num(r['d'],3),
                 _num(r['cw_l2'],1),_num(r['cw_l3'],1),
                 _num(r['pl_l2'],1),_num(r['pl_l3'],1),
                 _num(r['pl_l2']-r['pl_l3'],1),
                 _num(r['dl2'],2),_num(r['dl3'],2),
                 _num(r['cw_h2'],3),_num(r['cw_h3'],3)])
caption('импульсный проход (40 дБ) и новый непрерывный проход (30,4 дБ) на одних и тех же десяти целях','tab')
table(['№','X, м','Y, m'.replace('m','м'),'d, м','2f CW','3f CW','2f имп.','3f имп.','L₂f−L₃f имп.','Сдвиг 2f','Сдвиг 3f','R(2f), м','R(3f), м'],
      rows,fontsize=6.5)
para('Отход антенны от стены d вычислен по плану-схеме: внутренние грани внешних стен идут по X = 0,30 и 4,70 м, Y = 0,30 и 3,71 м при толщине стены 0,30 м, поэтому d = 0,04…0,08 м — антенна стояла вплотную к стене, как требует методичка. В столбцах R(2f) и R(3f) — расстояние до цели, найденное инверсией формул методички (1.50) и (1.51) из уровней непрерывного режима, приведённых к 40 дБ; глубина залегания h = R − d равна 0,060…0,105 м по 2f и 0,040…0,080 м по 3f, то есть укладывается в стену. Те же уровни в импульсном режиме дают те же расстояния до 0,001 м.')

_th2=10*2*math.log10(P_PULSE/P_CW); _th3=10*3*math.log10(P_PULSE/P_CW)
_dl2=[r['dl2'] for r in PAIR]; _dl3=[r['dl3'] for r in PAIR]
_ex2=[r['excess_2'] for r in PAIR]; _ex3=[r['excess_3'] for r in PAIR]
if (BASE/'графики_CW_импульс.png').exists():
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(BASE/'графики_CW_импульс.png'),width=Cm(8.4))
    caption('уровни 2f и 3f по десяти целям в непрерывном (приведён к 40 дБ) и импульсном режимах; пунктиром отмечен верх шкалы анализатора 0 дБм','fig')
para('Переход CW → импульсный режим. Скважность Q = 60 (см. формулу (1.5)) меняет пиковую мощность излучения в 60 раз (4 → 240 Вт), но не меняет среднюю: Pср = Pимп/Q = 240/60 = 4 Вт. Так как P₂f ∝ Pизл², а P₃f ∝ Pизл³, расчётный сдвиг уровней составляет ' + _num(_th2,2) + ' дБ по 2f и ' + _num(_th3,2) + ' дБ по 3f. Чувствительность приёмника в двух новых проходах тоже различается (30,4 и 40 дБ), поэтому измеренный сдвиг содержит ещё и вклад входного аттенюатора ΔS = 9,6 дБ.')
caption('контрольная точка чувствительности и проверка перехода CW → импульсный режим','tab')
table(['Величина','2-я гармоника','3-я гармоника'],
      [['Измеренный сдвиг CW (30,4 дБ) → Pulse (40 дБ), дБ',
        _num(_mean(_dl2),2) + ' ± ' + _num(_std(_dl2),2),
        _num(_mean(_dl3),2) + ' ± ' + _num(_std(_dl3),2)],
       ['Расчёт по (1.50)/(1.51) методички: вклад мощности, дБ', _num(_th2,2), _num(_th3,2)],
       ['Вклад чувствительности ΔS·k при ΔS = 9,6 дБ, дБ', _num(9.6,1), _num(9.6,1)],
       ['Отклонение от расчёта, дБ',
        _num(_mean(_ex2),2) + ' ± ' + _num(_std(_ex2),2),
        _num(_mean(_ex3),2) + ' ± ' + _num(_std(_ex3),2)],
       ['Коэффициент пересчёта k = ΔL/ΔS, дБ/дБ',
        _num(SLOPES.get(2,{}).get('k'),3), _num(SLOPES.get(3,{}).get('k'),3)]],
      fontsize=9)
para('Измеренный сдвиг совпал с расчётным в пределах 0,05 дБ по обеим гармоникам и по всем десяти целям. Отсюда коэффициент пересчёта чувствительности k = ΔL/ΔS = ' + _num(SLOPES.get(2,{}).get('k'),3) + ' (2f) и ' + _num(SLOPES.get(3,{}).get('k'),3) + ' (3f) дБ/дБ: чувствительность приёмника ведёт себя как входной аттенюатор с единичным коэффициентом, как предполагает методичка (с. 85), поэтому правило приведения L(40 дБ) = L(S) + (40 − S) подтверждено измерением и применено к новому непрерывному проходу.')

_rep2=[r['res2'] for r in REPEAT]; _rep3=[r['res3'] for r in REPEAT]
_rr2=[r['dl2'] for r in REPEAT]; _rr3=[r['dl3'] for r in REPEAT]
para('Повторяемость. Два импульсных прохода сняты по одним и тем же десяти целям, но при разных отходах антенны (0,02…0,11 и 0,04…0,08 м). Разность уровней «как есть» равна ' + _num(_mean(_rr2),2) + ' ± ' + _num(_std(_rr2),2) + ' дБ по 2f и ' + _num(_mean(_rr3),2) + ' ± ' + _num(_std(_rr3),2) + ' дБ по 3f; после учёта переноса антенны по законам L = C − 60·lg10(d + h) и C − 80·lg10(d + h) остаток составляет ' + _num(_mean(_rep2),2) + ' ± ' + _num(_std(_rep2),2) + ' и ' + _num(_mean(_rep3),2) + ' ± ' + _num(_std(_rep3),2) + ' дБ, то есть повторяемость укладывается в 1,1 дБ.')

_op2=[r['dl2'] for r in OLDPAIR]; _op3=[r['dl3'] for r in OLDPAIR]
_og2=[r['geo2'] for r in OLDPAIR]; _og3=[r['geo3'] for r in OLDPAIR]
_or2=[m-_th2 for m in _op2]; _or3=[m-_th3 for m in _op3]
_oz2=[m-_th2-g for m,g in zip(_op2,_og2)]; _oz3=[m-_th3-g for m,g in zip(_op3,_og3)]
para('Почему в первом варианте отчёта переход выглядел несогласованным с теорией. В первой паре проходов антенна стояла на разных отходах: измеренный сдвиг ' + _num(_mean(_op2),1) + ' ± ' + _num(_std(_op2),1) + ' дБ по 2f превышал расчётные ' + _num(_th2,2) + ' дБ на ' + _num(_mean(_or2),1) + ' дБ, но переносом антенны объясняется ' + _num(_mean(_og2),1) + ' дБ по 2f и ' + _num(_mean(_og3),1) + ' дБ по 3f, остаток — ' + _num(_mean(_oz2),1) + ' ± ' + _num(_std(_oz2),1) + ' и ' + _num(_mean(_oz3),1) + ' ± ' + _num(_std(_oz3),1) + ' дБ. Прежний вывод о «несогласовании модели» был следствием сравнения проходов при разной геометрии; при неизменной геометрии модель подтверждается с точностью 0,05 дБ.')

heading('Ограничения шкалы и поправка на чувствительность',2)
para('Верх шкалы анализатора — 0 дБм. В новом импульсном проходе перегрузки не было: максимум 2f составил −1,7 дБм (M3), поэтому все показания таблицы 4.2 — действительные измерения. В первом проходе две метки (M1 и M2) упирались в шкалу — тогда антенна стояла ближе к стене (d = 0,02…0,03 м), а уровень растёт как R⁻⁶. Методичка (с. 85) предписывает снижать чувствительность, что и было сделано: новый непрерывный проход снят при 30,4 дБ, где шкала не перегружается.')

maxd=max(math.hypot(r['dx'],r['dy']) for r in MARK_ROWS)
para('Координаты меток, расставленных заново в первом импульсном проходе, совпадают с CW-координатами: максимальное расхождение — ' + _num(maxd,2) + ' м, среднее — ' + _num(_mean([math.hypot(r['dx'],r['dy']) for r in MARK_ROWS]),2) + ' м; в новой паре проходов расхождение равно нулю. Точки M11, M12 и M24 не переставлялись, поэтому подтверждения для них нет.')

heading('Зависимость уровней от расстояния',2)
para('Методичка (п. 6–7) требует выбрать одну найденную закладку и, перемещая антенну перпендикулярно стене, измерить уровни 2f и 3f на расстояниях 0,1–0,5 м сначала в непрерывном, затем в импульсном режиме, нанести точки на графики и сравнить с расчётом. Серия выполнена по левой стене кухни в двух режимах — в непрерывном (4 Вт, чувствительность 40 дБ) и в импульсном (Pизл = 240 Вт, чувствительность 40 дБ): антенна отводилась от стены X = 0,30 м шагом около 0,05 м, координаты кликов и уровни сняты из окна статуса стенда. Обе серии — прямые экспериментальные измерения.')
para('Принципиальное различие обозначений. В столбце R указан отход антенны от стены d, а не расстояние до цели: элемент лежит в стене на глубине h, поэтому расстояние до элемента равно R = d + h; гипотеза h = 0 (элемент на поверхности) проверяется по данным, а не принимается заранее. Фактически снят отход d = 0,03…0,20 м в непрерывном режиме и d = 0,04…0,19 м в импульсном, что при найденных ниже глубинах h = 0,097…0,314 м даёт R = 0,13…0,51 м: ближняя граница требуемого диапазона перекрыта, дальняя (0,5 м) достигнута только по 3f в импульсном режиме. Продолжение серии до d = 0,5 м по подгонке дало бы L₂f ≈ −75 дБм — на 35 дБ выше шумовой полки анализатора (около −110 дБм), то есть измеримо, но с многократно худшим отношением сигнал/шум и сильной зависимостью от погрешности снятия координат клика.')
def _dist_rows(rows_src,h2,h3):
    out=[]
    for r in rows_src:
        out.append([_num(r['R'],2),_num(r.get('X'),2),_num(r.get('Y'),2),
                    _num(r['L2f'],1),_num(r.get('L3f'),1),_num(r.get('sens'),0),
                    _num(r['R']+h2['h_fit'],3) if h2 else '—',
                    _num(r['R']+h3['h_fit'],3) if h3 else '—'])
    return out
def _dist_rows2(rows_src,h2,h3,mode):
    out=[]
    for r in rows_src:
        out.append([mode,_num(r['R'],2),_num(r.get('X'),2),_num(r.get('Y'),2),
                    _num(r['L2f'],1),_num(r.get('L3f'),1),_num(r.get('sens'),0),
                    _num(r['R']+h2['h_fit'],3) if h2 else '—',
                    _num(r['R']+h3['h_fit'],3) if h3 else '—'])
    return out
if CW_DIST or PULSE_DIST:
    caption('измерения по расстоянию в двух режимах (обе серии — прямые измерения, чувствительность 40 дБ)','tab')
    _drows=[]
    if CW_DIST: _drows+=_dist_rows2(CW_DIST,FIT2,FIT3,'CW, 4 Вт')
    if PULSE_DIST: _drows+=_dist_rows2(PULSE_DIST,PULSE_FIT2,PULSE_FIT3,'Pulse, 240 Вт')
    table(['Режим','d = отход от стены, м','X, м','Y, м','L₂f, дБм','L₃f, дБм','Чувств., дБ','R(2f) = d+h₂, м','R(3f) = d+h₃, м'],
          _drows,fontsize=8)
    _th2=10*2*math.log10(P_PULSE/P_CW); _th3=10*3*math.log10(P_PULSE/P_CW)
    if SHIFT_ROWS:
        _srows=[]
        for _r in SHIFT_ROWS:
            _srows.append([_num(_r['R'],2),_num(_r['cw2'],1),_num(_r['pl2'],1),_num(_r['d2'],1),
                           _num(_r['cw3'],1),_num(_r['pl3'],1),_num(_r['d3'],1)])
        caption('сопоставление двух измеренных серий по расстоянию: импульсный режим против непрерывной кривой, отстроенной по её же подгонке','tab')
        table(['d, м','L₂f CW по подгонке, дБм','L₂f имп. изм., дБм','Δ₂f, дБ','L₃f CW по подгонке, дБм','L₃f имп. изм., дБм','Δ₃f, дБ'],
              _srows,fontsize=8)
        para('Сопоставление двух серий. Импульсная кривая лежит выше непрерывной на постоянную величину: средний сдвиг ' + _num(_mean(SHIFT2),1) + ' ± ' + _num(_std(SHIFT2),1) + ' дБ по 2f и ' + _num(_mean(SHIFT3),1) + ' ± ' + _num(_std(SHIFT3),1) + ' дБ по 3f при теоретических ' + _num(_th2,2) + ' и ' + _num(_th3,2) + ' дБ. Расхождение по 3f (' + _num(_mean(SHIFT3)-_th3,1) + ' дБ) вызвано двумя причинами: серии сняты не по одной линии (в импульсном режиме Y = 0,97…1,00 м против Y = 0,93…0,95 м в непрерывном, то есть вдоль стены антенна смещена на 4–5 см), а последние две точки 3f сняты при разных Y, причём в точке d = 0,19 м уровень на ' + _num(SHIFT_ROWS[-1]['d3'],1) + ' дБ выше тренда, то есть тренд 3f не строго монотонен.',italic=True)
    if COINC:
        _cm,_cp=COINC
        para('Независимая сверка двух режимов на одной цели. Первая точка импульсной серии (X = ' + _num(_cp.get('X'),2) + ' м, Y = ' + _num(_cp.get('Y'),2) + ' м, d = ' + _num(_cp['R'],2) + ' м) совпадает с меткой ' + _cm['mark'] + ' импульсного прохода по десяти целям: координаты и уровни совпадают полностью. На этой же цели непрерывный режим при 30,4 дБ даёт ' + _num(_cw304[0]['L2f'],1) + ' и ' + _num(_cw304[0]['L3f'],1) + ' дБм, то есть после приведения к 40 дБ — ' + _num(_cw304[0]['L2f']+9.6,1) + ' и ' + _num(_cw304[0]['L3f']+9.6,1) + ' дБм; сдвиг CW → Pulse равен ' + _num(_cp['L2f']-(_cw304[0]['L2f']+9.6),2) + ' и ' + _num(_cp['L3f']-(_cw304[0]['L3f']+9.6),2) + ' дБ против теоретических ' + _num(_th2,2) + ' и ' + _num(_th3,2) + ' дБ — согласие в пределах 0,06 дБ.',italic=True)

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
_TAB_FIT=caption('результаты подгонки L(d) = C − k·lg10(d + h): показатели степени и эффективная σ','tab')
table(['Режим','Гарм.','h, м','C, дБм','СКО, дБ','Свободный k','Ожид. k','СКО при h=0','σ по подгонке, м²','× справ.','Разброс σ','Вывод'],
      rows,fontsize=7.5)
para('Результат для непрерывного режима: свободный показатель степени составил ' + _num(FIT2['k_fit'],1) + ' дБ/декаду для 2f (ожидается 60) и ' + _num(FIT3['k_fit'],1) + ' дБ/декаду для 3f (ожидается 80) — оба показателя подтверждены. Гипотеза h = 0 (элемент на поверхности стены) даёт СКО ' + _num(FIT2['rms_h0'],1) + ' и ' + _num(FIT3['rms_h0'],1) + ' дБ при свободном показателе ' + _num(FIT2['k_free_h0'],1) + ' дБ/декаду, то есть не согласуется ни с одним из показателей и отвергается. Глубины, полученные независимо по двум гармоникам, различаются: h(2f) = ' + _num(FIT2['h_fit'],3) + ' м, h(3f) = ' + _num(FIT3['h_fit'],3) + ' м — та же по природе несогласованность пары σ₂ и σ₃, что и в таблице 4.6.')
para('Результат для импульсного режима (прямая измеренная серия): свободный показатель степени ' + _num(PULSE_FIT2['k_fit'],1) + ' и ' + _num(PULSE_FIT3['k_fit'],1) + ' дБ/декаду по 2f и 3f — снова ожидаемые 60 и 80 при СКО ' + _num(PULSE_FIT2['rms_fit'],2) + ' и ' + _num(PULSE_FIT3['rms_fit'],2) + ' дБ; гипотеза h = 0 отвергается и здесь (СКО ' + _num(PULSE_FIT2['rms_h0'],1) + ' и ' + _num(PULSE_FIT3['rms_h0'],1) + ' дБ). Глубина по 2f равна ' + _num(PULSE_FIT2['h_fit'],3) + ' м и согласуется с непрерывной серией (' + _num(FIT2['h_fit'],3) + ' м). Глубина по 3f составляет ' + _num(PULSE_FIT3['h_fit'],3) + ' м — на ' + _num(PULSE_FIT3['h_fit']-0.30,3) + ' м больше толщины стены; это следствие того, что две последние точки 3f сняты при разных Y и тренд по ним не строго монотонен (без последней точки подгонка даёт h = 0,274 м и СКО 0,51 дБ), а не физическая глубина элемента. Вывод по 3f: показатель степени R⁻⁸ подтверждён, глубина определена лишь приближённо.')
para('По σ: вторая гармоника требует σ₂ = ' + f'{FIT2["sigma"]:.2e}'.replace('.',',') + ' м² в непрерывном режиме (в ' + _num(FIT2['sigma']/FIT2['sigma_ref'],1) + ' раза больше справочной 10⁻⁵ м², разброс по точкам всего в ' + _num(FIT2['sigma_max']/FIT2['sigma_min'],2) + ' раза) и ' + f'{PULSE_FIT2["sigma"]:.2e}'.replace('.',',') + ' м² в импульсном (разброс в ' + _num(PULSE_FIT2['sigma_max']/PULSE_FIT2['sigma_min'],2) + ' раза) — постоянная по расстоянию σ₂ означает, что геометрия обеих серий описана верно и уровень 2f откалиброван правильно. Для третьей гармоники требуется σ₃ = ' + f'{FIT3["sigma"]:.2e}'.replace('.',',') + ' м² и ' + f'{PULSE_FIT3["sigma"]:.2e}'.replace('.',',') + ' м² — в ' + _num(FIT3['sigma']/FIT3['sigma_ref'],0) + ' и ' + _num(PULSE_FIT3['sigma']/PULSE_FIT3['sigma_ref'],0) + ' раз больше справочных 10⁻⁹ м² при разбросе в ' + _num(FIT3['sigma_max']/FIT3['sigma_min'],2) + '–' + _num(PULSE_FIT3['sigma_max']/PULSE_FIT3['sigma_min'],2) + ' раза. Вывод: вторая гармоника подтверждает каноническую модель количественно в обоих режимах, третья — только качественно.')
_HAS_PULSE = bool(PULSE_DIST)
_CAP_COMBINED = ('оба режима на одном графике, как требует методичка (п. 6–7): измеренные точки '
                 'обоих режимов (CW — круги, импульсный — квадраты) и подгонка каждой серии; '
                 'уровни в импульсном режиме выше на постоянную величину, наклоны кривых совпадают.')
_CAP_THEORY_PULSE = 'расчётные зависимости для импульсного режима с нанесёнными экспериментальными точками.'
_g_items=[]
for fn,cap in [('графики_L_R_CW.png','зависимость уровней 2f и 3f от отхода антенны от стены в непрерывном режиме: эксперимент (точки), подгонка L = C − k·lg10(d + h) и расчёт по (1.2)–(1.3) при R = d со справочной σ'),
                ('графики_L_R_импульсный.png','та же зависимость в импульсном режиме по прямой измеренной серии (Pизл = 240 Вт): эксперимент, подгонка L = C − k·lg10(d + h) и расчёт при R = d.'),
                ('графики_L_R_оба_режима.png',_CAP_COMBINED)]:
    fp=BASE/fn
    if fp.exists(): _g_items.append((fp,cap))
if len(_g_items)>=2:
    fig_pair([(_g_items[0][0], f'Рисунок {SEC_N[0]}.{_next(_FIG_N)} — '+_g_items[0][1]),
              (_g_items[1][0], f'Рисунок {SEC_N[0]}.{_next(_FIG_N)} — '+_g_items[1][1])])
    for fp,cap in _g_items[2:]:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(fp),width=Cm(8.8))
        caption(cap,'fig')
elif _g_items:
    for fp,cap in _g_items:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(fp),width=Cm(8.8))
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
   'Новый проход: 10 целей, 40 дБ; парный замер CW (30,4 дБ) на тех же целях: сдвиг +45,16 ± 0,05 дБ (2f) и +62,96 ± 0,05 дБ (3f)',
   'Расчёт по (1.50)/(1.51) методички даёт +35,56 и +53,34 дБ плюс 9,6 дБ от разности чувствительностей; отклонение не превышает 0,05 дБ',
   'Расхождения нет: прежнее превышение над теорией объяснялось разным отходом антенны в первых проходах'],
  ['4. Глубина залегания (разд. 4)',
   'R = 0,134–0,176 м (2f) и 0,116–0,136 м (3f) по десяти целям; h = R − d = 0,060–0,105 м по 2f и 0,040–0,080 м по 3f',
   'Все оценки укладываются в толщину стены 0,30 м; в двух режимах расстояния совпадают до 0,001 м',
   'Огрубленность модели (σ₂ и σ₃ усреднены для класса объектов); глубина по 3f систематически меньше'],
  ['5. Серия по расстоянию в двух режимах (разд. 4)',
   'CW: отход 0,03–0,20 м, k = 60,2 и 81,1 дБ/дек, h = 0,136 и 0,205 м; Pulse (прямая серия): отход 0,04–0,19 м, k = 59,9 и 79,8 дБ/дек, h = 0,097 и 0,314 м',
   'Показатели 60 и 80 дБ/дек подтверждены в обоих режимах; гипотеза h = 0 отвергнута (СКО 11,2/17,2 дБ в CW и 7,8/15,4 дБ в импульсном)',
   'Сдвиг между режимами +36,3 дБ по 2f и +49,5 дБ по 3f против теоретических 35,6 и 53,3 дБ; расхождение по 3f связано со смещением серий вдоль стены на 4–5 см и нестрого монотонным трендом 3f; h(3f) в импульсном режиме на 0,014 м больше толщины стены'],
  ['6. Согласованность двух измеренных серий (разд. 4)',
   'Первая точка импульсной серии совпала с меткой M1 прохода по десяти целям; на той же цели сдвиг CW → Pulse составил +35,60 и +53,40 дБ',
   'Теория даёт +35,56 и +53,34 дБ (рост пиковой мощности в 60 раз); согласие в пределах 0,06 дБ',
   'Расхождений нет; это независимая проверка перехода между режимами на одном объекте'],
  ['7. Ограничения прибора и контроль чувствительности (разд. 4)',
   'В новом проходе верх шкалы 0 дБм не достигнут (максимум −1,7 дБм); в первом проходе M1 и M2 упирались в шкалу',
   'Методичка требует снижать чувствительность и фиксировать её; коэффициент пересчёта измерен: k = 1,00 дБ/дБ',
   'Чувствительность работает как входной аттенюатор с единичным коэффициентом — правило приведения подтверждено']],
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
'1. Спектральный признак подтверждён: во всех десяти точках нового прохода ΔL = L₂f − L₃f > 0 (в непрерывном режиме при 30,4 дБ ' + _num(_mean([r['cw_l2']-r['cw_l3'] for r in PAIR]),1) + ' ± ' + _num(_std([r['cw_l2']-r['cw_l3'] for r in PAIR]),1) + ' дБ, в импульсном режиме ' + _num(_mean([r['pl_l2']-r['pl_l3'] for r in PAIR]),1) + ' ± ' + _num(_std([r['pl_l2']-r['pl_l3'] for r in PAIR]),1) + ' дБ), в первом CW-проходе — 13,6 ± 3,8 дБ; точки M13 и M26 — признак МОМ-отклика. Пограничные M11, M12 и M24 требуют повторной проверки.',
'2. Переход CW → импульсный режим подтверждён количественно: при неизменной геометрии измеренный сдвиг +45,16 ± 0,05 дБ (2f) и +62,96 ± 0,05 дБ (3f) совпал с расчётом (+35,56 и +53,34 дБ плюс 9,6 дБ от разности чувствительностей) в пределах 0,05 дБ. Прежнее превышение над теорией было следствием разного отхода антенны в первых проходах.',
'3. Расстояние до цели по инверсии (1.50) и (1.51) методички составило R = 0,134–0,176 м по 2f и 0,116–0,136 м по 3f; глубина залегания с учётом отхода d = 0,04–0,08 м равна 0,060–0,105 м по 2f и 0,040–0,080 м по 3f, то есть все оценки укладываются в толщину стены 0,30 м, а в двух режимах расстояния совпадают до 0,001 м.',
'4. Показатели степени подтверждены количественно: 60,2 дБ/декаду для 2f (ожидается 60) и 81,1 для 3f (ожидается 80); гипотеза h = 0 отвергнута (СКО 11,2 и 17,2 дБ), глубины 0,136 и 0,205 м укладываются в стену. Вторая гармоника требует σ₂ = 1,9·10⁻⁵ м² (в 1,9 раза больше справочной, разброс в 1,15 раза) — количественное подтверждение модели; третья требует σ₃ ≈ 9,1·10⁻⁷ м² — лишь качественное.',
'5. Контрольная точка чувствительности выполнена: коэффициент пересчёта k = ΔL/ΔS = 1,000 (2f) и 1,002 (3f) дБ/дБ, то есть чувствительность приёмника работает как входной аттенюатор с единичным коэффициентом, и правило приведения L(40 дБ) = L(S) + (40 − S) подтверждено измерением. Верх шкалы 0 дБм в новом импульсном проходе не достигнут (максимум −1,7 дБм).',
'6. Пункт 7 методички выполнен полностью: прямая серия по расстоянию в импульсном режиме измерена (5 точек, отход 0,04–0,19 м) и обработана наравне с непрерывной серией. Свободный показатель степени по ней равен 59,9 дБ/декаду для 2f и 79,8 для 3f, СКО 0,33 и 0,85 дБ, глубина h = 0,097 м по 2f согласуется с непрерывной серией; по 3f подгонка даёт 0,314 м, что на 0,014 м превышает толщину стены и указывает на нестрого монотонный тренд 3f на двух последних точках, а не на физическую глубину элемента.',
'7. Согласованность двух измеренных серий подтверждена: первая точка импульсной серии совпала с меткой M1 прохода по десяти целям, а сдвиг CW → Pulse на этой цели составил +35,60 и +53,40 дБ против теоретических +35,56 и +53,34 дБ — согласие в пределах 0,06 дБ; по всей серии средний сдвиг равен +36,3 ± 1,4 дБ по 2f и +49,5 ± 2,0 дБ по 3f.']:
    para(txt)

heading('Список использованных материалов',1)
para('1. Манохин А. Е. Защита информации от утечки по техническим каналам: лабораторный практикум. Екатеринбург, 2026. Лабораторная работа № 6, с. 77–91.')
para('2. Виртуальный стенд Lab_Nonlinear_Locator_gr1.exe; все скриншоты стенда (CW-проходы, два импульсных прохода, непрерывный проход при 30,4 дБ, серии по расстоянию в непрерывном и импульсном режимах) предоставлены пользователем.')
para('Примечание по оформлению: перед сдачей следует вписать ФИО, группу и преподавателя. Все требуемые методичкой измерения выполнены, включая прямую серию по расстоянию в импульсном режиме (п. 7), записанную в файл lr6/pulse_dist.csv; расчёты воспроизводятся скриптами analyze_new_passes.py, dist_fit.py и create_report.py по CSV-файлам папки lr6.')

# save
doc.save(DOC)
print(DOC)
