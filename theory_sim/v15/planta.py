"""[v15] V13: planta (v15: + ganancia de giro k_w y zona muerta del cuerpo v_dz/w_dz tras el firmware) diferencial de N robots con firmware modelado (ESPEC §2; modelo_v13.tex ec. 2).

Por robot y rueda k ∈ {l, r}:
  mando (v^c, ω^c) -> [factor direccional sobre ω^c] -> consigna de rueda ω_k^c = (v^c ∓ ω^c·B/2)/R_W
  -> relevo (cero si el último mando tiene más de 0.25 s) -> [firmware: cero si no llegan mensajes en 0.5 s]
  -> retardo puro d_k (la componente de giro, d_k + d_w_extra: fase 1b) -> pendiente 40 rad/s² -> zona muerta D -> ganancia g_k
  -> segundo orden ω̈ + 2ζ_k ω_n ω̇ + ω_n² ω = ω_n² u (discretización EXACTA con retención de orden cero a 100 Hz)
  -> cinemática diferencial exacta (arco) con R_W y B nominales.
Odometría: Δθ̂ = s_θ^± Δθ + κ Δs, Δŝ = s_d Δs (s_θ^+ si Δθ > 0); historial de 2.56 s para servir la odometría con su latencia.

El relevo se modela vivo (publica a 20 Hz lo último que recibió, o cero si es viejo); `matar_relevo(i, t)` simula que el relevo deja de
publicar en t, y entonces actúa la vigilancia de 0.5 s del firmware (prueba). Todo el integrador está en numba sobre todos los robots.
"""
import math

import numba as nb
import numpy as np
from scipy.linalg import expm

from v15 import params as PR

H_CMD = 32        # mandos guardados por robot (cubre > 3 s a 10 Hz)
H_HIST = 256      # muestras de 10 ms guardadas (2.56 s)


def _discretiza(zeta, wn, dt):
    """(Ad 2×2, Bd 2) exactos con entrada constante en dt."""
    A = np.array([[0.0, 1.0], [-wn * wn, -2.0 * zeta * wn]])
    M = np.zeros((3, 3))
    M[:2, :2] = A
    M[:2, 2] = (0.0, wn * wn)
    E = expm(M * dt)
    return E[:2, :2].copy(), E[:2, 2].copy()


@nb.njit(cache=True)
def _salida_firmware(ht, hv, hw, n, tau, t_muerto):
    """mando (v, ω) que el firmware tiene vigente en el instante tau (antes del retardo de rueda)."""
    if tau >= t_muerto:                      # el relevo dejó de publicar en t_muerto: el firmware sostiene 0.5 s
        if tau - t_muerto > PR.WD_FIRMWARE:
            return 0.0, 0.0
        tau = t_muerto
    k = -1
    m = min(n, H_CMD)
    for j in range(m):                       # el más reciente con sello <= tau
        idx = (n - 1 - j) % H_CMD
        if ht[idx] <= tau + 1e-9:
            k = idx
            break
    if k < 0:
        return 0.0, 0.0
    if tau - ht[k] > PR.WD_RELEVO + 1e-9:
        return 0.0, 0.0
    return hv[k], hw[k]


