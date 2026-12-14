#!/usr/bin/env python3
"""[2026-11-19 ~22:30] Mapa de la arena ACTUAL (las cajas de abajo se quitaron y se pusieron tablas diagonales en las cuatro esquinas después
del mapa de las 17:30; findings §AAAAAA-100). Barridos quietos ANTES de armar de r1, r2 y r4 en las corridas a bordo de la noche, con la pose de
OptiTrack que el lanzador dio como pose inicial; se tapan los otros robots (discos en sus poses iniciales). r3 no se usa (desfase lateral de
~7 cm entre su barrido y su cuerpo de Motive). Salida: arena_loc/mapa_arena_20261119b.npz + figura.
Uso (desde theory_sim): .venv-rl/bin/python despliegue_abordo/mapa_20261119b.py"""
import json, math, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from arena_loc.mapa_icp import construir_mapa  # noqa: E402
SES = ROOT / 'despliegue_v14' / 'registros' / 'sesion_20261119'
CORRIDAS = ('diag4_alfa_3', 'diag4_mov_1', 'diag4_mov_v14s_2', 'diag4_alfa_v14s_1')
ROBOTS = (1, 2, 4)


def nubes():
    out = []
    for tag in CORRIDAS:
        L = [json.loads(l) for l in open(SES / f'{tag}_lanzador.jsonl')]
        ini = [d for d in L if d['k'] == 'arranque'][0]['inicio']
        for r in ROBOTS:
            t = [json.loads(l) for l in open(SES / f'{tag}_r{r}.jsonl')]
            arm = next(d['t'] for d in t if d.get('que') == 'ARMADO')
            x, y, th, _ = ini[str(r)]
            otros = [(ini[k][0], ini[k][1], 0.30) for k in ini if k != str(r)]
            for s in [d for d in t if d.get('k') == 'barrido' and d['t'] < arm]:
                rr = np.array([np.nan if v is None else v for v in s['ranges']], float)
                a = s['a0'] + np.arange(len(rr)) * s['da'] + math.pi + th
                ok = np.isfinite(rr) & (rr >= 0.22) & (rr <= 6.)
                P = np.column_stack([x + rr[ok] * np.cos(a[ok]), y + rr[ok] * np.sin(a[ok])])
                for (mx, my, mr) in otros:
                    P = P[np.hypot(P[:, 0] - mx, P[:, 1] - my) > mr]
                out.append(P)
    return out


if __name__ == '__main__':
    N = nubes()
    M = construir_mapa(N, interior=1.15, min_hits=4)
    np.savez(ROOT / 'arena_loc' / 'mapa_arena_20261119b.npz', puntos=M,
             nota=np.array('arena actual 22:30: sin cajas abajo, tablas diagonales en las esquinas; r1 r2 r4 quietos, pose OptiTrack'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(M[:, 0], M[:, 1], s=1)
    ax.set_aspect('equal'); ax.grid(True); ax.set_title('mapa arena actual (b): %d puntos de %d barridos' % (len(M), len(N)))
    fig.savefig(SES / 'mapa_arena_b.png', dpi=90)
    print('mapa b: %d barridos -> %d puntos' % (len(N), len(M)))
