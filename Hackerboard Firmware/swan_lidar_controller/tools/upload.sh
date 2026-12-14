#!/bin/bash
# Sólo transfiere código. No ejecuta sudo ni guarda contraseñas; usa claves/known_hosts de SSH.
set -euo pipefail
HOST=${1:?Uso: bash tools/upload.sh swarm02 [archivo.tar.gz]}
[[ "$HOST" =~ ^[a-zA-Z0-9_.@-]+$ && "$HOST" != -* ]] || { echo 'Host inválido'; exit 2; }
ARCHIVE=${2:-$(dirname "$0")/../dist/swan-lidar-1.0.2.tar.gz}
[ -f "$ARCHIVE" ] && [ -f "$ARCHIVE.sha256" ] || { echo 'Construir primero: python3 tools/build.py'; exit 2; }
scp -o StrictHostKeyChecking=yes "$ARCHIVE" "$ARCHIVE.sha256" "$HOST:./"
echo 'Código copiado. En el robot: verificar SHA256, extraer y ejecutar install.py --check antes de instalar.'
