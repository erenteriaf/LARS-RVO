"""AVOCADO / DD-AVOCADO — Martinez-Baselga, Sebastián, Montijano, Riazuelo, Sagüés, Montano, «AVOCADO: Adaptive Optimal Collision
Avoidance driven by Opinion», IEEE T-RO 41 (2025) 2495–2511 (arXiv 2407.00507), y Martinez-Baselga, Lanaspa, Riazuelo, Montano,
«DD-AVOCADO», Robotics 15(4):72 (2026).

Reutiliza, SIN modificarlo, el módulo geométrico ya verificado de v12 (LP, u, P_AHV, NH); el observador de opinión se
reescribió FIEL al código público (clase ObsCodigo; el de v12, v12.avocado.AVObserver, difiere en 4 puntos, findings §AAAAAA-91).
Antes: módulos de v12 (findings §AAAAAA-1…8; v12/MODELO_V12.md §4–§5; 17 pruebas):
  v12.avocado.AVObserver   dinámica de opinión (ec. 10), atención con recurrencia convexa del código público, evidencia (ec. 15),
                           perturbación de la velocidad del vecino (ecs. 18–19), q = (o + 1)/2.
  v12.orca_dd              LP de RVO2, corrección mínima u (RVO2), P_AHV (S_AHV en malla 80×80) y control NH de NH-ORCA (ecs. 9–10).

Fiel a los artículos y al código público (github.com/dmartinezbaselga/AVOCADO, actors.py / simple_example.py, consultado 2026-11-18):
  - Tabla I / simple_example.py: a = 0.3, c = 0.7, d = 2, κ = 14.15, ε = 3.22, δ = 0.57, b = 0.
  - Ruido del vecino: σ = 1e-4 (tabla I); el código público usa max_noise = 5e-4 (parámetro `ruido`).
  - Código público: neighbor_dist = 2.5 m, maxNeighbors = 15, timeHorizon = timeHorizonObst = 2.5 s.
  - Línea OCA: la ec. 7 del texto usa la velocidad PRESCRITA v^pre como referencia, pero el código público (src/Agent.cpp,
    computeNewVelocity) usa la velocidad ACTUAL: relativeVelocity = velocity_ − (v_j + (1 − A)·ruido) y line.point = velocity_ +
    (1 − clip((o + 1)/2, 0, 1))·u, y omite la línea si esa cuota es 0. Se sigue el CÓDIGO (con la referencia del texto, incluso α = ½
    fijo produce colisiones en el círculo cooperativo; v12 usaba la del texto). α = 1 − q (cuota propia), q = (o + 1)/2.
  - DD-AVOCADO: velocidad holónoma en el rectángulo P_AHV ⊂ S_AHV = {v_H : ε(v_H) <= ε_max} (restricciones duras), radio inflado
    r_i + ε_max por robot, y seguimiento con el controlador de NH-ORCA (T). Hardware DD-AVOCADO: ε_max = 0.10 m, T = 0.35 s.
  - Obstáculos estáticos: líneas ORCA de obstáculo DURAS (RVO2) con horizonte timeHorizonObst, v·n <= (‖q‖ − R)/τ_obst por punto.

Declarado (no fijado por los artículos): suelo de α (alpha_min = 0, sin suelo); vecinos = pistas recíprocas (las no móviles del LIDAR
entran como obstáculo pasivo con α = 1 vía línea ORCA con v_j = 0, que es lo que hace RVO2 con agentes de const_alpha = 0 en el código
público: «other agents … const_alpha=0.0»). El control NH es `v12b_v3.geom.nh_control_safe` (idéntico a v12 salvo la ventana de división
por cero, findings §AAAAAA-12).
"""
import math
from dataclasses import dataclass

import numpy as np

from v12 import avocado as AV
from v12 import orca_dd as OD


@dataclass(frozen=True)
class CfgAVOCADO:
    # opinión (tabla I)
    a: float = 0.3
    c: float = 0.7
    d: float = 2.0
    kappa: float = 14.15
    eps_e: float = 3.22
    delta_A: float = 0.57
    sigma: float = 1e-4            # ruido de la velocidad percibida del vecino (tabla I)
    win_dv: float = 0.0            # Δv entre pasos consecutivos (original)
    mask_e: bool = False           # False = AVOCADO original (sin máscara de evidencia de v12)
    prior_bias: bool = False       # b = 0
    # ORCA (código público)
    neigh_dist: float = 2.5
    max_vecinos: int = 15
    tau: float = 2.5
    tau_obst: float = 2.5
    factor_radio: float = 1.0      # el código público holónomo usa 1.1 (validación); DD-AVOCADO infla con ε_max
    alpha_min: float = 0.0
    alpha_fijo: float = None       # α constante sin opinión (0.5 + referencia 'actual' = ORCA / NH-ORCA)
    referencia: str = 'actual'     # 'actual': v_ref = velocidad actual (código público, Agent.cpp: line.point = velocity_ + …·u);
                                   # 'pref': v_pref (texto de la ec. 7; con α = ½ fijo choca en el círculo, findings §AAAAAA-90)
    # DD-AVOCADO
    dd: bool = True
    T: float = 0.35
    eps_max: float = 0.10


