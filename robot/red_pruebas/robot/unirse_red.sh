#!/usr/bin/env bash
# En CADA robot: guarda la red de pruebas de la Jetson host como red preferida.
#   sudo bash unirse_red.sh CLAVE            # solo guarda el perfil (se usa en el próximo arranque/reconexión)
#   sudo bash unirse_red.sh CLAVE --ahora    # además cambia a esa red ya (con auto-reversión)
#
# Variables opcionales: SSID=SWAN-Pruebas  IFACE=wlan0  GW=10.42.0.1
#
# - Prioridad 100 (mayor que Tec y casa): al arrancar, si la red de pruebas se
#   ve, el robot entra a ella. Si no se ve, sigue usando sus otras redes.
# - Manda su hostname por DHCP para que el host le dé siempre la misma IP.
# - Si existe el vigilante multi-red (/usr/local/bin/wifi-watchdog.sh), agrega
#   esta red al inicio de su lista KNOWN (respaldo .antes-robonet.bak).
# - --ahora corre DESACOPLADO: si estás por SSH WiFi la sesión se corta.
#   Si en 40 s no hay gateway en la red nueva, vuelve a la conexión anterior.
#   Resultado en /tmp/unirse_red_resultado.txt
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
CLAVE=${1:-}
[ ${#CLAVE} -ge 8 ] || { echo "uso: sudo bash unirse_red.sh CLAVE [--ahora]"; exit 1; }
AHORA=${2:-}
SSID=${SSID:-SWAN-Pruebas}
CON=$SSID            # el vigilante espera nombre de conexión == SSID
IFACE=${IFACE:-wlan0}
GW=${GW:-10.42.0.1}

nmcli con delete "$CON" >/dev/null 2>&1 || true
nmcli con add type wifi ifname "$IFACE" con-name "$CON" ssid "$SSID" autoconnect yes \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$CLAVE" \
  connection.autoconnect-priority 100 connection.autoconnect-retries 0 \
  802-11-wireless.powersave 2 \
  ipv4.method auto ipv4.dhcp-hostname "$(hostname)" ipv6.method ignore >/dev/null
echo "perfil '$CON' guardado (prioridad 100, hostname DHCP: $(hostname))"

WD=/usr/local/bin/wifi-watchdog.sh
if [ -f "$WD" ] && grep -q '^KNOWN=(' "$WD"; then
  if grep -q "^KNOWN=(.*\"$SSID\"" "$WD"; then
    echo "vigilante: ya conocía '$SSID'"
  else
    cp -p "$WD" "$WD.antes-robonet.bak"
    sed -i "s/^KNOWN=(/KNOWN=(\"$SSID\" /" "$WD"
    echo "vigilante: '$SSID' agregado al inicio de KNOWN -> $(grep '^KNOWN=' "$WD")"
  fi
fi

if [ "$AHORA" != "--ahora" ]; then
  echo "listo. Para cambiar ya: sudo bash $0 CLAVE --ahora  (o reinicia el robot)"
  exit 0
fi

PREV=$(nmcli -t -f NAME,DEVICE con show --active | awk -F: -v d="$IFACE" '$2==d{print $1; exit}')
nohup bash -c "
  sleep 2
  nmcli -w 40 con up '$CON'
  sleep 5
  if ping -c3 -W2 $GW >/dev/null 2>&1; then
    echo 'OK: en $SSID, gateway $GW responde' > /tmp/unirse_red_resultado.txt
  else
    echo 'FALLO: sin gateway $GW en $SSID. Regresando a: ${PREV:-(ninguna)}' > /tmp/unirse_red_resultado.txt
    [ -n '$PREV' ] && nmcli -w 40 con up '$PREV'
  fi
  ip -4 -br addr show $IFACE >> /tmp/unirse_red_resultado.txt 2>&1
" > /var/log/unirse_red.log 2>&1 &
echo "cambiando a '$SSID' en segundo plano (anterior: ${PREV:-ninguna})."
echo "Si estás por SSH WiFi la sesión se corta: es lo esperado. Revisa con robonet.py en ~20 s."
