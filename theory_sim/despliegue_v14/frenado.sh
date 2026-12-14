#!/usr/bin/env bash
# PF-1: mandos de prueba abiertos de UN robot (el relevo debe estar corriendo con el mismo --vmax).
#   ./frenado.sh robot1 47811 --tipo recta --v 0.20 --vmax 0.20 --desfase-reloj 0.028
#   ./frenado.sh robot1 47811 --tipo giro --w 1.2 --vmax 0.20 --t-mando 1.5 --desfase-reloj 0.028
#   ./frenado.sh robot3 47813 --tipo recta --v 0.10 --vmax 0.30 --sin-ot          # robot 3 en casa, frente a una pared
set -euo pipefail
cd "$(dirname "$0")"
ROBOT=${1:?robot}; PUERTO=${2:?puerto}; shift 2
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 exec ../.venv-rl/bin/python prueba_frenado.py --robot "$ROBOT" --puerto "$PUERTO" "$@"
