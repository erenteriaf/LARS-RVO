#!/usr/bin/env python3
"""V14 (F5, revisión 2026-11-15): ¿en qué orden temporal entrega el driver los rayos del LaserScan? Adaptación del guion del revisor
(deskew.py) a los registros de prueba_frenado.py (`--tipo giro`, idealmente a 1.2 rad/s, con paredes/cajas a 1–2 m).

Cada barrido tomado GIRANDO (|ω_odom| >= --w-min, |v| < 0.03) se lleva al marco de odometría de tres formas y se compara con el
barrido QUIETO más cercano en el tiempo (|v| < 0.005, |ω| < 0.02, a <= 10 s; normalmente los de antes de armar):
  adelante   rayo i en t_s + i·ti          (lo que supone V14 por defecto)
  invertida  rayo i en t_s + (n − 1 − i)·ti (`--rayos-invertidos` en controlador_v14.py)
  mitad      todos en t_s + (n/2)·ti        (sin desrotar)
Métrica: mediana de la distancia de cada punto al punto más cercano del barrido quieto. Pose de cada rayo: odometría interpolada
(x, y, θ desenrollado) a su instante. Láser -> base: yaw = --laser-yaw del registro (180° en los SWAN), sin traslación.

DECISIÓN (entre adelante e invertida, por pares): «adelante» si es mejor en >= 60 % de los barridos y su mediana es menor -> no
hacer nada; «invertida» con el mismo criterio
-> lanzar los controladores con --rayos-invertidos (y repetir esta prueba con la opción para confirmar); cualquier otro resultado
-> NO CONCLUYENTE: repetir el giro a 1.2 rad/s con más estructura cerca y no correr RL a ω alta hasta resolverlo.
Uso:  orden_rayos.py registro_giro.jsonl [--w-min 0.5]
"""
import argparse
import json
import math

import numpy as np
from scipy.spatial import cKDTree


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('registro')
    ap.add_argument('--w-min', type=float, default=0.5)
    a = ap.parse_args()
    R = [json.loads(l) for l in open(a.registro)]
    ini = next(r for r in R if r['k'] == 'inicio')
    ly = math.radians(ini['args'].get('laser_yaw', 180.0))
    od = np.array([[r['t_adq'], r['p'][0], r['p'][1], r['p'][2], r['v'], r['w']] for r in R if r['k'] == 'odom'])
    od = od[np.argsort(od[:, 0])]
    th = np.unwrap(od[:, 3])
    sc = [r for r in R if r['k'] == 'barrido']

    def pose(ts):
        return np.stack([np.interp(ts, od[:, 0], od[:, 1]), np.interp(ts, od[:, 0], od[:, 2]), np.interp(ts, od[:, 0], th)], 1)

    def twist(t):
        i = int(np.clip(np.searchsorted(od[:, 0], t), 0, len(od) - 1))
        return od[i, 4], od[i, 5]

    def nube(s, ts):
        r = np.array([np.nan if x is None else x for x in s['ranges']], float)
        n = len(r)
        ang = s['a0'] + np.arange(n) * s['da'] + ly
        ok = np.isfinite(r) & (r > 0.15) & (r < 4.0)
        P = pose(ts)
        lx, ly_ = r * np.cos(ang), r * np.sin(ang)
        px = P[:, 0] + np.cos(P[:, 2]) * lx - np.sin(P[:, 2]) * ly_
        py = P[:, 1] + np.sin(P[:, 2]) * lx + np.cos(P[:, 2]) * ly_
        return np.stack([px[ok], py[ok]], 1)

    quietos, girando = [], []
    for s in sc:
        n, ti, t0 = len(s['ranges']), float(s['ti']), s['t_adq']
        v0, w0 = twist(t0)
        v1, w1 = twist(t0 + n * ti)
        if max(abs(v0), abs(v1)) < 0.005 and max(abs(w0), abs(w1)) < 0.02:
            quietos.append((t0, cKDTree(nube(s, np.full(n, t0)))))
        elif min(abs(w0), abs(w1)) >= a.w_min and max(abs(v0), abs(v1)) < 0.03:
            girando.append(s)
    res = {'adelante': [], 'invertida': [], 'mitad': []}
    for s in girando:
        if not quietos:
            break
        t0 = s['t_adq']
        ref = min(quietos, key=lambda q: abs(q[0] - t0))
        if abs(ref[0] - t0) > 10.0:
            continue
        n, ti = len(s['ranges']), float(s['ti'])
        k = np.arange(n)
        for nom, ts in (('adelante', t0 + k * ti), ('invertida', t0 + (n - 1 - k) * ti), ('mitad', np.full(n, t0 + n / 2 * ti))):
            d, _ = ref[1].query(nube(s, ts))
            res[nom].append(float(np.median(d)))
    m = len(res['adelante'])
    out = dict(barridos_girando=m, barridos_quietos=len(quietos), w_min=a.w_min)
    if m:
        for nom, x in res.items():
            gana = sum(1 for i in range(m) if x[i] == min(res[q][i] for q in res))
            out[nom] = dict(mediana_m=round(float(np.median(x)), 4), gana=gana)
        # la decisión es entre «adelante» e «invertida» (por pares); «mitad» es diagnóstico: si gana, el desfase temporal entre
        # odometría y barrido (reloj, latencias) domina sobre el orden de los rayos
        ga = sum(1 for i in range(m) if res['adelante'][i] < res['invertida'][i])
        out['adelante_mejor_que_invertida'] = '%d de %d' % (ga, m)
        ma, mi = np.median(res['adelante']), np.median(res['invertida'])
        if ga >= 0.6 * m and ma < mi:
            out['decision'] = 'ADELANTE: orden supuesto por V14 correcto (no usar --rayos-invertidos)'
        elif m - ga >= 0.6 * m and mi < ma:
            out['decision'] = 'INVERTIDA: lanzar los controladores con --rayos-invertidos y repetir esta prueba para confirmarlo'
        else:
            out['decision'] = 'NO CONCLUYENTE (adelante mejor en %d de %d): repetir a 1.2 rad/s con estructura a 1–2 m' % (ga, m)
        if min(res, key=lambda q: np.median(res[q])) == 'mitad':
            out['aviso'] = ('«mitad» (sin desrotar) queda mejor que ambos: hay un desfase temporal odometría–barrido; revisar '
                            '--desfase-reloj y latencias antes de fiarse de la desrotación')
    else:
        out['decision'] = 'NO CONCLUYENTE: no hay barridos girando a |ω| >= %.2f con un barrido quieto a <= 10 s' % a.w_min
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
