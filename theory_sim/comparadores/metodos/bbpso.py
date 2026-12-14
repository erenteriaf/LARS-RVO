"""BB-PSO + RVO con prioridades — Sanchez-Vaca, Sanchez-Ante, Abaunza, «Enhanced Multi-Robot Collision Avoidance with Prioritized BB-PSO
and Reciprocal Velocity Obstacles», Tecnológico de Monterrey (2026; Literature/main.pdf, leído 2026-11-18). Artículo del profesor.

Fiel a §2–§3 del artículo:
  - RV: |RV| velocidades alcanzables muestreadas estocásticamente por aceleración (§3.1, mejora 1 de §4): v = v_i + a·Δt con
    ‖a‖ <= a_max (uniforme en el disco) y ‖v‖ <= v_max (ec. 2). Semilla determinista (semilla_base, id del robot, paso) (§3.1).
  - RAV = candidatos de RV fuera de todos los obstáculos de velocidad con horizonte T_h (ecs. 5, 6, 8, 11): RVO para los otros robots
    (Algoritmo 1: «Compute the reciprocal velocity obstacle»), VO para obstáculos pasivos.
  - Costo (ec. 13, verificado sobre la imagen del PDF):
        J(v) = α_i ‖g − x'‖ + β_i Σ_{o∈O} (1/‖d_o‖)·(½·tanh(−(‖d_o‖ − d_safe)) + ½),   x' = x + v·Δt,  d_o = x_o − x'.
  - Prioridad (ec. 14): α_i = α(0.5 + 0.5 P_i), β_i = β(0.5 + 0.5(1 − P_i)), P_i ∈ [0, 1].
  - BB-PSO (ec. 12): cada partícula codifica una velocidad; la nueva muestra ~ N((pbest + gbest)/2, |pbest − gbest|); las que caen
    fuera de RAV se descartan. Tras N iteraciones se manda gbest (§2.3).
  - Parámetros finales (§4.1): α = 2, β = 3, T_h = 1.5 s, d_safe = 2.1 m, N = 40, |RV| = 50, ip = 0.85.
  - Línea base voraz (§4.3): mínimo de J directamente sobre RAV (`voraz=True`).

Lo que el artículo NO fija y aquí se declara (D1–D6 en README):
  D1 `ip` aparece sólo en la tabla de ajuste (ip ∈ {0.75, 0.85}) sin definición. Se lee como la probabilidad, por coordenada, de tomar
     la muestra gaussiana de la ec. 12 en vez de conservar la coordenada de pbest (variante «exploiting» de BB-PSO de Kennedy, 2003).
  D2 Las partículas iniciales son los elementos de RAV (hasta |RV|); pbest = posición inicial; gbest = el mejor por J.
  D3 RAV vacío (el artículo no lo trata): se manda el candidato de RV con MAYOR tiempo a colisión (desempate por J). Se cuenta.
  D4 Una muestra «descartada» deja a la partícula en su pbest ese ciclo.
  D5 O = posiciones de los otros robots y objetos rastreados; las paredes (estructura) sólo entran por el VO de RAV, no en J (el
     artículo no tiene obstáculos estáticos; sumar decenas de puntos de pared en J dominaría el costo).
  D6 La desviación de la ec. 12 se toma por coordenada (|pbest_d − gbest_d|), como en BB-PSO de Kennedy (2003).
  D7 Cota de velocidad: el texto (ec. 2) usa normas (‖v‖ <= v_max, ‖Δv‖ <= a_max·Δt) -> `cota='norma'` (por defecto). Sus cifras
     (26.11 m en 31.09 s: 0.84 m/s de media > v_max = 0.7) y la rejilla rectangular de RV de su figura 1 sólo son compatibles con
     una cota POR COMPONENTE -> `cota='caja'` (|v_x|, |v_y| <= v_max; |Δv_x|, |Δv_y| <= a_max·Δt). Se reportan las dos.
  D8 (opcional, sólo robot diferencial) envoltura de NH-ORCA (Alonso-Mora et al. 2013), la misma de NH-ORCA y DD-AVOCADO: RAV además
     dentro de P_AHV ⊂ S_AHV (Situacion.poligono) y radios inflados con ε_max (lo hace el adaptador). El artículo no tiene versión
     diferencial; sin esto el error de seguimiento no está acotado.
"""
import math
from dataclasses import dataclass

import numpy as np

from . import geometria as G


