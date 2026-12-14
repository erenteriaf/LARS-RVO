#!/usr/bin/env bash
# [findings §AAAAAA-133] sincronizar_m3.sh r1|r2|r3|r4 — lo de despliegue_marco/post148/sincronizar_b12.sh (V15 + paquete 2 +
# comparadores + X_A) y además la ruta a bordo del paquete 3: despliegue_marco3/{__init__.py, abordo_m3.py, abordo_m3.sh,
# conf_abordo_m3.json, manifiesto_m3.json}. No borra nada. Antes: abordo_m3 --generar (tras la etapa 2 de M0) y paridad_m3 OK.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
cd "$AQUI/.."                                 # theory_sim
R=${1:?r1|r2|r3|r4}
for f in despliegue_marco3/conf_abordo_m3.json despliegue_marco3/manifiesto_m3.json; do
  [ -f "$f" ] || { echo "falta $f: corre .venv-rl/bin/python -m despliegue_marco3.abordo_m3 --generar" >&2; exit 2; }
done
bash despliegue_marco/post148/sincronizar_b12.sh "$R"
chmod +x despliegue_marco3/abordo_m3.sh
FILES=(despliegue_marco3/__init__.py despliegue_marco3/abordo_m3.py despliegue_marco3/abordo_m3.sh
       despliegue_marco3/conf_abordo_m3.json despliegue_marco3/manifiesto_m3.json)
tar czf - "${FILES[@]}" | despliegue_abordo/rssh.sh "$R" 'tar xzf - -C ~/v14a/theory_sim && cd ~/v14a/theory_sim && ls despliegue_marco3'
