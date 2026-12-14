#!/usr/bin/env bash
# [paquete 2, §AAAAAA-129] abordo_marco.sh — corre EN EL ROBOT, junto a despliegue_abordo/abordo.sh (contenedor, relevo, tf, alto, estado).
#   abordo_marco.sh control ROBOT PUERTO ETIQUETA --planificador P --marco M [args de controlador_v15.py]   registro en ~/v14a/registros
#   abordo_marco.sh precalentar [P ...]      compila numba de los planificadores (por omisión V15a B1 ORCA AVOCADO BBPSO)
#   abordo_marco.sh parar                                                                                   detiene controlador_marco y lo demás
set -euo pipefail
BASE=$HOME/v14a
C=v14a
ALTO_F=$BASE/registros/ALTO
dx() { docker exec "$@"; }
cmd=${1:?subcomando}; shift
case "$cmd" in
  control)
    R=${1:?robot}; P=${2:?puerto}; T=${3:?etiqueta}; shift 3
    rm -f "$ALTO_F"
    : > "$BASE/registros/$T.out"
    dx -d "$C" bash -c 'cd /ts && exec /opt/v14/bin/python -m despliegue_marco.controlador_marco --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl "${@:3}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  precalentar)
    # [F6] compila numba (percepción, escudos, métodos) de los planificadores dados, con el contenedor del relevo en marcha
    [ $# -eq 0 ] && set -- V15a B1 ORCA AVOCADO BBPSO
    dx "$C" bash -c 'cd /ts && /opt/v14/bin/python -c "
import sys, time
from despliegue_marco.marco import ControladorMarco as CM
for p in sys.argv[1:]:
    t = time.time(); CM(p, \"MN\").precalentar(); CM(p, \"M15\").precalentar(); print(p, round(time.time() - t, 1), \"s\", flush=True)
" "$@"' _ "$@";;
  parar)
    dx "$C" bash -c 'pkill -INT -f despliegue_marco.controlador_marco; true'
    "$BASE/theory_sim/despliegue_abordo/abordo.sh" parar;;
  *) echo "subcomando desconocido: $cmd" >&2; exit 2;;
esac
