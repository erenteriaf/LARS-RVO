#!/usr/bin/env python3
"""[findings §AAAAAA-130, enmienda 1] Lo que añade la auditoría del diseño SIN cambiar b12.py (que corre el ajuste, A8):

  etapa2     A6/A7: top-3 elegible (errores = 0) por Q de cada método, re-evaluado en 500 episodios NUEVOS de 147 M; X_A = máximo Q ahí
  compuerta  A9 (G-130b): ORCA|MN, AVOCADO|MN, BBPSO|MN por sim_marco reproducen evals[0]; X_P por la ruta de 149 M reproduce evals[1]
  evaluar    149 M con los brazos de la enmienda (X_PH, B1s, X_Ae) y guarda de hashes (A8)

Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.post148.b12_enm {etapa2|compuerta|evaluar} [--procesos 18]
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from despliegue_marco.post148 import b12 as B  # noqa: E402

ETAPA2 = B.RES / 'b12_etapa2_147.json'
CELDAS_E2 = (('heterogeneo', None, None, 147_040_000, 150), ('extremos', None, None, 147_140_000, 150),
             ('iguales', None, None, 147_240_000, 100), ('extremos', 'gui_intercambio', 4, 147_340_000, 100))
HORIZONTES_N13 = dict(tau=4.7, tau_obst=0.75)          # A2: τ_d(α = 0.5) = 4·(0.35 + 1.65·0.5) y TAU_S
BRAZOS_149 = ('V15a|MN', 'B1|MN', 'B1s|MN', 'ORCA|MN', 'AVOCADO|MN', 'BBPSO|MN', 'ORCA_P|MN', 'AVOCADO_P|MN', 'BBPSO_P|MN',
              'ORCA_PH|MN', 'AVOCADO_PH|MN', 'ORCA_A|MN', 'AVOCADO_A|MN', 'BBPSO_A|MN', 'ORCA_Ae|MN', 'AVOCADO_Ae|MN', 'BBPSO_Ae|MN')
ARCHIVOS = ('b12.py', 'b12_enm.py', 'analizar_b12.py')


def _instalar_capas():
    """A3: X_Ae lleva la envoltura C1/C2 de N13 en MN (no lee el estado del planificador)."""
    from despliegue_marco import marco as MA
    from despliegue_marco.capas_neutras import CapasNeutras
    if getattr(MA, '_b12_capas_original', None) is None:
        MA._b12_capas_original = MA.crear_capas

        def crear_capas(marco, planificador):
            if marco == 'MN' and planificador.endswith('_Ae'):
                return CapasNeutras(envoltura_n13=True)
            return MA._b12_capas_original(marco, planificador)
        MA.crear_capas = crear_capas


def _ini(conf):
    B._ini(conf)
    _instalar_capas()


def _pool(procesos, conf):
    from v15 import mappo as MP
    return ProcessPoolExecutor(procesos, initializer=_ini, initargs=(conf,), mp_context=MP.mp.get_context('spawn'))


def _jobs(celdas):
    return [(tipo, fam, N, s) for (tipo, fam, N, base, n) in celdas for s in range(base, base + n)]


def _T(M):
    return float(np.mean([np.mean([min(t, m['T_max']) if t is not None else m['T_max'] for t in m['T_llegada']]) for m in M if 'error' not in m]))


# ------------------------------------------------------------------------------------------------ A6/A7
def etapa2(procesos):
    B._integridad()
    A = json.loads(B.AJUSTE.read_text())
    R = json.loads(ETAPA2.read_text()) if ETAPA2.exists() else {}
    R.update(prerregistro='findings §AAAAAA-130 enmienda 1 (A6/A7)', ajuste_sha256=B.sha(B.AJUSTE), celdas=[list(c) for c in CELDAS_E2])
    jobs_celda = _jobs(CELDAS_E2)
    with _pool(procesos, {}) as ex:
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
                nombre = '%s_e2_%02d' % (X, e['i'])
                conf = {nombre: (X, e['conf'])}
                futs[e['i']] = (e, [ex.submit(B._uno, (conf, ('%s|MN' % nombre, 'mezcla', s, tipo, fam, N))) for (tipo, fam, N, s) in jobs_celda])
            for i, (e, fs) in futs.items():
                M = [f.result() for f in fs]
                q, ex_, c, nerr = B.Q(M)
                R[X]['candidatos'].append(dict(i=i, conf=e['conf'], Q1=e['Q'], Q=q, exito_real=ex_, contacto=c, errores=nerr, T_restringido=_T(M),
                                               episodios=M))
                print('%-8s cand i=%2d  Q1=%.4f  Q2=%.4f  exito_real=%.3f  contacto=%.4f  err=%d' % (X, i, e['Q'], q, ex_, c, nerr), flush=True)
                ETAPA2.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))
            el = [c for c in R[X]['candidatos'] if c['errores'] == 0]
            R[X]['elegido'] = max(el, key=lambda c: (c['Q'], -c['contacto'], c['Q1']))['i']
            ch = next(c for c in R[X]['candidatos'] if c['i'] == R[X]['elegido'])
            bordes = [k for (k, lo, hi) in B.ESPACIOS[X] if min(ch['conf'][k] - lo, hi - ch['conf'][k]) < 0.02 * (hi - lo)]
            R[X]['en_frontera'] = bordes
            print('ELEGIDO %s i=%d %s  frontera=%s' % (X, ch['i'], json.dumps({k: round(v, 4) for k, v in ch['conf'].items()}), bordes), flush=True)
            ETAPA2.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))
    print('etapa 2 sha256', B.sha(ETAPA2))


def conf_A():
    R = json.loads(ETAPA2.read_text())
    out = {}
    for X in B.ESPACIOS:
        ch = next(c for c in R[X]['candidatos'] if c['i'] == R[X]['elegido'])
        out[X] = dict(ch['conf'])
    return out


# ------------------------------------------------------------------------------------------------ A9
def compuerta(procesos):
    B._integridad()
    A = json.loads(B.AJUSTE.read_text())
    conf = {'%s_P' % X: (X, B.plataforma(X)) for X in B.ESPACIOS}
    jobs_celda = [(tipo, fam, N, s) for (tipo, fam, N, base, n) in B.CELDAS_AJ for s in range(base, base + n)]
    ok = True
    with _pool(procesos, conf) as ex:
        for X in B.ESPACIOS:
            for brazo, ref in (('%s|MN' % X, A[X]['evals'][0]), ('%s_P|MN' % X, A[X]['evals'][1])):
                M = list(ex.map(B._uno, [(None, (brazo, 'mezcla', s, tipo, fam, N)) for (tipo, fam, N, s) in jobs_celda], chunksize=1))
                q, e, c, nerr = B.Q(M)
                T = _T(M)
                igual = (e == ref['exito_real'] and c == ref['contacto'] and T == ref['T_restringido'] and nerr == 0)
                ok &= igual
                print('%-12s exito_real %.4f/%.4f contacto %.4f/%.4f T %.4f/%.4f %s' % (brazo, e, ref['exito_real'], c, ref['contacto'], T,
                                                                                    ref['T_restringido'], 'OK' if igual else 'DIFIERE'), flush=True)
    print('G-130b', 'OK' if ok else 'FALLA')
    return ok


# ------------------------------------------------------------------------------------------------ 149 M
def conf_149():
    cA = conf_A()
    conf = {}
    for X in B.ESPACIOS:
        conf['%s_P' % X] = (X, B.plataforma(X))
        conf['%s_A' % X] = (X, dict(cA[X]))
        conf['%s_Ae' % X] = (X, dict(cA[X]))
        if X != 'BBPSO':
            c = B.plataforma(X)
            c.update(HORIZONTES_N13)
            conf['%s_PH' % X] = (X, c)
    return conf


def evaluar(procesos, n=(600, 600, 400, 400), brazos=BRAZOS_149):
    B._integridad()
    from despliegue_marco import sim_marco as SM
    from despliegue_marco import marco as MA
    conf = conf_149()
    huellas = dict(ajuste_sha256=B.sha(B.AJUSTE), etapa2_sha256=B.sha(ETAPA2), **{f: B.sha(AQUI / f) for f in ARCHIVOS})
    if B.EVAL.exists():
        R = json.loads(B.EVAL.read_text())
        distintas = {k: (R.get('huellas', {}).get(k), v) for k, v in huellas.items() if R.get('huellas', {}).get(k) != v}
        if distintas:
            raise SystemExit('NO CORRE (A8): el JSON de 149 M existente tiene otras huellas: %s' % distintas)
    else:
        R = dict(prerregistro='findings §AAAAAA-130 + enmienda 1', banco=149, n=list(n), huellas=huellas, hashes=MA.hashes_paquete(),
                 conf={k: v[1] for k, v in conf.items()}, brazos={})
        B.EVAL.write_text(json.dumps(R))
    jobs_celda = [(tipo, fam, N, s) for (tipo, fam, N, d), nn in zip(SM.CELDAS, n) for s in range(149_000_000 + d, 149_000_000 + d + nn)]
    with _pool(procesos, conf) as ex:
        for b in brazos:
            if b in R['brazos'] and len(R['brazos'][b]) == len(jobs_celda):
                print('ya está', b)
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
            B.EVAL.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))
    print('guardado', B.EVAL)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('fase', choices=('etapa2', 'compuerta', 'evaluar'))
    ap.add_argument('--procesos', type=int, default=18)
    a = ap.parse_args(argv)
    if a.fase == 'etapa2':
        return etapa2(a.procesos)
    if a.fase == 'compuerta':
        sys.exit(0 if compuerta(a.procesos) else 1)
    return evaluar(a.procesos)


if __name__ == '__main__':
    main()
