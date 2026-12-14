#!/usr/bin/env bash
# 2026-12-11 — Reintenta el arranque del LIDAR de un robot por la red de la Orin (sudo: TÚ tecleas la contraseña del robot).
# r1/r2/r4: servicio swan-lidar (contenedor); r3: lidar-arranque + lidar-continuo. Después mide /robotN/scan dentro de v14a.
#   bash despliegue_marco3/lidar_orin.sh r2 [r3 ...]
cd "$(dirname "$0")/.." || exit 1
unset SWAN_DIRECTO
K=$HOME/.ssh/diff_robot_jetson; KH=$HOME/.ssh/robonet_known_hosts
J="ssh -o BatchMode=yes -o UserKnownHostsFile=$KH -o HostKeyAlias=robonet-host -i $K -W %h:%p arasaka@192.168.55.1"
for r in "$@"; do
  n=${r#r}; U=swarm0$n; IP=10.42.0.1$n
  if [ "$n" = 3 ]; then CMD='sudo systemctl restart lidar-arranque lidar-continuo'; else CMD='sudo systemctl restart swan-lidar'; fi
  echo "== $r: $CMD (puede tardar hasta ~2 min)"
  ssh -t -o UserKnownHostsFile=$KH -o HostKeyAlias=$U -o StrictHostKeyChecking=yes -o ProxyCommand="$J" -i $K $U@$IP "$CMD; systemctl is-active swan-lidar lidar-arranque lidar-continuo 2>/dev/null | tr '\n' ' '; echo"
  sleep 5
  despliegue_abordo/rssh.sh "$r" "docker exec v14a bash -c 'source /opt/ros/humble/setup.bash; export RMW_IMPLEMENTATION=rmw_fastrtps_cpp FASTRTPS_DEFAULT_PROFILES_FILE=/ts/despliegue_abordo/fastdds_udp.xml; timeout 8 ros2 topic hz /robot$n/scan 2>&1 | grep average | tail -1'" \
    | sed "s/^/$r scan: /" ; echo "($r: si no imprime «average rate», el LIDAR sigue sin barrer: desconecta y reconecta su USB y repite)"
done
