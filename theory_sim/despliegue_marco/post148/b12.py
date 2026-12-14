#!/usr/bin/env python3
"""[findings §AAAAAA-130] Comparadores ADAPTADOS a la plataforma en el marco neutro MN (B1/B2 de la revisión de comité).

  X_P  (B1)  parámetros del método literales + constantes de plataforma de N13: T (T_nh) 1.4, r 0.18, ε_max 0.05 (radio de par 0.46 m)
  X_A  (B2)  el mejor de un ajuste en MN sobre 147 M (36 evaluaciones × 120 episodios pareados; Q = exito_real − 10·max(0, c − 0.005))

El radio del cuerpo r se inyecta con un objeto PR que delega en v15.params y sólo cambia R_B DENTRO del adaptador del comparador.
Nada congelado se modifica: se sustituye `despliegue_marco.marco.crear_planificador` en cada proceso por una envoltura que reconoce los
brazos nuevos y delega en la original para todo lo demás; el episodio es `despliegue_marco.sim_marco.episodio_brazo` tal cual.

Uso (desde theory_sim):
  .venv-rl/bin/python -m despliegue_marco.post148.b12 compuerta            # G-130: paridad con ORCA|MN y BBPSO|MN de 148 M
  .venv-rl/bin/python -m despliegue_marco.post148.b12 ajuste [--procesos 18]  # B2 en 147 M (reanuda)
  .venv-rl/bin/python -m despliegue_marco.post148.b12 evaluar [--procesos 18] # confirmatorio único en 149 M (reanuda por brazo)
"""
import argparse
import hashlib
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import norm

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
RES = AQUI.parent / 'resultados'
AJUSTE = RES / 'b12_ajuste_147.json'
EVAL = RES / 'sim_149_b12.json'

R_B = 0.2301
PLATAFORMA = dict(T=1.4, r=0.18, eps_max=0.05)          # constantes de N13: T_NH, R_ROBOT y (M_ORCA = 0.10) / 2
METODO = {'ORCA': 'orca', 'AVOCADO': 'avocado', 'BBPSO': 'bbpso'}

# ------------------------------------------------------------------------------------------------ configuraciones
LIT = {'ORCA': dict(T=0.35, eps_max=0.10, tau=2.5, tau_obst=2.5, r=R_B),
       'AVOCADO': dict(T=0.35, eps_max=0.10, tau=2.5, tau_obst=2.5, a=0.3, kappa=14.15, eps_e=3.22, delta_A=0.57, r=R_B),
       'BBPSO': dict(T_nh=0.35, eps_max=0.10, d_safe=2.1, alfa=2.0, beta=3.0, T_h=1.5, r=R_B)}


def plataforma(X):
    c = dict(LIT[X])
    c.update(r=PLATAFORMA['r'], eps_max=PLATAFORMA['eps_max'])
    c['T_nh' if X == 'BBPSO' else 'T'] = PLATAFORMA['T']
    return c


ESPACIOS = {
    'ORCA': [('T', 0.35, 2.0), ('eps_max', 0.03, 0.12), ('r', 0.15, R_B), ('tau', 1.0, 6.0), ('tau_obst', 0.5, 6.0)],
    'AVOCADO': [('T', 0.35, 2.0), ('eps_max', 0.03, 0.12), ('r', 0.15, R_B), ('tau', 1.0, 6.0), ('tau_obst', 0.5, 6.0),
                ('a', 0.3, 3.0), ('kappa', 1.0, 20.0), ('eps_e', 0.5, 6.0), ('delta_A', 0.1, 0.9)],
    'BBPSO': [('T_nh', 0.35, 2.0), ('eps_max', 0.03, 0.12), ('r', 0.15, R_B), ('d_safe', 0.5, 2.1), ('alfa', 1.0, 3.0),
              ('beta', 3.0, 9.0), ('T_h', 1.5, 3.0)],
}
SEMILLA_BO = {'ORCA': 13001, 'AVOCADO': 13002, 'BBPSO': 13003}
N_SEM, N_LHS, N_BO = 3, 5, 28
N_EVAL = N_SEM + N_LHS + N_BO          # 36
CELDAS_AJ = (('heterogeneo', None, None, 147_010_000, 36), ('extremos', None, None, 147_110_000, 36),
             ('iguales', None, None, 147_210_000, 24), ('extremos', 'gui_intercambio', 4, 147_310_000, 24))