@nb.njit(cache=True)
def _avanzar(nsub, dt, k0, q, wst, us, odo, ht, hv, hw, hn, t_muerto, d, dwx, Ad, Bd, dz, g, dir_sgn, dir_f, s_pos, s_neg, s_d,
             kappa, hist_q, hist_o, kw, vdz, wdz):
    """integra nsub pasos de dt para todos los robots. k0 = índice global del primer paso; escribe hist_*[(k0+s+1) % H_HIST]."""
    n = q.shape[0]
    slope = PR.PEND_RUEDA * dt
    for s in range(nsub):
        t = (k0 + s) * dt
        for i in range(n):
            # consignas de rueda con el retardo de cada rueda
            for wh in range(2):
                v, w = _salida_firmware(ht[i], hv[i], hw[i], hn[i], t - d[i, wh], t_muerto[i])
                if dwx[i] > 0.0:                    # el giro llega con un retardo adicional (fase 1b)
                    _, w = _salida_firmware(ht[i], hv[i], hw[i], hn[i], t - d[i, wh] - dwx[i], t_muerto[i])
                if dir_sgn[i] != 0 and w * dir_sgn[i] > 0.0:
                    w = w * dir_f[i]
                # [v15] zona muerta en el espacio del cuerpo (medida 0.03–0.05 m/s) y ganancia de giro por robot (medida 0.47–1.06)
                if abs(v) < vdz[i]:
                    v = 0.0
                    if abs(w) < wdz[i]:
                        w = 0.0
                w = w * kw[i]
                if wh == 0:
                    c = (v - w * PR.B / 2.0) / PR.R_W
                else:
                    c = (v + w * PR.B / 2.0) / PR.R_W
                du = c - us[i, wh]
                if du > slope:
                    du = slope
                elif du < -slope:
                    du = -slope
                us[i, wh] += du
                u = us[i, wh]
                if abs(u) < dz[i]:
                    u = 0.0
                u *= g[i, wh]
                x0, x1 = wst[i, wh, 0], wst[i, wh, 1]
                wst[i, wh, 0] = Ad[i, wh, 0, 0] * x0 + Ad[i, wh, 0, 1] * x1 + Bd[i, wh, 0] * u
                wst[i, wh, 1] = Ad[i, wh, 1, 0] * x0 + Ad[i, wh, 1, 1] * x1 + Bd[i, wh, 1] * u
            # cinemática con la velocidad media de rueda del paso (trapecio): arco exacto
            wl, wr = wst[i, 0, 0], wst[i, 1, 0]
            vv = PR.R_W * (wr + wl) / 2.0
            ww = PR.R_W * (wr - wl) / PR.B
            th = q[i, 2]
            dth = ww * dt
            if abs(dth) < 1e-9:
                dx = vv * dt * math.cos(th)
                dy = vv * dt * math.sin(th)
            else:
                rr = vv / ww
                dx = rr * (math.sin(th + dth) - math.sin(th))
                dy = -rr * (math.cos(th + dth) - math.cos(th))
            q[i, 0] += dx
            q[i, 1] += dy
            q[i, 2] = th + dth
            # odometría
            ds = vv * dt
            sc = s_pos[i] if dth > 0.0 else s_neg[i]
            dtho = sc * dth + kappa[i] * ds
            dso = s_d[i] * ds
            tho = odo[i, 2]
            odo[i, 0] += dso * math.cos(tho + dtho / 2.0)
            odo[i, 1] += dso * math.sin(tho + dtho / 2.0)
            odo[i, 2] = tho + dtho
            kk = (k0 + s + 1) % H_HIST
            hist_q[i, kk, 0] = q[i, 0]
            hist_q[i, kk, 1] = q[i, 1]
            hist_q[i, kk, 2] = q[i, 2]
            hist_q[i, kk, 3] = vv
            hist_q[i, kk, 4] = ww
            hist_o[i, kk, 0] = odo[i, 0]
            hist_o[i, kk, 1] = odo[i, 1]
            hist_o[i, kk, 2] = odo[i, 2]
            hist_o[i, kk, 3] = s_d[i] * vv
            hist_o[i, kk, 4] = (s_pos[i] if ww > 0.0 else s_neg[i]) * ww + kappa[i] * vv


