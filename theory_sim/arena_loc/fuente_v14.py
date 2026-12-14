"""Pose en el marco de las paredes. Entradas exclusivas: LaserScan, TF y odometría."""
import math

import numpy as np

from .geometria import Arena, wrap
from .localizador import LocalizadorArena


class FuenteArena:
    def __init__(self, inicio, dimensiones, invertidos):
        self.inicio = inicio
        self.loc = LocalizadorArena(Arena(*dimensiones))
        self.invertidos = invertidos
        self.ultima_correccion = -math.inf

    def barrido(self, d, poses, tf):
        """Desrota con la misma odometría por rayo que recibe el controlador."""
        od = poses[-1 if self.invertidos else 0]
        r = np.asarray(d['ranges'], dtype=float)
        ok = np.isfinite(r) & (r >= .30) & (r <= 8.)
        ang = d['a0'] + np.flatnonzero(ok)*d['da'] + tf[2]
        px, py = tf[0]+r[ok]*np.cos(ang), tf[1]+r[ok]*np.sin(ang)
        ray = poses[ok]
        c, s = np.cos(ray[:, 2]), np.sin(ray[:, 2])
        dx = ray[:, 0]-od[0]+c*px-s*py
        dy = ray[:, 1]-od[1]+s*px+c*py
        c, s = math.cos(od[2]), math.sin(od[2])
        pts = np.column_stack((c*dx+s*dy, -s*dx+c*dy))
        if self.loc.listo:
            info = self.loc.barrido(pts, od)
        else:
            info = self.loc.iniciar_global(pts, od, posicion_pista=self.inicio)
        if info['ok']:
            self.ultima_correccion = d['t_acq']
        return info

    def pose(self, ahora, odom):
        if not self.loc.confiable() or not 0 <= ahora-self.ultima_correccion <= .5:
            return None
        if not 0 <= ahora-odom[0] <= .30:
            return None
        p = self.loc.pose(odom[1])
        return (odom[0], tuple(map(float, p))) if np.isfinite(p).all() else None
