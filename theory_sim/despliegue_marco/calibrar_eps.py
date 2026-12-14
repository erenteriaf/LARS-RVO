#!/usr/bin/env python3
"""[§AAAAAA-129 enmienda 2, H1] Calibración de ε de pista QUIETA del escudo neutro EN como MEDICIÓN DEL MARCO, sin ningún brazo:
todos los robots llevan un planificador «ciego» fijo (persecución directa a la meta, el guion 'ciego' de v15.entorno:
v = min(0.15, d)·max(0, cos β), ω = clip(1.5·β)) en la ranura del planificador y las capas MN completas (sin envoltura N13).
Regla prerregistrada: 200 episodios de 147 100 000 + k (σ heterogéneo, estrato mezcla); el MENOR ε de {0, 0.025, 0.05, 0.10, 0.15} con
0 episodios con contacto robot-robot; si ninguno, el de menos contactos (empate: el menor ε).
Uso: .venv-rl/bin/python -m despliegue_marco.calibrar_eps [--n 200] [--procesos 16]
"""
import argparse
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

EPS = (0.0, 0.025, 0.05, 0.10, 0.15)
BASE = 147_100_000


class Ciego:
    """planificador fijo con la interfaz de N13 (sólo para medir el marco)."""

    def __init__(self, PR, v_lim=0.15):
        self.PR = PR
        self.v_lim = v_lim
        self.alpha, self.t_b, self.lado_cercano, self.sigma = 0.5, 0.0, 0, 0.5
        self._u = (0.0, 0.0)

    def sigma_ef(self):
        return 0.5

    def alfa_siguiente(self, a=0.0):
        return 0.5

    def preparar(self, t, per, d_g, beta, v_med, dth=0.0):
        PR = self.PR
        if d_g <= PR.ARRIVE_STOP:
            self._u = (0.0, 0.0)
        else:
            self._u = (min(self.v_lim, d_g) * max(0.0, math.cos(beta)), min(PR.W_MAX, max(-PR.W_MAX, 1.5 * beta)))

    def resolver(self, alpha=None, s=1.0):
        return self._u[0], self._u[1], dict(vH=(0.0, 0.0))

    def comprometer(self, a, vH=None, w=0.0):
        pass


def episodio(args):
    eps, semilla = args
    from despliegue_marco import capas_neutras as CN
    from v15 import entorno as EN
    from v15 import evaluar as EV
    from v15 import params as PR
    Nr = EV._N_de(semilla, 'mezcla', None, None)
    sig = EV.sigmas_de(semilla, Nr, 'heterogeneo')
    ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='nominal', sigmas=tuple(sig), guiones=tuple([None] * Nr)), semilla)
    ep.reset()
    mg = dict(CN.MARGENES_N, eps_quieta=eps)
    for i in range(ep.N):
        ep.capas[i] = CN.CapasNeutras(envoltura_n13=False, margenes=mg)
        c = Ciego(PR)
        ep.n13[i] = c
        dg, b = ep._meta_rel(i)
        c.preparar(ep.t, ep.per[i], dg, b, 0.0)
        ep.uN[i] = c._u
    while True:
        _, _, te, tr, info = ep.step(None)
        if te or tr:
            m = info['metricas']
            return dict(eps=eps, semilla=semilla, contacto=m['contacto'], exito=m['exito'], N=m['N'],
                        llegan=sum(1 for x in m['T_llegada'] if x is not None))


BASE_D = 147_200_000


def escena_dirigida(semilla, variante):
    """[§129 enmienda 3, F3] dos robots parados a d ~ U(0.55, 0.65) m que arrancan a la vez hacia metas detrás del otro / cruzadas."""
    import numpy as np
    from v15 import mundo as MU
    rng = np.random.default_rng([semilla, 3])
    d = rng.uniform(0.55, 0.65)
    j = lambda: (rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), math.radians(rng.uniform(-5, 5)))   # noqa: E731
    if variante == 'frente':
        ini = [(-d / 2, 0.0, 0.0), (d / 2, 0.0, math.pi)]
        met = [(-d / 2 + 1.5 + d, 0.0), (d / 2 - 1.5 - d, 0.0)]
    else:
        h = d / math.sqrt(2.0)
        ini = [(-h, 0.0, 0.0), (0.0, -h, math.pi / 2)]
        met = [(1.5, 0.0), (0.0, 1.5)]
    ini = [(x + a, y + b, th + c) for (x, y, th), (a, b, c) in zip(ini, [j(), j()])]
    lim = (-2.0, 2.0, -2.0, 2.0)
    return MU.Escena(MU._paredes(lim), [], np.array(ini, float), np.array(met, float), np.zeros((0, 3)), 'dirigida_' + variante, lim)


