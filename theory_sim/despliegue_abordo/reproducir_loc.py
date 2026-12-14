#!/usr/bin/env python3
"""Reproduce la localización a bordo (FuenteMapa) con los barridos registrados de una corrida y la compara con OptiTrack.
Uso: reproducir_loc.py MAPA.npz TAG [TAG ...]  (desde theory_sim)"""
import json, math, sys
import numpy as np
sys.path.insert(0, '.'); sys.path.insert(0, 'despliegue_abordo')
from arena_loc.mapa_icp import FuenteMapa
import error_localizacion as EL
D = "despliegue_v14/registros/sesion_20261119/"
mapa = np.load(sys.argv[1])['puntos']
for tag in sys.argv[2:]:
    L = [json.loads(l) for l in open(D + tag + "_lanzador.jsonl")]
    ini = [d for d in L if d['k'] == 'arranque'][0]['inicio']
    fila = []
    for r in (1, 2, 3, 4):
        To, Po, Tb, Pb, tk = EL.serie(tag, r)
        off = EL.alinear(To, Po, Tb, Pb)
        t = [json.loads(l) for l in open(D + f"{tag}_r{r}.jsonl")]
        sc = [d for d in t if d.get('k') == 'barrido']
        F = FuenteMapa(mapa, ini[str(r)][:3], True)
        err = []
        for s in sc:
            N = len(s['ranges'])
            P = np.linspace(np.array(s['T_odom_base']), np.array(s['T_odom_base_fin']), N)
            F.barrido(dict(ranges=[math.nan if v is None else v for v in s['ranges']], a0=s['a0'], da=s['da'], t_acq=s['t_adq']),
                      P, (0, 0, math.pi))
            x = np.interp(s['t_adq'] + off, To, Po[:, 0], left=np.nan, right=np.nan)
            y = np.interp(s['t_adq'] + off, To, Po[:, 1], left=np.nan, right=np.nan)
            if np.isfinite(x):
                err.append(math.hypot(F.x[0] - x, F.x[1] - y))
        e = np.array(err)
        fila.append(f"r{r} med {np.median(e)*100:.0f} p95 {np.percentile(e,95)*100:.0f} máx {e.max()*100:.0f} cm ({F.stats['corregidos']}/{F.stats['barridos']})")
    print(f"{tag}: " + ' | '.join(fila))
