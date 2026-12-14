#!/usr/bin/env bash
# Activa el hotspot DESACOPLADO y con auto-reversión. Úsalo cuando entras a la
# host por la misma WiFi que se va a convertir en hotspot (la sesión se corta).
#
#   sudo env SSID=host_environment bash activar_seguro.sh CLAVE [MINUTOS]
#
# Corre instalar_hotspot.sh en segundo plano. Si en MINUTOS (6 por defecto)
# nadie crea /tmp/hotspot_confirmado, apaga el hotspot, le quita el autoarranque
# y vuelve a la red WiFi anterior. Confirmar (desde un cliente del hotspot):
#   ssh USUARIO@10.42.0.1 'touch /tmp/hotspot_confirmado'
# Log: /var/log/hotspot_instalar.log
set -u
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
CLAVE=${1:?uso: activar_seguro.sh CLAVE [MINUTOS]}
MIN=${2:-6}
DIR=$(cd "$(dirname "$0")" && pwd)
PREV=$(nmcli -t -f NAME,TYPE con show --active | awk -F: '$2=="802-11-wireless" && $1!="robonet-ap"{print $1; exit}')
LOG=/var/log/hotspot_instalar.log
rm -f /tmp/hotspot_confirmado

nohup bash -c "
  sleep 3
  echo \"=== \$(date -Is) activando (anterior: ${PREV:-ninguna}, plazo $MIN min)\"
  bash '$DIR/instalar_hotspot.sh' '$CLAVE'
  for i in \$(seq $((MIN * 12))); do
    if [ -e /tmp/hotspot_confirmado ]; then echo \"\$(date -Is) confirmado: se queda el hotspot\"; exit 0; fi
    sleep 5
  done
  echo \"\$(date -Is) SIN confirmación: revirtiendo a '${PREV:-ninguna}'\"
  nmcli con modify robonet-ap connection.autoconnect no
  nmcli con down robonet-ap
  [ -n '$PREV' ] && nmcli -w 40 con up '$PREV'
  ip -4 -br addr
" >> "$LOG" 2>&1 &

echo "activando en segundo plano (anterior: ${PREV:-ninguna}); si estás por esta WiFi la sesión se corta."
echo "Confirma en < $MIN min con: touch /tmp/hotspot_confirmado   (log: $LOG)"