def episodio_dirigido(args):
    eps, semilla, variante = args
    from despliegue_marco import capas_neutras as CN
    from v15 import entorno as EN
    from v15 import params as PR
    ep = EN.Episodio(EN.CfgEpisodio(escena=escena_dirigida(semilla, variante), estrato='mezcla', modo='nominal', sigmas=(0.5, 0.5),
                                    guiones=(None, None), v_max=0.20, T_max=20.0), semilla)
    ep.reset()
    mg = dict(CN.MARGENES_N, eps_quieta=eps)
    for i in range(ep.N):
        ep.capas[i] = CN.CapasNeutras(envoltura_n13=False, margenes=mg)
        c = Ciego(PR, v_lim=0.20)
        ep.n13[i] = c
        dg, b = ep._meta_rel(i)
        c.preparar(ep.t, ep.per[i], dg, b, 0.0)
        ep.uN[i] = c._u
    dmin = math.inf
    while True:
        _, _, te, tr, info = ep.step(None)
        q = ep.planta.q
        dmin = min(dmin, math.hypot(q[0][0] - q[1][0], q[0][1] - q[1][1]))
        if te or tr:
            m = info['metricas']
            return dict(eps=eps, semilla=semilla, variante=variante, contacto=m['contacto'], centros_min=dmin,
                        llegan=sum(1 for x in m['T_llegada'] if x is not None))


def dirigida(procesos):
    import json as _j
    from v15 import mappo as MP
    from despliegue_marco import sim_marco as SM
    R = {}
    with ProcessPoolExecutor(procesos, initializer=SM._ini, mp_context=MP.mp.get_context('spawn')) as ex:
        for e in EPS:
            M = list(ex.map(episodio_dirigido, [(e, BASE_D + k, v) for v in ('frente', '90') for k in range(20)], chunksize=1))
            rr = sum(1 for m in M if m['contacto'] == 'robot')
            R[str(e)] = dict(contacto_robot=rr, centros_min=min(m['centros_min'] for m in M), llegan=sum(m['llegan'] for m in M),
                             episodios=M)
            print('DIRIGIDA ε_quieta %.3f: contactos robot %d/40, centros mín %.3f m, robots que llegan %d/80' % (
                e, rr, R[str(e)]['centros_min'], R[str(e)]['llegan']), flush=True)
    ceros = [e for e in EPS if R[str(e)]['contacto_robot'] == 0]
    R['elegido'] = min(ceros) if ceros else min(EPS, key=lambda e: (R[str(e)]['contacto_robot'], e))
    (AQUI / 'resultados' / 'calibracion_eps_dirigida.json').write_text(_j.dumps(R, default=str))
    print('ELEGIDO (dirigida) ε_quieta =', R['elegido'])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=200)
    ap.add_argument('--procesos', type=int, default=16)
    ap.add_argument('--dirigida', action='store_true', help='[§129 enmienda 3, F3] prueba de arranque simultáneo')
    a = ap.parse_args(argv)
    if a.dirigida:
        return dirigida(a.procesos)
    from v15 import mappo as MP
    from despliegue_marco import sim_marco as SM
    R = {}
    with ProcessPoolExecutor(a.procesos, initializer=SM._ini, mp_context=MP.mp.get_context('spawn')) as ex:
        for e in EPS:
            t0 = time.time()
            M = list(ex.map(episodio, [(e, BASE + k) for k in range(a.n)], chunksize=2))
            rr = sum(1 for m in M if m['contacto'] == 'robot')
            es = sum(1 for m in M if m['contacto'] == 'estructura')
            R[str(e)] = dict(n=a.n, contacto_robot=rr, contacto_estructura=es, exito=sum(m['exito'] for m in M) / a.n,
                             robots_llegan=sum(m['llegan'] for m in M) / sum(m['N'] for m in M), episodios=M)
            print('ε_quieta %.3f: contactos robot %d, estructura %d, éxito %.3f, robots que llegan %.3f  (%.0f s)' % (
                e, rr, es, R[str(e)]['exito'], R[str(e)]['robots_llegan'], time.time() - t0), flush=True)
    ceros = [e for e in EPS if R[str(e)]['contacto_robot'] == 0]
    elegido = min(ceros) if ceros else min(EPS, key=lambda e: (R[str(e)]['contacto_robot'], e))
    R['elegido'] = elegido
    R['regla'] = 'menor ε con 0 contactos robot-robot; si ninguno, el de menos (empate: menor ε) — §129 enmienda 2'
    (AQUI / 'resultados').mkdir(exist_ok=True)
    (AQUI / 'resultados' / 'calibracion_eps.json').write_text(json.dumps(R, default=str))
    print('ELEGIDO ε_quieta =', elegido)


if __name__ == '__main__':
    main()