def semillas_ajuste(X):
    """literal, X_P y la tercera semilla prerregistrada (ajuste.json: mayor éxito para ORCA/AVOCADO; _R para BB-PSO)."""
    out = [dict(LIT[X]), plataforma(X)]
    if X == 'BBPSO':
        from comparadores import configs as CF
        k = CF.CONFIGS['reajustado']['bbpso']
        out.append(dict(T_nh=k['T_nh'], eps_max=k['eps_max'], d_safe=k['d_safe'], alfa=k['alfa'], beta=k['beta'], T_h=k['T_h'], r=R_B))
    else:
        A = json.loads((RAIZ / 'comparadores' / 'resultados' / 'ajuste.json').read_text())
        e = max(A[METODO[X]]['evals'], key=lambda e: (e['exito'], -e['contacto'], -e['i']))
        c = dict(LIT[X])
        c.update({k: float(v) for k, v in e['kw'].items()})
        c['r'] = R_B
        out.append(c)
    return out


def kw_adaptador(X, c):
    """(método, kwargs de AdaptadorComparador, r) a partir de una configuración plana."""
    from comparadores import configs as CF
    m = METODO[X]
    kw = CF.kw_de('literal', m)                    # BB-PSO: d_safe, T_nh, eps_max, O_moviles + bbpso_dd, cota
    for k, v in c.items():
        if k != 'r':
            kw[k] = float(v)
    return m, kw, float(c['r'])


# ------------------------------------------------------------------------------------------------ envoltura en cada proceso
class PRr:
    """v15.params con R_B cambiado (sólo lo ve el adaptador del comparador)."""

    def __init__(self, r):
        from v15 import params as PR
        self._PR = PR
        self.R_B = float(r)

    def __getattr__(self, k):
        return getattr(self._PR, k)


_CONF = {}


def _instalar(conf):
    from despliegue_marco import marco as MA
    _CONF.clear()
    _CONF.update(conf)
    if getattr(MA, '_b12_original', None) is None:
        MA._b12_original = MA.crear_planificador

        def crear(planificador, v_max, sigma, id_robot=0, semilla=0):
            if planificador in _CONF:
                from comparadores.adaptador import AdaptadorComparador
                X, c = _CONF[planificador]
                m, kw, r = kw_adaptador(X, c)
                return AdaptadorComparador(m, PRr(r), v_max, sigma=sigma, id_robot=id_robot, semilla=semilla, **kw)
            return MA._b12_original(planificador, v_max, sigma, id_robot, semilla)
        MA.crear_planificador = crear


def _ini(conf):
    from despliegue_marco import sim_marco as SM
    SM._ini()
    _instalar(conf)


def _uno(args):
    conf, job = args
    if conf:                                       # configuraciones que cambian entre evaluaciones (ajuste)
        _CONF.update(conf)
    from despliegue_marco import sim_marco as SM
    return SM._uno(job)


def _pool(procesos, conf):
    from v15 import mappo as MP
    return ProcessPoolExecutor(procesos, initializer=_ini, initargs=(conf,), mp_context=MP.mp.get_context('spawn'))


def _integridad():
    from despliegue_marco import sim_marco as SM
    err = SM.integridad()
    if err:
        raise SystemExit('NO CORRE: ' + '; '.join(err))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ G-130
def compuerta(procesos):
    _integridad()
    R = json.loads((RES / 'sim_148_primarios.json').read_text())
    conf = {'ORCA_X': ('ORCA', dict(LIT['ORCA'])), 'BBPSO_X': ('BBPSO', dict(LIT['BBPSO']))}
    jobs, ref = [], []
    from despliegue_marco import sim_marco as SM
    for X, por_celda in (('ORCA', 2), ('BBPSO', 1)):
        M = R['brazos']['%s|MN' % X]
        for (tipo, fam, N, d) in SM.CELDAS:
            sel = [m for m in M if m['tipo'] == tipo and m['familia_celda'] == (fam or 'mezcla')][:por_celda]
            for m in sel:
                jobs.append((None, ('%s_X|MN' % X, 'mezcla', m['semilla'], tipo, fam, N)))
                ref.append(m)
    with _pool(procesos, conf) as ex:
        out = list(ex.map(_uno, jobs, chunksize=1))
    malos = 0
    for a, b in zip(out, ref):
        if 'error' in a:
            print('ERROR', a['error'], a['traza'][-800:])
            malos += 1
            continue
        igual = all(a[k] == b[k] for k in ('exito_real', 'contacto', 'T_llegada', 'llego_real'))
        malos += not igual
        print('%-10s %d  exito_real %s/%s  contacto %s/%s  %s' % (a['brazo'], a['semilla'], a['exito_real'], b['exito_real'], a['contacto'],
                                                                 b['contacto'], 'OK' if igual else 'DIFIERE'))
    print('G-130 PARIDAD', 'OK' if malos == 0 else 'FALLA (%d)' % malos)
    return malos == 0


