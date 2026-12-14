"""Simulador holónomo IDEAL (el de los tres artículos: discos, x_{k+1} = x_k + v_k·Δt, estado de los vecinos conocido sin ruido) para
reproducir sus escenarios y comprobar que cada núcleo hace lo que su artículo describe. No es el entorno SWAN.

Uso programático: correr(agentes, metodo_de, dt, T_max, tol_llegada) con agentes = lista de dict(p, meta, r, v_max, a_max, prioridad,
coop) y metodo_de(i) -> objeto con .elegir(sit) (o None para un agente NO cooperativo, que va recto a su meta a v_max).
"""
import math

import numpy as np

from comparadores.metodos import Situacion, Vecino


def circulo(n, R, r, v_max, a_max=math.inf, prioridades=None, coop=None, fase=0.0):
    ag = []
    for i in range(n):
        th = fase + 2.0 * math.pi * i / n
        p = np.array([R * math.cos(th), R * math.sin(th)])
        ag.append(dict(p=p, meta=-p, r=r, v_max=v_max, a_max=a_max,
                       prioridad=0.5 if prioridades is None else float(prioridades[i]),
                       coop=True if coop is None else bool(coop[i])))
    return ag


def v_pref_de(p, meta, v_max, tol):
    g = meta - p
    d = float(np.hypot(*g))
    if d <= tol:
        return np.zeros(2)
    return g / d * min(v_max, d / 1.0) if d < v_max else g / d * v_max


def correr(agentes, metodo_de, dt=0.1, T_max=120.0, tol_llegada=0.1, parar_al_llegar=True, perturbar=0.0, semilla=0):
    """perturbar > 0: ejemplo Circle de RVO2 («Perturb a little to avoid deadlocks due to equilibria»): v_pref += U[0, perturbar]·(cos φ,
    sin φ), φ ~ U[0, 2π), por agente y paso."""
    rng_p = np.random.default_rng(semilla)
    n = len(agentes)
    P = np.array([a['p'] for a in agentes], float)
    V = np.zeros((n, 2))
    G = np.array([a['meta'] for a in agentes], float)
    r = np.array([a['r'] for a in agentes], float)
    met = [metodo_de(i) if agentes[i]['coop'] else None for i in range(n)]
    llego = np.zeros(n, bool)
    T_lleg = np.full(n, np.nan)
    dist = np.zeros(n)
    giro = np.zeros(n)
    h_prev = [None] * n
    pasos_col = 0
    pares_col = set()
    sep_min = math.inf
    k = 0
    t = 0.0
    while t < T_max - 1e-9 and not llego.all():
        Vn = V.copy()
        for i in range(n):
            if llego[i] and parar_al_llegar:
                Vn[i] = 0.0
                continue
            a = agentes[i]
            vp = v_pref_de(P[i], G[i], a['v_max'], tol_llegada)
            if perturbar > 0.0 and met[i] is not None:
                fi, dd = 2.0 * math.pi * rng_p.random(), perturbar * rng_p.random()
                vp = vp + dd * np.array([math.cos(fi), math.sin(fi)])
            if met[i] is None:
                Vn[i] = vp                                   # no cooperativo: recto a su meta
                continue
            vec = [Vecino(p=P[j].copy(), v=V[j].copy(), r=float(r[j]), id=j, reciproco=agentes[j]['coop'], fresco=True)
                   for j in range(n) if j != i and not (llego[j] and parar_al_llegar and False)]
            sit = Situacion(p=P[i].copy(), v=V[i].copy(), r=float(r[i]), v_pref=vp, meta=G[i].copy(), v_max=a['v_max'],
                            a_max=a['a_max'], dt=dt, vecinos=vec, prioridad=a['prioridad'], t=t, k=k, id_propio=i)
            v, _ = met[i].elegir(sit)
            Vn[i] = v
        V = Vn
        P_ant = P.copy()
        P = P + V * dt
        dist += np.hypot(*(P - P_ant).T)
        for i in range(n):
            s = float(np.hypot(*V[i]))
            if s > 1e-3:
                h = math.atan2(V[i, 1], V[i, 0])
                if h_prev[i] is not None:
                    giro[i] += abs((h - h_prev[i] + math.pi) % (2 * math.pi) - math.pi)
                h_prev[i] = h
        k += 1
        t = round(k * dt, 10)
        col = False
        for i in range(n):
            for j in range(i + 1, n):
                d = float(np.hypot(*(P[i] - P[j])))
                sep_min = min(sep_min, d - r[i] - r[j])
                if d < r[i] + r[j] - 1e-9:
                    col = True
                    pares_col.add((i, j))
        pasos_col += int(col)
        for i in range(n):
            if not llego[i] and float(np.hypot(*(P[i] - G[i]))) <= tol_llegada:
                llego[i] = True
                T_lleg[i] = t
    return dict(llegaron=int(llego.sum()), n=n, T_llegada=[None if np.isnan(x) else float(x) for x in T_lleg],
                dist=[float(x) for x in dist], giro_por_metro=[float(g / max(d, 1e-6)) for g, d in zip(giro, dist)],
                pasos_con_colision=pasos_col, pares_colision=sorted(pares_col), holgura_min=float(sep_min), t_fin=t,
                coop=[bool(a['coop']) for a in agentes], prioridad=[a['prioridad'] for a in agentes])
