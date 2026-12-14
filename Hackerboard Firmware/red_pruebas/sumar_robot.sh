#!/usr/bin/env bash
# En la LAPTOP (2026-12-10, día sin Orin). Con UN robot conectado por USB y la laptop en DroneOps:
#   bash "Hackerboard Firmware/red_pruebas/sumar_robot.sh"
# 1. detecta qué robot está en 192.168.55.1 (swarm01..04);
# 2. le copia unirse_droneops.sh + rastreador_robot.py y lo corre con sudo  -> TÚ tecleas la contraseña sudo y la clave de DroneOps;
# 3. espera a que entre a DroneOps y lo encuentra con buscar_robots.py;
# 4. le sincroniza el paquete de hoy (sincronizar_b12.sh por DroneOps, SWAN_DIRECTO=1) y compara sha256 de cada archivo copiado;
# 5. reporta núcleos activos, LIDAR presente y contenedores.
# Si el robot ya está en DroneOps, salta al paso 3 (SALTAR_RED=1 lo fuerza).
# Sin USB, con el robot ya en DroneOps (sólo pasos 3-5):  bash sumar_robot.sh r1
set -uo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
TS="$AQUI/../../theory_sim"
K=$HOME/.ssh/diff_robot_jetson
O=(-i "$K" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5)

# red activa en wlan0 (nombre de conexión NM = SSID; iwgetid no existe en todos los robots)
RED_CMD="nmcli -t -f DEVICE,STATE,CONNECTION dev | awk -F: '\$1==\"wlan0\" && \$2==\"connected\" && \$3!=\"\"{print \$3}'"  # sólo activada (con IP)

if [ -n "${1:-}" ]; then                       # modo WiFi: rN ya en DroneOps, sin USB
  R=$1; N=${R#r}; U=swarm0$N
  echo "== $U ($R) por WiFi, sin USB"
  python3 "$AQUI/buscar_robots.py" | sed 's/^/   /'
  IP=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["ultima_ip"])' "$AQUI/robots_conocidos.json" "$U" 2>/dev/null)
  [ -n "$IP" ] || { echo "$U no aparece en DroneOps (¿encendido?)"; exit 1; }
else
U=""
for u in swarm01 swarm02 swarm03 swarm04; do
  if [ "$(timeout 8 ssh "${O[@]}" "$u@192.168.55.1" hostname 2>/dev/null)" = "$u" ]; then U=$u; break; fi
