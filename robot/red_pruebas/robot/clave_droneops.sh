#!/usr/bin/env bash
# En el ROBOT (2026-12-10): reescribe la clave del perfil DroneOps ya creado por unirse_droneops.sh y lo activa
# en primer plano (pensado para correr por USB 192.168.55.1, que no se corta). Valida que la clave sea
# 8–63 caracteres ASCII imprimibles: con NM 1.10 una clave fuera de eso falla al instante con
# "802.1X supplicant failed" sin siquiera intentar asociarse.
#   sudo bash ~/clave_droneops.sh
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
CON=${CON:-DroneOps}
GW=${GW:-192.168.50.1}
nmcli -t -f NAME con show | grep -qx "$CON" || { echo "no existe el perfil $CON (corre unirse_droneops.sh)"; exit 1; }

read -r -s -p "Clave WiFi de $CON: " CLAVE; echo
if ! LC_ALL=C bash -c '[[ "$1" =~ ^[[:print:]]{8,63}$ ]]' _ "$CLAVE"; then
  echo "clave inválida: $(printf %s "$CLAVE" | LC_ALL=C wc -c) bytes; debe ser 8–63 caracteres ASCII (sin acentos/ñ). No se tocó nada."
  exit 1
fi
echo "clave con formato válido ($(printf %s "$CLAVE" | wc -c) caracteres)"
nmcli con modify "$CON" wifi-sec.psk "$CLAVE"
unset CLAVE

nmcli -w 40 con up "$CON"
sleep 4
ip -4 -br addr show wlan0
if ping -c3 -W2 "$GW" >/dev/null 2>&1; then
  echo "OK: en $CON, gateway $GW responde"
else
  echo "FALLO: sin gateway $GW. Si la clave estaba mal, NM regresa solo a Tec. Log: journalctl -u NetworkManager --since -2min"
fi
