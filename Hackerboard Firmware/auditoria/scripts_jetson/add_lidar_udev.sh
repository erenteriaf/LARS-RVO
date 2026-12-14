#!/usr/bin/env bash
# Detecta el LIDAR y le da nombre estable. Correr con sudo, con AMBOS conectados.
# Ambos son CP210x (10c4:ea60); el MCU ya se conoce por su serial, asi que el
# otro CP210x es el LIDAR por descarte.
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
MCU=7289599d54e7ed118171646262c613ac
RULES=/etc/udev/rules.d/99-diff-robot-mcu.rules

LIDAR=""
for d in /dev/ttyUSB*; do
    [ -e "$d" ] || continue
    S=$(udevadm info -q property -n "$d" 2>/dev/null | sed -n 's/^ID_SERIAL_SHORT=//p')
    V=$(udevadm info -q property -n "$d" 2>/dev/null | sed -n 's/^ID_VENDOR_ID=//p')
    echo "  $d  vendor=$V  serial=$S"
    [ "$S" = "$MCU" ] && continue
    [ -n "$S" ] && LIDAR="$S"
done

if [ -z "$LIDAR" ]; then
    echo "ERROR: no encontre un segundo CP210x. Esta conectado el LIDAR?"
    exit 1
fi
echo "LIDAR detectado: serial $LIDAR"
# AVISO (solo comentario, sin cambio de comportamiento): en el RPLIDAR A1M8 el
# modulo CP210x suele traer de fabrica el serial generico "0001" (no es unico
# por unidad). La regla funciona hoy porque es el UNICO CP210x que no es el
# MCU, pero si se reemplaza el hardware por otra unidad con el mismo "0001" la
# regla lo seguira aceptando igual -- no hay forma de distinguir por serial
# entre dos LIDAR con ese valor de fabrica. Si algun dia hace falta distinguir
# entre dos unidades reales, habria que matchear por ruta USB (KERNELS/ruta
# fisica del puerto) en vez de por ATTRS{serial}; eso es mas fragil ante
# cambios de puerto/hub, asi que deliberadamente NO se hace aqui.

# ENV{SYSTEMD_WANTS}="" cancela gpsdctl@: /lib/udev/rules.d/60-gpsd.rules casa
# 10c4:ea60 y le entregaba el puerto a gpsd.
{
  echo '# Generado por add_lidar_udev.sh'
  echo "SUBSYSTEM==\"tty\", ATTRS{idVendor}==\"10c4\", ATTRS{idProduct}==\"ea60\", ATTRS{serial}==\"$MCU\", SYMLINK+=\"diff_robot_mcu\", MODE=\"0660\", GROUP=\"dialout\", ENV{SYSTEMD_WANTS}=\"\""
  echo "SUBSYSTEM==\"tty\", ATTRS{idVendor}==\"10c4\", ATTRS{idProduct}==\"ea60\", ATTRS{serial}==\"$LIDAR\", SYMLINK+=\"diff_robot_lidar\", MODE=\"0660\", GROUP=\"dialout\", ENV{SYSTEMD_WANTS}=\"\""
} > "$RULES"

udevadm control --reload-rules && udevadm trigger --subsystem-match=tty
udevadm settle
echo
cat "$RULES"
echo
ls -l /dev/diff_robot_* 2>/dev/null || echo "AVISO: symlinks ausentes"
