"""Validación de FIDELIDAD de los núcleos contra sus artículos, en el simulador holónomo ideal (sim_holo). Prerregistro: findings
§AAAAAA-89. Escribe comparadores/resultados/validacion_papers.json.

V-BB  Sanchez-Vaca, Sanchez-Ante, Abaunza (2026): 8 robots en círculo de radio 12 m (figura 2), r = 0.3, v_max = 0.7, a_max = 2.0,
      Δt = 0.1, tolerancia 0.1 m, parámetros finales (α 2, β 3, T_h 1.5, d_safe 2.1, N 40, |RV| 50, ip 0.85), escenarios S1–S10
      (tabla 1) × 10 corridas (semilla base 1009 + corrida; S9 con prioridades U[0,1] semilla 1009), BB-PSO y voraz, cota 'norma' y 'caja'.
V-AV  AVOCADO (código público, simple_example.py): 10 agentes en círculo de radio 3, r = 0.2 (radio ×1.1 en ORCA), v = 1, Δt = 0.1;
      agentes no cooperativos {0, 3, 4} (van rectos) o ninguno; 20 corridas (fase del círculo distinta). AVOCADO frente a ORCA.
V-OR  NH-ORCA en su núcleo holónomo (ORCA): mismos círculos, todos cooperativos.

Uso (desde theory_sim): .venv-rl/bin/python -m comparadores.validacion_papers [procesos]
"""
import json
import os
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

SALIDA = RAIZ / 'comparadores' / 'resultados' / 'validacion_papers.json'

