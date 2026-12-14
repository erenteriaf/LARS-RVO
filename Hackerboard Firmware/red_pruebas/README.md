# red_pruebas

Conexión entre la laptop y los robots. La laptop habla con cada robot por SSH; los robots nunca se hablan entre sí.

## Punto de acceso en la Orin

```
laptop ──USB 192.168.55.1──> Jetson Orin (AP 10.42.0.1) ))) WiFi ((( swarm01–04: 10.42.0.11–14
```

| archivo | dónde corre | función |
|---|---|---|
| `host/instalar_hotspot.sh`, `quitar_hotspot.sh`, `activar_seguro.sh` | Orin, sudo | crea o quita el AP con IP fija por hostname; `activar_seguro.sh` lo activa con auto-reversión |
| `robot/unirse_red.sh` | robot, sudo | guarda la red del AP como preferida |
| `robonet.py`, `robonet.json` | laptop | estado de cada robot en el AP: asociación, señal, ping |

## WiFi de la arena (sin Orin)

| archivo | dónde corre | función |
|---|---|---|
| `robot/unirse_droneops.sh`, `clave_droneops.sh`, `asegurar_droneops.sh` | robot, sudo | une el robot a la red de OptiTrack e instala el rastreador |
| `robot/rastreador_robot.py` | robot, systemd | responde `SWAN?` en UDP 5599 con hostname, IP, MAC y SSID |
| `buscar_robots.py` | laptop | barre la subred y encuentra los robots; guarda la última IP vista |
| `sumar_robot.sh` | laptop | con un robot por USB: lo une a la red, sincroniza el paquete y verifica cada archivo por sha256 |

## Ambas

| archivo | función |
|---|---|
| `robot/aislar_dds.sh` | bloquea DDS (UDP 7400–7700) en `wlan0`; hay que reaplicarlo tras cada reinicio |
| `robot/lidar_reintento.sh` | quita el límite de reintentos de `swan-lidar` para que arranque solo al conectar el LIDAR |
| `robot/instalar_driver_8821cu.sh`, `arreglar_wifi_completo.sh` | driver morrownr 8821cu para el dongle `0bda:c820`, que con el driver de NVIDIA no oye 2.4 GHz (r3, r4) |
| `robot/wifi-watchdog-r1.sh`, `aplicar_vigilante_r1.sh`, `solo_host_environment.sh` | vigilante WiFi de r1 y perfil de red única |

Las contraseñas de sudo y de WiFi las teclea el operador; ningún script las guarda.