done
[ -n "$U" ] || { echo "ningún robot responde por USB en 192.168.55.1"; exit 1; }
N=${U#swarm0}; R=r$N
echo "== robot por USB: $U ($R)"

SSID=$(ssh "${O[@]}" "$U@192.168.55.1" "$RED_CMD" 2>/dev/null)
if [ "$SSID" != "DroneOps" ] && [ -z "${SALTAR_RED:-}" ]; then
  scp "${O[@]}" "$AQUI/robot/unirse_droneops.sh" "$AQUI/robot/rastreador_robot.py" "$AQUI/robot/clave_droneops.sh" "$U@192.168.55.1:~/" || exit 1
  echo "== teclea la contraseña sudo de $U y luego la clave de DroneOps"
  ssh -t -i "$K" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR "$U@192.168.55.1" 'sudo bash ~/unirse_droneops.sh' || exit 1
  echo "== esperando a que entre a DroneOps (máx. 60 s)"
  for _ in $(seq 12); do
    sleep 5
    SSID=$(ssh "${O[@]}" "$U@192.168.55.1" "$RED_CMD" 2>/dev/null)
    [ "$SSID" = "DroneOps" ] && break
  done
  ssh "${O[@]}" "$U@192.168.55.1" 'cat /tmp/unirse_droneops_resultado.txt 2>/dev/null'
  if [ "$SSID" != "DroneOps" ]; then
    echo "NO entró a DroneOps (red actual: ${SSID:-ninguna}). Reintenta la clave con:"
    echo "  ssh -t -i ~/.ssh/diff_robot_jetson $U@192.168.55.1 'sudo bash ~/clave_droneops.sh'"
    exit 1
  fi
else
  echo "== $U ya está en $SSID"
fi

IP=$(ssh "${O[@]}" "$U@192.168.55.1" "ip -4 -o addr show wlan0 | awk '{print \$4}' | cut -d/ -f1")
echo "== IP en DroneOps: $IP"
python3 "$AQUI/buscar_robots.py" | sed 's/^/   /'
fi

cd "$TS" || exit 1
export SWAN_DIRECTO=1 "SWAN_IP_$R=$IP"
despliegue_abordo/rssh.sh "$R" true || { echo "SSH directo a $R ($IP) falla (¿clave de host?)"; exit 1; }
echo "== sincronizando paquete (V15 + marco + b12)"
bash despliegue_marco/post148/sincronizar_b12.sh "$R" > /tmp/sumar_robot_sync_$R.log 2>&1 || { tail -20 /tmp/sumar_robot_sync_$R.log; exit 1; }

# mismos archivos que copian sincronizar_v15.sh, sincronizar_marco.sh y sincronizar_b12.sh
LISTA=$(ls v15/*.py despliegue_v15/*.py despliegue_v15/*.sh despliegue_v15/manifiesto_v15.json rl/results/v15/protocol.json \
  rl/results/v15/*/politica_seleccionada_*.npz despliegue_v14/*.py arena_loc/*.py arena_loc/mapa_arena_20261119b.npz \
  v12/__init__.py v12/orca_dd.py v12/avocado.py v12b_v3/__init__.py v12b_v3/geom.py v12c/__init__.py v12c/geom_c.py \
  despliegue_abordo/*.sh despliegue_abordo/*.xml despliegue_marco/*.py despliegue_marco/*.sh despliegue_marco/manifiesto_marco.json \
  comparadores/__init__.py comparadores/adaptador.py comparadores/configs.py comparadores/congelado_20261123.sha256 \
  comparadores/metodos/*.py despliegue_marco/post148/__init__.py despliegue_marco/post148/abordo_b12.py \
  despliegue_marco/post148/abordo_b12.sh despliegue_marco/post148/conf_abordo_b12.json \
  despliegue_marco/post148/manifiesto_b12.json despliegue_marco/post148/prueba_r4.py | sort -u)
NL=$(echo "$LISTA" | wc -l)
# shellcheck disable=SC2086
if sha256sum $LISTA | despliegue_abordo/rssh.sh "$R" 'cd ~/v14a/theory_sim && sha256sum -c --quiet -'; then
  echo "== paquete OK: $NL archivos idénticos a la laptop"
else
  echo "== PAQUETE DISTINTO en $R (arriba los que fallan)"; exit 1
fi

echo "== contenedor v14a + precompilar numba (V15a BBPSO ORCA; no mueve motores)"
despliegue_abordo/rssh.sh "$R" '~/v14a/theory_sim/despliegue_abordo/abordo.sh contenedor && ~/v14a/theory_sim/despliegue_marco/abordo_marco.sh precalentar V15a BBPSO ORCA' \
  | sed 's/^/   /' || echo "   precompilar FALLÓ (repetir en la arena, ver DIA_20261210_DRONEOPS.md)"

echo "== estado de $R"
despliegue_abordo/rssh.sh "$R" 'echo "núcleos: $(cat /sys/devices/system/cpu/online)  (0-3 = modo máximo)";
  if ls /dev/swan_lidar /dev/diff_robot_lidar >/dev/null 2>&1; then echo "LIDAR: presente"; else echo "LIDAR: NO ENUMERADO (revisar cable)"; fi;
  docker ps -a --format "  {{.Names}}: {{.Status}}"'
echo "== listo $R. Desconecta el USB y conecta el siguiente robot."
