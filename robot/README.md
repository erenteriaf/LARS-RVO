# robot

Software that runs on the four robots (`swarm01`–`swarm04`) and on the network that links them to the laptop.

## Robot

| part | role |
|---|---|
| [Manchester Robotics](https://manchester-robotics.com) platform | differential drive; its motor board controls wheel speed and publishes `/odom` to the Jetson over micro-ROS (USB serial, 921600 baud) |
| Jetson Nano 2GB | Ubuntu 18.04, L4T R32; ROS 2 Humble in Docker containers |
| RPLIDAR A1M8 | 360 rays per scan |

```
motor board ──USB serial, micro-ROS──┐
                                     ├── Jetson Nano: micro-ROS agent (diff-robot-agent)
RPLIDAR A1 ──USB serial──────────────┘                swan-lidar service  →  /scan
                                                     v14a container: relay + controller
```

Both serial adapters are CP210x, so the order of `ttyUSB*` changes between boots. udev rules pin `/dev/diff_robot_mcu` and the
LIDAR port by serial number.

## Folders

| folder | contents |
|---|---|
| `jetson/` | Jetson set-up: `rosdev` container, systemd service for the micro-ROS agent, udev rules, network and WiFi watchdog scripts, `sllidar` patch |
| `swan_lidar_controller/` | `swan-lidar` service installed on the robots: own LIDAR driver, reliable start-up and recovery (documentation in Spanish) |
| `red_pruebas/` | test networks, robot discovery and DDS isolation; see [`red_pruebas/README.md`](red_pruebas/README.md) |

The OptiTrack client is in [`../Observer_GUI/optitrack/`](../Observer_GUI/optitrack/): an own NatNet 4.2 client that discovers
the Motive server and receives by unicast or multicast. On the laptop it is used by `theory_sim/despliegue_v14/ot_difusor.py`.

## LIDAR

The A1 failed to start on three of the four robots (diagnosed on r3). The stock driver sends its commands once while the motor
spins; in that state commands from the Jetson to the LIDAR are lost or corrupted, while the LIDAR → Jetson direction always
arrives intact. The driver in `swan_lidar_controller/driver/` stops the motor, waits 6 s, queries, requests SCAN and requires a
data stream before it accepts the start; if that fails, it repeats the round. It never uses EXPRESS_SCAN or GET_LIDAR_CONF and
never cuts USB power.

## Network

Two set-ups, both under the rule that no robot receives data from another:

- **Access point on a Jetson Orin.** The robots join its network with fixed IPs (10.42.0.11–14). The laptop connects over USB
  (192.168.55.1) and jumps through the Orin; `theory_sim/despliegue_abordo/rssh.sh rN` makes that jump.
- **OptiTrack arena WiFi, no Orin.** The robots join with `red_pruebas/robot/unirse_droneops.sh`; the laptop finds them with
  `red_pruebas/buscar_robots.py` and connects with `SWAN_DIRECTO=1 rssh.sh rN`.

In both, `red_pruebas/robot/aislar_dds.sh` blocks DDS on `wlan0`. Without it, ROS 2 on each robot discovers the others: that
breaks the no-communication rule and saturates the WiFi (0.3–1.4 s latency measured on 10 Dec).
