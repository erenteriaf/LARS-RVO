#!/usr/bin/env bash
# Reconexion por la via REAL: mata el agente y deja que systemd lo reviva.
# No lanza agentes propios: eso causaba dos lectores sobre el mismo serial.
set -uo pipefail
CYCLES=${1:-4}

echo "== limpieza: matando TODOS los agentes; systemd dejara exactamente uno =="
docker exec rosdev bash -lc "pkill -9 -f micro_ros_agent; pkill -9 -f recon_monitor" 2>/dev/null
sleep 12
N=$(docker exec rosdev ps -eo comm 2>/dev/null | grep -c "^micro_ros_agent$")
echo "   agentes vivos: $N (debe ser 1)"
[ "$N" = "1" ] || { echo "   ABORTO: se esperaba exactamente 1"; exit 1; }
sleep 6

echo "== monitor de recepcion =="
docker exec rosdev bash -lc "rm -f /tmp/recon_rx.log" 2>/dev/null
docker exec -d rosdev bash -lc "python3 /ws/recon_monitor.py 220"
sleep 5
BASE=$(docker exec rosdev bash -c 'wc -l < /tmp/recon_rx.log' 2>/dev/null || echo 0)
echo "   linea base: $BASE muestras en 5 s"
[ "${BASE:-0}" -gt 50 ] || { echo "   ABORTO: no llega telemetria antes de empezar"; exit 1; }

: > /tmp/recon_events.txt
for i in $(seq 1 "$CYCLES"); do
  T=$(date +%s.%N)
  docker exec rosdev bash -lc "pkill -9 -f micro_ros_agent" 2>/dev/null
  echo "$i $T" >> /tmp/recon_events.txt
  echo "-- ciclo $i: agente eliminado en $T; systemd debe revivirlo --"
  sleep 25
done

docker exec rosdev bash -lc "pkill -9 -f recon_monitor" 2>/dev/null
sleep 2
docker exec rosdev bash -c "cat /tmp/recon_rx.log" > /tmp/recon_rx_host.log 2>/dev/null
echo "== muestras recibidas: $(wc -l < /tmp/recon_rx_host.log) =="

python3 - <<'PY'
ts = [float(l) for l in open('/tmp/recon_rx_host.log') if l.strip()]
ev = [(int(a), float(b)) for a, b in
      (l.split() for l in open('/tmp/recon_events.txt') if l.strip())]
if not ts:
    print('sin muestras')
    raise SystemExit
print('\n=== RECUPERACION TRAS CADA CAIDA ===')
print('ciclo | ultimo msg antes | primer msg despues | HUECO')
for i, kt in ev:
    before = [t for t in ts if t <= kt]
    after = [t for t in ts if t > kt]
    if not after:
        print('%5d | %16.2f | %18s | NO SE RECUPERO' % (i, before[-1] if before else 0, '-'))
        continue
    gap = after[0] - (before[-1] if before else kt)
    print('%5d | %16.2f | %18.2f | %.2f s' % (i, before[-1] if before else 0, after[0], gap))
# tasa estable al final
tail = [t for t in ts if t > ts[-1] - 10]
if len(tail) > 1:
    print('\ntasa final: %.2f Hz sobre %d muestras' % (len(tail) / (tail[-1] - tail[0]), len(tail)))
PY
