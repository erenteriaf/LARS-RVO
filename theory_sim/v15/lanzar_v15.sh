#!/usr/bin/env bash
# [v15] Lanzador del ENTRENAMIENTO de V15 (NO se ejecuta hasta que el usuario lo indique).
# Uso (desde theory_sim):  bash v15/lanzar_v15.sh alfa        |  bash v15/lanzar_v15.sh alfa,mov
# 1) pruebas (v15/tests) 2) congela rl/results/v15/protocol.json (sha256 de v15/*.py + perfil + cfg + semillas) si no existe
# 3) orquestador desacoplado (setsid nohup): A común -> B aprendida -> B mano -> exportar -> validar -> seleccionar, por modelo.
# Reanudar tras un corte: volver a correr ESTE MISMO comando (el orquestador salta los bloques hechos y retoma del último punto de control).
set -euo pipefail
cd "$(dirname "$0")/.."
MODELOS="${1:-alfa}"
PASOS_A_ALFA=10000000; PASOS_A_MOV=20000000; PASOS_B=10000000; N_VAL=1000
export V13B_PERFIL=v15 PYTHONPATH=.
mkdir -p rl/results/v15
if [ ! -f rl/results/v15/protocol.json ]; then
  .venv-rl/bin/python -m pytest -q v15/tests/test_v15.py
  .venv-rl/bin/python - "$MODELOS" <<PY
import sys
from v15 import protocolo as PT, conflictos as CO, orquestador as OQ
cfg = dict(modelos=sys.argv[1].split(','), pasos_A={'alfa': $PASOS_A_ALFA, 'mov': $PASOS_A_MOV}, pasos_B=$PASOS_B, n_val=$N_VAL,
           n_sem=3, lambda_c=CO.LAMBDA_C, reglas_seleccion=OQ.REGLAS_SELECCION, n_trab=16)
print(PT.congelar(cfg)['congelado_utc'])
PY
fi
for M in ${MODELOS//,/ }; do
  PA=$([ "$M" = alfa ] && echo $PASOS_A_ALFA || echo $PASOS_A_MOV)
  echo "$(date) lanzo $M (A $PA, B $PASOS_B)" >> rl/results/v15/lanzamientos.log
done
setsid nohup bash -c "for M in ${MODELOS//,/ }; do PA=\$([ \"\$M\" = alfa ] && echo $PASOS_A_ALFA || echo $PASOS_A_MOV); \
  .venv-rl/bin/python -m v15.orquestador --pasos_A \$PA --pasos_B $PASOS_B --n_val $N_VAL --modelos \$M || exit 1; done" \
  > rl/results/v15/orquestador.log 2>&1 < /dev/null &
echo "lanzado (pid $!): tail -f rl/results/v15/orquestador.log"
