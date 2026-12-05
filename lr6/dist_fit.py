#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — обработка замеров зависимости уровней от расстояния (п. 6–7 методички).

Зачем это нужно. Модель (1.50)–(1.51) даёт для N-й гармоники

    L_Nf(d) = C_N − 10·(2N+2)·lg10(R),      R = d + h,

где d — расстояние от антенны до стены (то, что задаётся при измерении),
h — глубина залегания нелинейного элемента в стене. Если в стенде R = d,
то h = 0 и обе гармоники ложатся на расчётные кривые.

Ключевое: подгонка (C, h) по кривой L(d) даёт глубину h НЕЗАВИСИМО от
калибровки уровня, то есть не от σ₂ и σ₃. Поэтому:

  * совпадение h из 2f и из 3f означает, что показатели степеней R⁻⁶ и R⁻⁸
    подтверждены, а глубина определена;
  * расхождение h₂ и h₃ означает, что канонические уравнения методички
    для этого объекта не выполняются;
  * сравнение подогнанного h с оценкой по уровню (инверсия (1.50) с σ₂ = 10⁻⁵)
    показывает, во сколько раз учебная σ₂ занижена для данного отражателя.

Скрипт также печатает, лучше ли данные описываются предположением R = d
(h = 0) — это проверка того, какую именно конвенцию расстояний использует стенд.

Вход:  cw_dist.csv и pulse_dist.csv, заголовок R;X;Y;L2f;L3f;sens
        (X, Y — координаты клика; необязательны).
Выход: dist_fit.csv — результаты подгонки по каждому режиму и гармонике.

