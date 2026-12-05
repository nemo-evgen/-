import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent

plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

c = 3e8; f0 = 900e6
G_izl = 10**(6/10); G_pr2 = 10**(6/10); G_pr3 = 10**(5/10)
lam2 = c/(2*f0); lam3 = c/(3*f0); K = 1e-4

def P2f(Pi, s2, R): return ((Pi*G_izl)**2)*G_pr2*lam2**2*s2/((4*np.pi)**4*R**6)*K
def P3f(Pi, s3, R): return ((Pi*G_izl)**3)*G_pr3*lam3**2*s3/((4*np.pi)**5*R**8)*K
def L(P): return 10*np.log10(P*1000)

R = np.linspace(0.05, 1.5, 400)
sp2, sp3 = 1e-5, 1e-9          # полупроводник
sm2, sm3 = 1e-9, 1e-8          # МОМ

for name, Pi, tag in [('Непрерывный режим (CW), P = 4 Вт', 4.0, 'CW'),
                      ('Импульсный режим, P_имп = 240 Вт', 240.0, 'импульсный')]:
    fig, ax = plt.subplots(figsize=(9, 5.6), dpi=150)
    ax.plot(R, L(P2f(Pi, sp2, R)), 'g-',  lw=2, label='2f (1800 МГц), полупроводник')
    ax.plot(R, L(P3f(Pi, sp3, R)), 'g--', lw=2, label='3f (2700 МГц), полупроводник')
    ax.plot(R, L(P2f(Pi, sm2, R)), 'r-',  lw=2, label='2f (1800 МГц), МОМ-контакт')
    ax.plot(R, L(P3f(Pi, sm3, R)), 'r--', lw=2, label='3f (2700 МГц), МОМ-контакт')
    ax.axhline(-110, color='k', ls=':', lw=1.2, label='Порог собственных шумов (−110 дБм)')
    ax.set_xlabel('Расстояние от антенны до объекта R, м')
    ax.set_ylabel('Уровень принимаемого сигнала L, дБм')
    ax.set_title(f'Расчётные зависимости уровня гармоник от расстояния\n{name}')
    ax.set_xlim(0, 1.5); ax.set_ylim(-140, 20)
    ax.grid(True, alpha=0.4)
    ax.legend(loc='lower left', fontsize=8)
    fig.tight_layout()
    out = BASE / f'графики_теория_{tag}.png'
    fig.savefig(out); plt.close(fig)
    print('saved', out)
