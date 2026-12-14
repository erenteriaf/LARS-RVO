"""[2026-11-26] P_AHV como POLÍGONO convexo inscrito en S_AHV (NH-ORCA, Alonso-Mora et al. 2010, §3: «the area of S_AHV is
approximated by a convex polygon P_AHV that lies inside S_AHV»; Observación 2: el rectángulo máximo es la opción «faster but more
restrictive»). Sólo para la SENSIBILIDAD de findings §AAAAAA-116; no lo usa ningún brazo congelado.

Construcción: para cada rumbo θ_k (paso de 5°), la rapidez máxima r(θ_k) ≤ v_max con ε(v_H) ≤ ε_max (bisección; ε es monótona en
|v_H| para θ fijo, Teorema 1 del artículo); vértices r(θ_k)·(cos θ_k, sin θ_k). Si ese polígono no es convexo se toma su envolvente
y se encoge radialmente hasta quedar dentro; la inclusión se comprueba en una malla fina (como `v12.orca_dd.pahv`).
"""
import math
from functools import lru_cache

import numpy as np

from v12 import orca_dd as OD


def _rmax(th, T, v_max, w_max, b, eps):
    if OD.tracking_error(v_max * math.cos(th), v_max * math.sin(th), T, v_max, w_max, b) <= eps:
        return v_max
    lo, hi = 0.0, v_max
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if OD.tracking_error(m * math.cos(th), m * math.sin(th), T, v_max, w_max, b) <= eps:
            lo = m
        else:
            hi = m
    return lo


def _x(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def _convexo(V):
    n = len(V)
    cr = [_x(V[(i + 1) % n] - V[i], V[(i + 2) % n] - V[(i + 1) % n]) for i in range(n)]
    return all(c >= -1e-12 for c in cr)


def _hull(V):
    P = sorted(map(tuple, V))
    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and _x(np.subtract(h[-1], h[-2]), np.subtract(p, h[-2])) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, up = half(P), half(P[::-1])
    return np.array(lo[:-1] + up[:-1])


def dentro(V, X, Y):
    """X, Y arreglos (marco del robot); True si (X, Y) está en el polígono convexo V (antihorario)."""
    ok = np.ones(np.shape(X), bool)
    n = len(V)
    for i in range(n):
        ax, ay = V[i]
        bx, by = V[(i + 1) % n]
        ok &= (bx - ax) * (Y - ay) - (by - ay) * (X - ax) >= -1e-12
    return ok


@lru_cache(maxsize=64)
def poligono(T, v_max, w_max, b, eps_max, paso_grados=5.0):
    ths = np.radians(np.arange(-180.0, 180.0, paso_grados))
    V = np.array([[r * math.cos(t), r * math.sin(t)] for t in ths for r in [_rmax(t, T, v_max, w_max, b, eps_max)]])
    if not _convexo(V):
        V = _hull(V)
    g = np.linspace(-v_max, v_max, 321)
    X, Y = np.meshgrid(g, g)
    for _ in range(100):
        m = dentro(V, X, Y)
        xs, ys = X[m], Y[m]
        malo = [(x, y) for x, y in zip(xs, ys) if math.hypot(x, y) > v_max + 1e-9
                or OD.tracking_error(x, y, T, v_max, w_max, b) > eps_max + 1e-9]
        if not malo:
            return V
        V = 0.99 * V
    raise RuntimeError('polígono P_AHV: no se pudo verificar la inclusión')


def lineas(theta, V, P, D, k0=0):
    """lados del polígono rotado por theta, antihorario (lado factible a la izquierda, convención de RVO2)."""
    c, s = math.cos(theta), math.sin(theta)
    W = [(c * x - s * y, s * x + c * y) for x, y in V]
    n = len(W)
    for e in range(n):
        (ax, ay), (bx, by) = W[e], W[(e + 1) % n]
        L = math.hypot(bx - ax, by - ay)
        P[k0 + e, 0], P[k0 + e, 1] = ax, ay
        D[k0 + e, 0], D[k0 + e, 1] = (bx - ax) / L, (by - ay) / L
    return k0 + n
