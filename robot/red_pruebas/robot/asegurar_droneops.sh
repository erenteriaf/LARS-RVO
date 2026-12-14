#!/usr/bin/env bash
# En el ROBOT (2026-12-10). robot1 arrancó con batería, veía DroneOps y NetworkManager nunca intentó conectarse (wlan0 desconectado
# 27 min). Este script:
#   1. conecta DroneOps ya (el perfil lo dejó unirse_droneops.sh) y comprueba el gateway;
#   2. deja un guardián para los arranques siguientes:
#      - si existe el vigilante multi-red (/usr/local/bin/wifi-watchdog.sh, timer cada 20 s): agrega "DroneOps" a su KNOWN después de
#        host_environment (respaldo .antes-droneops.bak). Así, si wlan0 queda sin red sana, él hace `nmcli con up DroneOps`;
#      - si no existe: instala swan-droneops-guardian.{service,timer} (cada 20 s; si wlan0 está "disconnected" y DroneOps se ve,
#        `nmcli con up DroneOps`). No toca una conexión activa.
#   sudo bash ~/asegurar_droneops.sh
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
CON=DroneOps; GW=192.168.50.1; IFACE=wlan0
nmcli -t -f NAME con show | grep -qx "$CON" || { echo "no existe el perfil $CON (corre unirse_droneops.sh)"; exit 1; }

WD=/usr/local/bin/wifi-watchdog.sh
if [ -f "$WD" ] && grep -q '^KNOWN=(' "$WD"; then
  if grep -q "^KNOWN=(.*\"$CON\"" "$WD"; then
    echo "vigilante: ya conoce $CON"
  else
    cp -p "$WD" "$WD.antes-droneops.bak"
    sed -i "s/^KNOWN=(\([^)]*\))/KNOWN=(\1 \"$CON\")/" "$WD"
    echo "vigilante: $(grep '^KNOWN=' "$WD")"
  fi
else
  cat > /usr/local/bin/swan-droneops-guardian.sh <<EOF
#!/bin/bash
# swan-droneops-guardian (2026-12-10): si $IFACE está desconectado y $CON se ve, lo conecta. No toca una conexión activa.
nmcli -t -f DEVICE,STATE dev | grep -qx "$IFACE:disconnected" || exit 0
nmcli dev wifi rescan ifname $IFACE >/dev/null 2>&1; sleep 3
nmcli -t -f SSID dev wifi list ifname $IFACE 2>/dev/null | grep -qx "$CON" || exit 0
logger -t swan-droneops-guardian "wlan0 desconectado con $CON a la vista: nmcli con up $CON"
nmcli -w 40 con up "$CON" >/dev/null 2>&1
EOF
  chmod 755 /usr/local/bin/swan-droneops-guardian.sh
  cat > /etc/systemd/system/swan-droneops-guardian.service <<'EOF'
[Unit]
Description=SWAN guardian: reconecta DroneOps si wlan0 queda desconectado
[Service]
Type=oneshot
ExecStart=/usr/local/bin/swan-droneops-guardian.sh
EOF
  cat > /etc/systemd/system/swan-droneops-guardian.timer <<'EOF'
[Unit]
Description=SWAN guardian DroneOps cada 20 s
[Timer]
OnBootSec=30
OnUnitActiveSec=20
[Install]
WantedBy=timers.target
EOF
  systemctl daemon-reload && systemctl enable --now swan-droneops-guardian.timer >/dev/null 2>&1
  echo "guardián: $(systemctl is-active swan-droneops-guardian.timer)"
fi

if nmcli -t -f DEVICE,STATE,CONNECTION dev | grep -qx "$IFACE:connected:$CON"; then
  echo "ya conectado a $CON"
else
  nmcli -w 40 con up "$CON"
fi
sleep 3
ip -4 -br addr show "$IFACE"
if ping -c3 -W2 "$GW" >/dev/null 2>&1; then echo "OK: en $CON, gateway $GW responde"; else echo "FALLO: sin gateway $GW"; fi
