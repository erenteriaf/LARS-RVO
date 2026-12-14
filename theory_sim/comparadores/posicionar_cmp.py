#!/usr/bin/env python3
"""[2026-11-27, findings §AAAAAA-127] Lleva los robots a sus esquinas de salida (rumbo al centro) antes de una corrida de comparadores.

Reutiliza SIN MODIFICARLO el procedimiento de despliegue_v15/serie_correr.py (traslado con el lanzador V15 a > 0.35 m + ajuste fino con
arena_loc.ir_a a bordo + chequeo con OptiTrack). Sólo cambia las metas (esquinas de salida del plan de comparadores) y la tolerancia
(la del protocolo: ≤ 0.10 m, ± 20°). Requiere `export SWAN_SESION=...`.
"""
import math
import os

from comparadores import corrida as C

os.environ.setdefault('SWAN_SERIE', 'b' if C.ROBOTS == (1, 2, 3, 4) else 'a')
from despliegue_v15 import serie_correr as SC  # noqa: E402

SC.ROBOTS = C.ROBOTS
SC.TOL_D, SC.TOL_TH = C.TOL_POS, C.TOL_RUMBO


def posicionar(salidas, rondas=3):
    obj = {r: (sx, sy, math.degrees(math.atan2(-sy, -sx))) for r, (sx, sy) in salidas.items() if r in C.ROBOTS}
    SC.objetivos = lambda esc: obj
    return SC.posicionar('cmp', rondas=rondas)


if __name__ == '__main__':
    import sys
    sys.exit(0 if posicionar(C.salidas(sys.argv[1] if len(sys.argv) > 1 else 'ida')) else 1)
