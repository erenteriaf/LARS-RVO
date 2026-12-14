"""V13 fase 2: evaluación pareada de brazos (ESPEC_FASE2 §4; modelo_v13.tex §10).

Brazos: 'B1' (N13 + E13, sin política), 'B2' (rama simétrica sola, μ = μ0; los agentes ACTÚAN con σ = 0.5 aunque las prioridades
reales — pesos de J_σ — sean distintas), 'V13' (μ = μ0 + (2σ_ef − 1)μσ). Política determinista (a = μ). Episodios pareados: la misma
semilla de banco da la misma escena, plantas y procesos de sensor en todos los brazos (entorno.py usa generadores separados) y las mismas
σ (sorteadas con un generador derivado de la semilla, independiente del brazo).

Salida: por brazo, M1–M3 y M6–M8 agregados; razones pareadas de J_σ entre brazos con intervalo por remuestreo de escenas (nivel 97.5 %
por defecto); pendiente del tiempo de llegada normalizado frente a σ_i (SUSTITUTO declarado del retraso Δ_i = T_i − T_i^solo, que exige
correr cada robot solo); M5 (máxima |μ_V13 − μ_B2| con todas las σ = 0.5).
"""
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from v13 import entorno as EN
from v13 import mappo as MP
from v13 import red as RD

SIGMAS = MP.SIGMAS_B


def sigmas_de(semilla, N, tipo):
    if tipo == 'simetrico':
        return [0.5] * N
    rng = np.random.default_rng([int(semilla), 55])
    return [float(SIGMAS[int(rng.integers(len(SIGMAS)))]) for _ in range(N)]


def _uno(args):
    pesos, modelo, brazo, estrato, semilla, tipo = args
    torch.set_num_threads(1)
    d = 1 if modelo == 'alfa' else 2
    actor = RD.Actor(d)
    if pesos is not None:
        actor = MP._actor_local(d, pesos)
    N = EN.Episodio(EN.CfgEpisodio(estrato=estrato), semilla).reset()[0].shape[0]
    sig = sigmas_de(semilla, N, tipo)
    cfg = MP.CfgEntreno(modelo=modelo, estrato=estrato, p_guion=0.0)
    if brazo == 'B1':
        _, m = MP.episodio(actor, cfg, semilla, determinista=True, guiones=[None] * N, sigmas=sig, modo='nominal', etapa='A')
    elif brazo == 'B2':
        _, m = MP.episodio(actor, cfg, semilla, determinista=True, guiones=[None] * N, sigmas=sig, sigma_conducta=[0.5] * N,
                           etapa='A')
    else:
        _, m = MP.episodio(actor, cfg, semilla, determinista=True, guiones=[None] * N, sigmas=sig, etapa='B')
    m['sigmas'] = sig
    m['semilla'] = int(semilla)
    return m


def correr(pesos, modelo, brazos, estrato, semillas, tipo='heterogeneo', procesos=16):
    jobs = [(pesos, modelo, b, estrato, s, tipo) for b in brazos for s in semillas]
    with ProcessPoolExecutor(procesos, initializer=MP._ini_trabajador, mp_context=MP.mp.get_context('spawn')) as ex:
        res = list(ex.map(_uno, jobs, chunksize=4))
    out = {b: [] for b in brazos}
    for (_, _, b, _, _, _), m in zip(jobs, res):
        out[b].append(m)
    return out


def resumen(M):
    def cat(k):
        return np.concatenate([m[k] for m in M])
    return dict(n=len(M), exito=float(np.mean([m['exito'] for m in M])), contactos=int(sum(1 for m in M if m['contacto'])),
                holgura_min_mediana=float(np.median([m['holgura_min'] for m in M])), J_sigma=float(np.mean([m['J_sigma'] for m in M])),
                inversiones_por_min=float(np.median(cat('inversiones_por_min'))), frac_parado=float(np.mean(cat('frac_parado'))),
                giro_por_metro=float(np.median(cat('giro_por_metro'))), frac_escudo=float(np.mean(cat('frac_escudo'))),
                lados=dict(derecha=sum(m['lados'].count('derecha') for m in M), izquierda=sum(m['lados'].count('izquierda') for m in M)))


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


