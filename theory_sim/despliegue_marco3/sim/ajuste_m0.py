#!/usr/bin/env python3
"""[findings §AAAAAA-133, B1] Comparadores re-ajustados en su marco NATIVO M0 (X_0) y evaluación en 149 M (sub-rangos nuevos).

Es la BO de `despliegue_marco/post148/b12.py` (mismos espacios, semillas de BO, 3 semillas + 5 LHS + 28 BO = 36 evaluaciones,
Q = exito_real − 10·max(0, c − 0.005)) y la etapa 2 de `b12_enm.py` (top-3 elegibles en 500 episodios nuevos), con DOS cambios
declarados: el marco es M0 (CapasPuras: sólo límites + llegada) y las semillas son sub-rangos nuevos de 147 M. Nada congelado se toca:
se importan las funciones de b12 (que ya envuelven `despliegue_marco.marco.crear_planificador` en cada proceso).

Uso (desde theory_sim):
  .venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 ajuste   [--procesos 18]   # 36 evaluaciones × 120 episodios por método (reanuda)
  .venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 etapa2   [--procesos 18]   # top-3 × 500 episodios -> X_0
  .venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 evaluar  [--procesos 18]   # 149 M: 8 brazos × 2000 episodios pareados
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from despliegue_marco.post148 import b12 as B  # noqa: E402

RES = AQUI.parent / 'resultados'
AJUSTE = RES / 'm0_ajuste_147.json'
ETAPA2 = RES / 'm0_etapa2_147.json'
EVAL = RES / 'sim_149_m3.json'
MARCO = 'M0'

CELDAS_AJ = (('heterogeneo', None, None, 147_410_000, 36), ('extremos', None, None, 147_510_000, 36),
             ('iguales', None, None, 147_610_000, 24), ('extremos', 'gui_intercambio', 4, 147_710_000, 24))
CELDAS_E2 = (('heterogeneo', None, None, 147_420_000, 150), ('extremos', None, None, 147_520_000, 150),
             ('iguales', None, None, 147_620_000, 100), ('extremos', 'gui_intercambio', 4, 147_720_000, 100))
CELDAS_149 = (('heterogeneo', None, None, 149_650_000, 600), ('extremos', None, None, 149_750_000, 600),
              ('iguales', None, None, 149_850_000, 400), ('extremos', 'gui_intercambio', 4, 149_950_000, 400))
BRAZOS_149 = ('V15a|M15', 'V15a|MN', 'ORCA_0|M0', 'AVOCADO_0|M0', 'BBPSO_0|M0', 'ORCA_A|MN', 'AVOCADO_A|MN', 'BBPSO_A|MN')


def _jobs(celdas):
    return [(tipo, fam, N, s) for (tipo, fam, N, base, n) in celdas for s in range(base, base + n)]


def _dump(p, R):
    p.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))


def _T(M):
    return float(np.mean([np.mean([min(t, m['T_max']) if t is not None else m['T_max'] for t in m['T_llegada']])
                          for m in M if 'error' not in m]))


# ------------------------------------------------------------------------------------------------ etapa 1 (= b12.ajuste con M0)
def ajuste(procesos):
    B._integridad()
    R = json.loads(AJUSTE.read_text()) if AJUSTE.exists() else {}
    R.update(prerregistro='findings §AAAAAA-133 B1', marco=MARCO, celdas=[list(c) for c in CELDAS_AJ],
             codigo_sha256=B.sha(__file__), b12_sha256=B.sha(B.__file__))
    jobs_celda = _jobs(CELDAS_AJ)
    U0 = {X: B.lhs(B.N_LHS, len(B.ESPACIOS[X]), np.random.default_rng(B.SEMILLA_BO[X])) for X in B.ESPACIOS}
    for X in B.ESPACIOS:
        R.setdefault(X, {'evals': []})
    with B._pool(procesos, {}) as ex:
        while any(len(R[X]['evals']) < B.N_EVAL for X in B.ESPACIOS):
            t0 = time.time()
            lote, futs = {}, {}
            for X in B.ESPACIOS:
                reg = R[X]
                if len(reg['evals']) >= B.N_EVAL:
                    continue
                c, u = B._siguiente(X, reg, U0[X])
                nombre = '%s_m0aj%02d' % (X, len(reg['evals']))
                lote[X] = (c, u, nombre)
                conf = {nombre: (X, c)}
                futs[X] = [ex.submit(B._uno, (conf, ('%s|%s' % (nombre, MARCO), 'mezcla', s, tipo, fam, N)))
                           for (tipo, fam, N, s) in jobs_celda]
            for X, fs in futs.items():
                M = [f.result() for f in fs]
                q, e, c_, nerr = B.Q(M)
                c, u, nombre = lote[X]
                r = dict(i=len(R[X]['evals']), conf=c, u=u, Q=q, exito_real=e, contacto=c_, errores=nerr, T_restringido=_T(M),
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
    for X in B.ESPACIOS:
        R[X]['mejor'] = max(R[X]['evals'], key=lambda e: (e['Q'], -e['contacto'], -e['i']))
        print('MEJOR', X, json.dumps(R[X]['mejor']['conf']), 'Q=%.4f exito_real=%.3f contacto=%.4f' % (
            R[X]['mejor']['Q'], R[X]['mejor']['exito_real'], R[X]['mejor']['contacto']), flush=True)
    AJUSTE.write_text(json.dumps(R, indent=1))
    print('ajuste M0 congelado sha256', B.sha(AJUSTE), flush=True)


# ------------------------------------------------------------------------------------------------ etapa 2 (= b12_enm.etapa2 con M0)
def etapa2(procesos):
    B._integridad()
    A = json.loads(AJUSTE.read_text())
    R = json.loads(ETAPA2.read_text()) if ETAPA2.exists() else {}
    R.update(prerregistro='findings §AAAAAA-133 B1 (etapa 2)', marco=MARCO, ajuste_sha256=B.sha(AJUSTE), celdas=[list(c) for c in CELDAS_E2])
    jobs_celda = _jobs(CELDAS_E2)
    with B._pool(procesos, {}) as ex:
        for X in B.ESPACIOS:
            ev = A[X]['evals']
            if len(ev) < B.N_EVAL:
                raise SystemExit('ajuste incompleto para %s' % X)
            top = sorted([e for e in ev if e['errores'] == 0], key=lambda e: (-e['Q'], e['contacto'], e['i']))[:3]
            R.setdefault(X, {'candidatos': []})
            hechos = {c['i'] for c in R[X]['candidatos']}
            futs = {}
            for e in top:
                if e['i'] in hechos:
                    continue
                nombre = '%s_m0e2_%02d' % (X, e['i'])
                conf = {nombre: (X, e['conf'])}
                futs[e['i']] = (e, [ex.submit(B._uno, (conf, ('%s|%s' % (nombre, MARCO), 'mezcla', s, tipo, fam, N)))
                                    for (tipo, fam, N, s) in jobs_celda])
            for i, (e, fs) in futs.items():
                M = [f.result() for f in fs]
                q, ex_, c, nerr = B.Q(M)
                R[X]['candidatos'].append(dict(i=i, conf=e['conf'], Q1=e['Q'], Q=q, exito_real=ex_, contacto=c, errores=nerr,
                                               T_restringido=_T(M), episodios=M))
                print('%-8s cand i=%2d  Q1=%.4f  Q2=%.4f  exito_real=%.3f  contacto=%.4f  err=%d' % (X, i, e['Q'], q, ex_, c, nerr), flush=True)
                _dump(ETAPA2, R)
            el = [c for c in R[X]['candidatos'] if c['errores'] == 0]
            R[X]['elegido'] = max(el, key=lambda c: (c['Q'], -c['contacto'], c['Q1']))['i']
            ch = next(c for c in R[X]['candidatos'] if c['i'] == R[X]['elegido'])
            R[X]['en_frontera'] = [k for (k, lo, hi) in B.ESPACIOS[X] if min(ch['conf'][k] - lo, hi - ch['conf'][k]) < 0.02 * (hi - lo)]
            print('ELEGIDO %s i=%d %s  frontera=%s' % (X, ch['i'], json.dumps({k: round(v, 4) for k, v in ch['conf'].items()}),
                                                     R[X]['en_frontera']), flush=True)
            _dump(ETAPA2, R)
    print('etapa 2 M0 sha256', B.sha(ETAPA2), flush=True)


def conf_0():
    R = json.loads(ETAPA2.read_text())
    return {X: dict(next(c for c in R[X]['candidatos'] if c['i'] == R[X]['elegido'])['conf']) for X in B.ESPACIOS}


def conf_149():
    from despliegue_marco.post148 import b12_enm as E
    c0, cA = conf_0(), E.conf_A()
    conf = {}
    for X in B.ESPACIOS:
        conf['%s_0' % X] = (X, c0[X])
        conf['%s_A' % X] = (X, dict(cA[X]))
    return conf


# ------------------------------------------------------------------------------------------------ 149 M (sub-rangos nuevos)
def evaluar(procesos, brazos=BRAZOS_149):
    B._integridad()
    from despliegue_marco import marco as MA
    conf = conf_149()
    huellas = dict(ajuste_sha256=B.sha(AJUSTE), etapa2_sha256=B.sha(ETAPA2), codigo_sha256=B.sha(__file__), b12_sha256=B.sha(B.__file__))
    if EVAL.exists():
        R = json.loads(EVAL.read_text())
        distintas = {k: (R.get('huellas', {}).get(k), v) for k, v in huellas.items() if R.get('huellas', {}).get(k) != v}
        if distintas:
            raise SystemExit('NO CORRE: el JSON de 149 M existente tiene otras huellas: %s' % distintas)
    else:
        R = dict(prerregistro='findings §AAAAAA-133', banco=149, celdas=[list(c) for c in CELDAS_149], huellas=huellas,
                 hashes=MA.hashes_paquete(), conf={k: v[1] for k, v in conf.items()}, brazos={})
        _dump(EVAL, R)
    jobs_celda = _jobs(CELDAS_149)
    with B._pool(procesos, conf) as ex:
        for b in brazos:
            if b in R['brazos'] and len(R['brazos'][b]) == len(jobs_celda):
                print('ya está', b, flush=True)
                continue
            t0 = time.time()
            M = list(ex.map(B._uno, [(None, (b, 'mezcla', s, tipo, fam, N)) for (tipo, fam, N, s) in jobs_celda], chunksize=1))
            R['brazos'][b] = M
            ok = [m for m in M if 'error' not in m]
            print('%-14s n=%d errores=%d exito_real=%.3f contacto=%.4f  %.0f s' % (
                b, len(M), len(M) - len(ok), np.mean([m['exito_real'] for m in ok]), np.mean([m['contacto'] is not None for m in ok]),
                time.time() - t0), flush=True)
            for m in [m for m in M if 'error' in m][:2]:
                print('   ERROR', m['semilla'], m['error'], m['traza'][-600:], flush=True)
            _dump(EVAL, R)
    print('guardado', EVAL, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('fase', choices=('ajuste', 'etapa2', 'evaluar', 'todo'))
    ap.add_argument('--procesos', type=int, default=18)
    a = ap.parse_args(argv)
    if a.fase in ('ajuste', 'todo'):
        ajuste(a.procesos)
    if a.fase in ('etapa2', 'todo'):
        etapa2(a.procesos)
    if a.fase in ('evaluar', 'todo'):
        evaluar(a.procesos)


if __name__ == '__main__':
    main()
