# Deployment package 3: operating guide ([#133](../LAB_NOTEBOOK.md#s133))

Author: Emiliano Rafael Renteria Flores. Package prepared on 11 Dec 2026; everything tested offline, without robots.

## Changes from package 2

| | package 2 ([#129](../LAB_NOTEBOOK.md#s129)–[#132](../LAB_NOTEBOOK.md#s132)) | package 3 |
|---|---|---|
| V15a framework | MN (neutral EN shield + C5n) | **M15**, the framework it was trained in |
| Comparators | X_A tuned inside MN | **X_0 retuned in M0** (no external shield), same budget and criterion as [#130](../LAB_NOTEBOOK.md#s130) |
| MN | main framework | secondary reference (12 runs already, [#132](../LAB_NOTEBOOK.md#s132)) |
| Loop schedule | 100 ms grid; a late tick skips to the next slot (BBPSO_A at 200 ms) | re-anchored: period = max(100 ms, tick duration) |
| Odometry stamped after tick start | pose discarded, arming delayed (r3: 15 s) | accepted if ≤ 50 ms late |
| Unresponsive motor | undetected (r4 in BBPSO_A_MN_4) | warning at 3 s, STOP of that robot at 8 s |
| Start | each robot arms when ready (r3: 6 s late in 3 runs) | **GO barrier**: all wait in LISTO, the launcher sends GO at once |
| G4 | cycles > 100 ms < 5 % | **G4′**: period p95 ≤ 130 ms and > 150 ms ≤ 5 % |
| Analysis | start ≤ 0.10 m/±20°, no strata, fails with V15a | start ≤ 0.25 m with free heading, strata, M1 at 90 s, OptiTrack guard, hardware failure |

The infrastructure fixes do not touch the planner or the layers: with the same inputs the command equals package 2's. They are the same
for every arm.

## Arms

- `V15a|M15`
- `ORCA_0|M0`, `AVOCADO_0|M0`, `BBPSO_0|M0`. An X_0 runs unshielded only if it passes safety gate **G-S** (contacts in 149 M ≤ 0.005,
  upper 97.5 % CI ≤ 0.01). Otherwise that method runs as `X_A|MN` and is reported as needing the shield.

## Before the day (laptop)

1. Simulation: `.venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 todo --procesos 18` (≈ 3–4 h; resumes). Runs the 147 M tuning,
   stage 2 and the 149 M evaluation; outputs in `despliegue_marco3/resultados/`.
2. Generate the on-board path: `.venv-rl/bin/python -m despliegue_marco3.abordo_m3 --generar` (writes `conf_abordo_m3.json` and
   `manifiesto_m3.json`).
3. Gate **G-P3**: `.venv-rl/bin/python -m despliegue_marco3.paridad_m3` must print `COMPUERTA G-P3 … OK`.
4. Robot-free tests:
   - `.venv-rl/bin/python -m despliegue_marco3.pruebas.prueba_infra_m3` (I1, I2, I3 and the barrier);
   - `.venv-rl/bin/python -m despliegue_marco3.pruebas.humo_tcp_m3 ORCA_0 M0 --go-tras 4 /tmp/GO_humo`.
5. Simulation analysis (primaries and G-S): see [#133](../LAB_NOTEBOOK.md#s133).

## The day (in order)

1. **Battery.** No voltage telemetry: charge every robot beforehand and swap batteries every ~1 h of series. r1 died midway through #132.
2. **OptiTrack.** In #132 r2's body tilt rose from 2° to 45° over the session, r3's and r4's from ~2° to 10–16°, and r1's body appeared
   flipped (162–165°) in two runs; hence the r1–r2 OptiTrack contact in ORCA_A_MN_1 is not credible (r2's LIDAR tracks never went below
   0.52 m). Before the series: check the markers (are they coming loose?), recreate the rigid bodies with the robot flat, move each robot
   alone to confirm its ID, and check tilt < 10° in `estado`. The analysis flags "OT not reliable" if median tilt > 20° or median
   |OT − ICP| > 0.15 m.
3. **r4.** Moves at 65–75 % of the command and barely turns while moving (hardware). Decide whether it takes part; if so, the analysis
   stratifies it, and the watchdog stops it if it stays commanded without moving for 8 s.
4. Sync each robot: `bash despliegue_marco3/sincronizar_m3.sh rN`. Precompile on each robot:
   `despliegue_marco/abordo_marco.sh precalentar V15a ORCA AVOCADO BBPSO`.
5. **G4′ per arm** (20 s, unarmed):
   - `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --precalentar --brazo "BBPSO_0|M0"`;
   - then `… -m despliegue_marco3.analisis.analizar_fisico_m3 --g4p mrcpre_BBPSO_0_M0_HHMMSS`.
6. **Runs:** `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --brazo "V15a|M15" --sentido ida [--posicionar]`,
   always with `--hasta-llegar`. The launcher waits for `LISTO_GO` from every robot and sends GO; if one is missing after 120 s it warns
   and does not send GO: stop with Ctrl-C and repeat.
7. Proposed plan (#133 B3): 4 arms in interleaved blocks alternating out and back; ≥ 4 runs per arm (2 out, 2 back); start ≤ 0.25 m with
   free heading; stratum r2–r4 if r1 has no battery.
8. Analysis: `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.analisis.analizar_fisico_m3`. Output in
   `resultados/fisico_m3/<sesión>/metricas.json`.

## Files

| file | what it is |
|---|---|
| `abordo_m3.py`, `abordo_m3.sh` | on-board controller (wraps `post148/abordo_b12` → `controlador_marco`) |
| `lanzar_m3.py`, `corrida_m3.py` | launcher with GO barrier and operator helper (import package 2's) |
| `sincronizar_m3.sh` | copies package 2 + X_A + package 3 to the robot |
| `sim/ajuste_m0.py` | M0 tuning, stage 2 and 149 M evaluation (imports the BO from `post148/b12.py`) |
| `paridad_m3.py` | gate G-P3 |
| `analisis/analizar_fisico_m3.py` | adapted physical analysis and G4′ |
| `diagnostico/cadena_mando.py` | how much the shield changes the command, tick by tick |
| `pruebas/` | infrastructure tests and TCP smoke test |

Nothing in `despliegue_marco/`, `post148/`, `comparadores/`, `v15/` or `despliegue_v15/` was modified.
