#!/usr/bin/env python3
"""[findings §130, preparación física] Ayudante del operador = despliegue_marco/corrida_marco.py (importado, no copiado) con el lanzador
post148/lanzar_b12.py, de modo que TODOS los brazos de la serie (V15a|MN y BBPSO_A|MN, p. ej.) corren por la misma ruta a bordo.
Uso (desde theory_sim, con export SWAN_SESION=sesion_AAAAMMDD):
  .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --brazo "BBPSO_A|MN" --sentido ida [--posicionar] [--seco]
  .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --bajar TAG
"""
import subprocess
import sys
import types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from despliegue_marco import corrida_marco as CR  # noqa: E402
from despliegue_marco.post148 import abordo_b12 as AB  # noqa: E402

LANZADOR_MARCO = str(CR.AQUI / 'lanzar_abordo_marco.py')
LANZADOR_B12 = str(AQUI / 'lanzar_b12.py')


def _run(cmd, **kw):
    """corrida_marco sólo usa subprocess.run para el lanzador: se cambia su ruta por la de lanzar_b12.py."""
    cmd = [LANZADOR_B12 if c == LANZADOR_MARCO else c for c in cmd]
    print('LANZADOR:', cmd[1], flush=True)
    return subprocess.run(cmd, **kw)


CR.PLANIFICADORES = tuple(CR.PLANIFICADORES) + tuple(AB.BRAZOS)
CR.subprocess = types.SimpleNamespace(run=_run)

if __name__ == '__main__':
    sys.exit(CR.main())
