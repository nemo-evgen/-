#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ЛР6 — общая физическая модель нелинейного локатора.

Единый источник правды для create_report.py, pulse_calc.py и diagnose_marks.py.
Все константы — из методички (Манохин, ЛР1–6, ЛР6, с. 81–83, формулы 1.50–1.53).

Смысл величин:
  P2f = (Pизл·Gизл)² · Gпр2f · λ2f² · σ₂ · Kпот / ((4π)⁴ · R⁶)   (1.50)
  P3f = (Pизл·Gизл)³ · Gпр3f · λ3f² · σ₃ · Kпот / ((4π)⁵ · R⁸)   (1.51)
  L   = 10·lg(P·1000) [дБм]                                          (1.52)

Отсюда два важных свойства, которые использует диагностика:
  • P2f ∝ R⁻⁶,  P3f ∝ R⁻⁸  → отношение P3f/P2f ∝ R⁻², т.е. по паре
    уровней (2f, 3f) расстояние R и отношение σ₃/σ₂ определяются совместно;
  • при неизменной геометрии переход CW → Pulse сдвигает уровень 2f на
    20·lg(240/4) = +35,56 дБ, а уровень 3f — на 30·lg(240/4) = +53,34 дБ
    (мощность входит в N-ю гармонику в степени N, поэтому коэффициент
    равен 10·N, а не 10).
