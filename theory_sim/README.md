# theory_sim

Simulación, entrenamiento y despliegue. Esta carpeta es la raíz de los imports de Python: todos los comandos se corren desde
aquí con `.venv-rl/bin/python` (ver el README de la raíz para crear el entorno).

## Modelos

| paquete | qué es | estado |
|---|---|---|
| `v13b/` | entorno de V14: planta SWAN, percepción LIDAR, planificador N13, escudo E13, MAPPO | entrenamiento de V14 |
| `v14r/` | `v13b` con márgenes de seguridad a la mitad; mismas políticas, sin reentrenar | simulación de los comparadores |
| `v14s/` | `v14r` con radio de robot configurable (0.18 m en la arena) | desplegado a bordo, 19–20 nov |
| `v15/` | modelo final: capas de despliegue en el lazo, contacto por huella real, prioridad aprendida, aleatorización medida | desplegado; documento en `v15/doc/requisitos_v15.pdf` |
| `v15c/` | confirmatorio de V15, fuera de `v15/` para no alterar su hash | |

`v12/`, `v12b_v3/`, `v12c/`, `despliegue_v12d/`, `v13/` y `analisis_arena/` no son modelos anteriores: contienen sólo los
módulos que importan los paquetes de arriba. `v12/orca_dd.py` es el núcleo ORCA de N13 (LP de RVO2), `v12b_v3/` y `v12c/` su
geometría y `despliegue_v12d/` el detector de pistas del LIDAR. Conservan el nombre del desarrollo porque los manifiestos de
despliegue verifican cada archivo por ruta y sha256.

Políticas desplegadas, protocolos congelados y estado del entrenamiento: `rl/results/v14/` y `rl/results/v15/`. Cada
controlador verifica por sha256 la política y el código contra el protocolo antes de arrancar.

## Métodos comparados

`comparadores/` implementa NH-ORCA, DD-AVOCADO y BB-PSO + RVO con prioridades detrás de la misma interfaz que N13, de modo que
el mismo objeto corre en la simulación y en el robot. Ver [`comparadores/README.md`](comparadores/README.md).

## Despliegue

Cada paquete importa los anteriores sin modificarlos.

| paquete | uso | guía |
|---|---|---|
| `despliegue_v14/` | núcleo de control, relevo ROS 2, difusor OptiTrack, chequeo previo | [`README.md`](despliegue_v14/README.md) |
| `arena_loc/` | localización por mapa de la arena e ICP | [`README.md`](arena_loc/README.md) |
| `despliegue_abordo/` | imagen Docker, sincronización y ejecución en cada Jetson; `rssh.sh` para SSH a los robots | `abordo.sh` |
| `despliegue_v15/` | V15 a bordo: paridad, manifiesto, protocolo de arena del 27 nov | `PROTOCOLO_ARENA_V15.md` |
| `despliegue_marco/` | paquete 2: los cinco planificadores en el mismo marco; estudios 148 M y 149 M | `REPORTE_MARCO_148.md`, `REPORTE_B12_149.md`, `post148/GUIA_FISICO_B12.md` |
| `despliegue_marco3/` | paquete 3: cada método en su marco nativo; serie física final del 11 dic | [`GUIA_M3.md`](despliegue_marco3/GUIA_M3.md), `REPORTE_M3.md` |

## Reproducir

```bash
# pruebas sin robots
for t in v15/tests v14r/tests arena_loc/pruebas comparadores/pruebas despliegue_marco/pruebas; do .venv-rl/bin/python -m pytest -q $t; done
.venv-rl/bin/python -m despliegue_marco3.pruebas.prueba_infra_m3

# entrenamiento de V15 (congela el protocolo y reanuda si se interrumpe)
bash v15/lanzar_v15.sh alfa

# confirmatorio de V15 en los bancos 143 M y 144 M
.venv-rl/bin/python -m v15c.confirmatorio --modelo alfa --procesos 16

# comparadores en el marco nativo: ajuste en 147 M, evaluación en 149 M
.venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 todo --procesos 18

# paridad entre el controlador a bordo y la simulación
.venv-rl/bin/python -m despliegue_marco3.paridad_m3
```

Las corridas físicas necesitan los robots, la red y OptiTrack; el procedimiento está en `despliegue_marco3/GUIA_M3.md`. Los
análisis físicos no se pueden repetir desde el repositorio porque los registros crudos no están incluidos; sus salidas sí
(`despliegue_marco*/resultados/fisico_*/<sesión>/metricas.json`).

## Términos

| término | significado |
|---|---|
| σ | prioridad privada de cada robot, en [0, 1] |
| α | parte de la evasión que asume un robot frente a otro |
| N13 | planificador nominal: restricciones ORCA sobre pistas LIDAR, LP de RVO2, conversión no holónoma |
| E13 | escudo de seguridad de V14/V15 |
| B1, B1h | N13 sin RL; B1h añade la regla a mano α(σ) |
| P_ok | fracción de conflictos en que pasa primero el robot de mayor σ |
| M1 | robot a ≤ 0.25 m de su meta al final de la corrida |
| M15, MN, M0 | marcos de ejecución: capas de V15; escudo neutro igual para todos; sin escudo |
| X_A, X_0 | comparador ajustado en MN; comparador ajustado en M0 |
| 147 M, 148 M, 149 M | bancos de semillas: ajuste, estudio y reserva |

## Cuaderno de hallazgos

`project_findings.md` registra cada estudio en orden: prerregistro, ejecución y resultado. Los reportes citan sus secciones por
número. Secciones de V14 en adelante:

| secciones | tema |
|---|---|
| §AAAAAA-62 a 73 | V14: prerregistro, entrenamiento y confirmatorio |
| §AAAAAA-74 a 75 | localización por la arena |
| §AAAAAA-76 a 106 | robots físicos, despliegue a bordo y arena de V14 |
| §AAAAAA-89 a 94, 110 a 120 | comparadores: fidelidad, reajuste y auditoría |
| §AAAAAA-107 a 109, 114, 121 | V15: requisitos, prerregistro y resultados |
| §AAAAAA-122 a 128 | arena del 27 nov: V15 y comparadores puros |
| §AAAAAA-129 a 132 | paquete 2 y comparadores ajustados |
| §AAAAAA-133 | paquete 3 y serie física final |
