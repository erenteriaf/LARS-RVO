#!/usr/bin/env python3
"""[v15, 2026-11-27] Prioridad de cada robot a lo largo de cada corrida física (pedido del usuario: «anotar la prioridad que tenían los
robots en cierto momento»). Por corrida escribe <ses>/<TAG>_prioridades.csv con una fila por tick a bordo (10 Hz):
  t_s (desde el primer ARMADO), robot, sigma (asignada), sigma_ef (efectiva: decae tras 6 s de bloqueo), estado, x_ot, y_ot, rumbo_ot
  (OptiTrack al mismo instante, alineado por UTC como analizar_arena_v15), x_bordo, y_bordo (pose creída), v, w (mando enviado).
Uso (theory_sim, SWAN_SESION=sesion_20261127):  .venv-rl/bin/python despliegue_v15/exportar_prioridades.py TAG [TAG ...]
"""
import csv
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import analizar_arena_v15 as AA  # noqa: E402
from analisis_arena import corrida_20261119 as SUP  # noqa: E402


def exportar(tag):
    ses = Path(SUP.SES)
    L = [json.loads(ln) for ln in open(ses / ('%s_lanzador.jsonl' % tag))]
    arr = next(d for d in L if d['k'] == 'arranque')
    plan = arr['plan'] if isinstance(arr['plan'], list) else json.loads(arr['plan'])
    sig = {p['robot']: float(p.get('sigma', 0.5)) for p in plan}
    off_lap = arr['utc'] - arr['t']
    OT = AA.leer_ot(str(SUP.CSV_OT), arr['t'] - 5, arr['t'] + 400, SUP.CAL)
    filas, t0 = [], None
    for r in sig:
        f = ses / ('%s_r%d.jsonl' % (tag, r))
        if not f.exists():
            continue
        T = [json.loads(ln) for ln in open(f)]
        ini = next(d for d in T if 'run' in d and 'mono' in d)
        off_rob = datetime.fromisoformat(ini['utc']).timestamp() - ini['mono']
        for d in T:
            if d.get('k') != 'tick':
                continue
            tl = d['t'] + off_rob - off_lap
            ot = (math.nan, math.nan, math.nan)
            if r in OT and len(OT[r]) > 1:
                A = OT[r]
                i = min(max(int(np.searchsorted(A[:, 0], tl)), 0), len(A) - 1)
                ot = (A[i, 1], A[i, 2], math.degrees(A[i, 3]))
            pose = d.get('pose') or [math.nan] * 3
            u = d.get('u') or [math.nan, math.nan]
            filas.append([tl, r, sig[r], d.get('sigma_ef'), d.get('estado'), *ot, pose[0], pose[1], u[0], u[1]])
            if d.get('estado') == 'ARMADO':
                t0 = tl if t0 is None else min(t0, tl)
    t0 = t0 if t0 is not None else min(f[0] for f in filas)
    filas.sort(key=lambda f: (f[0], f[1]))
    sal = ses / ('%s_prioridades.csv' % tag)
    with open(sal, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['t_s', 'robot', 'sigma', 'sigma_ef', 'estado', 'x_ot', 'y_ot', 'rumbo_ot', 'x_bordo', 'y_bordo', 'v', 'w'])
        for f in filas:
            w.writerow([round(f[0] - t0, 2)] + [f[1], f[2], f[3], f[4]] + [None if isinstance(x, float) and math.isnan(x) else round(x, 4)
                                                                         for x in f[5:]])
    return sal, len(filas)


if __name__ == '__main__':
    for t in sys.argv[1:]:
        print(*exportar(t))
