# Review of physical series #132 and deployment package 3

> This report was written before the final physical series of 11 Dec 2026. The result of that series is in
> [`resultados/fisico_m3/sesion_20261211/metricas.json`](resultados/fisico_m3/sesion_20261211/metricas.json) and in the
> [root README](../../README.md).

Emiliano Rafael Renteria Flores, 11 Dec 2026. Pre-registration: [#133](../LAB_NOTEBOOK.md#s133). All analysis is offline. Series:
[#132](../LAB_NOTEBOOK.md#s132).

## 1. Summary

- **The "nerf" comes from framework MN, not from a physical fault, and hits every method.** The EN shield changed the command in 23 % of
  V15a's ticks, 25 % of ORCA_A's, 26 % of AVOCADO_A's and 6 % of BBPSO_A's (full stop in 19–22 %; BBPSO_A 5 %), as 149 M predicts
  (24–36 %). In 148 M, MN costs V15a 5 pp (0.784 → 0.732) and the literal comparators 2–4 pp, and removes BBPSO's contacts (19 % in M0,
  0 % in MN). V15a suffers more because it was trained inside M15, while the X_A were tuned inside MN.
- **Four code fixes:** BBPSO_A's 200 ms loop, late arming from "future"-stamped odometry, an undetected dead motor, start-up skew between
  robots; plus an analysis not adapted to the day's changes.
- **Package 3** (`despliegue_marco3/`) runs each method in its native framework: V15a|M15, comparators retuned in M0 with the
  [#130](../LAB_NOTEBOOK.md#s130) budget, MN as reference, with the same infrastructure fixes for all. Robot-free tests pass; the M0
  comparator simulation is running.

## 2. Preliminary results (12 runs, 10 Dec 2026)

Adapted analysis (`analisis/analizar_fisico_m3.py`): start ≤ 0.25 m with free heading (0.15 m in the first two), arming within ≤ 3 s
across robots, M1 = robots ≤ 0.25 m from goal at the end. T = arrival at 0.15 m (OT) from the robot's first own motion. "shield" =
fraction of ticks where EN changes the command.

| run | robots | valid | M1 | arrival T (s) | shield | period p95 | min footprint |
|---|---|---|---|---|---|---|---|
| V15a_MN_1 | r1–r4 | yes | 4/4 | 40, 39 (r1, r2 arrived at 0.15–0.25 m) | 0.12–0.48 | 100 ms | +0.24 |
| AVOCADO_A_MN_1 | r1–r4 | yes | 4/4 | 56 | 0.27–0.45 | 100 ms | +0.23 |
| BBPSO_A_MN_1 | r1–r4 | no (r3 armed 19 s late) | 3/4 | 55, 50 | 0.01–0.26 | **200 ms** | +0.40 |
| BBPSO_A_MN_2 | r1–r4 | yes | 4/4 | 44, 49, 92 | 0.00–0.21 | **200 ms** | +0.20 |
| ORCA_A_MN_1 | r1–r4 | no (r1 battery dead, no log) | 3/4 | 45, 78 | 0.19–0.49 | 100 ms | −0.04 (r1 OT body flipped: not credible) |
| AVOCADO_A_MN_2 | r2–r4 | no (r3 started 5.6 s late) | 3/3 | 40, 32, 52 | 0.16–0.30 | 100 ms | +0.29 |
| BBPSO_A_MN_3 | r2–r4 | yes | 3/3 | 30, 37, 93 | 0.00–0.13 | **200 ms** | +0.27 |
| ORCA_A_MN_2 | r2–r4 | yes | 3/3 | 23, 24, 50 | 0.01–0.26 | 100 ms | +0.23 |
| V15a_MN_2 | r2–r4 | no (r3 started 6.0 s late) | 3/3 | 41 | 0.03–0.26 | 100 ms | +0.24 |
| V15a_MN_3 | r2–r4 | no (r3 started 6.1 s late) | 3/3 | 31, 40, 48 | 0.13–0.45 | 100 ms | +0.28 |
| AVOCADO_A_MN_3 | r2–r4 | yes | 3/3 | 22, 63 | 0.11–0.24 | 100 ms | +0.41 |
| BBPSO_A_MN_4 | r2–r4 | no (r4 motor dead from 14 s) | 2/3 | 25, 34 | 0.00 | **200 ms** | — |

Valid runs bring all robots home in every arm; time differences are dominated by r4. One run per arm and stratum makes this a pilot, not
a method comparison. No credible contact (the one in ORCA_A_MN_1 comes from a miscalibrated OptiTrack body). 6 of 12 runs are valid; five
of the invalid ones fail for reasons package 3 fixes or detects (section 3), the sixth for r1's battery.

## 3. Faults fixed in code

| # | what happened | evidence | fix in package 3 |
|---|---|---|---|
| I1 | **BBPSO_A at 200 ms.** A late tick makes the package 2 scheduler skip to the next 100 ms slot. | Tick p50 94–108 ms (core 63–70 + ~30 perception); > 100 ms in 35–63 % of ticks (V15a/ORCA: 38 ms, 0 %). Cause of the G4 failure. | Re-anchor: period = max(100 ms, tick). Test: with 105 ms ticks the period goes from 200 to 105 ms; at 40 ms it is unchanged. |
| I2 | **r3 armed 15–19 s late.** Map pose requires 0 ≤ now − t_odom; odometry stamped after t0 is discarded, restarting the 1 s LISTO window. | BBPSO_A_MN_1: 31 "sin_pose" ticks, odometry 0.1–10 ms after t0. | Accept up to 50 ms later; 30 of the 31 ticks would have had a pose. |
| I3 | **r4's dead motor went undetected** (BBPSO_A_MN_4). | (0.14, 0.55) and (0, 1.2) were sent, but odometry stayed at 0 from t ≈ 14 s. Not the planner. | Watchdog: warning at 3 s, STOP of that robot at 8 s; the analysis marks it as a hardware failure. |
| I6 | **r3 started its process 6 s late** in three runs. | Armed 1.7 s after its own start like the others; numba 1.1–1.3 s on all. The delay is ssh/docker. | GO barrier: all wait in LISTO, the launcher sends GO at once (smoke test: GO → ARMADO in 1.1 s). |
| I4 | **The analysis was not adapted.** | `tiempos['nominal']` missing; start rule ≤ 0.10 m/±20°; no strata; no M1 at 90 s. | `analizar_fisico_m3.py`, plus G4′ on the real period. |

## 4. Not code

- **Batteries.** r1 died mid-series, r4 probably at the end; no voltage telemetry, so charge and swap.
- **OptiTrack.** Body tilt rose from 2° to 45° (r2) and ~2° to 10–16° (r3, r4) during the session; r1's body appeared flipped (162–165°)
  in two runs. Recreate the rigid bodies; the analysis already discards OT contacts from unreliable bodies.
- **r4 degraded:** 65–75 % of the commanded speed, barely turns while moving. Not compensated in code (it would change the plant relative
  to simulation); stratified instead.

## 5. Package 3: simulation results and tonight's series

**149 M** (2000 episodes per arm, 0 errors, new seeds):

| arm | real success | contacts |
|---|---|---|
| V15a\|M15 | 0.754 | 0.45 % |
| V15a\|MN | 0.716 | 0.05 % |
| ORCA_0\|M0 | 0.719 | 1.05 % |
| AVOCADO_0\|M0 | 0.705 | 0.90 % |
| BBPSO_0\|M0 | 0.720 | 5.35 % |
| ORCA_A\|MN | 0.671 | 0 % |
| AVOCADO_A\|MN | 0.654 | 0 % |
| BBPSO_A\|MN | 0.673 | 0.10 % |

- **Primaries (V15a|M15 − X_0|M0, Holm over 3): V15a BEATS all three in its native framework:** ORCA +3.5 pp [+1.1, +5.9], AVOCADO
  +5.0 pp [+2.5, +7.3], BBPSO +3.4 pp [+1.3, +5.8], non-inferior in contacts. Almost all of it is the symmetric 4-robot swap (GUI×4: +11
  to +18 pp); in 2–3-robot mixes it is practically 0.
- **The "nerf" has a price and a reason:** EN costs V15a 3.8 pp of success and cuts its contacts from 0.45 % to 0.05 %. Unshielded, the
  retuned comparators reach V15a|MN's success with 2× (ORCA, AVOCADO) to 12× (BBPSO) the contacts of V15a|M15.
- **G-S (X_0 safe without shield on hardware?): fails for all three** (1.05 %, 0.90 %, 5.35 % against 0.5 %), so in the arena they run
  shielded, as X_A|MN.
- **G-P3 (on-board ↔ simulation parity): OK**, |Δu| = 0, 24 of 24 episodes identical.
- **Bug fixed before the physical runs:** the frozen package 2 controller rejects M0 without an explicit flag, which package 3 did not
  pass; now passed for X_0 only, tested with the TCP smoke test. No effect, since no X_0 runs physically.

**Tonight's series** (helper `serie133.py`): V15a|M15, ORCA_A|MN, AVOCADO_A|MN, BBPSO_A|MN; 16 runs in 4 interleaved blocks, alternating
direction, with the fixes above. Simulation expects V15a|M15 ~8–10 pp above each X_A|MN (ORCA +8.3 [+5.8, +10.7], AVOCADO +10.0 [+7.5,
+12.4], BBPSO +8.1 [+5.5, +10.4]); 4 runs per arm can show whether the trend is visible, not confirm it.
