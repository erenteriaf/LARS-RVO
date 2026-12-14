#!/usr/bin/env bash
# ALTO de emergencia V14 (lógica de v12d + respaldo): 1) crea el archivo ALTO (cada controlador lo mira en cada tick, <= 0.1 s);
# 2) ALTO prioritario a cada relevo por su puerto de ALTO y espera de su confirmación (cero publicado, enclavado);
# 3) SIGINT y, como respaldo, SIGTERM a controladores y pruebas (los lanzados en segundo plano por lanzar_par_ot.sh ignoraban SIGINT
#    hasta la revisión del 2026-11-15; ahora lo instalan explícitamente, y SIGTERM siempre estuvo).
# NO detiene los contenedores: un relevo en ALTO sigue publicando ceros. Ciérralos después con Ctrl-C en su terminal.
#   ./alto.sh                 # puertos 47811 47812
#   ./alto.sh 47811 47812 47813
cd "$(dirname "$0")"
touch ALTO
../.venv-rl/bin/python alto.py "$@"
rc=$?
pkill -INT -f "controlador_v14[.]py|prueba_frenado[.]py" || true
sleep 0.5
pkill -TERM -f "controlador_v14[.]py|prueba_frenado[.]py" || true
if [ $rc -ne 0 ]; then echo "ATENCIÓN: algún relevo no confirmó el ALTO" >&2; fi
echo "recuerda: rm ALTO antes de volver a lanzar"
exit $rc
