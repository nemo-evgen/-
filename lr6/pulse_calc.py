#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — обработка данных импульсного прохода и замеров по расстоянию.

Что делает:
  1) По меткам (X, Y, L2f, L3f, чувствительность) считает ΔL и глубину
     залегания инверсией формулы (1.50) при Pизл = 240 Вт (пиковая мощность
     импульсного режима) и контрольную оценку по (1.51).
  2) По серии замеров на расстояниях 0,1..0,5 м строит таблицу L2f(R), L3f(R)
     и сравнивает с расчётными кривыми (1.50)/(1.51).

Входные файлы (заполняются после прохода на стенде), все — CSV с заголовком:
  pulse_marks.csv : mark;X;Y;L2f;L3f;sens   — таблица 1.16
  cw_marks.csv    : mark;X;Y;L2f;L3f;sens   — представители CW-прохода
  cw_dist.csv     : R;L2f;L3f;sens
  pulse_dist.csv  : R;L2f;L3f;sens
Разделитель — точка с запятой. sens — чувствительность приёмника в дБ
(40 = штатно). Если sens не указан (пусто или 0), считается 40 дБ.

Физика и поправка на чувствительность вынесены в lr6_model.py — там же
настраивается сдвиг по контрольной точке 40/30 дБ.

Запуск:  python3 pulse_calc.py [папка]
"""

import csv
import math
import os
import sys

from lr6_model import (
    C, F0, LAMBDA_2F, LAMBDA_3F,
    P_CW, P_PULSE, SCALE_TOP, SENS_REF, WALL_T,
    corrected_level, dbm_to_w, depth_from_2f, depth_from_3f, fmt,
    theory_2f, theory_3f, w_to_dbm,
)


def read_csv(path):
    """Читает CSV с ';' и приводит поля к float, пустые — к None."""
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding='utf-8-sig', newline='') as fh:
        for row in csv.DictReader(fh, delimiter=';'):
            clean = {}
            for key, val in row.items():
                if key is None:
                    continue
                key = key.strip()
                val = (val or '').strip()
                if val == '':
                    clean[key] = None
                    continue
                try:
                    clean[key] = float(val)
                except ValueError:
                    clean[key] = val
            rows.append(clean)
    return rows


def level(row, key):
    """Показание приведённое к опорной чувствительности 40 дБ."""
    val = row.get(key)
    return None if val is None else corrected_level(val, row.get('sens'), SENS_REF)


def clipped(value):
    """Показание упёрлось в верх шкалы анализатора (0 дБм) — это нижняя оценка."""
    return value is not None and abs(value - SCALE_TOP) < 1e-9


def verdict(delta):
    """Спектральный признак по разности уровней гармоник."""
    if delta is None:
        return ''
    if delta > 5:
        return 'кандидат (2f >> 3f)'
    if delta < 0:
        return 'МОМ (3f > 2f)'
    return 'сомнительно'


def process_marks(path):
    rows = read_csv(path)
    if not rows:
        print(f'[метки] файл {path} не найден или пуст — таблицу 1.16 пока не заполняем')
        return []
    print('\n=== Таблица 1.16 — импульсный режим ===')
    print(f'{"№":<5}{"X, м":>7}{"Y, м":>7}{"2f, дБм":>10}{"3f, дБм":>10}'
          f'{"ΔL, дБ":>9}{"L2f(40дБ)":>11}{"h(2f), м":>10}{"h(3f), м":>10}  примечание')
    out = []
    for row in rows:
        mark = row.get('mark', '?')
        x, y = row.get('X'), row.get('Y')
        l2, l3 = row.get('L2f'), row.get('L3f')
        sens = row.get('sens')
        if l2 is None:
            continue
        c2 = level(row, 'L2f')
        c3 = level(row, 'L3f')
        dl = (c2 - c3) if c3 is not None else None
        h2 = depth_from_2f(c2, P_PULSE)
        h3 = depth_from_3f(c3, P_PULSE) if c3 is not None else None
        note = ''
        if clipped(l2):
            note = '2f по верхней границе шкалы (уровень не ниже 0,0 дБм)'
        elif h2 > WALL_T:
            note = 'глубина больше толщины стены 0,30 м'
        if l3 is not None and clipped(l3):
            note = (note + '; ' if note else '') + '3f по верхней границе шкалы'
        print(f'{mark:<5}{fmt(x):>7}{fmt(y):>7}{fmt(l2,1):>10}{fmt(l3,1):>10}'
              f'{fmt(dl,1):>9}{fmt(c2,1):>11}{fmt(h2,3):>10}{fmt(h3,3):>10}  {note}')
        out.append((mark, x, y, l2, l3, sens, c2, c3, dl, h2, h3))
    return out


def process_dist(path, p_izl, label):
    rows = read_csv(path)
    if not rows:
        print(f'\n[{label}] файл {path} не найден или пуст — замеры по расстоянию не внесены')
        return
    print(f'\n=== Замеры по расстоянию ({label}) ===')
    print(f'{"R, м":>7}{"X, м":>8}{"Y, м":>8}{"L2f, дБм":>11}{"L3f, дБм":>11}'
          f'{"L2f(40дБ)":>12}{"L3f(40дБ)":>12}{"теор.2f":>10}{"теор.3f":>10}')
    for row in rows:
        r = row.get('R')
        l2, l3 = row.get('L2f'), row.get('L3f')
        if r is None or l2 is None:
            continue
        c2 = level(row, 'L2f')
        c3 = level(row, 'L3f')
        t2 = theory_2f(p_izl, r)
        t3 = theory_3f(p_izl, r)
        line = f'{fmt(r,1):>7}{fmt(row.get("X"),2):>8}{fmt(row.get("Y"),2):>8}{fmt(l2,1):>11}'
        line += f'{fmt(l3,1):>11}' if l3 is not None else f'{"—":>11}'
        line += f'{fmt(c2,1):>12}'
        line += f'{fmt(c3,1):>12}' if c3 is not None else f'{"—":>12}'
        line += f'{fmt(t2,1):>10}{fmt(t3,1):>10}'
        print(line)


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(f'Папка с данными: {base}')
    print(f'Опорная чувствительность: {SENS_REF:.0f} дБ, Pизл: CW {P_CW} Вт / импульс {P_PULSE} Вт')
    print(f'lambda_2f = {LAMBDA_2F:.4f} м, lambda_3f = {LAMBDA_3F:.4f} м')
    process_marks(os.path.join(base, 'pulse_marks.csv'))
    process_dist(os.path.join(base, 'cw_dist.csv'), P_CW, 'CW')
    process_dist(os.path.join(base, 'pulse_dist.csv'), P_PULSE, 'импульс')
    print('\nСводная проверка обоих проходов и сравнение с моделью: python3 diagnose_marks.py')
    print('Подгонка кривых L(R) и независимая оценка глубины: python3 dist_fit.py')


if __name__ == '__main__':
    main()
