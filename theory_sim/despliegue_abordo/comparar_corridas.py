#!/usr/bin/env python3
"""[2026-11-19] Comparación gráfica de las corridas A BORDO de la sesión (Intercambio diagonal ×4).

Para cada corrida: trayectorias reales (OptiTrack, registradas por el lanzador) y creídas (pose a bordo, mapa + ICP), animación GIF desde
OptiTrack (10 fps, discos de los robots, estelas, distancia mínima) y series a bordo (rapidez, giro, α). Además un tablero de métricas por
modelo y una tabla CSV. Todo en despliegue_v14/registros/sesion_20261119/comparacion/.

Uso (desde theory_sim):  .venv-rl/bin/python despliegue_abordo/comparar_corridas.py [--sin-gif]
"""
import argparse
import csv
import itertools
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt                     # noqa: E402
from matplotlib import animation                    # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SES = ROOT / 'despliegue_v14' / 'registros' / 'sesion_20261119'
OUT = SES / 'comparacion'
IDA = {1: (-1.1, 1.1), 2: (1.1, 1.1), 3: (-1.1, -1.1), 4: (1.1, -1.1)}
REGRESO = {1: (1.1, -1.1), 2: (-1.1, -1.1), 3: (1.1, 1.1), 4: (-1.1, 1.1)}
# (etiqueta, modelo, configuración, metas, nota)
CORRIDAS = [
    ('diag4_alfa_2', 'V14-α', 'radio 0.23 · bloqueo 1.0 m', IDA, 'antes del arreglo de localización (r3 se perdió)'),
    ('diag4_alfa_3', 'V14-α', 'radio 0.23', REGRESO, ''),
    ('diag4_mov_1', 'V14-M', 'radio 0.23', IDA, ''),
    ('diag4_mov_v14s_2', 'V14-M', 'radio 0.10', REGRESO, ''),
    ('diag4_alfa_v14s_1', 'V14-α', 'radio 0.10', IDA, ''),
]
COL = {1: '#1f77b4', 2: '#ff7f0e', 3: '#2ca02c', 4: '#d62728'}
R_FIS = 0.18          # radio para dibujar (aprox.; el físico no está medido)


def cargar(tag):
    L = [json.loads(ln) for ln in open(SES / f'{tag}_lanzador.jsonl')]
    ot = [d for d in L if d['k'] == 'pose_ot']
    rob = {}
    for r in (1, 2, 3, 4):
        f = SES / f'{tag}_r{r}.jsonl'
        if f.exists():
            rob[r] = [json.loads(ln) for ln in open(f)]
    return ot, rob


def metricas(tag, metas, ot, rob):
    out = {}
    for r, t in rob.items():
        tk = [d for d in t if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and d.get('pose')]
        arm = next((d['t'] for d in t if d.get('que') == 'ARMADO'), None)
        lle = next((d['t'] for d in t if d.get('que') == 'LLEGO'), None)
        if not tk or arm is None:
            continue
        last, fl, giro = 0, 0, 0.0
        for i, d in enumerate(tk):
            w = (d.get('cmd') or [0, 0])[1]
            if i:
                giro += abs(math.remainder(d['pose'][2] - tk[i - 1]['pose'][2], 2 * math.pi))
            if abs(w) >= 0.2:
                s = 1 if w > 0 else -1
                fl += bool(last and s != last)
                last = s
        O = np.array([d['pos'][str(r)] for d in ot if str(r) in d['pos']])
        largo = float(np.sum(np.linalg.norm(np.diff(O, axis=0), axis=1)))
        recta = math.dist(O[0], metas[r])
        v = np.array([abs((d.get('vw') or [0])[0]) for d in tk])
        dur = (lle or tk[-1]['t']) - arm
        al = np.array([float(d.get('alfa', np.nan)) for d in tk], float)
        out[r] = dict(llego=lle is not None, tiempo=dur, recorrido=largo / recta, giro=math.degrees(giro), inv_min=60 * fl / dur,
                      parado=100 * float(np.mean(v < 0.02)), escudo=100 * float(np.mean([d.get('cat') == 'ESCUDO' for d in tk])),
                      error_ot=math.dist(O[-1], metas[r]), alfa_med=float(np.nanmedian(al)))
    mins = {}
    for d in ot:
        for k, x in d['distancias'].items():
            mins[k] = min(mins.get(k, math.inf), x)
    return out, mins


