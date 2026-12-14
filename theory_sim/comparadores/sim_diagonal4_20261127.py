#!/usr/bin/env python3
"""[2026-11-29, findings §AAAAAA-128 J5, EXPLORATORIO] ¿El atasco de ORCA / AVOCADO del físico (v = 0, giro en el sitio, a ~2 m de la meta)
aparece también en SIMULACIÓN con el MISMO código y la MISMA escena (Intercambio diagonal ×4, esquinas (±1.1, ±1.1), σ 1/.67/.33/0,
v_max 0.20, 90 s), con percepción LIDAR simulada y con percepción PERFECTA (oráculo de §119, sin fantasmas)?
Reusa sin modificarlos `comparadores.sim_swan` (pureza: sin escudo, sin cuantización ni pendiente) y `comparadores.sensibilidad_percepcion`
(oráculo en la fuente). Arena 4 × 4 m sin cajas (las paredes no influyen en el atasco: contrafactual sin estructura de la reproducción).
Semillas 130 991 000 + k: cambian la planta, el LIDAR y ±0.03 m / ±5° en las poses iniciales.
Uso: .venv-rl/bin/python -m comparadores.sim_diagonal4_20261127 [n_semillas] [procesos]
"""
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

BASE = 130_991_000          # banco de desarrollo 130 M (v14r exige 130–139 M); libre: no lo usa ningún otro estudio
SIG = (1.0, 0.67, 0.33, 0.0)
SALIDA = RAIZ / 'comparadores' / 'resultados' / 'fisico_20261127' / 'sim_diagonal4.json'


def escena(semilla):
    import numpy as np
    from v14r import mundo as MU
    plan = json.loads((RAIZ / 'comparadores' / 'plan_comparacion_ida.json').read_text())
    rng = np.random.default_rng(semilla)
    P = sorted(plan['robots'] if isinstance(plan, dict) and 'robots' in plan else plan, key=lambda p: p['robot'])
    ini, met = [], []
    for p in P:
        g = np.array(p['meta'], float)
        s = -g + rng.uniform(-0.03, 0.03, 2)               # salida = esquina opuesta a la meta
        h = math.atan2(-s[1], -s[0]) + math.radians(rng.uniform(-5, 5))
        ini.append([s[0], s[1], h])
        met.append(g)
    lim = (-2.0, 2.0, -2.0, 2.0)
    return MU.Escena(MU._paredes(lim), [], np.array(ini), np.array(met), np.zeros((0, 3)), 'diagonal4', lim)


def _ini(percep):
    if percep == 'lidar':
        from comparadores import sim_swan as SW
        SW._ini(True)
    else:
        from comparadores import sensibilidad_percepcion as SP
        SP._ini(True, percep.split('_')[1])


def episodio(args):
    metodo, semilla, kw = args
    import numpy as np
    from v14r import entorno as EN
    from v14r import params as PR
    from comparadores.adaptador import AdaptadorComparador
    esc = escena(semilla)
    ep = EN.Episodio(EN.CfgEpisodio(escena=esc, modo='nominal', guiones=(None,) * 4, sigmas=SIG, v_max=0.20, T_max=90.0), semilla)
    ep.reset()
    ad = []
    for i in range(4):
        nombre = metodo.replace('_dd', '')
        a = AdaptadorComparador(nombre, PR, ep.v_max, sigma=SIG[i], id_robot=i + 1, semilla=i + 1, bbpso_dd=metodo.endswith('_dd'), **kw)
        ep.n13[i] = a
        ad.append(a)
        dg, b = ep._meta_rel(i)
        a.preparar(ep.t, ep.per[i], dg, b, ep.tw_med[i][0], 0.0)
        v, w, inf = a.resolver()
        ep.uN[i] = (v, w)
        ep.uN_vH[i] = inf['vH']
    giro = [0] * 4
    nav = [0] * 4
    dmin = math.inf
    while True:
        _, _, te, tr, info = ep.step(None)
        for i in range(4):
            if not ep.llego[i]:
                nav[i] += 1
                v, w = ep.uN[i]
                giro[i] += int(abs(v) < 0.02 and abs(w) >= 0.2)
        q = ep.planta.q
        for i in range(4):
            for j in range(i + 1, 4):
                dmin = min(dmin, math.hypot(q[i][0] - q[j][0], q[i][1] - q[j][1]))
        if te or tr:
            break
    m = info['metricas']
    return dict(metodo=metodo, semilla=int(semilla), exito=bool(m['exito']), contacto=m['contacto'], T_llegada=m['T_llegada'],
                frac_parado=m['frac_parado'], frac_giro_sitio=[g / max(n, 1) for g, n in zip(giro, nav)], centros_min=dmin,
                t_fin=float(ep.t))


def main(n=20, procesos=8):
    from comparadores import configs as CF
    import numpy as np
    brazos = [('ORCAL', 'orca', {}), ('AVOCADOL', 'avocado', {}), ('BBPSOL', 'bbpso_dd', dict(CF.CONFIGS['literal']['bbpso']))]
    R = {}
    for percep in ('lidar', 'oraculo_activo', 'oraculo_real'):
        for nom, met, kw in brazos:
            t0 = time.time()
            with ProcessPoolExecutor(procesos, initializer=_ini, initargs=(percep,)) as ex:
                M = list(ex.map(episodio, [(met, BASE + k, kw) for k in range(n)], chunksize=1))
            lle = [t is not None for m in M for t in m['T_llegada']]
            Tl = [t for m in M for t in m['T_llegada'] if t is not None]
            s = dict(n=n, exito=float(np.mean([m['exito'] for m in M])), robots_llegan=float(np.mean(lle)),
                     episodios_contacto=float(np.mean([m['contacto'] is not None for m in M])),
                     T_llegada_mediana=float(np.median(Tl)) if Tl else None,
                     frac_parado_mediana=float(np.median([x for m in M for x in m['frac_parado']])),
                     frac_giro_sitio_mediana=float(np.median([x for m in M for x in m['frac_giro_sitio']])),
                     centros_min_mediana=float(np.median([m['centros_min'] for m in M])), seg=round(time.time() - t0, 1))
            R['%s|%s' % (nom, percep)] = dict(resumen=s, episodios=M)
            print(nom, percep, json.dumps(s), flush=True)
            SALIDA.parent.mkdir(parents=True, exist_ok=True)
            SALIDA.write_text(json.dumps(R, default=float))
    print('guardado', SALIDA)


if __name__ == '__main__':
    a = sys.argv[1:]
    main(int(a[0]) if a else 20, int(a[1]) if len(a) > 1 else 8)