"""

import math

# --- исходные данные методички ---------------------------------------------
C = 3e8                       # скорость света, м/с
F0 = 900e6                    # частота зондирования, Гц
G_TX = 10 ** (6 / 10)         # Gизл  = 6 дБ  → 3,981
G_2F = 10 ** (6 / 10)         # Gпр2f = 6 дБ  → 3,981
G_3F = 10 ** (5 / 10)         # Gпр3f = 5 дБ  → 3,162
K_POT = 1e-4                  # затухание в ж/б 40 дБ на путь туда-обратно
SIG2_SEMI = 1e-5              # σ₂ полупроводника, м²
SIG3_SEMI = 1e-9              # σ₃ полупроводника, м²
SIG2_MOM = 1e-9               # σ₂ МОМ-контакта, м²
SIG3_MOM = 1e-8               # σ₃ МОМ-контакта, м²
P_CW = 4.0                    # средняя мощность в CW, Вт
P_PULSE = 240.0               # пиковая мощность в импульсном режиме, Вт
SENS_REF = 40.0               # дБ: чувствительность, которой соответствуют (1.50)/(1.51)

LAMBDA_2F = C / (2 * F0)      # 0,1667 м
LAMBDA_3F = C / (3 * F0)      # 0,1111 м
LAMBDA_F = C / F0             # 0,3333 м

WALL_T = 0.30                 # м, толщина стены по методичке
SCALE_TOP = 0.0               # дБм, верх шкалы анализатора стенда


# --- переводы единиц ---------------------------------------------------------
def dbm_to_w(level_dbm):
    """Уровень в дБм → мощность в ваттах."""
    return 10 ** ((level_dbm - 30) / 10)


def w_to_dbm(power_w):
    """Мощность в ваттах → уровень в дБм по (1.52)."""
    return 10 * math.log10(power_w * 1000)


# --- приведение показания к опорной чувствительности -------------------------
# Калибровка поправки на чувствительность по контрольной точке стенда.
# Заполняется автоматически из lr6/sens_control.csv (одна метка, 40 дБ и
# 30 дБ). Пока точка не измерена, поправка не применяется и все приведённые
# в отчёте метки сняты при 40 дБ, то есть поправка равна нулю.
SENS_CALIB = None          # (sens_ref, level_ref, sens_other, level_other)
SENS_SLOPE = None          # измеренный коэффициент k = ΔL/ΔS, дБ/дБ


def set_sens_slope(slope):
    """Задать измеренный коэффициент пересчёта k = ΔL/ΔS.

    k — число дБ, на которое меняется показание приёмника при изменении
    его чувствительности на 1 дБ. Методичка (с. 85) реализует чувствительность
    как входной аттенюатор, то есть k = 1; измеренное значение уточняет
    модель по контрольной точке стенда.
    """
    global SENS_SLOPE
    SENS_SLOPE = slope
    return slope


def set_sens_calibration(sens_ref, level_ref, sens_other, level_other):
    """Задать контрольную точку: показание одной метки при двух чувствительностях.

    Из неё вычисляется коэффициент пересчёта: на сколько дБ меняется
    показание при изменении чувствительности на 1 дБ.
    """
    global SENS_CALIB
    if sens_other is None or level_other is None:
        SENS_CALIB = None
        return None
    dsens = sens_ref - sens_other
    if abs(dsens) < 1e-9:
        SENS_CALIB = None
        return None
    SENS_CALIB = (sens_ref, level_ref, sens_other, level_other)
    return (level_ref - level_other) / dsens


def sens_calibration_slope(sens_ref=SENS_REF):
    """Коэффициент пересчёта, дБ показания на 1 дБ чувствительности.

    Возвращает None, если контрольная точка не измерена.
    """
    if SENS_SLOPE is not None:
        return SENS_SLOPE
    if SENS_CALIB is None:
        return None
    s_ref, l_ref, s_other, l_other = SENS_CALIB
    dsens = s_ref - s_other
    if abs(dsens) < 1e-9:
        return None
    return (l_ref - l_other) / dsens


def corrected_level(level, sens, sens_ref=SENS_REF):
    """Привести показание приёмника к опорной чувствительности 40 дБ.

    Чувствительность в приёмном тракте реализована как входной аттенюатор
    (методичка, с. 85: «вводит ослабление входного аттенюатора (снижает
    чувствительность приемника)»). Поэтому снижение чувствительности на
    Δ дБ уменьшает показание ровно на Δ дБ, и обратный переход даёт

        L(40 дБ) = L(показание) + (40 − S).

    Если контрольная точка измерена (см. set_sens_calibration), вместо
    единичного коэффициента используется измеренный: L(40 дБ) =
    L(показание) + (40 − S)·k, где k = ΔL/ΔS по контрольной точке.

    ЗНАК И ВЕЛИЧИНУ СДВИГА ПОДТВЕРЖДАЕТ контрольная точка на стенде
    (одна метка, 40 дБ и 30 дБ). Все метки, приведённые в отчёте до её
    измерения, сняты при 40 дБ, поэтому на них поправка равна нулю.
    """
    if sens is None:
        sens = sens_ref
    slope = sens_calibration_slope(sens_ref)
    if slope is None:
        slope = 1.0
    return level + (sens_ref - sens) * slope


def sens_shift_db(level_at_40, level_at_other, sens_other):
    """Сдвиг показания, измеренный контрольной точкой (дБ).

    Возвращает поправку, которую надо прибавить к показанию при sens_other,
    чтобы привести его к 40 дБ. Если контрольная точка недоступна,
    возвращается None.
    """
    if level_at_40 is None or level_at_other is None:
        return None
    return (level_at_40 - level_at_other) + (sens_ref_placeholder())


def sens_ref_placeholder():
    """Заглушка: контрольная точка не измерена — поправка не определена."""
    return float('nan')


# --- инверсия уравнений методички -------------------------------------------
def depth_from_2f(level_2f_dbm, p_izl, sigma2=SIG2_SEMI):
    """Глубина R из (1.50) по уровню 2f."""
    p2f = dbm_to_w(level_2f_dbm)
    num = (p_izl * G_TX) ** 2 * G_2F * LAMBDA_2F ** 2 * sigma2 * K_POT
    return (num / ((4 * math.pi) ** 4 * p2f)) ** (1 / 6)


def depth_from_3f(level_3f_dbm, p_izl, sigma3=SIG3_SEMI):
    """Глубина R из (1.51) по уровню 3f — контрольная оценка."""
    p3f = dbm_to_w(level_3f_dbm)
    num = (p_izl * G_TX) ** 3 * G_3F * LAMBDA_3F ** 2 * sigma3 * K_POT
    return (num / ((4 * math.pi) ** 5 * p3f)) ** (1 / 8)


def theory_2f(p_izl, r, sigma2=SIG2_SEMI):
    """Расчётный уровень 2f по (1.50)."""
    p2 = (p_izl * G_TX) ** 2 * G_2F * LAMBDA_2F ** 2 * sigma2 * K_POT
    return w_to_dbm(p2 / ((4 * math.pi) ** 4 * r ** 6))


def theory_3f(p_izl, r, sigma3=SIG3_SEMI):
    """Расчётный уровень 3f по (1.51)."""
    p3 = (p_izl * G_TX) ** 3 * G_3F * LAMBDA_3F ** 2 * sigma3 * K_POT
    return w_to_dbm(p3 / ((4 * math.pi) ** 5 * r ** 8))


# --- переходы между режимами и их следствия ---------------------------------
def mode_shift_db(p_from, p_to, harmonic):
    """Сдвиг уровня гармоники при неизменной геометрии, дБ.

    Для N-й гармоники P ∝ (Pизл)ᴺ, поэтому сдвиг = 10·N·lg(P_to/P_from).
    harmonic = 2 или 3.
    """
    return 10 * harmonic * math.log10(p_to / p_from)


def stand_off_ratio(shift_db, harmonic, p_from, p_to):
    """Отношение расстояний R(CW) ÷ R(Pulse) из измеренного сдвига.

    P_Nf ∝ R^-(2N+2), поэтому сдвиг уровня из-за изменения расстояния равен
    −10·(2N+2)·lg(R_cw/R_pl). Отсюда

        R_cw/R_pl = 10^( (L_изм − L_модель) / (10·(2N+2)) ).
    """
    excess = shift_db - mode_shift_db(p_from, p_to, harmonic)
    return 10 ** (excess / (10 * (2 * harmonic + 2)))


def sigma_from_level(level_dbm, r, p_izl, harmonic, k_pot=K_POT):
    """Нелинейное эффективное сечение рассеяния по уровню и расстоянию R.

    Обратная задача к (1.50)/(1.51): при известном R (например, из подгонки
    кривой L(R), то есть независимо от σ) уровень однозначно задаёт σ.
    Для 2f:  σ₂ = P₂f·(4π)⁴·R⁶ / ((Pизл·Gизл)²·Gпр2f·λ2f²·Kпот)
    Для 3f:  σ₃ = P₃f·(4π)⁵·R⁸ / ((Pизл·Gизл)³·Gпр3f·λ3f²·Kпот)
    """
    p = dbm_to_w(level_dbm)
    if harmonic == 2:
        num = p * (4 * math.pi) ** 4 * r ** 6
        den = (p_izl * G_TX) ** 2 * G_2F * LAMBDA_2F ** 2 * k_pot
    else:
        num = p * (4 * math.pi) ** 5 * r ** 8
        den = (p_izl * G_TX) ** 3 * G_3F * LAMBDA_3F ** 2 * k_pot
    return num / den


def implied_sigma3(depth_2f, depth_3f, sigma3_ref=SIG3_SEMI):
    """σ₃, дающая согласованность глубин по 2f и по 3f.

    P3f = C·σ₃/R⁸ ⇒ при R = depth_2f требуется σ₃ = σ₃_справочн·(R₂/R₃)⁸.
    """
    return sigma3_ref * (depth_2f / depth_3f) ** 8


def in_wall(depth, wall_t=WALL_T):
    """Глубина укладывается в толщину стены."""
    return 0.0 <= depth <= wall_t


def fmt(value, digits=2):
    """Форматирование с запятой в качестве десятичного разделителя."""
    if value is None:
        return '—'
    return f'{value:.{digits}f}'.replace('.', ',')
