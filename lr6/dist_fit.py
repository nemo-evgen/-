#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — обработка замеров зависимости уровней от расстояния (п. 6–7 методички).

Зачем это нужно. Модель (1.50)–(1.51) даёт для N-й гармоники

    L_Nf = C_N − 10·(2N+2)·lg10(R),      R = d + h,

где d — отход антенны от поверхности стены (то, что задаётся кликом по
плану и что записывается в столбец R CSV), h — глубина залегания
нелинейного элемента в стене. Если элемент лежит на поверхности (h = 0),
то R = d и обе гармоники ложатся на расчётные кривые.

Ключевое: подгонка (C, h) по кривой L(d) даёт глубину h НЕЗАВИСИМО от
калибровки уровня, то есть не от σ₂ и σ₃. Поэтому:

  * свободный показатель степени k при найденном h должен совпасть с
    60 дБ/декаду (2f) и 80 дБ/декаду (3f) — это независимая проверка
    самих степеней R⁻⁶ и R⁻⁸, не зависящая от σ;
  * совпадение h из 2f и из 3f означает, что геометрия описана верно;
  * расхождение h₂ и h₃ означает, что канонические уравнения методички
    для этого объекта не выполняются;
  * σ, восстановленное по уровню при R = d + h, показывает, во сколько раз
    справочные значения методички (σ₂ = 10⁻⁵, σ₃ = 10⁻⁹ м²) занижены
    или завышены для данного отражателя.

Скрипт также проверяет, лучше ли данные описываются предположением R = d
(h = 0) — это проверка того, какую именно конвенцию расстояний использует
стенд.

Вход:  cw_dist.csv и pulse_dist.csv, заголовок R;X;Y;L2f;L3f;sens
        R — отход антенны от стены, м (не глубина и не расстояние до цели);
        X, Y — координаты клика (необязательны, но полезны для контроля);
        sens — чувствительность приёмника, дБ (обычно 40).
Выход: dist_fit.csv — результаты подгонки; dist_fit_points.csv — поточечные
        остатки; графики_L_R_*.png — эксперимент, подгонка и теория.

