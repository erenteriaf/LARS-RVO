#!/usr/bin/env bash
# En el ROBOT (2026-12-10, sin la Orin): une el robot a la WiFi DroneOps (arena OptiTrack, 192.168.50.0/24)
# e instala el rastreador de identidad (swan-rastreador.service, UDP 5599) para encontrarlo luego desde la
# laptop con:  python3 red_pruebas/buscar_robots.py
#
#   sudo bash ~/unirse_droneops.sh          # pide la clave de DroneOps (no se muestra ni queda en el historial)
#
# - Perfil "DroneOps" con prioridad 90: arriba de Tec (5) y casa, abajo de host_environment (100), así que
#   cuando vuelva la Orin el robot regresa solo a la red de pruebas.
# - Manda su hostname por DHCP (el router de DroneOps lo lista con nombre).
# - Cambia de red DESACOPLADO con auto-reversión: si en 40 s no hay gateway 192.168.50.1, vuelve a la red
#   anterior. Resultado en /tmp/unirse_droneops_resultado.txt. La ruta USB (192.168.55.1) no se toca.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
AQUI=$(cd "$(dirname "$0")" && pwd)
SSID=${SSID:-DroneOps}
CON=$SSID
IFACE=${IFACE:-wlan0}
GW=${GW:-192.168.50.1}
PRIO=${PRIO:-90}

# 1) rastreador (primero, para que ya corra al entrar a la red)
[ -f "$AQUI/rastreador_robot.py" ] || { echo "falta $AQUI/rastreador_robot.py"; exit 1; }
install -m 755 "$AQUI/rastreador_robot.py" /usr/local/bin/swan-rastreador.py
cat > /etc/systemd/system/swan-rastreador.service <<'EOF'
[Unit]
Description=SWAN rastreador de identidad (responde SWAN? en UDP 5599)
After=network.target

[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/swan-rastreador.py
Restart=always
RestartSec=3
User=nobody

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now swan-rastreador.service >/dev/null 2>&1
systemctl is-active --quiet swan-rastreador.service && echo "rastreador: activo (UDP 5599)" || echo "rastreador: NO arrancó (journalctl -u swan-rastreador)"

# 2) perfil WiFi
read -r -s -p "Clave WiFi de $SSID: " CLAVE; echo
LC_ALL=C bash -c '[[ "$1" =~ ^[[:print:]]{8,63}$ ]]' _ "$CLAVE" || { echo "clave inválida (8–63 caracteres ASCII, sin acentos/ñ); no se tocó la red"; exit 1; }
nmcli con delete "$CON" >/dev/null 2>&1 || true
nmcli con add type wifi ifname "$IFACE" con-name "$CON" ssid "$SSID" autoconnect yes \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$CLAVE" \
  connection.autoconnect-priority "$PRIO" connection.autoconnect-retries 0 connection.permissions "" \
  802-11-wireless.powersave 2 \
  ipv4.method auto ipv4.dhcp-hostname "$(hostname)" ipv6.method ignore >/dev/null
unset CLAVE
echo "perfil '$CON' guardado (prioridad $PRIO, hostname DHCP: $(hostname))"

# 3) cambio desacoplado con auto-reversión
PREV=$(nmcli -t -f NAME,DEVICE con show --active | awk -F: -v d="$IFACE" '$2==d{print $1; exit}')
# systemd-run: unidad transitoria fuera de la sesión SSH (con nohup moría al cerrarse `ssh -t`, 2026-12-10)
systemd-run --unit="unirse-droneops-$$" bash -c "
  sleep 2
  nmcli -w 40 con up '$CON'
  sleep 5
  if ping -c3 -W2 $GW >/dev/null 2>&1; then
    echo 'OK: en $SSID, gateway $GW responde' > /tmp/unirse_droneops_resultado.txt
  else
    echo 'FALLO: sin gateway $GW en $SSID. Regresando a: ${PREV:-(ninguna)}' > /tmp/unirse_droneops_resultado.txt
    [ -n '$PREV' ] && nmcli -w 40 con up '$PREV'
  fi
  ip -4 -br addr show $IFACE >> /tmp/unirse_droneops_resultado.txt 2>&1
" > /var/log/unirse_droneops.log 2>&1
echo "cambiando a '$SSID' en segundo plano (anterior: ${PREV:-ninguna}); resultado en ~15 s:"
echo "  cat /tmp/unirse_droneops_resultado.txt"
