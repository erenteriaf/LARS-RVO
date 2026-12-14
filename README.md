# LARS-RVO

*Learned Adaptive Responsibility Sharing for Reciprocal Velocity Obstacles*

Cuatro robots diferenciales cruzan una arena sin comunicarse entre sí. Una política de aprendizaje por refuerzo, ejecutada a
bordo de cada robot, decide quién cede el paso según una prioridad privada.

Proyecto integrador de Sistemas Multi-Robóticos, Tecnológico de Monterrey, 2026. Autor: Emiliano Rafael Renteria Flores.

## Problema

Cada robot SWAN conoce sólo su LIDAR, su odometría, su meta y su prioridad σ ∈ [0, 1]. Ningún robot recibe datos de otro, ni
directamente ni a través de la laptop. Cuando dos trayectorias se cruzan, debe pasar primero el de mayor σ, sin contacto y sin
interbloqueo, en una arena de 3.94 m.

## Método

1. **Planificador nominal N13.** Convierte las pistas del LIDAR en restricciones de velocidad tipo ORCA, resuelve el programa
   lineal de RVO2 y traduce el resultado a un mando no holónomo.
2. **Política MAPPO con red recurrente.** Ajusta α, la parte de la evasión que asume cada robot, a partir de σ y de lo que
   percibe. V14 la entrena sobre N13; V15 la entrena con las capas de despliegue dentro del entorno y aprende el derecho de paso
   sin regla a mano.
3. **Capas de despliegue.** Escudo de seguridad, desbloqueo y llegada por pose estimada.
4. **Ejecución a bordo.** Todo el lazo corre en la Jetson Nano de cada robot, con localización por mapa de la arena e ICP. La
   laptop envía inicio, meta y arranque, y mide con OptiTrack.

```
laptop ──SSH──> Jetson Nano (contenedor ROS 2 Humble)
   │              relevo ── controlador: percepción → N13 → política → escudo → mando
   │              micro-ROS ── ESP32: PI por rueda, odometría        RPLIDAR A1
   └── OptiTrack: posición inicial y medición
```

## Resultados

Los confirmatorios en simulación se prerregistraron en `theory_sim/project_findings.md` antes de correrse; una hipótesis pasa
sólo si pasa en los dos bancos de semillas. Las series físicas son descriptivas.

| estudio | resultado | fuente |
|---|---|---|
| V14, simulación (bancos 137 M y 138 M) | V14-M baja el costo J_σ a 0.64 del nominal sin más contactos. V14-α no llega a la reducción exigida (0.97 > 0.95). En ninguno la prioridad ordena las llegadas | §AAAAAA-73 |
| V14 a bordo, arena 19–20 nov | 8 configuraciones, 32/32 llegadas; error final 0.09–0.13 m | §AAAAAA-102 |
| V15, simulación (bancos 143 M y 144 M) | V15-α con prioridad aprendida pasa todas las hipótesis: P_ok 0.548 frente a 0.489 y 0.507 de la regla a mano, 4 % más rápida, contactos 0.28 % | §AAAAAA-121 |
| V15 en la arena, 27 nov | 5 corridas válidas, todos los robots llegan, 0 contactos. P_ok 0.43, por debajo del criterio físico de 0.65 | §AAAAAA-126 |
| Comparación en simulación (149 M), cada método en su marco nativo | V15 supera en éxito a NH-ORCA, DD-AVOCADO y BB-PSO + RVO por 3.5, 5.0 y 3.4 pp. La ventaja se concentra en el intercambio simétrico de 4 robots | §AAAAAA-133 |
| Atribución (149 M, marco neutro) | V15 frente a N13 sin RL: −0.4 pp de éxito [−2.5, +1.6] y +10.8 pp de P_ok | `REPORTE_B12_149.md` |
| Serie física final, 11 dic | Los comparadores corren ajustados y con escudo neutro, porque sin él fallan la compuerta de seguridad. Robots que llegan a ≤ 0.25 m de su meta: V15 19/20, NH-ORCA 23/24, DD-AVOCADO 15/16, BB-PSO 18/20. Mediana de llegada 38.5, 67.8, 41.4 y 46.5 s. 0 contactos | `metricas.json` |

P_ok es la fracción de conflictos en que pasa primero el robot de mayor prioridad. La fila de atribución es la lectura central:
la ventaja en éxito proviene del planificador N13; lo que aporta el aprendizaje es el orden de paso. En la arena, con 4 a 6
corridas por método, los cuatro llegan casi siempre y ninguno choca; la serie no tiene potencia para ordenarlos.

## Contenido

| carpeta | contenido |
|---|---|
| [`theory_sim/`](theory_sim/) | modelos V14 y V15, métodos comparados, localización, paquetes de despliegue, resultados y cuaderno de hallazgos |
| [`Hackerboard Firmware/`](Hackerboard%20Firmware/) | firmware del ESP32, servicios de la Jetson, driver del LIDAR, red de pruebas y flasheo |
| [`Observer_GUI/optitrack/`](Observer_GUI/optitrack/) | cliente NatNet para OptiTrack Motive |
| [`docs/`](docs/) | datos omitidos del repositorio |

Los nombres de carpeta son los que corrieron en los robots: varios scripts calculan rutas relativas y los manifiestos
verifican cada archivo por sha256.

## Uso

```bash
cd theory_sim
python3.12 -m venv .venv-rl && .venv-rl/bin/pip install -r requirements-rl.lock.txt
for t in v15/tests v14r/tests arena_loc/pruebas comparadores/pruebas despliegue_marco/pruebas; do .venv-rl/bin/python -m pytest -q $t; done
```

Cada suite corre en su propio proceso: las de `v15` fijan `V13B_PERFIL=v15` y esa variable rompe las de `v14r` si comparten proceso.

Los comandos de entrenamiento, confirmatorios y despliegue están en [`theory_sim/README.md`](theory_sim/README.md).

## Licencia

MIT (`LICENSE`). Las piezas tomadas de RVO2, AVOCADO, esptool y pySerial conservan su licencia; ver
[`THIRD_PARTY.md`](THIRD_PARTY.md).

## Datos omitidos

Los registros crudos de la arena (3.2 GB), las salidas grandes de simulación y la imagen Docker de los robots no están en el
repositorio. [`docs/DATOS_OMITIDOS.md`](docs/DATOS_OMITIDOS.md) los lista con tamaño y sha256. Ninguno es necesario para
correr los controladores.
