#!/usr/bin/env bash
# 2026-12-11 — Aplica red_pruebas/robot/aislar_dds.sh en un robot de la red de la Orin (sudo: TÚ tecleas la contraseña del robot).
# Corta DDS sólo en wlan0 (no persiste al reiniciar el robot ⇒ repetir tras cada reinicio). Uso (desde theory_sim):
#   bash despliegue_marco3/aislar_dds_orin.sh r1 [r2 r3 r4]
cd "$(dirname "$0")/.." || exit 1
unset SWAN_DIRECTO
K=$HOME/.ssh/diff_robot_jetson; KH=$HOME/.ssh/robonet_known_hosts
J="ssh -o BatchMode=yes -o UserKnownHostsFile=$KH -o HostKeyAlias=robonet-host -i $K -W %h:%p arasaka@192.168.55.1"
SRC="../Hackerboard Firmware/red_pruebas/robot/aislar_dds.sh"
R=("$@"); [ ${#R[@]} -eq 0 ] && R=(r1 r2 r3 r4)
for r in "${R[@]}"; do
  n=${r#r}; U=swarm0$n; IP=10.42.0.1$n
  echo "== $r ($U@$IP)"
  despliegue_abordo/rssh.sh "$r" 'cat > ~/aislar_dds.sh' < "$SRC" || { echo "$r: no se pudo copiar (¿encendido y en host_environment?)"; continue; }
  ssh -t -o UserKnownHostsFile=$KH -o HostKeyAlias=$U -o StrictHostKeyChecking=yes -o ProxyCommand="$J" -i $K $U@$IP 'sudo bash ~/aislar_dds.sh'
done
