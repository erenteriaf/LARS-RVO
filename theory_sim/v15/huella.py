"""[v15, S2R-1 / MET D7] Huella real del SWAN para el CONTACTO robot-robot (simulación y OptiTrack con la misma función).

Envolvente convexa de los vértices del CAD (GEOMETRIA_SWAN_v1 §1–2; marco del eje = LIDAR, x adelante): rueda delantera (+0.0545,
±0.1035), cubo (0, ±0.109), chasis (−0.185, ±0.085) y (−0.205, ±0.063), pedal del caster (−0.224, 0); inflada 0.01 m (incertidumbre de
lectura y tags). Distancias de contacto entre centros: frente–frente ≈ 0.13, lado–lado ≈ 0.24, trasera–trasera ≈ 0.47 m.
Paredes y cajas NO usan esto: siguen con el disco R_B (coherente con el escudo).

`distancia(xi, yi, thi, xj, yj, thj)`: distancia entre las dos huellas (> 0 separadas; <= 0 se tocan/solapan: el valor negativo es menos
la menor penetración por SAT). Descarte rápido: centros a más de 2·RADIO_MAX -> devuelve d_centros − 2·RADIO_MAX (cota inferior > 0).
"""
import math

import numba as nb
import numpy as np

INFLADO = 0.01
_V = np.array([(0.0545, 0.1035), (0.0, 0.109), (-0.185, 0.085), (-0.205, 0.063), (-0.224, 0.0),
               (-0.205, -0.063), (-0.185, -0.085), (0.0, -0.109), (0.0545, -0.1035)])


def _casco(P):
    P = sorted(map(tuple, P))

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return np.array(lo[:-1] + up[:-1])        # antihorario


def _inflar(H, e):
    """desplaza cada arista e hacia afuera (polígono convexo antihorario) e interseca aristas consecutivas."""
    n = len(H)
    L = []
    for k in range(n):
        a, b = H[k], H[(k + 1) % n]
        t = b - a
        nn = np.array([t[1], -t[0]]) / np.hypot(*t)      # normal exterior (antihorario)
        L.append((a + e * nn, t))
    out = []
    for k in range(n):
        (p1, d1), (p2, d2) = L[k - 1], L[k]
        A = np.array([d1, -d2]).T
        s = np.linalg.solve(A, p2 - p1)
        out.append(p1 + s[0] * d1)
    return np.array(out)


POLI = np.ascontiguousarray(_inflar(_casco(_V), INFLADO))
RADIO_MAX = float(np.max(np.hypot(POLI[:, 0], POLI[:, 1])))


@nb.njit(cache=True)
def _trans(P, x, y, th, out):
    c, s = math.cos(th), math.sin(th)
    for k in range(P.shape[0]):
        out[k, 0] = x + c * P[k, 0] - s * P[k, 1]
        out[k, 1] = y + s * P[k, 0] + c * P[k, 1]


@nb.njit(cache=True)
def _d_punto_seg(px, py, ax, ay, bx, by):
    ex, ey = bx - ax, by - ay
    L2 = ex * ex + ey * ey
    t = ((px - ax) * ex + (py - ay) * ey) / L2 if L2 > 0 else 0.0
    t = min(1.0, max(0.0, t))
    dx, dy = ax + t * ex - px, ay + t * ey - py
    return math.sqrt(dx * dx + dy * dy)


@nb.njit(cache=True)
def _distancia(A, B):
    """distancia entre polígonos convexos A, B (vértices transformados): > 0 separados; <= 0 menos la menor penetración por SAT."""
    pen = 1e9
    for Q in (A, B):
        n = Q.shape[0]
        for k in range(n):
            ex, ey = Q[(k + 1) % n, 0] - Q[k, 0], Q[(k + 1) % n, 1] - Q[k, 1]
            L = math.sqrt(ex * ex + ey * ey)
            nx, ny = -ey / L, ex / L
            amin, amax, bmin, bmax = 1e9, -1e9, 1e9, -1e9
            for m in range(A.shape[0]):
                p = A[m, 0] * nx + A[m, 1] * ny
                amin, amax = min(amin, p), max(amax, p)
            for m in range(B.shape[0]):
                p = B[m, 0] * nx + B[m, 1] * ny
                bmin, bmax = min(bmin, p), max(bmax, p)
            if amax < bmin or bmax < amin:
                pen = -1.0                       # hay eje separador
                break
            pen = min(pen, min(amax - bmin, bmax - amin))
        if pen < 0.0:
            break
    if pen >= 0.0:
        return -pen
    d = 1e9
    na, nb_ = A.shape[0], B.shape[0]
    for m in range(na):
        for k in range(nb_):
            d = min(d, _d_punto_seg(A[m, 0], A[m, 1], B[k, 0], B[k, 1], B[(k + 1) % nb_, 0], B[(k + 1) % nb_, 1]))
    for m in range(nb_):
        for k in range(na):
            d = min(d, _d_punto_seg(B[m, 0], B[m, 1], A[k, 0], A[k, 1], A[(k + 1) % na, 0], A[(k + 1) % na, 1]))
    return d


@nb.njit(cache=True)
def _distancia_poses(P, rmax, xi, yi, thi, xj, yj, thj):
    dc = math.sqrt((xi - xj) ** 2 + (yi - yj) ** 2)
    if dc > 2.0 * rmax:
        return dc - 2.0 * rmax
    A = np.empty_like(P)
    B = np.empty_like(P)
    _trans(P, xi, yi, thi, A)
    _trans(P, xj, yj, thj, B)
    return _distancia(A, B)


def distancia(xi, yi, thi, xj, yj, thj):
    return float(_distancia_poses(POLI, RADIO_MAX, float(xi), float(yi), float(thi), float(xj), float(yj), float(thj)))


@nb.njit(cache=True)
def holgura_tick(P, rmax, Q, i, j):
    """mínimo de la distancia entre huellas de i y j sobre los subpasos de Q (R, NSUB, 3)."""
    d = 1e9
    for s in range(Q.shape[1]):
        d = min(d, _distancia_poses(P, rmax, Q[i, s, 0], Q[i, s, 1], Q[i, s, 2], Q[j, s, 0], Q[j, s, 1], Q[j, s, 2]))
    return d
