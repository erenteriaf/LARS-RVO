#!/usr/bin/env bash
# En el ROBOT (2026-12-10). Con los 4 robots en la misma WiFi (DroneOps), ROS 2 (DDS dominio 0) de cada robot descubre a los demás
# y se mandan cientos de paquetes/s por WiFi (medido: r2 recibía ~350 paq/s sólo de r1) -> aire saturado, latencias de 1 s, pérdidas.
# Además viola la regla de no comunicación entre robots. Este script corta DDS SÓLO en wlan0 (UDP 7400-7700, entrada y salida);
# dentro del robot (lo, contenedores con red de host) ROS sigue igual. No es persistente: se pierde al reiniciar.
#   sudo bash aislar_dds.sh            aplica (idempotente) y muestra contadores
#   sudo bash aislar_dds.sh --quitar   quita las reglas
set -u
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
REGLAS=("INPUT -i wlan0 -p udp --dport 7400:7700 -j DROP" "INPUT -i wlan0 -p udp --sport 7400:7700 -j DROP"
        "OUTPUT -o wlan0 -p udp --dport 7400:7700 -j DROP")
for r in "${REGLAS[@]}"; do
  if [ "${1:-}" = "--quitar" ]; then
    while iptables -C $r 2>/dev/null; do iptables -D $r; done
  else
    iptables -C $r 2>/dev/null || iptables -I $r
  fi
done
echo "$(hostname): DDS por WiFi $([ "${1:-}" = "--quitar" ] && echo PERMITIDO || echo BLOQUEADO)"
iptables -L INPUT -v -n | grep -E "7400:7700" | sed 's/^/  /'
iptables -L OUTPUT -v -n | grep -E "7400:7700" | sed 's/^/  /'
