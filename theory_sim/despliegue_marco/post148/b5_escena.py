#!/usr/bin/env python3
"""[findings §AAAAAA-131, parte 1] B5: predicción en simulación de la ESCENA EXACTA de las corridas físicas del paquete 2 (intercambio
diagonal ×4, planes congelados, σ 1/.67/.33/0, v_max 0.20, 90 s, arena del mapa con las tablas diagonales de las esquinas), marco MN,
entorno v15 sin modificar. Los X_A entran por la ruta a bordo (post148/abordo_b12.instalar, idéntica a b12 por paridad_b12).

Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.post148.b5_escena [--n 300] [--procesos 18] [--brazos V15a|MN,BBPSO_A|MN]
Salida: despliegue_marco/resultados/b5_escena_149.json (episodios + bandas).
"""
import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

SALIDA = AQUI.parent / 'resultados' / 'b5_escena_149.json'
BASE = {'ida': 149_500_000, 'regreso': 149_600_000}          # §131 enmienda 1: v15 sólo acepta 140–149 M
BRAZOS = ('V15a|MN', 'BBPSO_A|MN', 'ORCA_A|MN')
LIM = (-2.02, 2.07, -2.04, 2.13)                  # extremos del mapa de los robots
TABLAS = [(-1.95, -0.93, -1.00, -2.03), (1.02, -2.04, 2.01, -1.00), (1.19, 1.93, 2.01, 1.00), (-2.07, 1.15, -1.01, 1.91)]
TOL_POS, TOL_RUMBO = 0.10, 20.0                   # chequeo de salida (comparadores/corrida.py)
V_PAR, W_GIRO, LLEGA = 0.02, 0.2, 0.25


def plan(sentido):
    P = json.loads((RAIZ / 'comparadores' / ('plan_comparacion_%s.json' % sentido)).read_text())
    otro = 'regreso' if sentido == 'ida' else 'ida'
    sal = {p['robot']: tuple(p['meta']) for p in json.loads((RAIZ / 'comparadores' / ('plan_comparacion_%s.json' % otro)).read_text())}
    return [(p['robot'], sal[p['robot']], tuple(p['meta']), float(p['sigma'])) for p in sorted(P, key=lambda p: p['robot'])]


def escena(sentido, semilla):
    from v15 import mundo as MU
    rng = np.random.default_rng([semilla, 131])
    ini, met = [], []
    for _, (sx, sy), g, _ in plan(sentido):
        rad, ang = TOL_POS * math.sqrt(rng.uniform()), rng.uniform(0, 2 * math.pi)
        x, y = sx + rad * math.cos(ang), sy + rad * math.sin(ang)
        h = math.atan2(-sy, -sx) + math.radians(rng.uniform(-TOL_RUMBO, TOL_RUMBO))
        ini.append([x, y, h])
        met.append(g)
    return MU.Escena(MU._paredes(LIM) + list(TABLAS), [], np.array(ini), np.array(met, float), np.zeros((0, 3)), 'diagonal4_fisico', LIM)


def episodio(args):
    brazo, sentido, semilla = args
    try:
        return _episodio(brazo, sentido, semilla)
    except Exception as ex:                       # noqa: BLE001 — se informa, no se oculta
        import traceback
        return dict(error=repr(ex), traza=traceback.format_exc()[-2000:], brazo=brazo, sentido=sentido, semilla=int(semilla))


def _episodio(brazo, sentido, semilla):
    import torch
    from v15 import entorno as EN
    from despliegue_marco import sim_marco as SM
    planificador, marco = brazo.split('|')
    sig = tuple(p[3] for p in plan(sentido))
    modo = 'alfa' if planificador == 'V15a' else 'nominal'
    ep = EN.Episodio(EN.CfgEpisodio(escena=escena(sentido, semilla), modo=modo, sigmas=sig, guiones=(None,) * 4, v_max=0.20, T_max=90.0,
                                    variante='aprendida'), semilla)
    obs, info = ep.reset()
    SM.sustituir(ep, planificador, marco)
    actor = SM._actor() if planificador == 'V15a' else None
    if actor is not None:
        hs, hp = actor.h0(ep.N)
    giro = np.zeros(ep.N, int)
    nav = np.zeros(ep.N, int)
    dmin = math.inf
    while True:
        llego = ep.llego.copy()
        acc = None
        if actor is not None:
            sg = info['sigma_ef'].astype(np.float32)
            with torch.no_grad():
                mu, _, hs, hp, _, _ = actor(torch.from_numpy(obs[:, None, :]), torch.from_numpy(sg[:, None]), hs, hp, 'B')
            acc = np.clip(mu[:, 0].numpy().astype(np.float64), -1.0, 1.0)
        obs, _, te, tr, info = ep.step(acc)
        for i in range(ep.N):
            if not llego[i]:
                nav[i] += 1
                giro[i] += int(abs(ep.u_env[i, 0]) < V_PAR and abs(ep.u_env[i, 1]) >= W_GIRO)
        q = ep.planta.q
        for i in range(ep.N):
            for j in range(i + 1, ep.N):
                dmin = min(dmin, math.hypot(q[i][0] - q[j][0], q[i][1] - q[j][1]))
        if te or tr:
            break
    m = info['metricas']
    q = ep.planta.q
    d_fin = [float(math.hypot(q[i][0] - ep.metas[i][0], q[i][1] - ep.metas[i][1])) for i in range(ep.N)]
    fg = (giro / np.maximum(nav, 1)).tolist()
    return dict(brazo=brazo, sentido=sentido, semilla=int(semilla), M1=int(sum(d <= LLEGA for d in d_fin)), M2=float(np.median(fg)),
                frac_giro_sitio=fg, d_final=d_fin, T_llegada=[None if t is None else float(t) for t in m['T_llegada']],
                contacto=m['contacto'], exito_real=bool(m.get('exito_real')), centros_min=float(dmin), t_fin=float(ep.t))