def m5(actor, modelo, semillas, estrato='mezcla'):
    """máxima |μ_V13 − μ_B2| a lo largo de episodios con todas las σ = 0.5 (debe ser 0 exacto)."""
    peor = 0.0
    for s in semillas:
        ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo=modelo), s)
        obs, info = ep.reset()
        N = ep.N
        hs, hp = actor.h0(N)
        while True:
            sig = torch.from_numpy(info['sigma_ef'].astype(np.float32))[:, None]
            with torch.no_grad():
                mu, _, hs2, hp2, mu0, _ = actor(torch.from_numpy(obs[:, None]), sig, hs, hp, 'B')
            peor = max(peor, float((mu - mu0).abs().max()))
            obs, r, te, tr, info = ep.step(np.clip(mu[:, 0].numpy(), -1, 1))
            hs, hp = hs2, hp2
            if te or tr:
                break
    return peor


def _m5_uno(args):
    pesos, modelo, estrato, semilla = args
    torch.set_num_threads(1)
    actor = MP._actor_local(1 if modelo == 'alfa' else 2, pesos)
    return m5(actor, modelo, [semilla], estrato)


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


ESTRATOS_PRINCIPALES = ('nominal', 'medido', 'mezcla')
ESTRATOS_ROBUSTEZ = ('pose', 'fantasmas', 'latencia', 'dinamica', 'baja_vis')


def semillas_confirmatorio(base, n_principal=480, n_robustez=200, paso=100_000, desp_robustez=500_000):
    """{(estrato, tipo): [semillas]}. Principal: base + 100 000·e + k, k < n_principal (la primera mitad con todas las σ = 0.5, la
    segunda con σ heterogéneas). Robustez: base + 500 000 + 100 000·r + k, k < n_robustez, σ heterogéneas."""
    out = {}
    h = n_principal // 2
    for e, est in enumerate(ESTRATOS_PRINCIPALES):
        b = base + paso * e
        out[(est, 'simetrico')] = list(range(b, b + h))
        out[(est, 'heterogeneo')] = list(range(b + h, b + n_principal))
    for r, est in enumerate(ESTRATOS_ROBUSTEZ):
        b = base + desp_robustez + paso * r
        out[(est, 'heterogeneo')] = list(range(b, b + n_robustez))
    return out


