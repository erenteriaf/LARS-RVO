#!/bin/bash
# Crea (o reemplaza) el perfil WiFi "Tec" en una Jetson del proyecto y lo conecta.
# Sirve para cualquier robot nuevo. Correr EN LA JETSON con sudo, de forma interactiva:
#   sudo bash ~/wifi_setup/conectar_tec.sh
#
# "Tec" es WPA2-Enterprise: PEAP + MSCHAPv2, sin certificado de CA (igual que el perfil
# de la laptop del proyecto). Pide usuario y contraseña institucionales sin mostrarlos y
# escribe el perfil directo como archivo de NetworkManager con permisos 600 (root), para
# que la contraseña no aparezca en la lista de procesos. Es como NetworkManager guarda
# cualquier perfil con contraseña.
#
# No toca otros perfiles. Prioridad de autoconexión 5: un perfil de casa con prioridad
# mayor sigue ganando cuando ambas redes están a la vista.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
DIR=/etc/NetworkManager/system-connections
FILE="$DIR/Tec"
IFACE=${IFACE:-wlan0}

echo "Redes visibles con 'Tec':"
nmcli -t -f SSID,SIGNAL dev wifi list ifname "$IFACE" 2>/dev/null | grep -E '^Tec:' || echo "  (no se ve 'Tec' ahora; el perfil se crea igual)"

read -r -p "Usuario institucional (p.ej. A0xxxxxxx@tec.mx): " IDENT
read -r -s -p "Contraseña: " PASS; echo
[ -n "$IDENT" ] && [ -n "$PASS" ] || { echo "usuario o contraseña vacíos"; exit 1; }

# escapar para keyfile de GLib: barra invertida primero
esc() { local s=${1//\\/\\\\}; printf '%s' "$s"; }

# respaldar perfiles "Tec" previos (con cualquier nombre de archivo) y quitarlos
for f in $(grep -l -x 'id=Tec' "$DIR"/* 2>/dev/null || true); do
  cp -p "$f" "/root/$(basename "$f").respaldo.$(date +%Y%m%d%H%M%S)"
  rm -f "$f"
  echo "perfil anterior respaldado en /root/ y reemplazado: $f"
done

UUID=$(cat /proc/sys/kernel/random/uuid)
umask 077
cat > "$FILE" <<EOF
[connection]
id=Tec
uuid=$UUID
type=wifi
autoconnect=true
autoconnect-priority=5
autoconnect-retries=0
permissions=

[wifi]
mode=infrastructure
ssid=Tec
powersave=2

[wifi-security]
key-mgmt=wpa-eap

[802-1x]
eap=peap;
identity=$(esc "$IDENT")
password=$(esc "$PASS")
phase2-auth=mschapv2

[ipv4]
method=auto

[ipv6]
method=auto
EOF
unset PASS
chmod 600 "$FILE"
nmcli con reload
echo "perfil creado: $FILE (600, root)"

echo "conectando..."
if nmcli -w 60 con up Tec; then
  sleep 3
  echo "conectado: $(ip -4 -br addr show "$IFACE" | awk '{print $3}')"
else
  echo "no se pudo conectar; revisa usuario/contraseña o si 'Tec' está a la vista"
  exit 1
fi
