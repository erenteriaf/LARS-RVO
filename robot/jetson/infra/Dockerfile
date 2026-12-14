# Contenedor de ROS 2 Humble para swarm01 (Jetson Nano, L4T R32.7.1).
#
# La imagen base de dusty-nv trae Humble COMPILADO DESDE FUENTE sobre Ubuntu
# 18.04 con Python 3.6, porque Humble no tiene binarios para bionic/arm64.
# Consecuencia: `apt install ros-humble-*` NO funciona; todo se compila aqui.
FROM dustynv/ros:humble-ros-base-l4t-r32.7.1

# --- spdlog COMPARTIDO -------------------------------------------------------
# Micro-XRCE-DDS-Agent v2.4.2 compila su propio spdlog ESTATICO y lo mete en
# libmicroxrcedds_agent.so. Los simbolos de fmt no se re-exportan desde el .so,
# asi que el enlace del ejecutable final falla con:
#   undefined reference to `typeinfo for fmt::v7::format_error'
# Instalarlo compartido y pedir UAGENT_USE_SYSTEM_LOGGER=ON lo resuelve.
# El libspdlog-dev de bionic (0.16.3) NO sirve: el agente necesita >= 1.4.
RUN git clone --depth 1 -b v1.9.2 https://github.com/gabime/spdlog.git /tmp/spdlog \
 && mkdir -p /tmp/spdlog/build && cd /tmp/spdlog/build \
 && cmake .. -DCMAKE_BUILD_TYPE=Release \
             -DSPDLOG_BUILD_SHARED=ON \
             -DSPDLOG_BUILD_EXAMPLE=OFF \
             -DSPDLOG_BUILD_TESTS=OFF \
             -DCMAKE_INSTALL_PREFIX=/usr/local \
 && make -j1 && make install && ldconfig \
 && rm -rf /tmp/spdlog

# --- dependencias estables, horneadas en la imagen ---------------------------
# El paquete propio (diff_robot_bringup) NO va aqui: se monta en /ws para poder
# editarlo sin reconstruir la imagen. Compila en ~6 s en el arranque.
WORKDIR /opt/robot_ws/src
RUN git clone --depth 1 https://github.com/Slamtec/sllidar_ros2.git \
 && mkdir -p uros \
 && git clone --depth 1 -b humble https://github.com/micro-ROS/micro-ROS-Agent.git uros/micro-ROS-Agent \
 && git clone --depth 1 -b humble https://github.com/micro-ROS/micro_ros_msgs.git uros/micro_ros_msgs

# -j1 a proposito: con -j2 la placa se reiniciaba por consumo durante el build.
WORKDIR /opt/robot_ws
RUN . /opt/ros/humble/install/setup.sh \
 && MAKEFLAGS=-j1 colcon build --parallel-workers 1 \
      --packages-up-to micro_ros_agent sllidar_ros2 \
      --cmake-args -DCMAKE_BUILD_TYPE=Release -DUAGENT_USE_SYSTEM_LOGGER=ON \
 && rm -rf build log

# --- entorno -----------------------------------------------------------------
# NO se fija ROS_DOMAIN_ID. En micro-ROS el dominio DDS lo pide el CLIENTE
# (el firmware del ESP32) dentro de create_participant; el agente lo respeta sin
# mirar su propia variable de entorno. Fijarlo aqui no mueve los datos: solo
# manda tus herramientas a un dominio vacio, y el sintoma es cruel -- los topicos
# APARECEN en `ros2 topic list` (los crean tus propios suscriptores) pero con
# Publisher count: 0. Para multi-robot, cambialo en la config del firmware.
RUN printf '%s\n' \
  'source /opt/ros/humble/install/setup.bash' \
  'source /opt/robot_ws/install/setup.bash' \
  '[ -f /ws/install/setup.bash ] && source /ws/install/setup.bash' \
  > /etc/profile.d/10-robot.sh \
 && cat /etc/profile.d/10-robot.sh >> /root/.bashrc

WORKDIR /ws
CMD ["sleep", "infinity"]