# ------------------------------------------------------------------------------------------------ BO (copiada de comparadores/ajuste.py)
def _matern(A, B, ls):
    d = np.sqrt(np.maximum(((A[:, None, :] - B[None, :, :]) / ls) ** 2, 0).sum(-1))
    s5 = math.sqrt(5.0) * d
    return (1 + s5 + 5.0 * d * d / 3.0) * np.exp(-s5)


def _gp(X, y, Xs, ls=0.25, ruido=1e-3):
    mu_y, sd_y = y.mean(), y.std() + 1e-9
    yn = (y - mu_y) / sd_y
    K = _matern(X, X, ls) + ruido * np.eye(len(X))
    L = np.linalg.cholesky(K)
    al = np.linalg.solve(L.T, np.linalg.solve(L, yn))
    Ks = _matern(Xs, X, ls)
    mu = Ks @ al
    v = np.linalg.solve(L, Ks.T)
    var = np.maximum(1.0 - (v * v).sum(0), 1e-12)
    return mu * sd_y + mu_y, np.sqrt(var) * sd_y


def proponer(X, y, d, rng, n_cand=4000):
    """y: a MINIMIZAR (se pasa −Q)."""
    C = rng.random((n_cand, d))
    yl = np.log1p(y - y.min() + 1e-6)
    mu, sd = _gp(X, yl, C)
    best = yl.min()
    z = (best - mu) / sd
    ei = (best - mu) * norm.cdf(z) + sd * norm.pdf(z)
    return C[int(np.argmax(ei))]


def lhs(n, d, rng):
    return (np.argsort(rng.random((n, d)), 0) + rng.random((n, d))) / n


def a_conf(X, u):
    return {k: float(lo + ui * (hi - lo)) for (k, lo, hi), ui in zip(ESPACIOS[X], u)}


def a_u(X, c):
    return [float(min(1.0, max(0.0, (c[k] - lo) / (hi - lo)))) for (k, lo, hi) in ESPACIOS[X]]


def Q(M):
    ok = [m for m in M if 'error' not in m]
    ex = float(np.mean([m['exito_real'] for m in ok]))
    c = float(np.mean([m['contacto'] is not None for m in ok]))
    return ex - 10.0 * max(0.0, c - 0.005), ex, c, len(M) - len(ok)


def _siguiente(X, reg, U0):
    i = len(reg['evals'])
    if i < N_SEM:
        c = semillas_ajuste(X)[i]
        return c, a_u(X, c)
    if i < N_SEM + N_LHS:
        u = U0[i - N_SEM]
    else:
        Xu = np.array([e['u'] for e in reg['evals']])
        y = np.array([-e['Q'] for e in reg['evals']])
        u = proponer(Xu, y, len(ESPACIOS[X]), np.random.default_rng(SEMILLA_BO[X] * 100 + i))
    return a_conf(X, u), [float(x) for x in u]


