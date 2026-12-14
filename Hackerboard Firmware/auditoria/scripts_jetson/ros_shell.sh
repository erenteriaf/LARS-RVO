#!/usr/bin/env bash
# Shell interactiva dentro del contenedor con ROS 2 Humble y el workspace listos.
exec docker exec -it rosdev bash -lc '
source /opt/ros/humble/install/setup.bash
[ -f /ws/install/setup.bash ] && source /ws/install/setup.bash
cd /ws
exec bash'
