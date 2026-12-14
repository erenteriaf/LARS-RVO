"""v12: núcleo geométrico de DD-AVOCADO-SWAN (MODELO_V12.md §4).

- Programa lineal de RVO2 (linearProgram1/2/3): copia literal de v10/l1_fast.py (auditado en v10), sin cambios de algoritmo. Las
  primeras n_hard líneas son DURAS (como las líneas de obstáculo de RVO2: aquí, los 4 lados de P_AHV) y las demás, blandas (lp3).
- Línea OCA (AVOCADO ec. 7 / DD-AVOCADO ec. 17): referencia = velocidad PREFERIDA propia v_ref; point = v_ref + α·u, con α = cuota
  PROPIA (α = 1 − α_AV). Con v_ref = velocidad actual y α = ½ es la línea de RVO2.
- Controlador NH (NH-ORCA ec. 8–9 = DD-AVOCADO ec. 9–10) y error de seguimiento: forma cerrada verificada (V1) con T² en el término
  central de R_A2 (MODELO §4.3).
- P_AHV: rectángulo [x_lo, x_hi] × [−y_h, y_h] (marco del robot) de área máxima contenido en S_AHV = {v_H : ε ≤ ε_max}, con la
  inclusión comprobada en malla fina.
"""
import math
from functools import lru_cache

import numba as nb
import numpy as np

EPS = 1e-5


@nb.njit(cache=True)
def _det(ax, ay, bx, by):
    return ax * by - ay * bx


@nb.njit(cache=True)
def _lp1(P, D, no, radius, ox, oy, dir_opt, out):
    px, py, dx, dy = P[no, 0], P[no, 1], D[no, 0], D[no, 1]
    dot = px * dx + py * dy
    disc = dot * dot + radius * radius - (px * px + py * py)
    if disc < 0.:
        return False
    sd = math.sqrt(disc)
    tl = -dot - sd
    tr = -dot + sd
    for i in range(no):
        den = _det(dx, dy, D[i, 0], D[i, 1])
        num = _det(D[i, 0], D[i, 1], px - P[i, 0], py - P[i, 1])
        if abs(den) <= EPS:
            if num < 0.:
                return False
            continue
        t = num / den
        if den >= 0.:
            tr = min(tr, t)
        else:
            tl = max(tl, t)
        if tl > tr:
            return False
    if dir_opt:
        t = tr if (ox * dx + oy * dy) > 0. else tl
    else:
        t = dx * (ox - px) + dy * (oy - py)
        t = min(max(t, tl), tr)
    out[0] = px + t * dx
    out[1] = py + t * dy
    return True


@nb.njit(cache=True)
def _lp2(P, D, m, radius, ox, oy, dir_opt, res):
    if dir_opt:
        res[0] = ox * radius
        res[1] = oy * radius
    elif ox * ox + oy * oy > radius * radius:
        nrm = math.sqrt(ox * ox + oy * oy)
        res[0] = ox / nrm * radius
        res[1] = oy / nrm * radius
    else:
        res[0] = ox
        res[1] = oy
    tmp = np.empty(2)
    for i in range(m):
        if _det(D[i, 0], D[i, 1], P[i, 0] - res[0], P[i, 1] - res[1]) > 0.:
            if not _lp1(P, D, i, radius, ox, oy, dir_opt, tmp):
                return i
            res[0] = tmp[0]
            res[1] = tmp[1]
    return m


