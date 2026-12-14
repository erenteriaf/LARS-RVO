#!/usr/bin/env bash
# [findings §130, preparación física] abordo_b12.sh — corre EN EL ROBOT. Igual que despliegue_marco/abordo_marco.sh «control», pero el
# controlador es despliegue_marco.post148.abordo_b12 (registra ORCA_A / AVOCADO_A / BBPSO_A en el núcleo congelado; los demás brazos,
# V15a incluido, corren igual que por controlador_marco).
#   abordo_b12.sh control ROBOT PUERTO ETIQUETA --planificador P --marco M [args de controlador_v15.py]
# Para precompilar numba usa abordo_marco.sh precalentar V15a ORCA BBPSO: los X_A usan las mismas funciones compiladas que su literal.
set -euo pipefail
BASE=$HOME/v14a
C=v14a
ALTO_F=$BASE/registros/ALTO
cmd=${1:?subcomando}; shift
case "$cmd" in
  control)
    R=${1:?robot}; P=${2:?puerto}; T=${3:?etiqueta}; shift 3
    rm -f "$ALTO_F"
    : > "$BASE/registros/$T.out"
    docker exec -d "$C" bash -c 'cd /ts && exec /opt/v14/bin/python -m despliegue_marco.post148.abordo_b12 --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl "${@:3}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  *) echo "subcomando desconocido: $cmd (sólo control; precalentar/parar con abordo_marco.sh)" >&2; exit 2;;
esac
