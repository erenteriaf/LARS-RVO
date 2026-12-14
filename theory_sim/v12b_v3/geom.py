"""v12b_v3: geometría (v12b + arreglos C1 y C2 de astra, v12b/AUDITORIA_astra.md; v3: control NH sin la singularidad D1).

1. `u_vector_side`: la corrección mínima de RVO2 (copia de v12.orca_dd.u_vector) con COMPROMISO DE LADO. En el caso de proyección
   sobre una pata del VO, RVO2 elige la pata por el signo de det(rp, w). Aquí se conserva el lado previo `pref` (+1 izquierda,
   −1 derecha) salvo que la velocidad relativa esté claramente del otro lado: |det(rp, w)|/(|rp|·|w|) > h. Cualquier pata es una recta
   de soporte del VO convexo, así que la restricción resultante sigue excluyendo el VO; sólo deja de ser la corrección MÍNIMA cuando la
   histéresis retiene el lado. Es la idea de opinión de lado de paso con compromiso (Cathcart et al., IROS 2023), en versión de
   histéresis determinista, aplicada a TODOS los brazos.
2. Paredes como segmentos: restricción dura en el LP (no acercarse a la pared más rápido que (d − r_eff)/τ_obs), distancia de puntos
   a segmentos (protector y evaluación) y oclusión de la línea de vista (LIDAR y tags).
"""
import math
from functools import lru_cache

import numba as nb
import numpy as np


@nb.njit(cache=True)
def _det(ax, ay, bx, by):
    return ax * by - ay * bx


@nb.njit(cache=True)
def u_vector_side(rpx, rpy, rvx, rvy, R, tau, dt, pref, h):
    """devuelve (ux, uy, dx, dy, side): side = +1/−1 si se proyectó sobre una pata (izquierda/derecha), 0 si no hubo lado."""
    dist2 = rpx * rpx + rpy * rpy
    R2 = R * R
    side = 0
    if dist2 > R2:
        wx = rvx - rpx / tau
        wy = rvy - rpy / tau
        wl2 = wx * wx + wy * wy
        dot1 = wx * rpx + wy * rpy
        if dot1 < 0. and dot1 * dot1 > R2 * wl2:
            wl = math.sqrt(wl2)
            uwx = wx / wl
            uwy = wy / wl
            dx, dy = uwy, -uwx
            ux = (R / tau - wl) * uwx
            uy = (R / tau - wl) * uwy
        else:
            leg = math.sqrt(dist2 - R2)
            dt_ = _det(rpx, rpy, wx, wy)
            natural = 1 if dt_ > 0. else -1
            side = natural
            if pref != 0 and pref != natural:
                s = abs(dt_) / (math.sqrt(dist2) * math.sqrt(wl2) + 1e-12)
                if s <= h:
                    side = pref                       # histéresis: se mantiene el lado comprometido
            if side > 0:
                dx = (rpx * leg - rpy * R) / dist2
                dy = (rpx * R + rpy * leg) / dist2
            else:
                dx = -(rpx * leg + rpy * R) / dist2
                dy = -(-rpx * R + rpy * leg) / dist2
            d2 = rvx * dx + rvy * dy
            ux = d2 * dx - rvx
            uy = d2 * dy - rvy
    else:
        wx = rvx - rpx / dt
        wy = rvy - rpy / dt
        wl = math.sqrt(wx * wx + wy * wy) + 1e-12
        uwx = wx / wl
        uwy = wy / wl
        dx, dy = uwy, -uwx
        ux = (R / dt - wl) * uwx
        uy = (R / dt - wl) * uwy
    return ux, uy, dx, dy, side


def seg_closest(px, py, ax, ay, bx, by):
    """punto más cercano del segmento AB a P y su distancia."""
    abx, aby = bx - ax, by - ay
    L2 = abx * abx + aby * aby
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / L2))
    cx, cy = ax + t * abx, ay + t * aby
    return cx, cy, math.hypot(px - cx, py - cy)


def points_seg_dist(P, a, b):
    """distancias de los puntos P (n, 2) al segmento [a, b]."""
    ab = np.asarray(b, float) - np.asarray(a, float)
    L2 = float(ab @ ab)
    if L2 < 1e-12:
        return np.hypot(P[:, 0] - a[0], P[:, 1] - a[1])
    t = np.clip(((P - np.asarray(a, float)) @ ab) / L2, 0.0, 1.0)
    Q = np.asarray(a, float)[None, :] + t[:, None] * ab[None, :]
    return np.hypot(P[:, 0] - Q[:, 0], P[:, 1] - Q[:, 1])


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a, b, c, eps):
    """c colineal con ab: ¿está dentro de la caja de ab?"""
    return (min(a[0], b[0]) - eps <= c[0] <= max(a[0], b[0]) + eps) and (min(a[1], b[1]) - eps <= c[1] <= max(a[1], b[1]) + eps)


