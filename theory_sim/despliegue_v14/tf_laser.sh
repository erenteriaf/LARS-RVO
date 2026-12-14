#!/usr/bin/env bash
# [V14, 2026-11-17] TF estática base_link -> laser publicada DESDE LA LAPTOP para un robot cuyo driver de LIDAR no la publica
# (robot4 con swan-lidar). Yaw = 180° (LIDAR montado al revés, medido con PF-1, findings §AAAAAA-78), z = 0.1125 m.
#   PEERS="10.42.0.14" ./tf_laser.sh robot4
set -euo pipefail
ROBOT=${1:?robot}
YAW=${YAW:-3.141592653589793}
HUMBLE=ros@sha256:d9bcf2e6f72df127fdee07048c2e87b1b4b9a59a74af0592f4489fc2844aa855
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
exec docker run --rm --name "v14_tf_$ROBOT" --network host -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
  -e ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" "${DDS[@]}" "$HUMBLE" bash -c \
  "source /opt/ros/humble/setup.bash && exec ros2 run tf2_ros static_transform_publisher --x 0 --y 0 --z 0.1125 --yaw $YAW --pitch 0 --roll 0 --frame-id base_link --child-frame-id laser --ros-args -r __node:=v14_tf_$ROBOT -r /tf_static:=/$ROBOT/tf_static"
