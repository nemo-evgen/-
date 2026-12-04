#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — обработка данных импульсного прохода и замеров по расстоянию.

Что делает:
  1) По меткам (X, Y, L2f, L3f, чувствительность) считает ΔL и глубину залегания
     инверсией формулы (1.50) при Pизл = 240 Вт (пиковая мощность импульсного режима).
  2) По серии замеров на расстояниях 0,1..0,5 м строит таблицу L2f(R), L3f(R)
     и сравнивает с расчётными кривыми (1.50)/(1.51).

Входные файлы (заполняются после прохода на стенде), оба — CSV с заголовком:
  pulse_marks.csv : mark;X;Y;L2f;L3f;sens
  pulse_dist.csv  : R;L2f;L3f;sens
  Разделитель — точка с запятой. sens — чувствительность приёмника в дБ (40 = штатно).
  Если sens не указан (пусто или 0), считается 40 дБ.

Запуск:  python3 pulse_calc.py [папка]
"""

import csv
import math
import os
import sys

# --- исходные данные методички (с. 81) -------------------------------------
C = 3e8
F0 = 900e6
G_TX = 10 ** (6 / 10)      # Gизл  = 6 дБ
G_2F = 10 ** (6 / 10)      # Gпр2f = 6 дБ
G_3F = 10 ** (5 / 10)      # Gпр3f = 5 дБ
K_POT = 1e-4               # потери туда-обратно в ж/б, 40 дБ
SIG2 = 1e-5                # полупроводник, сечение рассеяния 2f, м²
SIG3 = 1e-9                # полупроводник, сечение рассеяния 3f, м²
P_CW = 4.0                 # Вт, средняя мощность в CW
P_PULSE = 240.0            # Вт, пиковая мощность в импульсном режиме
SENS_REF = 40.0            # дБ, чувствительность, которой соответствуют (1.50)-(1.51)
LAMBDA_2F = C / (2 * F0)
LAMBDA_3F = C / (3 * F0)


def dbm_to_w(level_dbm):
    """Уровень в дБм -> мощность в ваттах."""
    return 10 ** ((level_dbm - 30) / 10)


def w_to_dbm(power_w):
    """Мощность в ваттах -> уровень в дБм (формула (1.52))."""
    return 10 * math.log10(power_w * 1000)


def depth_from_2f(level_2f_dbm, p_izl):
    """Глубина залегания R из (1.50) по уровню 2f.

    R = [ (Pизл·Gизл)² · Gпр2f · λ2f² · σ2 · Kпот / ((4π)⁴ · P2f) ] ^ (1/6)
    """
    p2f = dbm_to_w(level_2f_dbm)
    num = (p_izl * G_TX) ** 2 * G_2F * LAMBDA_2F ** 2 * SIG2 * K_POT
    den = (4 * math.pi) ** 4 * p2f
    return (num / den) ** (1 / 6)


def depth_from_3f(level_3f_dbm, p_izl):
    """Глубина из (1.51) по уровню 3f — для контроля расхождения с оценкой по 2f."""
    p3f = dbm_to_w(level_3f_dbm)
    num = (p_izl * G_TX) ** 3 * G_3F * LAMBDA_3F ** 2 * SIG3 * K_POT
    den = (4 * math.pi) ** 5 * p3f
    return (num / den) ** (1 / 8)


def theory_2f(p_izl, r):
    p2 = (p_izl * G_TX) ** 2 * G_2F * LAMBDA_2F ** 2 * SIG2 * K_POT
    return w_to_dbm(p2 / ((4 * math.pi) ** 4 * r ** 6))


def theory_3f(p_izl, r):
    p3 = (p_izl * G_TX) ** 3 * G_3F * LAMBDA_3F ** 2 * SIG3 * K_POT
    return w_to_dbm(p3 / ((4 * math.pi) ** 5 * r ** 8))


def read_csv(path):
    """Читает CSV с ';' и приводит поля к float, пустые — к None."""
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            clean = {}
            for key, val in row.items():
                if key is None:
                    continue
                key = key.strip()
                val = (val or "").strip()
                if val == "":
                    clean[key] = None
                    continue
                try:
                    clean[key] = float(val)
                except ValueError:
                    clean[key] = val
            rows.append(clean)
    return rows


def corrected_level(level, sens, sens_ref=SENS_REF):
    """Приводит показание приёмника к опорной чувствительности 40 дБ.

    Чувствительность в приёмном тракте сдвигает показание: показание при S дБ
    соответствует уровню на входе, отличающемуся от расчётного на (S - 40) дБ.
    Знак сдвига определяется контрольной точкой на стенде; по умолчанию
    предполагается, что снижение чувствительности уменьшает показание
    (это следует из руководства: «Ближе к цели снижать, чтобы шкала не
    насыщалась»), т.е. L(40 дБ) = L(показание) + (40 - S).
    """
    if sens is None:
        sens = sens_ref
    return level + (sens_ref - sens)


def process_marks(path):
    rows = read_csv(path)
    if not rows:
        print(f"[метки] файл {path} не найден или пуст — таблицу 1.16 пока не заполняем")
        return []
    print("\n=== Таблица 1.16 — импульсный режим ===")
    print(f"{'№':<5}{'X, м':>7}{'Y, м':>7}{'2f, дБм':>10}{'3f, дБм':>10}"
          f"{'ΔL, дБ':>9}{'L2f(40дБ)':>11}{'h(2f), м':>10}{'h(3f), м':>10}")
    out = []
    for row in rows:
        mark = row.get("mark", "?")
        x, y = row.get("X"), row.get("Y")
        l2, l3 = row.get("L2f"), row.get("L3f")
        sens = row.get("sens")
        if l2 is None:
            continue
        c2 = corrected_level(l2, sens)
        c3 = corrected_level(l3, sens) if l3 is not None else None
        dl = (c2 - c3) if c3 is not None else None
        h2 = depth_from_2f(c2, P_PULSE)
        h3 = depth_from_3f(c3, P_PULSE) if c3 is not None else None
        verdict = ""
        if dl is not None:
            if dl > 5:
                verdict = "кандидат (2f >> 3f)"
            elif dl < 0:
                verdict = "МОМ (3f > 2f)"
            else:
                verdict = "сомнительно"
        print(f"{mark:<5}{x:>7.2f}{y:>7.2f}{l2:>10.1f}{l3:>10.1f}"
              f"{dl:>9.1f}{c2:>11.1f}{h2:>10.3f}{h3:>10.3f}   {verdict}")
        out.append((mark, x, y, l2, l3, sens, c2, c3, dl, h2, h3))
    return out


def process_dist(path, p_izl, label):
    rows = read_csv(path)
    if not rows:
        print(f"\n[{label}] файл {path} не найден или пуст — замеры по расстоянию не внесены")
        return
    print(f"\n=== Замеры по расстоянию ({label}) ===")
    print(f"{'R, м':>7}{'L2f, дБм':>11}{'L3f, дБм':>11}"
          f"{'L2f(40дБ)':>12}{'L3f(40дБ)':>12}{'теор.2f':>10}{'теор.3f':>10}")
    for row in rows:
        r = row.get("R")
        l2, l3 = row.get("L2f"), row.get("L3f")
        sens = row.get("sens")
        if r is None or l2 is None:
            continue
        c2 = corrected_level(l2, sens)
        c3 = corrected_level(l3, sens) if l3 is not None else None
        t2 = theory_2f(p_izl, r)
        t3 = theory_3f(p_izl, r)
        line = (f"{r:>7.1f}{l2:>11.1f}")
        if l3 is not None:
            line += f"{l3:>11.1f}"
        else:
            line += f"{'—':>11}"
        line += f"{c2:>12.1f}"
        line += f"{c3:>12.1f}" if c3 is not None else f"{'—':>12}"
        line += f"{t2:>10.1f}{t3:>10.1f}"
        print(line)


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(f"Папка с данными: {base}")
    print(f"Опорная чувствительность: {SENS_REF:.0f} дБ, Pизл: CW {P_CW} Вт / импульс {P_PULSE} Вт")
    print(f"lambda_2f = {LAMBDA_2F:.4f} м, lambda_3f = {LAMBDA_3F:.4f} м")
    process_marks(os.path.join(base, "pulse_marks.csv"))
    process_dist(os.path.join(base, "cw_dist.csv"), P_CW, "CW")
    process_dist(os.path.join(base, "pulse_dist.csv"), P_PULSE, "импульс")


if __name__ == "__main__":
    main()
