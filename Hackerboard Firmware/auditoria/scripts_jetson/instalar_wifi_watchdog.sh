#!/bin/bash
# Instala el vigilante WiFi multi-red en la Jetson. Correr con sudo:
#   sudo bash ~/wifi_setup/instalar_wifi_watchdog.sh
# Respalda el vigilante anterior (solo Tec) la primera vez.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
cd "$(dirname "$0")"

BAK=/usr/local/bin/wifi-watchdog.sh.solo-tec.bak
[ -e "$BAK" ] || cp -p /usr/local/bin/wifi-watchdog.sh "$BAK"
install -m 755 wifi-watchdog.sh /usr/local/bin/wifi-watchdog.sh

sed -i 's/^Description=.*/Description=Vigilante WiFi multi-red (casa y Tec)/' /etc/systemd/system/wifi-watchdog.service
sed -i 's/^Description=.*/Description=Ejecuta el vigilante WiFi multi-red cada 20 s/' /etc/systemd/system/wifi-watchdog.timer

# Perfil de casa igual de robusto que el de Tec (reintentos infinitos, sin ahorro de energía).
nmcli con modify Totalplay-25B6 connection.autoconnect yes connection.autoconnect-retries 0 802-11-wireless.powersave 2

systemctl daemon-reload
systemctl enable --now wifi-watchdog.timer
/usr/local/bin/wifi-watchdog.sh
echo "timer: $(systemctl is-active wifi-watchdog.timer) | respaldo: $BAK"
echo "estado: $(nmcli -t -f DEVICE,STATE,CONNECTION dev | grep '^wlan0:')"
