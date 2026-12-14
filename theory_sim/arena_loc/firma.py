"""arena_loc: firma del interior de la arena (cubos, obstáculos fijos) para desempatar la simetría del rectángulo SIN pista.

Un mapa de ocupación grueso de los puntos que NO son pared, en el marco de la arena. Una hipótesis simétrica es buena si sus puntos
interiores caen sobre celdas ocupadas del mapa. Sólo sirve si el interior no es simétrico (cubos colocados sin simetría de 90°).
"""
import numpy as np
from scipy.ndimage import maximum_filter

from .geometria import aplicar


class Firma:
    def __init__(self, arena, res=0.05, banda_pared=0.15):
        self.arena, self.res, self.banda = arena, res, banda_pared
        self.nx, self.ny = int(arena.W / res) + 1, int(arena.H / res) + 1
        self.cuenta = np.zeros((self.nx, self.ny))
        self.n_barridos = 0
        self._campo = None

    def _interiores(self, world):
        a = self.arena
        return world[(np.abs(world[:, 0]) < a.W / 2 - self.banda) & (np.abs(world[:, 1]) < a.H / 2 - self.banda)]

    def _celdas(self, w):
        return (((w[:, 0] + self.arena.W / 2) / self.res).astype(int).clip(0, self.nx - 1),
                ((w[:, 1] + self.arena.H / 2) / self.res).astype(int).clip(0, self.ny - 1))

    def agregar(self, pose, pts):
        w = self._interiores(aplicar(pose, pts))
        if len(w):
            i, j = self._celdas(w)
            m = np.zeros_like(self.cuenta)
            m[i, j] = 1
            self.cuenta += m
        self.n_barridos += 1
        self._campo = None

    def campo(self, frac_min=0.08):
        """celdas ocupadas de forma persistente (los robots que se mueven no quedan), dilatadas una celda."""
        if self._campo is None:
            occ = self.cuenta >= max(3, frac_min * self.n_barridos)
            self._campo = maximum_filter(occ.astype(float), size=3)
        return self._campo

    def puntuar(self, pose, pts):
        """(fracción de puntos interiores sobre celdas ocupadas, nº de puntos interiores)."""
        w = self._interiores(aplicar(pose, pts))
        if len(w) < 5:
            return 0.0, len(w)
        i, j = self._celdas(w)
        return float(self.campo()[i, j].mean()), len(w)

    def elegir(self, hipotesis, pts, ventaja=0.15, n_min=12):
        """(índice de la mejor hipótesis o None si no hay ventaja clara, puntuaciones)."""
        sc = [self.puntuar(h, pts) for h in hipotesis]
        v = np.array([s[0] for s in sc])
        o = np.argsort(-v)
        if sc[o[0]][1] < n_min or (len(v) > 1 and v[o[0]] - v[o[1]] < ventaja):
            return None, sc
        return int(o[0]), sc

    def guardar(self, path):
        np.savez(path, cuenta=self.cuenta, n=self.n_barridos, W=self.arena.W, H=self.arena.H, res=self.res, banda=self.banda)

    @classmethod
    def cargar(cls, path):
        from .geometria import Arena
        d = np.load(path)
        f = cls(Arena(float(d['W']), float(d['H'])), float(d['res']), float(d['banda']))
        f.cuenta, f.n_barridos = d['cuenta'], int(d['n'])
        return f
