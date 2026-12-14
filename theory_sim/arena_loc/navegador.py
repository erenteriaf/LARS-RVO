"""arena_loc: ir a una coordenada global corrigiendo el rumbo (robot diferencial). No evita otros robots: es la capa «pose + ir a
punto»; la evasión (V14) va encima o en su lugar.

  nav = Navegador(arena, v_max=0.20, w_max=1.2)
  nav.fijar_meta((x, y))                     # opcional: rumbo final
  v, w, estado = nav.mando(pose_global, confiable=True)
Estados: GIRAR (alinea en el sitio), AVANZAR (avanza corrigiendo el rumbo), AJUSTAR (rumbo final), LLEGO, ESPERA (pose no confiable).
"""
import math
from dataclasses import dataclass

import numpy as np

from .geometria import wrap


@dataclass
class CfgNavegador:
    v_max: float = 0.20
    w_max: float = 1.2
    tol: float = 0.04             # m; radio de llegada
    tol_salida: float = 0.08      # m; histéresis: tras llegar sólo se reanuda si se aleja más que esto
    tol_rumbo: float = math.radians(4.0)
    k_v: float = 0.8              # 1/s; v = k_v · distancia (frena al acercarse)
    v_min: float = 0.03           # m/s; por debajo el robot real no se mueve
    k_w: float = 0.8              # 1/s; ganancia de rumbo (V14: T_NH 1.4 s; más rígido titubea con el retardo del lazo)
    w_min: float = 0.15           # rad/s; giro mínimo en el sitio
    ang_girar: float = math.radians(35.0)   # entra a GIRAR
    ang_avanzar: float = math.radians(12.0)  # sale de GIRAR
    d_reversa: float = 0.15       # m; a menos de esto, si la meta queda atrás, retrocede en vez de girar 180°
    margen_pared: float = 0.30    # m; la meta se recorta a esta distancia de las paredes (radio del robot 0.23 + holgura)


class Navegador:
    def __init__(self, arena=None, cfg=None, **kw):
        self.arena = arena
        self.cfg = cfg or CfgNavegador(**kw)
        self.meta = None
        self.rumbo_final = None
        self.estado = 'ESPERA'
        self.meta_recortada = False

    def fijar_meta(self, xy, rumbo_final=None):
        p = np.array(xy, float)
        self.meta_recortada = False
        if self.arena is not None:
            q = self.arena.recortar(p, self.cfg.margen_pared)
            self.meta_recortada = bool(np.hypot(*(q - p)) > 1e-9)
            p = q
        self.meta, self.rumbo_final = p, rumbo_final
        self.estado = 'GIRAR'
        return p

    def distancia(self, pose):
        return float(math.hypot(self.meta[0] - pose[0], self.meta[1] - pose[1]))

    def mando(self, pose, confiable=True):
        c = self.cfg
        if self.meta is None or not confiable:
            if self.meta is not None and self.estado != 'LLEGO':
                self.estado = 'ESPERA'
            return 0.0, 0.0, self.estado
        dx, dy = self.meta[0] - pose[0], self.meta[1] - pose[1]
        d = math.hypot(dx, dy)
        if self.estado in ('LLEGO', 'AJUSTAR') and d <= c.tol_salida or d <= c.tol:
            if self.rumbo_final is not None:
                e = float(wrap(self.rumbo_final - pose[2]))
                if abs(e) > c.tol_rumbo:
                    self.estado = 'AJUSTAR'
                    return 0.0, self._w(e, en_sitio=True), self.estado
            self.estado = 'LLEGO'
            return 0.0, 0.0, self.estado
        e = float(wrap(math.atan2(dy, dx) - pose[2]))
        sentido = 1.0
        if d < c.d_reversa and abs(e) > math.pi / 2:        # meta justo detrás: retroceder
            e, sentido = float(wrap(e - math.pi)), -1.0
        if self.estado in ('ESPERA', 'LLEGO', 'AJUSTAR'):
            self.estado = 'GIRAR'
        if self.estado == 'AVANZAR' and abs(e) > c.ang_girar:
            self.estado = 'GIRAR'
        elif self.estado == 'GIRAR' and abs(e) < c.ang_avanzar:
            self.estado = 'AVANZAR'
        if self.estado == 'GIRAR':
            return 0.0, self._w(e, en_sitio=True), self.estado
        v = min(c.v_max, max(c.v_min, c.k_v * d)) * max(0.0, math.cos(e)) ** 2
        return sentido * v, self._w(e, en_sitio=False), self.estado

    def _w(self, e, en_sitio):
        c = self.cfg
        w = float(np.clip(c.k_w * e, -c.w_max, c.w_max))
        if en_sitio and abs(w) < c.w_min:
            w = math.copysign(c.w_min, e)
        return w
