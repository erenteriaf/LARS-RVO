#!/usr/bin/env bash
# Instala los servicios de arranque. Correr con sudo.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }
D="$(dirname "$0")"

install -m 755 "$D/diff-robot-agent" /usr/local/sbin/diff-robot-agent
install -m 755 "$D/diff-robot-gui"   /usr/local/sbin/diff-robot-gui
install -m 644 "$D/diff-robot-agent.service" /etc/systemd/system/
install -m 644 "$D/diff-robot-gui.service"   /etc/systemd/system/

# NO se fija ROS_DOMAIN_ID en el contenedor. El Dockerfile (horneado en la
# imagen) ya deja el perfil sin esa variable a proposito: en micro-ROS el
# dominio DDS lo pide el firmware del ESP32 (cliente) en create_participant,
# no el agente. Fijarlo aqui reintroducia el bug ya visto de topicos con
# `Publisher count: 0` (visibles pero sin datos, porque las herramientas
# quedaban en un dominio vacio). Si algun dia hace falta cambiar el dominio,
# se cambia en la config del firmware, no aqui.

systemctl daemon-reload
systemctl enable --now diff-robot-agent.service diff-robot-gui.service
sleep 8
systemctl --no-pager --lines=3 status diff-robot-agent.service || true
systemctl --no-pager --lines=3 status diff-robot-gui.service || true
