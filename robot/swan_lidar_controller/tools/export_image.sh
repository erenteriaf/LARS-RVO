#!/bin/bash
# Laptop con Docker: exportar imagen arm64 ya disponible; nunca descarga otra imagen.
set -euo pipefail
IMAGE=${1:-swan/slam:2.6.10}
OUT=${2:-swan-lidar-runtime-arm64.tar.gz}
[ ! -e "$OUT" ] || { echo "Ya existe $OUT"; exit 1; }
[ "$(docker image inspect "$IMAGE" --format '{{.Architecture}}')" = arm64 ] || { echo 'Imagen no arm64'; exit 1; }
trap 'rm -f "$OUT.tmp"' EXIT
docker save "$IMAGE" | gzip -1 > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"
(cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")") > "$OUT.sha256"
docker image inspect "$IMAGE" --format '{{json .}}' > "$OUT.image.json"
echo "Transferir al robot: $OUT y $OUT.sha256; verificar SHA256 y usar gzip -dc ... | sudo docker load"
