#!/usr/bin/env bash
# [paquete 2, §AAAAAA-129] sincronizar_marco.sh r1|r2|r3|r4 — AÑADE al robot (~/v14a/theory_sim) lo que necesita el marco común:
# primero todo lo de V15 (despliegue_v15/sincronizar_v15.sh), luego el paquete 2 y los comparadores que entran en el lazo. No borra nada.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
cd "$AQUI/.."                                 # theory_sim
R=${1:?r1|r2|r3|r4}
bash despliegue_v15/sincronizar_v15.sh "$R"
chmod +x despliegue_marco/abordo_marco.sh
.venv-rl/bin/python despliegue_marco/manifiesto_marco.py      # F5: manifiesto de lo que entra en el lazo
FILES=(despliegue_marco/*.py despliegue_marco/*.sh despliegue_marco/manifiesto_marco.json
       comparadores/__init__.py comparadores/adaptador.py comparadores/configs.py comparadores/congelado_20261123.sha256
       comparadores/metodos/*.py v12/avocado.py v12/orca_dd.py v12/__init__.py v12b_v3/__init__.py v12b_v3/geom.py)
tar czf - "${FILES[@]}" | "$AQUI/../despliegue_abordo/rssh.sh" "$R" 'tar xzf - -C ~/v14a/theory_sim && cd ~/v14a/theory_sim && ls despliegue_marco | wc -l'
