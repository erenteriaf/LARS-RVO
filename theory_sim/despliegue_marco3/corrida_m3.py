#!/usr/bin/env python3
"""[findings §AAAAAA-133] Ayudante del operador del paquete 3 = despliegue_marco/corrida_marco.py (importado, no copiado) con el
lanzador despliegue_marco3/lanzar_m3.py. Etiquetas como en el paquete 2 (mrc_<PLANIFICADOR>_<MARCO>_<n>, precalentar mrcpre_…): los
brazos del paquete 3 se distinguen por el nombre (X_0|M0, V15a|M15) y por el evento «m3» del registro a bordo.
Uso (desde theory_sim, con export SWAN_SESION=sesion_AAAAMMDD):
  .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --brazo "ORCA_0|M0" --sentido ida [--posicionar] [--seco]
  .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --precalentar --brazo "BBPSO_0|M0"      # G4′ (20 s sin armar)
  .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --bajar TAG
"""
import subprocess
import sys
import types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from despliegue_marco import corrida_marco as CR  # noqa: E402
from despliegue_marco.post148 import abordo_b12 as AB  # noqa: E402
from despliegue_marco3 import abordo_m3 as A3  # noqa: E402

LANZADOR_MARCO = str(CR.AQUI / 'lanzar_abordo_marco.py')
LANZADOR_M3 = str(AQUI / 'lanzar_m3.py')


def _run(cmd, **kw):
    """corrida_marco sólo usa subprocess.run para el lanzador: se cambia su ruta por la de lanzar_m3.py."""
    cmd = [LANZADOR_M3 if c == LANZADOR_MARCO else c for c in cmd]
    if '--solo-observar' not in cmd:                      # §133 B3: --hasta-llegar (M1 también a 90 s en el análisis)
        cmd = cmd + ['--hasta-llegar']
    print('LANZADOR:', cmd[1], flush=True)
    return subprocess.run(cmd, **kw)


CR.PLANIFICADORES = tuple(CR.PLANIFICADORES) + tuple(AB.BRAZOS) + tuple(A3.BRAZOS_0)
CR.subprocess = types.SimpleNamespace(run=_run)

if __name__ == '__main__':
    sys.exit(CR.main())