def ajuste(procesos):
    _integridad()
    R = json.loads(AJUSTE.read_text()) if AJUSTE.exists() else {}
    R.setdefault('prerregistro', 'findings §AAAAAA-130')
    R['celdas'] = [list(c) for c in CELDAS_AJ]
    R['codigo_sha256'] = sha(__file__)
    jobs_celda = [(tipo, fam, N, s) for (tipo, fam, N, base, n) in CELDAS_AJ for s in range(base, base + n)]
    U0 = {X: lhs(N_LHS, len(ESPACIOS[X]), np.random.default_rng(SEMILLA_BO[X])) for X in ESPACIOS}
    for X in ESPACIOS:
        R.setdefault(X, {'evals': []})
    with _pool(procesos, {}) as ex:
        while any(len(R[X]['evals']) < N_EVAL for X in ESPACIOS):
            t0 = time.time()
            lote, futs = {}, {}
            for X in ESPACIOS:
                reg = R[X]
                if len(reg['evals']) >= N_EVAL:
                    continue
                c, u = _siguiente(X, reg, U0[X])
                nombre = '%s_aj%02d' % (X, len(reg['evals']))
                lote[X] = (c, u, nombre)
                conf = {nombre: (X, c)}
                futs[X] = [ex.submit(_uno, (conf, ('%s|MN' % nombre, 'mezcla', s, tipo, fam, N))) for (tipo, fam, N, s) in jobs_celda]
            for X, fs in futs.items():
                M = [f.result() for f in fs]
                q, e, c_, nerr = Q(M)
                c, u, nombre = lote[X]
                r = dict(i=len(R[X]['evals']), conf=c, u=u, Q=q, exito_real=e, contacto=c_, errores=nerr,
                         T_restringido=float(np.mean([np.mean([min(t, m['T_max']) if t is not None else m['T_max'] for t in m['T_llegada']])
                                                      for m in M if 'error' not in m])),
                         seg_cpu=float(sum(m.get('seg_cpu', 0) for m in M)))
                R[X]['evals'].append(r)
                print('%-8s %2d  Q=%.4f  exito_real=%.3f  contacto=%.4f  err=%d  %s' % (
                    X, r['i'], q, e, c_, nerr, json.dumps({k: round(v, 4) for k, v in c.items()})), flush=True)
                for m in M:
                    if 'error' in m:
                        print('   ERROR', m['semilla'], m['error'], m['traza'][-400:], flush=True)
                        break
            AJUSTE.write_text(json.dumps(R, indent=1))
            print('  ronda %.0f s' % (time.time() - t0), flush=True)
    for X in ESPACIOS:
        ev = R[X]['evals']
        R[X]['mejor'] = max(ev, key=lambda e: (e['Q'], -e['contacto'], -e['i']))
        print('MEJOR', X, json.dumps(R[X]['mejor']['conf']), 'Q=%.4f exito_real=%.3f contacto=%.4f' % (
            R[X]['mejor']['Q'], R[X]['mejor']['exito_real'], R[X]['mejor']['contacto']))
    AJUSTE.write_text(json.dumps(R, indent=1))
    print('ajuste congelado sha256', sha(AJUSTE))


# ------------------------------------------------------------------------------------------------ 149 M
BRAZOS_149 = ('V15a|MN', 'B1|MN', 'ORCA|MN', 'AVOCADO|MN', 'BBPSO|MN', 'ORCA_P|MN', 'AVOCADO_P|MN', 'BBPSO_P|MN',
              'ORCA_A|MN', 'AVOCADO_A|MN', 'BBPSO_A|MN')


def conf_149():
    A = json.loads(AJUSTE.read_text())
    conf = {}
    for X in ESPACIOS:
        conf['%s_P' % X] = (X, plataforma(X))
        conf['%s_A' % X] = (X, dict(A[X]['mejor']['conf']))
    return conf, sha(AJUSTE)


def evaluar(procesos, n=(600, 600, 400, 400), brazos=BRAZOS_149):
    _integridad()
    from despliegue_marco import sim_marco as SM
    from despliegue_marco import marco as MA
    conf, h_aj = conf_149()
    R = json.loads(EVAL.read_text()) if EVAL.exists() else dict(prerregistro='findings §AAAAAA-130', banco=149, n=list(n), brazos={})
    R.update(hashes=MA.hashes_paquete(), b12_sha256=sha(__file__), ajuste_sha256=h_aj, conf={k: v[1] for k, v in conf.items()})
    jobs_celda = [(tipo, fam, N, s) for (tipo, fam, N, d), nn in zip(SM.CELDAS, n) for s in range(149_000_000 + d, 149_000_000 + d + nn)]
    with _pool(procesos, conf) as ex:
        for b in brazos:
            if b in R['brazos'] and len(R['brazos'][b]) == len(jobs_celda):
                print('ya está', b)
                continue
            t0 = time.time()
            M = list(ex.map(_uno, [(None, (b, 'mezcla', s, tipo, fam, N)) for (tipo, fam, N, s) in jobs_celda], chunksize=1))
            R['brazos'][b] = M
            ok = [m for m in M if 'error' not in m]
            print('%-14s n=%d errores=%d exito_real=%.3f contacto=%.4f  %.0f s' % (
                b, len(M), len(M) - len(ok), np.mean([m['exito_real'] for m in ok]), np.mean([m['contacto'] is not None for m in ok]),
                time.time() - t0), flush=True)
            for m in [m for m in M if 'error' in m][:2]:
                print('   ERROR', m['semilla'], m['error'], m['traza'][-600:], flush=True)
            EVAL.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))
    print('guardado', EVAL)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('fase', choices=('compuerta', 'ajuste', 'evaluar'))
    ap.add_argument('--procesos', type=int, default=18)
    a = ap.parse_args(argv)
    if a.fase == 'compuerta':
        sys.exit(0 if compuerta(a.procesos) else 1)
    if a.fase == 'ajuste':
        return ajuste(a.procesos)
    return evaluar(a.procesos)


if __name__ == '__main__':
    main()
