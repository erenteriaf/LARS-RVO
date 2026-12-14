#!/usr/bin/env bash
# [v15] sincronizar_v15.sh r1|r2|r3|r4 — AÑADE al robot (~/v14a/theory_sim) lo que necesita V15 a bordo (no borra nada; lo de V14 y los
# comparadores lo sigue copiando despliegue_abordo/sincronizar.sh). Exige que existan las políticas seleccionadas y el manifiesto.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
cd "$AQUI/.."                                 # theory_sim
R=${1:?r1|r2|r3|r4}
FILES=(v15/*.py despliegue_v15/*.py despliegue_v15/*.sh despliegue_v15/manifiesto_v15.json rl/results/v15/protocol.json
       rl/results/v15/*/politica_seleccionada_*.npz
       despliegue_v14/*.py arena_loc/*.py arena_loc/mapa_arena_20261119b.npz v12/__init__.py v12/orca_dd.py v12b_v3/__init__.py v12b_v3/geom.py
       v12c/__init__.py v12c/geom_c.py despliegue_abordo/*.sh despliegue_abordo/*.xml)
tar czf - "${FILES[@]}" | "$AQUI/../despliegue_abordo/rssh.sh" "$R" 'mkdir -p ~/v14a/theory_sim ~/v14a/cache ~/v14a/registros && tar xzf - -C ~/v14a/theory_sim && cd ~/v14a/theory_sim && ls v15 despliegue_v15 | wc -l'
