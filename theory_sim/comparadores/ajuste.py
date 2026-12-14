"""Reajuste de los comparadores a la arena SWAN con el PROCEDIMIENTO DE AJUSTE de cada artículo (decisión del usuario 2026-11-18:
«Literal + reajustado»). Prerregistro: findings §AAAAAA-93. Simulación SWAN (sim_swan, métodos puros), banco de AJUSTE 130 970 000 + k,
los MISMOS N_EP episodios pareados en cada evaluación, MISMO presupuesto (N_EVAL evaluaciones) y MISMO criterio para los tres:

  S = 1000·(fracción de episodios con contacto) + media(J_σ)/T_max       (menor es mejor)
  — el puntaje del artículo del profesor (ec. 15: penalización de colisión 1000 + tiempo/distancia), con J_σ de V14 (tiempo de llegada
  ponderado; T_max si no llega) como término de eficiencia (la distancia no se exporta del entorno; declarado).

Orden: (1) NH-ORCA, (2) DD-AVOCADO, (3) BB-PSO con la envoltura D8 usando el T y ε_max elegidos para NH-ORCA (la envoltura ES la de
NH-ORCA; así BB-PSO no se queda con el T = 0.35 que penaliza a todos).
  NH-ORCA     optimización bayesiana (GP, Matérn 5/2, EI; implementación propia en NumPy/SciPy) sobre T ∈ [0.35, 1.6] s,
              ε_max ∈ [0.03, 0.12] m, τ = τ_obst ∈ [1, 6] s.  8 iniciales (hipercubo latino) + 28 de BO = 36.
  DD-AVOCADO  igual (AVOCADO ajustó sus parámetros con BO) sobre T, ε_max, τ y la opinión: a ∈ [0.3, 3], κ ∈ [1, 20], ε ∈ [0.5, 6],
              δ ∈ [0.1, 0.9] (c = 0.7, d = 2, b = 0 fijos, tabla I). 8 + 28 = 36.
  BB-PSO      búsqueda en rejilla por etapas del artículo (§3.2.1): I α ∈ {1,2,3} × β ∈ {3,5,7,9} (12); II T_h ∈ {1.5,2,2.5,3} ×
              d_safe ∈ {1.2,1.6,1.8,2.1}·(R_B/0.3) (16; d_safe a la escala del cuerpo SWAN, declarado); III N ∈ {20,40} × |RV| ∈ {30,50}
              × ip ∈ {0.75,0.85} (8). 36. Base de la etapa I: los valores finales del artículo (con d_safe escalado).
Uso (desde theory_sim): .venv-rl/bin/python -u -m comparadores.ajuste [procesos]   (reanuda desde comparadores/resultados/ajuste.json)
"""
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import norm

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from comparadores import sim_swan as SW  # noqa: E402

BANCO = 130_970_000
N_EP = 80
N_INI, N_BO = 8, 28
SALIDA = RAIZ / 'comparadores' / 'resultados' / 'ajuste.json'
ESC_R = 0.2301 / 0.3

ESPACIOS = {
    'orca': [('T', 0.35, 1.6), ('eps_max', 0.03, 0.12), ('tau', 1.0, 6.0)],
    'avocado': [('T', 0.35, 1.6), ('eps_max', 0.03, 0.12), ('tau', 1.0, 6.0), ('a', 0.3, 3.0), ('kappa', 1.0, 20.0),
                ('eps_e', 0.5, 6.0), ('delta_A', 0.1, 0.9)],
}


def kw_de(metodo, x):
    kw = {k: float(v) for (k, _, _), v in zip(ESPACIOS[metodo], x)}
    kw['tau_obst'] = kw['tau']
    return kw


def evaluar(ex, metodo, kw):
    sem = [BANCO + k for k in range(N_EP)]
    jobs = [(metodo, s, k % 2 == 1, kw) for k, s in enumerate(sem)]
    M = list(ex.map(SW._episodio, jobs, chunksize=1))
    cont = float(np.mean([m['contacto'] is not None for m in M]))
    J = float(np.mean([m['J_sigma'] / m['T_max'] for m in M]))
    return dict(S=1000.0 * cont + J, contacto=cont, J_norm=J, exito=float(np.mean([m['exito'] for m in M])),
                inversiones=float(np.mean([x for m in M for x in m['inversiones_por_min']])),
                ms_tick=float(np.mean([m['ms_por_tick'] for m in M])))


