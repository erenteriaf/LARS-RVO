"""[v15, S2R-3 / IMP-8] Capas de DESPLIEGUE dentro del lazo de entrenamiento: el mismo código corre en la simulación (entorno.py) y a
bordo (núcleo de V15). Portado literalmente de despliegue_v14/nucleo_v14.py (configuración final de la arena del 19/20-nov:
`lanzar_abordo.py` por omisión), salvo lo marcado [v15].

Orden por tick (como nucleo_v14.paso, pasos 4 y 8–10):
  llegada(t, bel, meta, v_med, per)      llegada por pose CREÍDA (d <= ARRIVE y |v| < V_QUIETO) + C3 «meta ocupada»
  salida(t, ut, per, v_med, dg, b, vm)   pendiente -> Q -> C2 (antes del escudo) -> E13 -> giro mínimo -> C1 -> C2 (después) -> C5
                                         (desbloqueo / escape) -> parar en llegada; devuelve el mando a enviar y la información
                                         (incluye u_pre_c2: el ω de DECISIÓN, nominal + política tras pendiente y Q, antes de C2 y del
                                         escudo, para la métrica de titubeo RF5, MET-1 D3)
  enviado(t, ve, we)                     registra el giro enviado (estado de C2)
  desconocidos(per, bel, fuera)          retornos de estructura fuera del mapa -> pistas quietas (robot completo)
Valores (los de la arena): v_min 0.05 (C1); t_inv_final 3 s con d_encuentro 1.6 m (C2); meta ocupada 0.35 m, robot a < 0.7 m, 2 s
quieto (C3); desbloqueo 2 s (C5); parar en llegada. C4 (rodeo con submetas) NO se porta: se quita del despliegue de V15.
[v15, S2R-2] el giro en el sitio de C5 / escape se anula si la huella propia girada choca con el disco R_ROBOT de una pista.
"""
import math

import numpy as np

from v15 import escudo as ES
from v15 import huella as HU
from v15 import params as PR

V_QUIETO = 0.02
V_MIN = 0.05
T_INV_FINAL = 3.0
D_ENCUENTRO = 1.6
META_OCUPADA = 0.35
D_META_PROX = 0.7
T_SIN_AVANZAR = 2.0
DESBLOQUEO = 2.0
D_FUERA_MAPA = 0.20
W_DESBLOQUEO = 0.8


def _giro_choca(per, we, horizonte=0.5):
    """[v15, S2R-2] ¿la huella propia, girando en el sitio con we durante `horizonte` s, entra en el disco R_ROBOT + C0 de una pista?"""
    if we == 0.0:
        return False
    for p in per['pistas']:
        d = math.hypot(p['x'], p['y'])
        if d > HU.RADIO_MAX + PR.R_ROBOT + PR.C0:
            continue
        for f in (0.0, 0.5, 1.0):
            th = we * horizonte * f
            c, s = math.cos(th), math.sin(th)
            V = np.column_stack([c * HU.POLI[:, 0] - s * HU.POLI[:, 1], s * HU.POLI[:, 0] + c * HU.POLI[:, 1]])
            n = len(V)
            dm = min(HU._d_punto_seg(p['x'], p['y'], V[k, 0], V[k, 1], V[(k + 1) % n, 0], V[(k + 1) % n, 1]) for k in range(n))
            dentro = all((V[(k + 1) % n, 0] - V[k, 0]) * (p['y'] - V[k, 1]) - (V[(k + 1) % n, 1] - V[k, 1]) * (p['x'] - V[k, 0]) >= 0
                         for k in range(n))
            if dentro or dm < PR.R_ROBOT + PR.C0:
                return True
    return False


