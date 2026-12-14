# arena_loc

Localización global a bordo, sin OptiTrack en el lazo.

## Mapa + ICP (desplegado)

`mapa_icp.py` compara cada barrido del LIDAR con un mapa de puntos fijo de la arena (paredes, cajas, tablas de esquina) por ICP
2D y corrige la pose propagada por odometría. Busca el rumbo al arrancar y descarta correcciones degeneradas. OptiTrack da la
pose inicial y una pose de rescate que el robot sólo usa tras más de 1 s sin corrección; cada uso queda registrado.

El mapa se construye una vez con barridos quietos y la pose de OptiTrack (`despliegue_abordo/mapa_20261119b.py` →
`mapa_arena_20261119b.npz`) y debe rehacerse si se mueven los objetos de la arena. El controlador lo usa con
`--fuente-pose mapa`. En la arena del 19 nov el error final fue de 0.09–0.13 m y el p95 de localización de 0.08–0.12 m
(§AAAAAA-102).

## Rectángulo de paredes (primera versión)

`detector.py`, `ajuste.py`, `localizador.py`, `calibracion.py` y `firma.py` ajustan las cuatro paredes a cada barrido con un EKF
iterado. Validado fuera de línea contra OptiTrack (§AAAAAA-74 y 75): 6–7 cm de error, frente a ≤ 5 cm prerregistrados. Se
abandonó porque la arena real no es un rectángulo. `fuente_v14.py` lo conecta al controlador; `ir_a.py` y `navegador.py` son
el nodo de navegación punto a punto usado para validarlo.

```bash
.venv-rl/bin/python -m pytest -q arena_loc/pruebas
.venv-rl/bin/python -m arena_loc.simulacion --n 100
```
