"""arena_loc: utilidades SE(2) y conversión barrido -> puntos (numpy puro, sin ROS).

Convenciones: pose = (x, y, θ) con θ en radianes; `componer(a, b)` = a ∘ b (b expresada en el marco de a).
"""
import math
from dataclasses import dataclass

import numpy as np


def wrap(a):
    return (np.asarray(a, float) + np.pi) % (2 * np.pi) - np.pi


def componer(a, b):
    c, s = math.cos(a[2]), math.sin(a[2])
    return np.array([a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], float(wrap(a[2] + b[2]))])


def inversa(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return np.array([-c * a[0] - s * a[1], s * a[0] - c * a[1], float(wrap(-a[2]))])


def aplicar(T, pts):
    """puntos (N, 2) del marco hijo al marco padre de T."""
    pts = np.asarray(pts, float).reshape(-1, 2)
    c, s = math.cos(T[2]), math.sin(T[2])
    return np.stack([T[0] + c * pts[:, 0] - s * pts[:, 1], T[1] + s * pts[:, 0] + c * pts[:, 1]], 1)


@dataclass
class Arena:
    """rectángulo W × H centrado en el origen; x ∈ [−W/2, W/2], y ∈ [−H/2, H/2]. Es el marco global."""
    W: float = 4.0
    H: float = 4.0
    tol_cuadrada: float = 0.15

    @property
    def cuadrada(self):
        return abs(self.W - self.H) < self.tol_cuadrada

    def paredes(self):
        """lista de (n, d, semi): pared n·p = d; `semi` = media longitud a lo largo de la pared."""
        return [(np.array([1.0, 0.0]), self.W / 2, self.H / 2), (np.array([-1.0, 0.0]), self.W / 2, self.H / 2),
                (np.array([0.0, 1.0]), self.H / 2, self.W / 2), (np.array([0.0, -1.0]), self.H / 2, self.W / 2)]

    def simetrias(self):
        """giros que dejan igual al rectángulo: la localización por paredes es ambigua entre ellos."""
        return [0.0, math.pi] + ([math.pi / 2, -math.pi / 2] if self.cuadrada else [])

    def dentro(self, p, margen=0.0):
        return abs(p[0]) <= self.W / 2 - margen and abs(p[1]) <= self.H / 2 - margen

    def recortar(self, p, margen):
        return np.array([float(np.clip(p[0], -self.W / 2 + margen, self.W / 2 - margen)),
                         float(np.clip(p[1], -self.H / 2 + margen, self.H / 2 - margen))])


def simetricas(pose, arena):
    """las poses equivalentes a `pose` bajo las simetrías de la arena."""
    out = []
    for s in arena.simetrias():
        c, sn = math.cos(s), math.sin(s)
        out.append(np.array([c * pose[0] - sn * pose[1], sn * pose[0] + c * pose[1], float(wrap(pose[2] + s))]))
    return out


def puntos_de_barrido(ranges, a0, da, T_BL=(0.0, 0.0, math.pi), twist=None, ti=0.0, orden='adelante', rmin=0.30, rmax=8.0):
    """Puntos (N, 2) del barrido en el marco base del robot EN EL INSTANTE DEL SELLO del barrido.

    ranges: lista/array (None, nan o inf = sin retorno). T_BL: base←láser (en los SWAN el LIDAR está girado 180°).
    twist=(v, ω) de la odometría y ti (s entre rayos): desrota el barrido (cada rayo se lleva a la pose del robot en su instante).
    orden: 'adelante' (rayo i en t + i·ti), 'invertida' (rayo i en t + (n−1−i)·ti) o 'ninguno'.
    Devuelve (pts, idx) con idx = índice de rayo de cada punto.
    """
    r = np.array([np.nan if v is None else v for v in ranges], float)
    n = len(r)
    ang = a0 + np.arange(n) * da
    ok = np.isfinite(r) & (r >= rmin) & (r <= rmax)
    idx = np.nonzero(ok)[0]
    p = aplicar(T_BL, np.stack([r[ok] * np.cos(ang[ok]), r[ok] * np.sin(ang[ok])], 1))
    if twist is not None and ti > 0.0 and orden != 'ninguno' and (abs(twist[0]) > 1e-4 or abs(twist[1]) > 1e-4):
        tau = (idx if orden == 'adelante' else (n - 1 - idx)) * ti
        v, w = float(twist[0]), float(twist[1])
        th = w * tau
        # pose de la base en τ respecto a la base en el sello (twist constante; arco exacto con límite ω -> 0)
        sinc = np.where(np.abs(th) > 1e-6, np.sin(th) / np.where(th == 0, 1, th), 1.0)
        cosc = np.where(np.abs(th) > 1e-6, (1 - np.cos(th)) / np.where(th == 0, 1, th), th / 2)
        bx, by = v * tau * sinc, v * tau * cosc
        c, s = np.cos(th), np.sin(th)
        p = np.stack([bx + c * p[:, 0] - s * p[:, 1], by + s * p[:, 0] + c * p[:, 1]], 1)
    return p, idx
