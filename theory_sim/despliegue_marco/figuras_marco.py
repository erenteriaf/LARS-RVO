#!/usr/bin/env python3
"""[§129] Figuras del estudio del marco común a partir de los .analisis.json de analizar_sim (primarios y secundarios).
Uso: .venv-rl/bin/python -m despliegue_marco.figuras_marco resultados/sim_148_primarios.analisis.json [resultados/sim_148_secundarios.analisis.json]
Salida: despliegue_marco/resultados/fig_*.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

AQUI = Path(__file__).resolve().parent
PLAN = ['V15a', 'B1', 'B1h', 'ORCA', 'AVOCADO', 'BBPSO']
COL = {'M15': '#3b6ea5', 'MN': '#d08c2a', 'M0': '#8a8a8a'}


def barras(B, clave, titulo, archivo, ylabel, marcos=('M15', 'MN'), plan=PLAN, escala=1.0):
    fig, ax = plt.subplots(figsize=(9, 3.6))
    x = np.arange(len(plan))
    w = 0.8 / len(marcos)
    for k, mc in enumerate(marcos):
        ys = [B.get('%s|%s' % (p, mc), {}).get(clave, np.nan) * escala for p in plan]
        ax.bar(x + (k - (len(marcos) - 1) / 2) * w, ys, w, label=mc, color=COL[mc])
        for xi, y in zip(x, ys):
            if np.isfinite(y):
                ax.text(xi + (k - (len(marcos) - 1) / 2) * w, y, ('%.2f' % y) if escala == 1 else ('%.1f' % y), ha='center', va='bottom',
                        fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(plan)
    ax.set_ylabel(ylabel)
    ax.set_title(titulo, fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    ax.spines[['top', 'right']].set_visible(False)
    fig.tight_layout()
    fig.savefig(AQUI / 'resultados' / archivo, dpi=150)
    plt.close(fig)


def bosque(filas, archivo, titulo):
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(filas) + 1.0))
    for i, (et, d, lo, hi) in enumerate(filas):
        ax.plot([lo, hi], [i, i], color='#333')
        ax.plot(d, i, 'o', color='#333')
    ax.axvline(0, color='#999', lw=0.8)
    ax.set_yticks(range(len(filas)))
    ax.set_yticklabels([f[0] for f in filas], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel('diferencia pareada de éxito real (IC 97.5 %)')
    ax.set_title(titulo, fontsize=10)
    ax.spines[['top', 'right']].set_visible(False)
    fig.tight_layout()
    fig.savefig(AQUI / 'resultados' / archivo, dpi=150)
    plt.close(fig)


def main(rutas):
    P = json.loads(Path(rutas[0]).read_text())
    B = dict(P['brazos'])
    S = json.loads(Path(rutas[1]).read_text()) if len(rutas) > 1 else None
    if S:
        B.update(S['brazos'])
    barras(B, 'exito_real', 'Éxito real del episodio (todos llegan, sin contacto)', 'fig1_exito.png', 'fracción')
    barras(B, 'contactos', 'Episodios con contacto', 'fig2_contactos.png', '%', escala=100.0)
    barras(B, 'T_restringido', 'Tiempo medio de llegada restringido a T_max (s)', 'fig3_tiempo.png', 's')
    filas = [('V15a − %s | %s' % (r['comparador'], r['marco']), r['d_exito'], *r['ic_exito']) for r in P['primarias']]
    bosque(filas, 'fig4_primarias.png', 'Comparaciones primarias')
    sec = [r for r in P['secundarias'] + (S['secundarias'] if S else []) if r['tipo'] in ('aporte RL', 'N13 sin RL − comparador',
                                                                                        'sensibilidad al marco')]
    vistos, filas2 = set(), []
    for r in sec:
        k = (r['a'], r['b'])
        if k in vistos:
            continue
        vistos.add(k)
        filas2.append(('%s − %s' % (r['a'], r['b']), *r['exito_real']))
    bosque(filas2, 'fig5_secundarias.png', 'Secundarias: aporte del RL, N13 frente a comparadores y sensibilidad al marco')
    if S:
        barras(B, 'exito_real', 'Éxito real: literal, reajustado y puro', 'fig6_secundarios.png', 'fracción', marcos=('M15', 'MN', 'M0'),
               plan=['B1', 'ORCA', 'AVOCADO', 'BBPSO', 'ORCA_R', 'AVOCADO_R', 'BBPSO_R'])
    print('figuras en', AQUI / 'resultados')


if __name__ == '__main__':
    main(sys.argv[1:])
