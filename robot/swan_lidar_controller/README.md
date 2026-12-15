# SWAN LIDAR Controller 1.0.2

Portable LIDAR service for Jetson Nano arm64 (Ubuntu 18.04 / L4T 32.x), RPLIDAR A1 fw 1.29 and ROS 2 Humble in Docker.
`driver/lidar_lib.py` and `driver/lidar_nodo.py` are SHA256-identical to the files tested on robot3. No passwords or SSH keys are
included, nor the full USB controller reset that once cost the WiFi link.

**Status:** driver tested physically on robot3; the wrapper passed 17 tests and a smoke test on the real arm64 image without
hardware ([tests/RESULTS.md](tests/RESULTS.md)). Physical acceptance on robot2 and robot4 is pending. It cannot fix electrical
faults: one power-up was not recovered by software.

## What it installs

Root-owned code in `/opt/swan-lidar`, configuration in `/etc/swan-lidar/config.json`, results in `/var/lib/swan-lidar`. Service
`swan-lidar.service` runs container `swan-lidar` with access only to the LIDAR's USB device, found through rule `/dev/swan_lidar`
by serial number (independent of ttyUSB order; the motor board's serial is also checked). Mode `lidar` publishes
`/<robot>/scan`; mode `slam` adds per-robot TF and map. A failed node is restarted at most 3 times per hour. It does not touch the
motor board, wheel gains, micro-ROS, WiFi or sudoers, does not send `cmd_vel`, and does not cut VBUS or reset the USB hub.

## Transfer

`dist/` holds `swan-lidar-1.0.2.tar.gz` (code) and `swan-lidar-runtime-arm64.tar.gz` (the existing ROS/SLAM image for offline
install, ~2.2 GB expanded; needed only if the robot lacks `swan/slam:2.6.10`), each with a `.sha256`, plus `.image.json`
(provenance; the image ID is pinned at install and checked at start-up). From this folder on the laptop:

```bash
bash tools/upload.sh swarm02
# Only if the robot lacks the image:
scp dist/swan-lidar-runtime-arm64.tar.gz* swarm02:./
```

On the robot:

```bash
sha256sum -c swan-lidar-1.0.2.tar.gz.sha256
tar xzf swan-lidar-1.0.2.tar.gz
# Only if the image was transferred:
sha256sum -c swan-lidar-runtime-arm64.tar.gz.sha256
gzip -dc swan-lidar-runtime-arm64.tar.gz | sudo docker load
cd swan-lidar-1.0.2
python3 controller.py devices
```

## Robot2: migrate LIDAR + SLAM

Check first (`--check` changes nothing), then install:

```bash
sudo python3 install.py --robot robot2 --user swarm02 --mode slam \
  --laser-yaw 3.141592653589793 --replace-legacy --disable-gpsd --check
sudo python3 install.py --robot robot2 --user swarm02 --mode slam \
  --laser-yaw 3.141592653589793 --replace-legacy --disable-gpsd
```

Yaw π is robot2's documented mounting; confirm it before navigation. An existing `LASER_YAW` in `slam.env` is kept if
`--laser-yaw` is omitted; in SLAM mode the yaw is never guessed. `--laser-z` defaults to 0.1125 m; `--domain-id` (default 0) must
match the motor board's configuration. `--replace-legacy` stops `lidar-arranque`, `lidar-continuo` and the old `slam` container
without deleting them. `--disable-gpsd` masks gpsd (robots without GPS only); without it an active gpsd makes the install fail.

## Robot4: LIDAR only

```bash
sudo python3 install.py --robot robot4 --user swarm04 --mode lidar --disable-gpsd --check
sudo python3 install.py --robot robot4 --user swarm04 --mode lidar --disable-gpsd
```

Needs the motor board at `/dev/diff_robot_mcu`; otherwise pass `--mcu /dev/serial/by-id/<motor-board-serial>` (never guess
ttyUSB0). With several candidate adapters, pass `--lidar-serial <serial>`. robot1 uses `--robot robot1 --user swarm01
--odom-topic /odom` and its existing yaw, but works already. robot3's tested installation was left untouched.

## Verify and use

Wait ~60–120 s without moving the robot:

```bash
systemctl status swan-lidar --no-pager
sudo swan-lidar verify --seconds 120 --output /var/lib/swan-lidar/aceptacion.json
sudo docker logs --tail 40 swan-lidar
```

`verify` passes (exit 0) on scan ≥ 4 Hz, ≥ 4 × duration messages, gaps < 1 s, 360 rays with finite ranges, and in SLAM mode
odometry > 10 Hz and a map. The tested driver has an uncharacterized angular offset against the previous one: check geometry
before navigation.

```bash
sudo systemctl stop swan-lidar     # persistent stop; may take up to 15 s
sudo systemctl start swan-lidar
# If the retry limit was reached, find the cause before re-arming:
sudo systemctl reset-failed swan-lidar
sudo systemctl start swan-lidar
```

Do not run the old driver at the same time or use `docker stop` alone (the supervisor restarts it).

## Benchmark and troubleshooting

Five software restarts (LIDAR pauses only, not equivalent to physical power-ups):

```bash
sudo python3 /opt/swan-lidar/benchmark.py run --trials 5 --seconds 30 \
  --output /var/lib/swan-lidar/benchmark.json
python3 /opt/swan-lidar/benchmark.py summary
```

Power-up validation: 20 cycles of switch off, wait ≥ 30 s, switch on, wait ≥ 120 s; criterion 20/20, logged in
`preflight_boots.jsonl` (record physical power-offs separately, since boot_id only marks a system restart).

| Symptom | Action |
|---|---|
| LIDAR/MCU not found | `swan-lidar devices`; check serial and power |
| Port busy | stop the old driver |
| gpsd active | on robots without GPS, install with `--disable-gpsd` |
| Repeated restarts | `docker logs swan-lidar`, `journalctl -u swan-lidar` |
| Gaps only on the laptop | measure locally and remotely; WiFi can drop data |
| No response after retries | keep logs, stop the service; do not automate a global USB reset |

## Uninstall and rebuild

```bash
sudo python3 /opt/swan-lidar/uninstall.py
```

Removes the new service and restores the old services and container from `backup-*/installation.json`; a failed install rolls
back automatically. The Docker image and results are kept.

```bash
# Use the project environment; do not install global packages.
../../theory_sim/.venv-rl/bin/python -m unittest discover -s tests -v
python3 tools/build.py
bash tools/export_image.sh swan/slam:2.6.10 dist/swan-lidar-runtime-arm64.tar.gz
```

Hashes prove integrity, not authorship; `PROVENANCE.json` documents origin and limits.

**robot1's old rosdev container** (--privileged, all of /dev) is refused by default. After auditing it,
--allow-shared-container rosdev keeps it only if no descriptor inside it holds the LIDAR open (re-checked at service start).
