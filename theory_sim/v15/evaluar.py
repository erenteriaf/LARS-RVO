"""[v15] Evaluación pareada de brazos (validación, selección, calibración y confirmatorio de V15).

Brazos (política determinista; episodios PAREADOS: la misma semilla da la misma escena, plantas, procesos de sensor y σ en todos):
  'B1'      nominal SIN regla (α = 0.5 para toda σ), capas de despliegue activas.
  'B1h'     nominal CON la regla a mano α(σ) = 0.5 + 0.5(0.5 − σ) (lo que hoy da el orden), capas activas.
  'V15'     la política (variante del actor), etapa B, σ reales.
  'abl'     la misma política con σ = 0.5 de conducta en todos (red y regla): ablación total (MET-5 «abl-total»).
  'V14a'/'V14m'  políticas V14 desplegadas (rl/results/v14/{alfa,mov}/politica_seleccionada.npz, NumPy de v14s) corriendo en el entorno
            V15 con obs[:113], su acción de V14 y la regla a mano (como se desplegaron), capas activas.
σ por semilla (generador derivado de la semilla, independiente del brazo): 'simetrico' (todas 0.5), 'heterogeneo' (independientes de
{0, .25, .5, .75, 1}), 'extremos' ({1, 1, 0, 0}[:N] permutadas; MET-4) e 'iguales' (todas iguales a una de {0, .25, .75, 1}).
"""
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from v15 import conflictos as CO
from v15 import entorno as EN
from v15 import mappo as MP
from v15 import perfil as PF
from v15 import red as RD
from v15.protocolo import RESULTADOS

SIGMAS = MP.SIGMAS_B
RAIZ = Path(__file__).resolve().parent.parent
V14_NPZ = {'V14a': RAIZ / 'rl' / 'results' / 'v14' / 'alfa' / 'politica_seleccionada.npz',
           'V14m': RAIZ / 'rl' / 'results' / 'v14' / 'mov' / 'politica_seleccionada.npz'}


def sigmas_de(semilla, N, tipo):
    rng = np.random.default_rng([int(semilla), 55])
    u = rng.integers(len(SIGMAS), size=N)
    perm = rng.permutation(4)
    e = int(rng.integers(len(MP.SIGMAS_IGUALES)))
    if tipo == 'simetrico':
        return [0.5] * N
    if tipo == 'heterogeneo':
        return [float(SIGMAS[k]) for k in u]
    if tipo == 'extremos':
        base = [1.0, 1.0, 0.0, 0.0] if N == 4 else ([1.0, 0.0, 0.0] if N == 3 else [1.0, 0.0])
        return [base[k] for k in [x for x in perm if x < N]]
    if tipo == 'iguales':
        return [float(MP.SIGMAS_IGUALES[e])] * N
    raise ValueError(tipo)


def _cfg_ep(estrato, familia=None, N=None):
    return dict(estrato=estrato, familia=familia, N=N)


def _N_de(semilla, estrato, familia, N):
    return EN.Episodio(EN.CfgEpisodio(estrato=estrato, familia=familia, N=N), semilla).reset()[0].shape[0]


def _episodio_v14(brazo, estrato, semilla, sig, familia=None, N=None):
    """política V14 (NumPy de v14s) en el entorno V15: obs[:113], acción de V14, regla a mano, capas activas."""
    from v14s import exportar as EX14
    pol = EX14.PoliticaNP(str(V14_NPZ[brazo]))
    modo = 'alfa' if brazo == 'V14a' else 'mov'
    ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo=modo, familia=familia, N=N, sigmas=tuple(sig), guiones=tuple([None] * len(sig)),
                                    variante='mano', accion_v14=True), semilla)
    obs, info = ep.reset()
    h = [pol.h0() for _ in range(ep.N)]
    while True:
        acc = np.zeros((ep.N, 2))
        for i in range(ep.N):
            mu, h[i] = pol.paso(obs[i, :EN.OBS_V14], float(np.float32(info['sigma_ef'][i])), h[i], 'B')
            mu = np.clip(np.asarray(mu, float).reshape(-1), -1.0, 1.0)
            acc[i, :len(mu)] = mu
        obs, _, te, tr, info = ep.step(acc)
        if te or tr:
            return info['metricas']


def _nominal(estrato, semilla, sig, variante, familia=None, N=None):
    ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo='nominal', familia=familia, N=N, sigmas=tuple(sig),
                                    guiones=tuple([None] * len(sig)), variante=variante), semilla)
    ep.reset()
    while True:
        _, _, te, tr, info = ep.step(None)
        if te or tr:
            return info['metricas']