class _CfgObs:
    """atributos que espera v12.avocado.AVObserver."""

    def __init__(self, c):
        for k in ('a', 'c', 'd', 'kappa', 'eps_e', 'delta_A', 'sigma', 'win_dv', 'mask_e', 'prior_bias'):
            setattr(self, k, getattr(c, k))


class ObsCodigo:
    """observador de opinión EXACTO del código público (src/Agent.cpp, computeAlphas; consultado 2026-11-18), por vecino:
      nuevo vecino: α = b/d, u = 0, atención = 0
      τ: tiempo a colisión con las velocidades ACTUALES (Δp = p_i − p_j, Δv = v_i − v_j, radio combinado); ya en colisión -> 1e-6;
         sin colisión futura o ‖Δv‖² < 1e-6 -> ∞
      atención ← (1 − δ)·atención + δ·tanh(κ/(τ + 1e-8))
      P = ((Δv_t·u)/(u·u + 1e-6))·u con Δv_t = v_j − v_j⁻ y u la del paso ANTERIOR; α̂ = tanh(ε(‖P‖/(‖u‖ + 1e-6) − ½))
      α ← α + (−d·α + d·atención·tanh(a·α + c·α̂) + b)·Δt      (sin recorte)
      cuota propia (en computeNewVelocity) = 1 − clip((α + 1)/2, 0, 1); ruido del vecino (1 − atención)·U(−σ, σ)²."""

    def __init__(self, cfg):
        self.c = cfg
        self.alpha = 0.0 / cfg.d          # b/d con b = 0
        self.att = 0.0
        self.u = np.zeros(2)
        self.v_prev = None

    def actualizar(self, dp, dv, R, v_j, dt):
        c = self.c
        a = float(dv @ dv)
        b = 2.0 * float(dv @ dp)
        cc = float(dp @ dp) - R * R
        if cc < 0.0:
            tau = 1e-6
        elif a < 1e-6:
            tau = math.inf
        else:
            root = b * b - 4.0 * a * cc
            if root < 0.0:
                tau = math.inf
            else:
                tau = (-b - math.sqrt(root)) / (2.0 * a)
                if tau < 0.0:
                    tau = math.inf
        self.att = (1.0 - c.delta_A) * self.att + c.delta_A * (0.0 if math.isinf(tau) else math.tanh(c.kappa / (tau + 1e-8)))
        dvt = np.zeros(2) if self.v_prev is None else v_j - self.v_prev
        u = self.u
        P = (float(dvt @ u) / (float(u @ u) + 1e-6)) * u
        ah = math.tanh(c.eps_e * (float(np.hypot(*P)) / (float(np.hypot(*u)) + 1e-6) - 0.5))
        self.alpha += (-c.d * self.alpha + c.d * self.att * math.tanh(c.a * self.alpha + c.c * ah) + 0.0) * dt
        self.v_prev = v_j.copy()
        return self.alpha

    def cuota(self):
        return 1.0 - max(0.0, min(1.0, (self.alpha + 1.0) * 0.5))