def confirmatorio(banco, modelos_seleccionados, salida, n_principal=480, n_robustez=200, nivel=0.975, procesos=16, n_boot=4000,
                  paso=100_000, desp_robustez=500_000):
    """evaluación confirmatoria (diseño fijo, fase 2b). banco: 1 -> 135 000 000, 2 -> 136 000 000, o una base entera (desarrollo).
    modelos_seleccionados: {modelo: ruta del punto de control final de la etapa B (chk.pt)}. Brazos: B1 (compartido), B2-m, V13-m;
    política determinista; episodios pareados. Calcula y guarda TODO (por episodio incluido) en `salida` (JSON); no decide.
    Hipótesis: S (contactos de V13 y diferencia pareada con B1), H2 (J_σ V13/B1 en las escenas principales), H3 (V13/B2 y pendiente
    frente a σ en las principales heterogéneas), H4 (M5 en las principales simétricas), H5 (en «medido»: éxito, contactos y J_σ
    relativo a «nominal»), H6 (mediana de inversiones por minuto y fracción parado en las principales) y la razón V13-M/V13-α."""
    base = {1: 135_000_000, 2: 136_000_000}.get(banco, banco)
    # paso / desp_robustez sólo cambian para el banco de DESARROLLO (130 5xx xxx), para no salir de 130 M; en 135 y 136 M van fijos
    if banco in (1, 2) and (paso, desp_robustez) != (100_000, 500_000):
        raise ValueError('en los bancos confirmatorios el diseño de semillas es fijo')
    S = semillas_confirmatorio(int(base), n_principal, n_robustez, paso, desp_robustez)
    if any(x // 1_000_000 != int(base) // 1_000_000 for sem in S.values() for x in sem):
        raise ValueError('semillas fuera del banco %d M' % (int(base) // 1_000_000))
    pesos = {}
    for m, ruta in modelos_seleccionados.items():
        ck = torch.load(ruta, map_location='cpu', weights_only=False)
        a = RD.Actor(1 if m == 'alfa' else 2)
        a.load_state_dict(ck['actor'])
        pesos[m] = MP._pesos_a_bytes(a)
    EP = {}                     # (brazo, estrato, tipo) -> episodios
    for (est, tipo), sem in S.items():
        EP[('B1', est, tipo)] = correr(None, 'mov', ['B1'], est, sem, tipo, procesos)['B1']
        for m, w in pesos.items():
            r = correr(w, m, ['B2', 'V13'], est, sem, tipo, procesos)
            EP[('B2-' + m, est, tipo)] = r['B2']
            EP[('V13-' + m, est, tipo)] = r['V13']
    brazos = sorted({k[0] for k in EP})

    def junta(brazo, estratos, tipos=('simetrico', 'heterogeneo')):
        return [x for est in estratos for t in tipos for x in EP.get((brazo, est, t), [])]
    res = dict(banco=banco, base=int(base), n_principal=n_principal, n_robustez=n_robustez, nivel=nivel, por_brazo={}, hipotesis={})
    for b in brazos:
        d = {}
        for est in ESTRATOS_PRINCIPALES + ESTRATOS_ROBUSTEZ:
            M = junta(b, [est])
            if not M:
                continue
            d[est] = dict(total=resumen(M), por_familia={f: resumen([m for m in M if m['familia'] == f])
                                                        for f in sorted({m['familia'] for m in M})})
            het = [m for m in M if len(set(m['sigmas'])) > 1]
            if het:
                d[est]['pendiente_sigma'] = pendiente_sigma(het)
        res['por_brazo'][b] = d
    P = ESTRATOS_PRINCIPALES
    contacto = lambda m: m['contacto'] is not None   # noqa: E731
    for m in pesos:
        V, B1, B2 = 'V13-' + m, 'B1', 'B2-' + m
        h = {}
        h['S'] = dict(tasa_contactos_V13=tasa_ic(junta(V, P), contacto, nivel, n_boot),
                      diferencia_V13_menos_B1=diferencia_pareada(junta(V, P), junta(B1, P), contacto, nivel, n_boot))
        h['H2'] = razon_pareada(junta(V, P), junta(B1, P), nivel, n_boot)
        het_V, het_B2 = junta(V, P, ('heterogeneo',)), junta(B2, P, ('heterogeneo',))
        h['H3'] = dict(razon_V13_B2=razon_pareada(het_V, het_B2, nivel, n_boot), pendiente_sigma=pendiente_sigma(het_V))
        sim_sem = [s for est in P for s in S[(est, 'simetrico')]]
        with ProcessPoolExecutor(procesos, initializer=MP._ini_trabajador, mp_context=MP.mp.get_context('spawn')) as ex:
            m5s = list(ex.map(_m5_uno, [(pesos[m], m, est, s) for est in P for s in S[(est, 'simetrico')]], chunksize=4))
        h['H4'] = dict(M5=float(max(m5s)) if m5s else None, n_episodios=len(sim_sem))
        Vm, Vn = junta(V, ['medido']), junta(V, ['nominal'])
        h['H5'] = dict(exito_medido=tasa_ic(Vm, lambda x: x['exito'], nivel, n_boot), contactos_medido=tasa_ic(Vm, contacto, nivel, n_boot),
                       J_medido_sobre_nominal=float(np.mean([x['J_sigma'] for x in Vm]) / np.mean([x['J_sigma'] for x in Vn])))
        Vp = junta(V, P)
        h['H6'] = dict(inversiones_por_min_mediana=float(np.median(np.concatenate([x['inversiones_por_min'] for x in Vp]))),
                       frac_parado_media=float(np.mean(np.concatenate([x['frac_parado'] for x in Vp]))))
        res['hipotesis'][m] = h
    if 'mov' in pesos and 'alfa' in pesos:
        res['descriptivo_V13M_sobre_V13alfa'] = razon_pareada(junta('V13-mov', P), junta('V13-alfa', P), nivel, n_boot)
    res['episodios'] = {'%s|%s|%s' % k: v for k, v in EP.items()}
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(json.dumps(res, indent=1, default=float))
    return res


__all__ = ['correr', 'resumen', 'razon_pareada', 'pendiente_sigma', 'm5', 'confirmatorio', 'math']
