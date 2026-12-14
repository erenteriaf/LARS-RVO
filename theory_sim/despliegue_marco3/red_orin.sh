#!/usr/bin/env bash
# 2026-12-11 — Red de la Orin (sustituye a buscar_robots.py cuando los robots están en host_environment). Sólo lee, no cambia nada.
# Uso (desde theory_sim):  bash despliegue_marco3/red_orin.sh [r1 r2 r3 r4]
# 1) en la Orin: estaciones asociadas al hotspot (MAC, señal) y su IP;  2) por cada robot vía rssh.sh (salto por la Orin):
#    hostname, red activa en wlan0, señal y tiempo encendido. Un robot «OK» debe salir con red=host_environment.
cd "$(dirname "$0")/.." || exit 1
unset SWAN_DIRECTO
R=${*:-r1 r2 r3 r4}
echo "== Orin (hotspot host_environment)"
despliegue_abordo/rssh.sh orin 'IF=wlP1p1s0; iw dev $IF info | grep -E "ssid|channel"; for m in $(iw dev $IF station dump | awk "/^Station/{print \$2}"); do ip=$(ip neigh show dev $IF | awk -v m=$m "\$3==m{print \$1}"); s=$(iw dev $IF station get $m | awk "/signal:/{print \$2; exit}"); echo "  estación $m  ip=${ip:-?}  señal=${s} dBm"; done' \
  || echo "  NO se llega a la Orin por USB (192.168.55.1)"
for r in $R; do
  o=$(timeout 15 despliegue_abordo/rssh.sh "$r" 'echo "$(hostname) red=$(nmcli -t -f NAME,DEVICE con show --active | awk -F: "\$2==\"wlan0\"{print \$1}") señal=$(iw dev wlan0 link | awk "/signal/{print \$2}") dBm $(uptime -p)"' 2>&1 | tail -1)
  case "$o" in *red=host_environment*) echo "$r OK   $o";; *) echo "$r FALLA $o";; esac
done
