#!/usr/bin/env bash
# Rebuild limpio de micro_ros_agent + sllidar_ros2 + diff_robot_bringup.
# Salida en vivo para poder ver el avance. -j1 a proposito: -j2 tumbo la placa.
set -uo pipefail

echo "== 1/3 revisando acceso a docker =="
if ! docker info >/dev/null 2>&1; then
    echo "ERROR: no puedo hablar con el demonio de docker."
    echo "Si esta terminal se abrio ANTES de que agregaramos swarm01 al grupo docker,"
    echo "el grupo no aplica aqui. Cierra sesion y vuelve a entrar, o corre:  newgrp docker"
    exit 1
fi

if ! docker ps --format '{{.Names}}' | grep -qx rosdev; then
    echo "El contenedor rosdev no esta corriendo. Intentando arrancarlo..."
    docker start rosdev || { echo "ERROR: no existe el contenedor rosdev."; exit 1; }
fi
echo "   docker OK, contenedor rosdev corriendo"

echo "== 2/3 limpiando estado inconsistente del build anterior =="
echo "   (borra build/ install/ log/; /ws/src NO se toca)"
docker exec rosdev bash -lc 'cd /ws && rm -rf build install log' || exit 1
echo "   limpio"

echo "== 3/3 compilando (esto es lo largo; Ctrl-C para abortar) =="
docker exec -it rosdev bash -lc '
source /opt/ros/humble/install/setup.bash
cd /ws
MAKEFLAGS=-j1 colcon build \
    --parallel-workers 1 \
    --packages-up-to micro_ros_agent diff_robot_bringup sllidar_ros2 \
    --cmake-args -DCMAKE_BUILD_TYPE=Release \
    --event-handlers console_direct+
'
rc=$?
echo
if [ $rc -eq 0 ]; then
    echo "=== BUILD OK ==="
    docker exec rosdev bash -lc 'ls -1 /ws/install/micro_ros_agent/lib/micro_ros_agent/ 2>/dev/null' \
        && echo "ejecutable del agente presente"
else
    echo "=== BUILD FALLO (codigo $rc) ==="
    echo "Si la placa se reinicio durante el build, el problema es de alimentacion, no del codigo."
fi
exit $rc
