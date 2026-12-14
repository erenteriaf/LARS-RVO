#!/usr/bin/env bash
# Lanza el bringup dentro del contenedor. SLAM va apagado por defecto:
# no esta compilado en esta placa (2 GB de RAM, sin binarios humble para bionic).
# Pasa argumentos extra tal cual, p.ej: ./run_bringup.sh use_lidar:=false
set -uo pipefail
ARGS="$*"
exec docker exec -it rosdev bash -lc "
source /opt/ros/humble/install/setup.bash
source /ws/install/setup.bash
ros2 launch diff_robot_bringup bringup.launch.py use_slam:=false $ARGS
"