@nb.njit(cache=True)
def _lp3(P, D, m, n_obst, begin, radius, res, PP, DD):
    dist = 0.
    r2 = np.empty(2)
    for i in range(begin, m):
        if _det(D[i, 0], D[i, 1], P[i, 0] - res[0], P[i, 1] - res[1]) > dist:
            for j in range(n_obst):
                PP[j, 0] = P[j, 0]
                PP[j, 1] = P[j, 1]
                DD[j, 0] = D[j, 0]
                DD[j, 1] = D[j, 1]
            k = n_obst
            for j in range(n_obst, i):
                d = _det(D[i, 0], D[i, 1], D[j, 0], D[j, 1])
                if abs(d) <= EPS:
                    if D[i, 0] * D[j, 0] + D[i, 1] * D[j, 1] > 0.:
                        continue
                    ptx = 0.5 * (P[i, 0] + P[j, 0])
                    pty = 0.5 * (P[i, 1] + P[j, 1])
                else:
                    s = _det(D[j, 0], D[j, 1], P[i, 0] - P[j, 0], P[i, 1] - P[j, 1]) / d
                    ptx = P[i, 0] + s * D[i, 0]
                    pty = P[i, 1] + s * D[i, 1]
                drx = D[j, 0] - D[i, 0]
                dry = D[j, 1] - D[i, 1]
                nrm = math.sqrt(drx * drx + dry * dry)
                PP[k, 0] = ptx
                PP[k, 1] = pty
                DD[k, 0] = drx / nrm
                DD[k, 1] = dry / nrm
                k += 1
            n = _lp2(PP, DD, k, radius, -D[i, 1], D[i, 0], True, r2)
            if n >= k:
                res[0] = r2[0]
                res[1] = r2[1]
            dist = _det(D[i, 0], D[i, 1], P[i, 0] - res[0], P[i, 1] - res[1])


@nb.njit(cache=True)
def solve_lp(P, D, m, n_hard, radius, prefx, prefy):
    """argmin ||v − pref|| s.t. ||v|| <= radius, líneas duras [0, n_hard) y blandas [n_hard, m) (lp3 = la menos insegura).
    Devuelve (vx, vy, infeasible_soft)."""
    res = np.empty(2)
    n = _lp2(P, D, m, radius, prefx, prefy, False, res)
    soft_fail = False
    if n < m:
        soft_fail = True
        PP = np.empty((m, 2))
        DD = np.empty((m, 2))
        _lp3(P, D, m, n_hard, n, radius, res, PP, DD)
    return res[0], res[1], soft_fail


@nb.njit(cache=True)
def u_vector(rpx, rpy, rvx, rvy, R, tau, dt):
    """corrección mínima u (RVO2 computeNewVelocity): rp = p_j − p_i, rv = v_ref,i − v_j. Devuelve (ux, uy, dx, dy):
    dirección de la línea (dx, dy), con el lado factible a su izquierda."""
    dist2 = rpx * rpx + rpy * rpy
    R2 = R * R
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
            if _det(rpx, rpy, wx, wy) > 0.:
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
    return ux, uy, dx, dy


# ---------------------------------------------------------------- controlador NH y error de seguimiento
def nh_control(vx_loc, vy_loc, T, v_max, w_max, b):
    """f(v_H) en el marco del robot (x adelante). Devuelve (v, ω, región)."""
    V = math.hypot(vx_loc, vy_loc)
    if V < 1e-9:
        return 0.0, 0.0, 'A1'
    th = math.atan2(vy_loc, vx_loc)
    w = th / T
    if abs(w) > w_max:
        return 0.0, math.copysign(w_max, th), 'B'
    vstar = V if abs(th) < 1e-9 else V * th * math.sin(th) / (2.0 * (1.0 - math.cos(th)))
    vmw = v_max - abs(w) * b / 2.0
    if vstar <= vmw:
        return vstar, w, 'A1'
    return max(vmw, 0.0), w, 'A2'


def tracking_error(vx_loc, vy_loc, T, v_max, w_max, b):
    """ε (forma cerrada verificada V1; T² en el término central de R_A2)."""
    V = math.hypot(vx_loc, vy_loc)
    if V < 1e-12:
        return 0.0
    th = math.atan2(vy_loc, vx_loc)
    w = th / T
    if abs(w) > w_max:
        return abs(th) / w_max * V
    if abs(th) < 1e-9:
        return max(0.0, V - v_max) * T
    c, s = math.cos(th), math.sin(th)
    vstar = V * th * s / (2 * (1 - c))
    vmw = max(v_max - abs(w) * b / 2.0, 0.0)
    v = min(vstar, vmw)
    e2 = V * V * T * T - 2 * V * v * T * T * s / th + 2 * T * T * (1 - c) * v * v / (th * th)
    return math.sqrt(max(e2, 0.0))


