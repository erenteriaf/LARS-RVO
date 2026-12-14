#!/usr/bin/env bash
# rssh.sh r1|r2|r3|r4|orin 'comando' — SSH a los robots saltando por la Orin (USB 192.168.55.1). Claves en ~/.ssh/robonet_known_hosts.
K=$HOME/.ssh/diff_robot_jetson; KH=$HOME/.ssh/robonet_known_hosts
J="ssh -o BatchMode=yes -o UserKnownHostsFile=$KH -o HostKeyAlias=robonet-host -i $K -W %h:%p arasaka@192.168.55.1"
case "$1" in
  r1) U=swarm01; IP=10.42.0.11; A=swarm01; KF=$KH;;
  r2) U=swarm02; IP=10.42.0.12; A=swarm02; KF=$KH;;
  r3) U=swarm03; IP=10.42.0.13; A=swarm03; KF=$KH;;
  r4) U=swarm04; IP=10.42.0.14; A=swarm04; KF=$KH;;
  orin) exec ssh -o BatchMode=yes -o UserKnownHostsFile=$KH -o HostKeyAlias=robonet-host -i $K arasaka@192.168.55.1 "$2";;
  *) echo "robot?" >&2; exit 2;;
esac
# SWAN_DIRECTO=1 (2026-12-10, sin la Orin): robots en la misma WiFi que la laptop (DroneOps). Sin salto; la IP sale de
# SWAN_IP_<rN> o de la última vista por red_pruebas/buscar_robots.py. Misma clave de host (HostKeyAlias) que por la Orin.
if [ -n "${SWAN_DIRECTO:-}" ]; then
  V=SWAN_IP_$1; IP=${!V:-}
  REG="$(cd "$(dirname "$0")/../.." && pwd)/Hackerboard Firmware/red_pruebas/robots_conocidos.json"
  [ -n "$IP" ] || IP=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["ultima_ip"])' "$REG" "$A" 2>/dev/null)
  [ -n "$IP" ] || { echo "SWAN_DIRECTO: sin IP para $1 ($A); corre buscar_robots.py o exporta $V" >&2; exit 2; }
  exec ssh -o BatchMode=yes -o ConnectTimeout=8 -o UserKnownHostsFile=$KF -o HostKeyAlias=$A -o StrictHostKeyChecking=yes -i $K $U@$IP "$2"
fi
exec ssh -o BatchMode=yes -o ConnectTimeout=8 -o UserKnownHostsFile=$KF -o HostKeyAlias=$A -o StrictHostKeyChecking=yes -o ProxyCommand="$J" -i $K $U@$IP "$2"
