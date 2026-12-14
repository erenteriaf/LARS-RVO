#!/usr/bin/env bash
# Convierte esta Jetson (host, Orin Nano) en el punto de acceso WiFi de pruebas.
# Los robots se conectan a esta red y reciben SIEMPRE la misma IP (reserva por
# hostname), sin depender de la red del Tec.
#
#   sudo bash instalar_hotspot.sh [CLAVE]
#
# Si no das CLAVE se genera una al azar y se imprime al final.
# Variables opcionales (ponlas antes de sudo bash ... o con sudo VAR=x bash ...):
#   SSID=SWAN-Pruebas   nombre de la red
#   CANAL=6             canal 2.4 GHz (1, 6 u 11 suelen ser los menos saturados)
#   BANDA=bg            bg = 2.4 GHz (lo más compatible); a = 5 GHz
#   RED=10.42.0.1/24    IP del host en la red de pruebas
#   RESERVAS="swarm01=11 swarm02=12"   hostname=último octeto fijo
#   IFACE=wlan0         interfaz WiFi (se detecta sola)
#
# Qué hace: crea un perfil de NetworkManager "robonet-ap" en modo AP con
# ipv4.method=shared (NetworkManager levanta su propio dnsmasq para DHCP/DNS y
# NAT hacia el Ethernet si lo hay). Arranca solo en cada boot.
# Para quitarlo: sudo bash quitar_hotspot.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }

SSID=${SSID:-SWAN-Pruebas}
CANAL=${CANAL:-6}
BANDA=${BANDA:-bg}
RED=${RED:-10.42.0.1/24}
RESERVAS=${RESERVAS:-"swarm01=11 swarm02=12"}
CON=robonet-ap
CONF=/etc/NetworkManager/dnsmasq-shared.d/robonet.conf

CLAVE=${1:-}
GEN=0
if [ -z "$CLAVE" ]; then
  CLAVE=$(tr -dc 'A-HJ-NP-Za-km-z2-9' </dev/urandom | head -c 12)
  GEN=1
fi
[ ${#CLAVE} -ge 8 ] || { echo "ERROR: la clave WPA2 debe tener al menos 8 caracteres"; exit 1; }

# --- requisitos ---
command -v nmcli >/dev/null || { echo "ERROR: falta NetworkManager (nmcli)"; exit 1; }
command -v iw >/dev/null || { echo "ERROR: falta iw  ->  sudo apt install iw"; exit 1; }
if ! command -v dnsmasq >/dev/null && [ ! -x /usr/sbin/dnsmasq ]; then
  echo "ERROR: falta dnsmasq (NetworkManager lo usa para dar IPs) -> sudo apt install dnsmasq-base"
  exit 1
fi
if systemctl is-active --quiet dnsmasq 2>/dev/null; then
  echo "AVISO: el servicio dnsmasq del sistema está activo y puede chocar con el DHCP del hotspot."
  echo "       Si los robots no reciben IP: sudo systemctl disable --now dnsmasq"
fi

IFACE=${IFACE:-$(nmcli -t -f DEVICE,TYPE dev | awk -F: '$2=="wifi"{print $1; exit}')}
[ -n "$IFACE" ] || { echo "ERROR: no encontré interfaz WiFi (nmcli dev)"; exit 1; }
if ! iw list 2>/dev/null | grep -qE '^[[:space:]]+\* AP$'; then
  echo "AVISO: 'iw list' no reporta modo AP para la tarjeta WiFi; puede que no funcione."
fi

ACTUAL=$(nmcli -t -f DEVICE,STATE,CONNECTION dev | awk -F: -v d="$IFACE" '$1==d{print $2" ("$3")"}')
echo "Interfaz: $IFACE  estado actual: ${ACTUAL:-?}"
echo "Nota: la tarjeta WiFi queda dedicada al hotspot; esta Jetson deja de ser cliente WiFi."

# --- reservas de IP por hostname ---
PREFIJO=$(echo "${RED%/*}" | cut -d. -f1-3)
mkdir -p "$(dirname "$CONF")"
{
  echo "# Generado por red_pruebas/host/instalar_hotspot.sh"
  echo "# Cada robot recibe siempre la misma IP según el hostname que manda por DHCP."
  for r in $RESERVAS; do
    echo "dhcp-host=${r%%=*},$PREFIJO.${r##*=}"
  done
} > "$CONF"

# --- perfil AP ---
nmcli con delete "$CON" >/dev/null 2>&1 || true
nmcli con add type wifi ifname "$IFACE" con-name "$CON" autoconnect yes ssid "$SSID" \
  802-11-wireless.mode ap 802-11-wireless.band "$BANDA" 802-11-wireless.channel "$CANAL" \
  802-11-wireless.powersave 2 \
  ipv4.method shared ipv4.addresses "$RED" ipv6.method ignore \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$CLAVE" \
  wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp wifi-sec.pmf disable \
  connection.autoconnect-priority 100 >/dev/null
nmcli -w 30 con up "$CON"
sleep 2

# --- verificación ---
TIPO=$(iw dev "$IFACE" info 2>/dev/null | awk '$1=="type"{print $2}')
IP=$(ip -4 -br addr show "$IFACE" | awk '{print $3}')
echo
if [ "$TIPO" = AP ] && [ -n "$IP" ]; then
  echo "OK: hotspot activo"
else
  echo "FALLO: la interfaz no quedó en modo AP (tipo='$TIPO' ip='$IP'). Revisa: journalctl -u NetworkManager -n 50"
  exit 1
fi
echo "  SSID     : $SSID   (canal $CANAL, banda $BANDA)"
echo "  Host     : $IP en $IFACE"
echo "  Reservas : $(grep '^dhcp-host' "$CONF" | cut -d= -f2 | tr '\n' ' ')"
if [ "$GEN" = 1 ]; then
  echo "  CLAVE    : $CLAVE   <- guárdala; la necesitan los robots (unirse_red.sh)"
fi
echo "  Recuperar la clave luego:  sudo nmcli -s -g 802-11-wireless-security.psk con show $CON"
