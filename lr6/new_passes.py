#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — разбор новых проходов стенда (2026-12-05).

Что прислал пользователь:
  * импульсный проход: 10 меток, Pср = 4 Вт, Pимп = 240 Вт, чувствительность 40 дБ
    (lr6/pulse_marks.csv);
  * непрерывный проход: список из 20 записей при чувствительности 30,4 дБ
    (lr6/cw_marks_304.csv), из которых 10 уникальны, а M11–M20 повторяют
    M1–M10 в другом порядке (lr6/cw_marks_304_unique.csv).

Ключевой факт, который делает эти данные ценными: у двух новых проходов
СОВПАДАЮТ координаты всех десяти целей. Поэтому измеренный сдвиг уровня
между режимами не искажён перемещением антенны, и из него можно отдельно
выделить вклад чувствительности приёмника.

Геометрия плана (определена по снимкам стенда):
  внутренние грани внешних стен — X = 0,30 и 4,70 м, Y = 0,30 и 3,71 м,
  толщина стены 0,30 м. Отход антенны от стены d = min расстояний до граней;
  расстояние до цели R = d + h, где h — глубина залегания (из подгонки серии
  по расстоянию: h(2f) = 0,136 м, h(3f) = 0,205 м).

Модуль используется и скриптом analyze_new_passes.py, и генератором отчёта
create_report.py — это единый источник расчётов.
"""

import math
import os

from lr6_model import P_CW, P_PULSE, mode_shift_db, depth_from_2f, depth_from_3f

# --- геометрия плана --------------------------------------------------------
FACE_LEFT = 0.30      # внутренняя грань левой стены, м
FACE_RIGHT = 4.70     # внутренняя грань правой стены, м
FACE_BOTTOM = 0.30    # внутренняя грань нижней стены, м
FACE_TOP = 3.71       # внутренняя грань верхней стены, м

K_EXPECTED = {2: 60.0, 3: 80.0}   # дБ/декаду: 10·(2N+2)


def standoff(x, y):
    """Отход антенны от ближайшей внешней стены, м, и название стены."""
    if x is None or y is None:
        return None, None
    cand = [(x - FACE_LEFT, 'левая стена'),
            (FACE_RIGHT - x, 'правая стена'),
            (y - FACE_BOTTOM, 'нижняя стена'),
            (FACE_TOP - y, 'верхняя стена')]
    d, name = min(cand, key=lambda t: t[0])
    return max(d, 0.0), name


def read_marks(path):
    """Читает CSV меток: mark;X;Y;L2f;L3f;sens (разделитель «;»)."""
    rows = []
    if not os.path.exists(path):
        return rows
    import csv
    with open(path, encoding='utf-8-sig', newline='') as fh:
        for raw in csv.DictReader(fh, delimiter=';'):
            row = {}
            for key, val in raw.items():
                if key is None:
                    continue
                key = key.strip()
                val = (val or '').strip()
                if val == '':
                    row[key] = None
                    continue
                try:
                    row[key] = float(val)
                except ValueError:
                    row[key] = val
            if row.get('mark'):
                rows.append(row)
    return rows


def duplicates(rows, tol=1e-6):
    """Группирует записи по координатам: возвращает список уникальных
    записей и список (дубль, оригинал) для повторяющихся меток."""
    unique = []
    dups = []
    for r in rows:
        hit = None
        for i, u in enumerate(unique):
            if (abs(u['X'] - r['X']) <= tol and abs(u['Y'] - r['Y']) <= tol
                    and abs(u['L2f'] - r['L2f']) <= tol):
                hit = i
                break
        if hit is None:
            unique.append(r)
        else:
            dups.append((r, unique[hit]))
    return unique, dups


def match_by_xy(rows_a, rows_b, tol=0.15):
    """Сопоставляет два набора меток по координатам.

    Нумерация меток в разных проходах не сохраняется (стенд нумерует метки
    по порядку постановки), поэтому метки сопоставляются по координатам:
    для каждой записи rows_a ищется ближайшая запись rows_b.
    """
    out = []
    for a in rows_a:
        best = None
        for b in rows_b:
            dist = math.hypot(a['X'] - b['X'], a['Y'] - b['Y'])
            if best is None or dist < best[0]:
                best = (dist, b)
        if best and best[0] <= tol:
            out.append((a, best[1], best[0]))
    return out


def geo_shift_db(d_old, d_new, harmonic, h):
    """Сдвиг уровня из-за переноса антенны на другой отход, дБ.

    L_Nf = C − 10·(2N+2)·lg10(d + h); при постоянной h разность уровней
    равна −10·(2N+2)·lg10((d_new + h)/(d_old + h)).
    """
    if None in (d_old, d_new, h):
        return None
    return -K_EXPECTED[harmonic] * math.log10((d_new + h) / (d_old + h))


def pair_passes(cw_rows, pulse_rows, h2, h3, slope=1.0):
    """Парный разбор двух проходов с совпадающими координатами.

    cw_rows   — метки в непрерывном режиме при одной чувствительности;
    pulse_rows — метки в импульсном режиме при другой чувствительности.

    Для каждой цели считается измеренный сдвиг уровня, расчётный сдвиг по
    (1.50)–(1.51) с учётом мощности и разности чувствительностей, а также
    «избыток» — то, что остаётся сверх расчёта и приходится на собственно
    чувствительность приёмника.
    """
    out = []
    for c, p, dist in match_by_xy(cw_rows, pulse_rows):
        d, wall = standoff(c['X'], c['Y'])
        sens_cw = c.get('sens')
        sens_pl = p.get('sens')
        dsens = (sens_pl - sens_cw) if None not in (sens_cw, sens_pl) else None
        row = {
            'mark_cw': c['mark'], 'mark_pl': p['mark'],
            'X': c['X'], 'Y': c['Y'], 'd': d, 'wall': wall, 'match': dist,
            'sens_cw': sens_cw, 'sens_pl': sens_pl, 'dsens': dsens,
            'cw_l2': c['L2f'], 'cw_l3': c['L3f'],
            'pl_l2': p['L2f'], 'pl_l3': p['L3f'],
        }
        for harmonic, key in ((2, 'L2f'), (3, 'L3f')):
            meas = p[key] - c[key]
            theory = mode_shift_db(P_CW, P_PULSE, harmonic)
            sens_part = (dsens if dsens is not None else 0.0)
            row['dl2' if harmonic == 2 else 'dl3'] = meas
            row[f'model_{harmonic}'] = theory + sens_part
            row[f'excess_{harmonic}'] = meas - (theory + sens_part)
        # приведённые к 40 дБ уровни (коэффициент пересчёта k)
        row['cw_l2_40'] = c['L2f'] + (40.0 - sens_cw) * slope
        row['cw_l3_40'] = c['L3f'] + (40.0 - sens_cw) * slope
        # глубины по 2f и 3f в обоих режимах
        row['cw_h2'] = depth_from_2f(row['cw_l2_40'], P_CW)
        row['cw_h3'] = depth_from_3f(row['cw_l3_40'], P_CW)
        row['pl_h2'] = depth_from_2f(p['L2f'], P_PULSE)
        row['pl_h3'] = depth_from_3f(p['L3f'], P_PULSE)
        out.append(row)
    return out


def sens_slope_from_pair(pair_rows):
    """Коэффициент пересчёта k = ΔL/ΔS, дБ показания на 1 дБ чувствительности.

    Измеренный сдвиг между режимами складывается из двух составляющих:
    расчётного по (1.50)–(1.51) вклада мощности и вклада чувствительности
    ΔS·k. Поэтому k = (ΔL_изм − ΔL_теор)/ΔS, где ΔL_теор = 10·N·lg(Pимп/Pср).
    Поле excess_N = ΔL_изм − (ΔL_теор + ΔS) показывает отклонение от модели
    «чувствительность = входной аттенюатор с коэффициентом 1».
    """
    out = {}
    for harmonic in (2, 3):
        meas = [r['dl2'] if harmonic == 2 else r['dl3'] for r in pair_rows]
        ds = [r['dsens'] for r in pair_rows if r.get('dsens')]
        if not meas or not ds or not sum(ds):
            continue
        theory = mode_shift_db(P_CW, P_PULSE, harmonic)
        dsens = sum(ds) / len(ds)
        mean_meas = _mean(meas)
        out[harmonic] = {
            'k': (mean_meas - theory) / dsens,
            'measured': mean_meas,
            'measured_std': _std(meas),
            'theory_power': theory,
            'dsens': dsens,
            'excess_mean': _mean([r[f'excess_{harmonic}'] for r in pair_rows]),
            'excess_std': _std([r[f'excess_{harmonic}'] for r in pair_rows]),
        }
    return out


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _std(vals):
    vals = [v for v in vals if v is not None]
    if len(vals) < 2:
        return None
    m = sum(vals) / len(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))


def repeatability(rows_a, rows_b, h2, h3, tol=0.15):
    """Сопоставление двух проходов одного режима по координатам.

    Возвращает для каждой цели разность уровней и расчётную разность,
    обусловленную переносом антенны (та же цель, другой отход от стены).
    """
    out = []
    for a, b, dist in match_by_xy(rows_a, rows_b, tol):
        d_a, _ = standoff(a['X'], a['Y'])
        d_b, _ = standoff(b['X'], b['Y'])
        row = {
            'mark_a': a['mark'], 'mark_b': b['mark'],
            'X': a['X'], 'Y': a['Y'], 'd_a': d_a, 'd_b': d_b, 'match': dist,
            'dl2': b['L2f'] - a['L2f'], 'dl3': b['L3f'] - a['L3f'],
        }
        row['geo2'] = geo_shift_db(d_a, d_b, 2, h2)
        row['geo3'] = geo_shift_db(d_a, d_b, 3, h3)
        row['res2'] = row['dl2'] - row['geo2'] if row['geo2'] is not None else None
        row['res3'] = row['dl3'] - row['geo3'] if row['geo3'] is not None else None
        out.append(row)
    return out


def predict_pulse_dist(dist_rows, fit2, fit3):
    """Расчётные уровни импульсного режима на точках измеренной CW-серии.

    Прямая серия в импульсном режиме не измерена, поэтому она получается
    переносом измеренной CW-кривой: уровень в импульсе отличается от CW
    на расчётную величину 10·N·lg(Pимп/Pср) при той же геометрии.
    """
    out = []
    if not dist_rows:
        return out
    for r in dist_rows:
        d = r['R']
        row = {'R': d, 'X': r.get('X'), 'Y': r.get('Y')}
        for harmonic, fit, key in ((2, fit2, 'L2f'), (3, fit3, 'L3f')):
            if not fit:
                row[key] = None
                row[key + '_shift'] = None
                continue
            base = fit['C_fit'] - fit['k_expected'] * math.log10(d + fit['h_fit'])
            shift = mode_shift_db(P_CW, P_PULSE, harmonic)
            row[key] = base + shift
            row[key + '_shift'] = shift
        out.append(row)
    return out
