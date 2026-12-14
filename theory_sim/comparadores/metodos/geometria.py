"""Geometría común de los métodos de obstáculos de velocidad (VO / RVO), vectorizada en los candidatos."""
import math

import numpy as np


def ttc(p_rel, W, R):
    """tiempo a colisión de un disco de radio R centrado en p_rel (posición del otro MENOS la propia) cuando el agente se mueve,
    relativo al otro, con velocidad W (n, 2). Resuelve ‖p_rel − t·W‖ = R con t >= 0 (forma física correcta; la ec. 4 del artículo de
    Sanchez-Vaca et al. imprime ‖x_ij + t·v_ij‖ con x_ij = x_j − x_i y v_ij = v_i − v_j, que con esa convención de signos es la
    distancia de SEPARACIÓN; se usa la forma de van den Berg 2008, λ(p_A, v_A − v_B) ∩ B ⊕ −A).
    Devuelve (n,) con inf si no hay colisión, 0.0 si ya hay solape (cualquier W)."""
    W = np.atleast_2d(np.asarray(W, float))
    px, py = float(p_rel[0]), float(p_rel[1])
    c = px * px + py * py - R * R
    n = W.shape[0]
    if c <= 0.0:
        return np.zeros(n)
    a = W[:, 0] ** 2 + W[:, 1] ** 2
    b = W[:, 0] * px + W[:, 1] * py                     # ‖p − tW‖² = a t² − 2 b t + c
    disc = b * b - a * c
    out = np.full(n, np.inf)
    ok = (b > 0.0) & (disc >= 0.0) & (a > 1e-14)
    out[ok] = (b[ok] - np.sqrt(disc[ok])) / a[ok]
    return out


def acercandose(p_rel, W):
    """(n,) True si la velocidad relativa W reduce la distancia al otro (W·p_rel > 0)."""
    W = np.atleast_2d(np.asarray(W, float))
    return W[:, 0] * p_rel[0] + W[:, 1] * p_rel[1] > 0.0


def girasol(n, radio, centro=(0.0, 0.0)):
    """n puntos uniformes deterministas (espiral de Vogel) en el disco de radio `radio` alrededor de `centro`."""
    if n <= 0:
        return np.zeros((0, 2))
    k = np.arange(n) + 0.5
    r = radio * np.sqrt(k / n)
    th = k * math.pi * (3.0 - math.sqrt(5.0))
    return np.stack([centro[0] + r * np.cos(th), centro[1] + r * np.sin(th)], 1)


def muestreo_admisible(n, v, v_max, a_max, dt):
    """N velocidades «uniformemente distribuidas» sobre AV = {‖v'‖ < v_max ∧ ‖v' − v‖ < a_max·Δt} (van den Berg 2008, §V-B/C):
    espiral de Vogel en el menor de los dos discos, filtrada por el otro, densificada hasta tener n puntos (o el disco entero si la
    intersección es diminuta). Determinista. Si a_max es inf, AV es el disco de rapidez."""
    v = np.asarray(v, float)
    ra = a_max * dt if math.isfinite(a_max) else math.inf
    if ra >= v_max + float(np.hypot(*v)):
        return girasol(n, v_max)
    m = n
    for _ in range(12):
        if ra <= v_max:
            C = girasol(m, ra, v)
            C = C[np.hypot(C[:, 0], C[:, 1]) <= v_max]
        else:
            C = girasol(m, v_max)
            C = C[np.hypot(C[:, 0] - v[0], C[:, 1] - v[1]) <= ra]
        if C.shape[0] >= n:
            idx = np.linspace(0, C.shape[0] - 1, n).round().astype(int)
            return C[idx]
        m *= 2
    if C.shape[0] == 0:                              # v fuera del disco de rapidez y aceleración insuficiente: proyectar
        s = float(np.hypot(*v))
        return (v / s * v_max)[None, :] if s > 0 else np.zeros((1, 2))
    return C


def vecinos_en(sit, radio):
    """vecinos y puntos de estructura a menos de `radio` (centro a centro; la región de vecindad de van den Berg 2008 §V-D)."""
    vs = [nb for nb in sit.vecinos if float(np.hypot(*(nb.p - sit.p))) <= radio]
    ob = None
    if sit.obst is not None and len(sit.obst):
        d = np.hypot(sit.obst[:, 0] - sit.p[0], sit.obst[:, 1] - sit.p[1])
        ob = sit.obst[d <= radio]
    return vs, ob
