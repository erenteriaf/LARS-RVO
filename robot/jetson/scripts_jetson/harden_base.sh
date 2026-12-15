#!/usr/bin/env bash
# Endurece la base de comunicacion Jetson <-> placa de motores. Correr con sudo.
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
echo "== 1/3 quitando a gpsd de encima del puerto de la placa de motores =="
# /lib/udev/rules.d/60-gpsd.rules linea 44 casa 10c4:ea60 (el CP210x) y lanza
# gpsdctl@, que le entrega el puerto a gpsd.
#
# La regla 99- que cancela eso (ENV{SYSTEMD_WANTS}="") la genera y escribe
# SOLO add_lidar_udev.sh, porque esa version cubre MCU + LIDAR. Este script
# ANTES tambien escribia /etc/udev/rules.d/99-diff-robot-mcu.rules pero solo
# con la regla del MCU, y como corria despues pisaba la version completa.
# No la volvemos a escribir aqui: si hace falta (re)generarla, correr aparte
# `sudo ./add_lidar_udev.sh` con MCU y LIDAR conectados.
if [ ! -e /etc/udev/rules.d/99-diff-robot-mcu.rules ]; then
    echo "   AVISO: no existe /etc/udev/rules.d/99-diff-robot-mcu.rules."
    echo "   Corre 'sudo ./add_lidar_udev.sh' (con MCU y LIDAR conectados) antes de continuar,"
    echo "   o gpsd puede quedarse con el puerto del LIDAR."
fi
systemctl stop gpsdctl@ttyUSB0.service 2>/dev/null
systemctl disable --now gpsd.socket gpsd.service 2>/dev/null
udevadm control --reload-rules && udevadm trigger --subsystem-match=tty
udevadm settle                        # sin esto el ls de abajo corre antes de tiempo
echo "   gpsd.socket: $(systemctl is-enabled gpsd.socket 2>/dev/null || echo deshabilitado)"
ls -l /dev/diff_robot_mcu 2>/dev/null || echo "   AVISO: symlink ausente (placa de motores desconectada?)"

echo "== 2/3 reloj: fake-hwclock para el arranque en frio =="
# El RTC de la Nano no tiene pila: tras un corte total arranca en 1970/1999 y
# los timestamps de ROS salen basura hasta que NTP sincroniza. fake-hwclock
# guarda la hora al apagar y la restaura al arrancar.
if dpkg -l fake-hwclock 2>/dev/null | grep -q "^ii"; then
    echo "   ya instalado"
else
    DEBIAN_FRONTEND=noninteractive apt-get install -y fake-hwclock >/dev/null 2>&1 \
        && echo "   instalado" || echo "   FALLO al instalar (revisa la red)"
fi
systemctl enable fake-hwclock 2>/dev/null
fake-hwclock save 2>/dev/null && echo "   hora guardada"

echo "== 3/3 servicios de arranque =="
install -m 755 /home/swarm01/svc/diff-robot-agent /usr/local/sbin/diff-robot-agent
install -m 755 /home/swarm01/svc/diff-robot-gui   /usr/local/sbin/diff-robot-gui
install -m 644 /home/swarm01/svc/diff-robot-agent.service /etc/systemd/system/
install -m 644 /home/swarm01/svc/diff-robot-gui.service   /etc/systemd/system/
systemctl daemon-reload
systemctl enable diff-robot-agent.service diff-robot-gui.service >/dev/null 2>&1
echo "   habilitados para el arranque"

echo
echo "LISTO. Arranca los servicios con:"
echo "  sudo systemctl restart diff-robot-agent diff-robot-gui"
