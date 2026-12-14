#!/usr/bin/env python3
"""[2026-11-19] Construye el mapa de la arena (marco de OptiTrack) con barridos QUIETOS de los registros de la sesión y lo valida contra
OptiTrack con registros NO usados para construirlo (giros y tramos en movimiento), reproduciendo arena_loc.mapa_icp.FuenteMapa.

Uso (desde theory_sim):  .venv-rl/bin/python despliegue_abordo/mapa_20261119.py
Salidas: arena_loc/mapa_arena_20261119.npz, despliegue_v14/registros/sesion_20261119/mapa_arena.png, validación en pantalla.
"""
import bisect
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from arena_loc.mapa_icp import FuenteMapa, construir_mapa  # noqa: E402

SES = ROOT / 'despliegue_v14' / 'registros' / 'sesion_20261119'
DESFASE = {1: -3.3, 2: -1.04, 3: -1.84, 4: -2.9}
CONSTRUIR = {'repos_r2_r2.jsonl': 2, 'repos_r3_r3.jsonl': 3, 'repos_r4.jsonl': 4, 'r1_recta_cal.jsonl': 1, 'r2_recta_cal.jsonl': 2,
             'r3_recta_cal.jsonl': 3, 'r4_recta_cal.jsonl': 4}
VALIDAR = {'r1_giro_rayos.jsonl': 1, 'r2_giro_rayos.jsonl': 2}
MASCARAS = [(0.02, 1.52, 0.30), (0.0, -1.39, 0.30), (1.39, 0.03, 0.30)]   # robots estacionados en la banda exterior


def cargar(f):
    ticks, scans = [], []
    for ln in open(SES / f):
        d = json.loads(ln)
        if d.get('k') == 'tick' and isinstance(d.get('ot'), dict) and d['ot'].get('x') is not None:
            ticks.append(d)
        elif d.get('k') == 'barrido':
            scans.append(d)
    return ticks, scans


def ot_en(ticks, t, r):
    tt = [x['t'] for x in ticks]
    i = bisect.bisect_left(tt, t)
    if i <= 0 or i >= len(tt):
        return None, None
    a, b = ticks[i - 1]['ot'], ticks[i]['ot']
    quieto = math.hypot(b['x'] - a['x'], b['y'] - a['y']) < 0.005 and abs(b['rumbo_cuerpo'] - a['rumbo_cuerpo']) < 0.01
    w = (t - ticks[i - 1]['t']) / max(1e-6, ticks[i]['t'] - ticks[i - 1]['t'])
    th = a['rumbo_cuerpo'] + w * math.remainder(b['rumbo_cuerpo'] - a['rumbo_cuerpo'], 2 * math.pi)
    return np.array([a['x'] + w * (b['x'] - a['x']), a['y'] + w * (b['y'] - a['y']), th + math.radians(DESFASE[r])]), quieto


def puntos_base(s):
    rr = np.array([np.nan if v is None else v for v in s['ranges']], float)
    a = s['a0'] + np.arange(len(rr)) * s['da'] + math.pi
    ok = np.isfinite(rr) & (rr >= .30) & (rr <= 8.)
    return np.column_stack([rr[ok] * np.cos(a[ok]), rr[ok] * np.sin(a[ok])])


def main():
    nubes = []
    for f, r in CONSTRUIR.items():
        ticks, scans = cargar(f)
        for s in scans:
            p, quieto = ot_en(ticks, s['t_adq'], r)
            if p is None or not quieto:
                continue
            P = puntos_base(s)
            c, sn = math.cos(p[2]), math.sin(p[2])
            nubes.append(np.column_stack([p[0] + c * P[:, 0] - sn * P[:, 1], p[1] + sn * P[:, 0] + c * P[:, 1]]))
    M = construir_mapa(nubes, mascaras=MASCARAS)
    out = ROOT / 'arena_loc' / 'mapa_arena_20261119.npz'
    np.savez(out, puntos=M, nota=np.array('marco OptiTrack; barridos quietos 2026-11-19; interior |x|,|y|<1.25 vacío'))
    print('mapa: %d barridos, %d puntos -> %s' % (len(nubes), len(M), out.relative_to(ROOT)))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(M[:, 0], M[:, 1], s=1)
    ax.set_aspect('equal'); ax.grid(True); ax.set_title('mapa de la arena (marco OptiTrack), %d puntos' % len(M))
    fig.savefig(SES / 'mapa_arena.png', dpi=90)
    # ---------- validación: reproducir FuenteMapa con odometría por rayo aproximada (interpolada entre T_odom_base y _fin)
    for f, r in {**VALIDAR, **CONSTRUIR}.items():
        ticks, scans = cargar(f)
        if not scans:
            continue
        p0, _ = ot_en(ticks, scans[0]['t_adq'], r)
        k = 0
        while p0 is None and k < len(scans) - 1:
            k += 1
            p0, _ = ot_en(ticks, scans[k]['t_adq'], r)
        if p0 is None:
            continue
        F = FuenteMapa(M, p0, True)
        err, ok, mov = [], 0, 0
        for s in scans[k:]:
            N = len(s['ranges'])
            P = np.linspace(np.array(s['T_odom_base']), np.array(s['T_odom_base_fin']), N)
            info = F.barrido(dict(ranges=[math.nan if v is None else v for v in s['ranges']], a0=s['a0'], da=s['da'], t_acq=s['t_adq']),
                             P, (0.0, 0.0, math.pi))
            g, quieto = ot_en(ticks, s['t_adq'], r)
            if g is None:
                continue
            mov += (not quieto)
            if info['ok']:
                ok += 1
                err.append((math.hypot(F.x[0] - g[0], F.x[1] - g[1]), abs(math.degrees(math.remainder(F.x[2] - g[2], 2 * math.pi)))))
        e = np.array(err) if err else np.zeros((0, 2))
        tag = 'VALIDACIÓN' if f in VALIDAR else 'construcción'
        est = ((np.median(e[:, 0]), np.percentile(e[:, 0], 95), np.median(e[:, 1]), np.percentile(e[:, 1], 95))
               if len(e) else (math.nan,) * 4)
        print('%-12s %-22s r%d barridos %3d (en movimiento %3d) corregidos %3d | error pos med %.3f p95 %.3f m | rumbo med %.1f p95 %.1f°' % (
            (tag, f, r, len(scans) - k, mov, ok) + tuple(est)))


if __name__ == '__main__':
    main()
