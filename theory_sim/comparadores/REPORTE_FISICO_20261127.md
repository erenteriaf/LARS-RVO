# Physical report, 27 Nov 2026: original comparison methods (short series) and fairness audit

The author, 29 Nov 2026. Pre-registration: [#128](../LAB_NOTEBOOK.md#s128), written before any computation. With n = 5 runs
(2 + 2 + 1) all results are **descriptive**; no difference is declared significant. Source: session logs
`despliegue_v14/registros/sesion_20261127/` (OptiTrack `ot.csv` with `cal_ot.json`, launcher and on-board logs).

## Summary

- **Arrivals at ≤ 0.15 m (OptiTrack):** BBPSOL 4/8 (r1 and r2 in both runs), AVOCADOL 2/7 (r1 and r4, both in the run with r2
  idle), ORCAL 0/4. The protocol criterion (≤ 0.25 m at the end) gives the same counts.
- **Safety:** 0 robot-robot and 0 structure contacts in 5 runs; minimum footprint distance 0.18–0.32 m.
- **ORCA/AVOCADO deadlock is the methods' faithful behaviour.** Robots spend 47–68 % of the time turning in place, held at
  ~0.66 m from each other, exactly the DD-AVOCADO radius sum. Offline replay matches the on-board decisions in 99–100 % of
  ticks; removing phantom tracks removes 0 % of the turning; with perfect perception in simulation both methods still deadlock.
- **BB-PSO ran with infrastructure handicaps unrelated to the method:** its compute stretches the cycle to 200 ms, so the
  on-board relay zeroed its commands as stale during 14–32 % of the time on r1–r3; r4 does not execute BB-PSO's typical command.
- **Verdict:** ORCAL and AVOCADOL are faithful and were run fairly. BBPSOL is faithful, but its 2 runs are a lower bound.

## 1. Runs

Diagonal swap ×4 with the frozen plans `plan_comparacion_{ida,regreso}.json`: starts at (±1.1, ±1.1), each robot to the opposite
corner, σ = 1 / 0.67 / 0.33 / 0 for r1–r4, v_max 0.20 m/s, 90 s, `literal` configuration, original method (no shield, geofence
or stop). Runs: `ser_AVOCADOL_1`, `ser_BBPSOL_1`, `ser_ORCAL_1`, `ser_AVOCADOL_2`, `ser_BBPSOL_2`.

- AVOCADOL_1: r2's controller failed to start (`No module named 'comparadores'`); the author declared the run valid, with r2 as
  a static obstacle.
- BBPSOL_1: r2, freshly synchronized, precompiled numba and armed ~24 s after the others.
- AVOCADOL_2 was the first run with r3 recalibrated in OptiTrack.

All 5 passed the start check (≤ 0.10 m, ± 20°) without `--forzar`. OptiTrack covered 99.2–100 % of each window; on-board ICP
corrected 100 % of scans.

## 2. Results

Medians [range] over robot trajectories (r2 idle excluded). Arrival time from the robot's first own movement (> 0.05 m).

| | **AVOCADOL** (2 runs) | **BBPSOL** (2) | **ORCAL** (1) |
|---|---|---|---|
| arrive at ≤ 0.15 m | **2/7** | **4/8** | **0/4** |
| min. footprint / centre distance per run (m) | 0.196, 0.183 / 0.532, 0.463 | 0.211, 0.316 / 0.543, 0.603 | 0.177 / 0.464 |
| arrival time (s) | 56.0 [51.2–60.8] | 75.7 [43.3–79.6] | — |
| final distance to goal (m) | 1.68 [0.05–2.23] | 0.63 [0.05–2.85] | 2.08 [1.57–2.40] |
| path / straight line | 1.54 [1.35–2.06] | 1.58 [0.56–2.02] | 1.58 [1.16–1.81] |
| total rotation (°) | 4008 [924–5043] | 2900 [711–3477] | 4487 [2322–4987] |
| turning in place (v < 0.02, \|ω\| ≥ 0.2) | 0.57 [0.20–0.68] | 0.15 [0.01–0.31] | 0.60 [0.48–0.66] |
| still per OptiTrack (< 0.02 m/s) | 0.13 [0.04–0.36] | 0.21 [0.08–0.74] | 0.15 [0.13–0.37] |
| relay zeroed by stale command | 0.00 [0.00–0.02] | **0.18 [0.02–0.32]** | 0.00 [0–0] |
| ω reversals / min | 62 [26–81] | 45 [19–90] | 55 [47–83] |
| compute per tick p50 / p95 (ms) | 5.9 / 10.4 | **61.9 / 88.8** | 5.8 / 9.5 |
| period p95 (ms); cycles > 150 ms | 101; 0 % | **200; 30 % [10–61]** | 101; 0 % |

In ORCA/AVOCADO the robot is stopped in v but turning; in BB-PSO the method commands motion but the robot does not move (zeroed
relay and r4). V14 had 1.1–2.1 reversals per minute on 19 Nov ([#106](../LAB_NOTEBOOK.md#s106)); context only.

| run | r1 (σ 1) | r2 (σ 0.67) | r3 (σ 0.33) | r4 (σ 0) |
|---|---|---|---|---|
| AVOCADOL_1 | **51.2 s** | idle | 0.64 m | **60.8 s** |
| BBPSOL_1 | **79.6 s** | **43.3 s** (armed late) | 1.17 m | 2.41 m |
| ORCAL_1 | 1.81 m | 1.57 m | 2.36 m | 2.40 m |
| AVOCADOL_2 | 2.23 m | 2.17 m | 2.06 m | 1.68 m |
| BBPSOL_2 | **79.0 s** | **72.3 s** | 1.45 m | 2.85 m |

Bold: arrival time; otherwise final distance to the goal.

## 3. Figures

![OptiTrack trajectories](resultados/fisico_20261127/fig1_trayectorias.png)
![Distance to goal over time](resultados/fisico_20261127/fig2_distancia_meta.png)
![Time stopped per robot](resultados/fisico_20261127/fig3_tiempo_detenido.png)
![On-board compute and period](resultados/fisico_20261127/fig4_computo_periodo.png)
![Deadlock counterfactuals](resultados/fisico_20261127/fig5_contrafactual_atasco.png)
![Simulation vs physical](resultados/fisico_20261127/fig6_sim_vs_fisico.png)

In Fig. 3 the zeroed relay can overlap with ticks where the method already sent v = 0, so the total bar is an upper bound.

## 4. Implementation audit (J1–J3): all PASS

- **J1, hashes.** `sha256sum -c comparadores/congelado_20261123.sha256` is OK for the 16 laptop files. The `comparador` event of
  all 19 on-board logs carries hashes of the 8 frozen `.py` files sent to the robot; all match.
- **J2, same conditions.** The 20 `arranque` commands are identical except method, seed, σ, goal and initial pose (`--config
  literal --v_max 0.20 --fuente-pose mapa --rayos-invertidos --duracion 90 --mapa …/mapa_arena_20261119b.npz
  --archivo-rescate … --sin-bloqueos --desconocidos --no-registrar-barridos`); the logs confirm `puro=True`, v_max 0.2, ω_max 1.2.
- **J3, parameters.** Match the papers, with the deviations declared in [#116](../LAB_NOTEBOOK.md#s116)–[#120](../LAB_NOTEBOOK.md#s120)
  and in the addendum: DD-AVOCADO (ε_max 0.10 m, T 0.35 s, pair radius 0.66 m, τ 2.5 s); NH-ORCA (α = ½, eqs. 8–9, ε 0.10
  instead of 0.01 and τ 2.5 instead of 7); BB-PSO (d_safe 2.1 m, N 40, P = σ, D8 wrapper, SWAN a_max 1.5 instead of the
  JetAuto's 2.0).

## 5. Fairness (J4) and deadlock (J5)

### 5.1 J5: the ORCA/AVOCADO deadlock is faithful

`comparadores/reproduccion_atasco_20261127.py` re-runs the method code on the inputs logged at each tick, with the map standing
in for unlogged scans. **Fidelity** (pre-registered ≥ 90 %): same NH region as on board in **99.1–100 %** of ticks over the 11
robot-runs. **PASS.**

| counterfactual | pre-registered? | turning removed, median [range] |
|---|---|---|
| no phantom tracks | yes | **0.00 [0.00–0.002]** |
| no walls or boxes | exploratory | 0.00 [0–0] |
| real robots reciprocal instead of passive | exploratory | 0.03 [0.01–0.05] |
| no tracks at all | exploratory | 0.31 [0.18–0.44] |

Phantoms (0–41 % of tracks) are the nearest track in only 0–3 % of ORCA/AVOCADO ticks. The cause is the real robots: in
34–54 % of turning ticks one lies inside the 0.66 m radius, the ORCA line takes the collision branch, the LP becomes infeasible,
the least-violating v_H falls behind the robot (P_AHV admits only forward motion), and NH-ORCA eq. 8 commands turning in place
at ω_max = 1.2. The robot turns back toward the goal, re-enters the radius, and the cycle repeats.

Exploratory simulation (`comparadores/sim_diagonal4_20261127.py`, same scene and code, 20 seeds, 90 s):

| arm | perception | robots arriving | turning in place | episodes with contact |
|---|---|---|---|---|
| ORCAL | simulated LIDAR / **perfect** | 37.5 % / 33.8 % | 0.55 / **0.72** | 5 % / 0 % |
| AVOCADOL | simulated LIDAR / **perfect** | 38.8 % / 35.0 % | 0.55 / **0.70** | 10 % / 0 % |
| BBPSOL | simulated LIDAR / **perfect** | 61.3 % / 66.3 % | 0.34 / 0.09 | 20 % / 5 % |

With perfect perception ORCA and AVOCADO turn more, not less. In BB-PSO the σ = 0 robot never arrives (eq. 14 with d_safe
2.1 m), so the physical pattern (r1, r2 arrive) follows its priority rule.

**Conclusion J5:** no implementation defect. With their hardware parameters, NH-ORCA and DD-AVOCADO prescribe this response for
the SWAN's circumscribed radius (R_B 0.23 m) in a 2.2 m swap. Changing the radius or ε would make a retuned arm, not `literal`.

### 5.2 J4: handicaps not caused by the method

| handicap | affects | size | likely effect |
|---|---|---|---|
| Relay zeroes stale commands: the command is stamped at tick start and expires after 0.25 s, while the next arrives at 0.26–0.31 s | BB-PSO | r1–r3 14–32 % of armed time; ORCA/AVOCADO ≤ 2 % | BB-PSO arrivals and r3's failures **underestimated** |
| r4 does not execute the "corner" command (0.09, ±1.05) | mostly BB-PSO (53–80 % of r4's ticks) | r4 still after it 53–63 %; r1/r3 ≤ 1 % | BB-PSO r4 gained only 0.7 and 0.3 m; failure largely the robot's ([#106](../LAB_NOTEBOOK.md#s106)) |
| 200 ms cycle (method assumes Δt 0.1) | BB-PSO | 10–61 % of cycles > 150 ms | declared in the protocol |
| 100 ms period vs DD-AVOCADO's 50 ms | ORCA, AVOCADO | exactly 100 ms | declared; deadlock identical at 100 ms in simulation |
| phantom tracks; LIDAR instead of exact state | all | in simulation, perfect vs LIDAR perception: ORCA/AVOCADO arrive ~3–4 points less, BB-PSO 5 more | declared; does not explain the deadlock |
| r2 idle in AVOCADOL_1 / armed 24 s late in BBPSOL_1 | AVOCADO / BB-PSO | — | both probably made the run easier |

OptiTrack headings of r1–r3 were degraded (tilted or rebuilt Motive bodies), so footprints use ICP heading. With OT heading the
minimum footprint per run would be 0.234 / 0.209 / 0.199 / 0.199 / 0.316 m instead of 0.196 / 0.211 / 0.177 / 0.183 / 0.316 m;
the zero-contact result does not depend on heading.

### 5.3 Analysis defect

`v15/huella.distancia` returns the bound `d_centros − 2·RADIO_MAX` beyond 0.469 m, ≈ 0 at 0.47–0.50 m, so `analisis_fisico.py`
flagged as doubtful pairs that were ~0.18 m apart. `analisis_serie_20261127.py` computes the exact distance.

### 5.4 Proposed corrections (no frozen file touched)

1. Relay: declare one of (a) STALE = 0.35 s for all arms (`despliegue_v14/nucleo_relevo.py`), (b) stamp `t_env` at the end of
   the computation (`controlador_v14.py`), (c) BB-PSO at 5 Hz (Δt 0.2). (a) and (b) change no method.
2. r4: test the command (0.092, ±1.05) with a full battery; repair it or rotate corners/σ.
3. Precompile numba after each `sincronizar.sh`; use the exact footprint distance.

## 6. Verdict

| method | J1–J3 | J5 | **verdict** |
|---|---|---|---|
| ORCAL | pass | faithful deadlock | **Faithful and fair**; no handicap explains its 0/4 |
| AVOCADOL | pass | faithful deadlock | **Faithful and fair**; only AVOCADOL_2 is the 4-robot scene |
| BBPSOL | pass | n/a | **Faithful, with large infrastructure handicaps**; 4/8 and 75–80 s are a lower bound |

## 7. Limitations and next runs

n = 5, one scene (the one V14 was tuned on), arm order not randomized ([#127](../LAB_NOTEBOOK.md#s127)); the simulation and
the counterfactuals other than "no phantoms" are exploratory; no video or battery records. Remaining for 5 per method:
AVOCADOL ×3, BBPSOL ×3, ORCAL ×4, after fixing the relay and r4. For context only: V14 on 19/20 Nov brought all 4 robots in
~25–29 s ([#99](../LAB_NOTEBOOK.md#s99)–[#106](../LAB_NOTEBOOK.md#s106)); V15-α on the same day, in different scenes, reached
P̂_ok 0.43 ([#126](../LAB_NOTEBOOK.md#s126)).

## 8. Reproduce

From `theory_sim`, with `export SWAN_SESION=sesion_20261127`:

```bash
.venv-rl/bin/python -m comparadores.analisis_serie_20261127
.venv-rl/bin/python -m comparadores.reproduccion_atasco_20261127
.venv-rl/bin/python -m comparadores.sim_diagonal4_20261127 20 10
.venv-rl/bin/python -m comparadores.figuras_fisico_20261127
```

Outputs go to `comparadores/resultados/fisico_20261127/`.
