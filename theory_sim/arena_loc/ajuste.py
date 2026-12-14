"""arena_loc: ajuste robusto punto-pared. Es a la vez el refinamiento del detector y la corrección del EKF iterado.

Residuo del punto p (marco base) asignado a la pared (n, d):  r = n·(R(θ)p + t) − d.  Estado (x, y, θ) = pose del robot en la arena.
Forma de información:  A = P0⁻¹ + Σ w JᵀJ/σ²  → tolera ver una sola pared (la dirección no observada se queda con la previa).
"""
import math
from dataclasses import dataclass

import numpy as np

from .geometria import wrap


@dataclass
class CfgAjuste:
    sigma_pt: float = 0.06        # m; desviación efectiva por punto (inflada: los errores de los rayos están correlacionados)
    compuerta: float = 0.15       # m; distancia máxima punto-pared para asignar
    margen_largo: float = 0.10    # m; cuánto puede salirse un punto del extremo de la pared
    iteraciones: int = 4
    n_min: int = 12               # puntos asignados mínimos para aceptar
    n_min_pared: int = 6          # puntos para contar una pared como vista
    rms_max: float = 0.05         # m; RMS de los residuos aceptado


def asignar(world, arena, compuerta, margen_largo):
    """(pared k por punto o −1, residuo con signo)."""
    n = len(world)
    best = np.full(n, np.inf)
    res = np.zeros(n)
    k_as = np.full(n, -1)
    for k, (nrm, d, semi) in enumerate(arena.paredes()):
        rk = world @ nrm - d
        tang = world[:, 0] * (-nrm[1]) + world[:, 1] * nrm[0]
        ok = (np.abs(rk) < compuerta) & (np.abs(tang) <= semi + margen_largo) & (np.abs(rk) < best)
        best[ok] = np.abs(rk[ok])
        res[ok] = rk[ok]
        k_as[ok] = k
    return k_as, res


def ajustar(pts, pose0, P0, arena, cfg=None, compuerta=None):
    """Devuelve dict(ok, pose, P, n, n_pared[4], paredes_vistas, rms, frac, motivo). pts en el marco base; pose0/P0 = previa."""
    cfg = cfg or CfgAjuste()
    gate = cfg.compuerta if compuerta is None else compuerta
    pts = np.asarray(pts, float).reshape(-1, 2)
    x0 = np.array(pose0, float)
    x = x0.copy()
    P0i = np.linalg.inv(np.asarray(P0, float))
    paredes = arena.paredes()
    A = P0i.copy()
    k_as = np.full(len(pts), -1)
    res = np.zeros(len(pts))
    for _ in range(cfg.iteraciones):
        c, s = math.cos(x[2]), math.sin(x[2])
        world = np.stack([x[0] + c * pts[:, 0] - s * pts[:, 1], x[1] + s * pts[:, 0] + c * pts[:, 1]], 1)
        k_as, res = asignar(world, arena, gate, cfg.margen_largo)
        m = k_as >= 0
        if m.sum() < 3:
            break
        nrm = np.array([paredes[k][0] for k in k_as[m]])
        dR = np.stack([-s * pts[m, 0] - c * pts[m, 1], c * pts[m, 0] - s * pts[m, 1]], 1)
        J = np.column_stack([nrm[:, 0], nrm[:, 1], np.sum(nrm * dR, 1)])
        u = res[m] / gate
        w = (1 - u * u) ** 2 / cfg.sigma_pt ** 2                    # Tukey
        A = P0i + (J * w[:, None]).T @ J
        dx0 = x0 - x
        dx0[2] = float(wrap(dx0[2]))
        b = P0i @ dx0 - (J * w[:, None]).T @ res[m]
        delta = np.linalg.solve(A, b)
        x = x + delta
        x[2] = float(wrap(x[2]))
        if abs(delta[0]) + abs(delta[1]) < 1e-4 and abs(delta[2]) < 1e-5:
            break
    m = k_as >= 0
    n = int(m.sum())
    n_pared = [int((k_as == k).sum()) for k in range(4)]
    rms = float(np.sqrt(np.mean(res[m] ** 2))) if n else float('inf')
    vistas = [k for k in range(4) if n_pared[k] >= cfg.n_min_pared]
    ok, motivo = True, 'ok'
    if n < cfg.n_min:
        ok, motivo = False, 'pocos puntos en pared (%d)' % n
    elif not vistas:
        ok, motivo = False, 'ninguna pared con soporte'
    elif rms > cfg.rms_max:
        ok, motivo = False, 'rms %.3f' % rms
    return dict(ok=ok, pose=x, P=np.linalg.inv(A), n=n, n_pared=n_pared, paredes_vistas=vistas, rms=rms,
                frac=n / max(1, len(pts)), motivo=motivo, asignacion=k_as, residuos=res)