# ---------------------------------------------------------------- BO (GP Matérn 5/2 + EI)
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
    C = rng.random((n_cand, d))
    yl = np.log1p(y - y.min() + 1e-6)                # S abarca órdenes de magnitud (penalización 1000): se modela log
    mu, sd = _gp(X, yl, C)
    best = yl.min()
    z = (best - mu) / sd
    ei = (best - mu) * norm.cdf(z) + sd * norm.pdf(z)
    return C[int(np.argmax(ei))]


def lhs(n, d, rng):
    return (np.argsort(rng.random((n, d)), 0) + rng.random((n, d))) / n


def escalar(metodo, u):
    return np.array([lo + ui * (hi - lo) for (_, lo, hi), ui in zip(ESPACIOS[metodo], u)])


def cargar():
    return json.loads(SALIDA.read_text()) if SALIDA.exists() else {}


def guardar(R):
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(R, indent=1, default=float))


def bo(ex, metodo, R):
    reg = R.setdefault(metodo, {'evals': []})
    rng = np.random.default_rng({'orca': 9301, 'avocado': 9302}[metodo])
    d = len(ESPACIOS[metodo])
    U0 = lhs(N_INI, d, rng)
    while len(reg['evals']) < N_INI + N_BO:
        i = len(reg['evals'])
        if i < N_INI:
            u = U0[i]
        else:
            X = np.array([e['u'] for e in reg['evals']])
            y = np.array([e['S'] for e in reg['evals']])
            u = proponer(X, y, d, np.random.default_rng(10_000 + i))
        kw = kw_de(metodo, escalar(metodo, u))
        t0 = time.time()
        r = evaluar(ex, metodo, kw)
        r.update(u=[float(x) for x in u], kw=kw, i=i, seg=time.time() - t0)
        reg['evals'].append(r)
        guardar(R)
        print(metodo, i, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k != 'u'}), flush=True)
    best = min(reg['evals'], key=lambda e: e['S'])
    reg['mejor'] = best
    guardar(R)
    return best


def rejilla_bbpso(ex, R, T_nh, eps_max, clave='bbpso_dd', extra=None):
    """clave/extra [2026-11-23]: la rejilla de la corrección D5′ se guarda en R['bbpso_dd_Omov'] con extra = {'O_moviles': True}."""
    reg = R.setdefault(clave, {'evals': []})
    base = dict(alfa=2.0, beta=3.0, T_h=1.5, d_safe=2.1 * ESC_R, n_iter=40, n_rv=50, ip=0.85, T_nh=T_nh, eps_max=eps_max, **(extra or {}))
    etapas = [[dict(alfa=a, beta=b) for a in (1.0, 2.0, 3.0) for b in (3.0, 5.0, 7.0, 9.0)],
              [dict(T_h=t, d_safe=ds * ESC_R) for t in (1.5, 2.0, 2.5, 3.0) for ds in (1.2, 1.6, 1.8, 2.1)],
              [dict(n_iter=n, n_rv=rv, ip=ip) for n in (20, 40) for rv in (30, 50) for ip in (0.75, 0.85)]]
    hechos = {json.dumps(e['kw'], sort_keys=True): e for e in reg['evals']}
    cur = dict(base)
    for k, etapa in enumerate(etapas):
        res = []
        for cambio in etapa:
            kw = dict(cur, **cambio)
            key = json.dumps(kw, sort_keys=True)
            if key in hechos:
                r = hechos[key]
            else:
                t0 = time.time()
                r = evaluar(ex, 'bbpso_dd', kw)
                r.update(kw=kw, etapa=k + 1, seg=time.time() - t0)
                reg['evals'].append(r)
                hechos[key] = r
                guardar(R)
                print(clave, 'etapa', k + 1, json.dumps({a: (round(b, 4) if isinstance(b, float) else b) for a, b in r.items()}),
                      flush=True)
            res.append(r)
        cur = dict(min(res, key=lambda e: e['S'])['kw'])
    reg['mejor'] = min((e for e in reg['evals'] if e['kw'] == cur), key=lambda e: e['S'])
    guardar(R)
    return reg['mejor']


def main(procesos=18):
    R = cargar()
    R['banco'], R['n_ep'] = BANCO, N_EP
    with ProcessPoolExecutor(procesos, initializer=SW._ini, initargs=(True,)) as ex:
        b_orca = bo(ex, 'orca', R)
        bo(ex, 'avocado', R)
        rejilla_bbpso(ex, R, b_orca['kw']['T'], b_orca['kw']['eps_max'])
    print('FIN', json.dumps({m: R[m]['mejor'] for m in ('orca', 'avocado', 'bbpso_dd')}, default=float), flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 18)
