#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — разбор новых проходов стенда (Pulse 40 дБ и CW 30,4 дБ).

Запуск:  python3 analyze_new_passes.py [папка]

Печатает:
  1) структуру списка меток нового CW-прохода (20 записей → 10 уникальных);
  2) парное сравнение CW (30,4 дБ) и Pulse (40 дБ) на одних и тех же целях;
  3) оценку коэффициента пересчёта чувствительности k = ΔL/ΔS;
  4) повторяемость двух импульсных проходов;
  5) расчётные уровни импульсного режима на точках измеренной CW-серии.

Пишет: lr6/pair_modes.csv — сводная таблица парных измерений.
"""

import csv
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import new_passes as np_
from lr6_model import mode_shift_db, P_CW, P_PULSE


def _n(value, digits=2):
    return '—' if value is None else f'{value:.{digits}f}'.replace('.', ',')


def read_fit_h(path):
    """Читает подгонку серии по расстоянию: h(2f) и h(3f), м."""
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding='utf-8-sig', newline='') as fh:
        for raw in csv.DictReader(fh, delimiter=';'):
            try:
                out[int(raw['harmonic'])] = float(raw['h_fit'])
            except (KeyError, TypeError, ValueError):
                continue
    return out


def main(folder=BASE):
    h = read_fit_h(os.path.join(folder, 'dist_fit.csv'))
    h2 = h.get(2, 0.136)
    h3 = h.get(3, 0.205)

    cw304_all = np_.read_marks(os.path.join(folder, 'cw_marks_304.csv'))
    cw304, dups = np_.duplicates(cw304_all)
    pulse2 = np_.read_marks(os.path.join(folder, 'pulse_marks.csv'))
    pulse1 = np_.read_marks(os.path.join(folder, 'pulse_marks_pass1.csv'))
    cw40 = np_.read_marks(os.path.join(folder, 'cw_marks.csv'))

    print('=' * 100)
    print('1) СТРУКТУРА НОВОГО CW-ПРОХОДА (чувствительность 30,4 дБ)')
    print('=' * 100)
    print(f'записей в списке стенда: {len(cw304_all)}; уникальных целей: {len(cw304)}; '
          f'повторов: {len(dups)}')
    for dup, orig in dups:
        print(f'   {dup["mark"]:>4} = {orig["mark"]:>4}  '
              f'({_n(dup["X"], 2)}; {_n(dup["Y"], 2)}) — повтор той же цели, '
              f'показания совпадают до {_n(abs(dup["L2f"] - orig["L2f"]), 3)} дБ')
    print('   вывод: список из 20 записей описывает 10 целей, а не 20 измерений;'
          ' статистически значимы только 10 точек')

    print()
    print('=' * 100)
    print('2) ПАРНОЕ СРАВНЕНИЕ: CW (30,4 дБ) и Pulse (40 дБ) на одних и тех же целях')
    print('=' * 100)
    pair = np_.pair_passes(cw304, pulse2, h2, h3)
    print(f'{"метка":<12}{"d, м":>7}{"стена":>14}{"2f CW":>9}{"2f имп.":>10}'
          f'{"Δ2f":>8}{"3f CW":>9}{"3f имп.":>10}{"Δ3f":>8}{"расч. 2f":>10}{"расч. 3f":>10}')
    for r in pair:
        print(f'{r["mark_cw"] + "/" + r["mark_pl"]:<12}{_n(r["d"], 3):>7}{r["wall"]:>14}'
              f'{_n(r["cw_l2"], 1):>9}{_n(r["pl_l2"], 1):>10}{_n(r["dl2"], 2):>8}'
              f'{_n(r["cw_l3"], 1):>9}{_n(r["pl_l3"], 1):>10}{_n(r["dl3"], 2):>8}'
              f'{_n(r["model_2"], 2):>10}{_n(r["model_3"], 2):>10}')
    for harmonic, name in ((2, '2f'), (3, '3f')):
        meas = [r['d' + ('l2' if harmonic == 2 else 'l3')] for r in pair]
        mod = [r[f'model_{harmonic}'] for r in pair]
        exc = [r[f'excess_{harmonic}'] for r in pair]
        print(f'   {name}: измерено {np_._mean(meas):.2f} ± {np_._std(meas):.2f} дБ; '
              f'расчёт (мощность + чувствительность) {np_._mean(mod):.2f} дБ; '
              f'избыток {np_._mean(exc):.2f} ± {np_._std(exc):.2f} дБ')

    print()
    print('=' * 100)
    print('3) КОЭФФИЦИЕНТ ПЕРЕСЧЁТА ЧУВСТВИТЕЛЬНОСТИ k = ΔL/ΔS')
    print('=' * 100)
    slopes = np_.sens_slope_from_pair(pair)
    for harmonic in (2, 3):
        s = slopes.get(harmonic)
        if not s:
            continue
        print(f'   {harmonic}f: ΔS = {_n(s["dsens"], 1)} дБ; измерено '
              f'{_n(s["measured"], 2)} ± {_n(s["measured_std"], 2)} дБ; '
              f'вклад мощности {s["theory_power"]:.2f} дБ → k = {_n(s["k"], 3)} дБ/дБ; '
              f'отклонение от модели «аттенюатор с k = 1»: '
              f'{_n(s["excess_mean"], 2)} ± {_n(s["excess_std"], 2)} дБ')
    print(f'   расчётный сдвиг только от мощности: {mode_shift_db(P_CW, P_PULSE, 2):.2f} дБ (2f), '
          f'{mode_shift_db(P_CW, P_PULSE, 3):.2f} дБ (3f)')

    print()
    print('=' * 100)
    print('4) ПОВТОРЯЕМОСТЬ ДВУХ ИМПУЛЬСНЫХ ПРОХОДОВ (40 дБ, одни и те же цели)')
    print('=' * 100)
    rep = np_.repeatability(pulse1, pulse2, h2, h3)
    print(f'{"цель":<12}{"d1, м":>8}{"d2, м":>8}{"Δ2f":>8}{"Δ3f":>8}'
          f'{"Δ2f расч.":>12}{"Δ3f расч.":>12}{"ост.":>8}')
    for r in rep:
        print(f'{r["mark_a"] + "->" + r["mark_b"]:<12}{_n(r["d_a"], 3):>8}{_n(r["d_b"], 3):>8}'
              f'{_n(r["dl2"], 2):>8}{_n(r["dl3"], 2):>8}{_n(r["geo2"], 2):>12}'
              f'{_n(r["geo3"], 2):>12}{_n(r["res2"], 2):>8}')
    print(f'   ΔL(2f) = {np_._mean([r["dl2"] for r in rep]):.2f} ± '
          f'{np_._std([r["dl2"] for r in rep]):.2f} дБ; '
          f'ΔL(3f) = {np_._mean([r["dl3"] for r in rep]):.2f} ± '
          f'{np_._std([r["dl3"] for r in rep]):.2f} дБ')
    print(f'   остаток после учёта переноса антенны: 2f {np_._mean([r["res2"] for r in rep]):.2f} ± '
          f'{np_._std([r["res2"] for r in rep]):.2f} дБ; '
          f'3f {np_._mean([r["res3"] for r in rep]):.2f} ± '
          f'{np_._std([r["res3"] for r in rep]):.2f} дБ')

    print()
    print('=' * 100)
    print('5) ПРОВЕРКА ПЕРВОГО CW-ПРОХОДА (40 дБ) НОВЫМ CW-ПРОХОДОМ (30,4 дБ)')
    print('=' * 100)
    chk = np_.repeatability(cw40, cw304, h2, h3, tol=0.25)  # метки 1-го прохода ставились по максимуму 2f
    print(f'{"цель":<14}{"d1, м":>8}{"d2, м":>8}{"Δ2f изм.":>12}{"Δ2f расч.":>12}'
          f'{"k из Δ2f":>10}')
    for r in chk:
        k_est = None
        if r['geo2'] is not None:
            # ΔL = −ΔS·k + геометрия  →  k = (геометрия − ΔL)/ΔS
            k_est = (r['geo2'] - r['dl2']) / 9.6
        print(f'{r["mark_a"] + "->" + r["mark_b"]:<14}{_n(r["d_a"], 3):>8}{_n(r["d_b"], 3):>8}'
              f'{_n(r["dl2"], 2):>12}{_n(r["geo2"], 2):>12}{_n(k_est, 3):>10}')
    ks = [(r['geo2'] - r['dl2']) / 9.6 for r in chk if r['geo2'] is not None]
    print(f'   k по этому сравнению: {np_._mean(ks):.3f} ± {np_._std(ks):.3f} дБ/дБ '
          f'(метки первого прохода выбирались по максимуму 2f — смещение вверх)')

    print()
    print('=' * 100)
    print('6) ПЕРВЫЙ ПРОХОД: CW (40 дБ) против первого импульсного (40 дБ)')
    print('   (разные отходы антенны — избыток объясняется геометрией)')
    print('=' * 100)
    old = np_.match_by_xy(cw40, pulse1, tol=0.20)
    rows6 = []
    for c, p, dist in old:
        d_cw, _ = np_.standoff(c['X'], c['Y'])
        d_pl, _ = np_.standoff(p['X'], p['Y'])
        geo2 = np_.geo_shift_db(d_cw, d_pl, 2, h2)
        geo3 = np_.geo_shift_db(d_cw, d_pl, 3, h3)
        meas2 = p['L2f'] - c['L2f']
        meas3 = p['L3f'] - c['L3f']
        rows6.append((c['mark'] + '/' + p['mark'], d_cw, d_pl, meas2, meas3,
                      geo2, geo3, dist))
        print(f'{c["mark"] + "/" + p["mark"]:<10} d {d_cw:.2f}→{d_pl:.2f} м  '
              f'Δ2f = {meas2:6.2f} (расч. геометрия {geo2:6.2f}, теория 35.56)  '
              f'Δ3f = {meas3:6.2f} (расч. геометрия {geo3:6.2f}, теория 53.34)  '
              f'расхождение точек {dist:.2f} м')
    m2 = [r[3] for r in rows6]
    e2 = [r[3] - 35.56 for r in rows6]
    g2 = [r[5] for r in rows6]
    r2 = [r[3] - 35.56 - r[5] for r in rows6]
    m3 = [r[4] for r in rows6]
    e3 = [r[4] - 53.34 for r in rows6]
    g3 = [r[6] for r in rows6]
    r3 = [r[4] - 53.34 - r[6] for r in rows6]
    print(f'   2f: измерено {np_._mean(m2):.2f} ± {np_._std(m2):.2f} дБ; '
          f'избыток над теорией {np_._mean(e2):.2f} ± {np_._std(e2):.2f} дБ; '
          f'объясняется переносом антенны {np_._mean(g2):.2f} дБ; '
          f'остаток {np_._mean(r2):.2f} ± {np_._std(r2):.2f} дБ')
    print(f'   3f: измерено {np_._mean(m3):.2f} ± {np_._std(m3):.2f} дБ; '
          f'избыток над теорией {np_._mean(e3):.2f} ± {np_._std(e3):.2f} дБ; '
          f'объясняется переносом антенны {np_._mean(g3):.2f} дБ; '
          f'остаток {np_._mean(r3):.2f} ± {np_._std(r3):.2f} дБ')

    # --- сводная таблица ---
    out_path = os.path.join(folder, 'pair_modes.csv')
    with open(out_path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['mark_cw', 'mark_pl', 'X', 'Y', 'd', 'wall', 'sens_cw', 'sens_pl',
                    'L2f_cw', 'L3f_cw', 'L2f_pulse', 'L3f_pulse',
                    'dL2f', 'dL3f', 'model_2f', 'model_3f', 'excess_2f', 'excess_3f',
                    'h2_cw', 'h3_cw', 'h2_pulse', 'h3_pulse'])
        for r in pair:
            w.writerow([r['mark_cw'], r['mark_pl'], f'{r["X"]:.2f}', f'{r["Y"]:.2f}',
                        f'{r["d"]:.3f}', r['wall'], f'{r["sens_cw"]:.1f}', f'{r["sens_pl"]:.1f}',
                        f'{r["cw_l2"]:.1f}', f'{r["cw_l3"]:.1f}', f'{r["pl_l2"]:.1f}',
                        f'{r["pl_l3"]:.1f}', f'{r["dl2"]:.2f}', f'{r["dl3"]:.2f}',
                        f'{r["model_2"]:.2f}', f'{r["model_3"]:.2f}',
                        f'{r["excess_2"]:.2f}', f'{r["excess_3"]:.2f}',
                        f'{r["cw_h2"]:.3f}', f'{r["cw_h3"]:.3f}',
                        f'{r["pl_h2"]:.3f}', f'{r["pl_h3"]:.3f}'])
    print()
    print('записано:', out_path)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else BASE))
