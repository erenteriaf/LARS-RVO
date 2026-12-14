"""arena_loc: el robot MIDE la arena en vez de suponerla (la de 2026-11-11 era «4 × 4» nominal y mide ≈ 3.94 × 3.98 por dentro).

  1. estimar_dimensiones (detector.py): primera estimación sin conocer nada, con los picos más externos de varios barridos.
  2. refinar_dimensiones: con el localizador ya enganchado, usa los barridos que ven a la vez las dos paredes opuestas de un eje; ahí
     el ajuste reparte el error a partes iguales y la suma de los residuos medios de ambas paredes es (lado real − lado supuesto).
"""
import numpy as np

from .ajuste import CfgAjuste, ajustar
from .geometria import Arena


def refinar_dimensiones(muestras, arena, iteraciones=3, n_min_pared=8, compuerta=0.12):
    """muestras: lista de (pose_estimada, pts). Devuelve (Arena refinada, dict con nº de barridos usados por eje y correcciones)."""
    ar = Arena(arena.W, arena.H, arena.tol_cuadrada)
    cfg = CfgAjuste(compuerta=compuerta, iteraciones=3)
    info = {}
    for _ in range(iteraciones):
        dW, dH = [], []
        for pose, pts in muestras:
            f = ajustar(pts, pose, np.diag([0.05 ** 2, 0.05 ** 2, 0.03 ** 2]), ar, cfg)
            if not f['ok']:
                continue
            k, r = f['asignacion'], f['residuos']
            if f['n_pared'][0] >= n_min_pared and f['n_pared'][1] >= n_min_pared:
                dW.append(np.median(r[k == 0]) + np.median(r[k == 1]))
            if f['n_pared'][2] >= n_min_pared and f['n_pared'][3] >= n_min_pared:
                dH.append(np.median(r[k == 2]) + np.median(r[k == 3]))
        cw = float(np.median(dW)) if len(dW) >= 10 else 0.0
        ch = float(np.median(dH)) if len(dH) >= 10 else 0.0
        ar = Arena(ar.W + cw, ar.H + ch, ar.tol_cuadrada)
        info = dict(n_W=len(dW), n_H=len(dH), ultima_correccion=(cw, ch))
        if abs(cw) < 0.002 and abs(ch) < 0.002:
            break
    return ar, info