Запуск:  python3 dist_fit.py [папка]
"""

import csv
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from lr6_model import (
    P_CW, P_PULSE, SENS_REF, WALL_T,
    corrected_level, depth_from_2f, depth_from_3f, fmt,
    sigma_from_level, theory_2f, theory_3f,
)

# Ожидаемые показатели: P_Nf ∝ R^-(2N+2) → 60 дБ на декаду для 2f и 80 для 3f
K_EXPECTED = {2: 60.0, 3: 80.0}
SIGMA_REF = {2: 1e-5, 3: 1e-9}


def read_dist(path):
    """Читает CSV замеров по расстоянию. R (отход от стены) — обязательное поле."""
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

    Возвращает (rms, h, C) — лучший h и соответствующая постоянная C.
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


def analyse(rows, label, p_izl, out_rows, point_rows):
    """Разбор одного режима: 2f и 3f."""
    if not rows:
        print(f'\n[{label}] замеры по расстоянию не внесены — нечего обрабатывать')
        return
    dist = [r['R'] for r in rows]
    print(f'\n=== {label} ===')
    print(f'{"d, м":>7}{"X, м":>8}{"Y, м":>8}{"L2f, дБм":>11}{"L3f, дБм":>11}'
          f'{"L2f(40дБ)":>12}{"L3f(40дБ)":>12}{"теор.2f":>10}{"теор.3f":>10}')
    for r in rows:
        l2 = corrected_level(r['L2f'], r.get('sens'), SENS_REF)
        l3 = corrected_level(r['L3f'], r.get('sens'), SENS_REF) if r.get('L3f') is not None else None
        t2 = theory_2f(p_izl, r['R'])
        t3 = theory_3f(p_izl, r['R'])
        print(f'{fmt(r["R"],2):>7}{fmt(r.get("X"),2):>8}{fmt(r.get("Y"),2):>8}'
              f'{fmt(r["L2f"],1):>11}{fmt(r.get("L3f"),1):>11}{fmt(l2,1):>12}'
              f'{fmt(l3,1) if l3 is not None else "—":>12}'
              f'{fmt(t2,1):>10}{fmt(t3,1):>10}')
    print('   (теория здесь посчитана при R = d, то есть для элемента на поверхности;'
          ' ниже она пересчитана при R = d + h)')

    for harmonic, levels in ((2, [corrected_level(r['L2f'], r.get('sens'), SENS_REF) for r in rows]),
                             (3, [corrected_level(r['L3f'], r.get('sens'), SENS_REF)
                                  for r in rows if r.get('L3f') is not None])):
        if len(levels) < 3:
            print(f'   {harmonic}f: точек меньше трёх — подгонка не выполняется')
            continue
        dd = dist[:len(levels)]
        k_exp = K_EXPECTED[harmonic]
        rms_h, h, c = fit_offset(dd, levels, k_exp)
        rms_0, _, _ = fit_fixed_h0(dd, levels, k_exp)
        rms_k, k, _ = fit_exponent(dd, levels, h)
        rms_k0, k0, _ = fit_exponent(dd, levels, 0.0)
        # σ по уровню при расстоянии из подгонки (независимом от σ)
        r_geo = min(dd) + h
        sig_ref = SIGMA_REF[harmonic]
        sig = sigma_from_level(levels[0], r_geo, p_izl, harmonic)
        # постоянство σ по всем точкам
        sigs = [sigma_from_level(l, dd[i] + h, p_izl, harmonic) for i, l in enumerate(levels)]
        # глубина "по уровню" для сравнения (σ учебника)
        h_level = depth_from_2f(levels[0], p_izl) if harmonic == 2 else depth_from_3f(levels[0], p_izl)
        print(f'   {harmonic}f ({len(levels)} точек):')
        print(f'      R = d + h,  k = {k_exp:.0f} дБ/декаду:  h = {fmt(h,3)} м, '
              f'C = {fmt(c,1)} дБм,  СКО = {fmt(rms_h,2)} дБ')
        print(f'      свободный показатель k при этом h: {fmt(k,1)} дБ/декаду '
              f'(ожидается {k_exp:.0f}), СКО = {fmt(rms_k,2)} дБ')
        print(f'      гипотеза R = d (h = 0): СКО = {fmt(rms_0,2)} дБ '
              f'(при свободном k = {fmt(k0,1)} дБ/декаду СКО = {fmt(rms_k0,2)} дБ)')
        print(f'      R ближней точки по геометрии: {fmt(r_geo,3)} м; '
              f'глубина по уровню (σ учебника): {fmt(h_level,3)} м')
        print(f'      σ{harmonic} по уровню и геометрическому R: {sig:.3e} м² '
              f'= {fmt(sig/sig_ref,1)} × справочного {sig_ref:.0e}')
        print(f'      разброс σ по точкам: {min(sigs):.2e}…{max(sigs):.2e} м² '
              f'(размах в {fmt(max(sigs)/min(sigs),2)} раза)')
        print(f'      глубина {fmt(h,3)} м ' +
              ('укладывается' if h <= WALL_T else 'НЕ укладывается') +
              f' в толщину стены {fmt(WALL_T,2)} м')
        out_rows.append({
            'mode': label, 'harmonic': harmonic, 'n_points': len(levels),
            'h_fit': h, 'C_fit': c, 'rms_fit': rms_h, 'rms_h0': rms_0,
            'k_fit': k, 'k_expected': k_exp, 'k_free_h0': k0, 'rms_h0_free': rms_k0,
            'h_level': h_level, 'r_geo': r_geo, 'sigma': sig, 'sigma_ref': sig_ref,
            'sigma_min': min(sigs), 'sigma_max': max(sigs),
        })
        # поточечные остатки — для отчёта и графиков
        for i, (d, l) in enumerate(zip(dd, levels)):
            model = c - k_exp * math.log10(d + h)
            point_rows.append({
                'mode': label, 'harmonic': harmonic, 'd': d,
                'X': rows[i].get('X'), 'Y': rows[i].get('Y'),
                'L': l, 'model': model, 'residual': l - model,
                'R_model': d + h,
                'theory_sigma_ref': (theory_2f(p_izl, d + h) if harmonic == 2
                                     else theory_3f(p_izl, d + h)),
            })
    return out_rows


def make_plots(rows_by_mode, base, pulse_prediction=None, pulse_point=None):
    from pathlib import Path
    base = Path(base)
    """Графики L(R): эксперимент, подгонка и теория со справочной σ."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except Exception as exc:                      # noqa: BLE001
        print(f'   графики не построены ({exc})')
        return []
    made = []
    for label, (rows, fits) in rows_by_mode.items():
        if not rows:
            continue
        fig, ax = plt.subplots(figsize=(9.5, 5.2))
        colors = {2: '#24466b', 3: '#b3541e'}
        dmin = min(r['R'] for r in rows)
        dmax = max(r['R'] for r in rows)
        span = max(dmax - dmin, 0.05)
        grid = [dmin - 0.02 * span + i * (span * 1.06 / 60) for i in range(61)]
        for harmonic in (2, 3):
            fit = fits.get(harmonic)
            if not fit:
                continue
            lev = [corrected_level(r['L2f' if harmonic == 2 else 'L3f'],
                                   r.get('sens'), SENS_REF) for r in rows]
            ds = [r['R'] for r in rows]
            ax.plot(ds, lev, 'o', color=colors[harmonic], ms=7,
                    label=f'эксперимент {harmonic}f')
            curve = [fit['C_fit'] - fit['k_expected'] * math.log10(d + fit['h_fit'])
                     for d in grid if d + fit['h_fit'] > 0]
            ax.plot([d for d in grid if d + fit['h_fit'] > 0], curve, '-',
                    color=colors[harmonic], lw=1.4,
                    label=(f'подгонка {harmonic}f: h = {fmt(fit["h_fit"],3)} м, '
                           f'k = {fmt(fit["k_fit"],1)} дБ/дек'))
            ax.plot([d for d in grid if d > 0],
                    [theory_2f(P_CW if 'CW' in label else P_PULSE, d) if harmonic == 2
                     else theory_3f(P_CW if 'CW' in label else P_PULSE, d)
                     for d in grid if d > 0],
                    '--', color=colors[harmonic], lw=1.1, alpha=0.75,
                    label=f'теория {harmonic}f при R = d (σ учебника)')
        ax.set_xlabel('Отход антенны от стены d, м   (   R = d + h   )')
        ax.set_ylabel('Уровень, дБм')
        ax.set_title(f'Зависимость уровней гармоник от расстояния — {label}', fontsize=11)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8, loc='best')
        fn = base / f'графики_L_R_{"CW" if "CW" in label else "импульсный"}.png'
        fig.savefig(fn, dpi=180, bbox_inches='tight')
        plt.close(fig)
        made.append(fn)
        print(f'   график сохранён: {fn.name}')
    made.append(make_combined_plot(rows_by_mode, base,
                                   pulse_prediction=pulse_prediction,
                                   pulse_point=pulse_point))
    return made


