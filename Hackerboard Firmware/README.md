# Robot SWAN: firmware, Jetson y red

Software de los cuatro robots (`swarm01`–`swarm04`) y de la red que los conecta con la laptop.

## Robot

| pieza | función |
|---|---|
| Hackerboard (ESP32) | firmware propio: PI por rueda con prealimentación, anti-windup, compensación de zona muerta, perro guardián de comandos; publica `/odom` por micro-ROS |
| Jetson Nano 2GB | Ubuntu 18.04, L4T R32; ROS 2 Humble en contenedores Docker |
| RPLIDAR A1M8 | firmware 1.29, 360 rayos por barrido |

```
ESP32 ──USB serie 921600, micro-ROS──┐
                                     ├── Jetson Nano: agente micro-ROS (diff-robot-agent)
RPLIDAR A1 ──USB serie──────────────┘                servicio swan-lidar  →  /scan
                                                     contenedor v14a: relevo + controlador
```

Los dos adaptadores serie son CP210x, así que el orden de `ttyUSB*` cambia entre arranques. Las reglas udev fijan
`/dev/diff_robot_mcu` y el puerto del LIDAR por número de serie.

## Carpetas

| carpeta | contenido |
|---|---|
| `diff_robot_custom_fw/` | fuente del firmware (PlatformIO, ESP-IDF), pruebas nativas, sintonía del PI y binarios desplegados |
| `swan_lidar_controller/` | servicio `swan-lidar` instalado en los robots: driver propio del LIDAR, arranque fiable y recuperación |
| `flasheo_jetson/` | flasheo del ESP32 por SSH a través de la Jetson |
| `red_pruebas/` | redes de prueba, descubrimiento de robots y aislamiento de DDS |
| `auditoria/` | contenedor `rosdev`, servicios systemd, scripts de configuración de la Jetson y pruebas de caracterización |

El cliente de OptiTrack está en [`../Observer_GUI/optitrack/`](../Observer_GUI/optitrack/): cliente NatNet 4.2 propio,
descubre el servidor Motive y recibe por unicast o multicast. En la laptop lo usa `theory_sim/despliegue_v14/ot_difusor.py`.

## LIDAR

El A1 fallaba al encender en r2–r4 (diagnóstico hecho en r3): el driver original manda sus comandos una sola vez mientras
el motor gira, y en ese estado los comandos de la Jetson al LIDAR se pierden o llegan corrompidos; el sentido LIDAR → Jetson siempre llega limpio. El driver
de `swan_lidar_controller/driver/` para el motor, espera 6 s, consulta, pide SCAN y exige flujo de datos antes de dar el
arranque por bueno; si falla, repite la ronda. Nunca usa EXPRESS_SCAN ni GET_LIDAR_CONF, y no corta la alimentación USB.

## Firmware desplegado

| versión | robots | techo de duty | sha256 del binario |
|---|---|---|---|
| 0.8.4-techo-sync | r1, r2, r3 | 0.70 | `19102da073b76fdb…` |
| 0.8.4b-techo055 | r4 | 0.55 | `8b187d7002103989…` |

Los binarios están en `diff_robot_custom_fw/binarios/` con su `SHA256SUMS`. La fuente corresponde a 0.8.4b; 0.8.4 difiere sólo
en el techo de duty (`lib/control/dr/command.hpp`). r4 usa un techo menor por desconexiones USB repetidas de su placa
(§AAAAAA-133). La detección de rueda bloqueada está desactivada desde 0.8.2; se recupera compilando con `-DDR_STALL_GUARD=1`.

```bash
(cd diff_robot_custom_fw && pio test -e native && pio run -e esp32)
flasheo_jetson/flashear_robot.sh r1 diff_robot_custom_fw/binarios/fw-0.8.4-techo-sync.bin
```

`flashear_robot.sh` cubre r1 y r2; r3 y r4 se flashearon a través de la Orin con `theory_sim/despliegue_marco3/flashear_084_r34.sh`
y `flashear_084b_r4.sh`. Todos usan las llaves SSH y la configuración de cada robot, que no están en el repositorio. `vendor/` incluye
esptool 3.3.3 (GPLv2) y pyserial 3.5 (BSD-3) para que la Jetson no necesite instalar nada.

## Red

Dos configuraciones, ambas con la regla de que ningún robot recibe datos de otro:

- **Punto de acceso en una Jetson Orin.** Los robots se unen a su red con IP fija (10.42.0.11–14). La laptop entra por USB
  (192.168.55.1) y salta por la Orin; `theory_sim/despliegue_abordo/rssh.sh rN` hace ese salto.
- **WiFi de la arena OptiTrack, sin Orin.** Los robots se unen con `red_pruebas/robot/unirse_droneops.sh`; la laptop los encuentra
  con `red_pruebas/buscar_robots.py` y se conecta con `SWAN_DIRECTO=1 rssh.sh rN`.

En cualquiera de las dos, `red_pruebas/robot/aislar_dds.sh` bloquea DDS en `wlan0`. Sin ese bloqueo, ROS 2 de cada robot descubre a los
demás: viola la regla de no comunicación y satura la WiFi (latencias de 0.3–1.4 s medidas el 10 dic).
