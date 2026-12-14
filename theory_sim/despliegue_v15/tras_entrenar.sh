#!/usr/bin/env bash
# [v15] Vigilante desacoplado de lo que sigue al entrenamiento (desde theory_sim: setsid nohup bash despliegue_v15/tras_entrenar.sh &).
# 1) cuando el orquestador selecciona α: manifiesto de políticas + paridad simulación↔núcleo con las políticas REALES (ligero)
# 2) cuando selecciona M: lo mismo para M
# 3) cuando el orquestador terminó (sin procesos v15.orquestador): confirmatorio α y M (bancos 143 y 144 M)
# Registro: rl/results/v15/tras_entrenar.log. Idempotente: salta lo hecho (marcas en rl/results/v15/tras_*.ok).
set -uo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=.
L=rl/results/v15/tras_entrenar.log
sel() { .venv-rl/bin/python -c "import json,sys; e=json.load(open('rl/results/v15/estado.json')); sys.exit(0 if 'seleccionar_$1' in e['hechos'] else 1)" 2>/dev/null; }
for M in alfa mov; do
  until sel $M; do
    if ! pgrep -f "v15.orquestador" >/dev/null; then echo "$(date) orquestador terminado sin seleccionar $M" >> $L; break; fi
    sleep 60
  done
  if sel $M && [ ! -f rl/results/v15/tras_paridad_$M.ok ]; then
    echo "$(date) $M seleccionado: $(.venv-rl/bin/python -c "import json; print(json.load(open('rl/results/v15/estado.json'))['seleccion'])")" >> $L
    .venv-rl/bin/python despliegue_v15/manifiesto_v15.py >> $L 2>&1
    if .venv-rl/bin/python despliegue_v15/prueba_paridad_v15.py --n 3 --seleccionadas $M >> $L 2>&1; then touch rl/results/v15/tras_paridad_$M.ok; fi
  fi
done
while pgrep -f "v15.orquestador" >/dev/null; do sleep 60; done
for M in alfa mov; do
  # si ya hay un confirmatorio de M corriendo aparte (p. ej. α lanzado en paralelo al entrenamiento de M), esperar a que acabe
  while pgrep -f "v15c.confirmatorio --modelo $M" >/dev/null; do sleep 60; done
  if sel $M && [ ! -f rl/results/v15/tras_confirmatorio_$M.ok ]; then
    echo "$(date) confirmatorio $M" >> $L
    .venv-rl/bin/python -m v15c.confirmatorio --modelo $M >> $L 2>&1 && touch rl/results/v15/tras_confirmatorio_$M.ok
  fi
done
echo "$(date) tras_entrenar terminado" >> $L