@dataclass(frozen=True)
class CfgBBPSO:
    alfa: float = 2.0
    beta: float = 3.0
    T_h: float = 1.5
    d_safe: float = 2.1
    n_iter: int = 40
    n_rv: int = 50
    ip: float = 0.85
    semilla_base: int = 1009
    voraz: bool = False
    radio_vecindad: float = math.inf   # el artículo considera a todos los agentes (§2.1: «access to estimates of … the other agents»)
    paredes_en_costo: bool = False     # D5
    cota: str = 'caja'                 # D7: 'caja' (adoptada: reproduce las tablas 5–6, §AAAAAA-91) | 'norma'
    O_historial: bool = False          # D5″ (ronda 2 de la auditoría, sensibilidad): con O_moviles, O incluye además las pistas cuyo id
    #                                    fue móvil alguna vez (robots detenidos sí; cajas y fantasmas quietos no)
    O_moviles: bool = False            # D5′ (§AAAAAA-110, auditoría): True -> O del costo = sólo vecinos MÓVILES (los otros agentes en
    #                                    movimiento; el artículo no tiene obstáculos estáticos, §3.2); pistas quietas (cajas, fantasmas,
    #                                    robots detenidos, desconocidos) y paredes sólo como VO en el RAV. False = D5 original (todas las pistas)


