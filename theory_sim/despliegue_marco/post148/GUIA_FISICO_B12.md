# Tuned comparators on board (ORCA_A / AVOCADO_A / BBPSO_A)

On-board path for the tuned comparators of [#130](../../LAB_NOTEBOOK.md#s130). It touches no frozen file: it registers the three arms in
the package 2 core from `post148/` and builds them exactly as the 149 M simulation does. Everything else follows the package 2
physical-day plan (`despliegue_marco/DIA_MARCO.md`, not included in this repository); only steps 1 and 4 change.

## Before the arena (laptop)

```bash
.venv-rl/bin/python -m despliegue_marco.post148.paridad_b12 --n 2 --k 2
```
Must end in `COMPUERTA b12 a bordo: OK`. Checks kw and radius equal to 149 M, on-board core ↔ simulation with |Δu| = 0, and exact
reproduction of 24 stored 149 M episodes.

```bash
.venv-rl/bin/python -m despliegue_marco.post148.humo_tcp_b12 BBPSO_A MN
```
Must print `HUMO OK` (full controller against a fake world on 127.0.0.1).

## 1. Sync (replaces step 1 of the plan)

```bash
for r in r1 r2 r3 r4; do bash despliegue_marco/post148/sincronizar_b12.sh $r; done
```
Does what `sincronizar_marco.sh` does and also copies `post148/{abordo_b12.py, abordo_b12.sh, conf_abordo_b12.json, manifiesto_b12.json}`.

## 3. Precompile

As in the plan, with the literals; the X_A use the same compiled functions.
```bash
... abordo_marco.sh precalentar V15a BBPSO ORCA
```

## 4. One run (replaces step 4 of the plan)

Both series arms use the SAME path (`corrida_b12`), so only the planner changes:
```bash
.venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --brazo "BBPSO_A|MN" --sentido ida --posicionar
```
```bash
.venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --brazo "V15a|MN" --sentido ida --posicionar
```

Each robot also logs a `b12` event with the arm, its configuration and the sha256 of `abordo_b12.py` and `conf_abordo_b12.json`. If the
`.out` shows "NO ARRANCA (b12)", the robot's copy does not match the manifest: run `sincronizar_b12.sh` again.

## The pre-registered series ([#131](../../LAB_NOTEBOOK.md#s131))

### Preconditions: if one fails, the series is not run

1. **r4.** With the relay running, on robot 4 (informative for the other three: change robot4, the port and `r4_pre`).
   ```bash
   despliegue_abordo/rssh.sh r4 'docker exec v14a bash -c "cd /ts && /opt/v14/bin/python -m despliegue_marco.post148.prueba_r4 --robot robot4 --puerto 47814 --vmax 0.20 --sin-ot --archivo-alto /reg/ALTO_r4 --registro-base /reg/r4_pre_$(date +%H%M%S)"'
   ```
   Sends (0.09, +1.05) for 3 s, then (0.09, −1.05) for 3 s. Must end in `PRECONDICIÓN r4: PASA`: odometry mean |ω| ≥ 0.7 rad/s over the
   last 2 s of each command. If the relay does not accept two consecutive sessions, run with `--un-sentido +` and then `--un-sentido -`.
   Ports: r1 47811, r2 47812, r3 47813, r4 47814 (`lanzar_abordo_v15.PUERTO`). Download the log to the session.
2. **G4.** Warm-up pass of BBPSO_A, then check:
   ```bash
   .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --precalentar --brazo "BBPSO_A|MN"
   ```
   ```bash
   .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --bajar mrcpre_BBPSO_A_MN_HHMMSS
   ```
   ```bash
   SWAN_SESION=$SWAN_SESION .venv-rl/bin/python -m despliegue_marco.post148.analizar_fisico_b12 --g4 mrcpre_BBPSO_A_MN_HHMMSS
   ```
   Must print `G4 OK`: cycles > 100 ms < 5 % on every robot.

### Equality between arms (amendment 2)

- **Battery:** log each robot's voltage before every run. The minimum is fixed before the session; a robot below it gets a new battery
  before the next run, whatever the arm.
- **Operator STOP:** only if two robots, or a robot and a structure, are about to touch (< 5 cm by eye), or a robot leaves the arena.
  Log the reason.
- **Arena:** before the series, photograph the arena and check that the diagonal boards are where the map puts them (ICP residual of the
  first scan). If they moved, B5 does not apply; declare it.

### ABBA order (drawn with seed 20261209)

| run | arm | direction |
|---|---|---|
| 1 | V15a\|MN | ida (out) |
| 2 | BBPSO_A\|MN | ida (out) |
| 3 | BBPSO_A\|MN | regreso (back) |
| 4 | V15a\|MN | regreso (back) |

If only 2 runs fit, they are runs 1 and 2. ORCA_A|MN runs only after the 4 (out and back) and is descriptive. An invalid run is
repeated **at most once**, immediately (before the next in the order), same arm and direction. An operator safety STOP is a valid,
failed run. No run is repeated to replace a failure.

### Analysis (end of session)

```bash
SWAN_SESION=$SWAN_SESION .venv-rl/bin/python -m despliegue_marco.post148.analizar_fisico_b12
```
Prints, per run: validity; M1 (robots ≤ 0.25 m from goal) and M2 (in-place turning); minimum footprint clearance and any contact; the
grade against the B5 bands (consistent or discrepant). Writes `despliegue_marco/resultados/fisico_b12/<sesión>/metricas.json`. The
script's sha256 must match the one logged in [#131](../../LAB_NOTEBOOK.md#s131).