def fig_trayectorias(tag, modelo, conf, metas, ot, rob, mapa, ax=None):
    propio = ax is None
    if propio:
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
    ax.scatter(mapa[:, 0], mapa[:, 1], s=0.6, c='0.7')
    for r in sorted(rob):
        O = np.array([d['pos'][str(r)] for d in ot if str(r) in d['pos']])
        B = np.array([d['pose'][:2] for d in rob[r] if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and d.get('pose')])
        ax.plot(O[:, 0], O[:, 1], '-', c=COL[r], lw=2.2, label=f'r{r} real')
        if len(B):
            ax.plot(B[:, 0], B[:, 1], ':', c=COL[r], lw=1.2)
        ax.plot(*O[0], 'o', c=COL[r], ms=7, mfc='white', mew=2)
        ax.plot(*metas[r], 'x', c=COL[r], ms=10, mew=2.5)
    ax.set_aspect('equal'); ax.set_xlim(-2.1, 2.1); ax.set_ylim(-2.1, 2.1); ax.grid(alpha=.3)
    ax.set_title(f'{modelo} · {conf}\n{tag}', fontsize=9)
    if propio:
        ax.legend(fontsize=7, loc='upper right', title='— real (OptiTrack) · ⋯ creída · ○ inicio · × meta', title_fontsize=7)
        fig.tight_layout()
        fig.savefig(OUT / f'{tag}_trayectorias.png', dpi=110)
        plt.close(fig)


def gif(tag, modelo, conf, metas, ot, mapa, fps=10):
    t0 = ot[0]['t']
    T = np.array([d['t'] - t0 for d in ot])
    marcas = np.arange(0, T[-1], 1.0 / fps)
    idx = np.searchsorted(T, marcas)
    idx = idx[idx < len(ot)]
    rob = sorted({int(k) for d in ot for k in d['pos']})
    fig, ax = plt.subplots(figsize=(5.2, 5.2))
    ax.scatter(mapa[:, 0], mapa[:, 1], s=0.5, c='0.75')
    for r in rob:
        ax.plot(*metas[r], 'x', c=COL[r], ms=9, mew=2)
    ax.set_aspect('equal'); ax.set_xlim(-2.1, 2.1); ax.set_ylim(-2.1, 2.1); ax.grid(alpha=.3)
    estelas = {r: ax.plot([], [], '-', c=COL[r], lw=1.5)[0] for r in rob}
    discos = {r: plt.Circle((9, 9), R_FIS, color=COL[r], alpha=.55) for r in rob}
    for c in discos.values():
        ax.add_patch(c)
    etq = {r: ax.text(9, 9, str(r), ha='center', va='center', fontsize=8, color='white', weight='bold') for r in rob}
    txt = ax.text(-2.0, 1.95, '', fontsize=8, va='top')
    ax.set_title(f'{modelo} · {conf} — {tag}', fontsize=8)
    hist = {r: [] for r in rob}

    def paso(k):
        d = ot[idx[k]]
        for r in rob:
            p = d['pos'].get(str(r))
            if p:
                hist[r].append(p)
                discos[r].center = p
                etq[r].set_position(p)
                H = np.array(hist[r])
                estelas[r].set_data(H[:, 0], H[:, 1])
        dm = min(d['distancias'].values()) if d['distancias'] else float('nan')
        txt.set_text('t = %4.1f s   separación mínima %.2f m' % (marcas[k], dm))
        return list(estelas.values()) + list(discos.values()) + [txt]

    an = animation.FuncAnimation(fig, paso, frames=len(idx), blit=False)
    an.save(OUT / f'{tag}.gif', writer=animation.PillowWriter(fps=fps), dpi=80)
    plt.close(fig)


def series(tag, modelo, conf, rob):
    fig, axs = plt.subplots(3, 1, figsize=(8, 6.5), sharex=True)
    for r, t in sorted(rob.items()):
        tk = [d for d in t if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and d.get('pose')]
        if not tk:
            continue
        t0 = tk[0]['t']
        tt = [d['t'] - t0 for d in tk]
        axs[0].plot(tt, [(d.get('vw') or [0, 0])[0] for d in tk], c=COL[r], lw=1, label=f'r{r}')
        axs[1].plot(tt, [(d.get('cmd') or [0, 0])[1] for d in tk], c=COL[r], lw=1)
        axs[2].plot(tt, [float(d.get('alfa', np.nan)) for d in tk], c=COL[r], lw=1)
    axs[0].set_ylabel('v medida (m/s)'); axs[1].set_ylabel('ω mandada (rad/s)'); axs[2].set_ylabel('α')
    axs[2].set_xlabel('s desde el armado (cada robot)')
    for a in axs:
        a.grid(alpha=.3)
    axs[0].legend(fontsize=7, ncol=4)
    axs[0].set_title(f'{modelo} · {conf} — {tag}', fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / f'{tag}_series.png', dpi=100)
    plt.close(fig)


