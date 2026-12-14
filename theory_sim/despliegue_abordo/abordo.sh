#!/usr/bin/env bash
# [2026-11-19] abordo.sh — corre EN EL ROBOT. Relevo y controlador V14 dentro del contenedor v14a (imagen swan/v14a:arm64):
# el lazo de control (LIDAR, odometría, pose por arena, política, mando) no sale del robot. La laptop sólo manda inicio, meta,
# arranque y ALTO por SSH; OptiTrack queda únicamente para medir desde la laptop.
#
#   abordo.sh contenedor                    crea/arranca el contenedor v14a (host network, código en ~/v14a/theory_sim)
#   abordo.sh relevo  ROBOT PUERTO [args]    relevo Humble en segundo plano (vmax 0.20, wmax 1.2; args extra p. ej. --odom-topic /odom)
#   abordo.sh tf      ROBOT                  TF estática base_link->laser (yaw 180°) para el robot cuyo driver no la publica (robot4)
#   abordo.sh control ROBOT PUERTO ETIQUETA [args de controlador_v14]   controlador en primer plano; registro en ~/v14a/registros
#   abordo.sh comparador ROBOT PUERTO ETIQUETA [args de comparadores/controlador_comparador]   [2026-11-23] método NO-RL puro, igual que control
#   abordo.sh alto    [motivo]               ALTO enclavado (archivo + puerto de ALTO del relevo)
#   abordo.sh estado                         procesos y últimas líneas
#   abordo.sh parar                          detiene relevo/controlador/TF (ceros publicados por el relevo al cerrar)
set -euo pipefail
BASE=$HOME/v14a
IMG=swan/v14a:arm64
C=v14a
ALTO_F=$BASE/registros/ALTO
dx() { docker exec "$@"; }
ros() { echo "source /opt/ros/humble/setup.bash && export RMW_IMPLEMENTATION=rmw_fastrtps_cpp FASTRTPS_DEFAULT_PROFILES_FILE=/ts/despliegue_abordo/fastdds_udp.xml ROS_DOMAIN_ID=\${ROS_DOMAIN_ID:-0} && $1"; }
cmd=${1:?subcomando}; shift
case "$cmd" in
  contenedor)
    mkdir -p "$BASE/cache" "$BASE/registros"
    if [ "$(docker ps -q -f name=^/${C}\$)" ]; then echo "v14a ya corre"; exit 0; fi
    docker rm -f "$C" >/dev/null 2>&1 || true
    docker run -d --name "$C" --network host --restart no -e PYTHONDONTWRITEBYTECODE=1 \
      -v "$BASE/theory_sim":/ts -v "$BASE/cache":/cache -v "$BASE/registros":/reg "$IMG" sleep infinity >/dev/null
    echo "v14a arrancado";;
  relevo)
    R=${1:?robot}; P=${2:?puerto}; shift 2
    dx -d "$C" bash -c "$(ros "exec python3 /ts/despliegue_v14/relevo_control_humble.py --robot $R --port $P --vmax 0.20 --wmax 1.2 $* > /reg/relevo_$R.out 2>&1")"
    echo "relevo $R:$P lanzado";;
  tf)
    R=${1:?robot}
    dx -d "$C" bash -c "$(ros "exec ros2 run tf2_ros static_transform_publisher --x 0 --y 0 --z 0.1125 --yaw 3.141592653589793 --pitch 0 --roll 0 --frame-id base_link --child-frame-id laser --ros-args -r __node:=v14_tf_$R -r /tf_static:=/$R/tf_static > /reg/tf_$R.out 2>&1")"
    echo "tf $R lanzada";;
  control)
    R=${1:?robot}; P=${2:?puerto}; T=${3:?etiqueta}; shift 3
    rm -f "$ALTO_F"
    # [2026-11-20] el controlador corre DESACOPLADO de esta sesión SSH (docker exec -d): si el WiFi se cae, el robot sigue autónomo hasta
    # llegar o cumplir su duración; esta sesión sólo muestra su salida mientras viva
    : > "$BASE/registros/$T.out"
    dx -d "$C" bash -c 'cd /ts/despliegue_v14 && exec /opt/v14/bin/python controlador_v14.py --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl "${@:3}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  comparador)
    # [2026-11-23] comparadores NO-RL puros (comparadores/controlador_comparador.py) con la MISMA infraestructura a bordo que control
    R=${1:?robot}; P=${2:?puerto}; T=${3:?etiqueta}; shift 3
    rm -f "$ALTO_F"
    : > "$BASE/registros/$T.out"
    dx -d "$C" bash -c 'cd /ts && exec /opt/v14/bin/python -m comparadores.controlador_comparador --robot "$0" --puerto "$1" --archivo-alto /reg/ALTO --registro /reg/"$2".jsonl "${@:3}" > /reg/"$2".out 2>&1' "$R" "$P" "$T" "$@"
    sleep 2
    tail -n +1 -f "$BASE/registros/$T.out" & TP=$!
    while docker exec "$C" pgrep -f "/reg/$T.jsonl" >/dev/null 2>&1; do sleep 1; done
    sleep 1; kill $TP 2>/dev/null || true;;
  alto)
    touch "$ALTO_F"
    for P in 47811 47812 47813 47814; do
      dx "$C" /opt/v14/bin/python -c "import sys; sys.path.insert(0,'/ts'); from despliegue_v14.alto import alto; print(alto($P, motivo='${1:-laptop}'))" 2>/dev/null | grep -q alto_ok && echo "ALTO confirmado $P" || true
    done;;
  estado)
    dx "$C" bash -c 'ps -eo pid,etime,pcpu,rss,args | grep -E "relevo|controlador|static_transform" | grep -v grep | cut -c1-160; free -m | head -2'
    tail -n 2 "$BASE"/registros/*.out 2>/dev/null | cut -c1-200 || true;;
  parar)
    dx "$C" bash -c 'pkill -INT -f controlador_v14.py; pkill -INT -f comparadores.controlador_comparador; sleep 1; pkill -INT -f relevo_control_humble.py; pkill -INT -f static_transform_publisher; true'
    echo "parado";;
  *) echo "subcomando desconocido: $cmd" >&2; exit 2;;
esac
