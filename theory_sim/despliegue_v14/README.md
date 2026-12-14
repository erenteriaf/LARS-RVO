# despliegue_v14

Infraestructura de control de un robot. La usan V14, V15 y los comparadores: los paquetes posteriores cambian el núcleo y
dejan esta capa igual.

```
robot: micro-ROS, LIDAR, odometría ──DDS──> relevo (ROS 2 Humble) ──TCP──> controlador ──> /cmd_vel
                                                                  ALTO ──┘
Motive ──NatNet──> ot_difusor ──UDP──> controlador (pose inicial, rescate) y CSV de medición
```

| archivo | función |
|---|---|
| `nucleo_v14.py` | núcleo sin E/S: reproduce `entorno.step` del paquete de entrenamiento para un robot (percepción → N13 → política → escudo → mando) |
| `controlador_v14.py`, `enlace.py`, `marcos.py` | lazo a 10 Hz alrededor del núcleo: entradas, vigilancias, registro JSONL |
| `relevo.sh`, `relevo_control_humble.py`, `nucleo_relevo.py`, `protocolo.py` | puente ROS 2 ↔ TCP; perro guardián de 0.25 s y mando cero con datos viejos |
| `alto.sh`, `alto.py` | ALTO enclavado por archivo y por puerto |
| `ot_difusor.py`, `ot_qref.py` | un solo cliente NatNet por sesión; orientación de referencia de cada cuerpo |
| `chequeo_previo.py` | antes de cada serie, sin mover robots: ping, odometría, barrido y TF por el relevo, OptiTrack fresco y metas libres |
| `prueba_frenado.py`, `analizar_frenado.py`, `orden_rayos.py`, `tf_laser.sh` | caracterización del robot: frenado, desfase de rumbo, orden de rayos del LIDAR, TF del láser |
| `prueba_paridad.py`, `resultados/paridad*.json` | el núcleo reproduce la simulación tick a tick |
| `manifiesto_v14r.json`, `manifiesto_v14s.json` | sha256 del paquete de simulación; el controlador no arranca si no coincide |
| `VERIFICACION_INFORME.md` | revisión independiente del 15 nov y los cambios que motivó |

El núcleo selecciona el paquete con `V14_PAQUETE` (`v13b`, `v14r` o `v14s`) y la política con `--modo nominal|alfa|mov`.
Desde el 19 nov el controlador corre dentro de cada Jetson (`despliegue_abordo/abordo.sh`); en la laptop queda sólo
`ot_difusor.py` para medir.

```bash
.venv-rl/bin/python -m despliegue_v14.prueba_paridad        # paridad con la simulación
.venv-rl/bin/python -m despliegue_v14.pruebas.humo_tcp      # relevo y controlador con un mundo falso
```
