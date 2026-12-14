"""v12: observador de cooperación AV (MODELO_V12.md §5.1–§5.3), fiel a AVOCADO §§III–IV (arXiv 2407.00507v4):
    ȯ = −d·o + d·A·tanh(a·o + c·e) + b                       (ec. 10)
    A ← (1 − δ_A)·A + δ_A·tanh(κ/τ_c) por paso del planificador  (recurrencia CONVEXA del código público, Agent.cpp; la ODE
                                                               transcrita de la ec. 11 da otra dinámica: a3.1. τ_c = ∞ -> 0)
    e = tanh(ε_e·(‖proj(Δv, u)‖/‖u‖ − ½))                    (ec. 15; Δv = v_j − v_j⁻)
    v_j^μ = v_j + (1 − A)·μ,  μ ~ U(−σ, σ)²                   (ecs. 18–19)
    q_AV = (o + 1)/2                                          (cooperación estimada del vecino)
Euler con el periodo del planificador. Adaptación SWAN declarada (b1.2): ventana win_dv para Δv (0 = pasos consecutivos, original).
Prioridad (MODELO §5.3): b = d·(2·q_prior − 1), q_prior = w_i/(w_i + ŵ_j); ŵ_j = w_i si no se leyó la clase del vecino.
Rasgos con SIGNO para la política (MODELO §5.5, observable): κ̂_W = −(v̂_j(t) − v̂_j(t−W))·u(t−W)/‖u(t−W)‖².
"""
import math
from collections import deque

import numpy as np

U_MIN = 0.02     # [cand] ‖u‖ mínimo para que la evidencia sea válida (b2.2)


def ttc(prx, pry, vtx, vty, R):
    """tiempo a colisión (AVOCADO ecs. 12–14) con p_r − p_i = (prx, pry) y ṽ = v_pref − v_i = (vtx, vty).
    Devuelve math.inf si no hay colisión; 0.0 si ya hay solape (caso de raíces de signo opuesto)."""
    b1 = vtx * vtx + vty * vty
    b2 = 2 * (vtx * prx + vty * pry)
    b3 = (prx * prx + pry * pry) - R * R          # ‖p + t·z‖² = R²  (a3.2: el texto de la ec. 14 trae el signo invertido;
                                                   # el código público de los autores usa éste)
    if b3 <= 0:                                    # C1: ya hay solape (o tangencia) -> 0, también con velocidad relativa nula
        return 0.0
    if b1 < 1e-12:                                 # C1: separados y sin cierre -> sin colisión
        return math.inf
    disc = b2 * b2 - 4 * b1 * b3
    if disc < 0:
        return math.inf
    sq = math.sqrt(disc)
    r1, r2 = (-b2 - sq) / (2 * b1), (-b2 + sq) / (2 * b1)
    if r1 > 0 and r2 > 0:
        return min(r1, r2)
    if r1 < 0 and r2 < 0:
        return math.inf
    return 0.0


def q_prior(w_self, w_other_seen):
    wj = w_self if w_other_seen is None else w_other_seen
    return w_self / (w_self + wj)


class AVObserver:
    """estado AV de un ego frente a un vecino j."""

    def __init__(self, cfg, rng, w_self):
        self.cfg = cfg
        self.rng = rng
        self.w_self = w_self
        self.o = 0.0
        self.A = 0.0
        self.e = 0.0
        self.e_valid = False
        self.tau_c = math.inf
        self.v_prev = None
        self.hist = deque(maxlen=64)            # (t, v_hat_j, u) para Δv en ventana y κ̂
        self.initialized = False

    def bias(self, w_seen):
        """a4: configuración principal b = 0 (la prioridad es contexto y objetivo, no predicción); el sesgo ponderado de la
        Proposición R es la ablación cfg.prior_bias."""
        if not self.cfg.prior_bias:
            return 0.0
        return self.cfg.d * (2 * q_prior(self.w_self, w_seen) - 1)

    def start(self, w_seen):
        """inicialización en el equilibrio de A = 0: o = b/d."""
        self.o = self.bias(w_seen) / self.cfg.d
        self.initialized = True

    def perturb(self, v_j):
        """ecs. 18–19: devuelve v_j^μ (usa el A vigente, antes de actualizar)."""
        s = self.cfg.sigma
        mu = self.rng.uniform(-s, s, size=2)
        return v_j + (1 - self.A) * mu

    def update(self, t, dt, rel_p, v_pref, v_j, u, R, w_seen, fresh=True, meas_ver=None):
        """un paso del observador con: rel_p = p_ego − p_j, v_pref del ego, v_j medido (sin perturbar), u = corrección mínima del
        par calculada con v_j^μ (la del planificador). Devuelve q_AV."""
        cfg = self.cfg
        if not self.initialized:
            self.start(w_seen)
        # atención (ec. 11) con τ_c (ecs. 12–14), ṽ = v_pref − v_j
        self.tau_c = ttc(rel_p[0], rel_p[1], v_pref[0] - v_j[0], v_pref[1] - v_j[1], R)
        inp = 0.0 if math.isinf(self.tau_c) else math.tanh(cfg.kappa / max(self.tau_c, 1e-6))
        self.A = (1 - cfg.delta_A) * self.A + cfg.delta_A * inp           # a3.1: A ∈ [0, 1] por combinación convexa
        # evidencia (ec. 15) con Δv en ventana (adaptación declarada) o entre pasos (original)
        dv = None
        if cfg.win_dv <= 0:
            if self.v_prev is not None:
                dv = v_j - self.v_prev
        else:
            past = [h for h in self.hist if h[0] <= t - cfg.win_dv + 1e-9]
            if past:
                dv = v_j - past[-1][1]
        un = float(np.hypot(u[0], u[1]))
        # a6: sólo hay evidencia nueva si el track recibió una medición desde el paso anterior (máscara de novedad), para no
        # contar varias veces una única medida retenida
        if dv is not None and (fresh or not cfg.mask_e) and (un >= U_MIN or (not cfg.mask_e and un > 1e-12)):
            proj = abs(float(dv @ u)) / un                  # ‖proj(Δv, u)‖ = |Δv·u|/‖u‖
            self.e = math.tanh(cfg.eps_e * (proj / un - 0.5))
            self.e_valid = True
        else:
            self.e_valid = False                            # b2.2: sin evidencia válida, e no se inventa (término c·e = 0)
        e_term = self.e if self.e_valid else 0.0
        b = self.bias(w_seen)
        self.o += dt * (-cfg.d * self.o + cfg.d * self.A * math.tanh(cfg.a * self.o + cfg.c * e_term) + b)
        self.o = min(max(self.o, -1.0), 1.0)
        self.v_prev = v_j.copy()
        self.hist.append((t, v_j.copy(), np.array(u, float), meas_ver))
        return (self.o + 1) / 2

    def kappa_hat(self, t, W):
        """rasgo observable con signo: −(v̂_j(t) − v̂_j(t−W))·u(t−W)/‖u(t−W)‖², o None si no es válido."""
        past = [h for h in self.hist if h[0] <= t - W + 1e-9]
        if not past or not self.hist:
            return None
        t0, v0, u0, ver0 = past[-1]
        ver1 = self.hist[-1][3]
        if ver0 is not None and ver1 is not None and ver0 == ver1:
            return None                     # C10a: sin mediciones distintas entre los extremos de la ventana (pérdida) -> inválido
        un2 = float(u0 @ u0)
        if un2 < U_MIN ** 2:
            return None
        return float(-(self.hist[-1][1] - v0) @ u0 / un2)
