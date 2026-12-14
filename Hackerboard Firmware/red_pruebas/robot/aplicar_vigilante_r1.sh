#!/bin/bash
# Desde la laptop. Instala la copia ya preparada en swarm01.
set -eu
exec ssh -t -i ~/.ssh/diff_robot_jetson -o UserKnownHostsFile=~/.ssh/robonet_known_hosts -o HostKeyAlias=swarm01 -o StrictHostKeyChecking=yes swarm01@10.42.0.11 '
set -eu
test "$(hostname -s)" = swarm01
cd /usr/local/bin
new="$HOME/reparacion-r1/vigilante.sh"
echo "dc3bd47fcc4733628fe38d365f6f825736cd5bc14c234e17f29d4e5331bfb25f  wifi-watchdog.sh" | sha256sum -c -
sudo cp -n wifi-watchdog.sh wifi-watchdog.sh.antes-r1-20261119
sudo install -o root -g root -m 755 "$new" wifi-watchdog.r1.nuevo
echo "4398e90818136a3b33fe53b7f21da5e4e72d8e2fd281604de4b49fb0bceb1015  wifi-watchdog.r1.nuevo" | sha256sum -c -
sudo mv -f wifi-watchdog.r1.nuevo wifi-watchdog.sh
sha256sum wifi-watchdog.sh
'
