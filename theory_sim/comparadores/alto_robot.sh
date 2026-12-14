#!/usr/bin/env bash
# ALTO de UN solo robot a bordo (protocolo físico §5, auditoría §AAAAAA-110): ./alto_robot.sh N TAG [motivo]
# Anota (hora, tag, robot, motivo) en comparadores/registros/altos.jsonl (lo lee analisis_fisico.py --altos: ese recorrido cuenta como
# NO llegada, marcado «ALTO») y enclava el ALTO dentro del contenedor de ese robot (archivo + puerto de ALTO de SU relevo); los demás siguen.
set -euo pipefail
N=${1:?número de robot 1-4}; TAG=${2:?etiqueta de la corrida}; M=${3:-manual}
D="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$D/registros"
printf '{"utc": %s, "tag": "%s", "robot": %d, "motivo": "%s"}\n' "$(date +%s.%N)" "$TAG" "$N" "$M" >> "$D/registros/altos.jsonl"
exec "$D/../despliegue_abordo/rssh.sh" "r$N" "~/v14a/theory_sim/despliegue_abordo/abordo.sh alto manual_$M"