def _uno(args):
    pesos, modelo, variante, brazo, estrato, semilla, tipo, familia, N = args
    torch.set_num_threads(1)
    Nr = _N_de(semilla, estrato, familia, N)
    sig = sigmas_de(semilla, Nr, tipo)
    if brazo == 'B1':
        m = _nominal(estrato, semilla, sig, 'aprendida', familia, N)
    elif brazo == 'B1h':
        m = _nominal(estrato, semilla, sig, 'mano', familia, N)
    elif brazo in V14_NPZ:
        m = _episodio_v14(brazo, estrato, semilla, sig, familia, N)
    else:
        actor = MP._actor_local(RD.D_ACC, pesos, variante)
        cfg = MP.CfgEntreno(modelo=modelo, estrato=estrato, p_guion=0.0, variante=variante)
        sc = [0.5] * Nr if brazo == 'abl' else None
        _, m = MP.episodio(actor, cfg, semilla, determinista=True, guiones=[None] * Nr, sigmas=sig, sigma_conducta=sc, etapa='B',
                           familia=familia, N_esc=N)
    m['sigmas'] = sig
    m['semilla'] = int(semilla)
    m['tipo'] = tipo
    m['brazo'] = brazo
    return m


def correr(pesos, modelo, variante, brazos, estrato, semillas, tipo='heterogeneo', procesos=16, familia=None, N=None):
    jobs = [(pesos, modelo, variante, b, estrato, int(s), tipo, familia, N) for b in brazos for s in semillas]
    with ProcessPoolExecutor(procesos, initializer=MP._ini_trabajador, initargs=(PF.RESUMEN,), mp_context=MP.mp.get_context('spawn')) as ex:
        res = list(ex.map(_uno, jobs, chunksize=4))
    out = {b: [] for b in brazos}
    for j, m in zip(jobs, res):
        out[j[3]].append(m)
    return out


def _cat(M, k):
    return [x for m in M for x in m[k] if x is not None]


def resumen(M):
    """agregados de un brazo (MET-1): P_ok sobre conflictos |Δσ| >= 0.5, titubeo de decisión (estimador de razón), recorrido, giro."""
    ok = sum(m['p_ok'][0] for m in M)
    tot = sum(m['p_ok'][1] for m in M)
    emp = sum(m['p_ok'][2] for m in M)
    inv = sum(sum(m['inv_dec']) for m in M)
    minutos = sum(sum(m['t_nav']) for m in M) / 60.0
    return dict(n=len(M), exito=float(np.mean([m['exito'] for m in M])), exito_real=float(np.mean([m['exito_real'] for m in M])),
                contactos=int(sum(1 for m in M if m['contacto'])),
                contactos_robot=int(sum(1 for m in M if m['contacto'] == 'robot')),
                J_sigma=float(np.mean([m['J_sigma'] for m in M])), J_sigma10=float(np.mean([m['J_sigma10'] for m in M])),
                T_medio=float(np.mean([m['T_medio'] for m in M])), makespan=float(np.mean([m['makespan'] for m in M])),
                p_ok=float(ok / tot) if tot else float('nan'), conflictos=tot, empates=emp,
                inv_dec_por_min=float(inv / minutos) if minutos else float('nan'),
                inv_sis_por_min=float(sum(sum(m['inv_sis']) for m in M) / minutos) if minutos else float('nan'),
                recorrido_recta_mediana=float(np.median(_cat(M, 'recorrido_recta'))) if _cat(M, 'recorrido_recta') else float('nan'),
                giro_excedente_mediana=float(np.median(_cat(M, 'giro_excedente_grados'))),
                giro_total_mediana=float(np.median(_cat(M, 'giro_total_grados'))),
                frac_parado=float(np.mean(_cat(M, 'frac_parado'))), frac_escudo=float(np.mean(_cat(M, 'frac_escudo'))))


def p_ok_ic(M, nivel=0.975, n_boot=4000, semilla=0):
    """P_ok con IC percentil por remuestreo de EPISODIOS (estimador de razón Σok/Σtot)."""
    ok = np.array([m['p_ok'][0] for m in M], float)
    tot = np.array([m['p_ok'][1] for m in M], float)
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(M), size=(n_boot, len(M)))
    b = ok[idx].sum(1) / np.maximum(tot[idx].sum(1), 1)
    al = (1 - nivel) / 2
    return dict(p_ok=float(ok.sum() / max(tot.sum(), 1)), ic=[float(np.quantile(b, al)), float(np.quantile(b, 1 - al))], conflictos=int(tot.sum()))