def make_combined_plot(rows_by_mode, base, pulse_prediction=None, pulse_point=None):
    """Обе серии (CW и импульсный режим) на одном графике — как требует
    методичка (п. 6–7: «Нанести зависимости на один график»).

    pulse_prediction — расчётные уровни импульсного режима, полученные
    переносом измеренной CW-кривой (прямая серия в импульсном режиме
    ещё не измерена); pulse_point — единственная прямая точка импульсного
    режима на цели, взятой в серии по расстоянию.
    """
    from pathlib import Path
    base = Path(base)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    styles = {'CW, 4 Вт': ('#24466b', 'o', '-'), 'Импульс, 240 Вт': ('#b3541e', 's', '--')}
    drawn = False
    for label, (rows, fits) in rows_by_mode.items():
        if not rows:
            continue
        color, marker, ls = styles.get(label, ('#444444', 'o', '-'))
        for harmonic in (2, 3):
            fit = fits.get(harmonic)
            if not fit:
                continue
            key = 'L2f' if harmonic == 2 else 'L3f'
            lev = [corrected_level(r[key], r.get('sens'), SENS_REF)
                   for r in rows if r.get(key) is not None]
            ds = [r['R'] for r in rows if r.get(key) is not None]
            ax.plot(ds, lev, marker, color=color, ms=7, ls='none',
                    label=f'{label.split(",")[0]} {harmonic}f — эксперимент')
            dmin, dmax = min(ds), max(ds)
            span = max(dmax - dmin, 0.05)
            grid = [dmin - 0.02 * span + i * (span * 1.06 / 60) for i in range(61)]
            curve = [fit['C_fit'] - fit['k_expected'] * math.log10(d + fit['h_fit'])
                     for d in grid if d + fit['h_fit'] > 0]
            ax.plot([d for d in grid if d + fit['h_fit'] > 0], curve, ls,
                    color=color, lw=1.3,
                    label=f'{label.split(",")[0]} {harmonic}f — подгонка')
            drawn = True
    # расчётная кривая импульсного режима (перенос измеренной CW-кривой)
    if pulse_prediction:
        for harmonic, color in ((2, '#b3541e'), (3, '#7a4a2a')):
            key = 'L2f' if harmonic == 2 else 'L3f'
            pts = [(p['R'], p[key]) for p in pulse_prediction if p.get(key) is not None]
            if not pts:
                continue
            ax.plot([p[0] for p in pts], [p[1] for p in pts], '^',
                    color=color, ms=8, ls='none',
                    label=f'импульс {harmonic}f — расчёт по измеренной CW-кривой')
    # прямая точка импульсного режима на цели серии по расстоянию
    if pulse_point:
        for harmonic, color in ((2, '#b3541e'), (3, '#7a4a2a')):
            key = 'L2f' if harmonic == 2 else 'L3f'
            if pulse_point.get(key) is None:
                continue
            ax.plot([pulse_point['d']], [pulse_point[key]], 's',
                    color=color, ms=9, mfc='none', mew=2,
                    label=f'импульс {harmonic}f — прямое измерение, {pulse_point["mark"]}')
    if not drawn:
        plt.close(fig)
        return None
    ax.set_xlabel('Отход антенны от стены d, м   (   R = d + h   )')
    ax.set_ylabel('Уровень, дБм')
    ax.set_title('Зависимость уровней гармоник от расстояния — оба режима излучения', fontsize=11)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, ncol=2)
    fn = base / 'графики_L_R_оба_режима.png'
    fig.savefig(fn, dpi=180, bbox_inches='tight')
    plt.close(fig)
    print(f'   график сохранён: {fn.name}')
    return fn


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else BASE
    print(f'Папка с данными: {base}')
    print('Подгонка L_Nf(d) = C − k·lg10(d + h) по замерам на расстояниях.')
    cw = read_dist(os.path.join(base, 'cw_dist.csv'))
    pl = read_dist(os.path.join(base, 'pulse_dist.csv'))
    out_rows = []
    point_rows = []
    analyse(cw, 'CW, 4 Вт', P_CW, out_rows, point_rows)
    analyse(pl, 'Импульс, 240 Вт', P_PULSE, out_rows, point_rows)

    if out_rows:
        print('\n=== Сводка ===')
        print(f'{"режим":<18}{"гарм.":>6}{"h, м":>9}{"СКО(h), дБ":>12}{"СКО(h=0), дБ":>13}'
              f'{"k, дБ/дек":>11}{"ожид.":>9}{"σ, м²":>12}{"×справ.":>10}')
        for r in out_rows:
            print(f'{r["mode"]:<18}{r["harmonic"]:>6}{fmt(r["h_fit"],3):>9}'
                  f'{fmt(r["rms_fit"],2):>12}{fmt(r["rms_h0"],2):>13}'
                  f'{fmt(r["k_fit"],1):>11}{r["k_expected"]:>9.0f}'
                  f'{r["sigma"]:.2e} {fmt(r["sigma"]/r["sigma_ref"],1):>10}')

        # согласованность глубин между гармониками одного режима
        print('\n=== Согласованность 2f и 3f по глубине ===')
        modes = []
        for r in out_rows:
            if r['mode'] not in modes:
                modes.append(r['mode'])
        for mode in modes:
            two = [r for r in out_rows if r['mode'] == mode and r['harmonic'] == 2]
            three = [r for r in out_rows if r['mode'] == mode and r['harmonic'] == 3]
            if two and three:
                h2, h3 = two[0]['h_fit'], three[0]['h_fit']
                print(f'   {mode}: h(2f) = {fmt(h2,3)} м, h(3f) = {fmt(h3,3)} м, '
                      f'расхождение {fmt(abs(h2-h3),3)} м '
                      f'({fmt(100*abs(h2-h3)/h2 if h2 else 0,0)} % к h(2f))')
                # σ3, которое потребовалось бы при глубине, найденной по 2f
                sig3_at_h2 = [sigma_from_level(pr['L'], pr['d'] + two[0]['h_fit'],
                                              P_CW if 'CW' in mode else P_PULSE, 3)
                              for pr in point_rows
                              if pr['mode'] == mode and pr['harmonic'] == 3]
                if sig3_at_h2:
                    print(f'      если принять h = h(2f) = {fmt(two[0]["h_fit"],3)} м, '
                          f'то σ3 по точкам составляет '
                          f'{min(sig3_at_h2):.2e}…{max(sig3_at_h2):.2e} м² '
                          f'(в {fmt(min(sig3_at_h2)/1e-9,0)}…{fmt(max(sig3_at_h2)/1e-9,0)} '
                          f'раз больше справочных 10⁻⁹ м²)')

        path = os.path.join(base, 'dist_fit.csv')
        with open(path, 'w', encoding='utf-8-sig', newline='') as fh:
            writer = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()), delimiter=';')
            writer.writeheader()
            for r in out_rows:
                writer.writerow({k: (f'{v:.4f}' if isinstance(v, float) else v)
                                 for k, v in r.items()})
        print(f'\nРезультаты сохранены: {path}')

        ppath = os.path.join(base, 'dist_fit_points.csv')
        with open(ppath, 'w', encoding='utf-8-sig', newline='') as fh:
            writer = csv.DictWriter(fh, fieldnames=list(point_rows[0].keys()), delimiter=';')
            writer.writeheader()
            for r in point_rows:
                writer.writerow({k: (f'{v:.4f}' if isinstance(v, float) else v)
                                 for k, v in r.items()})
        print(f'Поточечные остатки сохранены: {ppath}')

        fits_by_mode = {}
        for r in out_rows:
            fits_by_mode.setdefault(r['mode'], {})[r['harmonic']] = r
        make_plots({'CW, 4 Вт': (cw, fits_by_mode.get('CW, 4 Вт', {})),
                    'Импульс, 240 Вт': (pl, fits_by_mode.get('Импульс, 240 Вт', {}))}, base)
    else:
        print('\nДанных по расстоянию нет: заполните cw_dist.csv и pulse_dist.csv.')


if __name__ == '__main__':
    main()
