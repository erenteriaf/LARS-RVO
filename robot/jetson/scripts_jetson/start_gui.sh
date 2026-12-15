#!/usr/bin/env bash
# Levanta el agente micro-ROS y la consola de diagnostico.
# Idempotente: mata lo anterior y vuelve a arrancar.
set -uo pipefail

if ! docker ps --format '{{.Names}}' | grep -qx rosdev; then
    echo "El contenedor rosdev no corre. Arrancandolo..."
    docker start rosdev || { echo "ERROR: no existe rosdev"; exit 1; }
    sleep 3
fi

if [ ! -e /dev/diff_robot_mcu ]; then
    echo "AVISO: /dev/diff_robot_mcu no existe -- la placa de motores no esta conectada."
    echo "       La consola va a levantar igual, pero sin telemetria."
fi

echo "== deteniendo instancias previas =="
docker exec rosdev bash -lc "pkill -9 -f micro_ros_agent; pkill -9 -f robot_gui" 2>/dev/null
sleep 2

echo "== agente micro-ROS =="
docker exec -d rosdev bash -lc "
source /opt/ros/humble/install/setup.bash
source /ws/install/setup.bash
ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/diff_robot_mcu -b 921600 -v4 > /tmp/agent.log 2>&1
"
sleep 8
if docker exec rosdev grep -q 'session established' /tmp/agent.log 2>/dev/null; then
    echo "   sesion con la placa de motores establecida"
else
    echo "   AVISO: sin sesion; revisa el cable y la alimentacion"
fi

echo "== consola de diagnostico =="
docker exec -d rosdev bash -lc "
source /opt/ros/humble/install/setup.bash
source /ws/install/setup.bash
python3 /ws/robot_gui.py > /tmp/gui.log 2>&1
"
sleep 5

IP=$(ip -4 addr show wlan0 2>/dev/null | grep -oP '(?<=inet )[0-9.]+' | head -1)
python3 - "$IP" <<'PY'
import json, sys, urllib.request
try:
    d = json.loads(urllib.request.urlopen("http://127.0.0.1:8080/api/telemetry", timeout=6).read())
    s = d.get("status", {})
    print("   servidor OK | enlace=%s enabled=%s stall=(%s,%s)"
          % (d["link"], s.get("enabled"), s.get("stall_l"), s.get("stall_r")))
except Exception as e:
    print("   ERROR: el servidor no responde:", e)
    sys.exit(1)
print()
print("   ABRE EN TU NAVEGADOR:  http://%s:8080" % (sys.argv[1] or "192.168.100.240"))
PY
