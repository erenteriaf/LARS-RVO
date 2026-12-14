"""v12c: control NH numéricamente estable (D2; anexo A2 de diag_v12b/AUDITORIA_RESULTADOS_astra.md, findings §AAAAAA-16).

v12 calcula v* = V·θ·sen θ/(2(1 − cos θ)), que sufre cancelación catastrófica para |θ| pequeño (con D1 de v12b_v3 se evita la división
entre cero, pero cerca de θ = 1.1e-8 todavía devuelve v ≈ 0.054 cuando el valor correcto es ≈ 0.1). Aquí se usa la forma equivalente
    v* = V·θ/(2·tan(θ/2)),
con la serie V·(1 − θ²/12 − θ⁴/720) para |θ| < 1e-4 (el término siguiente es < 1e-28 relativo) y las MISMAS saturaciones de v12
(giro máximo -> región B; v* ≤ v_max − |ω|·b/2 -> región A2).
"""
import math

THETA_SERIES = 1e-4


def vstar_factor(th):
    """f(θ) = θ/(2·tan(θ/2)) = (θ/2)·cot(θ/2), estable; f(0) = 1."""
    if abs(th) < THETA_SERIES:
        t2 = th * th
        return 1.0 - t2 / 12.0 - t2 * t2 / 720.0
    return th / (2.0 * math.tan(th / 2.0))


def nh_control_stable(vx_loc, vy_loc, T, v_max, w_max, b):
    """f(v_H) en el marco del robot (x adelante). Devuelve (v, ω, región), como v12.orca_dd.nh_control."""
    V = math.hypot(vx_loc, vy_loc)
    if V < 1e-9:
        return 0.0, 0.0, 'A1'
    th = math.atan2(vy_loc, vx_loc)
    w = th / T
    if abs(w) > w_max:
        return 0.0, math.copysign(w_max, th), 'B'
    vstar = V * vstar_factor(th)
    vmw = v_max - abs(w) * b / 2.0
    if vstar <= vmw:
        return vstar, w, 'A1'
    return max(vmw, 0.0), w, 'A2'