def tablero(res):
    claves = [('tiempo', 'tiempo a la meta (s)'), ('recorrido', 'recorrido / línea recta'), ('giro', 'giro total (°)'),
              ('inv_min', 'inversiones de giro / min'), ('parado', 'tiempo parado (%)'), ('error_ot', 'error final real (m)')]
    fig, axs = plt.subplots(2, 4, figsize=(15, 7))
    axs = axs.ravel()
    nombres = [f"{m}\n{c}" for (_, m, c, _, _) in CORRIDAS]
    for i, (k, tit) in enumerate(claves):
        ax = axs[i]
        for j, (tag, *_rest) in enumerate(CORRIDAS):
            vals = [res[tag]['robots'][r][k] for r in sorted(res[tag]['robots'])]
            ax.bar(j, np.median(vals), color='0.85', edgecolor='0.4')
            for r, v in zip(sorted(res[tag]['robots']), vals):
                ax.plot(j + (r - 2.5) * 0.12, v, 'o', c=COL[r], ms=5)
        ax.set_xticks(range(len(CORRIDAS))); ax.set_xticklabels(nombres, fontsize=6.5); ax.set_title(tit, fontsize=9); ax.grid(axis='y', alpha=.3)
    ax = axs[6]
    for j, (tag, *_rest) in enumerate(CORRIDAS):
        ax.bar(j, min(res[tag]['minimas'].values()), color='0.85', edgecolor='0.4')
    ax.axhline(0.41, ls='--', c='r', lw=1)
    ax.text(len(CORRIDAS) - .5, 0.42, '0.41 m: estacionados sin tocarse', fontsize=6, ha='right', color='r')
    ax.set_xticks(range(len(CORRIDAS))); ax.set_xticklabels(nombres, fontsize=6.5); ax.set_title('separación mínima entre centros (m)', fontsize=9)
    ax.grid(axis='y', alpha=.3)
    axs[7].axis('off')
    axs[7].text(0, 0.95, 'Barra = mediana de los 4 robots\nPuntos = cada robot (r1 azul, r2 naranja,\nr3 verde, r4 rojo)\n\n'
                'Una corrida por configuración:\ncomparación descriptiva.\n\nIda y regreso del Intercambio\ndiagonal ×4, todo a bordo\n'
                '(pose por mapa + ICP; OptiTrack\nsólo inicio, rescate y medición).', fontsize=8, va='top')
    fig.suptitle('Intercambio diagonal ×4 a bordo — comparación de modelos y configuraciones (2026-11-19)', fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / 'tablero_metricas.png', dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sin-gif', action='store_true')
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    mapa = np.load(ROOT / 'arena_loc' / 'mapa_arena_20261119.npz')['puntos']
    res = {}
    fig, axs = plt.subplots(1, len(CORRIDAS), figsize=(4.2 * len(CORRIDAS), 4.6))
    for j, (tag, modelo, conf, metas, nota) in enumerate(CORRIDAS):
        ot, rob = cargar(tag)
        m, mins = metricas(tag, metas, ot, rob)
        res[tag] = dict(modelo=modelo, conf=conf, nota=nota, robots=m, minimas=mins)
        fig_trayectorias(tag, modelo, conf, metas, ot, rob, mapa)
        fig_trayectorias(tag, modelo, conf, metas, ot, rob, mapa, ax=axs[j])
        series(tag, modelo, conf, rob)
        if not a.sin_gif:
            gif(tag, modelo, conf, metas, ot, mapa)
        print(tag, 'listo')
    fig.tight_layout()
    fig.savefig(OUT / 'trayectorias_todas.png', dpi=100)
    plt.close(fig)
    tablero(res)
    with open(OUT / 'metricas.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['corrida', 'modelo', 'configuración', 'robot', 'llegó', 'tiempo_s', 'recorrido_x', 'giro_grados', 'inversiones_min',
                    'parado_pct', 'escudo_pct', 'error_final_ot_m', 'alfa_mediana', 'sep_min_corrida_m'])
        for tag, d in res.items():
            for r, x in sorted(d['robots'].items()):
                w.writerow([tag, d['modelo'], d['conf'], r, x['llego'], round(x['tiempo'], 1), round(x['recorrido'], 2), round(x['giro']),
                            round(x['inv_min'], 1), round(x['parado']), round(x['escudo']), round(x['error_ot'], 3), round(x['alfa_med'], 2),
                            round(min(d['minimas'].values()), 3)])
    json.dump(res, open(OUT / 'metricas.json', 'w'), indent=1, ensure_ascii=False)
    print('salida:', OUT)


if __name__ == '__main__':
    main()
