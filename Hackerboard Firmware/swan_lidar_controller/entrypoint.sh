#!/bin/bash
# Contenedor Humble. No comandos de motores de ruedas ni acceso al puerto MCU.
set -e
source /opt/ros/humble/install/setup.bash
[ ! -f /opt/robot_ws/install/setup.bash ] || source /opt/robot_ws/install/setup.bash
if [ "$MODE" = slam ]; then source /opt/slam_ws/install/setup.bash; fi
pids=()
cleanup() {
  trap - INT TERM
  if [ ${#pids[@]} -gt 0 ]; then kill "${pids[@]}" 2>/dev/null || true; wait || true; fi
}
trap 'cleanup; exit 0' INT TERM
# Comprobación antes del nodo; cada apertura pertenece a un único proceso secuencial.
python3 -u /controller/preflight.py &
pids=($!)
wait "${pids[0]}"
pids=()
NS=(-r "__ns:=/$ROBOT" -r "/tf:=/$ROBOT/tf" -r "/tf_static:=/$ROBOT/tf_static")
python3 -u /controller/driver/lidar_nodo.py --ros-args "${NS[@]}" \
  -p serial_port:=/dev/rplidar -p frame_id:=laser &
pids+=($!)
if [ "$MODE" = slam ]; then
  sed '0,/^slam_toolbox:/s//\/**:/' /controller/config/slam_toolbox_params.yaml > /tmp/slam_params.yaml
  ros2 run tf2_ros static_transform_publisher --x 0 --y 0 --z "$LASER_Z" \
    --yaw "$LASER_YAW" --pitch 0 --roll 0 --frame-id base_link --child-frame-id laser \
    --ros-args "${NS[@]}" &
  pids+=($!)
  python3 /controller/config/odom_tf_bridge.py --ros-args "${NS[@]}" -r "odom:=$ODOM_TOPIC" &
  pids+=($!)
  ros2 run slam_toolbox async_slam_toolbox_node --ros-args "${NS[@]}" \
    -r "/map:=/$ROBOT/map" -r "/map_metadata:=/$ROBOT/map_metadata" \
    --params-file /tmp/slam_params.yaml &
  pids+=($!)
fi
set +e
wait -n
rc=$?
echo "Nodo terminado ($rc); supervisor recibirá fallo."
cleanup
exit 1
