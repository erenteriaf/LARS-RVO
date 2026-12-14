#!/usr/bin/env python3
"""arena_loc: simulación de lazo cerrado (criterio N1 de findings §AAAAAA-74).

Planta diferencial con la pose VERDADERA; la odometría tiene error de escala lineal (3 %) y de giro (5 %) y ruido; el LIDAR sintético
(360 rayos, ~7.5 Hz, girado 180° como en los SWAN, ruido 1 cm, ~45 % de rayos sin retorno) ve una arena medida (3.94 × 3.94 m),
cubos de 0.60 m en las esquinas y un obstáculo central (robot4). El robot sólo conoce la odometría y los barridos; arranca con una
pista de rumbo con error de ±30°. Éxito = el navegador declara LLEGO y la pose VERDADERA está a ≤ 0.05 m de la meta.

Uso (desde theory_sim/):  .venv-rl/bin/python -m arena_loc.simulacion [--n 100] [--semilla 740]
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from .geometria import Arena, componer, puntos_de_barrido, wrap
from .localizador import LocalizadorArena
from .navegador import Navegador

AQUI = Path(__file__).resolve().parent
T_BL = (0.0, 0.0, math.pi)


def segmentos_escena(W=3.94, H=3.94, cubo=0.60, centro=True):
    segs = []

    def caja(x0, y0, x1, y1):
        segs.extend([((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))])

    caja(-W / 2, -H / 2, W / 2, H / 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            # cubo pegado a la esquina pero girado 45° (como en la arena octogonal de 2026-11-11: cara diagonal)
            cx, cy = sx * (W / 2 - 0.25), sy * (H / 2 - 0.25)
            a = (cx - sx * 0.35, cy), (cx, cy - sy * 0.35)
            segs.append(a)
    if centro:
        for k in range(12):                                # robot4 como polígono de radio 0.23
            a0, a1 = 2 * math.pi * k / 12, 2 * math.pi * (k + 1) / 12
            segs.append(((0.23 * math.cos(a0), 0.23 * math.sin(a0)), (0.23 * math.cos(a1), 0.23 * math.sin(a1))))
    return np.array(segs, float)


def lanzar(pose, segs, rng, n=360, rmax=6.0, ruido=0.01, p_hueco=0.45):
    """rangos en el marco del LÁSER (girado 180° respecto a la base)."""
    lx, ly, lth = componer(pose, T_BL)
    ang = -math.pi + np.arange(n) * (2 * math.pi / n)
    d = np.stack([np.cos(ang + lth), np.sin(ang + lth)], 1)
    p, q = segs[:, 0], segs[:, 1]
    e = q - p
    o = np.array([lx, ly])
    # o + t d = p + u e
    den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]
    w = p[None] - o
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (w[..., 0] * e[None, :, 1] - w[..., 1] * e[None, :, 0]) / den
        u = (w[..., 0] * d[:, None, 1] - w[..., 1] * d[:, None, 0]) / den
    t = np.where((np.abs(den) > 1e-12) & (u >= 0) & (u <= 1) & (t > 0), t, np.inf)
    r = t.min(1)
    r = r + rng.normal(0, ruido, n)
    r[(rng.random(n) < p_hueco) | (r > rmax)] = np.nan
    return [None if not np.isfinite(x) else float(x) for x in r], float(ang[0]), float(2 * math.pi / n)


def episodio(rng, arena_real, arena_robot, segs, meta, dt=0.05, t_max=120.0, v_max=0.20, w_max=1.2):
    a = arena_real
    while True:
        x = np.array([rng.uniform(-a.W / 2 + 0.4, a.W / 2 - 0.4), rng.uniform(-a.H / 2 + 0.4, a.H / 2 - 0.4), rng.uniform(-math.pi, math.pi)])
        if math.hypot(x[0], x[1]) > 0.6:
            break
    odom = np.zeros(3)
    esc_v, esc_w = 1 + rng.normal(0, 0.03), 1 + rng.normal(0, 0.05)
    loc = LocalizadorArena(arena_robot)
    nav = Navegador(arena_robot, v_max=v_max, w_max=w_max)
    meta = nav.fijar_meta(meta)
    t, t_scan, v, w = 0.0, 0.0, 0.0, 0.0
    n_ok = 0
    err_loc = []
    while t < t_max:
        if t >= t_scan:
            t_scan += 1 / 7.5
            rr, a0, da = lanzar(x, segs, rng)
            pts, _ = puntos_de_barrido(rr, a0, da, T_BL)
            if not loc.listo:
                r = loc.iniciar_global(pts, odom, rumbo_pista=x[2] + rng.uniform(-math.radians(30), math.radians(30)))
                if not r['ok']:
                    t += dt
                    continue
            else:
                loc.barrido(pts, odom)
            n_ok += 1
        if loc.listo:
            pe = loc.pose(odom)
            err_loc.append(math.hypot(pe[0] - x[0], pe[1] - x[1]))
            v, w, est = nav.mando(pe, loc.confiable())
            if est == 'LLEGO':
                return dict(ok=math.hypot(x[0] - meta[0], x[1] - meta[1]) <= 0.05, e_real=math.hypot(x[0] - meta[0], x[1] - meta[1]),
                            t=t, err_loc_med=float(np.median(err_loc)), err_loc_max=float(np.max(err_loc)), llego=True)
        # planta verdadera (unicycle exacto) y odometría con error de escala y ruido
        x = componer(x, _arco(v * dt, w * dt))
        odom = componer(odom, _arco(v * dt * esc_v + rng.normal(0, 2e-4), w * dt * esc_w + rng.normal(0, 1e-3)))
        t += dt
    return dict(ok=False, e_real=math.hypot(x[0] - meta[0], x[1] - meta[1]), t=t, err_loc_med=float(np.median(err_loc)) if err_loc else None,
                err_loc_max=float(np.max(err_loc)) if err_loc else None, llego=False)


def _arco(ds, dth):
    if abs(dth) < 1e-9:
        return np.array([ds, 0.0, 0.0])
    r = ds / dth
    return np.array([r * math.sin(dth), r * (1 - math.cos(dth)), dth])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=100)
    ap.add_argument('--semilla', type=int, default=740)
    ap.add_argument('--arena-robot', type=float, default=3.94, help='lado que usa el robot (la real es 3.94)')
    a = ap.parse_args(argv)
    rng = np.random.default_rng(a.semilla)
    real = Arena(3.94, 3.94)
    segs = segmentos_escena()
    res = []
    for i in range(a.n):
        while True:
            m = np.array([rng.uniform(-1.6, 1.6), rng.uniform(-1.6, 1.6)])
            if math.hypot(*m) > 0.6:
                break
        r = episodio(rng, real, Arena(a.arena_robot, a.arena_robot), segs, m)
        res.append(r)
    ok = np.array([r['ok'] for r in res])
    e = np.array([r['e_real'] for r in res])
    out = dict(n=a.n, semilla=a.semilla, exito=float(ok.mean()), llegadas=int(sum(r['llego'] for r in res)),
               e_real_mediana=float(np.median(e)), e_real_p95=float(np.percentile(e, 95)), e_real_max=float(e.max()),
               t_mediana=float(np.median([r['t'] for r in res])),
               err_loc_mediana=float(np.median([r['err_loc_med'] for r in res if r['err_loc_med'] is not None])),
               err_loc_max=float(np.max([r['err_loc_max'] for r in res if r['err_loc_max'] is not None])),
               N1_pasa=bool(ok.mean() >= 0.95))
    (AQUI / 'resultados').mkdir(exist_ok=True)
    json.dump(dict(resumen=out, episodios=res), open(AQUI / 'resultados' / ('simulacion_N1_%d.json' % a.semilla), 'w'), indent=1)
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main()
