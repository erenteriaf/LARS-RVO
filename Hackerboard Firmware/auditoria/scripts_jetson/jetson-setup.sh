#!/usr/bin/env bash
# Persistencia de red + acceso a docker en swarm01. Correr con sudo.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "corre esto con sudo"; exit 1; }

# --- 1. docker sin sudo para el usuario swarm01 ---
usermod -aG docker swarm01
echo "[ok] swarm01 agregado al grupo docker"

# --- 2. DNS persistente (resolvconf; /etc/resolv.conf es symlink a tmpfs) ---
cat > /etc/resolvconf/resolv.conf.d/base <<'DNS'
nameserver 8.8.8.8
nameserver 1.1.1.1
DNS
resolvconf -u
echo "[ok] DNS persistente"

# --- 3. ruta default por el enlace USB, reaplicada en cada arranque ---
cat > /usr/local/sbin/usb-nat-route.sh <<'SCRIPT'
#!/usr/bin/env bash
# El bridge del gadget USB tarda en aparecer; esperamos hasta 60s.
for _ in $(seq 1 30); do
    if ip -4 addr show l4tbr0 2>/dev/null | grep -q '192\.168\.55\.1'; then
        ip route replace default via 192.168.55.100 dev l4tbr0 metric 32766
        exit 0
    fi
    sleep 2
done
echo "l4tbr0 nunca apareció con 192.168.55.1" >&2
exit 1
SCRIPT
chmod 755 /usr/local/sbin/usb-nat-route.sh

cat > /etc/systemd/system/usb-nat-route.service <<'UNIT'
[Unit]
Description=Ruta default por el enlace USB (NAT en la laptop)
After=network.target nv-l4t-usb-device-mode.service
Wants=network.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/usb-nat-route.sh

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now usb-nat-route.service
echo "[ok] ruta default persistente"
ip route | grep default
