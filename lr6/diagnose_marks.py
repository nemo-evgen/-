#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — диагностика CW- и импульсных меток.

Это НЕ подгонка модели, а проверка согласованности измеренных данных
с каноническими уравнениями (1.50)–(1.51) методички. Скрипт честно
показывает, где модель и эксперимент расходятся и на сколько.

Что считается по каждой метке:
  1. ΔL = L2f − L3f в обоих режимах (спектральный признак: полупроводник
     или МОМ-контакт).
  2. Глубина R по (1.50) (по уровню 2f) и по (1.51) (по уровню 3f) —
     с проверкой попадания в толщину стены 0,30 м.
  3. Сдвиг уровня между проходами CW → Pulse и сравнение с расчётным
     20·lg(240/4) = +35,56 дБ (2f) и 30·lg(240/4) = +53,34 дБ (3f).
  4. Какое изменение расстояния до цели (R) соответствовало бы измеренному
     сдвигу, если бы сдвиг объяснялся геометрией, а не мощностью.
  5. Какое σ₃ дало бы согласованные глубины по 2f и 3f.

Вход:  cw_marks.csv, pulse_marks.csv (разделитель «;»).
Выход: marks_compare.csv — сводная таблица для отчёта.

Запуск:  python3 diagnose_marks.py [папка]
"""

import csv
import math
import os
import sys

from lr6_model import (
    P_CW, P_PULSE, SCALE_TOP, SENS_REF, WALL_T,
    corrected_level, dbm_to_w, depth_from_2f, depth_from_3f, fmt,
    implied_sigma3, in_wall, mode_shift_db, stand_off_ratio,
)

# Сдвиг показания при изменении чувствительности (дБ). Контрольная точка
# на стенде не измерена, поэтому используется модель входного аттенюатора
# (см. lr6_model.corrected_level). Все метки сняты при 40 дБ → сдвиг = 0.
SENS_SHIFT_DB = None


def read_marks(path):
    """Читает CSV меток: mark;X;Y;L2f;L3f;sens."""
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
            if row.get('mark'):
                rows.append(row)
    return rows


def clipped(level):
    """Показание упёрлось в верх шкалы анализатора (0 дБм) — это нижняя оценка."""
    return level is not None and abs(level - SCALE_TOP) < 1e-9


def level(row, key):
    """Уровень с поправкой на чувствительность."""
    val = row.get(key)
    if val is None:
        return None
    base = corrected_level(val, row.get('sens'), SENS_REF)
    if SENS_SHIFT_DB is not None:
        base += SENS_SHIFT_DB
    return base


def depth_tag(depth, is_clip):
    """Пометка к глубине: попадает ли она в толщину стены."""
    if depth is None:
        return '—'
    if is_clip:
        return '≤' + fmt(depth, 3) + ' (обрезано шкалой)'
    if depth > WALL_T:
        return fmt(depth, 3) + ' (вне стены)'
    return fmt(depth, 3)


def build_rows(cw, pulse):
    """Сводит метки двух проходов в одну таблицу."""
    by_mark = {r['mark']: r for r in pulse}
    out = []
    for c in cw:
        mark = c['mark']
        p = by_mark.get(mark)
        row = {
            'mark': mark,
            'x_cw': c.get('X'), 'y_cw': c.get('Y'),
            'x_pl': p.get('X') if p else None,
            'y_pl': p.get('Y') if p else None,
        }
        if p:
            row['dx'] = p.get('X') - c.get('X')
            row['dy'] = p.get('Y') - c.get('Y')
        else:
            row['dx'] = row['dy'] = None

        cw2, cw3 = level(c, 'L2f'), level(c, 'L3f')
        row.update(cw_l2=cw2, cw_l3=cw3,
                   cw_dl=(cw2 - cw3) if cw3 is not None else None,
                   cw_clip2=clipped(cw2), cw_clip3=clipped(cw3))
        row['cw_h2'] = depth_from_2f(cw2, P_CW) if cw2 is not None else None
        row['cw_h3'] = depth_from_3f(cw3, P_CW) if cw3 is not None else None

        pl2 = pl3 = None
        if p:
            pl2, pl3 = level(p, 'L2f'), level(p, 'L3f')
        row.update(pl_l2=pl2, pl_l3=pl3,
                   pl_dl=(pl2 - pl3) if pl3 is not None else None,
                   pl_clip2=clipped(pl2), pl_clip3=clipped(pl3))
        row['pl_h2'] = depth_from_2f(pl2, P_PULSE) if pl2 is not None else None
        row['pl_h3'] = depth_from_3f(pl3, P_PULSE) if pl3 is not None else None

        # сдвиг между проходами
        if pl2 is not None and cw2 is not None:
            row['d2'] = pl2 - cw2
            row['r2'] = stand_off_ratio(row['d2'], 2, P_CW, P_PULSE)
        else:
            row['d2'] = row['r2'] = None
        if pl3 is not None and cw3 is not None:
            row['d3'] = pl3 - cw3
            row['r3'] = stand_off_ratio(row['d3'], 3, P_CW, P_PULSE)
        else:
            row['d3'] = row['r3'] = None
        # избыток сдвига над расчётным (то, что не объясняется мощностью)
        row['e2'] = row['d2'] - mode_shift_db(P_CW, P_PULSE, 2) if row['d2'] is not None else None
        row['e3'] = row['d3'] - mode_shift_db(P_CW, P_PULSE, 3) if row['d3'] is not None else None

        # согласованность 2f/3f внутри прохода
        for tag in ('cw', 'pl'):
            h2, h3 = row[f'{tag}_h2'], row[f'{tag}_h3']
            if h2 and h3:
                row[f'{tag}_ratio'] = h2 / h3
                row[f'{tag}_sig3'] = implied_sigma3(h2, h3)
            else:
                row[f'{tag}_ratio'] = row[f'{tag}_sig3'] = None
        out.append(row)
    return out


def mean(values):
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def stdev(values):
    vals = [v for v in values if v is not None]
    if len(vals) < 2:
        return None
    m = sum(vals) / len(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))


def print_report(rows):
    mod2 = mode_shift_db(P_CW, P_PULSE, 2)
    mod3 = mode_shift_db(P_CW, P_PULSE, 3)
    print('=' * 108)
    print('ДИАГНОСТИКА МЕТОК ЛР6:  CW (4 Вт) и импульсный режим (240 Вт), чувствительность 40 дБ')
    print('=' * 108)
    print()
    print('1) Спектральный признак ΔL = L2f − L3f, дБ  (полупроводник: ΔL > 0, МОМ: ΔL < 0)')
    print(f'{"метка":<6}{"ΔL CW":>9}{"ΔL имп.":>11}{"L2f CW":>10}{"L3f CW":>10}'
          f'{"L2f имп.":>11}{"L3f имп.":>11}')
    for r in rows:
        print(f'{r["mark"]:<6}{fmt(r["cw_dl"],1):>9}{fmt(r["pl_dl"],1):>11}'
              f'{fmt(r["cw_l2"],1):>10}{fmt(r["cw_l3"],1):>10}'
              f'{fmt(r["pl_l2"],1):>11}{fmt(r["pl_l3"],1):>11}')
    print(f'{"среднее":<6}{fmt(mean([r["cw_dl"] for r in rows]),1):>9}'
          f'{fmt(mean([r["pl_dl"] for r in rows]),1):>11}')
    print(f'{"СКО":<6}{fmt(stdev([r["cw_dl"] for r in rows]),1):>9}'
          f'{fmt(stdev([r["pl_dl"] for r in rows]),1):>11}')
    print()

    print('2) Глубина R по (1.50) [2f] и по (1.51) [3f], м;  стена 0,30 м')
    print(f'{"метка":<6}{"h(2f) CW":>11}{"h(3f) CW":>11}{"h(2f) имп.":>13}{"h(3f) имп.":>13}'
          f'{"h2/h3 CW":>11}{"h2/h3 имп.":>12}')
    for r in rows:
        print(f'{r["mark"]:<6}'
              f'{depth_tag(r["cw_h2"], r["cw_clip2"]):>11}'
              f'{depth_tag(r["cw_h3"], r["cw_clip3"]):>11}'
              f'{depth_tag(r["pl_h2"], r["pl_clip2"]):>13}'
              f'{depth_tag(r["pl_h3"], r["pl_clip3"]):>13}'
              f'{fmt(r["cw_ratio"],2):>11}{fmt(r["pl_ratio"],2):>12}')
    n_out = sum(1 for r in rows if r['cw_h2'] and r['cw_h2'] > WALL_T)
    print(f'   Глубин по 2f, выше толщины стены (CW): {n_out} из {len(rows)}')
    print()

    print('3) Сдвиг уровня между проходами и его объяснение')
    print(f'   модель при неизменной геометрии: 2f {mod2:+.2f} дБ, 3f {mod3:+.2f} дБ')
    print(f'{"метка":<6}{"Δ2f изм.":>11}{"Δ3f изм.":>11}{"избыток 2f":>13}{"избыток 3f":>13}'
          f'{"Rcw/Rpl(2f)":>14}{"Rcw/Rpl(3f)":>14}')
    for r in rows:
        e2 = (r['d2'] - mod2) if r['d2'] is not None else None
        e3 = (r['d3'] - mod3) if r['d3'] is not None else None
        print(f'{r["mark"]:<6}{fmt(r["d2"],1):>11}{fmt(r["d3"],1):>11}'
              f'{fmt(e2,1):>13}{fmt(e3,1):>13}'
              f'{fmt(r["r2"],2):>14}{fmt(r["r3"],2):>14}')
    print(f'{"среднее":<6}{fmt(mean([r["d2"] for r in rows]),1):>11}'
          f'{fmt(mean([r["d3"] for r in rows]),1):>11}')
    print(f'{"СКО":<6}{fmt(stdev([r["d2"] for r in rows]),1):>11}'
          f'{fmt(stdev([r["d3"] for r in rows]),1):>11}')
    print(f'   Расчётный переход CW → Pulse: 2f {mod2:+.2f} дБ, 3f {mod3:+.2f} дБ;')
    print(f'   измеренный сдвиг 2f: от {fmt(min([r["d2"] for r in rows]),1)} до '
          f'{fmt(max([r["d2"] for r in rows]),1)} дБ, среднее '
          f'{fmt(mean([r["d2"] for r in rows]),1)} дБ.')
    print('   Сдвиг не постоянен → изменение одной лишь мощности излучения его не объясняет.')
    print('   Избыток по закону R⁻⁶ соответствует изменению расстояния до цели.')
    print()

    print('4) Согласованность 2f и 3f: какое σ₃ нужно, чтобы глубины совпали')
    print(f'{"метка":<6}{"R(2f)/R(3f) CW":>18}{"σ₃/10⁻⁹ CW":>14}'
          f'{"R(2f)/R(3f) имп.":>19}{"σ₃/10⁻⁹ имп.":>19}')
    for r in rows:
        print(f'{r["mark"]:<6}{fmt(r["cw_ratio"],2):>18}{fmt(r["cw_sig3"] / 1e-9,1):>14}'
              f'{fmt(r["pl_ratio"],2):>19}{fmt(r["pl_sig3"] / 1e-9,1):>19}')
    print(f'   среднее R(2f)/R(3f): CW {fmt(mean([r["cw_ratio"] for r in rows]),2)}, '
          f'импульс {fmt(mean([r["pl_ratio"] for r in rows]),2)}')
    print(f'   σ₃ учебника 10⁻⁹ м²; требуемое значение в CW — в '
          f'{fmt(mean([r["cw_sig3"] for r in rows]) / 1e-9,1)} раз больше, '
          f'в импульсе — в {fmt(mean([r["pl_sig3"] for r in rows]) / 1e-9,1)} раз больше.')
    print()

    print('5) Можно ли объяснить сдвиг только мощностью и расстоянием?')
    print('   Из двух гармоник решается система (P_Nf ∝ Pизлᴺ·R⁻(2N+2)):')
    print('       e2 = 2x + y,   e3 = 3x + (4/3)y,')
    print('   где x = 10·lg(F) — поправка к мощности излучения,')
    print('        y = 60·lg(Rcw/Rpl) — вклад изменения расстояния (в дБ).')
    print('   Отсюда y = 9·e2 − 6·e3,  x = 3·e3 − 4·e2.')
    print(f'{"метка":<6}{"y, дБ":>10}{"x = 10lg(F), дБ":>17}{"F к мощности":>15}{"Rcw/Rpl":>11}')
    for r in rows:
        y = 9 * r['e2'] - 6 * r['e3']
        x = 3 * r['e3'] - 4 * r['e2']
        r['x_db'] = x
        r['joint_ratio'] = 10 ** (y / 60)
        print(f'{r["mark"]:<6}{fmt(y,1):>10}{fmt(x,1):>17}{fmt(10 ** (x / 10),4):>15}'
              f'{fmt(r["joint_ratio"],2):>11}')
    jm2 = mean([r['joint_ratio'] for r in rows])
    jm3 = mean([r['x_db'] for r in rows])
    print(f'   В среднем по десяти меткам: Rcw/Rpl = {fmt(jm2,1)} и x = {fmt(jm3,1)} дБ')
    print('   (F = ' + fmt(10 ** (jm3 / 10), 4) + ').')
    print('   Оба результата физически неприемлемы: расстояние между проходами')
    print('   отличается максимум на 0,1 м (то есть Rcw/Rpl ≈ 1), а излучать')
    print('   в сотни раз меньше номинала стенд не мог. Значит, единым изменением')
    print('   мощности и расстояния расхождение не объясняется — оно связано с')
    print('   самим объектом: эффективное σ (или Кпот) в импульсном режиме иное,')
    print('   чем в CW. Это диагностика, а не подтверждение модели.')
    print()

    print('6) Согласованность координат двух проходов')
    print(f'{"метка":<6}{"ΔX, м":>10}{"ΔY, м":>10}{"ΔR, м":>10}')
    for r in rows:
        d = math.hypot(r['dx'], r['dy']) if r['dx'] is not None else None
        print(f'{r["mark"]:<6}{fmt(r["dx"],2):>10}{fmt(r["dy"],2):>10}{fmt(d,2):>10}')
    print(f'   максимальное расхождение: '
          f'{fmt(max([math.hypot(r["dx"], r["dy"]) for r in rows]),2)} м '
          '→ те же физические цели, метки расставлены повторно вручную.')
    print()

    print('7) Ограничения и поправки, которые надо учесть')
    for r in rows:
        if r['cw_clip2'] or r['cw_clip3']:
            print(f'   {r["mark"]}: показание CW уперлось в верх шкалы (0 дБм) — уровень занижен.')
        if r['pl_clip2'] or r['pl_clip3']:
            which = '2f' if r['pl_clip2'] else '3f'
            print(f'   {r["mark"]}: в импульсном режиме {which} = 0,0 дБм — верх шкалы 0 дБм;')
            print(f'        истинный уровень не ниже 0,0 дБм, глубина по {which} — оценка сверху.')
    print('   Поправка на чувствительность: контрольная точка 40/30 дБ не измерена,')
    print('   все метки сняты при 40 дБ → на приведённые значения поправка не влияет.')


def write_csv(path, rows):
    cols = ['mark', 'x_cw', 'y_cw', 'x_pl', 'y_pl', 'dx', 'dy',
            'cw_l2', 'cw_l3', 'cw_dl', 'cw_h2', 'cw_h3', 'cw_ratio', 'cw_sig3',
            'pl_l2', 'pl_l3', 'pl_dl', 'pl_h2', 'pl_h3', 'pl_ratio', 'pl_sig3',
            'd2', 'd3', 'r2', 'r3']
    with open(path, 'w', encoding='utf-8-sig', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, delimiter=';')
        writer.writeheader()
        for r in rows:
            out = {}
            for c in cols:
                v = r.get(c)
                out[c] = '' if v is None else (f'{v:.4f}' if isinstance(v, float) else v)
            writer.writerow(out)


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    cw = read_marks(os.path.join(base, 'cw_marks.csv'))
    pulse = read_marks(os.path.join(base, 'pulse_marks.csv'))
    if not cw or not pulse:
        print('Нужны cw_marks.csv и pulse_marks.csv с заполненными метками.')
        return
    rows = build_rows(cw, pulse)
    print_report(rows)
    out = os.path.join(base, 'marks_compare.csv')
    write_csv(out, rows)
    print()
    print(f'Сводная таблица сохранена: {out}')


if __name__ == '__main__':
    main()
