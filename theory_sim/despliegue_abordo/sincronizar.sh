#!/usr/bin/env bash
# sincronizar.sh r1|r2|r3|r4 — copia al robot (~/v14a/theory_sim) SÓLO el código y las políticas que usa el controlador a bordo.
# Acceso por la Orin (USB 192.168.55.1). No toca nada más del robot.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
cd "$AQUI/.."                                 # theory_sim
R=${1:?r1|r2|r3|r4}
FILES=(despliegue_v14/*.py despliegue_v14/pruebas/*.py despliegue_v14/manifiesto_v14r.json despliegue_v14/manifiesto_v14s.json v14r/*.py v14s/*.py arena_loc/*.py arena_loc/mapa_arena_20261119.npz arena_loc/mapa_arena_20261119b.npz
       v12/__init__.py v12/orca_dd.py v12/avocado.py v13b/*.py comparadores/*.py comparadores/metodos/*.py v12b_v3/__init__.py v12b_v3/geom.py v12c/__init__.py v12c/geom_c.py
       rl/results/v14/protocol.json rl/results/v14/alfa/politica_seleccionada.npz rl/results/v14/mov/politica_seleccionada.npz
       despliegue_abordo/*.sh despliegue_abordo/*.xml)
tar czf - "${FILES[@]}" | "$AQUI/rssh.sh" "$R" 'mkdir -p ~/v14a/theory_sim ~/v14a/cache ~/v14a/registros && tar xzf - -C ~/v14a/theory_sim && cd ~/v14a/theory_sim && find . -type f | wc -l'