# tabla 1 del artículo del profesor (8 robots)
def prioridades(S, n=8):
    i = np.arange(n)
    if S == 1:
        return [1.0] * n
    if S == 2:
        return [0.5] * n
    if S == 3:
        return list(np.linspace(1.0, 0.0, n))
    if S == 4:
        return list(np.linspace(0.0, 1.0, n))
    if S == 5:
        return [1.0] + [0.3] * (n - 1)
    if S == 6:
        k = n // 4
        return [1.0] * k + [0.4] * (n - k)
    if S == 7:
        return [1.0 if j % 2 == 0 else 0.3 for j in i]
    if S == 8:
        return list(0.5 + 0.5 * np.sin(2 * math.pi * i / n))
    if S == 9:
        return list(np.random.default_rng(1009).uniform(0.0, 1.0, n))
    if S == 10:
        return [0.9] * (n // 2) + [0.5] * (n - n // 2)
    raise ValueError(S)


# tabla 5 (BB-PSO) y 6 (voraz): (tiempo, distancia)
TABLA5 = {1: (31.09, 26.11), 2: (36.52, 30.06), 3: (35.78, 29.67), 4: (36.07, 30.04), 5: (36.70, 29.68), 6: (35.69, 29.49),
          7: (36.69, 29.48), 8: (35.99, 29.96), 9: (34.73, 29.00), 10: (34.62, 28.96)}
TABLA6 = {1: (31.28, 26.75), 2: (36.61, 29.67), 3: (36.31, 29.93), 4: (36.12, 30.17), 5: (38.08, 30.92), 6: (34.39, 29.08),
          7: (37.59, 30.55), 8: (37.41, 31.74), 9: (37.00, 30.40), 10: (34.05, 28.53)}


def _bb(args):
    S, corrida, voraz, cota = args
    from comparadores import sim_holo as SH
    from comparadores.metodos.bbpso import BBPSO, CfgBBPSO
    pr = prioridades(S)
    ag = SH.circulo(8, 12.0, 0.3, 0.7, 2.0, prioridades=pr, fase=math.pi / 2)
    cfg = CfgBBPSO(semilla_base=1009 + corrida, voraz=voraz, cota=cota)
    r = SH.correr(ag, lambda i: BBPSO(cfg), dt=0.1, T_max=150.0, tol_llegada=0.1)
    r.update(S=S, corrida=corrida, voraz=voraz, cota=cota)
    return r


def _av(args):
    metodo, corrida, nocoop = args
    from comparadores import sim_holo as SH
    from comparadores.metodos.avocado_dd import AVOCADO, CfgAVOCADO, CfgORCA
    coop = [i not in nocoop for i in range(10)]
    fase = 2 * math.pi * corrida / (10 * 20)
    ag = SH.circulo(10, 3.0, 0.2, 1.0, coop=coop, fase=fase)
    if metodo == 'avocado':
        cfg = CfgAVOCADO(dd=False, factor_radio=1.1, sigma=5e-4)
    else:
        cfg = CfgORCA(dd=False, factor_radio=1.1)
    r = SH.correr(ag, lambda i: AVOCADO(cfg, semilla=1000 * corrida + i), dt=0.1, T_max=60.0, tol_llegada=0.1, perturbar=1e-4,
                  semilla=corrida)
    col_coop = [(i, j) for i, j in r['pares_colision'] if coop[i] or coop[j]]
    r.update(metodo=metodo, corrida=corrida, nocoop=list(nocoop), col_coop=col_coop,
             llegaron_coop=int(sum(1 for i in range(10) if coop[i] and r['T_llegada'][i] is not None)), n_coop=int(sum(coop)))
    return r


def resumir_bb(R):
    out = {}
    for cota in ('norma', 'caja'):
        for voraz in (False, True):
            sel = [r for r in R if r['cota'] == cota and r['voraz'] == voraz]
            filas = {}
            for S in range(1, 11):
                rs = [r for r in sel if r['S'] == S]
                T = [np.mean([t for t in r['T_llegada'] if t is not None]) for r in rs]
                D = [np.mean(r['dist']) for r in rs]
                ref = (TABLA6 if voraz else TABLA5)[S]
                filas[S] = dict(T_media=float(np.mean(T)), T_std=float(np.std(T)), D_media=float(np.mean(D)), D_std=float(np.std(D)),
                                col=int(sum(r['pasos_con_colision'] for r in rs)), todos_llegan=all(r['llegaron'] == 8 for r in rs),
                                ref_T=ref[0], ref_D=ref[1], err_T=float(np.mean(T) / ref[0] - 1), err_D=float(np.mean(D) / ref[1] - 1))
            het = [r for r in sel if r['S'] not in (1, 2)]
            P = np.concatenate([r['prioridad'] for r in het])
            T = np.concatenate([[t if t is not None else np.nan for t in r['T_llegada']] for r in het])
            ok = ~np.isnan(T)
            from scipy.stats import spearmanr
            rho = spearmanr(P[ok], T[ok])
            out['%s|%s' % (cota, 'voraz' if voraz else 'bbpso')] = dict(
                escenarios=filas, B1_cero_colisiones=all(f['col'] == 0 for f in filas.values()),
                B2_todos_llegan=all(f['todos_llegan'] for f in filas.values()),
                B3_escenarios_dentro_15=int(sum(abs(f['err_T']) <= 0.15 and abs(f['err_D']) <= 0.15 for f in filas.values())),
                B4_spearman_P_T=float(rho.correlation), B4_p=float(rho.pvalue),
                T_global=float(np.mean([f['T_media'] for f in filas.values()])),
                D_global=float(np.mean([f['D_media'] for f in filas.values()])))
    for cota in ('norma', 'caja'):
        a, b = out['%s|bbpso' % cota], out['%s|voraz' % cota]
        out['B5_%s' % cota] = dict(dT_pct=100 * (a['T_global'] / b['T_global'] - 1), dD_pct=100 * (a['D_global'] / b['D_global'] - 1),
                                   ref=dict(dT_pct=-1.38, dD_pct=-1.78))
    return out


def resumir_av(R):
    out = {}
    for nocoop in ((), (0, 3, 4)):
        for m in ('avocado', 'orca'):
            rs = [r for r in R if r['metodo'] == m and tuple(r['nocoop']) == nocoop]
            out['%s|nocoop=%s' % (m, list(nocoop))] = dict(
                corridas=len(rs), corridas_con_colision_coop=int(sum(bool(r['col_coop']) for r in rs)),
                frac_coop_llegan=float(np.mean([r['llegaron_coop'] / r['n_coop'] for r in rs])),
                t_fin_medio=float(np.mean([r['t_fin'] for r in rs])),
                holgura_min=float(min(r['holgura_min'] for r in rs)))
    return out


def main_av(procesos=16):
    """sólo V-AV (repetición tras la corrección de §AAAAAA-90)."""
    jobs_av = [(m, k, nc) for m in ('avocado', 'orca') for nc in ((), (0, 3, 4)) for k in range(20)]
    with ProcessPoolExecutor(procesos) as ex:
        R_av = list(ex.map(_av, jobs_av))
    res = resumir_av(R_av)
    print(json.dumps(res, indent=1))
    out = SALIDA.with_name(os.environ.get('VAV_NOMBRE', 'validacion_av_v2.json'))
    out.write_text(json.dumps(dict(resumen=res, corridas_av=R_av), default=float))
    print('guardado', out)


def main(procesos=16):
    jobs_bb = [(S, k, v, c) for c in ('norma', 'caja') for v in (False, True) for S in range(1, 11) for k in range(10)]
    jobs_av = [(m, k, nc) for m in ('avocado', 'orca') for nc in ((), (0, 3, 4)) for k in range(20)]
    with ProcessPoolExecutor(procesos) as ex:
        R_av = list(ex.map(_av, jobs_av))
        print('AV', json.dumps(resumir_av(R_av), indent=1), flush=True)
        R_bb = list(ex.map(_bb, jobs_bb, chunksize=2))
    res = dict(V_BB=resumir_bb(R_bb), V_AV=resumir_av(R_av))
    print(json.dumps(res['V_BB'], indent=1, default=float))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(dict(resumen=res, corridas_bb=R_bb, corridas_av=R_av), default=float))
    print('guardado', SALIDA)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[2] == 'av':
        main_av(int(sys.argv[1]))
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 16)
