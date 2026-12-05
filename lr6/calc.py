import math

# ---------- Исходные данные (методичка, ЛР №6) ----------
c = 3e8
f0 = 900e6
G_izl = 10 ** (6/10)      # 6 дБ, передающая антенна
G_pr2 = 10 ** (6/10)      # 6 дБ, приём на 2f
G_pr3 = 10 ** (5/10)      # 5 дБ, приём на 3f
lam_f  = c / f0
lam_2f = c / (2 * f0)
lam_3f = c / (3 * f0)
K_pot  = 1e-4             # 40 дБ «туда-обратно» через ж/б
sigma_pp = (1e-5, 1e-9)   # полупроводник: сигма_2, сигма_3
sigma_mom = (1e-9, 1e-8)  # МОМ-контакт: сигма_2, сигма_3

print('=== Домашнее задание, п.1. Длины волн при f0 = 900 МГц ===')
print(f'lambda_f   = {lam_f*100:.2f} см ({lam_f:.4f} м)')
print(f'lambda_2f  = {lam_2f*100:.2f} см ({lam_2f:.4f} м)')
print(f'lambda_3f  = {lam_3f*100:.2f} см ({lam_3f:.4f} м)')
print()

def P2f(P_izl, sig2, R):
    return ((P_izl * G_izl)**2) * G_pr2 * lam_2f**2 * sig2 / ((4*math.pi)**4 * R**6) * K_pot

def P3f(P_izl, sig3, R):
    return ((P_izl * G_izl)**3) * G_pr3 * lam_3f**2 * sig3 / ((4*math.pi)**5 * R**8) * K_pot

def L(P):  # Вт -> дБм
    return 10 * math.log10(P * 1000)

Rs = [0.1, 0.2, 0.3, 0.4, 0.5]
for mode, P_izl in [('CW (непрерывный), P = 4 Вт', 4.0), ('Импульсный, P_имп = 240 Вт', 240.0)]:
    print(f'=== {mode} — полупроводниковая закладка ===')
    print(' R, м |  P2f, Вт   | L2f, дБм |  P3f, Вт   | L3f, дБм | L2f-L3f, дБ')
    for R in Rs:
        p2, p3 = P2f(P_izl, sigma_pp[0], R), P3f(P_izl, sigma_pp[1], R)
        print(f' {R:.1f}  | {p2:.3e} | {L(p2):8.2f} | {p3:.3e} | {L(p3):8.2f} | {L(p2)-L(p3):+.2f}')
    print()

print('=== Ложный МОМ-отражатель (стык арматуры) ===')
for mode, P_izl in [('CW (непрерывный), P = 4 Вт', 4.0), ('Импульсный, P_имп = 240 Вт', 240.0)]:
    R = 0.1
    p2, p3 = P2f(P_izl, sigma_mom[0], R), P3f(P_izl, sigma_mom[1], R)
    print(f'{mode}, R = 0.1 м:')
    print(f'   L2f = {L(p2):.2f} дБм ;  L3f = {L(p3):.2f} дБм ;  L3f-L2f = {L(p3)-L(p2):+.2f} дБ')
print()
print('=== МОМ для всех R (для графиков) ===')
for mode, P_izl in [('CW', 4.0), ('Имп.', 240.0)]:
    print(mode)
    for R in Rs:
        p2, p3 = P2f(P_izl, sigma_mom[0], R), P3f(P_izl, sigma_mom[1], R)
        print(f' R={R}: L2f={L(p2):8.2f}  L3f={L(p3):8.2f}')
