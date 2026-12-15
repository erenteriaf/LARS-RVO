# theory_sim

Simulation, training and deployment. This folder is the root of the Python imports: run every command from here with
`.venv-rl/bin/python` (see the top-level README to create the environment).

## Models

| package | what it is | role |
|---|---|---|
| `v13b/` | V14 environment: SWAN plant, LIDAR perception, N13 planner, E13 shield, MAPPO | V14 training |
| `v14r/` | `v13b` with half safety margins; same policies, not retrained | simulation of the comparators |
| `v14s/` | `v14r` with a configurable robot radius (0.18 m in the arena) | deployed on board, 19–20 Nov |
| `v15/` | final model: deployment layers in the loop, contact by real footprint, learned priority, measured randomization | deployed; model in [`MODEL.md`](MODEL.md), requirements in `v15/doc/requirements_v15.pdf` |
| `v15c/` | V15 confirmatory study, kept outside `v15/` so its hash does not change | |

`v12/`, `v12b_v3/`, `v12c/`, `despliegue_v12d/`, `v13/` and `analisis_arena/` are not earlier models: they hold only the
modules the packages above import. `v12/orca_dd.py` is the ORCA core of N13 (RVO2 linear program), `v12b_v3/` and `v12c/` its
geometry, and `despliegue_v12d/` the LIDAR track detector. They keep their development names because the deployment manifests
check each file by path and sha256.

Deployed policies, frozen protocols and training state: `rl/results/v14/` and `rl/results/v15/`. Each controller checks the
policy and the code against the protocol by sha256 before it starts.

## Comparison methods

`comparadores/` implements NH-ORCA, DD-AVOCADO and BB-PSO + RVO with priorities behind the same interface as N13, so the same
object runs in simulation and on the robot. See [`comparadores/README.md`](comparadores/README.md).

## Deployment

Each package imports the previous ones without modifying them.

| package | use | guide |
|---|---|---|
| `despliegue_v14/` | control core, ROS 2 relay, OptiTrack broadcaster, pre-run check | [`README.md`](despliegue_v14/README.md) |
| `arena_loc/` | localization by arena map and ICP | [`README.md`](arena_loc/README.md) |
| `despliegue_abordo/` | Docker image, sync and execution on each Jetson; `rssh.sh` for SSH to the robots | `abordo.sh` |
| `despliegue_v15/` | V15 on board: parity, manifest, 27 Nov arena protocol | `PROTOCOLO_ARENA_V15.md` |
| `despliegue_marco/` | package 2: the five planners in the same frame; studies on banks 148 M and 149 M | `REPORTE_MARCO_148.md`, `REPORTE_B12_149.md`, `post148/GUIA_FISICO_B12.md` |
| `despliegue_marco3/` | package 3: each method in its native frame; final physical series, 11 Dec | [`GUIA_M3.md`](despliegue_marco3/GUIA_M3.md), `REPORTE_M3.md` |

## Reproduce

```bash
# tests, no robots needed
for t in v15/tests v14r/tests arena_loc/pruebas comparadores/pruebas despliegue_marco/pruebas; do .venv-rl/bin/python -m pytest -q $t; done
.venv-rl/bin/python -m despliegue_marco3.pruebas.prueba_infra_m3

# V15 training (freezes the protocol and resumes if interrupted)
bash v15/lanzar_v15.sh alfa

# V15 confirmatory study on banks 143 M and 144 M
.venv-rl/bin/python -m v15c.confirmatorio --modelo alfa --procesos 16

# comparators in their native frame: tuning on 147 M, evaluation on 149 M
.venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 todo --procesos 18

# parity between the on-board controller and the simulation
.venv-rl/bin/python -m despliegue_marco3.paridad_m3
```

Physical runs need the robots, the network and OptiTrack; the procedure is in `despliegue_marco3/GUIA_M3.md`. Physical
analyses cannot be rerun from the repository because the raw logs are not included; their outputs are
(`despliegue_marco*/resultados/fisico_*/<session>/metricas.json`).

## Terms

| term | meaning |
|---|---|
| σ | private priority of each robot, in [0, 1] |
| α | share of an avoidance that a robot takes on |
| N13 | nominal planner: ORCA constraints on LIDAR tracks, RVO2 LP, nonholonomic conversion |
| E13 | safety shield of V14/V15 |
| B1, B1h | N13 without RL; B1h adds the hand rule α(σ) |
| P_ok | fraction of conflicts (priorities differing by ≥ 0.5) in which the higher-σ robot makes ≥ 0.1 m more progress; ties count as incorrect |
| M1 | robot within 0.25 m of its goal at the end of the run |
| M15, MN, M0 | execution frames: V15 layers; neutral shield, the same for every method; no shield |
| X_A, X_0 | comparator tuned in MN; comparator tuned in M0 |
| 147 M, 148 M, 149 M | seed banks: tuning, study and held-out |

## Lab notebook

[`LAB_NOTEBOOK.md`](LAB_NOTEBOOK.md) records every study in order: pre-registration, execution and result. It starts at entry
#62; earlier entries cover models before V14 and are not included. Reports cite entries by number (#NN).

| entries | topic |
|---|---|
| [#62](LAB_NOTEBOOK.md#s62)–[#73](LAB_NOTEBOOK.md#s73) | V14: pre-registration, training and confirmatory study |
| [#74](LAB_NOTEBOOK.md#s74)–[#75](LAB_NOTEBOOK.md#s75) | localization from the arena walls |
| [#76](LAB_NOTEBOOK.md#s76)–[#106](LAB_NOTEBOOK.md#s106) | physical robots, on-board deployment and V14 in the arena |
| [#89](LAB_NOTEBOOK.md#s89)–[#94](LAB_NOTEBOOK.md#s94), [#110](LAB_NOTEBOOK.md#s110)–[#120](LAB_NOTEBOOK.md#s120) | comparators: fidelity, retuning and audit |
| [#107](LAB_NOTEBOOK.md#s107)–[#109](LAB_NOTEBOOK.md#s109), [#114](LAB_NOTEBOOK.md#s114), [#121](LAB_NOTEBOOK.md#s121) | V15: requirements, pre-registration and results |
| [#122](LAB_NOTEBOOK.md#s122)–[#128](LAB_NOTEBOOK.md#s128) | arena, 27 Nov: V15 and the original comparators |
| [#129](LAB_NOTEBOOK.md#s129)–[#132](LAB_NOTEBOOK.md#s132) | package 2 and tuned comparators |
| [#133](LAB_NOTEBOOK.md#s133) | package 3 and the final physical series |
