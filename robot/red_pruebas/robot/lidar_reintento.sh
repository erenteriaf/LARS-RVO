#!/usr/bin/env bash
# En el ROBOT (2026-12-10). swan-lidar.service (Restart=on-failure, 15 s) se rinde tras 3 fallos si arranca sin el LIDAR conectado
# ("LIDAR/placa de motores ausentes o ambiguos tras 30s" -> start-limit) y luego hace falta sudo para relanzarlo. Este drop-in quita el
# límite: reintenta cada 15 s para siempre, así que al conectar el LIDAR arranca solo (su controller.py hace el arranque seguro: abre
# el puerto una vez y espera). Mientras el LIDAR no está, el controlador sólo busca el dispositivo.
#   sudo bash ~/lidar_reintento.sh          (deshacer: sudo rm -r /etc/systemd/system/swan-lidar.service.d/reintento.conf)
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
systemctl cat swan-lidar >/dev/null 2>&1 || { echo "este robot no tiene swan-lidar.service"; exit 0; }
mkdir -p /etc/systemd/system/swan-lidar.service.d
cat > /etc/systemd/system/swan-lidar.service.d/reintento.conf <<'EOF'
# 2026-12-10: reintentar siempre (arranque sin LIDAR conectado no debe dejarlo en failed)
[Unit]
StartLimitIntervalSec=0
[Service]
Restart=on-failure
RestartSec=15
EOF
systemctl daemon-reload
systemctl reset-failed swan-lidar 2>/dev/null || true
systemctl restart swan-lidar
echo "swan-lidar: $(systemctl is-active swan-lidar) (reintenta cada 15 s hasta ver el LIDAR)"
