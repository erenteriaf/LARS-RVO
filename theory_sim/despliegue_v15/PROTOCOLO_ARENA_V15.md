# V15 in the arena: protocol and commands (24 Nov 2026)

Pre-registration: [#109](../LAB_NOTEBOOK.md#s109). Physical criterion: P̂_ok ≥ 0.65 with lower bound > 0.5 (unit = run) and 0
footprint contacts (OptiTrack); time, hesitation and detours are descriptive. The methods without RL run in the same session
(`--metodo` in `despliegue_abordo/lanzar_abordo.py`).

## 0. Before the arena (laptop, `theory_sim`)

Check selection with `cat rl/results/v15/estado.json | grep -A6 seleccion`; `tail rl/results/v15/tras_entrenar.log` must show
`PARIDAD OK (peor 0)` for α and M. If `despliegue_v15/tras_entrenar.sh` did not run: `.venv-rl/bin/python
despliegue_v15/manifiesto_v15.py` and `.venv-rl/bin/python despliegue_v15/prueba_paridad_v15.py --n 3 --seleccionadas alfa,mov`.

## 1. Network, OptiTrack and robots (as for V14, [../despliegue_v14/README.md](../despliegue_v14/README.md))

- `python -m despliegue_v14.chequeo_previo --reponer-red`, then `ot_difusor.py`. Check r4 (it turned half of what it was
  commanded) and re-capture r2's Motive body if it flips.
- On each robot: `despliegue_abordo/rssh.sh rN '~/v14a/theory_sim/despliegue_abordo/abordo.sh contenedor && …/abordo.sh relevo robotN 4781N'`
  (r1 also `--odom-topic /odom --cmd-topic /cmd_vel`; r4 also `abordo.sh tf robot4`).
- V15 code to each robot (adds, does not delete): `bash despliegue_v15/sincronizar_v15.sh rN` (N = 1..4).

## 2. Runs

Diagonal swap ×4; one block = one run per arm in random order, alternating out and return. σ for r1–r4 (Latin square,
`despliegue_v15/planes/sigma_<X>_{ida,regreso}.json`): A = 1, 1, 0, 0; B = 0, 0, 1, 1; C = 1, 0, 0, 1; D = 0, 1, 1, 0; I = ½ for
all (tie-break).

Arms: **V15-learned** and **V15-hand** (model M if it passed selection, otherwise α), **B1h** (nominal with hand-written rule),
and the methods without RL. Order A, B, C, D, then I; repeat A–D if time allows. About 3 min per run.

```
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag v15_<brazo>_<X>_<P> --modo MODO --variante aprendida --plan despliegue_v15/planes/sigma_<X>_<P>.json
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag v15_<brazo>_<X>_<P> --modo MODO --variante mano      --plan despliegue_v15/planes/sigma_<X>_<P>.json
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag b1h_<X>_<P>        --modo nominal --variante mano   --plan despliegue_v15/planes/sigma_<X>_<P>.json
```

X = A..D/I, P = ida|regreso, MODO = alfa|mov. Defaults: no blocking, OptiTrack recovery only after > 1 s lost, map
`mapa_arena_20261119b.npz` (rebuild with `despliegue_abordo/mapa_20261119b.py` if boxes moved). Stop: Ctrl-C in the launcher or
`abordo.sh alto`; stop everything: `abordo_v15.sh parar`.

## 3. Measurement

After copying the on-board logs to the session folder:

```
.venv-rl/bin/python despliegue_v15/analizar_arena_v15.py TAG1 TAG2 ... [--ses DIR] [--csv OT.csv] --salida rl/results/v15/arena_<brazo>.json
```

One call per arm, with the simulation's definitions: P_ok (conflicts |Δσ| >= 0.5, `v15.conflictos`, OptiTrack at 10 Hz),
footprint contacts (`v15.huella`, 50 Hz), arrival time, hesitation, path ratio and excess rotation; aggregate P̂_ok with a
one-sided 95 % lower bound (t). Defaults for `--ses`/`--csv` come from `analisis_arena/corrida_20261119.py`. Tested on 4 V14 runs from 19 Nov (σ 1/.67/.33/0): P̂_ok 0.58
(bound 0.21), 0 contacts, excess rotation 85–735°.