class AVOCADO:
    def __init__(self, cfg=CfgAVOCADO(), semilla=0, b_via=None, w_max=None):
        self.cfg = cfg
        self.nombre = 'avocado' if cfg.alpha_fijo is None else 'orca'
        self._co = _CfgObs(cfg)
        self.rng = np.random.default_rng(semilla)
        self.obs = {}                  # id -> (AVObserver, t_visto)
        self.b_via, self.w_max = b_via, w_max
        self._rect = {}

    def rect(self, v_max):
        k = round(v_max, 4)
        if k not in self._rect:
            wm = min(self.w_max, 0.999 * 2.0 * v_max / self.b_via)          # v12 a1.3
            self._rect[k] = (OD.pahv(self.cfg.T, v_max, wm, self.b_via, self.cfg.eps_max), wm)
        return self._rect[k]

    def radio_par(self, sit, nb):
        c = self.cfg
        if c.dd:
            return sit.r + nb.r + 2.0 * c.eps_max
        return c.factor_radio * (sit.r + nb.r)

    def elegir(self, sit, rumbo=0.0):
        """sit en un marco que NO gira con el robot (la evidencia usa Δv entre pasos). rumbo = orientación del robot en ese marco
        (para el rectángulo P_AHV, definido en el marco del robot). Devuelve v_H en el marco de sit."""
        c = self.cfg
        vp = np.asarray(sit.v_pref, float)
        vr = vp if c.referencia == 'pref' else np.asarray(sit.v, float)
        vs = sorted((nb for nb in sit.vecinos if float(np.hypot(*(nb.p - sit.p))) <= c.neigh_dist),
                    key=lambda nb: float(np.hypot(*(nb.p - sit.p))))[:c.max_vecinos]
        ob = []
        if sit.obst is not None and len(sit.obst):
            d = np.hypot(sit.obst[:, 0] - sit.p[0], sit.obst[:, 1] - sit.p[1])
            ob = sit.obst[d <= c.neigh_dist]
        m = 4 + len(ob) + len(vs)
        P, D = np.empty((m, 2)), np.empty((m, 2))
        k = 0
        if c.dd:
            rect, _ = self.rect(sit.v_max)
            k = OD.rect_lines(rumbo, rect, P, D, 0)
        R_o = (sit.r + sit.r_obst + (c.eps_max if c.dd else 0.0)) * (1.0 if c.dd else c.factor_radio)
        for q in ob:
            rel = q - sit.p
            dq = float(np.hypot(*rel))
            if dq < 1e-6:
                continue
            n = rel / dq
            b = max(dq - R_o, 0.0) / c.tau_obst
            if b >= sit.v_max:
                continue
            P[k] = b * n
            D[k] = (-n[1], n[0])
            k += 1
        n_hard = k
        alfas, qs = {}, {}
        for nb in vs:
            rel = nb.p - sit.p
            Rp = self.radio_par(sit, nb)
            if nb.reciproco and c.alpha_fijo is not None:
                ux, uy, dx, dy = OD.u_vector(rel[0], rel[1], vr[0] - nb.v[0], vr[1] - nb.v[1], Rp, c.tau, sit.dt)
                al = float(c.alpha_fijo)
            elif nb.reciproco:
                e = self.obs.get(nb.id)
                if e is None:
                    e = self.obs[nb.id] = [ObsCodigo(c), sit.t]
                e[1] = sit.t
                o = e[0]
                vj = np.asarray(nb.v, float)
                o.actualizar(-rel, vr - vj, Rp, vj, sit.dt)                     # computeAlphas (antes de computeNewVelocity)
                vj_mu = vj + (1.0 - o.att) * self.rng.uniform(-c.sigma, c.sigma, 2)
                ux, uy, dx, dy = OD.u_vector(rel[0], rel[1], vr[0] - vj_mu[0], vr[1] - vj_mu[1], Rp, c.tau, sit.dt)
                o.u = np.array([ux, uy])
                al = min(o.cuota(), 1.0 - c.alpha_min) if c.alpha_min > 0 else o.cuota()
                qs[nb.id] = 1.0 - al
            else:
                ux, uy, dx, dy = OD.u_vector(rel[0], rel[1], vr[0] - nb.v[0], vr[1] - nb.v[1], Rp, c.tau, sit.dt)
                al = 1.0
            alfas[nb.id] = al
            if al <= 0.0:                  # Agent.cpp: la línea sólo se añade si la cuota propia es > 0
                continue
            P[k] = (vr[0] + al * ux, vr[1] + al * uy)
            D[k] = (dx, dy)
            k += 1
        for i in [i for i, (_, tv) in self.obs.items() if sit.t - tv > 5.0]:
            del self.obs[i]
        vx, vy, falla = OD.solve_lp(P, D, k, n_hard, sit.v_max, vp[0], vp[1])
        return np.array([vx, vy]), dict(alfas=alfas, q=qs, n_duras=n_hard, n_blandas=k - n_hard, lp_falla=bool(falla),
                                        alfa_media=float(np.mean(list(alfas.values()))) if alfas else None)


def CfgORCA(**kw):
    """NH-ORCA — Alonso-Mora, Breitenmoser, Rufli, Beardsley, Siegwart, «Optimal Reciprocal Collision Avoidance for Multiple
    Non-Holonomic Robots», DARS 2010 (Springer 2013), sobre ORCA de van den Berg, Guy, Lin, Manocha (ISRR 2009/2011):
    ORCA recíproco (α = ½) con referencia = velocidad holónoma actual (RVO2: velocity_ = newVelocity_), radio inflado r + ε_max,
    v_H restringida a P_AHV ⊂ S_AHV y seguimiento con el controlador NH (T). Es exactamente la base de DD-AVOCADO sin la opinión:
    mismos τ, ε_max, T y obstáculos (declarado: se toman los de DD-AVOCADO/código público para que la pareja ORCA–AVOCADO aísle la
    opinión)."""
    base = dict(alpha_fijo=0.5)
    base.update(kw)
    return CfgAVOCADO(**base)
