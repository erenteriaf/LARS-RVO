#!/usr/bin/env bash
# [V14] COPIA de despliegue_v12d/relevo.sh: relevo ROS 2 Humble de UN robot (contenedor ros:humble-ros-base; NUNCA Jazzy contra los
# robots). Sólo cambian el directorio montado (despliegue_v14), el nombre del contenedor y el protocolo (v14-despliegue-1, vmax <= 0.30).
#   ./relevo.sh robot1 47811 --vmax 0.20 --wmax 1.2 --odom-topic /odom --cmd-topic /cmd_vel   # robot1: odom y cmd_vel sin namespace
#   ./relevo.sh robot2 47812 --vmax 0.20 --wmax 1.2                                          # robot2: todo bajo /robot2
# PEERS="10.42.0.11 10.42.0.12" ./relevo.sh ...  (red de la Orin sin multicast hacia la laptop). Puerto de ALTO = puerto + 1000.
# --vmax/--wmax deben ser IGUALES a los del controlador (el saludo lo exige). Ctrl-C o SIGTERM: ceros y cierre ordenado.
set -euo pipefail
cd "$(dirname "$0")"
ROBOT=${1:?robot}; PUERTO=${2:?puerto}; shift 2
HUMBLE=ros@sha256:d9bcf2e6f72df127fdee07048c2e87b1b4b9a59a74af0592f4489fc2844aa855   # ros:humble-ros-base (el mismo del visor)
NOMBRE=v14_relevo_$ROBOT
ESTADO=$(docker ps -a --filter "name=^/${NOMBRE}\$" --format '{{.State}}' || true)
if [ "$ESTADO" = "running" ]; then
  echo "ya hay un relevo $NOMBRE corriendo: detenlo primero (Ctrl-C en su terminal o ./alto.sh y luego docker stop $NOMBRE)" >&2
  exit 1
elif [ -n "$ESTADO" ]; then
  docker rm "$NOMBRE" >/dev/null                      # contenedor ya detenido: no hay proceso que parar
fi
DDS=()
if [ -n "${PEERS:-}" ]; then
  PROF=$(mktemp /tmp/v14_peers.XXXXXX.xml)
  {
    echo '<?xml version="1.0" encoding="UTF-8" ?>'
    echo '<profiles xmlns="http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles">'
    echo '  <transport_descriptors><transport_descriptor><transport_id>udp_peers</transport_id><type>UDPv4</type><maxInitialPeersRange>32</maxInitialPeersRange></transport_descriptor></transport_descriptors>'
    echo '  <participant profile_name="peers" is_default_profile="true"><rtps>'
    echo '    <userTransports><transport_id>udp_peers</transport_id></userTransports><useBuiltinTransports>false</useBuiltinTransports>'
    echo '    <builtin><initialPeersList>'
    for ip in $PEERS; do echo "      <locator><udpv4><address>$ip</address></udpv4></locator>"; done
    echo '    </initialPeersList></builtin>'
    echo '  </rtps></participant>'
    echo '</profiles>'
  } > "$PROF"
  chmod 644 "$PROF"
  DDS=(-e FASTRTPS_DEFAULT_PROFILES_FILE=/peers.xml -v "$PROF":/peers.xml:ro)
fi
echo "relevo $ROBOT: ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-0} PEERS=${PEERS:-<multicast>} puerto $PUERTO (ALTO $((PUERTO + 1000)))"
exec docker run --rm --name "$NOMBRE" --network host -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
  -e ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" -e ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}" -e PYTHONDONTWRITEBYTECODE=1 "${DDS[@]}" \
  -v "$PWD":/app/despliegue_v14:ro \
  "$HUMBLE" bash -c 'source /opt/ros/humble/setup.bash && exec python3 /app/despliegue_v14/relevo_control_humble.py "$@"' relevo \
  --robot "$ROBOT" --port "$PUERTO" "$@"