def dif_p_ok(MA, MB, nivel=0.975, n_boot=4000, semilla=0):
    """P_ok(A) − P_ok(B) pareado por episodio, IC percentil."""
    assert [m['semilla'] for m in MA] == [m['semilla'] for m in MB]
    oa, ta = np.array([m['p_ok'][0] for m in MA], float), np.array([m['p_ok'][1] for m in MA], float)
    ob, tb = np.array([m['p_ok'][0] for m in MB], float), np.array([m['p_ok'][1] for m in MB], float)
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(MA), size=(n_boot, len(MA)))
    d = oa[idx].sum(1) / np.maximum(ta[idx].sum(1), 1) - ob[idx].sum(1) / np.maximum(tb[idx].sum(1), 1)
    al = (1 - nivel) / 2
    return dict(diferencia=float(oa.sum() / max(ta.sum(), 1) - ob.sum() / max(tb.sum(), 1)),
                ic=[float(np.quantile(d, al)), float(np.quantile(d, 1 - al))], nivel=nivel)


def inv_ic(M, nivel=0.975, n_boot=4000, semilla=0):
    """inversiones de decisión por minuto (Σ eventos / Σ minutos) con IC por episodios."""
    e = np.array([sum(m['inv_dec']) for m in M], float)
    t = np.array([sum(m['t_nav']) / 60.0 for m in M], float)
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(M), size=(n_boot, len(M)))
    b = e[idx].sum(1) / np.maximum(t[idx].sum(1), 1e-9)
    al = (1 - nivel) / 2
    return dict(tasa=float(e.sum() / max(t.sum(), 1e-9)), ic=[float(np.quantile(b, al)), float(np.quantile(b, 1 - al))])


def razon_pareada(MA, MB, nivel=0.975, n_boot=4000, semilla=0):
    """r = media J_σ(A) / media J_σ(B) sobre los mismos episodios, con intervalo percentil por remuestreo de episodios."""
    a = np.array([m['J_sigma'] for m in MA])
    b = np.array([m['J_sigma'] for m in MB])
    assert [m['semilla'] for m in MA] == [m['semilla'] for m in MB]
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    rb = a[idx].mean(1) / b[idx].mean(1)
    al = (1 - nivel) / 2
    return dict(r=float(a.mean() / b.mean()), ic=[float(np.quantile(rb, al)), float(np.quantile(rb, 1 - al))], nivel=nivel)


def pendiente_sigma(M):
    """pendiente de T_i/T_max (no llegada = 1) frente a σ_i, con IC por remuestreo de episodios."""
    xs, ys, ep = [], [], []
    for k, m in enumerate(M):
        for i, s in enumerate(m['sigmas']):
            T = m['T_llegada'][i]
            xs.append(s)
            ys.append((T if T is not None else m['T_max']) / m['T_max'])
            ep.append(k)
    xs, ys, ep = map(np.array, (xs, ys, ep))

    def ajuste(mask):
        x, y = xs[mask], ys[mask]
        return float(np.polyfit(x, y, 1)[0]) if np.ptp(x) > 0 else float('nan')
    rng = np.random.default_rng(1)
    bs = []
    for _ in range(1000):
        sel = rng.integers(0, len(M), len(M))
        mask = np.concatenate([np.nonzero(ep == s)[0] for s in sel])
        x, y = xs[mask], ys[mask]
        if np.ptp(x) > 0:
            bs.append(np.polyfit(x, y, 1)[0])
    return dict(pendiente=ajuste(np.ones(len(xs), bool)), ic95=[float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))],
                nota='sustituto de la pendiente de Δ_i = T_i − T_i^solo (declarado)')


def diferencia_pareada(MA, MB, clave, nivel=0.975, n_boot=4000, semilla=0):
    """media de (A − B) de una cantidad por episodio (p. ej. contacto 0/1) con intervalo percentil por remuestreo de escenas."""
    a = np.array([float(f(m)) for m, f in zip(MA, [clave] * len(MA))])
    b = np.array([float(f(m)) for m, f in zip(MB, [clave] * len(MB))])
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    d = (a[idx] - b[idx]).mean(1)
    al = (1 - nivel) / 2
    return dict(diferencia=float((a - b).mean()), ic=[float(np.quantile(d, al)), float(np.quantile(d, 1 - al))], nivel=nivel)


def tasa_ic(M, f, nivel=0.975, n_boot=4000, semilla=0):
    x = np.array([float(f(m)) for m in M])
    rng = np.random.default_rng(semilla)
    bs = x[rng.integers(0, len(x), size=(n_boot, len(x)))].mean(1)
    al = (1 - nivel) / 2
    return dict(media=float(x.mean()), ic=[float(np.quantile(bs, al)), float(np.quantile(bs, 1 - al))], nivel=nivel)


__all__ = ['correr', 'resumen', 'razon_pareada', 'p_ok_ic', 'dif_p_ok', 'inv_ic', 'diferencia_pareada', 'tasa_ic', 'math', 'CO', 'json']
