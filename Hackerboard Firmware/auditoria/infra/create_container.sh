#!/usr/bin/env bash
# Crea el contenedor "rosdev" que el resto de la infraestructura asume existente
# (todos los servicios hacen `docker start rosdev` / `docker exec rosdev ...`,
# ninguno lo crea). La idea de este script vino de la auditoria; los valores
# estan VERIFICADOS contra `docker inspect rosdev` en la placa real.
set -uo pipefail

CONTAINER="rosdev"
# La imagen reproducible es swarm01/rosdev:v1, construida desde ../infra/Dockerfile.
# OJO: el contenedor en produccion todavia corre la imagen base mutable; migrar
# a :v1 es un cambio pendiente y NO probado en caliente.
IMAGE="${IMAGE:-swarm01/rosdev:v1}"
WS_HOST_DIR="/home/swarm01/diff_robot_ws"

if docker inspect "$CONTAINER" >/dev/null 2>&1; then
    echo "El contenedor '$CONTAINER' ya existe. Borralo primero si quieres recrearlo."
    exit 0
fi

[ -d "$WS_HOST_DIR" ] || { echo "ERROR: no existe $WS_HOST_DIR."; exit 1; }

docker run -d \
    --name "$CONTAINER" \
    --network host \
    --privileged \
    --restart unless-stopped \
    -v "$WS_HOST_DIR:/ws" \
    -v /dev:/dev \
    -w /ws \
    "$IMAGE" sleep infinity

echo "Contenedor '$CONTAINER' creado. Verifica con: docker inspect $CONTAINER"

# --- POR QUE CADA BANDERA (verificado, no supuesto) ---------------------------
# --network host : el descubrimiento DDS y el puerto 8080 de la consola dependen
#                  de compartir la pila de red. Con bridge + -p 8080 el HTTP
#                  funcionaria, pero el grafo DDS quedaria confinado.
# --privileged   : necesario para el acceso a los puertos serie tal como esta
#                  montado /dev.
# -v /dev:/dev   : NO usar --device con /dev/diff_robot_mcu ni _lidar. Son
#                  SYMLINKS y Docker los resuelve al CREAR el contenedor. Se
#                  observo en hardware que el MCU salta de ttyUSB0 a ttyUSB1 al
#                  conectar el LIDAR; con --device el contenedor apuntaria al
#                  nodo viejo. El bind de /dev refleja los cambios en vivo, que
#                  es justo para lo que existen las reglas udev.
# --restart unless-stopped : el contenedor debe volver al arrancar la placa con
#                  independencia de los servicios; los wrappers hacen
#                  `docker start` como red de seguridad, no como mecanismo unico.
# sleep infinity : el contenedor es un entorno persistente donde se hace exec,
#                  no un proceso de un solo uso.
