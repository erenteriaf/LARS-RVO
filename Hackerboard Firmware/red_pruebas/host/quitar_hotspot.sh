#!/usr/bin/env bash
# Quita el hotspot de pruebas de esta Jetson y deja la WiFi libre como cliente.
#   sudo bash quitar_hotspot.sh
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
nmcli con down robonet-ap >/dev/null 2>&1
nmcli con delete robonet-ap && echo "perfil robonet-ap borrado" || echo "no existía el perfil robonet-ap"
rm -f /etc/NetworkManager/dnsmasq-shared.d/robonet.conf
echo "listo; la WiFi vuelve a conectarse a sus redes guardadas por su cuenta"
