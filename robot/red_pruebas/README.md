# red_pruebas

Connection between the laptop and the robots. The laptop talks to each robot over SSH; the robots never talk to each other.

## Access point on the Orin

```
laptop ──USB 192.168.55.1──> Jetson Orin (AP 10.42.0.1) ))) WiFi ((( swarm01–04: 10.42.0.11–14
```

| file | runs on | function |
|---|---|---|
| `host/instalar_hotspot.sh`, `quitar_hotspot.sh`, `activar_seguro.sh` | Orin, sudo | creates or removes the AP with a fixed IP per hostname; `activar_seguro.sh` enables it with automatic rollback |
| `robot/unirse_red.sh` | robot, sudo | stores the AP network as preferred |
| `robonet.py`, `robonet.json` | laptop | state of each robot on the AP: association, signal, ping |

## Arena WiFi (no Orin)

| file | runs on | function |
|---|---|---|
| `robot/unirse_droneops.sh`, `clave_droneops.sh`, `asegurar_droneops.sh` | robot, sudo | joins the robot to the OptiTrack network and installs the beacon |
| `robot/rastreador_robot.py` | robot, systemd | answers `SWAN?` on UDP 5599 with hostname, IP, MAC and SSID |
| `buscar_robots.py` | laptop | scans the subnet and finds the robots; stores the last IP seen |
| `sumar_robot.sh` | laptop | with a robot on USB: joins it to the network, syncs the package and checks every file by sha256 |

## Both

| file | function |
|---|---|
| `robot/aislar_dds.sh` | blocks DDS (UDP 7400–7700) on `wlan0`; must be reapplied after every reboot |
| `robot/lidar_reintento.sh` | removes the restart limit of `swan-lidar` so it starts by itself when the LIDAR is plugged in |
| `robot/instalar_driver_8821cu.sh`, `arreglar_wifi_completo.sh` | morrownr 8821cu driver for the `0bda:c820` dongle, which does not hear 2.4 GHz with the NVIDIA driver (r3, r4) |
| `robot/wifi-watchdog-r1.sh`, `aplicar_vigilante_r1.sh`, `solo_host_environment.sh` | WiFi watchdog for r1 and single-network profile |

The operator types the sudo and WiFi passwords; no script stores them.
