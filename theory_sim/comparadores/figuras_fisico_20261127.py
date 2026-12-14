#!/usr/bin/env python3
"""[2026-11-29, findings §AAAAAA-128] Figuras del reporte físico del 2026-11-27 (serie corta `ser_*`).
Lee comparadores/resultados/fisico_20261127/{metricas.json, ot_ser.npz, reproduccion_atasco.json, sim_diagonal4.json}.
Uso: SWAN_SESION=sesion_20261127 .venv-rl/bin/python -m comparadores.figuras_fisico_20261127
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('SWAN_SESION', 'sesion_20261127')
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from comparadores import analisis_serie_20261127 as AS  # noqa: E402

OUT = AS.OUT
COL = {1: '#2a78d6', 2: '#eb6834', 3: '#1baf7a', 4: '#eda100'}      # paleta de referencia, orden fijo (robot 1–4)
MRK = {1: 'o', 2: 's', 3: '^', 4: 'D'}
TXT, TXT2, GRID, SURF = '#0b0b0b', '#52514e', '#e4e3df', '#fcfcfb'
NOMBRE = {'ser_AVOCADOL_1': 'AVOCADOL_1 (regreso; r2 quieto)', 'ser_BBPSOL_1': 'BBPSOL_1 (ida)', 'ser_ORCAL_1': 'ORCAL_1 (regreso)',
          'ser_AVOCADOL_2': 'AVOCADOL_2 (ida)', 'ser_BBPSOL_2': 'BBPSOL_2 (regreso)'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': GRID, 'axes.labelcolor': TXT2, 'xtick.color': TXT2, 'ytick.color': TXT2,
                     'axes.titlecolor': TXT, 'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF,
                     'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False})


def cargar():
    R = json.loads((OUT / 'metricas.json').read_text())
    Z = np.load(OUT / 'ot_ser.npz')
    OT = {}
    for k in Z.files:
        tag, r = k.rsplit('__r', 1)
        OT.setdefault(tag, {})[int(r)] = Z[k]
    return R, OT


def fig_trayectorias(R, OT, mapa):
    fig, axs = plt.subplots(2, 3, figsize=(12, 8.2))
    for ax, c in zip(axs.flat, R):
        tag = c['tag']
        ax.scatter(mapa[:, 0], mapa[:, 1], s=1, color='#b8b7b1', lw=0)
        for r, v in c['robots'].items():
            r = int(r)
            O = OT[tag][r]
            O = O[(O[:, 0] >= c['t_arranque']) & (O[:, 0] <= c['t_fin'])]
            ax.plot(O[:, 1], O[:, 2], color=COL[r], lw=1.4, label='r%d (σ %.2g)' % (r, v['sigma']))
            ax.plot(O[0, 1], O[0, 2], marker=MRK[r], ms=8, mfc='white', mec=COL[r], mew=2)
            ax.plot(O[-1, 1], O[-1, 2], marker=MRK[r], ms=8, color=COL[r], mec='white', mew=1.5)
            g = v['meta']
            ax.plot(*g, marker='x', ms=10, color=COL[r], mew=2.2)
            circ = plt.Circle(g, AS.LLEGA, fill=False, ls=':', color=COL[r], lw=1)
            ax.add_patch(circ)
        n = sum(v['llega_015'] for v in c['robots'].values())
        ax.set_title('%s — llegan %d/4, huella mín %.2f m' % (NOMBRE[tag], n, c['huella_min']), fontsize=9)
        ax.set_aspect('equal')
        ax.set_xlim(-2.1, 2.1)
        ax.set_ylim(-2.1, 2.1)
        ax.grid(color=GRID, lw=0.6)
    axs.flat[-1].axis('off')
    h, l = axs.flat[0].get_legend_handles_labels()
    axs.flat[-1].legend(h, ['robot %d' % k for k in (1, 2, 3, 4)], loc='upper left', fontsize=10, title='OptiTrack, 90 s')
    axs.flat[-1].text(0.0, 0.45, '○ hueco = salida   ● relleno = posición final\n× = meta (círculo punteado: 0.15 m)\n'
                      'gris = mapa a bordo (paredes y cajas)', transform=axs.flat[-1].transAxes, color=TXT2, fontsize=9, va='top')
    fig.suptitle('Trayectorias medidas con OptiTrack, serie corta del 2026-11-27 (Intercambio diagonal ×4)', color=TXT)
    fig.tight_layout()
    fig.savefig(OUT / 'fig1_trayectorias.png', dpi=150)
    plt.close(fig)


def fig_distancia(R, OT):
    fig, axs = plt.subplots(1, 5, figsize=(15, 3.4), sharey=True)
    for ax, c in zip(axs, R):
        tag = c['tag']
        for r, v in c['robots'].items():
            r = int(r)
            O = OT[tag][r]
            O = O[(O[:, 0] >= c['t_arranque']) & (O[:, 0] <= c['t_fin'])][::12]
            t = O[:, 0] - c['t0_comun']
            d = np.hypot(O[:, 1] - v['meta'][0], O[:, 2] - v['meta'][1])
            ax.plot(t, d, color=COL[r], lw=1.6, label='r%d' % r)
        ax.axhline(AS.LLEGA, color=TXT2, lw=0.8, ls=':')
        ax.set_title(NOMBRE[tag], fontsize=9)
        ax.set_xlabel('s desde el primer movimiento')
        ax.grid(color=GRID, lw=0.6)
        ax.set_xlim(-5, 95)
    axs[0].set_ylabel('distancia a la meta (m)')
    axs[0].legend(loc='lower left')
    fig.tight_layout()
    fig.savefig(OUT / 'fig2_distancia_meta.png', dpi=150)
    plt.close(fig)


def fig_tiempo(R):
    """barras por robot: fracción del tiempo de navegación detenido girando en sitio / detenido sin girar / frenado por el relevo."""
    filas = []
    for c in R:
        for r, v in c['robots'].items():
            if v.get('frac_detenido') is None:
                continue
            filas.append(('%s r%s' % (c['tag'].replace('ser_', ''), r), v['frac_giro_sitio'], v['frac_detenido'] - v['frac_giro_sitio'],
                          v.get('relevo_frac_en_cero_por_vencido') or 0.0))
    fig, ax = plt.subplots(figsize=(11, 3.8))
    x = np.arange(len(filas))
    g = np.array([f[1] for f in filas])
    q = np.array([f[2] for f in filas])
    z = np.array([f[3] for f in filas])
    ax.bar(x, g, 0.7, color='#2a78d6', label='v = 0 girando en sitio (|ω| ≥ 0.2), mando del método')
    ax.bar(x, q, 0.7, bottom=g + 0.004, color='#eb6834', label='v = 0 sin girar, mando del método')
    ax.bar(x, z, 0.7, bottom=g + q + 0.008, color='#b8b7b1', hatch='///', edgecolor='white',
           label='relevo a bordo publicó 0 por mando vencido (> 0.25 s)')
    ax.set_xticks(x)
    ax.set_xticklabels([f[0] for f in filas], rotation=60, ha='right', fontsize=8)
    ax.set_ylabel('fracción del tiempo navegando')
    ax.set_ylim(0, 1)
    ax.grid(axis='y', color=GRID, lw=0.6)
    ax.legend(loc='upper right', fontsize=8)
    ax.set_title('Tiempo detenido por robot (registro a bordo, ticks ARMADO antes de llegar)')
    fig.tight_layout()
    fig.savefig(OUT / 'fig3_tiempo_detenido.png', dpi=150)
    plt.close(fig)


def fig_computo(R):
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.4))
    met = ['AVOCADOL', 'ORCAL', 'BBPSOL']
    for k, (campo, tit) in enumerate([('computo_ms', 'cómputo a bordo por tick (ms): p50 ● y p95 ▲'),
                                      ('periodo_ms', 'periodo real del ciclo (ms): p50 ● y p95 ▲')]):
        ax = axs[k]
        for i, m in enumerate(met):
            for c in R:
                if c['brazo'] != m:
                    continue
                for r, v in c['robots'].items():
                    if v.get(campo + '_p50') is None:
                        continue
                    jit = (int(r) - 2.5) * 0.08
                    ax.plot(i + jit, v[campo + '_p50'], 'o', color=COL[int(r)], ms=6)
                    ax.plot(i + jit, v[campo + '_p95'], '^', color=COL[int(r)], ms=6, mfc='white', mew=1.5)
        ax.set_xticks(range(3))
        ax.set_xticklabels(met)
        ax.set_title(tit, fontsize=9)
        ax.grid(axis='y', color=GRID, lw=0.6)
        if campo == 'periodo_ms':
            ax.axhline(100, color=TXT2, lw=0.8, ls=':')
            ax.axhline(50, color=TXT2, lw=0.8, ls='--')
            ax.text(2.45, 52, 'DD-AVOCADO hardware: 50 ms', fontsize=7, color=TXT2, ha='right', va='bottom')
            ax.text(2.45, 102, 'diseño común: 100 ms', fontsize=7, color=TXT2, ha='right', va='bottom')
    h = [plt.Line2D([], [], marker='o', ls='', color=COL[r], label='r%d' % r) for r in (1, 2, 3, 4)]
    axs[0].legend(handles=h, loc='upper left', fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / 'fig4_computo_periodo.png', dpi=150)
    plt.close(fig)


def fig_contrafactual():
    D = json.loads((OUT / 'reproduccion_atasco.json').read_text())['resumen']
    var = [('giro_que_desaparece_sin_fant', 'sin pistas fantasma\n(prerregistrado)'), ('giro_que_desaparece_sin_estr', 'sin paredes\nni cajas'),
           ('giro_que_desaparece_recip', 'robots reales\ncomo recíprocos'), ('giro_que_desaparece_sin_pistas', 'sin ninguna\npista')]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    claves = sorted(D)
    for j, (k, lab) in enumerate(var):
        vals = [D[c][k] for c in claves if D[c].get(k) is not None]
        ax.plot(np.full(len(vals), j) + np.linspace(-0.2, 0.2, len(vals)), vals, 'o', color='#2a78d6', ms=5)
        ax.plot([j - 0.28, j + 0.28], [np.median(vals)] * 2, color=TXT, lw=2)
    ax.set_xticks(range(len(var)))
    ax.set_xticklabels([v[1] for v in var], fontsize=8)
    ax.set_ylabel('ticks de giro en sitio que\ndesaparecen (fracción)')
    ax.set_ylim(-0.03, 1)
    ax.grid(axis='y', color=GRID, lw=0.6)
    ax.set_title('Reproducción fuera de línea de ORCA/AVOCADO (11 robots-corrida; fidelidad 99–100 %): ¿qué quita el giro?', fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / 'fig5_contrafactual_atasco.png', dpi=150)
    plt.close(fig)


def fig_sim_vs_fisico(R):
    S = json.loads((OUT / 'sim_diagonal4.json').read_text())
    met = ['ORCAL', 'AVOCADOL', 'BBPSOL']
    fis = {}
    for m in met:
        rec = [v for c in R if c['brazo'] == m for r, v in c['robots'].items() if v.get('registro_a_bordo')]
        fis[m] = (sum(v['llega_015'] for v in rec), len(rec))
    fig, ax = plt.subplots(figsize=(8, 3.4))
    series = [('lidar', 'sim. LIDAR simulado', '#2a78d6'), ('oraculo_real', 'sim. percepción perfecta', '#eb6834')]
    w = 0.25
    for k, (p, lab, col) in enumerate(series):
        vals = [S['%s|%s' % (m, p)]['resumen']['robots_llegan'] for m in met]
        ax.bar(np.arange(3) + (k - 1) * w, vals, w - 0.02, color=col, label=lab + ' (20 semillas)')
    vals = [fis[m][0] / fis[m][1] for m in met]
    ax.bar(np.arange(3) + w, vals, w - 0.02, color='#1baf7a', label='físico 2026-11-27')
    for i, m in enumerate(met):
        ax.text(i + w, vals[i] + 0.02, '%d/%d' % fis[m], ha='center', fontsize=8, color=TXT)
    ax.set_xticks(range(3))
    ax.set_xticklabels(met)
    ax.set_ylabel('robots que llegan (fracción)')
    ax.set_ylim(0, 1)
    ax.grid(axis='y', color=GRID, lw=0.6)
    ax.legend(fontsize=8, loc='upper left')
    ax.set_title('Misma escena en simulación (mismo código) y en físico — exploratorio', fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / 'fig6_sim_vs_fisico.png', dpi=150)
    plt.close(fig)


def main():
    R, OT = cargar()
    mapa = np.load(RAIZ / 'arena_loc' / 'mapa_arena_20261119b.npz')['puntos']
    fig_trayectorias(R, OT, mapa)
    fig_distancia(R, OT)
    fig_tiempo(R)
    fig_computo(R)
    fig_contrafactual()
    fig_sim_vs_fisico(R)
    print('figuras en', OUT)


if __name__ == '__main__':
    main()
