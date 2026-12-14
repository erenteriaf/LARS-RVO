#!/usr/bin/env bash
# [v15] abordo_v15.sh — corre EN EL ROBOT, junto a despliegue_abordo/abordo.sh (que sigue dando contenedor, relevo, tf, alto y estado).
#   abordo_v15.sh control ROBOT PUERTO ETIQUETA [args de despliegue_v15/controlador_v15.py]   controlador V15 desacoplado; registro en ~/v14a/registros
#   abordo_v15.sh parar                                                                       detiene controlador_v15 y luego lo demás (abordo.sh parar)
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
    dx -d "$C" bash -c 'cd /ts/despliegue_v15 && exec /opt/v14/bin/python controlador_v15.py --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl "${@:3}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  parar)
    dx "$C" bash -c 'pkill -INT -f controlador_v15.py; true'
    "$BASE/theory_sim/despliegue_abordo/abordo.sh" parar;;
  *) echo "subcomando desconocido: $cmd" >&2; exit 2;;
esac
