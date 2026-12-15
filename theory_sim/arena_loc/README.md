# arena_loc

Global localization on board, without OptiTrack in the loop.

## Map + ICP (deployed)

`mapa_icp.py` matches each LIDAR scan against a fixed point map of the arena (walls, boxes, corner boards) with 2D ICP and
corrects the pose propagated by odometry. It searches the heading at start-up and rejects degenerate corrections. OptiTrack
gives the initial pose and a rescue pose that the robot uses only after more than 1 s without a correction; every use is
logged.

The map is built once from stationary scans and the OptiTrack pose (`despliegue_abordo/mapa_20261119b.py` →
`mapa_arena_20261119b.npz`) and must be rebuilt if the arena objects move. The controller uses it with `--fuente-pose mapa`.
In the 19 Nov arena session the final error was 0.09–0.13 m and the localization p95 0.08–0.12 m ([#102](../LAB_NOTEBOOK.md#s102)).

## Wall rectangle (first version)

`detector.py`, `ajuste.py`, `localizador.py`, `calibracion.py` and `firma.py` fit the four walls to each scan with an iterated
EKF. Validated offline against OptiTrack ([#74](../LAB_NOTEBOOK.md#s74)–[#75](../LAB_NOTEBOOK.md#s75)): 6–7 cm error, against
≤ 5 cm pre-registered. It was dropped because the real arena is not a rectangle. `fuente_v14.py` connects it to the controller;
`ir_a.py` and `navegador.py` are the point-to-point navigation node used to validate it.

```bash
.venv-rl/bin/python -m pytest -q arena_loc/pruebas
.venv-rl/bin/python -m arena_loc.simulacion --n 100
```
