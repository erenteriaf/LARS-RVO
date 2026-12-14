#!/usr/bin/env bash
# Arreglo completo del WiFi (dongle 0bda:c820) en un robot Nano, con el driver morrownr ya compilado en ~/8821cu-20210916:
#   sudo bash ~/arreglar_wifi_completo.sh
# 1) prueba el driver nuevo con insmod y cuenta redes de 2.4 GHz; 2) si ve redes, lo instala permanente (blacklist del de NVIDIA);
# 3) pide la clave de la red de pruebas (no se muestra) y se une a ella con auto-reversión (unirse_red.sh --ahora).
set -u
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
H=$(getent passwd "${SUDO_USER:?usa sudo}" | cut -d: -f6)
SSID=${SSID:-host_environment}
GW=${GW:-10.42.0.1}
wiface() { for d in /sys/class/net/*; do [ -d "$d/wireless" ] && { basename "$d"; return; }; done; }

echo "########## 1/3 prueba del driver nuevo"
bash "$H/probar_driver_nuevo.sh" "$H/8821cu-20210916/8821cu.ko" | tee /tmp/prueba_8821cu.txt
N=$(grep -A0 "redes 2.4 GHz" /tmp/prueba_8821cu.txt | tail -1 | sed -E 's/.*2\.4 GHz=([0-9]+).*/\1/')
lsmod | grep -q '^8821cu' || { echo "ERROR: 8821cu no quedó cargado; no instalo nada"; exit 1; }
[ "${N:-0}" -gt 0 ] || { echo "ERROR: el driver nuevo no ve redes de 2.4 GHz; no instalo nada"; exit 1; }

echo "########## 2/3 instalación permanente"
bash "$H/instalar_driver_8821cu.sh" "$H/8821cu-20210916" || exit 1

echo "########## 3/3 unirse a '$SSID'"
IF=$(wiface); echo "interfaz WiFi: $IF"
read -rsp "Clave de la red '$SSID': " CLAVE; echo
SSID="$SSID" IFACE="$IF" GW="$GW" bash "$H/unirse_red.sh" "$CLAVE" --ahora
sleep 25
cat /tmp/unirse_red_resultado.txt 2>/dev/null || echo "(aún sin resultado; ver /tmp/unirse_red_resultado.txt)"
