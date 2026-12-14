#!/usr/bin/env python3
"""[findings §130, preparación física] Lanzador de la LAPTOP = despliegue_marco/lanzar_abordo_marco.py (importado, no copiado) con dos
cambios: acepta además ORCA_A / AVOCADO_A / BBPSO_A y cada robot corre post148/abordo_b12.sh (que también corre V15a y los demás igual).
Uso (desde theory_sim): .venv-rl/bin/python despliegue_marco/post148/lanzar_b12.py --tag X --planificador BBPSO_A --marco MN --plan ...
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from despliegue_marco import lanzar_abordo_marco as L  # noqa: E402
from despliegue_marco.post148 import abordo_b12 as AB  # noqa: E402

L.PLANIFICADORES = tuple(L.PLANIFICADORES) + tuple(AB.BRAZOS)
L.ABORDO_MARCO = '~/v14a/theory_sim/despliegue_marco/post148/abordo_b12.sh'

if __name__ == '__main__':
    sys.exit(L.main())
