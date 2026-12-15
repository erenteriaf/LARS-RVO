"""Exploratory figure: arrival time per robot by planner, physical series of 11 Dec 2026 (main set).
Black bar: mean arrival capped at 90 s (not arriving counts as 90 s). Dashed: same measure in simulation (149 M, 4-robot swap)."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import os
R = Path(os.environ.get('LARS_RES') or Path(__file__).resolve().parents[2] / 'despliegue_marco3/resultados/fisico_m3/sesion_20261211')
d = json.load(open(R / 'comparacion_metodos.json'))
B = ['V15a|M15', 'AVOCADO_A|MN', 'BBPSO_A|MN', 'ORCA_A|MN']
COL = {'V15a|M15': '#257de0', 'ORCA_A|MN': '#f47230', 'AVOCADO_A|MN': '#00b894', 'BBPSO_A|MN': '#f2a600'}
ETQ = {'V15a|M15': 'V15a (LARS)', 'ORCA_A|MN': 'ORCA_A', 'AVOCADO_A|MN': 'AVOCADO_A', 'BBPSO_A|MN': 'BBPSO_A'}
TXT, TXT2, GRID = '#1f1f1f', '#6b6b6b', '#e6e6e6'
rng = np.random.default_rng(3)
fig, ax = plt.subplots(figsize=(8.4, 3.6), dpi=200)
for i, b in enumerate(B):
    y = len(B) - 1 - i
    cs = [c for c in d['corridas'] if c['brazo'] == b ]
    T = [r['T'] for c in cs for r in c['robots'].values()]
    lle = [t for t in T if t is not None and t <= 90]
    no = len(T) - len(lle)
    ax.scatter(lle, y + rng.uniform(-0.18, 0.18, len(lle)), s=26, color=COL[b], edgecolor='white', linewidth=0.8, zorder=3)
    if no:
        ax.scatter([93.0], [y], s=30, facecolor='white', edgecolor=COL[b], linewidth=1.4, zorder=3)
        ax.text(95.2, y, '×%d' % no, va='center', fontsize=8, color=TXT)
    med = d['conjuntos']['principal']['brazos'][b]['T_restr']
    ax.plot([med, med], [y - 0.32, y + 0.32], color=TXT, linewidth=2, zorder=4)
    s = d['sim_gui4'][b]['T_restr']
    ax.plot([s, s], [y - 0.32, y + 0.32], color=TXT2, linewidth=1.2, linestyle=(0, (2, 2)), zorder=2)
    ax.text(-2, y, '%s\n%d runs · %d robots' % (ETQ[b], len(cs), len(T)), ha='right', va='center', fontsize=8.5, color=TXT)
ax.set_yticks([]); ax.set_xlim(0, 100); ax.set_ylim(-0.6, len(B) - 0.25)
ax.set_xticks([0, 15, 30, 45, 60, 75, 90]); ax.tick_params(colors=TXT2, labelsize=8, length=0)
ax.axvline(90, color=GRID, linewidth=1, zorder=1)
for x in (15, 30, 45, 60, 75): ax.axvline(x, color=GRID, linewidth=0.6, zorder=0)
for s in ax.spines.values(): s.set_visible(False)
ax.set_xlabel('arrival time per robot (s, from arming, on-board clock)', fontsize=8.5, color=TXT2)
ax.text(93, len(B) - 0.5, 'not arrived\nwithin 90 s', ha='center', va='bottom', fontsize=7, color=TXT2)
fig.text(0.30, 0.02, '▌ mean arrival capped at 90 s, arena (not arriving counts as 90 s)\n┆ same measure in simulation, 4-robot swap (149 M)',
         fontsize=7.5, color=TXT2)
fig.subplots_adjust(left=0.30, right=0.98, top=0.95, bottom=0.27)
fig.savefig(R / 'figs/arrival_by_planner.png'); print('ok')