class Capas:
    def __init__(self, eps_movil=None, activas=True):
        """activas=False: sólo pendiente, Q, escudo y giro mínimo (pila de V14 en simulación; brazos de referencia)."""
        self.activas = bool(activas)
        self.eps_movil = ES.EPS_MOVIL if eps_movil is None else eps_movil
        self.llego = False
        self.motivo_llegada = None
        self.t_quieto = None
        self.t_bloq = None
        self.girando = False
        self.escape = None
        self.w_sgn_f, self.t_w_f = 0, -math.inf
        self.n = {'v_min_sube': 0, 'v_min_cero': 0, 'inv_final': 0, 'llegada_proximidad': 0, 'desbloqueo': 0, 'escape': 0,
                  'giro_anulado': 0, 'parar_en_llegada': 0}

    # -- llegada --------------------------------------------------------------------------------------------------
    def llegada(self, t, bel, meta, v_med, per):
        if self.llego or bel is None:
            return self.llego
        dg0 = math.hypot(meta[0] - bel[0], meta[1] - bel[1])
        if dg0 <= PR.ARRIVE and abs(v_med) < V_QUIETO:
            self.llego, self.motivo_llegada = True, 'LLEGO'
            return True
        if not self.activas:
            return False
        # C3: meta ocupada
        if abs(v_med) < V_QUIETO:
            self.t_quieto = t if self.t_quieto is None else self.t_quieto
        else:
            self.t_quieto = None
        if self.t_quieto is not None and t - self.t_quieto >= T_SIN_AVANZAR and dg0 < D_META_PROX:
            c, s_ = math.cos(bel[2]), math.sin(bel[2])
            for p in per['pistas']:
                if math.hypot(bel[0] + c * p['x'] - s_ * p['y'] - meta[0], bel[1] + s_ * p['x'] + c * p['y'] - meta[1]) < META_OCUPADA:
                    self.llego, self.motivo_llegada = True, 'LLEGO_PROXIMIDAD'
                    self.n['llegada_proximidad'] += 1
                    break
        return self.llego

    # -- desconocidos -------------------------------------------------------------------------------------------------
    @staticmethod
    def desconocidos(per, bel, fuera):
        """fuera(W) -> máscara booleana de los puntos W (marco del mundo, pose creída) que NO están en el mapa (a > D_FUERA_MAPA).
        A bordo: KD del mapa; en simulación: distancia a los segmentos de la escena. Mismo agrupamiento que nucleo_v14."""
        E = np.asarray(per.get('estructura', np.zeros((0, 2))), float).reshape(-1, 2)
        if not len(E) or bel is None:
            return per, 0
        c, s = math.cos(bel[2]), math.sin(bel[2])
        W = np.column_stack([bel[0] + c * E[:, 0] - s * E[:, 1], bel[1] + s * E[:, 0] + c * E[:, 1]])
        U = E[np.asarray(fuera(W), bool) & (np.hypot(E[:, 0], E[:, 1]) < 2.5)]
        for p in per['pistas']:
            if len(U):
                U = U[np.hypot(U[:, 0] - p['x'], U[:, 1] - p['y']) > 0.35]
        if not len(U):
            return per, 0
        k = np.floor(U / 0.30).astype(np.int64)
        _, inv = np.unique(k, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        extra = []
        for g in range(inv.max() + 1):
            G = U[inv == g]
            if len(G) < 2:
                continue
            extra.append(dict(id=-(g + 1), x=float(G[:, 0].mean()), y=float(G[:, 1].mean()), vx=0.0, vy=0.0, vxs=0.0, vys=0.0, edad=5.0,
                              frac=1.0, movil=False, conf=True, _src='desconocido', dt_ext=0.0, t_med=0.0))
        if not extra:
            return per, 0
        per = dict(per)
        per['pistas'] = sorted(list(per['pistas']) + extra, key=lambda p: math.hypot(p['x'], p['y']))
        return per, len(extra)

    # -- salida -------------------------------------------------------------------------------------------------------
    def salida(self, t, ut, u_env, per, v_med, dg, b, vm):
        """ut: mando propuesto (nominal + política, ya recortado a límites). u_env: último mando ENVIADO. Devuelve (ve, we, info)."""
        info = {}
        v0, w0 = u_env
        v = v0 + min(PR.PEND_V * PR.DC, max(-PR.PEND_V * PR.DC, ut[0] - v0))
        w = w0 + min(PR.PEND_W * PR.DC, max(-PR.PEND_W * PR.DC, ut[1] - w0))
        v, w = cuantizar(v, w)
        info['u_pre_c2'] = (v, w)
        encuentro = any(math.hypot(p['x'], p['y']) < D_ENCUENTRO for p in per['pistas'])
        info['encuentro'] = encuentro
        a = self.activas
        if (a and encuentro and abs(w) >= PR.Q_W1 and self.w_sgn_f != 0 and math.copysign(1.0, w) != self.w_sgn_f
                and t - self.t_w_f < T_INV_FINAL):
            w = 0.0
            self.n['inv_final'] += 1
        u_q = (v, w)
        info['u_q'] = u_q
        ve, we, ie = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], v_med, (v, w), vm, self.eps_movil)
        info['escudo'] = ie
        if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
            we = math.copysign(PR.Q_W1, we)
        if a and 0.0 < ve < V_MIN:
            vc, wc, ic = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], v_med, (V_MIN, we), vm, self.eps_movil)
            if not ic['intervino']:
                ve = V_MIN
                self.n['v_min_sube'] += 1
            else:
                ve = 0.0
                self.n['v_min_cero'] += 1
            if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
                we = math.copysign(PR.Q_W1, we)
        if (a and encuentro and ve == 0.0 and abs(we) >= PR.Q_W1 and self.w_sgn_f != 0
                and math.copysign(1.0, we) != self.w_sgn_f and t - self.t_w_f < T_INV_FINAL):
            we = 0.0
            self.n['inv_final'] += 1
        if a and not self.llego and math.isfinite(b):
            ve, we = self._c5(t, per, v_med, b, vm, ve, we, ie, info)
        if a and not self.llego and dg <= PR.ARRIVE:
            ve, we = 0.0, 0.0                      # parar en llegada
            self.n['parar_en_llegada'] += 1
        return ve, we, info

    def _c5(self, t, per, v_med, b, vm, ve, we, ie, info):
        cortado = (ie is not None and ie.get('intervino') and ve == 0.0)
        if abs(v_med) < V_QUIETO and (cortado or self.girando or self.escape is not None):
            self.t_bloq = t if self.t_bloq is None else self.t_bloq
        elif self.escape is None:
            self.t_bloq = None
        cand = [(math.hypot(p['x'], p['y']), math.atan2(p['y'], p['x'])) for p in per['pistas']]
        E = np.asarray(per.get('estructura', np.zeros((0, 2))), float).reshape(-1, 2)
        if len(E):
            dE = np.hypot(E[:, 0], E[:, 1])
            kE = int(np.argmin(dE))
            cand.append((float(dE[kE]), math.atan2(E[kE, 1], E[kE, 0])))
        obst = min(cand) if cand else None
        obst = obst if (obst is not None and obst[0] < 0.7) else None
        giro = None
        if self.escape is not None:
            if self.escape[0] == 'girar':
                if obst is None or abs(obst[1]) >= math.radians(100.0) or t - self.escape[1] > 4.0:
                    self.escape = ('avanzar', t)
                else:
                    giro = W_DESBLOQUEO * self.escape[2]
            if self.escape is not None and self.escape[0] == 'avanzar':
                va, wa, ia = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], v_med, (0.10, 0.0), vm, self.eps_movil)
                if t - self.escape[1] > 2.0 or va <= 0.0:
                    self.escape, self.t_bloq = None, None
                else:
                    ve, we = va, wa
            info['escape'] = None if self.escape is None else self.escape[0]
        elif self.girando and abs(b) < math.radians(30.0):
            self.girando = False
            self.t_bloq = None
        elif self.t_bloq is not None and t - self.t_bloq >= DESBLOQUEO:
            if abs(b) > math.radians(60.0):
                if not self.girando:
                    self.n['desbloqueo'] += 1
                self.girando = True
            elif obst is not None and abs(obst[1]) < math.radians(90.0):
                self.escape = ('girar', t, -1.0 if obst[1] > 0 else 1.0)
                self.n['escape'] += 1
                self.girando = False
                giro = W_DESBLOQUEO * self.escape[2]
                info['escape'] = 'girar'
        if self.girando and self.escape is None:
            giro = math.copysign(W_DESBLOQUEO, b)
            info['desbloqueo'] = True
        if giro is not None:
            if _giro_choca(per, giro):            # [v15, S2R-2]
                self.n['giro_anulado'] += 1
                ve, we = 0.0, 0.0
            else:
                ve, we = 0.0, giro
        return ve, we

    def enviado(self, t, ve, we):
        if abs(we) >= PR.Q_W1:
            self.w_sgn_f, self.t_w_f = int(math.copysign(1.0, we)), t


def cuantizar(v, w):
    """Q: zona muerta del mando [esp §1] (idéntica a entorno.cuantizar)."""
    if 0.0 < v < PR.Q_V0:
        v = 0.0
    elif PR.Q_V0 <= v < PR.Q_V1:
        v = PR.Q_V1
    if v == 0.0:
        aw = abs(w)
        if aw < PR.Q_W0:
            w = 0.0
        elif aw < PR.Q_W1:
            w = math.copysign(PR.Q_W1, w)
    return v, w
