# comparadores

Three avoidance methods without learning, implemented for the SWAN robot and compared with V15 in simulation and in the arena:
NH-ORCA, DD-AVOCADO and BB-PSO + RVO with priorities. `adaptador.AdaptadorComparador` gives them N13's interface, so the same
object runs in simulation (`ep.n13[i]`) and on board (`controlador_comparador.py`).

## Fidelity

| | NH-ORCA | DD-AVOCADO | BB-PSO + RVO |
|---|---|---|---|
| source | Alonso-Mora et al. 2013; ORCA, van den Berg et al. 2011 | Martinez-Baselga et al., T-RO 2025; public code `dmartinezbaselga/AVOCADO` | Sanchez-Vaca, Sanchez-Ante and Abaunza 2026 |
| core | RVO2 LP, α = ½ | RVO2 LP with a per-neighbour opinion, α = 1 − q | candidate velocities outside RVO/VO and BB-PSO optimization of the paper's cost |
| priority σ | not used | not used | P_i = σ |
| nonholonomy | from the paper | from the paper | not covered by the paper: NH-ORCA wrapper (D8) |
| validation | — | matches `src/Agent.cpp` of AVOCADO ([§117](../LAB_NOTEBOOK.md#s117)) | reproduces the paper's tables, 10/10 |

Each method's deviations from its paper are declared in the code (`metodos/bbpso.py`, D1–D8) and in
`PROTOCOLO_ADENDA_20261126.md`. Shared by all three: neighbours are confirmed LIDAR tracks, walls by 10° sector, pose from map
and ICP, arrival at d ≤ 0.15 m.

## Configurations

| name | origin | used in |
|---|---|---|
| `literal` | each paper's parameters | arena 27 Nov, original methods |
| `reajustado` | lowest cost in the SWAN simulation (`ajuste.py`) | simulation, [§94](../LAB_NOTEBOOK.md#s94) |
| X_A | joint tuning in the neutral frame MN, bank 147 M | `despliegue_marco/post148/conf_abordo_b12.json`; final physical series |
| X_0 | joint tuning without shield (M0), same budget | `despliegue_marco3/conf_abordo_m3.json`; simulation only |

`configs.py` freezes `literal` and `reajustado`; `congelado_20261123.sha256` pins the method files.

## Results

- Simulation with literal parameters: all three fall far below N13 ([§92](../LAB_NOTEBOOK.md#s92)–[§94](../LAB_NOTEBOOK.md#s94)),
  mostly because of platform constants that do not fit the SWAN.
- Arena, 27 Nov, original methods: BB-PSO 4/8 arrivals, DD-AVOCADO 2/7, NH-ORCA 0/4, no contacts. NH-ORCA and DD-AVOCADO
  stall turning in place; with perfect perception in simulation the same happens, so it is a property of the method with its
  0.66 m radius (`REPORTE_FISICO_20261127.md`).
- Tuned to the SWAN, the gap to V15 drops from 21–35 pp to 3–8 pp (`despliegue_marco/REPORTE_B12_149.md`,
  `despliegue_marco3/REPORTE_M3.md`).

## Usage

```bash
.venv-rl/bin/python -m comparadores.pruebas.humo_tcp --metodo avocado --config literal   # end to end, no robots
.venv-rl/bin/python -m comparadores.validacion_papers 16                                 # fidelity against the papers
.venv-rl/bin/python -m comparadores.sim_swan 200 16 orca,avocado,bbpso,v14_nominal         # SWAN simulation
```

On board, the comparators launch through the same path as V15: `despliegue_marco3/corrida_m3.py --brazo "ORCA_A|MN"`.
