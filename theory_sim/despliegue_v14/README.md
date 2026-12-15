# despliegue_v14

Control infrastructure for one robot. V14, V15 and the comparators all use it: later packages change the core and leave this
layer as it is.

```
robot: micro-ROS, LIDAR, odometry ──DDS──> relay (ROS 2 Humble) ──TCP──> controller ──> /cmd_vel
                                                               STOP ──┘
Motive ──NatNet──> ot_difusor ──UDP──> controller (initial pose, rescue) and measurement CSV
```

| file | function |
|---|---|
| `nucleo_v14.py` | core without I/O: reproduces `entorno.step` of the training package for one robot (perception → N13 → policy → shield → command) |
| `controlador_v14.py`, `enlace.py`, `marcos.py` | 10 Hz loop around the core: inputs, watchdogs, JSONL log |
| `relevo.sh`, `relevo_control_humble.py`, `nucleo_relevo.py`, `protocolo.py` | ROS 2 ↔ TCP bridge; 0.25 s watchdog and zero command on stale data |
| `alto.sh`, `alto.py` | latched STOP by file and by port |
| `ot_difusor.py`, `ot_qref.py` | a single NatNet client per session; reference heading of each rigid body |
| `chequeo_previo.py` | before each series, without moving the robots: ping, odometry, scan and TF through the relay, fresh OptiTrack data, free goals |
| `prueba_frenado.py`, `analizar_frenado.py`, `orden_rayos.py`, `tf_laser.sh` | robot characterization: braking, heading lag, LIDAR ray order, laser TF |
| `prueba_paridad.py`, `resultados/paridad*.json` | the core reproduces the simulation tick by tick |
| `manifiesto_v14r.json`, `manifiesto_v14s.json` | sha256 of the simulation package; the controller does not start if they differ |
| `VERIFICACION_INFORME.md` | read-only cross-check of 15 Nov and the changes it led to |

The core picks the package with `V14_PAQUETE` (`v13b`, `v14r` or `v14s`) and the policy with `--modo nominal|alfa|mov`. Since
19 Nov the controller runs inside each Jetson (`despliegue_abordo/abordo.sh`); only `ot_difusor.py` stays on the laptop, to
measure.

```bash
.venv-rl/bin/python -m despliegue_v14.prueba_paridad        # parity with the simulation
.venv-rl/bin/python -m despliegue_v14.pruebas.humo_tcp      # relay and controller against a fake world
```
