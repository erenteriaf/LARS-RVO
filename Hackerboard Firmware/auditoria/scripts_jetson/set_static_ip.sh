#!/usr/bin/env bash
# Fija IP estatica en wlan0 de swarm01.
# Corre DETACHED a proposito: cambiar la IP corta la sesion SSH a media
# ejecucion, y si el script muriera ahi la placa quedaria sin red.
# Incluye AUTO-REVERSION: si tras el cambio no hay gateway, vuelve a DHCP.
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }

CONN="Totalplay-25B6"
NEWIP="192.168.100.240"
GW="192.168.100.1"

nohup bash -c "
  sleep 2
  nmcli connection modify '$CONN' \
      ipv4.method manual \
      ipv4.addresses $NEWIP/24 \
      ipv4.gateway $GW \
      ipv4.dns '8.8.8.8,1.1.1.1'
  nmcli connection down '$CONN' >/dev/null 2>&1
  sleep 3
  nmcli connection up '$CONN' >/dev/null 2>&1
  sleep 5

  # --- salvaguarda: sin gateway, revertir a DHCP ---
  if ping -c3 -W2 $GW >/dev/null 2>&1; then
      echo 'OK: IP estatica $NEWIP con gateway alcanzable' > /tmp/static_ip_result.txt
  else
      echo 'FALLO: sin gateway. Revirtiendo a DHCP.' > /tmp/static_ip_result.txt
      nmcli connection modify '$CONN' ipv4.method auto \
          ipv4.addresses '' ipv4.gateway '' ipv4.dns ''
      nmcli connection down '$CONN' >/dev/null 2>&1
      sleep 2
      nmcli connection up '$CONN' >/dev/null 2>&1
  fi
  ip -4 addr show wlan0 >> /tmp/static_ip_result.txt 2>&1
" > /var/log/set_static_ip.log 2>&1 &

echo "Aplicando IP estatica $NEWIP en segundo plano."
echo
echo "TU SESION SSH SE VA A CORTAR en unos segundos. Eso es lo esperado."
echo "Espera ~20 s y reconecta. El resultado queda en /tmp/static_ip_result.txt"