Запуск:  python3 dist_fit.py [папка]
"""

import csv
import math
import os
import sys

from lr6_model import (
    P_CW, P_PULSE, SENS_REF, WALL_T,
    corrected_level, depth_from_2f, fmt, mode_shift_db, theory_2f, theory_3f,
)

# Ожидаемые показатели: P_Nf ∝ R^-(2N+2) → 60 дБ на декаду для 2f и 80 для 3f
K_EXPECTED = {2: 60.0, 3: 80.0}


def read_dist(path):
    """Читает CSV замеров по расстоянию. R — обязательное поле."""
    rows = []
    if not os.path.exists(path):
        return rows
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
            if row.get('R') is not None and row.get('L2f') is not None:
                rows.append(row)
    return rows


def _mean(vals):
    return sum(vals) / len(vals) if vals else 0.0


def _rms(vals):
    if not vals:
        return None
    m = _mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))


def fit_offset(dist, levels, k):
    """Подбор C и h при фиксированном показателе k: L = C − k·lg10(d + h).

    Возвращает (rms, h, C) — лучший h и соответствующую постоянную C.
    """
    best = (None, None, None)
    h = 0.0
    while h <= 1.5001:
        vals = [l + k * math.log10(d + h) for d, l in zip(dist, levels)]
        c = _mean(vals)
        r = _rms([v - c for v in vals])
        if best[0] is None or r < best[0]:
            best = (r, h, c)
        h += 0.0005
    return best


def fit_exponent(dist, levels, h):
    """Подбор C и k при фиксированном h: L = C − k·lg10(d + h)."""
    xs = [math.log10(d + h) for d in dist]
    ys = list(levels)
    n = len(xs)
    if n < 2:
        return None, None, None
    mx, my = _mean(xs), _mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        return None, None, None
    k = -sxy / sxx
    c = my + k * mx
    rms = _rms([y - (c - k * x) for x, y in zip(xs, ys)])
    return rms, k, c


def fit_fixed_h0(dist, levels, k):
    """Подгонка при предположении R = d (h = 0), k фиксирован."""
    vals = [l + k * math.log10(d) for d, l in zip(dist, levels)]
    c = _mean(vals)
    return _rms([v - c for v in vals]), 0.0, c


def analyse(rows, label, p_izl, out_rows):
    """Разбор одного режима: 2f и 3f."""
    if not rows:
        print(f'\n[{label}] замеры по расстоянию не внесены — нечего обрабатывать')
        return
    dist = [r['R'] for r in rows]
    print(f'\n=== {label} ===')
    print(f'{"R, м":>7}{"X, м":>8}{"Y, м":>8}{"L2f, дБм":>11}{"L3f, дБм":>11}'
          f'{"L2f(40дБ)":>12}{"теор.2f":>10}{"теор.3f":>10}{"Δ2f":>8}{"Δ3f":>8}')
    c2 = c3 = None
    for r in rows:
        l2 = corrected_level(r['L2f'], r.get('sens'), SENS_REF)
        l3 = corrected_level(r['L3f'], r.get('sens'), SENS_REF) if r.get('L3f') is not None else None
        t2 = theory_2f(p_izl, r['R'])
        t3 = theory_3f(p_izl, r['R'])
        print(f'{fmt(r["R"],2):>7}{fmt(r.get("X"),2):>8}{fmt(r.get("Y"),2):>8}'
              f'{fmt(r["L2f"],1):>11}{fmt(r.get("L3f"),1):>11}{fmt(l2,1):>12}'
              f'{fmt(t2,1):>10}{fmt(t3,1):>10}{fmt(l2-t2,1):>8}'
              f'{fmt(l3-t3,1):>8 if l3 is not None else "—":>8}')
        c2 = l2 if c2 is None else min(c2, l2)
        c3 = l3 if c3 is None else min(c3, l3)

    for harmonic, levels in ((2, [corrected_level(r['L2f'], r.get('sens'), SENS_REF) for r in rows]),
                             (3, [corrected_level(r['L3f'], r.get('sens'), SENS_REF)
                                  for r in rows if r.get('L3f') is not None])):
        if len(levels) < 3:
            print(f'   {harmonic}f: точек меньше трёх — подгонка не выполняется')
            continue
        dd = dist[:len(levels)]
        k_exp = K_EXPECTED[harmonic]
        rms_h, h, c = fit_offset(dd, levels, k_exp)
        rms_0, _, c0 = fit_fixed_h0(dd, levels, k_exp)
        rms_k, k, _ = fit_exponent(dd, levels, h)
        # глубина «по уровню» для сравнения (инверсия (1.50)/(1.51), σ из методички)
        if harmonic == 2:
            h_level = depth_from_2f(min(levels), p_izl)
        else:
            h_level = depth_from_2f(min(levels), p_izl)
        print(f'   {harmonic}f ({len(levels)} точек):')
        print(f'      предположение R = d + h, k = {k_exp:.0f} дБ/декаду: '
              f'h = {fmt(h,3)} м, C = {fmt(c,1)} дБм, СКО = {fmt(rms_h,2)} дБ')
        print(f'      предположение R = d (h = 0):                     '
              f'СКО = {fmt(rms_0,2)} дБ')
        print(f'      свободный показатель при h = {fmt(h,3)} м: '
              f'k = {fmt(k,1)} дБ/декаду (ожидается {k_exp:.0f}), СКО = {fmt(rms_k,2)} дБ')
        print(f'      для сравнения: глубина по уровню (1.50), σ₂ = 10⁻⁵ — {fmt(h_level,3)} м')
        out_rows.append({
            'mode': label, 'harmonic': harmonic, 'n_points': len(levels),
            'h_fit': h, 'C_fit': c, 'rms_fit': rms_h, 'rms_h0': rms_0,
            'k_fit': k, 'k_expected': k_exp, 'h_level': h_level,
        })


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(f'Папка с данными: {base}')
    print('Подгонка L_Nf(d) = C − k·lg10(d + h) по замерам на расстояниях.')
    cw = read_dist(os.path.join(base, 'cw_dist.csv'))
    pl = read_dist(os.path.join(base, 'pulse_dist.csv'))
    out_rows = []
    analyse(cw, 'CW, 4 Вт', P_CW, out_rows)
    analyse(pl, 'Импульс, 240 Вт', P_PULSE, out_rows)

    if out_rows:
        print('\n=== Сводка ===')
        print(f'{"режим":<18}{"гарм.":>6}{"h, м":>9}{"СКО(h), дБ":>12}{"СКО(h=0), дБ":>13}'
              f'{"k, дБ/дек":>11}{"ожид.":>9}')
        for r in out_rows:
            print(f'{r["mode"]:<18}{r["harmonic"]:>6}{fmt(r["h_fit"],3):>9}'
                  f'{fmt(r["rms_fit"],2):>12}{fmt(r["rms_h0"],2):>13}'
                  f'{fmt(r["k_fit"],1):>11}{r["k_expected"]:>9.0f}')
        path = os.path.join(base, 'dist_fit.csv')
        with open(path, 'w', encoding='utf-8-sig', newline='') as fh:
            writer = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()), delimiter=';')
            writer.writeheader()
            for r in out_rows:
                writer.writerow({k: (f'{v:.4f}' if isinstance(v, float) else v)
                                 for k, v in r.items()})
        print(f'\nРезультаты сохранены: {path}')
    else:
        print('\nДанных по расстоянию нет: заполните cw_dist.csv и pulse_dist.csv.')


if __name__ == '__main__':
    main()