def _ini():
    from despliegue_marco import sim_marco as SM
    from despliegue_marco.post148 import abordo_b12 as AB
    SM._ini()
    AB.instalar()


def banda_discreta(vals, nivel=0.95):
    """menor intervalo de enteros consecutivos con probabilidad ≥ nivel (empate: el de mayor probabilidad, luego el más bajo)."""
    vals = np.asarray(vals, int)
    pmf = {k: float(np.mean(vals == k)) for k in range(5)}
    mejor = None
    for a in range(5):
        for b in range(a, 5):
            p = sum(pmf[k] for k in range(a, b + 1))
            if p >= nivel - 1e-12:
                c = (b - a, -p, a)
                if mejor is None or c < mejor[0]:
                    mejor = (c, [a, b], p)
                break
    return dict(banda=mejor[1], prob=mejor[2], pmf=pmf)


def resumir(M):
    ok = [m for m in M if 'error' not in m]
    T = [t for m in ok for t in m['T_llegada'] if t is not None]
    m2 = np.array([m['M2'] for m in ok])
    return dict(n=len(M), errores=len(M) - len(ok), M1=banda_discreta([m['M1'] for m in ok]),
                M2=dict(banda=[float(np.percentile(m2, 2.5)), float(np.percentile(m2, 97.5))], mediana=float(np.median(m2))),
                frac_giro_robot_mediana=float(np.median([x for m in ok for x in m['frac_giro_sitio']])),
                exito_real=float(np.mean([m['exito_real'] for m in ok])), contactos=float(np.mean([m['contacto'] is not None for m in ok])),
                T_llegada_mediana=float(np.median(T)) if T else None,
                robots_llegan_025=float(np.mean([m['M1'] for m in ok]) / 4), centros_min_mediana=float(np.median([m['centros_min'] for m in ok])))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=300)
    ap.add_argument('--procesos', type=int, default=18)
    ap.add_argument('--brazos', default=','.join(BRAZOS))
    ap.add_argument('--salida', default=str(SALIDA))
    a = ap.parse_args(argv)
    from despliegue_marco import sim_marco as SM
    from despliegue_marco.post148 import abordo_b12 as AB
    from v15 import mappo as MP
    err = SM.integridad() + AB.integridad()
    if err:
        raise SystemExit('NO CORRE: ' + '; '.join(err))
    sal = Path(a.salida)
    R = json.loads(sal.read_text()) if sal.exists() else dict(prerregistro='findings §AAAAAA-131 parte 1', n=a.n, lim=LIM, tablas=TABLAS,
                                                             base=BASE, hashes={'b5_escena.py': AB.sha(AQUI / 'b5_escena.py'),
                                                                                'abordo_b12.py': AB.sha(AQUI / 'abordo_b12.py'),
                                                                                'conf_abordo_b12.json': AB.sha(AB.CONF)},
                                                             brazos={}, resumen={})
    os.environ['OPENBLAS_NUM_THREADS'] = '1'
    with ProcessPoolExecutor(a.procesos, initializer=_ini, mp_context=MP.mp.get_context('spawn')) as ex:
        for b in a.brazos.split(','):
            for s in ('ida', 'regreso'):
                k = '%s|%s' % (b, s)
                if k in R['brazos'] and len(R['brazos'][k]) == a.n:
                    print('ya está', k)
                    continue
                t0 = time.time()
                M = list(ex.map(episodio, [(b, s, BASE[s] + i) for i in range(a.n)], chunksize=1))
                R['brazos'][k] = M
                R['resumen'][k] = resumir(M)
                print('%-24s %s  %.0f s' % (k, json.dumps(R['resumen'][k]), time.time() - t0), flush=True)
                for m in [m for m in M if 'error' in m][:2]:
                    print('   ERROR', m['semilla'], m['error'], m['traza'][-600:], flush=True)
                sal.write_text(json.dumps(R, default=float))
    print('guardado', sal)


if __name__ == '__main__':
    main()
