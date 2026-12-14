"""Evaluación de los comparadores PUROS en el entorno de simulación SWAN de V14 (`v14r.entorno`: planta diferencial con retardo y zona
muerta, LIDAR simulado, rastreador de v13b, localización, cajas, robots quietos, fantasmas).

Pureza: en los procesos de los brazos comparadores se desactivan, SÓLO en memoria de ese proceso (no se toca ningún archivo):
  - el escudo E13 (`entorno.ES` -> escudo nulo que devuelve el mando tal cual),
  - la cuantización/zona muerta del mando (`entorno.cuantizar` -> identidad; la zona muerta FÍSICA de la planta sigue),
  - la pendiente del mando (PEND_V, PEND_W -> ∞; BB-PSO trae su propio a_max, ORCA/AVOCADO no tienen).
  Queda del entorno: si el escudo devuelve v = 0 y 0 < |ω| < Q_W1, el entorno sube ω a Q_W1 (línea fuera del escudo; efecto menor,
  declarado). El contacto termina el episodio (como en V14).
Brazo de referencia `v14_nominal` (B1 de V14, con SU tubería completa: E13, Q, pendiente) en procesos aparte sin parches.

Uso (desde theory_sim):
  .venv-rl/bin/python -m comparadores.sim_swan [n_episodios] [procesos] [metodos,separados,por,comas]
Escribe comparadores/resultados/sim_swan_<fecha>.json. Banco de DESARROLLO 130 960 000 + k (banco 130 M = desarrollo de V13/V14).
"""
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

BASE = 130_960_000
ESTRATO = 'mezcla'
V_MAX = 0.20
SIG_HET = (0.2, 0.8, 0.35, 0.65, 0.5)


class _EscudoNulo:
    EPS_MOVIL = 0.15

    @staticmethod
    def escudo(estructura, pistas, tentativas, v_med, u, v_max, eps_movil=None):
        return float(u[0]), float(u[1]), dict(intervino=False, idx=-1, margen=float('inf'))


def _ini(puro):
    os.environ['V13B_PERFIL'] = 'v14'
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    import importlib
    EN = importlib.import_module('v14r.entorno')
    PR = importlib.import_module('v14r.params')
    if puro:
        EN.ES = _EscudoNulo
        EN.cuantizar = lambda v, w: (v, w)
        PR.PEND_V = 1e9
        PR.PEND_W = 1e9


def _episodio(args):
    metodo, semilla, het = args[:3]
    kw = dict(args[3]) if len(args) > 3 and args[3] else {}
    import numpy as np
    from v14r import entorno as EN
    from v14r import params as PR
    from comparadores.adaptador import AdaptadorComparador
    N = EN.Episodio(EN.CfgEpisodio(estrato=ESTRATO, v_max=V_MAX), semilla).reset()[0].shape[0]
    sig = tuple(SIG_HET[:N]) if het else (0.5,) * N
    ep = EN.Episodio(EN.CfgEpisodio(estrato=ESTRATO, modo='nominal', guiones=(None,) * N, sigmas=sig, v_max=V_MAX), semilla)
    ep.reset()
    ad = []
    if metodo != 'v14_nominal':
        for i in range(N):
            nombre = metodo.replace('_dd', '')
            a = AdaptadorComparador(nombre, PR, ep.v_max, sigma=sig[i], id_robot=i, semilla=semilla * 8 + i,
                                    bbpso_dd=metodo.endswith('_dd'), **kw)
            ep.n13[i] = a
            ad.append(a)
            if not ep.llego[i]:
                dg, b = ep._meta_rel(i)
                a.preparar(ep.t, ep.per[i], dg, b, ep.tw_med[i][0], 0.0)
                v, w, inf = a.resolver()
                ep.uN[i] = (v, w)
                ep.uN_vH[i] = inf['vH']
    t0 = time.perf_counter()
    nt = 0
    diag = dict(rav_vacio=0, lp_falla=0, ticks=0)
    while True:
        _, _, te, tr, info = ep.step(None)
        nt += 1
        for a in ad:
            d = a.diag or {}
            diag['ticks'] += 1
            diag['rav_vacio'] += int(bool(d.get('rav_vacio')))
            diag['lp_falla'] += int(bool(d.get('lp_falla')))
        if te or tr:
            break
    m = info['metricas']
    m.update(metodo=metodo, semilla=int(semilla), sigmas=list(sig), het=bool(het), N=N, diag=diag, kw=kw,
             ms_por_tick=1e3 * (time.perf_counter() - t0) / max(nt, 1))
    return m


def resumen(M):
    import numpy as np
    n = len(M)
    ex = [m['exito'] for m in M]
    co = [m['contacto'] is not None for m in M]
    T = [t for m in M for t in m['T_llegada'] if t is not None]
    inv = [x for m in M for x in m['inversiones_por_min']]
    par = [x for m in M for x in m['frac_parado']]
    return dict(n=n, exito=float(np.mean(ex)), contacto=float(np.mean(co)),
                contacto_robot=int(sum(m['contactos'].get('robot', 0) for m in M)),
                contacto_estructura=int(sum(m['contactos'].get('estructura', 0) for m in M)),
                timeout=float(np.mean([(not m['exito']) and m['contacto'] is None for m in M])),
                T_llegada_media=float(np.mean(T)) if T else None, J_sigma_media=float(np.mean([m['J_sigma'] for m in M])),
                inversiones_por_min=float(np.mean(inv)) if inv else None, frac_parado=float(np.mean(par)) if par else None,
                holgura_min_mediana=float(np.median([m['holgura_min'] for m in M])),
                ms_por_tick=float(np.mean([m['ms_por_tick'] for m in M])))


def main(n=200, procesos=16, metodos=('orca', 'avocado', 'bbpso', 'v14_nominal')):
    sem = [BASE + k for k in range(n)]
    res, EP = {}, {}
    for met in metodos:
        puro = met != 'v14_nominal'
        jobs = [(met, s, k % 2 == 1) for k, s in enumerate(sem)]
        with ProcessPoolExecutor(procesos, initializer=_ini, initargs=(puro,)) as ex:
            M = list(ex.map(_episodio, jobs, chunksize=2))
        EP[met] = M
        res[met] = resumen(M)
        print(met, json.dumps(res[met]), flush=True)
    out = RAIZ / 'comparadores' / 'resultados' / ('sim_swan_%s.json' % time.strftime('%Y%m%d_%H%M'))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(banco=BASE, n=n, estrato=ESTRATO, v_max=V_MAX, resumen=res, episodios=EP), default=float))
    print('guardado', out)


if __name__ == '__main__':
    a = sys.argv[1:]
    main(int(a[0]) if a else 200, int(a[1]) if len(a) > 1 else 16, tuple(a[2].split(',')) if len(a) > 2 else
         ('orca', 'avocado', 'bbpso', 'v14_nominal'))
