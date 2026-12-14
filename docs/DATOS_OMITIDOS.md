# Datos omitidos del repositorio

El repositorio guarda el código, las políticas entrenadas que se desplegaron, los protocolos congelados y los resultados
**resumidos** (métricas, análisis, figuras). Los datos crudos y las salidas grandes de simulación se quedaron fuera para que el
repositorio pese ~22 MB. Ninguno hace falta para correr los controladores: a bordo se usan las configuraciones pequeñas
(`conf_abordo_b12.json`, `conf_abordo_m3.json`) y las políticas `politica_seleccionada*.npz`, que sí están incluidas.

Cada archivo omitido se identifica por los primeros 16 caracteres de su sha256, para poder verificar una copia entregada aparte.

## Salidas de simulación y análisis

| tamaño | sha256 (16) | ruta original |
|---|---|---|
| 7.1 MB | `cd34cf87aed1e446` | `theory_sim/comparadores/resultados/fisico_20261127/reproduccion_atasco.json` |
| 13.7 MB | `11b506db698cbed5` | `theory_sim/despliegue_marco3/resultados/m0_etapa2_147.json` |
| 54.7 MB | `de68c07750c61d8e` | `theory_sim/despliegue_marco3/resultados/sim_149_m3.json` |
| 17.0 MB | `f59a9da5c08d6983` | `theory_sim/despliegue_marco/resultados/b12_etapa2_147.json` |
| 6.9 MB | `b8342eeba53a586e` | `theory_sim/despliegue_marco/resultados/sim_147_piloto.json` |
| 81.3 MB | `c80c5f358775d53e` | `theory_sim/despliegue_marco/resultados/sim_148_primarios.json` |
| 19.3 MB | `8911d28199f9ec0b` | `theory_sim/despliegue_marco/resultados/sim_148_secundarios.json` |
| 127.3 MB | `39d88942a30bf610` | `theory_sim/despliegue_marco/resultados/sim_149_b12.json` |
| 41.2 MB | `9180be5fb14449da` | `theory_sim/rl/results/v13b/dev.json` |
| 25.6 MB | `a9fd7d29c10fef02` | `theory_sim/rl/results/v14/confirmatorio_banco1.json` |
| 25.6 MB | `086606dd0e8f386d` | `theory_sim/rl/results/v14/confirmatorio_banco2.json` |
| 10.7 MB | `56805039c5e050f1` | `theory_sim/rl/results/v14r/margenes_mitad.json` |
| 93.6 MB | `52d87a03eadabf78` | `theory_sim/rl/results/v15/confirmatorio_alfa.json` |

## Registros físicos crudos

Los registros por tick de cada robot (`*.jsonl`), las salidas de consola y el CSV de OptiTrack de cada sesión de arena viven en
`theory_sim/despliegue_v14/registros/<sesión>/` en la máquina de trabajo. Las métricas que salen de ellos sí están en el
repositorio (`despliegue_marco*/resultados/fisico_*/<sesión>/metricas.json`, `comparadores/resultados/fisico_20261127/`).

| sesión | tamaño | archivos | qué contiene |
|---|---|---|
| `sesion_20261119` | 1.2 GB | 444 | V14 a bordo, barrido de configuración |
| `sesion_20261127` | 636 MB | 305 | V15 (U01–U05) y serie corta de comparadores literales |
| `sesion_20261210` | 510 MB | 148 | paquete 2 (marco MN), 4 brazos intercalados |
| `sesion_20261211` | 902 MB | 388 | paquete 3 (marcos nativos), serie física final, 22 corridas |

Series OptiTrack ya procesadas (`ot_ser.npz`), también omitidas:
- `theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261210/ot_ser.npz` (17.4 MB, sha256 `946932f57c967fad`)
- `theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/ot_ser.npz` (39.0 MB, sha256 `73c98cd7b65be24c`)
- `theory_sim/despliegue_marco/resultados/fisico_b12/sesion_20261127/ot_ser.npz` (3.3 MB, sha256 `3d3901f0668df1c0`)
- `theory_sim/despliegue_marco/resultados/fisico_b12/sesion_20261210/ot_ser.npz` (17.4 MB, sha256 `946932f57c967fad`)

## Imagen de contenedor para los robots

`theory_sim/despliegue_abordo/dist/swan-v14a-arm64.tar.gz` (490 MB, sha256 `a8fb60f7b1e74620…`): imagen Docker arm64
(ROS 2 Humble + Python 3.10 + numpy/scipy/numba/torch) que corre en cada Jetson. Se reconstruye con
`theory_sim/despliegue_abordo/Dockerfile` y `construir.sh`.
