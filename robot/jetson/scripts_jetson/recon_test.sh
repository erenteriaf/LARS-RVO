#!/usr/bin/env bash
# Prueba de reconexion: mata el agente N veces y mide cuanto tarda en volver
# el flujo de /wheel_states. Es el escenario que systemd Restart=always cubre.
#
# OBSOLETO -- NO USAR. Esta version lanza su propio agente micro-ROS
# (funcion start_agent) ademas del que systemd ya supervisa, lo que produce
# DOS lectores sobre el mismo /dev/diff_robot_mcu y contamina las mediciones.
# Su sucesor, recon_test2.sh, corrige esto: no lanza agentes propios, solo
# mata el que systemd tiene vivo y deja que Restart=always lo reviva.
# Usa recon_test2.sh en su lugar.
echo "OBSOLETO: recon_test.sh lanza un agente micro-ROS propio y duplica" >&2
echo "el lector sobre el serial. Usa recon_test2.sh." >&2
exit 1

set -uo pipefail
CYCLES=${1:-4}

start_agent() {
  docker exec -d rosdev bash -lc "
    source /opt/ros/humble/install/setup.bash
    [ -f /ws/install/setup.bash ] && source /ws/install/setup.bash
    ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/diff_robot_mcu -b 921600 -v4 >> /tmp/agent.log 2>&1"
}

docker exec rosdev bash -lc "pkill -9 -f micro_ros_agent; pkill -9 -f recon_monitor; rm -f /tmp/agent.log /tmp/recon_rx.log" 2>/dev/null
sleep 2

echo "== monitor de recepcion arriba =="
docker exec -d rosdev bash -lc "
  source /opt/ros/humble/install/setup.bash
  [ -f /ws/install/setup.bash ] && source /ws/install/setup.bash
  python3 /ws/recon_monitor.py 200"
sleep 3

echo "== agente inicial =="
start_agent
sleep 10

: > /tmp/recon_events.txt
for i in $(seq 1 "$CYCLES"); do
  echo "-- ciclo $i: matando el agente --"
  KILL=$(date +%s.%N)
  docker exec rosdev bash -lc "pkill -9 -f micro_ros_agent" 2>/dev/null
  sleep 3
  UP=$(date +%s.%N)
  start_agent
  echo "$i $KILL $UP" >> /tmp/recon_events.txt
  sleep 14                      # margen para que reconecte y estabilice
done

docker exec rosdev bash -lc "pkill -9 -f recon_monitor" 2>/dev/null
sleep 1
docker exec rosdev cat /tmp/recon_rx.log > /tmp/recon_rx.log 2>/dev/null
echo "== datos crudos listos =="
wc -l < /tmp/recon_rx.log
