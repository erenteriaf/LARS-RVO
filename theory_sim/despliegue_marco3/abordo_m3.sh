#!/usr/bin/env bash
# [findings §AAAAAA-133] abordo_m3.sh — corre EN EL ROBOT. Igual que despliegue_marco/post148/abordo_b12.sh «control», pero el
# controlador es despliegue_marco3.abordo_m3 (X_A + X_0 registrados; agenda re-anclada, odometría con sello posterior, vigía de
# actuación) y espera el archivo GO común antes de armar (barrera de arranque: /reg/GO_<etiqueta sin _rN>, lo crea lanzar_m3.py).
#   abordo_m3.sh control ROBOT PUERTO ETIQUETA --planificador P --marco M [args de controlador_marco]
# Precompilar numba: despliegue_marco/abordo_marco.sh precalentar V15a ORCA AVOCADO BBPSO (los X_0 usan las mismas funciones).
set -euo pipefail
BASE=$HOME/v14a
C=v14a
ALTO_F=$BASE/registros/ALTO
cmd=${1:?subcomando}; shift
case "$cmd" in
  control)
    R=${1:?robot}; P=${2:?puerto}; T=${3:?etiqueta}; shift 3
    G=GO_${T%_r*}
    rm -f "$ALTO_F" "$BASE/registros/$G"
    : > "$BASE/registros/$T.out"
    docker exec -d "$C" bash -c 'cd /ts && exec /opt/v14/bin/python -m despliegue_marco3.abordo_m3 --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl --esperar-go /reg/"$3" "${@:4}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$G" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  go)
    G=${1:?GO_etiqueta}; touch "$BASE/registros/$G" && echo "GO $G $(date +%s.%N)";;
  parar)
    docker exec "$C" bash -c 'pkill -INT -f despliegue_marco3.abordo_m3; true';;
  *) echo "subcomando desconocido: $cmd (control | go | parar)" >&2; exit 2;;
esac
