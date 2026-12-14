#!/usr/bin/env bash
# Arregla el fallo de enlazado de micro_ros_agent:
# instala spdlog 1.9.2 COMPARTIDO y recompila el agente usandolo.
# Deja marcador ~/fix_spdlog.done con el codigo de salida.
rm -f ~/fix_spdlog.done
{
echo "== 1/2 compilando spdlog 1.9.2 shared =="
docker exec rosdev bash -lc '
set -e
rm -rf /tmp/spdlog
git clone -q --depth 1 -b v1.9.2 https://github.com/gabime/spdlog.git /tmp/spdlog
mkdir -p /tmp/spdlog/build && cd /tmp/spdlog/build
cmake .. -DCMAKE_BUILD_TYPE=Release -DSPDLOG_BUILD_SHARED=ON \
         -DSPDLOG_BUILD_EXAMPLE=OFF -DSPDLOG_BUILD_TESTS=OFF \
         -DCMAKE_INSTALL_PREFIX=/usr/local >/dev/null
make -j1
make install
ldconfig
ls -l /usr/local/lib/libspdlog.so*
'
rc1=$?
echo "spdlog rc=$rc1"
[ $rc1 -ne 0 ] && { echo "$rc1" > ~/fix_spdlog.done; exit $rc1; }

echo "== 2/2 recompilando micro_ros_agent con el logger del sistema =="
docker exec rosdev bash -lc '
source /opt/ros/humble/install/setup.bash
cd /ws
rm -rf build/micro_ros_agent install/micro_ros_agent
MAKEFLAGS=-j1 colcon build --parallel-workers 1 \
  --packages-select micro_ros_agent \
  --cmake-args -DCMAKE_BUILD_TYPE=Release -DUAGENT_USE_SYSTEM_LOGGER=ON
'
rc2=$?
echo "agente rc=$rc2"
echo "$rc2" > ~/fix_spdlog.done
exit $rc2
} > ~/fix_spdlog.log 2>&1