class BBPSO:
    def __init__(self, cfg=CfgBBPSO()):
        self.cfg = cfg
        self.nombre = 'bbpso_voraz' if cfg.voraz else 'bbpso'
        self.n_rav_vacio = 0

    # -- piezas ------------------------------------------------------------------------------------------------
    def _rng(self, sit):
        return np.random.default_rng([int(self.cfg.semilla_base), int(sit.id_propio) & 0xFFFFFFFF, int(sit.k) & 0xFFFFFFFF])

    def muestrear_rv(self, sit, rng):
        n = self.cfg.n_rv
        out = []
        ra = sit.a_max * sit.dt
        caja = self.cfg.cota == 'caja'
        for _ in range(50):
            m = 2 * n
            if caja:
                C = sit.v[None, :] + ra * (2.0 * rng.random((m, 2)) - 1.0)
                C = C[np.all(np.abs(C) <= sit.v_max, 1)]
            else:
                rr = ra * np.sqrt(rng.random(m))
                th = 2.0 * math.pi * rng.random(m)
                C = np.stack([sit.v[0] + rr * np.cos(th), sit.v[1] + rr * np.sin(th)], 1)
                C = C[np.hypot(C[:, 0], C[:, 1]) <= sit.v_max]
            out.append(C)
            if sum(c.shape[0] for c in out) >= n:
                break
        C = np.vstack(out)[:n]
        if C.shape[0] == 0:          # velocidad actual por encima de v_max y a_max·Δt insuficiente: la más cercana admisible
            s = float(np.hypot(*sit.v))
            C = (sit.v / s * max(0.0, min(sit.v_max, s - ra)))[None, :]
        return C

    def _conos(self, sit):
        """lista de (p_rel, recíproco, v_j, R) de los obstáculos de velocidad."""
        vs, ob = G.vecinos_en(sit, self.cfg.radio_vecindad)
        L = [(nb.p - sit.p, nb.reciproco, nb.v, sit.r + nb.r) for nb in vs]
        if ob is not None:
            L += [(q - sit.p, False, np.zeros(2), sit.r + sit.r_obst) for q in ob]
        return L

    def tc(self, sit, C, conos):
        """tiempo a colisión mínimo sobre todos los conos, vectorizado (n candidatos × m conos); solape: sólo prohibido seguir
        acercándose (t = 0 si se acerca, ∞ si se aleja)."""
        if not conos:
            return np.full(C.shape[0], np.inf)
        Pr = np.array([c[0] for c in conos], float)              # (m, 2)
        rec = np.array([c[1] for c in conos], bool)
        Vj = np.array([c[2] for c in conos], float)
        R = np.array([c[3] for c in conos], float)
        W = np.where(rec[None, :, None], 2.0 * C[:, None, :] - sit.v[None, None, :] - Vj[None, :, :], C[:, None, :] - Vj[None, :, :])
        a = W[..., 0] ** 2 + W[..., 1] ** 2
        b = W[..., 0] * Pr[None, :, 0] + W[..., 1] * Pr[None, :, 1]
        c = (Pr[:, 0] ** 2 + Pr[:, 1] ** 2 - R * R)[None, :]
        disc = b * b - a * c
        ok = (b > 0.0) & (disc >= 0.0) & (a > 1e-14)
        t = np.full(a.shape, np.inf)
        t[ok] = (b[ok] - np.sqrt(disc[ok])) / a[ok]
        sol = np.broadcast_to(c <= 0.0, a.shape)
        t = np.where(sol, np.where(b > 0.0, 0.0, np.inf), t)
        return t.min(axis=1)

    def admisible(self, sit, C, conos):
        """RAV (ec. 11) ∧ ec. 2 (rapidez y aceleración)."""
        if self.cfg.cota == 'caja':
            ok = np.all(np.abs(C) <= sit.v_max + 1e-12, 1)
            ok &= np.all(np.abs(C - sit.v[None, :]) <= sit.a_max * sit.dt + 1e-12, 1)
        else:
            ok = np.hypot(C[:, 0], C[:, 1]) <= sit.v_max + 1e-12
            ok &= np.hypot(C[:, 0] - sit.v[0], C[:, 1] - sit.v[1]) <= sit.a_max * sit.dt + 1e-12
        if sit.poligono is not None:                      # envoltura NH-ORCA opcional (D8)
            xlo, xhi, yh, th = sit.poligono
            cr, sr = math.cos(th), math.sin(th)
            X = cr * C[:, 0] + sr * C[:, 1]
            Y = -sr * C[:, 0] + cr * C[:, 1]
            ok &= (X >= xlo - 1e-12) & (X <= xhi + 1e-12) & (np.abs(Y) <= yh + 1e-12)
        ok &= self.tc(sit, C, conos) > self.cfg.T_h
        return ok

    def costo(self, sit, C):
        """ec. 13 con los pesos de la ec. 14."""
        cfg = self.cfg
        P = float(sit.prioridad)
        a_i = cfg.alfa * (0.5 + 0.5 * P)
        b_i = cfg.beta * (0.5 + 0.5 * (1.0 - P))
        X = sit.p[None, :] + C * sit.dt
        J = a_i * np.hypot(sit.meta[0] - X[:, 0], sit.meta[1] - X[:, 1])
        O = [nb.p for nb in sit.vecinos if (nb.reciproco or not cfg.O_moviles or (cfg.O_historial and nb.fue_movil))]
        if cfg.paredes_en_costo and sit.obst is not None:
            O += list(sit.obst)
        for xo in O:
            d = np.maximum(np.hypot(xo[0] - X[:, 0], xo[1] - X[:, 1]), 1e-6)
            J = J + b_i * (1.0 / d) * (0.5 * np.tanh(-(d - cfg.d_safe)) + 0.5)
        return J

    # -- paso ----------------------------------------------------------------------------------------------------
    def elegir(self, sit):
        cfg = self.cfg
        rng = self._rng(sit)
        RV = self.muestrear_rv(sit, rng)
        conos = self._conos(sit)
        ok = self.admisible(sit, RV, conos)
        RAV = RV[ok]
        diag = dict(n_rv=int(RV.shape[0]), n_rav=int(RAV.shape[0]), rav_vacio=False, aceptadas=0, iter=0)
        if RAV.shape[0] == 0:
            self.n_rav_vacio += 1
            tcv = self.tc(sit, RV, conos)
            J = self.costo(sit, RV)
            i = int(np.lexsort((J, -tcv))[0])            # D3: mayor tc, desempate por J
            diag.update(rav_vacio=True, J=float(J[i]), tc=float(tcv[i]))
            return RV[i].copy(), diag
        J = self.costo(sit, RAV)
        if cfg.voraz:
            i = int(np.argmin(J))
            diag.update(J=float(J[i]))
            return RAV[i].copy(), diag
        X = RAV.copy()                                    # D2
        pb, Jpb = X.copy(), J.copy()
        g = int(np.argmin(Jpb))
        gb, Jgb = pb[g].copy(), float(Jpb[g])
        acept = 0
        for it in range(cfg.n_iter):
            mu = 0.5 * (pb + gb[None, :])
            sd = np.abs(pb - gb[None, :])                  # D6
            Z = mu + sd * rng.standard_normal(pb.shape)
            usar = rng.random(pb.shape) < cfg.ip            # D1
            Y = np.where(usar, Z, pb)
            okY = self.admisible(sit, Y, conos)             # D4: fuera de RAV -> se descarta
            if not okY.any():
                continue
            JY = np.full(Y.shape[0], np.inf)
            JY[okY] = self.costo(sit, Y[okY])
            mejor = JY < Jpb
            acept += int(okY.sum())
            pb[mejor], Jpb[mejor] = Y[mejor], JY[mejor]
            g = int(np.argmin(Jpb))
            if Jpb[g] < Jgb:
                gb, Jgb = pb[g].copy(), float(Jpb[g])
        diag.update(J=Jgb, aceptadas=acept, iter=cfg.n_iter)
        return gb, diag