@lru_cache(maxsize=256)
def pahv(T, v_max, w_max, b, eps_max, n=80):
    """rectángulo (x_lo, x_hi, y_h) de área máxima con [x_lo, x_hi] × [−y_h, y_h] ⊂ S_AHV, comprobado en malla 4× más fina.
    El dominio de búsqueda es |v| <= v_max (el LP también impone el círculo)."""
    g = np.linspace(-v_max, v_max, n)
    # a1.2: además de ε <= ε_max, |v_H| <= v_max (la continuación tras t1 debe ser alcanzable)
    ok = np.array([[math.hypot(x, y) <= v_max + 1e-12 and tracking_error(x, y, T, v_max, w_max, b) <= eps_max + 1e-12 for y in g]
                   for x in g])   # ok[ix, iy]
    best = (0.0, 0.0, 0.0, 0.0)
    i0 = int(np.argmin(np.abs(g)))
    for ilo in range(0, i0 + 1):
        for ihi in range(i0, n):
            # mayor y_h simétrico tal que todas las columnas x in [ilo, ihi] son admisibles en [−y_h, y_h]
            cols = ok[ilo:ihi + 1]
            jh = 0
            while i0 + jh + 1 < n and i0 - jh - 1 >= 0 and cols[:, i0 - jh - 1:i0 + jh + 2].all():
                jh += 1
            yh = g[i0 + jh] - g[i0]
            area = (g[ihi] - g[ilo]) * 2 * yh
            if area > best[0] and cols[:, i0:i0 + 1].all():
                best = (area, g[ilo], g[ihi], yh)
    _, xlo, xhi, yh = best
    # comprobación fina de inclusión (b1.2); si falla, encoger un 2 % hasta que pase
    for _ in range(50):                               # verificación NUMÉRICA de inclusión (a1.5: no es un certificado continuo)
        xs = np.linspace(xlo, xhi, 4 * n)
        ys = np.linspace(-yh, yh, 4 * n)
        edge = [(x, y) for x in xs for y in (-yh, yh)] + [(x, y) for y in ys for x in (xlo, xhi)]
        inner = [(x, y) for x in xs[::4] for y in ys[::4]]
        if all(math.hypot(x, y) <= v_max + 1e-12 and tracking_error(x, y, T, v_max, w_max, b) <= eps_max + 1e-12
               for x, y in edge + inner):
            return float(xlo), float(xhi), float(yh)
        xlo, xhi, yh = 0.98 * xlo, 0.98 * xhi, 0.98 * yh
    raise RuntimeError('P_AHV: no se pudo verificar la inclusión')


def rect_lines(theta, rect, P, D, k0=0):
    """los 4 lados de P_AHV rotado por theta, en sentido antihorario (lado factible a la izquierda, convención de RVO2).
    Escribe en P, D desde la fila k0; devuelve k0 + 4."""
    xlo, xhi, yh = rect
    c, s = math.cos(theta), math.sin(theta)
    corners = [(xlo, -yh), (xhi, -yh), (xhi, yh), (xlo, yh)]          # antihorario en el marco del robot
    W = [(c * x - s * y, s * x + c * y) for x, y in corners]
    for e in range(4):
        (ax, ay), (bx, by) = W[e], W[(e + 1) % 4]
        L = math.hypot(bx - ax, by - ay)
        P[k0 + e, 0], P[k0 + e, 1] = ax, ay
        D[k0 + e, 0], D[k0 + e, 1] = (bx - ax) / L, (by - ay) / L
    return k0 + 4
