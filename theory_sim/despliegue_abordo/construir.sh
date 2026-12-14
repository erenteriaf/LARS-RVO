#!/usr/bin/env bash
# Construye swan/v14a:arm64 en la laptop (QEMU) y la exporta comprimida a dist/.
set -euo pipefail
cd "$(dirname "$0")"
docker build --platform linux/arm64 -t swan/v14a:arm64 .
mkdir -p dist
docker save swan/v14a:arm64 | gzip -1 > dist/swan-v14a-arm64.tar.gz
sha256sum dist/swan-v14a-arm64.tar.gz > dist/swan-v14a-arm64.tar.gz.sha256
ls -la dist
