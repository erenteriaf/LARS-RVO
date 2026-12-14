#!/usr/bin/env bash
# [findings §130, preparación física] sincronizar_b12.sh r1|r2|r3|r4 — lo de despliegue_marco/sincronizar_marco.sh (V15 + paquete 2 +
# comparadores) y además la ruta a bordo de los X_A: post148/{__init__.py, abordo_b12.py, abordo_b12.sh, conf_abordo_b12.json,
# manifiesto_b12.json}. No borra nada.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
cd "$AQUI/../.."                              # theory_sim
R=${1:?r1|r2|r3|r4}
bash despliegue_marco/sincronizar_marco.sh "$R"
chmod +x despliegue_marco/post148/abordo_b12.sh
FILES=(despliegue_marco/post148/__init__.py despliegue_marco/post148/abordo_b12.py despliegue_marco/post148/abordo_b12.sh
       despliegue_marco/post148/conf_abordo_b12.json despliegue_marco/post148/manifiesto_b12.json
       despliegue_marco/post148/prueba_r4.py)
tar czf - "${FILES[@]}" | despliegue_abordo/rssh.sh "$R" 'tar xzf - -C ~/v14a/theory_sim && cd ~/v14a/theory_sim && ls despliegue_marco/post148'