def segments_intersect(p1, p2, q1, q2, eps=1e-12):
    """intersección de segmentos con casos degenerados (C2): cruce propio, toque de extremo (cuenta), colineales SOLO si sus
    intervalos se solapan, segmentos de longitud cero."""
    sg = lambda x: 0 if abs(x) <= eps else (1 if x > 0 else -1)
    s1, s2 = sg(_orient(p1, p2, q1)), sg(_orient(p1, p2, q2))
    s3, s4 = sg(_orient(q1, q2, p1)), sg(_orient(q1, q2, p2))
    if s1 * s2 < 0 and s3 * s4 < 0:
        return True
    if s1 == 0 and _on_segment(p1, p2, q1, eps):
        return True
    if s2 == 0 and _on_segment(p1, p2, q2, eps):
        return True
    if s3 == 0 and _on_segment(q1, q2, p1, eps):
        return True
    if s4 == 0 and _on_segment(q1, q2, p2, eps):
        return True
    return False


def occluded(p, q, walls):
    return any(segments_intersect(p, q, a, b) for a, b in walls)


def wall_lines(pose, walls, r_eff, tau_obs, P, D, k0, rng=1.6):
    """restricciones DURAS del LP para las paredes a menos de `rng`: v·n ≥ −max(d − r_eff, 0)/τ_obs, con n la normal de la pared hacia
    el robot (punto más cercano). En formato RVO2: point = b·n, direction = (n_y, −n_x) (lado factible a la izquierda). v = 0 siempre
    es factible. Escribe desde la fila k0 y devuelve el nuevo índice."""
    k = k0
    for (a, b) in walls:
        cx, cy, d = seg_closest(pose[0], pose[1], a[0], a[1], b[0], b[1])
        if d > rng or d < 1e-9:
            continue
        nx, ny = (pose[0] - cx) / d, (pose[1] - cy) / d
        bb = -max(d - r_eff, 0.0) / tau_obs
        P[k, 0], P[k, 1] = bb * nx, bb * ny
        D[k, 0], D[k, 1] = ny, -nx
        k += 1
    return k


@lru_cache(maxsize=64)
def rect_with_origin(rect, T, v_max, w_max, b, eps_max, n=161):
    """C1: P_AHV con el origen incluido (x_lo <- min(x_lo, 0)) y VERIFICACIÓN numérica de inclusión en S_AHV (ε <= ε_max y
    |v| <= v_max) en una malla n × n del rectángulo. Lanza ValueError si no se verifica (configuración inválida). Memorizada
    (función pura de sus argumentos)."""
    from v12 import orca_dd as OD
    xlo, xhi, yh = rect
    xlo = min(xlo, 0.0)
    for x in np.linspace(xlo, xhi, n):
        for y in np.linspace(-yh, yh, n):
            if math.hypot(x, y) > v_max + 1e-12 or OD.tracking_error(x, y, T, v_max, w_max, b) > eps_max + 1e-12:
                raise ValueError(f'P_AHV con origen no verificado en ({x:.4f}, {y:.4f})')
    return (float(xlo), float(xhi), float(yh))


def hard_violation(P, D, n_hard, vx, vy, v_max, tol=1e-9):
    """C1: máxima violación de las restricciones duras (líneas [0, n_hard) y círculo de rapidez) en la salida del solver; inf si no es
    finita. Violación de una línea RVO2: det(D, P − v) > 0."""
    if not (math.isfinite(vx) and math.isfinite(vy)):
        return math.inf
    worst = max(0.0, math.hypot(vx, vy) - v_max)
    for i in range(n_hard):
        worst = max(worst, D[i, 0] * (P[i, 1] - vy) - D[i, 1] * (P[i, 0] - vx))
    return worst


def nh_control_safe(vx_loc, vy_loc, T, v_max, w_max, b):
    """D1 (v12b_v3, findings §AAAAAA-12): v12.orca_dd.nh_control salvo en su ventana singular. v12 calcula
    v* = V·θ·sen θ/(2(1 − cos θ)) para |θ| ≥ 1e-9, pero en coma flotante 1 − cos θ = 0 para |θ| ≲ 1.05e-8 y divide entre cero (el
    entrenamiento de v12b_v2 se cayó ahí). En esa ventana v* toma su límite V (el mismo valor que v12 usa para |θ| < 1e-9). Fuera de
    ella llama a v12 sin cambios: identidad exacta por construcción."""
    from v12 import orca_dd as OD
    th = math.atan2(vy_loc, vx_loc)
    if abs(th) >= 1e-9 and 1.0 - math.cos(th) == 0.0:
        V = math.hypot(vx_loc, vy_loc)
        if V < 1e-9:
            return 0.0, 0.0, 'A1'
        w = th / T
        if abs(w) > w_max:
            return 0.0, math.copysign(w_max, th), 'B'
        vmw = v_max - abs(w) * b / 2.0
        if V <= vmw:
            return V, w, 'A1'
        return max(vmw, 0.0), w, 'A2'
    return OD.nh_control(vx_loc, vy_loc, T, v_max, w_max, b)
