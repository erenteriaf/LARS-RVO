#!/usr/bin/env bash
# Controlador V14 de UN robot (laptop, theory_sim/.venv-rl). El relevo de ese robot (./relevo.sh) y ot_difusor.py deben estar corriendo.
#   ./controlador.sh robot1 47811 --modo nominal --v_max 0.20 --meta 1.2,0.0 --desfase-reloj 0.028 --solo-observar
#   ./controlador.sh robot1 47811 --modo nominal --v_max 0.20 --meta 1.2,0.0 --desfase-reloj 0.028
#   ./controlador.sh robot1 47811 --modo alfa --sigma 0.5 --v_max 0.20 --meta 1.2,0.0 --desfase-reloj 0.028
# --v_max (y --wmax 1.2) iguales a los del relevo. ALTO: Enter aquí, Ctrl-C, `touch ALTO` en este directorio o ./alto.sh.
# Registro: registros/<robot>_<modo>_<fecha>.jsonl (o --registro).
set -euo pipefail
cd "$(dirname "$0")"
ROBOT=${1:?robot}; PUERTO=${2:?puerto}; shift 2
mkdir -p registros
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 exec ../.venv-rl/bin/python controlador_v14.py --robot "$ROBOT" --puerto "$PUERTO" "$@"