class Planta:
    """N robots. Tiempo global t = k·DT_PHYS desde 0."""

    def __init__(self, robots, poses0, dt=PR.DT_PHYS):
        n = len(robots)
        self.n, self.dt, self.k = n, dt, 0
        self.robots = robots
        self.q = np.array(poses0, float).reshape(n, 3).copy()
        self.wst = np.zeros((n, 2, 2))
        self.us = np.zeros((n, 2))
        self.odo = self.q.copy()                          # la odometría arranca en la pose verdadera (su marco es arbitrario)
        self.ht = np.full((n, H_CMD), -1e9)
        self.hv = np.zeros((n, H_CMD))
        self.hw = np.zeros((n, H_CMD))
        self.hn = np.zeros(n, np.int64)
        self.t_muerto = np.full(n, np.inf)
        self.d = np.array([r.planta.d for r in robots], float)
        self.dwx = np.array([r.planta.d_w_extra for r in robots], float)
        self.Ad = np.zeros((n, 2, 2, 2))
        self.Bd = np.zeros((n, 2, 2))
        for i, r in enumerate(robots):
            for wh in range(2):
                self.Ad[i, wh], self.Bd[i, wh] = _discretiza(r.planta.zeta[wh], r.planta.wn, dt)
        self.dz = np.array([r.planta.dz for r in robots], float)
        self.g = np.array([r.planta.g for r in robots], float)
        self.dir_sgn = np.array([r.planta.dir_sgn for r in robots], np.int64)
        self.dir_f = np.array([r.planta.dir_f for r in robots], float)
        self.s_pos = np.array([r.planta.s_th_pos for r in robots], float)
        self.s_neg = np.array([r.planta.s_th_neg for r in robots], float)
        self.s_d = np.array([r.planta.s_d for r in robots], float)
        self.kappa = np.array([r.planta.kappa for r in robots], float)
        self.lat_odo = np.array([r.planta.lat_odo for r in robots], float)
        self.kw = np.array([r.planta.k_w for r in robots], float)          # [v15]
        self.vdz = np.array([r.planta.v_dz for r in robots], float)        # [v15]
        self.wdz = np.array([r.planta.w_dz for r in robots], float)        # [v15]
        self.hist_q = np.zeros((n, H_HIST, 5))
        self.hist_o = np.zeros((n, H_HIST, 5))
        self.hist_q[:, :, :3] = self.q[:, None, :]
        self.hist_o[:, :, :3] = self.odo[:, None, :]

    @property
    def t(self):
        return self.k * self.dt

    def enviar(self, i, v, w, t=None):
        """mando enviado por el controlador del robot i en t (por defecto, ahora)."""
        t = self.t if t is None else t
        j = self.hn[i] % H_CMD
        self.ht[i, j], self.hv[i, j], self.hw[i, j] = t, v, w
        self.hn[i] += 1

    def matar_relevo(self, i, t=None):
        self.t_muerto[i] = self.t if t is None else t

    def avanzar(self, nsub):
        _avanzar(nsub, self.dt, self.k, self.q, self.wst, self.us, self.odo, self.ht, self.hv, self.hw, self.hn, self.t_muerto,
                 self.d, self.dwx, self.Ad, self.Bd, self.dz, self.g, self.dir_sgn, self.dir_f, self.s_pos, self.s_neg, self.s_d,
                 self.kappa,
                 self.hist_q, self.hist_o, self.kw, self.vdz, self.wdz)
        self.k += nsub

    # -- verdad -------------------------------------------------------------------------------------------------
    def pose(self, i):
        return self.q[i].copy()

    def twist(self, i):
        wl, wr = self.wst[i, 0, 0], self.wst[i, 1, 0]
        return PR.R_W * (wr + wl) / 2.0, PR.R_W * (wr - wl) / PR.B

    def _idx(self, t):
        k = int(round(t / self.dt))
        if k > self.k or k < self.k - H_HIST + 1:
            raise ValueError('instante fuera del historial: t=%.3f, ahora %.3f' % (t, self.t))
        return k % H_HIST

    def pose_en(self, i, t):
        """pose verdadera en un instante pasado (resolución de 10 ms)."""
        return self.hist_q[i, self._idx(t), :3].copy()

    # -- medido (con la latencia de la odometría) -----------------------------------------------------------------
    def odom_en(self, i, t):
        """(x, y, θ, v, ω) de odometría en el instante t (pasado)."""
        return self.hist_o[i, self._idx(t)].copy()

    def odom_pose(self, i):
        """(sello, pose) de la última odometría disponible ahora (latencia lat_odo)."""
        ts = max(0.0, self.t - self.lat_odo[i])
        ts = round(ts / self.dt) * self.dt
        return ts, self.hist_o[i, self._idx(ts), :3].copy()

    def odom_twist(self, i):
        ts = max(0.0, self.t - self.lat_odo[i])
        ts = round(ts / self.dt) * self.dt
        o = self.hist_o[i, self._idx(ts)]
        return float(o[3]), float(o[4])
