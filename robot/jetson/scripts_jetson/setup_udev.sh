#!/usr/bin/env bash
# Detecta los seriales del RPLIDAR y de la placa de motores e instala las reglas udev.
# Ambos son CP210x (10c4:ea60), asi que hay que conectarlos DE UNO EN UNO.
#
# OBSOLETO -- NO USAR. Escribe /etc/udev/rules.d/99-diff-robot.rules (archivo
# DISTINTO al que usan el resto de los scripts) y SIN ENV{SYSTEMD_WANTS}="",
# asi que gpsd se puede quedar con el puerto del LIDAR (ver 60-gpsd.rules).
# El script correcto es add_lidar_udev.sh: escribe 99-diff-robot-mcu.rules
# (MCU + LIDAR) con SYSTEMD_WANTS vacio, que es el archivo que harden_base.sh
# y el resto de la infraestructura esperan.
echo "OBSOLETO: setup_udev.sh escribe un archivo de reglas distinto y sin" >&2
echo "ENV{SYSTEMD_WANTS}=\"\", por lo que gpsd puede robarse el puerto. Usa add_lidar_udev.sh." >&2
exit 1

set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }

serial_de_unico_tty() {
    local n devs
    devs=(/dev/ttyUSB*)
    n=${#devs[@]}
    [ -e "${devs[0]}" ] || { echo "ERR:ninguno"; return; }
    [ "$n" -eq 1 ] || { echo "ERR:$n conectados"; return; }
    udevadm info -a -n "${devs[0]}" 2>/dev/null \
        | grep -m1 '{serial}' | sed 's/.*=="\(.*\)"/\1/'
}

leer_uno() {
    local etiqueta="$1" s
    while true; do
        read -rp ">>> Conecta SOLO $etiqueta y presiona Enter (Ctrl-C para abortar): " _
        sleep 2
        s=$(serial_de_unico_tty)
        case "$s" in
            ERR:ninguno) echo "    No veo ningun /dev/ttyUSB*. Revisa el cable (debe ser de datos)." ;;
            ERR:*)       echo "    Hay ${s#ERR:}. Desconecta el otro y reintenta." ;;
            "")          echo "    El dispositivo no expone numero de serie." ;;
            *)           echo "    serial = $s"; printf '%s' "$s"; return 0 ;;
        esac
    done
}

echo "=== Deteccion de seriales ==="
LIDAR_SERIAL=$(leer_uno "el RPLIDAR A1M8" | tail -1)
MCU_SERIAL=$(leer_uno "la placa de motores ESP32" | tail -1)

if [ "$LIDAR_SERIAL" = "$MCU_SERIAL" ]; then
    echo "ERROR: ambos reportan el mismo serial ($LIDAR_SERIAL)."
    echo "No se pueden distinguir por serial; habria que usar la ruta del puerto USB."
    exit 1
fi

cat > /etc/udev/rules.d/99-diff-robot.rules <<RULES
# Generado por setup_udev.sh -- seriales detectados en esta placa.
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", ATTRS{serial}=="$LIDAR_SERIAL", SYMLINK+="diff_robot_lidar", MODE="0660", GROUP="dialout"
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", ATTRS{serial}=="$MCU_SERIAL", SYMLINK+="diff_robot_mcu", MODE="0660", GROUP="dialout"
RULES

udevadm control --reload-rules && udevadm trigger
echo
echo "Reglas instaladas. Conecta AMBOS dispositivos y verifica con:"
echo "  ls -l /dev/diff_robot_*"
