#!/usr/bin/env bash
# Deja host_environment como ÚNICA red WiFi del robot (pedido del usuario, 2026-11-11): borra los demás perfiles WiFi de
# NetworkManager y deja al vigilante sólo esa red. No toca Ethernet/USB.   uso: sudo bash solo_host_environment.sh
set -u
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
nmcli -t -f NAME con show | grep -qx host_environment || { echo "ABORTO: no existe el perfil host_environment"; exit 1; }
nmcli -t -f NAME,TYPE con show | while IFS=: read -r name type; do
  if [ "$type" = "802-11-wireless" ] && [ "$name" != "host_environment" ]; then
    nmcli con delete "$name" >/dev/null && echo "borrado: $name"
  fi
done
WD=/usr/local/bin/wifi-watchdog.sh
if [ -f "$WD" ] && grep -q '^KNOWN=(' "$WD"; then
  cp -p "$WD" "$WD.antes-solo-host"
  sed -i 's/^KNOWN=(.*/KNOWN=("host_environment")   # sólo la red de pruebas (2026-11-11)/' "$WD"
  grep '^KNOWN=' "$WD"
fi
nmcli -w 30 con up host_environment && echo "conectado a host_environment"
ip -4 -br addr show wlan0
