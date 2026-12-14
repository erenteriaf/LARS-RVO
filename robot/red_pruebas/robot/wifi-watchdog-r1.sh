#!/bin/bash
# Vigilante WiFi multi-red de la Jetson (robot1 / swarm01). Lo corre
# wifi-watchdog.timer cada 20 s como root.
#
# Reemplaza al vigilante "solo Tec" (setup_wifi_robust.sh, 14 oct 2026), que
# forzaba `nmcli con up Tec` siempre que el robot no estuviera en Tec y por eso
# lo dejaba sin red en casa.
#
# Regla:
#  1. Sano = wlan0 conectado a una red de KNOWN y el gateway responde -> nada.
#  2. Activación en curso (connecting) -> esperar hasta MAX_WAIT ejecuciones
#     (la autenticación 802.1X del Tec tarda) antes de intervenir.
#  3. Si no está sano: escanear y conectar a la primera red de KNOWN que se vea
#     con señal >= MIN_SIGNAL (orden de KNOWN = preferencia).
#  4. Si no se ve ninguna red conocida: no forzar nada (NetworkManager sigue
#     intentando por su cuenta con autoconnect).
#
# Prueba sin tocar la red:  DRY_RUN=1 bash wifi-watchdog.sh
#   (con TEST_STATE="wlan0:disconnected:" y TEST_VISIBLE="Tec:70" se simula)

KNOWN=("host_environment")   # sólo la red de pruebas (2026-11-11)
MIN_SIGNAL=20
MAX_WAIT=3                        # 3 x 20 s = 60 s de gracia a una activación
IFACE=wlan0
LOG=/var/log/wifi-watchdog.log
WAITF=${WAITF:-/run/wifi-watchdog.wait}
DRY=${DRY_RUN:-0}
# Para R1 en la arena: confirmar pérdida en tres ejecuciones del timer.
GWFAIL=${GWFAIL:-/run/wifi-watchdog-r1.gateway-failures}

log() {
  if [ "$DRY" = 1 ]; then echo "[simulación] $*"; else echo "$(date '+%F %T') $*" >> "$LOG"; fi
}
is_known() { local c; for c in "${KNOWN[@]}"; do [ "$c" = "$1" ] && return 0; done; return 1; }

STATE=${TEST_STATE:-$(nmcli -t -f DEVICE,STATE,CONNECTION dev | grep "^$IFACE:")}
DEVSTATE=$(echo "$STATE" | cut -d: -f2)
CONN=$(echo "$STATE" | cut -d: -f3-)
GW=$(ip -4 route show default dev "$IFACE" 2>/dev/null | awk '{print $3}' | head -1)
IP=$(ip -4 -br addr show "$IFACE" 2>/dev/null | awk '{print $3}')
[ "$DRY" = 1 ] || echo "$IP" > /run/wifi_ip

# No arrastrar fallos entre conexiones ni entre fases de asociación.
if [ "$DEVSTATE" != connected ] || [ "$CONN" != host_environment ]; then
  [ "$DRY" = 1 ] || rm -f "$GWFAIL"
fi

# 1. sano
if [ "$DEVSTATE" = connected ] && is_known "$CONN" && [ -n "$GW" ]; then
  for _ in 1 2 3; do
    if ping -c1 -W2 -I "$IFACE" "$GW" >/dev/null 2>&1; then
      [ "$DRY" = 1 ] || rm -f "$GWFAIL" "$WAITF"
      [ "$DRY" = 1 ] && log "sano: conectado a '$CONN' ($IP), gateway $GW responde"
      exit 0
    fi
    sleep 1
  done
  if [ "$CONN" = host_environment ]; then
    n=0
    if [ -r "$GWFAIL" ]; then read -r n < "$GWFAIL"; fi
    case "$n" in 0|1|2) ;; *) n=0 ;; esac
    n=$((n + 1))
    if [ "$n" -lt 3 ]; then
      [ "$DRY" = 1 ] || echo "$n" > "$GWFAIL"
      log "gateway sin respuesta ($n/3 ejecuciones); conservo asociación con $CONN"
      exit 0
    fi
    [ "$DRY" = 1 ] || rm -f "$GWFAIL"
  fi
  log "conectado a '$CONN' pero el gateway $GW no responde"
fi

# 2. activación en curso: darle tiempo
case "$DEVSTATE" in
  connecting*|prepare|config|need-auth|ip-config|ip-check|secondaries)
    n=$(cat "$WAITF" 2>/dev/null || echo 0)
    if [ "$n" -lt "$MAX_WAIT" ]; then
      [ "$DRY" = 1 ] || echo $((n + 1)) > "$WAITF"
      log "activación en curso ($STATE), espera $((n + 1))/$MAX_WAIT"
      exit 0
    fi
    ;;
esac
rm -f "$WAITF" 2>/dev/null

# 3. elegir red visible
if [ -n "${TEST_VISIBLE:-}" ]; then
  VISIBLE=$(echo "$TEST_VISIBLE" | tr ' ' '\n')
else
  nmcli dev wifi rescan ifname "$IFACE" >/dev/null 2>&1
  VISIBLE=$(nmcli -t -f SSID,SIGNAL dev wifi list ifname "$IFACE" 2>/dev/null)
fi
TARGET=""
for c in "${KNOWN[@]}"; do
  best=$(echo "$VISIBLE" | awk -F: -v s="$c" '$1==s && $NF+0>m {m=$NF+0} END {print m+0}')
  if [ "$best" -ge "$MIN_SIGNAL" ]; then TARGET=$c; break; fi
done

# 4. nada conocido a la vista
if [ -z "$TARGET" ]; then
  log "sin conexión sana ($STATE) y ninguna red conocida visible con señal >= $MIN_SIGNAL; no se fuerza nada"
  exit 0
fi

log "sin conexión sana (estado='$STATE' gw='$GW' ip='$IP'): conectando a '$TARGET'"
if [ "$DRY" = 1 ]; then
  log "(no se ejecuta) nmcli -w 40 con up '$TARGET'"
else
  nmcli -w 40 con up "$TARGET" >> "$LOG" 2>&1
  log "tras conectar: $(ip -4 -br addr show "$IFACE" | awk '{print $3}')"
fi
