"""Núcleos holónomos de los comparadores (sin E/S, sin dependencia de la plataforma)."""
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Vecino:
    """otro agente u objeto rastreado. p, v en el MISMO marco que la situación. reciproco=True: se supone que el otro también evita
    (RVO/ORCA recíprocos); False: obstáculo pasivo que mantiene su velocidad (VO)."""
    p: np.ndarray
    v: np.ndarray
    r: float
    id: int = -1
    reciproco: bool = True
    fresco: bool = True          # recibió medición nueva desde el paso anterior (evidencia de AVOCADO)
    fue_movil: bool = False      # [2026-11-23] la pista con este id fue móvil alguna vez (D5″ de BB-PSO: robots detenidos siguen en O)


@dataclass
class Situacion:
    """todo lo que un método ve en un paso. Marco cualquiera (en el robot: marco del robot, x adelante)."""
    p: np.ndarray                # posición propia
    v: np.ndarray                # velocidad holónoma actual (la que el agente sigue)
    r: float                     # radio propio
    v_pref: np.ndarray           # velocidad preferida (rapidez preferida hacia la meta; 0 cerca de ella)
    meta: np.ndarray             # posición de la meta
    v_max: float
    a_max: float                 # aceleración máxima (inf = sin límite)
    dt: float                    # periodo de decisión
    vecinos: list = field(default_factory=list)
    obst: np.ndarray = None      # (n, 2) puntos de estructura estática (paredes), o None
    r_obst: float = 0.0          # radio de cada punto de estructura (0 = punto)
    prioridad: float = 0.5       # P_i ∈ [0, 1] (sólo la usa bbpso)
    t: float = 0.0
    k: int = 0                   # número de paso (semilla del muestreo de bbpso)
    id_propio: int = 0
    poligono: tuple = None       # (xlo, xhi, yh, rumbo): v_H admisible en el rectángulo P_AHV del robot (envoltura NH-ORCA), o None
