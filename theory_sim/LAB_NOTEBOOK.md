# Lab notebook: V14 to the final physical series

Chronological record of every study from V14 onward: pre-registration, execution and result. Entries #62–#133 are cited by
number in the READMEs and reports; each has an anchor (e.g. `LAB_NOTEBOOK.md#s133`). Earlier entries, covering development
before V14, are not included. The entries are condensed English versions of the notes kept during the project; every
pre-registered criterion, result and verdict is kept as recorded. Code comments cite entries with an
internal tag ending in `AAAAAA-NNN`, which is entry #NNN here; numbers below 62 refer to development notes not included.

<a id="s62"></a>

## #62 — Priority σ in the V14 nominal controller; V14 pre-registration (14 Nov 2026, pre-registration)

**A. Priority in the nominal controller** (`diag_v13/barrido_sigma.py`; 300 scenes per stratum, heterogeneous σ from {0, 0.25, 0.5, 0.75, 1}; "with" = each robot acts with its own σ, "without" = all act with 0.5, same weights). Slope of T_i/T_max against σ_i [95 % CI]: nominal **−0.061 [−0.096, −0.026]** with σ vs +0.024 [−0.003, +0.052] without; `medido` −0.030 [−0.060, +0.003] vs +0.009; `mezcla` **−0.046 [−0.087, −0.004]** vs −0.026 [−0.066, +0.017]. J_σ with/without: 1.013 [0.987, 1.041], 0.988 [0.966, 1.009], 0.995 [0.978, 1.015]. No contacts. Priority now orders arrivals (~3.7 s between σ = 0 and σ = 1 in nominal) because α acts, but weighted time does not improve: the hand rule redistributes time without reducing it.

**B. Pre-registration** (replaces, for V14, the earlier V13 one).
- **System:** `v13b/` with profile `v14`: shield `radial + R2`; caution `0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.85`; α(σ) = 0.5 + 0.5·(0.5 − σ), α ∈ [0, 1]; T_NH = 1.4 s; T_INV = 3 s; shield independent of α and σ; V_MAX ∈ {0.20, 0.30} (0.13 with a poorly visible robot), W_MAX 1.2.
- **Models (author's priority order):** **V14-α** (α = clip(α(σ_ef) + 0.5·a, 0, 1); N13 computes the motion), then **V14-M** ((v, ω) correction). Network, team reward and hyperparameters as in V13. Stage A symmetric (σ = 0.5; scripted partner with p = 0.3: assertive α = 0.1, timid α = 1, or still); stage B trains the priority branch with A frozen. Budget per model: A 20 M agent steps, B 10 M, 3 seeds; training seeds 133 M; stratum `mezcla`.
- **Selection:** bank 134 M (reused from V13, declared), 1000 episodes per arm. **Confirmatory:** banks 137 M and 138 M (139 M reserve), 1440 main + 200 per robustness stratum, 97.5 % CIs; a hypothesis is credited only if it passes in both banks. Arms: B1 (V14 nominal), B2 (symmetric branch), V14, descriptive B1 with fixed α = 0.25.

| Id | Criterion |
|---|---|
| S | contacts ≤ 0.5 % and paired difference vs B1 upper bound ≤ +0.5 points; pose stratum contacts ≤ 1 % |
| H2 | J_σ V14/B1 upper bound ≤ 0.95 (1440 scenes) |
| H3 (amended) | 720 heterogeneous scenes: slope of T_i vs σ_i negative with CI excluding 0, and J_σ V14/B2 upper bound < 1.00 |
| H4 | σ = 0.5 ⇒ action equals stage A (< 1e-6) |
| H5 (amended) | `medido`: success ≥ 90 %, contacts ≤ 1 %, J_σ V14/B1 upper bound ≤ 1.00 |
| H6 | median reversals ≤ 3/min and stopped time ≤ 10 % (nominal: ~1.7 and ~20 %; second part expected to fail) |
| Hα (V14-α) | (a) median within-episode SD of α ≥ 0.05; (b) mean α higher against the assertive than the timid scripted partner (paired CI excluding 0); (c) `medido` success ≥ 90 % and contacts ≤ 1 % |

H3 previously required ≤ 0.95; it was amended before training because part A shows priority does not reduce J_σ (with/without ≈ 1.00). H5 drops "J_σ ≤ 1.25 × nominal", which B1 itself failed. A null with Hα(a, b) passing is reported as "adaptive α without a time gain". Limitations: plant not validated; perception tuned on one run; T_NH and caution calibrated only in simulation; no independent audit.


<a id="s63"></a>

## #63 — V14: trainer ready, protocol frozen, training launched (14 Nov 2026)

Profile `V13B_PERFIL=v14` (`v13b/perfil.py`) fixes all values of [#62](LAB_NOTEBOOK.md#s62), and every worker checks it against `rl/results/v14/protocol.json` (sha256 of the 19 `v13b/*.py` + profile). New per-agent metrics (`alfa_media`, `alfa_std`, `guiones`), arm `B1fija` and `respuesta_socio` (Hα b). Tests 85/85; exact parity with v13 under `orig`. Before freezing, `respuesta_socio` seeds were moved from base + 900 000 (overlapping `baja_vis`) to base + 950 000 (`evaluar.py:267`; `test_v14.py` 15/15). A smoke test of the mov model showed ~42–46 reversals/min from exploration noise on ω, because the (v, ω) correction bypasses T_INV (a known risk for H6). Protocol frozen 2026-11-14T07:46Z (sha256 6fc81072fadfdca0…); no `v13b/*.py` is edited afterwards. Launched `v13b.orquestador --modelos alfa`, then `--modelos mov` (~6200 steps/s, ≈ 4.5 h each).


<a id="s64"></a>

## #64 — V14-α: validation and selection on bank 134 M (14 Nov 2026, result)

Validation, 1000 episodes per arm, `mezcla` (not the confirmatory):

| Arm | J_σ | J_σ / B1 [97.5 % CI] | Success | Contacts | Mean α | SD of α in episode (median) | Reversals/min |
|---|---|---|---|---|---|---|---|
| B1 (V14 nominal) | 36.55 | 1 | 73.3 % | 1 | 0.50 | 0 | 1.6 |
| V14-α seed 0 | 36.22 | 0.991 [0.978, 1.004] | 74.0 % | 1 | 0.41 | 0.13 | 1.6 |
| V14-α seed 1 | 36.54 | 1.000 [0.985, 1.015] | 73.1 % | 1 | 0.25 | 0.21 | 1.8 |
| **V14-α seed 2** | 35.54 | **0.972 [0.959, 0.985]** | 73.7 % | 0 | 0.31 | 0.20 | 1.8 |

B2 (symmetric branch alone): J_σ 36.17 / 36.20 / 35.37. **Selected: seed 2.** The policy moves α (SD 0.13–0.21 vs the 0.05 threshold; mean 0.25–0.41, below 0.5), the first α policy since v9 that departs from the nominal. The time gain is small (−2.8 %; H2 is expected to fail) and does not beat the best fixed α (0.25, ~4–5 %). The learned priority branch adds nothing (V14 ≈ B2 in all seeds). V14-M was paused mid-stage A at the author's request.


<a id="s65"></a>

## #65 — Why the learned priority adds nothing (14 Nov 2026)

In stage B of V14-α the priority branch barely moves (KL ≈ 0.0005 → 0.000; mean α, SD and J_σ flat): there is no gradient. Mean arrival time by σ (0 / 0.25 / 0.5 / 0.75 / 1) for the V14 nominal (`diag_v13/barrido_sigma.py`; `rl/results/v13b/sigma_nominal_v14_episodios.json`): with the hand rule 29.4 / 28.1 / 27.3 / 26.2 / 25.8 s; all at 0.5: 25.9 / 26.2 / 26.6 / 27.1 / 27.3 s. Yielding costs the low-priority robot ~3.5 s and saves the high-priority one ~1.5 s. Weighted-time ratio with/without priority for weights w = b^(2σ−1): b = 1: 1.036 [1.011, 1.065]; b = 2 (project value): 1.013 [0.986, 1.040]; b = 16: 0.982 [0.952, 1.014]; `medido` and `mezcla` 0.98–1.00 for any base.

With the team reward (κ = 1), ordering by priority is zero-sum or worse even with 16× weights, so a learner maximizing team J_σ is right not to use σ. The priority null of V13 and V14 answers the objective; it is not an optimization failure. Proposal (a reward change, for the author to decide): make σ a private type, r_i = ŵ_i·task_i + κ·Σ_j ŵ_j·task_j with κ < 1 in stage B, and remove the hand rule so that all σ-dependence is learned.


<a id="s66"></a>

## #66 — V14p: priority as a private type, κ < 1 (14 Nov 2026, pre-registration)

Decision (author): adopt the proposal of [#65](LAB_NOTEBOOK.md#s65). Stage B reward r_i = ŵ_i·task_i + κ·Σ_{j≠i} ŵ_j·task_j with **κ = 0.5**; α(σ) = 0.5 for every σ (profile `V13B_ALFA=0.5,0.0,0.5`), so all σ-dependence comes from the learned branch μ = μ0 + (2σ_ef − 1)·μσ. V14 stage-A checkpoints are reused (`rl/results/v14/<modelo>/A/seed{0,1,2}`); shield unchanged. Package `v14p/` (copy of `v13b/`), results in `rl/results/v14p/`. Stage B 10 M steps × 3 seeds, α first; training seeds 133 300 000 / 133 900 000 + 100 000·k + 50 000.

Arms: B1 (nominal, no rule), B1h (nominal with the hand rule; descriptive), B2, V14p. Selection (134 M, 1000 episodes, half heterogeneous): among seeds with contact rate ≤ B1 + 0.5 points and J_σ/B2 ≤ 1.02, the most negative slope of T_i vs σ_i; otherwise the lowest J_σ. Hypotheses (confirmatory 137–138 M; replace H3, others unchanged):
- **P1:** on the 720 heterogeneous scenes, slope of T_i/T_max vs σ_i negative with 97.5 % CI excluding 0.
- **P2:** J_σ V14p/B2 upper bound ≤ 1.02.
- **P3 (descriptive):** mean α and mean time by σ.

Risk: with κ < 1 the individual incentive is not to yield; if all agents turn assertive, shield intervention may rise (hence P2 and S). κ = 0.5 is set without a sweep; if P1 does not appear in validation, one iteration with κ = 0.25.


<a id="s67"></a>

## #67 — V14p: package ready, protocol frozen, α stage B launched (14 Nov 2026)

`v14p/` adds configurable κ (`CfgEpisodio.kappa`, `CfgEntreno.kappa_B = 0.5`; stage A κ = 1), starts B from `rl/results/v14/<modelo>/A/seed<k>/chk.pt` (sha256 recorded), and adds arms `B1`, `B1h` (without the σ_ef decay when blocked, declared), `B1fija`, `B2`, `V14p` and P1–P3. Tests 85/85 inherited and 6/6 new. In a 4-minute smoke test (24 scenes) mean α by σ drifted opposite to the hand rule (slope +0.06), recorded as noise before training. Protocol `rl/results/v14p/protocol.json` frozen (sha256 e3ef5f5f12e33ea4…). V14-M was paused to give the 16 cores to V14p, since the author ranked α and learned priority first. Launched `v14p.orquestador --modelos alfa --kappa_B 0.5`.


<a id="s68"></a>

## #68 — V14 deployment package `despliegue_v14/`, offline only (14 Nov 2026)

Architecture of v12d with three changes: the controller runs on the laptop (`.venv-rl`, numba, 10 Hz) and talks TCP to one relay per robot in a `ros:humble` container (speed cap 0.30 instead of 0.20); **OptiTrack enters the loop** through one NatNet client (`ot_difusor.py`) that records truth and forwards it over local UDP; no SLAM or map. The core `nucleo_v14.py` imports `v13b` with profile v14; policy in NumPy.

**Parity with simulation:** 12 episodes, 2886 ticks, 8578 comparisons: maximum (v, ω) and observation difference **0.0**. **Open-loop replay of `par_ot_213317`** (robot1 / robot2; the recorded robots followed v12d): confirmed tracks 4.56 / 2.02 per tick; the other robot within 1.3 m tracked in 91 % / 84 % of ticks; **static phantoms 2.48 / 0.33 per tick**; shield 11 % / 7–8 %; LIDAR age p95 0.36–0.40 s, gaps up to 1.85 s; compute p95 ≤ 2.4 ms (budget 100 ms); 0 exceptions. Watchdogs (LIDAR > 0.5 s, OptiTrack > 0.3 s, odometry > 0.3 s) pause without latching; disconnection or protocol errors latch a FAULT; an `ALTO` file stops the robots; braking scripts `prueba_frenado.py`, `analizar_frenado.py`, `frenado.sh`. Unverified without hardware: real transport and stop, LaserScan timestamps, Motive ids and heading offsets, braking and response at ω = 1.2 rad/s, T_NH = 1.4 s.


<a id="s69"></a>

## #69 — V14p-α with κ = 0.5: α follows σ in the right direction, but arrival order does not appear (14 Nov 2026, result)

Validation on 134 M (1000 episodes per arm, half heterogeneous); results in `rl/results/v14p_k050/`.

| Arm | J_σ | Contacts | Slope of T vs σ [95 % CI] | Mean α by σ (0 / 0.25 / 0.5 / 0.75 / 1) |
|---|---|---|---|---|
| B1 (no rule) | 36.80 | 2 | +0.007 [−0.026, +0.042] | 0.50 |
| B1h (hand rule) | 36.57 | 1 | **−0.045 [−0.076, −0.011]** | 0.75 / 0.62 / 0.50 / 0.38 / 0.25 |
| B1fija (α = 0.25) | 35.78 | 2 | +0.013 | 0.25 |
| V14p seed 0 (B2: 36.17) | 36.07 | 2 | −0.012 [−0.042, +0.020] | **0.50 / 0.46 / 0.41 / 0.36 / 0.31** |
| V14p seed 1 (B2: 36.20) | 36.06 | 2 | **+0.039 [+0.004, +0.075]** | 0.29 / 0.25 / 0.23 / 0.23 / 0.23 |
| V14p seed 2 (B2: 35.37) | 35.40 | 0 | +0.020 [−0.011, +0.054] | **0.37 / 0.33 / 0.30 / 0.27 / 0.22** |

J_σ V14p/B2: 0.997 [0.988, 1.007], 0.996 [0.986, 1.007], 1.001 [0.994, 1.008]; V14p/B1: 0.980, 0.980, 0.962 [0.946, 0.977]. Selected: seed 0. For the first time the priority branch learns the right direction without a hand rule (α decreases with σ, amplitude 0.06–0.19 vs 0.50 for the hand rule), but no seed orders arrivals (P1 would fail); there is no cost (P2 would pass). Likely reason: stage A already left α at 0.23–0.41, below which lowering α does not help, so only the low-priority robot can move (upward), which κ = 0.5 rewards little. Next: the single planned iteration with κ = 0.25.


<a id="s70"></a>

## #70 — V14p-α with κ = 0.25: learned priority again does not order arrivals (15 Nov 2026, result)

Protocol `rl/results/v14p/protocol.json` (sha 4c1d67a6…); baselines identical to [#69](LAB_NOTEBOOK.md#s69).

| Seed | J_σ V14p / B2 | J_σ V14p / B1 | Slope of T vs σ [95 % CI] | Mean α by σ |
|---|---|---|---|---|
| 0 | 1.003 [0.995, 1.011] | 0.985 [0.968, 1.002] | +0.018 [−0.013, +0.054] | 0.39 / 0.41 / 0.41 / 0.41 / 0.41 |
| 1 | 0.993 [0.984, 1.002] | 0.977 [0.959, 0.993] | +0.031 [−0.002, +0.067] | 0.26 / 0.24 / 0.23 / 0.24 / 0.26 |
| **2 (selected)** | 0.994 [0.986, 1.002] | **0.956 [0.939, 0.970]** | −0.025 [−0.055, +0.006] | 0.33 / 0.31 / 0.30 / 0.28 / 0.25 |

**Result: NEGATIVE for learned priority.** No seed has a negative slope with CI excluding 0, and the α amplitude across σ fell to 0–0.08. Seed 2 is the best α policy so far (−4.4 % vs nominal), owing to the symmetric branch. With this channel (α ∈ [0, 1] over N13 with shield) and this reward, the priority branch learns at most the right direction with small amplitude; arrival order appears only with the hand rule.


<a id="s71"></a>

## #71 — V14-M validation; the two models for the arena; confirmatory launched (15 Nov 2026, result)

| Arm (134 M, `mezcla`) | J_σ | J_σ / B1 [97.5 % CI] | Success | Contacts | Reversals/min | Stopped |
|---|---|---|---|---|---|---|
| B1 (V14 nominal) | 36.55 | 1 | 73.3 % | 1 | 1.6 | 24.6 % |
| V14-M seed 0 | 25.26 | 0.691 [0.677, 0.705] | 80.5 % | 1 | 11.7 | 15.9 % |
| V14-M seed 1 | 25.21 | 0.690 [0.675, 0.706] | 79.4 % | 1 | 10.8 | 15.4 % |
| **V14-M seed 2 (selected)** | 24.91 | **0.682 [0.669, 0.695]** | 80.6 % | 0 | 10.4 | 14.9 % |

B2-M: 25.34 / 25.01 / 24.97 (no priority gain). V13-M on the same bank: J_σ/B1 0.675, 5 contacts, 18.2 reversals/min. V14-M keeps the −32 % gain with 43 % less hesitation than V13-M. Training had plateaued; more steps would not change these results.

**Decision (author):** one learned and one hand-chosen model. **Learned: V14-M seed 2** (`rl/results/v14/mov/B/seed2/chk.pt`), the improved "V13-M with corrected shield". **Hand: V14-α seed 2** (`rl/results/v14/alfa/B/seed2/chk.pt`) with the hand rule α(σ). The V14 nominal runs as the non-RL baseline (`--modo nominal`). Neither model has a learned priority with effect.

Confirmatory per [#62](LAB_NOTEBOOK.md#s62), unchanged (`v13b.evaluar.confirmatorio`, banks 137 M and 138 M). Expected: V14-M passes S and H2 and fails H3 and H6; V14-α passes S and Hα(a) and fails H2 and H3. Deployment parity extended to `mov` (`despliegue_v14/prueba_paridad.py`): 20 episodes, 4052 ticks, 11 975 comparisons, maximum difference **0.0**. A first launch aborted in `verificar()` before any episode because the launcher script sat inside `rl/results/v14/`.


<a id="s72"></a>

## #72 — Read-only verification of the V14 deployment (15 Nov 2026)

A read-only cross-check of the package against a 10-point brief (report `despliegue_v14/VERIFICACION_INFORME.md`). **Verdict: READY WITH CONDITIONS.** Policies, parity, per-tick chain, watchdogs (stop at ~0.31–0.33 s) and mov replay were correct; robot1 = body 15, robot2 = body 14. Blocking: F1 NaN heading → maximum turn without stopping; F2 no per-robot body or offset in `lanzar_par_ot.sh`; F3 V14-M not integrated and no policy hash check. Conditions: F4 braking analysis hides the ω sign; F5 LIDAR ray order unverified (reversed order would double de-skew distortion at 1.2 rad/s); F6 odometry jumps undetected; F7 paired controllers ignore SIGINT; F8 no geofence; F9 gaps in the arena protocol. Main risks: a wrong OptiTrack body or heading is not self-detected; turning at 1.2 rad/s had never been measured.

**Fixes:** F1–F9 addressed; new `despliegue_v14/pruebas/pruebas_revision.py` and `despliegue_v14/orden_rayos.py`; README completed. `pruebas_revision` 33/33 (NaN heading → (0, 0), Y-up frames discarded, policy sha mismatch → no start, geofence, odometry jump → FAULT); full parity repeated, difference 0.0.


<a id="s73"></a>

## #73 — V14 confirmatory result, banks 137 M and 138 M (15 Nov 2026, result)

Pre-registration [#62](LAB_NOTEBOOK.md#s62), models of [#71](LAB_NOTEBOOK.md#s71); `rl/results/v14/confirmatorio_banco{1,2}.json`; 97.5 % CIs; credited only if passing in both banks.

| Hypothesis | V14-M bank 1 | bank 2 | V14-M | V14-α bank 1 | bank 2 | V14-α |
|---|---|---|---|---|---|---|
| S: contacts ≤ 0.5 % | 0 % | 0.07 % | | 0.14 % | 0 % | |
| S: V14 − B1, upper ≤ +0.5 pp | −0.07 [−0.28, 0] | 0 [−0.21, +0.21] | **PASS** | +0.07 [−0.21, +0.35] | −0.07 [−0.28, 0] | **PASS** |
| H2: J_σ V14/B1 ≤ 0.95 | 0.643 [0.631, 0.654] | 0.649 [0.636, 0.662] | **PASS** | 0.967 [0.954, 0.980] | 0.963 [0.950, 0.975] | FAIL |
| H3: slope vs σ < 0 | −0.022 [−0.043, −0.004] | −0.012 [−0.030, +0.004] | | −0.024 [−0.049, −0.002] | −0.017 [−0.039, +0.003] | |
| H3: J_σ V14/B2, upper < 1.00 | 1.003 [0.993, 1.014] | 1.009 [0.995, 1.030] | FAIL | 1.006 [0.985, 1.025] | 1.003 [0.989, 1.018] | FAIL |
| H4: σ = 0.5 ⇒ stage A | 0.0 | 0.0 | **PASS** | 0.0 | 0.0 | **PASS** |
| H5 (`medido`): success ≥ 90 % | 98.5 % | 99.6 % | | 94.8 % | 96.3 % | |
| H5: contacts ≤ 1 % | 0 % | 0 % | | 0.42 % | 0 % | |
| H5: J_σ V14/B1, upper ≤ 1.00 | 0.632 [0.614, 0.651] | 0.634 [0.618, 0.649] | **PASS** | 0.971 [0.948, 0.995] | 0.948 [0.930, 0.965] | **PASS** |
| H6: median reversals ≤ 3/min | 9.8 | 9.9 | | 1.96 | 1.95 | |
| H6: stopped ≤ 10 % | 12.6 % | 12.8 % | FAIL | 21.5 % | 21.5 % | FAIL |
| Pose: contacts ≤ 1 % | 0/200 | 1/200 | **PASS** | 0/200 | 0/200 | **PASS** |
| Hα(a): SD of α ≥ 0.05 | — | — | — | 0.194 | 0.193 | **PASS** |
| Hα(b): assertive > timid partner | — | — | — | −0.002 [−0.013, +0.010] | +0.001 [−0.010, +0.011] | FAIL |
| Hα(c): `medido` success and contacts | — | — | — | yes | yes | **PASS** |

**V14-M** is credited on S, H2, H4, H5 and pose: 35 % faster than nominal, no contacts, robust with measured localization. It is the first motion policy to pass safety in a confirmatory (V13-M failed S). It fails H3 and H6 (≈ 10 reversals/min). **V14-α** is credited on S, H4, H5, pose, Hα(a) and Hα(c); it fails H2 (−3.5 to −3.7 %), H3, H6 (21.5 % stopped) and Hα(b). The hand rule orders arrivals in nominal (slope −0.03 to −0.06) and the α policy attenuates that ordering (−0.004 to −0.035). Contacts: V14-M 1 of 2880 main + 1 of 400 pose; V14-α 2 of 2880.


<a id="s74"></a>

## #74 — Global localization from the arena (`arena_loc/`): design and offline validation (16 Nov 2026, pre-registration)

**Motivation:** on 11 Nov 2026 slam_toolbox jumped 1.0–1.5 m and robot1 odometry drifted ~140°, so robots stopped 1.0–1.6 m from their goals. The arena is a known rectangle: fitting its four walls to a scan gives the global pose with no accumulated map to corrupt.

**Design** (`theory_sim/arena_loc/`, pure numpy): (1) global detector with no prior (dominant orientation mod 90°, outer wall envelope, pose relative to the rectangle centre; returns the 4 or 2 symmetric hypotheses); (2) symmetry resolved by a start hint or a cube signature; (3) iterated EKF on (x, y, θ) with odometry prediction and robust point-to-wall corrections, tolerating 1–2 visible walls, with re-detection on integrity loss; (4) go-to-point navigator without avoidance; (5) offline replay against OptiTrack and a closed-loop simulator.

**Data:** `despliegue_v12d/registros/par_ot_213317` (2548 and 2230 scans). Seven scans were inspected during design, so this is a development validation. The arena↔OptiTrack transform is estimated on one robot and applied to the other; OptiTrack serves only as start hint (heading ±45°) and as truth.

**Criteria** (per robot, both must pass):
- L1 position: median ≤ 0.05 m and p95 ≤ 0.15 m.
- L2 heading: median ≤ 2° and p95 ≤ 5° (after removing the constant bias, reported).
- L3 no symmetry flips and no jumps > 0.30 m between consecutive scans.
- L4 ≥ 90 % of scans with an accepted correction.
- D1 detector alone: ≥ 85 % of scans within 0.10 m and 3° of truth.
- N1 closed-loop simulation (100 random goals, heading drift 5 %/turn, scale 3 %): arrival within 0.05 m in ≥ 95 %.

<a id="s75"></a>

## #75 — Global localization from the arena: results of the offline validation of #74 (16–17 Nov 2026, result)

**Pre-registered result: the set does NOT PASS.** L2, L3, L4 and D1 pass on both robots; **L1 fails on both robots and N1 fails (94 % vs ≥ 95 %).** Replay of `par_ot_213317`, frame estimated on the other robot:

| | Assumed arena | L1 median / p95 (m) | L2 median / p95 (°) | L3 max jump / flips | L4 | D1 |
|---|---|---|---|---|---|---|
| robot1 | nominal 4 × 4 | **0.107 / 0.112 ✗** | 0.53 / 2.17 ✓ | 0.029 m / 0 ✓ | 0.993 ✓ | **0.34 ✗** |
| robot2 | nominal 4 × 4 | **0.086 / 0.092 ✗** | 0.41 / 1.76 ✓ | 0.081 m / 0 ✓ | 0.940 ✓ | 0.97 ✓ |
| robot1 | measured by robot2 (3.947 × 3.927) | **0.068 / 0.073 ✗** | 0.13 / 1.73 ✓ | 0.028 / 0 ✓ | 0.999 ✓ | 0.99 ✓ |
| robot2 | measured by robot1 (3.927 × 3.937) | **0.063 / 0.079 ✗** | 0.21 / 1.02 ✓ | 0.022 / 0 ✓ | 0.996 ✓ | 0.99 ✓ |

The measured-arena variant was added after the nominal run showed the "4 × 4" arena measures ≈ 3.93–3.95 m inside; the robot measures it from its own scans (`calibracion.py`), and the measurement is applied crosswise. Constant heading bias, reported and not corrected: −0.7 to −2.1°. With the frame fitted on the same robot (lower bound), position error is 0.022 / 0.048 m and 0.023 / 0.058 m. Exploratory diagnosis: the cross-frame excess is constant, not localizer noise. It has two sources: the Motive rigid-body centre is offset from the LIDAR centre ((−4.3, −0.8) cm and (0.3, −1.1) cm), and the cardboard walls are not straight (the +y wall slopes ~15 mrad). 0 accepted jumps and 0 flips over 4777 scans.

**N1** (seed 740, `arena_loc/resultados/simulacion_N1_740_PRERREGISTRADO.json`): success 0.94. All 6 failures are goals whose straight path crosses the central obstacle; the robot ends inside it and goes blind (5 end in a safe WAIT; 1 accepted occluded "jumps" and fell into a wrong symmetric hypothesis, 2.5 m off). Without the obstacle (seed 742) 100 %, true error p95 0.040 m. A post-registration stricter jump rule (≥ 60 points, ≥ 3 walls, 6 confirmations) removes flips (max error 0.027 m) but leaves success at 88 %.

**Reading.** Recognizing the arena as the large rectangle of far points works on real data: the detector with no prior is right on 99 % of scans when it knows the measured dimensions, and the odometry + walls localizer never gets lost (~2 cm against its own frame, 6–7 cm against cross-fitted OptiTrack). L1 fails by 1–2 cm because of inter-frame calibration, which these data cannot separate. Software: `arena_loc/` with live `ir_a.py` over the V14 relay; pytest 30/30; end-to-end smoke reaches ≤ 0.039 m on 3 of 4 goals (the fourth stops at the frontal guard, as designed). Nothing ran on the robots.

### LIDAR start-up on the robots (17 Nov 2026)

Four short pre-registered work items on LIDARs that stopped answering after power-on. Rules throughout: no wheel motion, no global USB or hub reset, failures kept, no physical cause assumed.

- **Robot 3 (LIDAR-R3-20261117).** Criterion: real LaserScan sustained ≥ 120 s with simultaneous odometry, recovery from a process exit, clean stop. On the failing boot every recovery step failed (0/25 command responses). After a power cycle without reconnecting the LIDAR: passive 120 s on the robot, 776 scans at 6.5778 Hz, max gap 0.16745 s, odometry 33.8159 Hz: **PASS**; on the laptop (40 s) a 2.676 s scan gap: **FAIL** at the 1 s threshold (remote reception, absent from the local measurement). After a deliberate SIGTERM to `lidar_nodo` the service restarted and resumed (198 scans at 6.6367 Hz in 30 s): **PASS**. One power-on only, not the planned 20; physical cause unproven.
- **Portable package (LIDAR-PKG-20261117).** `robot/swan_lidar_controller` v1.0.0: driver byte-identical to robot 3, configuration by serial/namespace, reversible install; 17/17 tests locally and on Python 3.6 arm64 (QEMU). Physical acceptance still needed per robot.
- **Deployment on robots 1, 2, 4 (LIDAR-DEPLOY-20261117).** v1.0.2 installed (18/18 tests), but **first physical tests FAIL on all three** (7 rounds, 0 descriptors, 0 nodes).
- **Comparative protocol on robots 1 and 2 (LIDAR-R12-20261117).** HEALTH queries at 4 Hz with the motor stopped, spinning and stopped again: **0 bytes in 480 queries** on robots 1 and 2 (also on robot 4), and the full recovery ladder failed 6/6, while robot 3 kept passing. The heads spin on command, which shows the motor line works, not the UART or logic power. Moving the pre-check before the container (robot 2) did not help. Cause not demonstrated; a cross test of UART, adapter or logic power is needed.


<a id="s76"></a>

## #76 — Robot 3: first motion test (PF-1); right encoder reads nothing (17 Nov 2026)

The `despliegue_v14` relay ran inside robot 3's `rosdev` container. **Integration finding:** `prueba_frenado.py`/`enlace.reloj` assume relay and client share a machine (the relay's monotonic clock is used as the client's), so with the relay on the robot all data were discarded; the test was run on the robot as well. Push at 0.05 m/s for 1 s (`despliegue_v14/registros/r3_empujon.jsonl`): 6 cm, start at 0.11 s, ~7° turn; **after the cut the robot kept turning** until the author stopped it by hand. The right encoder read 0.0 throughout, even when the wheel was turned by hand, so that wheel's velocity loop kept driving at zero command (the motor board does not cut on stall, and `/robot3/status` does not flag it). Robot 3's LIDAR is mounted at 180° although `slam.env` says `LASER_YAW=0.0`. Tests stopped until repair. The same failure mode can occur on any robot: check both encoders by hand before arming.


<a id="s77"></a>

## #77 — Robot 2: partial PF-1, straight braking and in-place turn (17 Nov 2026, result)

Relay and test inside robot 2's `rosdev`, `--laser-yaw 180`, `--sin-ot`; logs `despliegue_v14/registros/r2_*.jsonl`.

| Run | Start delay | τ63 | Speed reached | Braking | Model v·T_B (0.55 s) | Heading |
|---|---|---|---|---|---|---|
| push 0.05 m/s, 1 s | 0.06 s | 0.60 s | 0.10 (×2) | 0.8 cm | 2.8 cm | −4.6° |
| straight 0.10 m/s, 2.5 s | 0.16 s | 0.26 s | 0.127 | 2.3 cm | 5.5 cm | −5° |
| straight 0.20 m/s, 2.5 s | 0.10 s | 0.50 s | 0.20 | **10.4 cm** | 11 cm | **−41°** |

| Turn | Delay | τ63 / t90 | Max ω | Turn after cut |
|---|---|---|---|---|
| 0.6 rad/s, 1.5 s | 0.16 s | 0.71 / 2.35 s | 0.44 | **31.6°**, 1.66 s |
| 1.2 rad/s, 1.5 s | 0.17 s | 0.43 / 0.71 s | 1.14 | **24.1°**, 1.35 s |

Linear braking stays within the shield contract up to 0.20 m/s, barely (10.4 vs 11 cm). The robot does not drive straight (at 0.20 m/s it drifts −0.2 to −0.3 rad/s; left wheel ~25 % faster). The turn gate for V14-M (delay + τ63 ≤ 0.7 s, overshoot < 30 %) **passes at 1.2 rad/s** (0.60 s). Turns take 1.3–1.7 s to stop and overrun 24–32° after the cut; shield and simulation assume T_B = 0.55 s and do not model this rotational inertia. ω sign correct.


<a id="s78"></a>

## #78 — Robot 4: PF-1 and LIDAR ray order; robot 3 repaired (17 Nov 2026, result)

Robot 4's relay and test ran in robot 2's `rosdev`, subscribed to `/robot4/*` over WiFi. Robot 4's LIDAR is also at 180°. Robot 3's encoders count after the author's repair.

| Robot 4 | Start | τ63 | Max speed | Braking | v·T_B | Heading |
|---|---|---|---|---|---|---|
| straight 0.10 | 0.05 s | 0.23 s | 0.126 | 1.2 cm | 5.5 cm | 0° |
| straight 0.20 | 0.03 s | 0.19 s | 0.204 | 5.5 cm | 11 cm | +2.2° |
| straight 0.30 | 0.03 s | 0.45 s | **0.233** | 10.5 cm | 16.5 cm | **−31°** |
| turn 0.6 rad/s | 0.07 s | 0.51 s | ω 1.06 (+77 %) | 3° after cut | | |
| turn 1.2 rad/s | 0.04 s | 0.21 s | ω 1.40 (+17 %) | **34°** after cut | | |

**Ray order (`orden_rayos.py`):** robot 4 **REVERSED** (0 of 10 and 0 of 5 scans favour the assumed order), so controllers run with `--rayos-invertidos`; robot 2 forward (4 of 6, weak evidence; the difference under the same driver is unexplained).

**Deployment conclusions:** (1) 0.30 m/s is not reachable on robot 4; **base speed 0.20 m/s**, which brakes within the shield contract on both robots (5.5 and 10.4 vs 11 cm). (2) At 1.2 rad/s the turn gate passes on both (0.25 and 0.60 s) but both overrun 24–34° after the cut. (3) Robot 2 curves at 0.20 m/s; robot 4 goes straight. (4) With the relay off the laptop, `enlace.reloj` discards all data: map the relay clock or give the laptop a route to the robot network.


<a id="s79"></a>

## #79 — Network, OptiTrack and robot 4 ready for the V14 controller (17 Nov 2026)

A laptop route `ip route 10.42.0.0/24 via 192.168.55.1` and two `iptables FORWARD` rules on the Orin give direct access to the robots (2–11 ms; lost on reboot). Relays now run on the laptop (`relevo.sh` with `PEERS`), which removes the clock problem of [#76](LAB_NOTEBOOK.md#s76) and [#78](LAB_NOTEBOOK.md#s78). Motive bodies were recreated; robot 4 = id 15, identified by turning it in place. The `controlador_v14.py` defaults and the 11 Nov offsets are void, so `--cuerpo-ot`/`--desfase-rumbo` must be passed. Robot 4 heading offset from a 20 cm straight run: **+0.75° (spread 2.6°, n = 208)**. Robot 4's laser TF is published from the laptop (`despliegue_v14/tf_laser.sh`, yaw 180°, z 0.1125). Command: `./controlador.sh robot4 47814 --modo nominal --v_max 0.20 --meta=X,Y --cuerpo-ot 15 --desfase-rumbo 0.75 --puerto-ot 47914 --rayos-invertidos`.


<a id="s80"></a>

## #80 — First run of the V14 controller on a physical robot (robot 4, nominal) (17 Nov 2026, result)

`controlador_v14 --modo nominal`, v_max 0.20, from (0.45, 0.63) to (−1.0, 1.2), 1.56 m (`despliegue_v14/registros/r4_nominal_1.jsonl`): armed at first attempt and **reached 1.6 cm from the goal in ~10 s** at 0.14–0.18 m/s, with no stale-data pauses and the stop confirmed by the relay. One track was marked moving while everything was still (phantom or neighbouring robot; unverified). This was the first time the V14 controller moved a real robot. Robot 3 after the encoder repair: correct turn sign, straight push (5.7 cm by odometry, 5.3 cm by LIDAR with `--laser-yaw 180`), braking 0.7 cm.


<a id="s81"></a>

## #81 — Robot 4 with both models on hardware; blockers for pairs (17 Nov 2026, result)

One run per arm, different paths (not a paired comparison):

| Run | Path | Time | Distance (straight line) | Final error | Reversals | Stopped |
|---|---|---|---|---|---|---|
| nominal | (0.45, 0.63) → (−1.0, 1.2) | 10.1 s | 1.58 m (1.55) | 1.6 cm | 0 | 3 % |
| V14-α | (−0.99, 1.21) → (0.45, 0.63) | 11.7 s | 1.61 m (1.54) | 4.1 cm | 1 | 9 % |
| V14-M | (0.43, 0.59) → (−1.0, 1.2) | 11.9 s | 1.67 m (1.53) | 13 cm | 2 | 13 % |

All three arrive and stop; no shield ticks; compute p95 ≤ 1.3 ms. V14-α moved α between 0.05 and 1.0; V14-M commanded mean ω 0.62 rad/s (nominal 0.11). Robot 3's `LASER_YAW` was set to π and its body is id 16. **Blockers:** (1) Motive bodies tilted (swan02 13.2°, swan03 123°) are discarded by the > 10° Y-up guard, leaving robots 2 and 3 without pose; (2) robot 1's relay receives no odometry or LIDAR over the network; (3) robot 2's LIDAR does not publish after a reboot. GUI formations (`terminal_GUI/js/experimento.js`): exchange, frontal, crossing, rotation, convoy; radius 1.5 m.


<a id="s82"></a>

## #82 — Rotated Motive bodies: reference-orientation correction (17 Nov 2026)

Bodies recreated with the robots flat and facing +X still came out rotated (141.9° and 157.3° tilt). New option `--ot-qref qx,qy,qz,qw` (captured with `ot_qref.py`; changes only in `enlace.py`, `controlador_v14.py`, `prueba_frenado.py`, `analizar_frenado.py`): robot rotation = q ⊗ q_ref⁻¹, with the tilt check applied after the correction. Synthetic test: body flipped 150° and robot turned 30° → heading 30.00°; an added Y-up is still detected. `pruebas_revision` 32 OK. Robot 3 now gives a valid pose. **Robot 3 ray order: REVERSED** (1 of 5 and 0 of 3). Robot 1: odometry restored after restarting the micro-ROS agent, but its scans do not reach the network (hypothesis: weak WiFi, −74 to −76 dBm). Robot 2: LIDAR start-up ended with `startup.ok = false`.


<a id="s83"></a>

## #83 — Two-robot frontal experiment, robots 3 and 4 (17 Nov 2026, result)

GUI "Frontal" formation, v_max 0.20, σ 0.5; logs `despliegue_v14/registros/frontal_*`.

| Run | Outcome | Min. centre distance |
|---|---|---|
| nominal, y = 0 | both arrive (0.5 / 4.5 cm; 23 / 33 s) | 0.57 m |
| α, y = 0 | r4 arrives; **r3 boxed in** between parked robots 1 and 2 (148 reversals, shield 75 %, no arrival in 60 s) | 0.68 m |
| α, y = 0.7 | both arrive (3.8 / 3.7 cm; 25 / 46 s) | 0.72 m |
| mov, y = 0.7 | **neither arrives**: r4 stopped by the OptiTrack watchdog (tilt 11.6° > 10°); r3 0.61 m from goal, shield 69 % | 0.51 m |

No contact. The author observed that the robots are too cautious with room to spare (disc R_B 0.23 + C0 + margin for non-moving tracks); nothing was changed, since that is what was trained. Final identification: **robot 2 = id 16, robot 3 = id 17** (Motive names crossed); offsets −1.35° and +0.1°.


<a id="s84"></a>

## #84 — Arena session continued: repositioning, two-robot crossing, boxes (17 Nov 2026, result)

Robots 2, 3 and 4 with v_max 0.20 and the frozen models; robot 1 removed. A new run supervisor reads the OptiTrack CSV (staleness 0.40 s, geofence ±1.70 m, separation 0.50 m) and only adds stops. Robot 4 dropped out (unreachable, then battery), so the three-robot runs stay pending. All runs are descriptive, one per condition.

| Run | Outcome |
|---|---|
| repositioning (10 attempts, nominal) | 6 arrive with 1.49–14.73 cm error in 5.1–19.2 s; r4 never moved (unreachable); one attempt rejected before launch; r3 blocked next to r4 once; r2 motionless once although the relay echoed v ≈ 0.0894 m/s, ω ≈ +0.929 rad/s |
| crossing, nominal: r3 (−1.5, 0) → (1.5, 0), r2 (0, −1.5) → (0, 1.5) | both arrive: r3 24.3 s / 4.57 cm, r2 40.9 s / 13.48 cm; min. separation 0.657 m |
| crossing, α | aborted before arming by a supervisor defect (freshness evaluated over historical frames; fixed); not a model evaluation |
| crossing, mov | r3 arrives 22.5 s / 2.32 cm; r2 does not (0.2343 m), 34.5 s motionless with non-zero command; min. separation 0.735 m |

**Boxes** (~0.50 × 0.30 m near the origin; the controller has no map and sees them only by LIDAR). `--hasta-llegar` removes the time limit while keeping every guard. Diagonal exchange: starts r2 (−1.2, 1.2), r3 (1.2, −1.2), goals swapped. In mov, r3 arrived in 23.0 s / 4.56 cm; r2 stopped 1.566 m from its goal (shield 77.7 %), with both wheel PI loops saturated (`sat_l = sat_r = 1`), wheel speeds zero and the motor board enabled; the operator saw ~20 cm free in front of the box and no collision. An experimental `--rodeo` (lateral sub-goal after 4 s motionless) chose a sub-goal, but r2 still did not move. The cause of r2's stalls is undetermined.


<a id="s85"></a>

## #85 — Arena-based localization on the robots; robot 2 diagnosis (17 Nov 2026, result)

**Integration.** V14 accepts `--fuente-pose arena`, `--inicio-arena=x,y` and `--dimensiones-arena=W,H`: walls are fitted with `arena_loc`, the start mark selects the symmetry hypothesis, and no OptiTrack data enter the controller (the supervisor still uses OptiTrack for separation and geofence). `optitrack` stays the default. `arena_loc` tests 30 pass; TCP smoke without OptiTrack reached the goal at 4.1 cm.

**Replay of the box exchange** (retrospective). With 3.94 × 3.94 m the two frames differed by 27.1 cm (r2) and 18.3 cm (r3). Using 3.81 × 3.55 m (rounded mean of blind LIDAR estimates; no tape measurement): position median/p95 2.5/5.9 cm (r2) and 4.1/6.6 cm (r3), coverage 99.7/99.3 %, heading median/p95 0.48/1.26° and 2.69/4.92° (r3 exceeds the 2° median).

| Physical run (arena pose) | Outcome |
|---|---|
| r3, mov, (−1.2, 1.2) → (−1.2, 0.5) | arrived in 5.6 s; error 0.108 m by `arena_loc`, 0.1392 m by Motive |
| r3 with boxes, mov, (−1.301, 0.4043) → (1, −1) | arrived in 18.1 s; error 0.059 m internal, 0.086 m external |
| r3 with boxes, nominal, reverse path | did not arrive (2.5961 m), stopped 96.4 % |
| r2, mov, (1.513, 0.1353) → (0.95, 0.85) | advanced 0.10 m, then motionless with both PI loops saturated, u = (0.20, −1.20); manual ALTO, error 0.8508 m |

These are short functional trials, not tests of policy improvement or avoidance. **Robot 2:** the stall reproduced away from the original jam; the evidence does not separate battery, friction or wheel control. Next: log per-wheel reference, applied command, encoder, voltage under load and OptiTrack together.


<a id="s86"></a>

## #86 — Analysis of all physical logs of 17 Nov 2026 (descriptive, post hoc)

Source: 33 controller logs with ≥ 20 armed navigating ticks (`despliegue_v14/registros/`) and [#80](LAB_NOTEBOOK.md#s80)–[#85](LAB_NOTEBOOK.md#s85). For each stopped tick (|v| < 0.02): whether the shield clipped, the nominal asked for ≈ 0, the command was an in-place turn, or forward ≥ 0.05 was commanded without motion.

**What works:** in a clear arena all three arms arrive with 1–6 cm error (17 of 19 unobstructed runs); stopped time 2–15 %, mostly the initial turn; zero contacts all day; compute ≤ 2.4 ms per tick.

**Failure modes:**
1. **Blocked by a stopped robot or an occupied goal** (5 runs): shield E13 clips forward motion in 95–96 % of stopped ticks with the nearest track at 0.55–0.60 m (bodies touch at 0.46). There is no exit behaviour: v ∈ [0, v_max], so **the robots never reverse**.
2. **Creeping at boxes inside the dead zone** (96 % stopped): the sector constraint v·n ≤ (ρ − R_B − C0)/TAU_S (TAU_S = 1.5 s) leaves the nominal asking 0.037 m/s, quantized to 0.03 m/s, below the measured dead zone (~0.03–0.05 m/s). The robot neither advances nor goes around: the over-caution the author observed.
3. **Robot 2 motionless with non-zero command** (4 runs, 77–100 % stopped): relay echo correct, both PI loops saturated, encoders and OptiTrack still, also far from obstacles. Robot 2 hardware (traction, motor or battery under load), not controller or model.
4. **OptiTrack quality stops:** apparent body tilts of 11.6°, 15° and 34° with flat robots triggered the guard as designed.
5. **LIDAR start-up and network faults** (robot 2 LIDAR, robot 1 scans, one Orin reboot, one WiFi switch).
6. **Hesitation:** 0–13 turn reversals/min in free runs (V14-M 10–13/min, as in simulation), 152/min when trapped. The T_INV = 3 s lock belongs to the nominal; V14-M's ω correction bypasses it.

**Conclusion:** the control core works; it lacks robustness to situations training covered poorly (occupied goals, boxes between robot and goal, stopped robots) and to infrastructure faults.


<a id="s87"></a>

## #87 — Decision (author): halve the margins and add robustness improvements (18 Nov 2026)

Decision (author): halve the distance at which the shields activate ("0.2 m instead of 0.5"), since there is ample room and the real robots show no collisions, and implement the other improvements. **Declared interpretation:** 0.5 m is the minimum centre-to-centre separation the shield imposes (2·R_B + C0 = 0.51 m), and 0.2 m between centres is impossible (bodies touch at 0.46 m), so the margin above the body is halved: C0 0.05 → 0.025, ε for non-moving tracks 0.05·s → 0.025·s, TAU_S 1.5 → 0.75 s, ORCA caution margin halved (0.01–0.175 m); R_B, EPS_MOVIL, T_P, T_B and the limits unchanged. Implemented as package `v14r/` (`v13b/` stays frozen). Anything measured physically with v14r is descriptive, outside the V14 confirmatory protocol.


<a id="s88"></a>

## #88 — v14r: halved margins and robustness improvements, simulation test (18 Nov 2026, result)

Margin diff verified (only C0, TAU_S, EPS_ESTATICA, CAUTELA); `v13b` intact; `pruebas_mejoras` 40/40; `v14r/tests` 83 OK + 2 skipped; deployment parity 0.0 with `v13b` (11 975 comparisons) and with `v14r` without improvements (12 221). Deployment: `--paquete v14r` (checked against `despliegue_v14/manifiesto_v14r.json`). Improvements active by default, each can be disabled (`--sin-mejoras`):
- C1 minimum speed 0.05 m/s if the shield allows it;
- C2 3 s turn-reversal lock on the final output of every mode;
- C3 arrival by proximity if a track is < 0.5 m from the goal, the robot < 0.7 m, and 2 s without progress;
- C4 jam escape: lateral sub-goals 0.4–0.6 m to the freer side, max. 3, no reverse.

`chequeo_previo.py` gives a per-robot go/no-go (route, relay data, fresh OptiTrack, free goals).

**Simulation, v14r vs v13b** (margins only; same policies; 1000 paired episodes, `mezcla`, bank 130.8 M):

| Arm | Success v13b → v14r | Contacts /1000 | J_σ v14r/v13b [97.5 % CI] | Stopped |
|---|---|---|---|---|
| B1 | 75.5 → 75.8 % | 2 → 8 | 0.980 [0.960, 1.002] | 24.3 → 23.0 % |
| V14-α | 74.5 → 75.0 % | 2 → 8 | 0.998 [0.977, 1.019] | 23.8 → 22.5 % |
| V14-M | 79.9 → 79.7 % | 1 → 3 | 0.980 [0.959, 1.002] | 14.9 → 13.6 % |

Halving the margin barely changes time and success (CIs contain 1); contacts rise from 1–2 to 3–8 per 1000 (paired difference +0.2 to +0.6 points, CI containing 0). The simulation bank has almost no boxes or stopped robots, where the benefit is expected, so the arena will measure it (descriptive).

<a id="s89"></a>

## #89 — Pure non-RL comparators: design and fidelity-validation pre-registration (18 Nov 2026, pre-registration)

The author asked for non-RL methods from the literature, deployable on the robots from Tuesday 24 Nov 2026: NH-ORCA, DD-AVOCADO and, mandatorily, BB-PSO + RVO (Sanchez-Vaca, Sanchez-Ante and Abaunza 2026). The methods run **pure**: no N13, no E13 shield, no C1–C4, no geofence or proximity stop ("if they collide, so be it"). Only V14 infrastructure is reused (relay, LIDAR tracks from v13b, OptiTrack goal, logging, manual STOP, zero command on missing data).

Package `theory_sim/comparadores/`: `metodos/bbpso.py` (eqs. 2, 5–14; declared readings D1–D7, including a speed bound `norma` (text) or `caja` (per component, the only reading compatible with the paper's 26.11 m in 31.09 s = 0.84 m/s > v_max 0.7)); `metodos/avocado_dd.py` (Table I: a .3, c .7, d 2, κ 14.15, ε 3.22, δ .57, b 0; public code: 2.5 m neighbourhood, 15 neighbours, τ = τ_obst = 2.5 s; ε_max 0.10, T 0.35). **NH-ORCA** is the same core with α = ½, so the ORCA–AVOCADO pair isolates the opinion term. `adaptador.py` exposes the N13 interface for simulation and robot; all three use NH-ORCA tracking (BB-PSO has no differential-drive version: declared).

**Pre-registered fidelity validation** (`comparadores/validacion_papers.py`, holonomic simulator `sim_holo.py`, exact neighbour state):
- **V-BB:** 8 robots, R = 12 m, r 0.3, v_max 0.7, a_max 2.0, Δt 0.1; S1–S10 × 10 runs, BB-PSO and greedy, both bounds. **B1** 0 collision steps; **B2** all arrive (T_max 150 s); **B4** Spearman priority–arrival time < 0 with p < 0.05 in S3–S10. Descriptive: **B3** mean time and distance within ±15 % of Tables 5/6; **B5** BB-PSO vs. greedy (paper −1.38 % time, −1.78 % distance). B3 selects the bound; fidelity passes if B1, B2, B4 pass under it.
- **V-AV:** `simple_example.py` scenario (10 agents, R 3), with none and with {0, 3, 4} non-cooperative, 20 runs. **A1** without non-cooperative agents, AVOCADO and ORCA collision-free with ≥ 95 % arrivals; **A2** with them, runs with a cooperative collision AVOCADO ≤ ORCA.
- Failures are reported as is; no parameter is retuned to pass.

<a id="s90"></a>

## #90 — V-AV fails A1; cause is the ORCA-line reference (18 Nov 2026, result)

First run (`comparadores/validacion.out`, 20 runs per arm): AVOCADO all-cooperative collided in **20/20** runs (min. clearance −0.35 m); ORCA all-cooperative had 0/20 collisions but **0 %** arrivals; with {0,3,4} non-cooperative, AVOCADO 20/20 with collision, ORCA 0/20. **A1 FAILS**; A2 not evaluable.

Diagnosis: with the line reference at the preferred velocity (eq. 7 of the text, as used in v12), even a fixed α = ½ collides; with the current velocity, AVOCADO does not (0 steps). The authors' public code (`src/Agent.cpp`, `computeNewVelocity`) uses the current velocity, omits the line when the AVOCADO share is 0, and uses `prefVelocity_` only in `linearProgram2`. ORCA's failure is a deadlock from the circle's perfect symmetry, which RVO2's Circle example breaks by perturbing v_pref (‖δ‖ ≤ 1e-4). v12's DD-AVOCADO-SWAN arm inherits the text-based reference.

Fix (declared deviation, triggered by an implementation error the test exposed): `referencia = 'actual'` and line omission in `metodos/avocado_dd.py`; symmetry perturbation only in the holonomic validation (`sim_holo.correr(perturbar=1e-4)`). V-AV is rerun with the same A1/A2.

<a id="s91"></a>

## #91 — Fidelity results: V-BB passes with the per-component bound; V-AV is safe but A1 fails on deadlocks (18 Nov 2026, result)

**V-BB** (10 runs × S1–S10):

| bound / arm | B1 | B2 | B3 (±15 %) | B4 Spearman P–T | mean T / D |
|---|---|---|---|---|---|
| norma / BB-PSO | yes | **no** | 4/10 | −0.41 (p 1e-27) | 41.6 s / 28.9 m |
| norma / greedy | yes | yes | 4/10 | −0.46 | 41.7 / 28.5 |
| **caja / BB-PSO** | **yes** | **yes** | **10/10** | **−0.18 (p 3e-6)** | **34.4 / 28.8** (paper 35.4 / 29.2) |
| caja / greedy | yes | yes | 10/10 | −0.35 | 34.6 / 29.2 (paper 35.9 / 29.8) |

B5 under caja: −0.6 % time, −1.3 % distance (paper −1.38 %, −1.78 %). **`cota='caja'` is adopted**; B1, B2, B4 pass, so the BB-PSO core is faithful. Neither this paper nor the authors' ICINCO 2025 paper defines `ip`; D1 remains our reading.

**V-AV run 2:** AVOCADO 9/20 with collision. Two more causes: u was still computed from v_pref, and v12's observer (`v12.avocado.AVObserver`) differs from `Agent.cpp` (`computeAlphas`) in four points (attention from current velocities, evidence from the previous step's u, unclipped opinion, negative evidence at u = 0). Observer `ObsCodigo` was rewritten to match the public code.

**V-AV run 3** (`resultados/validacion_av_v3.json`): AVOCADO all-cooperative 0/20 collisions, **71 %** arrivals; ORCA 0/20, **0 %** arrivals (ring deadlocked at r ≈ 0.7 m); with {0,3,4} non-cooperative both 0/20 and 100 %. **A1 FAILS** (< 95 %); **A2 passes without discriminating** (0 = 0). The cores no longer collide; the failure mode is symmetric deadlock in a very dense circle (with 2 and 4 agents ORCA arrives). Nothing was tuned. In the arena, symmetric deadlock is an expected failure of ORCA and a possible one of AVOCADO.

<a id="s92"></a>

## #92 — Pure comparators in the SWAN simulation with literal parameters (18 Nov 2026, descriptive)

Bank 130 960 000 + k, 200 episodes per arm (stratum `mezcla`, v_max 0.20, half heterogeneous σ); `comparadores/resultados/sim_swan_20261118_0147.json` and `_0159.json`.

| arm | success | contact (robot / structure) | not arrived | reversals/min | stopped | ms/tick |
|---|---|---|---|---|---|---|
| NH-ORCA | 31.0 % | 4.5 % (9 / 0) | 64.5 % | 48.5 | 40 % | 3.1 |
| DD-AVOCADO | 32.5 % | 6.0 % (12 / 0) | 61.5 % | 48.5 | 40 % | 3.2 |
| BB-PSO + RVO (caja) | 0 % | 74.5 % (0 / 149) | 25.5 % | 53.9 | 41 % | 91 |
| BB-PSO + NH-ORCA wrapper (D8) | 0 % | 11 % (0 / 22) | 89 % | 74.1 | 24 % | 95 |
| V14 nominal | 72.5 % | 0 % | 27.5 % | 2.4 | 22 % | 2.6 |

ORCA and AVOCADO hesitate because NH tracking with T = 0.35 s (a TurtleBot 2 value) meets a SWAN command delay of 0.10–0.27 s, the same effect that led V13/V14 to T_NH 1.4 ([#62](LAB_NOTEBOOK.md#s62)). Holonomic BB-PSO has no tracking-error bound and hits walls; with the wrapper it never arrives, because d_safe = 2.1 m (tuned on a 24 m circle) makes repulsion dominate attraction over most of the 4 m arena. The papers' parameters belong to their scale and platform; whether to retune them is left to the author.

<a id="s93"></a>

## #93 — Author decisions and pre-registration of comparator retuning (18 Nov 2026, pre-registration)

Decisions (author): (1) two configurations per method, literal and retuned to the SWAN arena with the paper's own tuning procedure under the same budget, all reported; (2) BB-PSO with the NH-ORCA wrapper (D8); (3) neighbours from LIDAR, the same information contract as V14. BB-PSO time to collision was vectorized (identical output; 91 → 18 ms/tick).

**Retuning** (`comparadores/ajuste.py`): tuning bank 130 970 000 + k, 80 paired episodes per evaluation, **36 evaluations per method**, common score S = 1000·(fraction with contact) + mean(J_σ)/T_max. NH-ORCA and DD-AVOCADO: Bayesian optimization (GP Matérn 5/2 + EI; 8 Latin hypercube + 28) over T ∈ [0.35, 1.6], ε_max ∈ [0.03, 0.12], τ = τ_obst ∈ [1, 6] (plus a, κ, ε, δ for AVOCADO). BB-PSO: its staged grid I–III (12 + 16 + 8), d_safe scaled by R_B/0.3 (0.92–1.61 m), wrapper T and ε_max taken from NH-ORCA. Lowest S wins. **Comparison** (`comparadores/comparar_sim.py`): new bank 130 980 000 + k, 200 paired episodes, descriptive. Literal and retuned versions both go to the physical tests under a separately pre-registered protocol.

<a id="s94"></a>

## #94 — Comparator retuning and SWAN simulation comparison (18 Nov 2026, result)

**Retuning** (`comparadores/resultados/ajuste.json`; lowest S):
- **NH-ORCA** (36 BO evaluations, 13/36 contact-free): T = 0.375 s, ε_max = 0.118 m, τ = τ_obst = 4.22 s (S 0.85). BO kept T near the literal 0.35.
- **DD-AVOCADO** (36 BO, none contact-free): T = 0.571, ε_max = 0.115, τ = τ_obst = 1.01, a = 1.24, κ = 9.05, ε = 3.18, δ = 0.268 (S 38.3; contact 3.75 %).
- **BB-PSO + D8**: **34 distinct evaluations, not 36** (the base point of stages II and III was reused; none added). Winner α = 2, β = 7, T_h = 3.0, d_safe = 0.92 m, N = 40, |RV| = 50, ip = 0.85 (S 26.0; contact 2.5 %). **Success 0 % in all 34.**

**Comparison** (`comparadores/resultados/comparar_sim.json`, new bank 130 980 000 + k, 200 paired episodes):

| arm | success | contact (robot / structure) | not arrived | arrival T | J_σ | rev/min | stopped |
|---|---|---|---|---|---|---|---|
| NH-ORCA literal | 39.0 % | 3.0 % (6 / 0) | 58.0 % | 35.9 s | 49.6 | 48.0 | 38 % |
| NH-ORCA retuned | 36.5 % | 2.0 % (4 / 0) | 61.5 % | 36.9 s | 50.7 | 47.7 | 39 % |
| DD-AVOCADO literal | 39.5 % | 3.5 % (7 / 0) | 57.0 % | 36.5 s | 50.0 | 48.5 | 37 % |
| DD-AVOCADO retuned | 44.5 % | 3.0 % (6 / 0) | 52.5 % | 37.1 s | 48.6 | 33.4 | 33 % |
| BB-PSO + D8 literal | 1.0 % | 9.5 % (0 / 19) | 89.5 % | 44.6 s | 63.9 | 75.4 | 23 % |
| BB-PSO + D8 retuned | 0 % | 9.0 % (0 / 18) | 91.0 % | 47.7 s | 64.5 | 73.4 | 26 % |
| V14 nominal | 75.0 % | 1.0 % (2 / 0) | 24.0 % | 29.3 s | 32.3 | 2.8 | 20 % |

Retuning barely changes NH-ORCA; retuned DD-AVOCADO gains 5 pp and drops reversals from 48 to 33/min; BB-PSO never arrives. Winner's bias is visible: contact 0 / 3.75 / 2.5 % on the tuning bank vs. 2 / 3 / 9 % on the new bank (ORCA / AVOCADO / BB-PSO). Both configurations are frozen in `comparadores/configs.py` (test `test_configs_igual_a_ajuste`); `controlador_comparador.py` requires `--config literal|reajustado`. TCP smoke test (`comparadores/humo_configs.out`): NH-ORCA and DD-AVOCADO arrive (0.04 m); BB-PSO in every configuration ends 0.6–0.9 m from the goal spinning in place, with constant J ≈ 2.31, read here as a local minimum of J [corrected in [#110](LAB_NOTEBOOK.md#s110): the main cause was our D5, not the method].

**Side study R12-20261119 (passive LIDAR diagnosis per boot_id, 19 Nov 2026).** Boots with at least one LIDAR success: R1 4/8, R2 2/8, R4 3/6 (selected logs, not rates); within a boot the outcome never changed. R2 gave no descriptor in seven-round checks, 0 scans in 15 s, and seven kernel OC ALARM messages (zero on R1/R4), which argues for measuring its power supply (proposed test: reciprocal swap of sensor/adapter/cable with R4). R1 delivered 7.43 Hz locally but 1.79 Hz at the laptop (gap 6.36 s) at −78 dBm, so its weak link is the hypothesis to test. Data in `lidar_arranque/registros/estudio_r12_20261119/`. Accepting any repair requires a 120 s check (≥ 4 Hz, gap < 1 s) on independent boots.

<a id="s95"></a>

## #95 — Arena session 19 Nov 2026: network, LIDAR, OptiTrack and calibration before the tests (19 Nov 2026, descriptive)

**Start (no robot motion).** The Orin had rebooted and lost the laptop route and `iptables` (restored by the author). LIDAR: r1 and r4 OK; r2 silent (as on 17 Nov); r3 silent this boot, so `lidar-continuo` and `slam` did not start. With the laptop relays active, ping rose to 0.2–3 s even from the Orin: the bottleneck is airtime on r1's weak link (−78 dBm), not USB forwarding. OptiTrack bodies are now ids 1–4 (`swan01`…`swan04`), invalidating the 17 Nov q_ref.

**r1 link (R1-TRANSPORTE-20261119).** Target: 120 s, ≥ 4 Hz, gap < 1 s. Local 7.60 Hz with gap 1.56 s; laptop 7.73 Hz, gap 1.50 s; compressed SSH channel gap 2.576 s; none passed, and the tunnel was rejected. A revised WiFi watchdog (installed, hash 4398e908…bceb1015) removed forced reassociations but not the gaps (laptop gap 1.472 s). RTT median/p95/max ms: Orin→R1 2.28/17.4/24.4, R1→Orin 4.62/59.1/77.6, Orin→R4 2.05/7.89/16.6.

**Calibration.** The author confirmed `swanN` = robot N; q_ref captured with spread ≤ 0.19° and corrected tilt 0.0° (`despliegue_v14/registros/sesion_20261119/CALIBRACION.md`). Straight-line runs (0.10 m/s × 2 s): r4 advance 0.213 m odometry / 0.217 m LIDAR, start delay 0.13 s, overshoot ×1.67; **heading offsets r4 −2.9°, r3 −1.84°, r2 −1.04°, r1 −3.3°**. After reboots (r2 with a replaced cable: local 120 s test PASS, 6.97 Hz, gap 0.754 s; laptop FAIL, gap 1.107 s) and moving the Orin closer to r1, laptop rates were 31.7–34.2 Hz odometry and 7.2–7.9 Hz scans with max gaps 0.16–0.31 s: **all four robots GREEN**. Ray-order turns with `orden_rayos.py`: **r2 INVERTED** (0 of 15 scans for "forward"), overturning the weak 17 Nov reading; r1 weakly inverted; all four run with `--rayos-invertidos`.

**Laptop-loop positioning** (V14-α + v14r): r3 and r2 arrived at 0.11 m but spent 35 % and 49 % paused on stale data (0.6–0.7 s late); r1 did not arm (no odometry). **Decision (author):** use arena-based localization instead of OptiTrack and run the model ON BOARD; the laptop only sends start, goal and launch. Arena size from LIDAR: x = −1.90 / +1.97 (3.87 m), y = −1.92 / +2.08 (4.00 m); boxes against the walls cut usable y to ~3.35 m, so Swap ×4 should use radius ≤ 1.25 on y.

**Side studies on LIDAR head detection (shadow mode, no control change).** CABEZAS-01 (isolated 35 mm circular shape; target precision ≥ 95 %): on five evaluation runs, 592 scans and 373 geometric opportunities gave zero declarations; **fails**, and the motion threshold also discards real stationary neighbours (`theory_sim/cabezas/`). CABEZAS-QUIETOS (12-feature signature bank, weak OptiTrack labels): weights frozen before a second capture gave 137 weak associations and 1 background among 330 opportunities, but 0 associations with the whole sensor held out; no IDs are assigned and no generalization is claimed (`theory_sim/cabezas/quietos/`).

<a id="s96"></a>

## #96 — On-board deployment (V14 controller inside each robot, arena-based pose): first tests (19 Nov 2026)

New package `theory_sim/despliegue_abordo/` makes the robots autonomous, with laptop and Orin only observing: image `swan/v14a:arm64` (Python 3.10, numpy 2.2.6, scipy 1.15.3, numba 0.61.2, torch 2.5.1 CPU; built with QEMU), `sincronizar.sh`, `abordo.sh` (container, relay, TF, controller and STOP on the robot) and `lanzar_abordo.py` (simultaneous SSH launch; OptiTrack only for measurement and emergency STOP).

Arena dimensions had to be given as 4.00 × 3.87 (with 3.87,4.00 every correction failed). First autonomous run **`abordo1_r3`** (V14-α, v14r): arrived at 0.045 m by its own arena pose in 9.8 s, compute p95 12.4 ms on the Nano, with a ≈ 10 cm x bias against OptiTrack. In a passive corner check the rectangle localizer gave a reliable pose in **r3 99 %, r2 4 %, r4 1 %** of ticks: boxes against the walls and diagonal corner boards break the rectangle model on the left half.

**Side study CABEZAS-ESQUINAS (passive).** V2 of the head detector removed the one false alarm of V1 and kept the 137 earlier hits; R1→R2 returned nearby echoes in only 7/320 scans, so absence of echo is not absence of the neighbour.

<a id="s97"></a>

## #97 — On-board localization by map + ICP; OptiTrack only at start and for rescue (19 Nov 2026)

Decision (author): OptiTrack helps only at start and when a robot is lost. The rectangle localizer (`arena_loc.fuente_v14`) slides or rejects the pose on the left half even when seeded from OptiTrack (offline: r2 rms 0.085, re-locks 12 cm off; r4 slides 23 cm). New `arena_loc/mapa_icp.py`: fixed point map in the OptiTrack frame (`arena_loc/mapa_arena_20261119.npz`, 2541 points from 209 stationary scans of r2–r4) and trimmed point-to-point 2D ICP (accepts n ≥ 60, fraction ≥ 0.35, rms ≤ 0.045 m, jump ≤ 0.30 m / 15°). OptiTrack gives the initial pose (`--pose-inicial`) and a rescue file written by the laptop at ~2 Hz, read only after > 1 s without correction. `controlador_v14.py --fuente-pose mapa`; `pruebas_revision` 32/32.

Offline leave-one-out validation against OptiTrack: r2 3.0 cm (p95 6.2), r4 3.9 cm (p95 6.2), r3 8.5 cm (p95 14; 2.1 cm with the full map); heading median 0.5–3°; 99–100 % of scans corrected, including all corner scans where the rectangle failed. Passive on board (`pasivo_mapa4`, 30 s): 100 % of scans corrected on all four robots, 0 rescues; error vs. OptiTrack r1 8 cm, r2 6.6, r3 3, r4 2.7. All four ready to arm.

<a id="s98"></a>

## #98 — First on-board diagonal Swap ×4; interlocks removed and hesitation fixed (19 Nov 2026)

**`diag4_alfa_1`** (V14-α, v14r, map+ICP): r1, r2, r4 stopped themselves within a second (three consecutive ticks over 0.25 s); only r3 navigated; min. 0.54 m, no contact. Cause: r1, r2, r4 were in the 2-core 0.92 GHz power mode (cycle 0.2–0.9 s) vs. r3 at 4 cores 1.48 GHz (0.10 s). r3 also hesitated without obstacles (±20° heading oscillation) because the 3 s turn-reversal lock prevented correcting the real robot's overshoot.

**Author request: no interlocks.** Deployment changes (frozen v14r intact): `V14_T_INV_NOMINAL`, `d_encuentro` (C2 only with a track closer than d), `--sin-bloqueos` (no FAIL on slow ticks or odometry jumps; data tolerated up to 2 s); `lanzar_abordo.py` defaults to `--sin-bloqueos --t-inv-nominal 0 --d-encuentro 1.0` with no automatic laptop STOP. Tests `pruebas_revision` 32/32, `pruebas_mejoras` 40/40. `regreso_r3b`: arrived at 4.1 cm with **0 reversals**.

**Side study CRUCES-DIAG4 (track audit).** In alfa 3, R3→R1 had an echo in 44/45 raw scans but an associated arena-frame track in only 8/62 ticks, vs. 60/62 when projected with R3's OptiTrack pose: R3's pose error (median 0.160 m, 7.66°) caused the loss (`cabezas/quietos/contraste_pose.py`).

<a id="s99"></a>

## #99 — Full-power diagonal Swap ×4 with V14-α and V14-M; 0.10 m inter-robot radius (v14s) (19 Nov 2026)

With all robots at `nvpmodel -m 0` the control cycle is 0.100 s on all four. **`diag4_alfa_2`**: all arrived, but r3 ended **0.53 m** off by OptiTrack: its pose slid ~20 cm along the left wall with no rms increase. Fixes: ICP conditioning check (threshold 0.25), minimum range 0.22 m, direct OptiTrack rescue after > 1 s uncorrected, d_encuentro 1.6 m. **`diag4_alfa_3`**: all arrived, **OptiTrack final error 2–5 cm**, min. 0.63 m, reversals 3.5–4.8/min. **`diag4_mov_1`** (V14-M): all arrived, min. 0.51 m, reversals 5.5–8.5/min, path ×1.47–1.53.

The author observed hesitation and needless turning and asked for a **0.1 m protection radius per robot**: package `v14s` (copy of v14r, manifest `despliegue_v14/manifiesto_v14s.json`) with `R_ROBOT = 0.10` only against other robots (walls keep R_B = 0.2301); shield minimum centre distance 0.485 → 0.225 m. Same policies. **`diag4_mov_v14s_2`**: all arrived in 21–28 s (v14r 28–35 s), path ×1.15–1.41, total turn 375–668° (598–849°); reversals unchanged; **min. centre distance 0.45 m**. One run per arm: descriptive.

<a id="s100"></a>

## #100 — Why robots got lost and why they circled; fixes (19 Nov 2026)

In `diag4_alfa_v14s_1` r3 took 53 s with 1149° of turning and 3 detours. Pose error against OptiTrack (`despliegue_abordo/error_localizacion.py`) showed spikes of 0.2–0.43 m near the lower wall. **Cause: the arena changed after the 17:30 map** (lower boxes removed, new diagonal boards in the corners). New map `arena_loc/mapa_arena_20261119b.npz`; replaying the four runs, r1 p95 fell from 38 to 11 cm and r3 from 19–28 to 8–19 cm. r3's residual 7 cm offset is not a simple laser offset (open).

**Turning by phase:** encounters (track < 1.6 m) 62 %, free 19 %, arrival 12 %, initial alignment 8 %. The C4 detour confused yielding with being stuck, and near the goal the robot sought 5 cm while arrival counts at 0.15 m, so pose error made it spin (up to 247°). All robots had σ = 0.5, the most ambiguous case for yielding. **Fixes:** map b, `--no-rodeo` by default, `--parar-en-llegada` (zero command on entering 0.15 m). **`diag4_alfa_v14s_2`**: all arrived; **on-board localization p95 4.8–9.0 cm on all four (previously 16–34 cm)**; but **min. centre distance 0.26 m (r1–r2)**, probable contact (unconfirmed).

<a id="s101"></a>

## #101 — Emergent roundabout with equal σ; run with distinct priorities and 0.18 m radius (19 Nov 2026)

The author saw no contact but saw robots heading to a neighbour's corner first. In `diag4_alfa_v14s_2` (σ = 0.5 for all) r1, r3, r4 deviated 0.88–1.32 m from the straight line: an emergent roundabout. `v14s` now reads `V14S_R_ROBOT` (`--r-robot`). **`diag4_alfa_sigma_1`** (V14-α, R_ROBOT 0.18 → shield 0.385 m between centres; **σ r1 1.0, r2 0.67, r3 0.33, r4 0**): all arrived; **times 25, 26, 28, 33 s and path ×1.05, ×1.03, ×1.30, ×1.59, ordered by σ**; **median α 0.01 (σ = 1), 0.17, 0.09, 0.36 (σ = 0)**. Min. 0.45 m; localization p95 5.6–9.5 cm. One run, descriptive, but the first physical run where arrival order follows σ.

<a id="s102"></a>

## #102 — On-board configuration sweep (diagonal Swap ×4): model × inter-robot radius × priorities (20 Nov 2026)

`despliegue_abordo/barrido_config.py` alternates directions and logs to `comparacion/barrido.csv`. All runs: v14s, map b, no interlocks, no detour, stop at arrival, d_encuentro 1.6; σ "dist" = r1 1.0, r2 0.67, r3 0.33, r4 0. **8/8 runs, 32/32 arrivals.** Four-robot means:

| config | time (max) | path | turn | rev/min | min. sep. (m) |
|---|---|---|---|---|---|
| M 0.18 dist | 25.1 s (26) | ×1.36 | 538° | 8.3 | 0.49 |
| M 0.14 dist | 26.4 (30) | ×1.41 | 572° | 6.8 | 0.47 |
| α 0.14 dist | 29.7 (35) | ×1.27 | 568° | 5.0 | **0.35** |
| α 0.18 equal | 32.9 (37) | ×1.22 | 578° | 6.0 | 0.44 |
| M 0.18 equal | 34.0 (36) | ×1.54 | 754° | 5.7 | 0.39 |
| α 0.10 dist | 32.5 (34) | ×1.32 | 596° | 6.0 | **0.27** |
| M 0.10 dist | 28.9 (36) | ×1.50 | 662° | 9.4 | 0.40 |
| α 0.18 dist | 30.6 (34) | ×1.27 | 667° | 2.5 | 0.50 |

Final real error 0.09–0.13 m; localization p95 0.08–0.12 m. One run per cell, mixed directions, descriptive: distinct σ beats equal σ in both models; radius 0.18 beats 0.10/0.14. Finalists: M 0.18 dist (faster, less turning, more reversals) and α 0.18 dist (shorter paths, fewer reversals).

<a id="s103"></a>

## #103 — r2 immobile (flipped Motive body); start-up heading search; finalist confirmation (20 Nov 2026)

r2 did not arm (637/637 scans rejected) because its Motive body flipped and gave a false initial heading. **`mapa_icp` now tries 12 headings at 30° from the given position when the pose does not fit**; on r2's failed scans the heading was found on the first scan.

Aggregate over runs with all four arrived: **M 0.18 dist** (4 runs) 27.7 s, ×1.35, 576°, 7.6 rev/min, worst sep. 0.36 m; **α 0.18 dist** (4 runs) 31.8 s, ×1.30, 659°, **4.9 rev/min**, sep. 0.39 m. **Median α by σ in α 0.18 dist: σ 1 → 0.05, 0.67 → 0.16, 0.33 → 0.27, 0 → 0.37 (monotone in every run).** A corner board read as a track near the goal triggered early C3 arrival; `--meta-ocupada 0.35` became the default (v14r: 0.5). r1 (σ = 1) then deadlocked facing a box wall with the goal behind (β ≈ 140°); **C5 unlock turn** (`--desbloqueo`, 2 s: stopped by the shield with |β| > 60° ⇒ turn in place at 0.8 rad/s until |β| < 30°) freed it from the same pose (arrived, 0.108 m). When r1 lost WiFi mid-run its controller died with the SSH session; the controller now starts detached (`docker exec -d`).

<a id="s104"></a>

## #104 — r1 out of battery as a fixed obstacle; r2–r1 contact; unknown objects outside the map (20 Nov 2026)

r1 ran out of battery and was left in the arena as an obstacle; runs continued with r2–r4. The author reported a **light r2–r1 contact at 0.29 m between centres**: a stationary r1 shows only its LIDAR head (R_H 3.6 cm) above the scan plane, was classed as structure, and the shield kept 0.255 m to that point while r1's body touched. **Fix `nucleo_v14._desconocidos`** (`--desconocidos`, default): structure returns > 0.20 m from the map, < 2.5 m away and > 0.35 m from any track, clustered in 0.30 m cells (≥ 2 rays), become stationary tracks with a robot body; with the contact geometry the shield now gives v = 0.00 (0.04 without it). After r4 stayed blocked 44 s next to r1, **C4 detour was re-enabled only with no moving robot within 1.5 m** (`--rodeo-estatico`) and an **escape manoeuvre** was added to C5.

**Final batch `fin3c`** (r2–r4, all fixes; `barrido_8.log`): **12/12 arrivals.** α return 37.5 s and 54.9 s (min. 0.45 and **0.35 m** from r1); M out 26.8 s and 29.0 s (0.40 and 0.39 m). Final real error 0.06–0.13 m; localization p95 0.10–0.19 m. With a fixed obstacle in the centre α is slower and turns more than M (one or two runs per cell, asymmetric directions).

<a id="s105"></a>

## #105 — Close of the 19–20 Nov 2026 arena session (20 Nov 2026)

All descriptive, nothing confirmatory. (1) Autonomous on-board robots: relay and V14 controller inside each Jetson (`swan/v14a:arm64`), laptop only launches and measures; controller detached from the SSH session. (2) On-board map + ICP localization, OptiTrack only for initial pose and rescue, own heading search, loss detection by conditioning; p95 5–19 cm with the current map. (3) Interlocks removed (author request) and causes of hesitation and circling fixed (T_INV in encounters, detour only near stationary things, stop at arrival, C3 0.35, unlock turn and escape). (4) **Best configuration: inter-robot radius 0.18 m (v14s) with distinct σ**; M is fastest (~25–29 s), α hesitates least and its α falls monotonically with σ (0.37 → 0.05). (5) Objects outside the map treated as stationary robots after the r2–r1 contact. About 30 on-board runs with 4 and 3 robots; logs in `despliegue_v14/registros/sesion_20261119/` and `comparacion/barrido.csv`. Pending: physical robot size (to set R_ROBOT from data), r3's ~7 cm offset, r2's Motive body, more runs per finalist cell, and porting the comparators to on-board deployment with the same map localization.

<a id="s106"></a>

## #106 — What remains to improve physically: analysis of the 21 runs of the final configuration (20 Nov 2026, descriptive)

72 robot-runs (`despliegue_v14/registros/sesion_20261119/*_018_dist_*`), v14s, r 0.18, distinct σ. (1) **Reversals of commanded ω** (|ω| ≥ 0.2, sign flip within 3 s): α 1.1/min, M 2.1/min (12/min on 13 Nov). In M, **59 % come from the policy**; in α from the nominal (43 %) and the shield (38 %). (2) **Circling:** median path/straight 1.67 (α) and 1.50 (M), median total turn 634° and 568° (minimum for a diagonal ~90–180°); **~70 % of turning happens with another robot within 1.6 m**, so it is decision-making, not localization. (3) **Plant:** real turn gain (real/commanded ω) r1 0.70–1.13, r2 0.68–1.10, r3 0.74–1.17, **r4 0.05–0.97 (median ~0.5)**: robot 4 turns at half the commanded rate. (4) Localization is no longer the main cause. The remaining hesitation in M comes from the policy; the circling comes from encounter behaviour trained with 0.23 m discs and v13b margins, unlike the deployed setting (r 0.18, halved margins, real plant).

<a id="s107"></a>

## #107 — V15 requirements document (20 Nov 2026)

`v15/doc/requirements_v15.{tex,pdf}` specifies a V15 policy in which priority is visible and has an effect. It diagnoses why priority was not learned (zero-sum objective, [#65](LAB_NOTEBOOK.md#s65); uncoordinated selfishness with κ < 1, [#69](LAB_NOTEBOOK.md#s69)–[#70](LAB_NOTEBOOK.md#s70); few conflicts; low-leverage α channel; no communication). Proposal: drop the hand rule α(σ); team reward on DELAY relative to the solo path with convex 10:1 weights plus a cooperative "right-of-way" term per conflict (σ used only in training, CTDE); V15-α with a yield factor and V15-M with bounded ω increments and a reversal penalty; conflict-dense scenarios; randomization with measured arena ranges. Criteria: priority ≥ 80 % of conflicts with |Δσ| ≥ 0.5 resolved for the higher σ, ablation loses ≥ 50 % of the effect, hesitation ≤ 2/min, path ≤ 1.25×, turn ≤ 350°, contacts ≤ 0.5 %.

**Decision (author, 20 Nov 2026):** train two variants with the same MDP, scenarios, randomization and criteria: **V15-mano** (keeps α(σ) = 0.5 + 0.5(0.5 − σ), no right-of-way term) and **V15-aprendida** (no hand rule, 10:1 weights and right-of-way). The contrast measures what learning adds to priority. No training until the author says so.

<a id="s108"></a>

## #108 — V15: four-part review of the requirements and the `v15/` package (20 Nov 2026, no training)

A four-part read-only review (reward/learning, sim-to-real, metrics/protocol, implementation/compute) passed the requirements **conditional on fixes**. Main findings and resolutions:
- **The "zero-sum" diagnosis was false.** On the paired episodes of #65 the hand rule RAISES mean unweighted time by +0.94 s/agent [0.33, 1.57]; with 10:1, J_σ with/without rule 1.005 [0.981, 1.032]. Real causes of the null: α redistributes time at a loss; gain per conflict ≈ 0.6 vs. per-episode return σ ≈ 15 (SNR ≈ 0.04); almost no exploration in stage B; short GAE horizon; low evaluation power.
- **Reward oracle test before pre-registration** (`v15/oraculo.py`).
- **One conflict definition** (`v15/conflictos.py`): one window per pair per episode, opened at distance < 1.5 m with intent-path closest approach d_cpa ≤ 0.8 m; "prevails" = larger progress to goal (tie < 0.1 m is not correct). Right-of-way Ψ = −λ_c|Δσ|·clip((A_low − A_high)/0.3, 0, 1), sum per conflict ≤ 0 (not farmable); 10:1 weights only in contested ticks.
- **Contact 2·R_B = 0.46 m was incompatible with R_ROBOT 0.18**: robot–robot contact now uses the oriented CAD footprint (front–front 0.13 m, side–side 0.24, back–back 0.47; `v15/huella.py`).
- **The deployed stack was not the trained one**: `v15/capas.py` is a single implementation of C1–C3, C5, unknowns and stop-at-arrival for simulation and robot; C4 removed; arrival bonus only if true distance ≤ 0.25 m.
- **Randomization and scenes:** per-robot turn gain 85 % U[0.8, 1.25] + 15 % U[0.45, 0.8] (r4 measured 0.47), delay U[0.08, 0.30], map-localization noise and jumps; `gui` formations in 50 % of episodes. Observation 127 = V14's 113 + closest-approach and per-ID speed history.
- **Metrics:** single definitions for simulation and arena (decision hesitation before C2 and shield, field `u_pre_c2`; excess turn; footprint contact); arena design σ = {1, 1, 0, 0} in a Latin square; new banks 140–149 M (141 training, 142 validation, 143–144 confirmatory, 145 reserve).

`v15/` was built from v14s (v14s/v14r/v13b intact). Zero action reproduces the nominal exactly; torch–NumPy parity 3e-8. Descriptive, 32 episodes with σ {1, 1, 0, 0}: P_ok B1 0.42, B1h 0.36, V14-α 0.39, V14-M 0.63.

<a id="s109"></a>

## #109 — V15: oracle, calibration and pre-registration; training launched (23 Nov 2026, pre-registration)

**Decision (author, 23 Nov 2026):** launch V15 so it is trained for Tuesday's arena; taken as approval of λ_c = 45 and of both models (α first, then M). Tests `v15/tests/test_v15.py` 13/13 (zero action ⇒ bit-exact nominal; right-of-way never net positive; exact CPU resume). Localization mix fixed at 95 % map / 5 % measured.

**Reward oracle** (`v15/oraculo.py`, 300 paired scenes): P0 nominal P_ok 0.40, T 28.9 s; P1 yield by braking 0.69, 35.8 s, 4 contacts; P2 globally slow 0.63, 37.2 s; P4 coordinated α + braking 0.58, 31.1 s. **With λ_c = 3 no yielding policy beats P0** (P4 − P0 = −2.0 [−4.1, 0.0]): yielding also delays the high-σ robot. Grid: +0.5 [−1.8, 2.7] at 20, +2.0 [−0.6, 4.5] at 30, **+4.2 [1.2, 7.2] at 45** ⇒ **λ_c = 45** (expected cost ≈ +7 % mean time). **Calibration** (`v15/calibrar.py`): baseline P_ok 0.38–0.52, so the absolute v1 thresholds (P_ok ≥ 0.8, hesitation ≤ 2/min) were unreachable and criteria become RELATIVE.

**Pre-registration** (frozen in `rl/results/v15/protocol.json` with sha256 of v15/*.py):
- α: shared stage A 3 seeds × 10 M agent-steps, B 10 M per variant and seed; then M (A 3 × 20 M; B 10 M). Seeds 141 M. Selection (`orquestador.REGLAS_SELECCION`): contacts ≤ 0.5 % and ≤ B1h + 0.3 pp; real success ≥ B1h − 2 pp; sent hesitation ≤ B1h + 0.5/min; if no seed passes, FAIL.
- **Confirmatory** on 143 M and 144 M (both must pass; 97.5 % paired bootstrap CI): **H-S** footprint contacts ≤ 1.5 % and upper bound vs. B1h ≤ +0.5 pp; **H-P1 (aprendida, primary)** lower bound of P_ok − P_ok(abl) ≥ +0.10 and of P_ok − P_ok(B1h) > 0; **H-P2 (mano)** lower bound of P_ok − P_ok(B1h) ≥ −0.05; **RF5** sent hesitation ≤ B1h + 0.3/min; **cost** T / B1h upper bound ≤ 1.10 (aprendida), ≤ 1.03 (mano); **RF6** path/straight ≤ B1h + 0.05 and excess turn ≤ B1h. Holm over H-P1 and H-P2.
- **Arena:** σ {1,1,0,0} in a Latin square; P̂_ok ≥ 0.65 with lower bound > 0.5 and 0 footprint contacts.
- Any code or threshold change after freezing invalidates the confirmatory and forces use of 145 M.

<a id="s110"></a>

## #110 — Cross-audit of the comparators and pre-registration of the BB-PSO D5′ correction (23 Nov 2026, pre-registration)

The author requested a read-only cross-check to make sure the other methods are presented honestly and firmly. The comparators had just been ported on board with V14's infrastructure (`abordo.sh comparador`, `lanzar_abordo.py --metodo --config`, map pose, same tolerances and perception); on-board smoke test: ORCA and AVOCADO OK, BB-PSO FAILS as before. Findings, each checked by the author:
1. **D5 was an adaptation error.** The paper simulates without static obstacles and O is the other agents; our D5 put ALL LIDAR tracks in O. On 40 episodes with O = moving tracks, literal BB-PSO + D8 reached 45 % success (15 % with contact) vs. 0 % with D5. **The #94 reading ("a property of the method") is CORRECTED: the arrival failure was mainly due to our D5.**
2. **The paper contradicts itself on the weights:** abstract α = 4, β = 2; table and results figure α = 2, β = 3. Literal = α 2, β 3 until the paper's authors answer (the author asks); 4/2 simulated as contingency.
3. BB-PSO's in-place spinning comes from the D8 wrapper interacting with a stochastic optimizer, not from holonomic BB-PSO.
4–12. Adopted in the protocol ([#113](LAB_NOTEBOOK.md#s113)): same scenario and arena for V14 (declared); different radii (contacts by footprint only); 4 runs per arm ⇒ DESCRIPTIVE analysis (block permutation, minimum p 0.125); manual STOP only of the robot at risk; structure contact measured offline plus fixed video; BB-PSO Nano compute declared; declare the tuning-budget asymmetry and the absent RVO2 symmetry perturbation.

**Pre-registered D5′** (`CfgBBPSO.O_moviles = True`: O = moving neighbours; stationary objects and walls only as VO in RAV). `comparadores/correccion_d5.py`: 200 episodes of bank 130 980 000 + k with literal D5′ (α 2, β 3) and with α 4, β 2; the #93 staged grid rerun with D5′; 200 episodes of its winner. BBPSOL = literal D5′ and BBPSOR = D5′ winner go to the physical tests; D5 results stay reported. If D5′ also gives ~0 % success, that is reported.

<a id="s110b"></a>

## #110b — V15: on-board deployment package, confirmatory script and watcher (23 Nov 2026, training in progress)

Built outside the hash-frozen `v15/`: `despliegue_v15/nucleo_v15.py` (ROS-free single-robot core importing `v15`; **simulation ↔ core parity 0.0 EXACT** on 16 episodes, α and M, both variants, tick by tick); `despliegue_v15/controlador_v15.py` (no C4, unknowns on, v_max 0.20 and R_ROBOT 0.18 fixed, integrity checks against `rl/results/v15/protocol.json` and `despliegue_v15/manifiesto_v15.json`; TCP smoke test OK, max tick 18.8 ms); separate launch scripts and `PROTOCOLO_ARENA_V15.md`; `v15c/confirmatorio.py` implementing the #109 confirmatory (dry run with null policies: H-P1 fails, H-P2 passes, as expected); and the watcher `despliegue_v15/tras_entrenar.sh`, which runs parity and the confirmatory after selection.

**Pre-registration addendum (comparators, second audit round, before running).** D5′ over-corrects in BB-PSO's favour on liveness, since the paper keeps stopped agents in O. Sensitivity **D5″** (`CfgBBPSO.O_historial`: tracks that are or were ever moving; `comparadores/sensibilidad_d5pp.py`, 200 episodes). D5, D5′ and D5″ are reported together; D5′, pre-registered first, goes to the physical tests. Already seen before this addendum: D5′ literal = 51.5 % success, 16.5 % with contact.

<a id="s111"></a>

## #111 — V15: arena-run analysis with the simulation's definitions (23 Nov 2026)

`despliegue_v15/analizar_arena_v15.py` computes per run: P_ok with `v15.conflictos` on 10 Hz OptiTrack, footprint contacts with `v15.huella` (50 Hz OptiTrack; declared assumption: Motive body centre = axle/LIDAR), ARMED→ARRIVED time, decision and sent hesitation, path/straight and excess turn; aggregate P̂_ok with a one-sided 95 % (t) lower bound against the #109 physical criterion. Two measurement fixes: heading jumps from a flipped Motive body (> 0.3 rad between frames) are discarded, and heading is averaged to 10 Hz before integrating turn (at 124 Hz Motive noise inflated r2 from 490° to 1765°). Descriptive test on four V14 runs of 19 Nov (σ 1/.67/.33/0): P̂_ok 0.58 (lower bound 0.21), 0 footprint contacts (minima 0.0–0.03 m in some pairs: grazing), excess turn 85–735°, path/straight 1.03–1.47.

<a id="s112"></a>

## #112 — Comparators: results of the BB-PSO D5′ correction, D5″ and the D5′ grid (23 Nov 2026, result)

Pre-registered in [#110](LAB_NOTEBOOK.md#s110). The two entries numbered 110 exist because two work sessions wrote at the same time; the D5″ addendum in #110b belongs to the comparators. 200 episodes of bank 130 980 000 + k, descriptive (`comparadores/resultados/correccion_d5.json`, `correccion_d5pp.json`; ORCA, AVOCADO and V14 nominal as in #94):

| BB-PSO + D8 arm | success | episodes with contact (robot / structure) | timeout | rev/min | robots arriving |
|---|---|---|---|---|---|
| literal **D5** (adaptation error) | 1 % | 9.5 % (0 / 19) | 89.5 % | 75 | — |
| literal **D5′** (physical: BBPSOL) | **51.5 %** | **16.5 %** (32 / 1) | 32 % | 90 | 57 % |
| literal D5′, α 4, β 2 | 46.5 % | 21.5 % (43 / 0) | 32 % | 95 | 53 % |
| literal **D5″** (sensitivity) | 41.5 % | 10.5 % (18 / 3) | 48 % | 83 | 58 % |
| **retuned D5′** (physical: BBPSOR) | **51 %** | **7 %** (14 / 0) | 42 % | 100 | 60 % |

**D5′ grid** (34 evaluations): winner **α 1, β 5, T_h 2.5, d_safe 1.6107, n_iter 40, n_rv 30, ip 0.85** (S 38.35; contact 3.75 %, success 46 %), copied exactly to `comparadores/configs.py`; the D5 retuned configuration is retired.

With D5′, literal BB-PSO goes from 1 % to 51.5 % success, above ORCA literal (39 %) and AVOCADO literal (39.5 %) and close to retuned AVOCADO (44.5 %; standard error ≈ 3.5 pts), but it collides most (16.5 %) and hesitates most (90 rev/min); the retuned version keeps success and cuts contact to 7 % (3.75 % on the tuning bank: winner's bias). No comparator approaches V14 nominal (75 %), which is not a physical arm (no RL policy, with shield); simulation ends at first contact after 60 s whereas physical runs last 90 s, so rates do not compare one to one. D5″ lowers success and contact, so D5′ favours BB-PSO's liveness; it goes to the physical tests because it was pre-registered first. On-board simulated smoke test: all BB-PSO variants arrive (0.017–0.031 m).

<a id="s113"></a>

## #113 — Comparators: physical protocol frozen (23 Nov 2026, pre-registration)

`comparadores/PROTOCOLO_FISICO.md` **v4.1 FROZEN** after three read-only cross-check rounds; round 3 verified every number of #112 and of the protocol's Section 7 table against the JSON files, with no blocking issues. Round-3 adjustments applied before freezing: "V14 nominal" defined as the N13 pipeline without RL policy; BBPSOR winner's bias declared (3.75 % → 7 %); only the D5′ grid counts toward budget (34 evaluations vs. 36 BO); simulation vs. physical rates not compared one to one; D5′ vs. D5″ liveness bias declared.

Frozen design: 8 arms (V14alfa, V14M, ORCAL/R, AVOCADOL/R, BBPSOL/R) × 4 blocks of diagonal Swap ×4 (blocks 1 and 3 out, 2 and 4 return; order per block from `default_rng(20261124)`) = 32 runs. Pure methods, same on-board infrastructure (map+ICP, v13b perception with unknowns, `--sin-bloqueos`, 10 Hz, v_max 0.20, 90 s, fixed σ 1/.67/.33/0). Manual STOP only for physical risk (> 2 s pushing), only for the robot at risk. Primary outcomes: real arrival by OptiTrack ≤ 0.25 m (per path) and robot–robot contact by CAD footprint (per run); analysis `comparadores/analisis_fisico.py`, DESCRIPTIVE (exact block permutation, minimum p 0.125: nothing is declared significant). BBPSOL = α 2, β 3 unless the paper's authors confirm 4/2 before the session. V15 enters only if it passes its confirmatory (#109), position drawn with `default_rng(20261126)`. Optional scenario B (`default_rng(20261125)`) reported separately. Hashes in `comparadores/congelado_20261123.sha256` (check with `sha256sum -c comparadores/congelado_20261123.sha256` from theory_sim; any difference is a declared deviation).

<a id="s114"></a>

## #114 — V15: training interrupted by a machine shutdown and resumed (26 Nov 2026)

The machine was off from 23 Nov 12:45 to 25 Nov 21:10, so training stopped midway and the 24 Nov arena session had no V15. At the cut, α was complete and selected (aprendida seed 1, mano seed 0; parity with the real policies OK, worst 0); M stage A had seeds 0 and 1 done (20 M steps each) and seed 2 at iteration ~130. Resumed on 26 Nov with the same command and protocol (hash unchanged): the orchestrator skipped α and resumed A_mov_2 from its checkpoint (it 125) with no duplicated iterations; the α confirmatory (banks 143/144) was launched in parallel. No change to the pre-registration (#109).

<a id="s115"></a>

## #115 — Comparators: readiness review and infrastructure fixes (26 Nov 2026)

`sha256sum -c comparadores/congelado_20261123.sha256` is OK on all 16 files; the study does not change. **Declared deviation (date):** the session moves from 24 Nov to whenever it is held (#114), with the same block table (`default_rng(20261124)`).

Fixes (no frozen file touched): (1) `despliegue_v14/ot_difusor.py` opened its CSV with 'w', which could have overwritten the 780 MB 19 Nov OptiTrack log; the session now comes from `SWAN_SESION`, the broadcaster appends, and the old file is read-only. (2) On-board logs were not copied to the laptop; new operator helper `comparadores/corrida.py` (block table, OptiTrack start check ≤ 0.10 m and ± 20°, exact command, log download, per-robot summary) and guide `comparadores/DIA_PRUEBAS.md`. Tests 8/8; the commands of all 9 arms pass the on-board argument parser; the synced tree imports in the real image under QEMU. The V14 core takes 7 ms (p50) on the Nano vs. ~2.7 ms on the laptop (≈ 2.6×), so BBPSOR (laptop p95 37 ms) may approach 100 ms and stretch the 10 Hz period; this is measured in its passive run and reported.

<a id="s116"></a>

## #116 — Comparators: mathematical audit of the NH-ORCA / DD-AVOCADO / BB-PSO representation and pre-registration of the P_AHV sensitivity (26 Nov 2026, pre-registration)

Checked against the NH-ORCA paper (Alonso-Mora et al., DARS 2010): optimal control (eqs. 8–9), tracking error (eqs. 10–12, with **T²** in the central term of R_A2, matching `v12.orca_dd.tracking_error`), radii r + E, ORCA reference = current holonomic velocity, c = ½ reciprocal and c = 1 for obstacles: all match. Against the BB-PSO + RVO paper: eqs. 13–14, Δt = 0.1 s, RVO 2v′ − v_i − v_j, VO v′ − v_j, time to collision (physical sign): match; priority P = σ has the same direction as in V14.

**Finding 1: rectangular P_AHV.** NH-ORCA uses a convex polygon inside S_AHV and calls the maximal rectangle "faster but more restrictive"; we use the rectangle for ORCA, AVOCADO and BB-PSO's D8 wrapper. For DD-AVOCADO the rectangle is what its paper uses. With the arms' parameters the rectangle covers 64–68 % of the inscribed convex polygon (`comparadores/pahv_poligono.py`) and limits full-speed heading to 21–26° vs. 36–42°. **Finding 2 (declared):** "ORCAL" uses DD-AVOCADO's values (ε 0.10, T 0.35, τ 2.5 s), not NH-ORCA's (E = 0.01 m, T = 0.35 s, τ = 7 s, e-puck). **Finding 3 (declared):** each structure point enters as a fixed half-plane that excludes the whole VO, more conservative than the paper's c = 1 ORCA line.

**Pre-registered sensitivity** (`comparadores/sensibilidad_pahv.py`): the same 200 episodes of bank 130 980 000 + k, changing only (a) P_AHV = polygon for ORCAL, ORCAR, AVOCADOL, AVOCADOR and BBPSOL, and (b) ORCAL with polygon + c = 1 ORCA lines for obstacles. **Decision rule:** if the polygon raises success of an NH arm (ORCA or BB-PSO) by ≥ 5 points without raising episodes with contact by more than 2 points, propose switching THAT arm to the polygon before the first physical run; otherwise keep the rectangle and declare findings 1–3. AVOCADO keeps its paper's rectangle in any case.

<a id="s117"></a>

## #117 — Comparators: P_AHV sensitivity result and verification of AVOCADO against its public code (26 Nov 2026, result)

`comparadores/resultados/sensibilidad_pahv.json` (patch validated first: the rectangle passed as a polygon reproduces the original episodes exactly). Success / contact / rev per min:

| arm | rectangle (physical) | convex polygon |
|---|---|---|
| ORCAL | 39 / 3 % / 48 | 37.5 / 6.5 % / 48 |
| ORCAR | 36.5 / 2 % / 48 | 36 / 4 % / 46 |
| AVOCADOL | 39.5 / 3.5 % / 49 | 35 / 9 % / 47 |
| AVOCADOR | 44.5 / 3 % / 33 | 38 / 8.5 % / 31 |
| ORCAL + c = 1 obstacle lines | — | 34 / 13.5 % (25 robot, 2 structure) / 48 |
| BBPSOL (D8, D5′) | 51.5 / 16.5 % / 90 | 56 / 18 % / 76 |

**No arm meets the rule.** BBPSOL gains 4.5 points (+1.5 contact), just below the threshold and within the noise of 200 episodes; ORCA and AVOCADO get worse with the polygon. **The rectangle stays for all arms**; findings 1–3 are declared in `comparadores/PROTOCOLO_ADENDA_20261126.md`.

**AVOCADO vs. public code** (`src/Agent.cpp`): `computeAlphas` and the line construction of `computeNewVelocity` were transcribed literally (`comparadores/pruebas/verificar_avocado_cpp.py`) and compared with `ObsCodigo` + `v12.orca_dd.u_vector` on 300 random sequences × 80 steps: max difference 1.5·10⁻¹⁶ in opinion, 0 in attention, 5.6·10⁻¹⁷ in the line point, 7.7·10⁻¹² in u; lines omitted in the same cases. Non-mathematical differences, declared: stationary LIDAR tracks enter with fixed share 1; a neighbour's observer is forgotten after 5 s; neighbour velocities come from the LIDAR tracker; noise σ = 1e-4 (Table I) vs. 5e-4 in the public example.

<a id="s118"></a>

## #118 — Comparators: neighbour perception and pre-registration of the "perfect perception" sensitivity (26 Nov 2026, pre-registration)

The comparators perceive exactly like V14: v13b tracker (`v13b/percepcion.py`), only confirmed tracks (2 detections in 3 scans), "moving" if displaced > 0.10 m from the anchor or sustaining > 0.04 m/s for 1 s, flag held 3 s after the last evidence. ORCA and AVOCADO treat moving as reciprocal; BB-PSO (D5′) puts only moving tracks in its cost. The papers assume exact neighbour state. In one episode (130 980 003) LIDAR tracks match the truth (±0.05 m, ±0.06 m/s), with real failures visible (an arrived robot stays "moving" up to 3 s; one track associated with the wrong body, 0.8 m error).

**Pre-registered** (`comparadores/sensibilidad_percepcion.py`): the same 200 episodes, changing only the track list to an "oracle" (true pose and velocity of other robots; reciprocal = active robot not yet arrived; no phantoms). Arms ORCAL, AVOCADOL, BBPSOL (D5′) and V14 nominal as reference. Descriptive; does not change the physical study. **A perception disadvantage is declared** for a method if its success rises with the oracle ≥ 5 points MORE than V14 nominal's does.

<a id="s119"></a>

## #119 — Comparators: perfect-perception sensitivity, v1 with an implementation defect and corrected v2 (26 Nov 2026, result)

**v1** (`resultados/sensibilidad_percepcion_v1.json`) dropped V14 nominal from 75 % to 42 % success. Before any interpretation, a defect was found: tracks were replaced only in the controller, while V14's shield (`ES.escudo`, `v14r/entorno.py` l. 427) still read LIDAR tracks, and the oracle list was unsorted. **v2** injects the oracle at the source (`Percepcion.salida`), sorted by distance. A second cause: in the oracle, "moving" meant "active reciprocal agent" even when stopped, and V14's shield treats a moving track as possibly approaching, so two robots froze at 0.73 m. This is a difference in the flag's meaning, not a perception error. **v2 plan (declared before running):** each arm × {"activo" = pre-registered definition, "real" = true counterpart of the tracker flag (|v| > 0.04 m/s in the last 3 s), exploratory}; V14's reference uses "real", each comparator its better definition.

**v2 result** (`resultados/sensibilidad_percepcion_v2.json`; success / contact / timeout, %):

| arm | LIDAR | oracle "real" | oracle "activo" |
|---|---|---|---|
| ORCAL | 39 / 3 / 58 | 47 / 0 / 53 | 48.5 / 0 / 51.5 |
| AVOCADOL | 39.5 / 3.5 / 57 | 46.5 / 0 / 53.5 | 48.5 / 0 / 51.5 |
| BBPSOL D5′ | 51.5 / 16.5 / 32 | 49 / 0 / 51 | 50 / 0 / 50 |
| V14 nominal | 75 / 1 / 24 | **64.5** / 0.5 / 35 | 15.5 / 1 / 83.5 |

Δsuccess V14 (real) = −10.5; best Δ ORCAL +9.5, AVOCADOL +9, BBPSOL −1.5; differences +20, +19.5 and +9 points, all ≥ 5. **A perception disadvantage is DECLARED for all three.** The rule fires mainly because V14 drops with the oracle (it is tuned to its own tracker; the cause was not investigated). Perception costs ORCA and AVOCADO ~9 points of success and all their contacts, and BB-PSO all its contacts. Even with exact information no comparator exceeds 50 % success; their dominant failure stays timeout (50–53 %), and V14 with LIDAR (75 %) or oracle (64.5 %) stays above all three. Reported as a declaration with the physical results (addendum, point 5).

<a id="s120"></a>

## #120 — Comparators: final review before test day and re-reading of DD-AVOCADO (27 Nov 2026)

All 16 frozen files OK; V14 manifests (`manifiesto_v14s.json`, `manifiesto_v14r.json`) match; `test_comparadores.py` 8 passed. On-board simulated smoke test (`pruebas/humo_tcp --abordo`): every comparator configuration arrived (0.019–0.040 m; core p95 on the laptop ORCA/AVOCADO ~0.85 ms, BB-PSO ~8.5 ms); V14 α 0.037 m and M 0.043 m. `comparadores.corrida --tabla` reproduces the 4 blocks; `--seco` builds each arm's exact command and refuses to run without the OptiTrack CSV.

**DD-AVOCADO re-read** (MDPI version) matches the code (rectangular P_AHV on an 80×80 grid; radius r_r + r_i + 2ε_max; NH-ORCA control; ε_max 0.1 m, T 0.35 s). Declared differences (addendum, point 6): the text's OCA line uses the preferred velocity, the authors' code the current one (we follow the code, #90); their control runs at 0.05 s vs. our 10 Hz; their neighbours come from motion capture + EKF; no static obstacles; TurtleBot 2. Pending on the day: α/β from the paper's authors (no answer; BBPSOL = 2/3), BB-PSO compute on the Nano, ICP ≥ 95 % in the passive runs, camera and batteries.

<a id="s121"></a>

## #121 — V15 results: learned α passes, hand α and M fail (27 Nov 2026, result)

Evaluated under the pre-registration of [#109](LAB_NOTEBOOK.md#s109), nothing relaxed; both confirmatory runs used the frozen hash of `v15/`.

**Model M fails selection (MET-10) in both variants** and gets no confirmatory run. Validation on bank 142 M, 1000 episodes; thresholds against B1h: contacts ≤ 0.5 %, real success ≥ 0.758, sent hesitation ≤ 1.15/min, and for the hand variant P_ok ≥ 0.445. Learned variant: all 3 seeds exceed sent hesitation (1.29, 1.39, 1.29/min) and seed 1 has 0.8 % contacts. It is the most striking uncertified result: P_ok 0.64/0.59/0.71 (B1h 0.48), mean T 22.5–22.9 s (B1h 29.1 s), about 22 % faster, but with twice B1h's hesitation on the sent ω (B1h 0.65/min). Hand variant: seed 0 exceeds hesitation (1.18/min); seeds 1 and 2 pass the hard filters but have P_ok 0.384/0.407 < 0.445.

**Model α: confirmatory on 143 M and 144 M**, 1440 paired episodes per bank, 97.5 % CI. The learned variant **passes every test on both banks** (H-S, H-P1, RF5, cost, RF6); Holm rejects the H-P1 null on both.

| metric (143 M / 144 M) | α learned |
|---|---|
| P_ok | 0.548 / 0.548 (B1h 0.489 / 0.507; abl 0.390 / 0.409) |
| Δ P_ok vs abl | +0.158 [0.128, 0.187] / +0.139 [0.109, 0.168] |
| Δ P_ok vs B1h | +0.059 [0.028, 0.089] / +0.041 [0.010, 0.073] |
| contacts | 0.28 % [0, 0.63 %], same as B1h |
| T / B1h | 0.968 [0.944, 0.992] / 0.956 [0.928, 0.983] |
| decision hesitation vs B1h | −0.66 / −0.57 per min; sent: +0.07 [0.01, 0.13] on 144 M (limit 0.3) |
| path / straight line | 1.34 / 1.32 (B1h 1.33 / 1.32) |
| excess turning | 359° / 358° (B1h 370° / 368°) |

The hand variant **fails** H-S, H-P2 and RF6 on both banks: contacts 0.56 % (upper bound of the difference to B1h +0.83/+0.63 pp, > 0.5); P_ok 0.452/0.474, difference to B1h −0.036 [−0.068, −0.007] (limit ≥ −0.05); path/straight line 1.40 (B1h + 0.07 > +0.05).

**Reading.** In the same stack, priority learned with σ as input beats the hand rule α(σ) by +0.10 P_ok on both banks, at no safety cost. The hand rule with a learned residual is worse than the nominal controller with the same rule (B1h). The simulated P_ok of 0.55 is below the physical criterion of #109 (P̂_ok ≥ 0.65), so V15's arena test is expected to miss it. Certified policy: `rl/results/v15/alfa/politica_seleccionada_aprendida.npz` (seed 1); manifest `despliegue_v15/manifiesto_v15.json`, parity 0.0. In the comparator protocol (section 8 of `PROTOCOLO_FISICO.md`) V15 enters as V15-α, learned variant, slot drawn with `default_rng(20261126)`. Minor deviation: the α confirmatory ran with 4 processes; it is deterministic.

<a id="s122"></a>

## #122 — Comparator physical day: three robots and entry of V15-α (27 Nov 2026)

**Robots.** The author disabled r2 for the day, a deviation from the 4-robot diagonal swap of [#113](LAB_NOTEBOOK.md#s113). Only r2 is removed: r1, r3 and r4 keep corners, goals and σ (1.0, 0.33, 0.0) from `plan_comparacion_{ida,regreso}.json`, copied to new files `plan_comparacion_{ida,regreso}_3r.json`. Both crossings remain (r1↔r4 head-on, r3 through the centre). These results are reported as a 3-robot scenario, not pooled with 4-robot runs or simulation.

**V15-α** enters as ninth arm `V15alfa` (`despliegue_v15/lanzar_abordo_v15.py --modo alfa --variante aprendida`, same plan, 90 s and map), one run per block. Rule fixed before the draw: `rng = default_rng(20261126)`; for b = 1…4, `pos_b = rng.integers(1, 10)`; V15alfa takes slot pos_b and later runs shift by one. Blocks become 9 runs (36 total); protocol section 9 repetitions move to k ≥ 10. Draw: pos = [1, 9, 2, 1].

<a id="s123"></a>

## #123 — Robot checks and recalibration of OptiTrack heading (27 Nov 2026)

**Clock defect.** After a Jetson reboot (no RTC battery) the micro-ROS agent starts with a late clock and the motor board stamps odometry with it (r1 8 days behind, r4 about 270 s); the controller rejected 646/647 odometry messages and discarded the scans. Restarting the agent (`docker exec rosdev pkill -9 -f micro_ros_agent`; `diff-robot-agent.service` relaunches it) fixes it: r1 passive run ICP 148/148, 0 bad messages.

**OptiTrack.** Positions agree with ICP to 1.5 cm, so the Motive world frame is that of 19 Nov, but body orientations no longer match the 19 Nov `q_ref` (r1 reads tilt 90° and heading 88° where ICP gives −2°); the bodies were probably redefined in Motive. Procedure fixed before computing: per robot, new q_ref = mean raw quaternion in a 20 s stationary passive run (`--solo-observar`); offset = steady ICP heading; written to `despliegue_v14/registros/sesion_20261127/cal_ot.json` and used only for this session. Validation required before use: a second passive run at the "ida" corners must give ICP acceptance without heading search (`rumbo_buscado` 0), |OT − ICP heading| ≤ 5° and |position| ≤ 0.05 m.

| robot | raw heading | ICP heading (= offset) | validation: Δ heading, Δ position |
|---|---|---|---|
| r1 | −175.7° | −2.12° | ~1°, ~0.02 m (ICP 148/148) |
| r3 | 13.0° | 12.39° | <1°, ~0.01 m (ICP 132/132) |
| r4 | −177.1° | 1.93° | pending |

Tilt with the new `q_ref` is 0°; raw↔ICP differences are ≈ 0° or ≈ 180°, with no 90° jumps. **PASS on r1 and r3**; r4's calibration is not used until validated. r3's OT−ICP offset fell from 5 cm to 1 cm between the two runs, so it is centimetre noise, not a fixed pivot. After every robot reboot the micro-ROS agent, `v14a` and the relay must be restarted by hand.

<a id="s124"></a>

## #124 — V15 physical series design (27 Nov 2026, pre-registration)

**Request (author):** test V15 on varied geometries and start positions over the whole arena. Arms: V15-α learned (`--modo alfa --variante aprendida`) and B1h (`--modo nominal --variante mano`), 90 s, map `mapa_arena_20261119b.npz`, calibration of #123. Scenes come from the training generators (`v15.mundo.generar_escena`) via `despliegue_v15/serie_20261127.py`, filtered to points ≥ 0.40 m from the map, starts ≥ 0.70 m apart and goals ≥ 0.60 m apart; arm order alternates by scene. Positioning is automatic (`despliegue_v15/serie_correr.py`: nominal transfer, then `arena_loc.ir_a`); a run starts only with every robot ≤ 0.10 m and ± 20° from its start.

**Analysis.** `analizar_arena_v15.py` per arm, descriptive and paired by scene. P_ok only on conflicts with |Δσ| ≥ 0.5; criterion of #109: P̂_ok ≥ 0.65, lower bound > 0.5, 0 contacts; predicted (#121) not to be met. Runs are invalid only for infrastructure (robot does not arm, OptiTrack > 10 % missing, battery, launch error) and are repeated once.

**Scene series, replaced twice before any valid run.** Series "a" (3 robots, 11 scenes) was dropped when r2 returned. Series "b" (4 robots, `default_rng(202611272)`, T01–T10, σ for N = 4 a permutation of (1, 0.67, 0.33, 0)) was dropped after the author observed that robots "only went straight" during transfers. The series run is **"c"** (`serie_20261127.py c`, `default_rng(202611273)`, `despliegue_v15/planes/serie27c/`): GUI swap, GUI crossing and antipodal circle only; U01–U06 with N = 4 (U06 equal σ), U07–U10 with N = 3 plus a stationary fourth robot. Forced-conflict filter: on straight paths at 0.185 m/s each moving robot passes < 0.35 m from another at the same instant. `arena_loc/ir_a.py` gains `--sin-reversa`, because the relay rejects v < 0.

<a id="s125"></a>

## #125 — First V15 runs and phantom tracks (27 Nov 2026, descriptive)

The author reported robots that "stop, circle unnecessarily, collide or head toward the other robots and stay there". Only one run so far used the policy (v15x_U01); everything else observed was the nominal controller on the same stack. b1hx_U02 is invalid (r4 stuck in a corner 1.1 m from its start).

| U01 (GUI swap, 4 robots) | T per robot | path / straight | contacts | min. footprint | P_ok |
|---|---|---|---|---|---|
| V15 | 21–24 s | 1.12–1.37 | 0 | 0.001 m | 0/3 |
| B1h | 27–38 s | 1.10–1.86 | 0 | 0.000 m (graze) | 3/3 |

On board, the shield was active 11–24 % of the time with V15 and 11–38 % with B1h; robots were stopped 8–29 % and 19–37 %; the C2 reversal lock (`inv_final`) fired 27–128 times per robot.

**Phantom tracks.** U01 had no stationary robot, yet each robot tracked a median of 1–4 stationary tracks (up to 7), and 74–93 % of them were > 0.40 m from every real robot (OptiTrack). They persist where other robots started. 77–80 % come from the tracker (tracks kept alive by the R2 "structure support" rule or T_KEEP 1.5 s), the rest from the unknowns layer. In many shield-active ticks the nearest track was a phantom (r2 24/24 with V15, 59/61 with B1h; r3 25/25 with V15). The phantoms explain the stopping and detours better than the policy does and affect both arms. Perception (`v15/percepcion.py`, `v15/capas.py`) is frozen and feeds the policy's observation, so changing it would break parity 0.0 and the confirmatory result; a fix would be a declared deployment variant with its own test.

**Decision (author):** continue with V15 only (`despliegue_v15/lote_v15.sh`: U02–U10 plus series "c2" W01–W11, `default_rng(202611275)`). `serie_correr.py` now corrects ir_a's bias, whose wall localizer assumes the north wall at y = 1.97 instead of ≈ 1.73.

<a id="s126"></a>

## #126 — V15 forced-crossing series stopped: 5 valid runs (27 Nov 2026, result)

The author stopped the series to free the robots for the comparators; v15x_U06 was cut mid-run and is invalid. Valid runs, all V15-α learned with 4 robots:

| run | scene | P_ok | contacts | min. footprint | T per robot |
|---|---|---|---|---|---|
| U01 | GUI swap | 0/3 | 0 | 0.001 m | 21–24 s |
| U02 | GUI crossing | 2/3 (1 tie) | 0 | 0.001 m | 27–31 s |
| U03 | circle | 2/3 | 0 | 0.001 m | 25–33 s |
| U04 | GUI swap | 1/3 | 0 | 0.000 m (graze r1–r4) | up to 36 s |
| U05 | GUI crossing | 1/2 | 0 | 0.001 m | 23–27 s |

**Aggregate P̂_ok = 0.43, 95 % lower bound 0.17: FAILS the physical criterion of #109** (≥ 0.65, lower bound > 0.5), as predicted in #121. The safety part holds (0 footprint contacts), though every run has grazes of ≤ 1 mm because the shield lets robots pass very close. Every robot arrived in every run (final OptiTrack error 6–12 cm in U01–U03). Mean T 28.3 s; median path/straight line 1.41; median excess turning 472°; median decision hesitation 12.6/min. Sent hesitation reads 0.0/min in all runs, which is suspicious (possibly how `u` is logged after C2) and unchecked. Results in `rl/results/v15/arena_serie27_v15.json`; per-tick priorities in `<ses>/v15x_U0*_prioridades.csv`.

Incidents: r1 rebooted twice; r2 needed a base and agent restart; r4's Motive body flipped 180° after U01 and then latched onto r3's markers, so r4 started U02 and U03 facing backward until the body was redefined and recalibrated (`cal_r4_20261127b`). From U04 on, positioning used the V15 policy with a 25 cm / 35° tolerance.

<a id="s127"></a>

## #127 — Comparators in the arena: short series of pure methods (27 Nov 2026, pre-registration)

**Request (author):** 5 runs of each pure method, AVOCADO first, then BB-PSO, then the last one (read as NH-ORCA). LITERAL configuration (published parameters); V14/V15 and the retuned arms are not run. 4 robots, frozen plans `plan_comparacion_{ida,regreso}.json`, direction alternating within each arm, automatic positioning with `despliegue_v15/serie_correr.py` (unmodified) and the `corrida.py` check (≤ 0.10 m, ± 20°; `--forzar` allowed at ≤ 0.25 m / ± 35° after 3 rounds, logged in `corridas_operador.jsonl`). Tags `ser_<ARM>_<n>`, 90 s. These runs do not use the randomized table of #113/#122. Analysis is descriptive (n = 5 has no power): arrivals, contacts from OptiTrack, time, path/straight line, on-board compute. All runs are reported, collisions included. Caveat from #125: all arms share the on-board perception and its phantom tracks.

**Run log.** In `ser_AVOCADOL_1` r2's controller failed at start (`No module named 'comparadores'`; r2 was disabled when the comparators were synchronized on 23 Nov), so r2 stayed in its corner as a static obstacle; **the author declared the run valid**. r2 was then synchronized (`despliegue_abordo/sincronizar.sh r2`; hash of `controlador_comparador.py` + `metodos/*.py` 5bf0cb43… on r2, r1 and laptop). The author changed the order to a rotation BBPSOL → ORCAL → AVOCADOL. At AVOCADOL_2 the check showed r3 at 84° tilt: body swan03 had been redefined in Motive. r3 was recalibrated with the #123 method; runs before about 20:40 have an invalid OT heading for r3 (and its `--pose-inicial` came from it), with position affected only by the new body's pivot. r1 and r2 read 29–35° tilt although their heading agrees with ir_a. The author ended the day during ORCAL_2 positioning.

**Runs done (5):** AVOCADOL ×2, BBPSOL ×2, ORCAL ×1. Quick summary (`comparadores/resumen_serie.py`, arrive = ≤ 0.15 m):

| run | arrive | min. centre distance |
|---|---|---|
| AVOCADOL_1 (r2 stationary) | r1, r4 (r3 at 0.64 m) | 0.53 m |
| BBPSOL_1 | r1, r2 | 0.54 m |
| ORCAL_1 | none | 0.46 m |
| AVOCADOL_2 | none | 0.46 m |
| BBPSOL_2 | r1, r2 | 0.60 m |

No contacts seen. ORCA and AVOCADO deadlock symmetrically about 2 m from the goal, at v = 0 for 48–70 % of the time and turning in place at |ω| = 1.2. BB-PSO core on the Nano: p50 58–68 ms, p95 78–101 ms, with the loop period rising to 200 ms on part of the ticks.

<a id="s128"></a>

## #128 — Comparison of the 27 Nov short series and fairness audit (29 Nov 2026, pre-registration and result)

**Task.** Compare the 5 `ser_*` runs, audit that each method was implemented and run fairly, and write `comparadores/REPORTE_FISICO_20261127.md`. Known beforehand: the #127 summary and the comparator code (literal P_AHV = [−0.0025, 0.185] × [±0.071] m/s, ω_trk 1.2 rad/s, ORCA/AVOCADO pair radius 2·0.2301 + 2·0.10 = 0.66 m); nothing had been computed on the logs. Script `comparadores/analisis_serie_20261127.py` (no frozen file touched).

**Metrics** (descriptive, n = 5): arrival ≤ 0.15 m (OptiTrack), plus protocol arrival (≤ 0.25 m in the last frame) and on-board LLEGO; arrival time from own first movement (> 0.05 m), with robot↔laptop clocks aligned by minimizing the median ICP–OptiTrack distance (grid ±30 s, step 0.02 s); minimum centre and footprint distance (contact ≤ −0.03 m, doubtful |·| ≤ 0.03 m); path/straight line; fraction stopped (|v sent| < 0.02 m/s) and turning in place (|ω sent| ≥ 0.2); on-board compute p50/p95 and real loop period.

**Audit criteria (fixed before computing).**
- **J1:** `hashes_comparadores` logged on board equal `congelado_20261123.sha256` for the 7 shipped files.
- **J2:** launch commands differ only in method, seed, σ, goal, initial pose, robot, port and tag; all with `--config literal --v_max 0.20 --sin-bloqueos --desconocidos --duracion 90`, same map and plan.
- **J3:** logged parameters match the papers (DD-AVOCADO: ε 0.1 m, T 0.35 s, 80×80 grid, radius r_r + r_i + 2ε_max; BB-PSO: α 2, β 3, T_h 1.5, d_safe 2.1, N 40, |RV| 50, ip 0.85), allowing deviations declared in #116–#120.
- **J4:** quantify non-method disadvantages (100 ms period vs 50 ms in the DD-AVOCADO paper; BB-PSO's 200 ms cycles; phantoms; stationary r2; r3's heading; r1/r2 tilt).
- **J5:** replay ORCA/AVOCADO offline tick by tick from the logs. Fidelity required: same NH region (B = turn in place vs A1/A2) as the log in ≥ 90 % of ticks. Counterfactual: remove only phantom tracks (> 0.40 m from every real robot); a turning tick is attributable to phantoms if it leaves region B.
- **Verdict:** "faithful and fair" (J1–J3 pass, no J5 defect), "faithful with declared disadvantages" (a J4 item weighs more on that method), or "not fair" (J1–J3 fail or J5 defect).

**Result** (`comparadores/resultados/fisico_20261127/metricas.json`):

| method | arrivals ≤ 0.15 m | min. footprint |
|---|---|---|
| BBPSOL | 4/8 (r1, r2 in both; 72–80 s, r2 in _1 43 s) | 0.21–0.32 m |
| AVOCADOL | 2/7 (r1, r4 in AVOCADOL_1; 51 and 61 s) | 0.18–0.20 m |
| ORCAL | 0/4 | 0.18 m |

Counts are the same at ≤ 0.25 m. 0 contacts robot-robot and with structure; centre distances 0.46–0.60 m. **J1, J2, J3 PASS** (19 logs match the hash file; 20 commands identical apart from the allowed fields; no `--forzar`).

**J5: the deadlock is faithful to the methods.** The replay (`comparadores/reproduccion_atasco_20261127.py`) matches the on-board NH region in 99.1–100 % of ticks. **Removing phantom tracks eliminates 0 % of turning ticks.** The real neighbour sits at a median 0.66 m, exactly r_r + r_i + 2ε_max; in 34–54 % of turning ticks it is inside that radius, ORCA's collision branch applies, and LP3 with forward-only P_AHV and eq. 8 of NH-ORCA gives turning in place at ω_max. An exploratory simulation of the same scene (`comparadores/sim_diagonal4_20261127.py`, 20 seeds, bank 130 991 000) with perfect perception gives 34–38 % arrivals and 68–72 % of time turning in place. No implementation or adapter defect.

**J4 disadvantages weigh on BB-PSO:** (1) the relay published zero for an expired command 14–32 % of the time on r1–r3 (ORCA/AVOCADO ≤ 2 %), because 60–110 ms of compute push the cycle to 200 ms and the command, stamped at tick start, arrives > 0.25 s old; (2) r4 does not execute the "corner" command (0.09, ±1.05) that BB-PSO sends in 53–80 % of its ticks and stays still 53–63 % of those times (r1, r3 ≤ 1 %), consistent with [#106](LAB_NOTEBOOK.md#s106); (3) r2 armed 24 s late in BBPSOL_1, which favoured it. Phantoms, r3's heading and the r1/r2 tilts have no measurable effect. Analysis defect found: `v15/huella.distancia` returns the lower bound d_centres − 2·RADIO_MAX beyond 0.469 m, so `analisis_fisico.py` flags pairs about 0.18 m apart as doubtful; the new script uses the exact distance.

**Verdict.** ORCAL and AVOCADOL: faithful implementation and fair run. BBPSOL: faithful implementation, but its 2 runs are a lower bound because of the relay and r4, both to be resolved before its remaining runs. Proposals, for a decision (author): STALE 0.35 s for all arms or stamp `t_env` at the end of computation; inspect r4; a precompilation passive run after each synchronization; exact footprint distance. Missing: AVOCADOL ×3, BBPSOL ×3, ORCAL ×4.

<a id="s129"></a>

## #129 — Deployment package 2 ("common frame"): same framework, input and layers for V15 and the comparators; neutral layers (8 Dec 2026, pre-registration)

**Request (author).** For a fair paper comparison, build a second deployment package in which input framework and everything else are identical and only the trained policy is replaced by BB-PSO, AVOCADO or NH-ORCA; design a neutral shield and a neutral C5; only a few more physical runs will follow.

**Motivation.** The physical comparison of [#127](LAB_NOTEBOOK.md#s127)/[#128](LAB_NOTEBOOK.md#s128) does not isolate the method: the comparators ran pure on the V14 stack (v13b perception, no layers), while V15 ran on its own stack (v15 perception, E13 shield, C1–C3, C5, unknowns) in other scenes.

### Design (new package `theory_sim/despliegue_marco/`; does not touch v15/, despliegue_v15/, the frozen comparadores/, rl/ or the root)

- **Single slot.** The V15 loop is `v15 perception → believed pose (map+ICP) → unknowns → arrival → PLANNER (self.n13) [+ policy] → layers → watchdogs → relay`; package 2 changes only the planner object (and, in the neutral frame, the layers). Planner arms: `V15a` (N13 + V15-α policy, selected in [#121](LAB_NOTEBOOK.md#s121)); `B1` (N13, no policy or rule; isolates the RL contribution); `B1h` (N13 with the α(σ) rule, reference from [#109](LAB_NOTEBOOK.md#s109)); `ORCA`, `AVOCADO`, `BBPSO` through `comparadores.adaptador.AdaptadorComparador` with the literal frozen configuration (`comparadores/configs.py`).
- **Two frames:** `M15` = V15 layers as they are (`v15.capas.Capas`); `MN` = **neutral frame** (`despliegue_marco/capas_neutras.py`). Neutrality criteria fixed before evaluation: N1 inputs are perception, measured twist, proposed command and (for C5) relative goal only, never σ, α or planner state; N2 minimal intervention; N3 parameters only from the original specification or measurements, none chosen by any arm's performance (excludes R_ROBOT 0.18, C0 0.025 and EPS_ESTATICA 0.025, chosen for V14's success); N4 no motion the planner did not propose, except the neutral C5 manoeuvre.
- MN keeps the plant/infrastructure layers of M15 (slew limit PEND_V 1.5, PEND_W 3.0; Q motor dead zone; unknowns; arrival + C3 "goal occupied"; stop on arrival) and removes C1 (raises v to 0.05) and C2 (cancels ω reversals, tuned to N13).
- **Neutral shield EN:** the E13 geometric predicate (T_P 0.35, T_B 0.55, unchanged numba kernels of `v15.escudo`) with N3 margins: robot–robot R_B + R_B = 0.4602 (E13: 2·R_ROBOT = 0.36), C0 = 0.05 (E13 0.025), moving ε 0.15·s, confirmed-static ε 0 (E13 0.025·s).
- **Neutral C5:** fires only on lack of progress (not arrived and, over 5 s, ∫|v_med|dt < 0.10 m and believed goal distance reduced < 0.10 m). Fixed manoeuvre: rotate at ±0.8 rad/s toward the freest of 36 sectors within ±90° of the goal (until < 15° or 3 s); advance at 0.10 m/s for 2 s through EN; 3 s cooldown.
- **Relay:** the command is time-stamped (`t_env`) at the end of the tick computation for all arms ([#128](LAB_NOTEBOOK.md#s128) proposal b).
- **Declared disadvantage of V15-α in MN:** its policy was trained with M15 layers in the loop.

### Gates and study design

- Gates before any result: G1 parity with `ControladorV15` bit for bit and with `v15.evaluar` metrics; G2 EN neutrality (admissible ⇒ unchanged, exact mirror symmetry); G3 neutral C5 behaviour; G4 on-board smoke and frozen hashes (`comparadores/congelado_20261123.sha256`); G5 independent audit.
- Seed banks: **147 M** development; **148 M** study; 149 M reserve. Cells as in [#109](LAB_NOTEBOOK.md#s109): heterogeneous σ, extremes {1,1,0,0}, equal, GUI Swap ×4 with extremes. Episodes paired across 12 arms (6 planners × 2 frames).
- **Primary:** V15a − {ORCA, AVOCADO, BBPSO} in M15 and MN on success and contacts. "V15a beats X in frame F" ⇔ lower bound of Δsuccess > 0 and upper bound of Δcontacts ≤ +0.5 pp (97.5 % CI, paired bootstrap, 4000 replicates, Holm over 6).
- Secondary: RL contribution V15a − B1; frame sensitivity; B1h reference. With 2–4 physical runs the physical test is a demonstration only.

### Amendments before the study (two audits of design and code, both APPROVED-CONDITIONAL)

- Neutral C5 does not fire with a moving track within 2.0 m (yielding is not a deadlock); C5 thresholds (5 s, 0.10 m, 0.10 m, 2.0 m, 0.8 rad/s, 15°, 3 s, 0.10 m/s, 2 s, 3 s) fixed a priori; the manoeuvre rotation is checked with the EN predicate.
- C1 and C2 travel with the N13 arms (V15a, B1, B1h) in MN as part of their planner wrapper; comparators do not get them in MN. V15's own C5 is replaced by neutral C5 for everyone.
- EN uses exactly E13's candidates and order (proposed, v·{0.75, 0.5, 0.25}, (0, ω), (0, 0); first admissible), so it only brakes and differs from E13 only in margins (test: EN with E13 margins = E13 bit for bit). N2 "minimal deviation" withdrawn.
- G1 extended to all arms (0.0 exactly). Zero command if data age at send time exceeds T_P + DC = 0.45 s, measured also from acquisition; logged in `marco_tick`. Manifest `despliegue_marco/manifiesto_marco.json`; `abordo_marco.sh precalentar`; M0 on board only with `--permitir-m0-sin-escudo`.
- Statistics: one-sided p-values by cell-stratified paired bootstrap, Holm at α = 0.025 within each measure over 6; success and contacts by intersection–union; contacts by paired Newcombe (hybrid score); primary success `exito_real` (true arrival ≤ 0.25 m); time as restricted mean at T_max.
- Secondary arms: M0 "pure" frame (no slew limit, Q, shield or C1–C5) for ORCA, AVOCADO, BBPSO and B1; "retuned" (_R) comparators in M15 and MN.
- **ε_static calibration** (blind direct-pursuit planner, full MN, 200 episodes of 147.1 M; rule: smallest ε in {0, 0.025, 0.05, 0.10, 0.15} with 0 robot–robot contacts): 0 contacts for every ε (success 0.355 / 0.310 / 0.305 / 0.275 / 0.200) ⇒ **ε_static = 0**; the calibration did not discriminate (`despliegue_marco/resultados/calibracion_eps.json`). A directed test (two robots 0.55–0.65 m apart starting together, head-on and 90°, 20 seeds each) gave 2/40 contacts for every ε, both head-on, while rotating in place after a ~0.4 s start-up blindness; M15 gives the same contacts, so it is a shared property of perception and shields (both model the own body as a disc), not of ε or MN.
- **n fixed before touching 148 M** (147 M pilot: ~4.2 s wall clock per episode for the 12 primary arms with 16 processes; 0 contacts): with 0 vs 0 contacts the Newcombe upper bound is ≈ 0.35 pp at n = 2000. **Primary n = 2000 per arm** (600/600/400/400); **secondary n = 600** (180/180/120/120), paired. Code frozen in `despliegue_marco/resultados/hashes_estudio_148.sha256`.
- Declared limitations (before 148 M): neither shield protects against in-place rotation inside the margin; configurations starting < ~0.6 m apart are outside the guarantee; ε_static = 0 follows from the rule, not from a safety proof; each MN contact is replayed and classified by mechanism, and a contact during the C5n rotation is charged to MN.

### Results, study 148 M (0 errors; code hashes intact; report `despliegue_marco/REPORTE_MARCO_148.md`)

| Frame | V15a − ORCA | V15a − AVOCADO | V15a − BBPSO | Δcontacts (Newcombe) | Verdict |
|---|---|---|---|---|---|
| MN | +0.352 [0.327, 0.379] | +0.352 [0.326, 0.380] | +0.206 [0.180, 0.232] | +0.05 pp [−0.30, +0.44] | **beats all three** |
| M15 | +0.541 | +0.543 | +0.549 | +0.20/+0.25 pp, upper 0.72–0.76 pp > 0.5 | **not demonstrated** (by the rule) |

- M15: Holm rejects on success for all three; the contact margin achieved is ≈ 0.8 pp. V15a|M15 has 5/2000 episodes with contact (4 structure, 1 robot from a planner rotation); comparators 0–1, with timeouts in 62–67 % of episodes.
- Secondary: RL contribution V15a − B1 = −0.002 [−0.021, +0.016] (M15) and +0.000 [−0.021, +0.021] (MN); T −1.1 / −0.8 s; P_ok 0.43 → 0.56. B1h − B1 ≈ 0. Frame sensitivity: N13 +5 pp in M15; comparators +14 to +29 pp in MN. MN − M0: B1 +0.01 and −18.7 pp contacts; ORCA/AVOCADO/BBPSO −4 to −6 pp success, BBPSO −19.3 pp contacts. 0 robot–robot contacts in MN.
- **Reading:** with everything equal except the planner, V15a beats the three comparators; the advantage comes from the N13 planner, not the RL policy (equal success; better time and P_ok).
- **Results audit (APPROVED after conditions).** The structure contact in `v15/entorno.py` (`_contactos`) uses the R_B disc, not the footprint. Two sensitivity analyses declared before running: (a) robot–robot contacts only: Newcombe upper bounds in M15 0.44 / 0.44 / 0.39 pp ≤ 0.5; (b) replay of all 18 structure-contact episodes of the primary N13 arms: disc penetration 0–12 mm, real footprint outside (minimum 5.6 mm): 0 real touches. The M15 verdict stays "not demonstrated"; it is due to the conservative structure-contact definition. ΔP_ok V15a − B1 = +0.131 [+0.104, +0.158] (M15), +0.130 [+0.104, +0.156] (MN). MN is neutral by design, not by observation; comparator gains in MN are not attributed to C5n alone (MN also removes C1/C2). Scripts in `despliegue_marco/post148/`.

### Methodology review

`despliegue_marco/REVISION_METODOLOGIA_148.md`: the pre-registered result holds for these configurations, but the comparison is not yet fair in the paper sense. N13 is NH-ORCA adapted to the platform (T_NH 1.4, R_ROBOT 0.18) and the comparators are not (T 0.35, pair radius 0.66 m). In `comparadores/resultados/ajuste.json` (130.97 M) the selected ORCA had success 0.312 / 0 % contact against a best of 0.562 / 12.5 %, and AVOCADO 0.362 / 3.75 % against 0.537 / 8.7 %: the higher-success settings were discarded by the 1000·contact penalty without a shield. The claim "retuning does not close the gap" is withdrawn. Proposals, each needing its own pre-registration: B1 comparators with N13's platform constants in MN; B2 retuning in MN with the primary criterion and equal budget; B3 C1/C2 and C5n ablations; B4 breakdown by N; B5 prediction of the exact physical scene; B6 AVOCADO α with reciprocal neighbours only. Physical runs not ready until r4, G4, a frozen hashed analysis script, B5 and an ABBA draw are pre-registered.

<a id="s130"></a>

## #130 — Comparators adapted to the platform in the neutral frame (review items B1/B2) (8 Dec 2026, pre-registration)

**Request (author):** run B1/B2 before the package 2 physical runs.

**Question.** In 148 M, V15a|MN beat ORCA/AVOCADO/BB-PSO by +35/+35/+21 pp, but N13 carries platform constants chosen for the SWAN (T_NH 1.4 s; pair radius against moving tracks 0.46 m) and the comparators do not (T 0.35 s; pair radius 2·R_B + 2·ε_max = 0.66 m); their _R retuning was done in another simulator, without a shield, with another criterion. How much of the gap survives when the comparators get (B-P) N13's platform constants and (B-A) their own tuning in the same frame with the primary criterion?

### Design (all arms in MN, `CapasNeutras(envoltura_n13=False)`, v15 environment unmodified; new code in `despliegue_marco/post148/`)

- **B-P, arms `X_P` (platform):** literal method parameters; platform constants from N13: T (T_nh in BB-PSO) = 1.4, r = R_ROBOT = 0.18, ε_max = 0.05 ⇒ pair radius 0.46 m. No search.
- **B-A, arms `X_A` (tuned in MN):** equal budget for the three methods on 147 M:
  - 120 fixed paired tuning episodes, cells in proportion 36/36/24/24;
  - criterion Q = real success − 10·max(0, c − 0.005), c = fraction of episodes with contact;
  - 36 evaluations per method: 3 seed points + 5 Latin hypercube + 28 Bayesian optimisation (GP Matérn 5/2 + EI, copied from `comparadores/ajuste.py`); seed points: literal, X_P, and the highest-success configuration of `comparadores/resultados/ajuste.json` (ORCA/AVOCADO) or _R (BB-PSO);
  - spaces: ORCA T ∈ [0.35, 2.0], ε_max ∈ [0.03, 0.12], r ∈ [0.15, 0.2301], τ ∈ [1, 6], τ_obst ∈ [0.5, 6]; AVOCADO the same + a ∈ [0.3, 3], κ ∈ [1, 20], ε ∈ [0.5, 6], δ ∈ [0.1, 0.9]; BB-PSO T_nh ∈ [0.35, 2.0], ε_max ∈ [0.03, 0.12], r ∈ [0.15, 0.2301], d_safe ∈ [0.5, 2.1], α ∈ [1, 3], β ∈ [3, 9], T_h ∈ [1.5, 3].
- **Gate G-130:** the new path with literal configuration and r = 0.2301 must reproduce `ORCA|MN` and `BBPSO|MN` of `sim_148_primarios.json` exactly.
- **Single confirmatory evaluation on 149 M** (reserve, never used): cells and n as 148 M (2000 per arm), paired episodes.
  - **Primary (3):** V15a|MN − X_A|MN for X ∈ {ORCA, AVOCADO, BBPSO}; "beats" = lower bound of the 97.5 % CI of Δ real success > 0 (stratified paired bootstrap, 4000 replicates, Holm at α = 0.025 over 3) and upper bound of Δcontacts ≤ +0.5 pp (paired Newcombe, Bonferroni α/3).
  - **Reading ladder** on the point estimate Δ_A: ≥ +15 pp ⇒ "N13's own advantage holds against the tuned comparator" (A); +5 to +15 ⇒ "partial advantage: part of the 148 M gap was platform adaptation" (B); < +5 pp ⇒ (C) "the 148 M gap was mainly due to the comparators' configuration in this frame".
  - Declared: N13/V15a are not retuned in MN; B-A (36×120 episodes) is a lower bound on a well-tuned comparator, not its optimum.

### Amendment 1 (design audit, APPROVED-CONDITIONAL; all before 149 M)

- N13's ORCA radius with the v15 profile is Rc(α) = 0.37 + 0.165·α (α = 0.75 − 0.5σ): 0.41–0.49 m, 0.4525 at σ = 0.5.
- X_P is a partial translation; new secondary arm **X_PH** (ORCA, AVOCADO) = X_P + N13 horizons at σ = 0.5 (τ = 4.7, τ_obst = 0.75).
- C1/C2 are platform adaptation travelling with N13; new secondary arms **B1s|MN** (N13 without RL and without the C1/C2 wrapper) and **X_Ae|MN** (X_A with the wrapper).
- Primary decision: Holm (α = 0.025, m = 3) on one-sided p = (#{Δ* ≤ 0} + 1)/(B + 1), B = 4000; the two-sided CI is descriptive. Secondary f_X = (X_A − X)/(V15a − X); a CI crossing a ladder threshold is reported as "between steps".
- Two-stage selection: the top-3 by Q per method re-evaluated on 500 new 147 M episodes; X_A = maximum Q in stage 2 (can only favour the comparators). Evaluations with errors are not eligible. Gate G-130b: exact reproduction of evals[0] and evals[1] before 149 M.
- Declared: in AVOCADO (9 dimensions, 36 evaluations) the search is nearly random; an optimum within 2 % of a bound is reported as a lower bound and the space is not widened; with 120 episodes one contact costs 3.3 pp of Q.
- 149 M arms (all MN, 2000 episodes): V15a, B1, B1s, the literal comparators, X_P (3), X_PH (2), X_A (3), X_Ae (3): 17 arms.

### Execution and freeze

G-130 passed (ORCA|MN 8/8, BBPSO|MN 4/4 identical to 148 M). One restart of the tuning after a `KeyError` in initialisation, before any evaluation was stored. Tuning on 147 M: 36 evaluations per method, 0 errors. Stage 1 best Q: ORCA 0.767, AVOCADO 0.725, BB-PSO 0.725 (0 contacts). Stage 2:

| Method | Candidates → Q2 | Selected | Configuration |
|---|---|---|---|
| ORCA | i22 / i8 / i33 → 0.692 / 0.660 / 0.652 | i22 | T 1.351, ε_max 0.107, r 0.177, τ 5.25, τ_obst 1.87 |
| AVOCADO | i24 / i32 / i34 → 0.656 / 0.666 / 0.670 | i34 | T 1.764, ε_max 0.112, r 0.220, τ 3.31, τ_obst 3.58, a 1.13, κ 8.19, ε 4.60, δ 0.527 |
| BB-PSO | i21 / i30 / i12 → 0.704 / 0.724 / 0.692 | i30 | T_nh 0.670, ε_max 0.099, r 0.171, d_safe 0.802, α 2.61, β 6.26, T_h 2.24 |

None at a bound. Development reading only: on 147 M literal configurations gave 0.28 / 0.29 / 0.51 and X_P 0.17 / 0.18 / 0.20 (the partial platform translation makes them worse; full tuning raises them substantially). G-130b passed. Frozen hashes (relative to `despliegue_marco/`):

```
1af01cd9ff376320bb8afa1a9928f6d52ad76ae78580d6eeaaa2ceb94aaf0ccb  resultados/b12_ajuste_147.json
f59a9da5c08d69832163c888af632f0fd9fe457969dc2b266aa92b465dff2b22  resultados/b12_etapa2_147.json
b1262c12407aae145fd252ea73d45d6235b0ede2d10114a435788ea4d1ba37f5  post148/b12.py
04dc7f3f2bb5a552b36af54de1d6d4573e1f36cd15ae77b57919ef0ccd7aa0a6  post148/b12_enm.py
6d0b809410c621245b7281af1ae9ee105d6681347ac14b72375aca2f9766845f  post148/analizar_b12.py
```

### Results, 149 M (17 arms × 2000 episodes, 0 errors; JSON hashes match the freeze)

Output: `resultados/sim_149_b12.analisis.out` / `.analisis.json`.

- real success: V15a 0.747, B1 0.751, B1s 0.757; literal ORCA 0.368, AVOCADO 0.367, BBPSO 0.537 (replicates 148 M); X_P 0.219 / 0.226 / 0.242; X_PH 0.272 / 0.269; **X_A 0.688 / 0.671 / 0.695**; X_Ae 0.655 / 0.623 / 0.545. Contacts ≤ 0.05 % everywhere except X_P (0.3 / 0.3 / 1.3 %).

| Primary | Δ real success [97.5 % CI] | p_Holm | Δcontacts [CI] | Verdict | Ladder |
|---|---|---|---|---|---|
| V15a − ORCA_A | +0.059 [+0.035, +0.085] | 0.0007 | +0.05 pp [−0.24, +0.38] | BEATS | between steps (B by point) |
| V15a − AVOCADO_A | +0.076 [+0.051, +0.102] | 0.0007 | +0.05 pp [−0.24, +0.38] | BEATS | B |
| V15a − BBPSO_A | +0.052 [+0.027, +0.076] | 0.0007 | 0.00 pp [−0.33, +0.33] | BEATS | between steps (B by point) |

- f_X: ORCA 0.84 [0.79, 0.90], AVOCADO 0.80 [0.74, 0.86], BBPSO 0.75 [0.65, 0.86]: tuning closes 75–84 % of the 148 M gap.
- Secondary: B1s − X_A +7.0 / +8.6 / +6.2 pp (lower bounds > 0); V15a − B1 −0.4 [−2.5, +1.6]; B1 − B1s −0.5 [−2.5, +1.5]; X_Ae − X_A −3.2 / −4.9 / −14.9 pp; X_P − X −14.9 / −14.1 / −29.5 pp; V15a − X_PH +47.5 / +47.8 pp.
- By N (V15a − X_A, means): ORCA N2 +0.8, N3 −1.6, N4 +10.2, GUI×4 +20.3; AVOCADO +3.4 / +3.6 / +6.6 / +21.0; BBPSO +2.3 / +1.4 / +9.4 / +11.0 pp. The pre-registered CI by N and cell was missing from the script and was added in `post148/porN_ic.py` (descriptive).

### Results audit (APPROVED-CONDITIONAL, nothing blocking)

All numbers recomputed from JSON and confirmed. Changes applied in `REPORTE_B12_149.md`: the conclusion is stated with the pre-registered step B, not with the wording of step C; "with 2–3 robots no difference" becomes "small difference, no multiplicity correction"; "the wrapper is not portable" is restricted to "added without retuning"; a local-advantage limitation is added (N13 and the GUI ×4 cell were calibrated in this simulator). Errata: the restricted ΔT values first reported were B1 − X_A; V15a − X_A is −12.0 [−13.0, −11.0], −13.8 [−14.7, −12.8] and −9.1 [−9.7, −8.4] s. `porN_ic.py` was written after seeing the means by N and is not pre-registered. Auditor's descriptive calculations: Δ in the mix cells +2.4 [−0.1, +4.9], +4.3 [+1.6, +6.9], +3.8 [+1.1, +6.4] pp; P_ok V15a − B1 +10.8 pp [+8.2, +13.4].

**Correction (9 Dec 2026).** The report stated that the physical scene has 2 robots. It is the diagonal swap ×4 (`DIA_MARCO.md`), so the simulation reference is the GUI ×4 cell: V15a − X_A +20.3 / +21.0 / +11.0 pp. Corrected in `REPORTE_B12_149.md`; the audit had not caught it. No study number changes.

### Physical preparation 1/3 (9 Dec 2026)

On-board path for the X_A arms in `despliegue_marco/post148/` (entry `abordo_b12.py`, launcher `corrida_b12.py`, guide `GUIA_FISICO_B12.md`), without touching frozen files. Gate `paridad_b12` OK (on-board core ↔ simulation |Δu| = 0 on 6 episodes; 24 stored 149 M episodes reproduced exactly); TCP smoke OK. Remaining: B5, the physical pre-registration, r4 and G4.

<a id="s131"></a>

## #131 — Package 2 physical runs with the tuned comparator: B5 prediction of the exact scene and physical pre-registration (9 Dec 2026, pre-registration)

Basis: the methodology review (R12, `REVISION_METODOLOGIA_148.md`), [#130](LAB_NOTEBOOK.md#s130) (the fair comparator is X_A) and the on-board X_A path.

### Part 1 — B5: simulation prediction of the exact scene (fixed before running)

- **Scene** from `DIA_MARCO.md` (section 4): diagonal swap ×4, plans `comparadores/plan_comparacion_{ida,regreso}.json`, σ per robot 1 / 0.67 / 0.33 / 0, v_max 0.20, T_max 90 s; v15 environment, MN frame, X_A installed by `post148/abordo_b12.instalar()`.
- **Arena** from `arena_loc/mapa_arena_20261119b.npz`: x ∈ [−2.02, 2.07], y ∈ [−2.04, 2.13]; four diagonal corner boards fitted by SVD: (−1.95, −0.93)–(−1.00, −2.03); (1.02, −2.04)–(2.01, −1.00); (1.19, 1.93)–(2.01, 1.00); (−2.07, 1.15)–(−1.01, 1.91).
- **Starts:** corners (±1.1, ±1.1), uniform position perturbation within a 0.10 m disc and heading toward the centre + U(−20°, +20°) (widens the bands).
- **Arms:** V15a|MN and BBPSO_A|MN, ORCA_A|MN optional; n = 300 episodes per arm and direction, paired seeds.
- **Measures:** M1 robots (0–4) within 0.25 m of the true goal at the end; M2 median over robots of the fraction of own ticks before declared arrival with sent |v| < 0.02 and |ω| ≥ 0.2; M3 contact and minimum centre distance; M4 arrival times.
- **95 % bands:** M2 percentiles 2.5–97.5; M1 the shortest run of consecutive values with probability ≥ 0.95.
- **Fixed reading:** if the M2 bands of V15a and BBPSO_A do not overlap in either direction, the physical test can show the mechanism difference; if they overlap, it cannot. M1 only qualifies runs.
- Declared limitations: phantoms, delays and the physical plant are not modelled beyond the v15 environment; B5 is not rerun after physical runs.

### Part 2 — Physical pre-registration

- **Arms and path:** V15a|MN and BBPSO_A|MN, both through `post148/corrida_b12`, frozen plan, 90 s, `GUIA_FISICO_B12.md`.
- **ABBA order**, opener drawn with `numpy.random.default_rng(20261209).choice(['V15a|MN', 'BBPSO_A|MN'])` ⇒ A = V15a|MN: (1) V15a outbound, (2) BBPSO_A outbound, (3) BBPSO_A return, (4) V15a return. If only 2 fit, runs 1 and 2. ORCA_A only after the four, descriptive.
- **Metrics** by `post148/analizar_fisico_b12.py` (reuses `comparadores/analisis_serie_20261127.analizar` unmodified): M1–M4 as in B5 but measured by OptiTrack and `enviado` (contact: footprint ≤ −0.03 m, |h| ≤ 0.03 doubtful; arrival OT ≤ 0.15 m), M5 from `marco_fin` (`cero_por_edad`, `ciclos_lentos`, dt p95).
- **Run grading:** "consistent" if M1 and M2 fall inside the B5 bands of that arm and direction; "discrepant" otherwise.
- **Validity:** the 4 robots arm within 2 s of each other; no "NO ARRANCA" in any `.out`; `cero_por_edad` ≤ 2 % per robot; start poses pass the start check (≤ 0.10 m, ±20°) recomputed from the `arranque` event, `--forzar` not allowed. An invalid run is repeated at most once; an operator safety STOP counts as a valid failed run; no run is repeated to replace a failure.
- **Preconditions:** r4 turn test (command (0.09, ±1.05) for 3 s each way; pass if odometry mean |ω| ≥ 0.7 rad/s over the last 2 s); G4 `ciclos_lentos`/`ticks_enviados` < 5 % in the BBPSO_A `--precalentar` pass; hashes recorded.
- **Claims allowed:** demonstration only. Method comparison comes from [#130](LAB_NOTEBOOK.md#s130). 0 contacts in 4 runs leaves a 95 % upper bound of ≈ 53 % per run.

### Amendment 1 and B5 result

The v15 environment only accepts seeds in 140–149 M, so bank 150 M is replaced by unused sub-ranges of 149 M: outbound 149 500 000 + k, return 149 600 000 + k. Output `resultados/b5_escena_149.json` (300 episodes per arm and direction, 0 errors):

| Arm, direction | M1 band (prob); pmf 0–4 | M2 band [median] | True success | Median T |
|---|---|---|---|---|
| V15a out | [3, 4] (0.957); .000/.003/.040/.243/.713 | [0.028, 0.149] [0.072] | 0.71 | 39.0 s |
| V15a return | [3, 4] (0.953); .000/.007/.040/.207/.747 | [0.027, 0.154] [0.071] | 0.75 | 39.1 s |
| BBPSO_A out | [2, 4] (0.990); .007/.003/.043/.300/.647 | [0.059, 0.255] [0.149] | 0.62 | 48.8 s |
| BBPSO_A return | [2, 4] (0.987); .000/.013/.050/.257/.680 | [0.074, 0.263] [0.145] | 0.69 | 49.6 s |
| ORCA_A out | [0, 4] (1.000); .130/.010/.057/.250/.553 | [0.059, 0.304] [0.155] | 0.55 | 56.4 s |
| ORCA_A return | [0, 4] (1.000); .147/.027/.053/.233/.540 | [0.059, 0.294] [0.159] | 0.53 | 55.7 s |

0 contacts in all arms; median minimum centre distance 0.48–0.52 m. **Fixed reading: the M2 bands of V15a and BBPSO_A overlap in both directions, so the physical test cannot show the mechanism difference run by run.** It can only show that both arms run on board in the same frame and whether each run is consistent with its own prediction. The M2 medians differ (0.07 vs 0.15), but that is not a pre-registered criterion. The analysis script was tested on two 27 Nov runs (output in `resultados/fisico_b12/sesion_20261127/`, not part of the study).

### Amendment 2 (pre-registration audit, APPROVED-CONDITIONAL, 1 blocking; before any physical run)

1. Blocking, fixed: G4 could not pass (nothing is sent with `--solo-observar`); now G4 = `ciclos_lentos` / `tick` records in the `--precalentar` pass < 5 %.
2. r4 test scripted in `post148/prueba_r4.py` (wraps `despliegue_v14/prueba_frenado.py --tipo giro`); decisive on robot 4 only.
3. Under B5 each run is consistent with probability 0.91–0.94; at least one discrepancy in 4 runs has probability ≈ 0.26 even if the simulation is exact.
4. M1 by tail rule: discrepant if P_B5(M1 ≤ m_obs) < 0.025; P(M1 ≤ 2) = 0.043 / 0.047 / 0.053 / 0.063, so M1 = 2 is consistent and M1 ≤ 1 discrepant for all.
5. Pre-registered descriptive: whether M2(V15a) < M2(BBPSO_A) in each direction; under B5 P = 0.83 for both, vs 0.25 with no difference. Not a test.
6. Equality between arms: battery minimum, operator STOP only for imminent contact (< 5 cm by eye) or leaving the arena, same operator, robots and corners; if the corner boards moved, B5 does not apply.
7. Safety bound: 0 contacts in 4 runs ⇒ 95 % upper bound 53 % per run; with 2 runs, 78 %.

Frozen sha256 of 22 files (relative to `theory_sim/`), including `despliegue_marco/post148/analizar_fisico_b12.py`, `post148/prueba_r4.py`, `resultados/b5_escena_149.json`, the on-board path and its unmodified dependencies.

<a id="s132"></a>

## #132 — Package 2 physical series with the four planners interleaved; declared deviation from the ABBA of #131 (10 Dec 2026)

**Request (author, robots already at their corners):** run the package 2 series with V15, AVOCADO, BB-PSO and NH-ORCA, one run each in turn, as the physical comparison between the models.

### Declared deviations from [#131](LAB_NOTEBOOK.md#s131) (author's decision)

- Arms: `V15a|MN`, `AVOCADO_A|MN`, `BBPSO_A|MN`, `ORCA_A|MN` (tuned comparators of [#130](LAB_NOTEBOOK.md#s130), same on-board path `post148/corrida_b12`). The two-arm ABBA is replaced.
- Fixed block order, no draw: block 1 = V15a out, AVOCADO_A return, BBPSO_A out, ORCA_A return; block 2 = the same arms in the opposite directions. Each arm gets one outbound and one return run per two blocks, so direction is not confounded with arm.
- B5 bands exist only for V15a and BBPSO_A; AVOCADO_A and ORCA_A are descriptive. With 1–2 runs per arm and direction there is no inference (for the GUI ×4 scene the simulation predicts V15a − X_A ≈ +11 to +21 pp; the physical series has no power to see it).
- Unchanged: validity rules, single immediate repeat of an invalid run, operator STOP rules, hashed `analizar_fisico_b12`.

### Precondition and protocol changes during the session

- **r4 precondition: FAIL; series run anyway (author's decision).** `prueba_r4` (0.09, ±1.05): positive |ω| 0.693 / 0.558, negative 0.074 / 0.000 (OptiTrack agrees; the relay does publish). With `prueba_frenado --tipo giro`, (0.15, −0.8) gives ω −0.38 and v −0.04 (backward under a forward command): the wheel that must advance in a clockwise turn does not start at low speed. Hardware, same for all arms; B5 applies even less.
- **G4: FAIL on all four robots; BBPSO_A kept (author: "continue, BBPSO as is").** Pass `mrcpre_BBPSO_A_MN_191629`: slow cycles / ticks r1 0.481 (64/133), r2 0.143 (25/175), r3 0.236 (38/161), r4 0.099 (18/182), stable over both halves. BBPSO_A compute p50 58–67 ms, p95 78–98 ms; tick period p50 100 ms, p95 200 ms; V15a and AVOCADO_A 0 % of periods > 150 ms. `cero_por_edad` = 0 (end-of-computation stamping removed the 27 Nov problem). Declared computational disadvantage: on the Jetson Nano BBPSO_A runs at an alternating 100/200 ms cycle while the method assumes Δt = 0.1 s.
- **Analysis deviation (amendment 3 of #131, after run 1, before any result was reported):** `comparadores/analisis_serie_20261127.analizar` reads `d['tiempos']['nominal']`, which V15a ticks lack (`KeyError`). Wrapper `despliegue_marco/resultados/fisico_b12/envoltorio_nominal.py` sets `nominal = total` when missing and runs `analizar_fisico_b12` unchanged: `SWAN_SESION=sesion_20261210 .venv-rl/bin/python despliegue_marco/resultados/fisico_b12/envoltorio_nominal.py [--tags …]`. `nominal` feeds only a descriptive compute metric; M1–M5, validity and B5 grading are unaffected. V15a nominal compute is reported as unavailable.
- **Start criterion (author):** from run 2, no reorientation; launch with `--forzar` when each robot is within 0.15 m of its start, heading free and logged; from run 3 the tolerance is **0.25 m** (the arrival radius, as in the 27 Nov series, `serie_correr.TOL_D`). Both the pre-registered and the author's reading are reported.
- **Duration (author):** from run 4, `--hasta-llegar` (existing option of the frozen `lanzar_abordo_marco.py`, via `serie132/correr_hasta_llegar.py`); runs 1–3 were cut at 90 s, so each run reports M1 at 90 s and final arrival. From run 5 the series used the helper `despliegue_marco/post148/serie132/serie132.py` (instructions `serie132/INSTRUCCIONES_AGENTE.md`, logs `serie132/logs/`). Battery voltages were not recorded.
- **r1 lost (run 5):** r1 shut down (battery) and dropped off the network. The series continued with a **3-robot stratum** (r2, r3, r4; same corners, goals and σ), plans `serie132/plan_{ida,regreso}_sin_r1.json`, enabled with `export SERIE132_SIN_R1=1` (in-memory patch of `comparadores.corrida.ROBOTS/plan_de`). Order chosen to alternate directions without repositioning; each arm 1 outbound + 1 return. The 4- and 3-robot strata are analysed separately.

### Runs (arrival times in s from first arming; "no" = did not arrive)

| # | Run | Dir. | Robots | Arrivals | M1 at 90 s / final | Min. distance | Validity / notes |
|---|---|---|---|---|---|---|---|
| 1 | `mrc_V15a_MN_1` | out | 4 | 32/33/41/41 | 4/4 | 0.487 m | valid; positioned with heading |
| 2 | `mrc_AVOCADO_A_MN_1` | return | 4 | 53/57/43/no | 3/4 (90 s cut) | 0.489 m | invalid by pre-registered start check (r4 0.122 m, 63°), valid by author's criterion |
| 3 | `mrc_BBPSO_A_MN_1` | out | 4 | 59/57/52/no | 3/4 (90 s cut) | 0.678 m; min. footprint 0.397 m | **invalid**: r3 armed late (15.2 s after first tick; "no reliable arena pose"); M2 0.158, B5-consistent; slow cycles 0.566/0.331/0.738/0.135 |
| 4 | `mrc_BBPSO_A_MN_2` | out | 4 | 36/48/52/93 | 3/4 / 4/4 | 0.447 m | valid repeat of 3; slow cycles 0.361/0.379/0.677/0.100, period p95 200–201 ms |
| 5 | `mrc_ORCA_A_MN_1` | return | 4 | r2 62, r3 47, r4 84 | — | 0.279 m (r1 stopped) | **invalid**: no on-board log of r1 (battery); stopped by operator |
| 6 | `mrc_AVOCADO_A_MN_2` | out | 3 | 42.9/33.7/67.1 | 3/3 / 3/3 | 0.595 m | valid |
| 7 | `mrc_BBPSO_A_MN_3` | return | 3 | 32.6/38.5/177.8 | 2/3 / 3/3 | 0.579 m | valid; slow cycles 0.295/0.593/0.128; STOP files sent near the goals at the author's request, launcher logged arrival |
| 8 | `mrc_ORCA_A_MN_2` | out | 3 | 24.1/25.6/53.9 | 3/3 / 3/3 | 0.535 m | valid |
| 9 | `mrc_V15a_MN_2` | return | 3 | 45.9/43.5/61.6 | 3/3 / 3/3 | 0.484 m | valid |
| 10 | `mrc_V15a_MN_3` | out | 3 | 32.6/42.3/53.7 | 3/3 / 3/3 | 0.577 m | valid |
| 11 | `mrc_AVOCADO_A_MN_3` | return | 3 | 26.6/24.2/68.2 | 3/3 / 3/3 | 0.659 m | valid |
| 12 | `mrc_BBPSO_A_MN_4` | out | 3 | 27.5/36.9/no | 2/3 / 2/3 | 1.004 m | valid conditions; failed by operator STOP after > 90 s without progress of r4; slow cycles 0.252/0.502/0.106 |

No contact in any run. Run 13 (`ORCA_A|MN` return, 3 robots) was not performed.

### Why V15 looks slower than on 27 Nov (descriptive, author's question)

The system changed, not the policy. On 27 Nov (`v15x_U01–U05`) V15 ran in despliegue_v15 with its M15 layers on a "forced crossing" scene with shorter goals; here the same V15a policy runs in MN (EN shield with physical margins + C5n) on the diagonal swap ×4 (~3.1 m per robot). Per armed tick, EN intervenes in 81–89 % of ticks in V15a_MN_1 and 25–76 % in V15a_MN_2; stopped fraction 0.14–0.53 vs 0.04–0.39; arrival 32–41 s (4 robots) and 44–62 s (3 robots) vs 21–36 s. The difference is explained by MN (a more conservative shield, chosen so that all planners share the same layer) plus a longer path, not a package regression.

### Implementation incidents

- OptiTrack identity of r4 doubtful (a pulse to physical r4 moved rigid body 1); resolution: confirm Motive rigid-body IDs and update only the session `cal_ot.json`.
- The positioner left r4 short of its corner in three 35 s rounds; resolution: move it by hand and recheck Δ ≤ 0.25 m.
- r1 kept out after its battery shutdown (`SERIE132_SIN_R1=1`).
- BBPSO_A alternates 100/200 ms periods; slow cycles are logged to separate planner performance from localisation or actuation faults.

<a id="s133"></a>

## #133 — Deployment package 3 ("native frame" + infrastructure fixes): review of the #132 series, pre-registration, simulation and final physical series (11 Dec 2026)

**Request (author).** Review the preliminary results of the runs, identify errors fixable in code and prepare deployment package 3; the "nerf" of V15 looks odd, and the same may be happening to the other methods. Package in `theory_sim/despliegue_marco3/`; nothing frozen or hashed from packages 1–2 is modified (imported and wrapped).

### A. Review of the #132 series (12 runs, `sesion_20261210`; descriptive, measured before this pre-registration)

- **The "nerf" is real and comes from the MN design.** EN changes the command (candidate idx > 0) in 0.23 / 0.26 / 0.25 / 0.06 of armed ticks for V15a / AVOCADO_A / ORCA_A / BBPSO_A, as simulation 149 M predicts (0.24–0.36 for the first three, 0.15–0.18 for BBPSO_A). (The 81–89 % in #132 used another definition.) In 148 M MN costs V15a 5 pp (0.784 → 0.732) and the literal comparators 2–4 pp relative to M0, where BBPSO has 19 % of episodes with contact. MN costs everyone; V15a slightly more, because it was trained inside M15 while the X_A were tuned inside MN.
- **200 ms loop (BBPSO_A):** `controlador_marco.main` jumps to the next 100 ms slot when a tick ends late (`nxt += (int((now − nxt)/0.1) + 1)·0.1`). BBPSO_A tick p50 94–108 ms, > 100 ms in 35–63 % of ticks; V15a/ORCA p50 ~38 ms. This is why G4 failed.
- **Late arming of r3:** `arena_loc/fuente_v14.FuenteArena.pose` requires `0 ≤ now − t_odom ≤ 0.30`; odometry arriving during the tick has negative age and the pose is discarded (30 of 98 pre-arming ticks).
- **r4 in BBPSO_A_MN_4:** commands were sent but odometry stayed at 0 from t ≈ 14 s (dead actuation), undetected. r4 is also degraded in general (0.11–0.13 m/s measured for 0.17 commanded); not compensated in code, stratified and reported.
- The OptiTrack r1–r2 contact in ORCA_A_MN_1 is probably an artefact (r1 body tilt 162–165°; r2 LIDAR tracks never below 0.518 m).
- The pre-registered analysis was not adapted to the #132 deviations.

### B. Package 3 (pre-registration)

**B1 — Native frame.** Each method runs with the layers it was built with: V15a|M15 (E13 + C layers, as trained); comparators in M0 (limits + arrival only; their own safety with the D8 wrapper), **retuned in M0** with the same budget and criterion as [#130](LAB_NOTEBOOK.md#s130) (arms X_0). MN stays as secondary reference.
- Tuning `despliegue_marco3/sim/ajuste_m0.py` = the BO of `post148/b12.py` (same spaces, 36 evaluations, Q = real success − 10·max(0, c − 0.005)) with M0 and new 147 M cells (147 410 000 + k heterogeneous 36, 147 510 000 + k extremes 36, 147 610 000 + k equal 24, 147 710 000 + k GUI swap N = 4 24); stage 2 top-3 on 500 new episodes (147 420 000 / 520 000 / 620 000 / 720 000).
- Evaluation on new 149 M sub-ranges: 149 650 000 + k heterogeneous (600), 149 750 000 + k extremes (600), 149 850 000 + k equal (400), 149 950 000 + k GUI ×4 (400). Arms: V15a|M15, V15a|MN, ORCA_0|M0, AVOCADO_0|M0, BBPSO_0|M0, ORCA_A|MN, AVOCADO_A|MN, BBPSO_A|MN.
- **Primary (3):** V15a|M15 − X_0|M0 on real success with the `analizar_b12` rule (stratified paired bootstrap, 4000 replicates, one-sided, Holm α = 0.025 over 3) and contacts (paired Newcombe, margin 0.5 pp); "beats" = both.
- Secondary: V15a|M15 − V15a|MN; X_0|M0 − X_A|MN; V15a|MN − X_A|MN (replication of #130).
- **Physical safety gate G-S:** an X_0 runs physically without a shield only if its 149 M contact rate ≤ 0.005 and the upper 97.5 % CI ≤ 0.01; otherwise its physical arm is X_A|MN and the method is reported as needing the shield.
- **Parity gate G-P3:** on-board X_0 = simulated X_0 (identical kw and radius; |Δu| = 0; exact reproduction of 2 stored episodes per cell and arm).

**B2 — Infrastructure fixes (same for all arms; none touches planner or layers):** I1 a late tick is followed immediately and the grid re-anchors (`nxt = max(nxt + 0.1, now)`); I2 odometry with age ≥ −0.05 s accepted; I3 actuation watchdog (command |v| ≥ 0.08 m/s or |ω| ≥ 0.6 rad/s for 3 s with odometry |v| < 0.01 and |ω| < 0.05 ⇒ event `actuacion_muerta`; STOP of that robot at 8 s, counted as hardware failure); I4 adapted analysis `despliegue_marco3/analisis/analizar_fisico_m3.py` (start ≤ 0.25 m with free heading, strata by robot set, M1 at 90 s and final, arming spread G-arm ≤ 3 s, OptiTrack guard: body tilt ≤ 20° and median |OT − ICP| ≤ 0.15 m, otherwise OT contacts of that robot do not count); I5 **G4′** replaces G4: period p95 ≤ 130 ms and cycles > 150 ms ≤ 5 % per robot.

**B3 — Proposed physical series:** V15a|M15 and the three X_0|M0 (or X_A|MN if G-S fails), diagonal swap as in #132, interleaved blocks, alternating directions, ≥ 4 runs per arm, `--hasta-llegar` with M1 also at 90 s. Counted as failure and reported as is: G-P3 fails; an X_0 fails G-S; the primaries fail; any change of code, seeds or rule after seeing 149 M results.

### Build, added barrier and re-analysis of #132

- Code in `despliegue_marco3/`: `abordo_m3.py/.sh` (wraps `post148/abordo_b12` → `controlador_marco`), `lanzar_m3.py`, `corrida_m3.py` (always `--hasta-llegar`), `sincronizar_m3.sh`, `sim/ajuste_m0.py`, `paridad_m3.py`, `GUIA_M3.md`, `REPORTE_M3.md`. Tests in `pruebas/prueba_infra_m3.py` all OK.
- **I6 (added before any run, not in the pre-registration):** start barrier; robots wait in READY until `/reg/GO_<tag>` exists, created on all robots at once when every `.out` shows `LISTO_GO`. Reason: in three #132 runs r3 armed 5.6–6.1 s late because of process start-up, not arming.
- **Re-analysis of #132 with I4** (`resultados/fisico_m3/sesion_20261210/metricas.json`): 6 valid runs (V15a_MN_1, AVOCADO_A_MN_1, BBPSO_A_MN_2, BBPSO_A_MN_3, ORCA_A_MN_2, AVOCADO_A_MN_3), all M1 = n/n, no contact; the other 6 invalid (arming spread, missing r1 log, or `cero_por_edad` with r4 flagged as hardware failure). The OT contact in ORCA_A_MN_1 (footprint −0.043) does not count. n = 1 per arm and stratum: no method comparison.

### Simulation results

**M0 tuning.** Stage 1 (36 evaluations per method, 0 errors, `resultados/m0_ajuste_147.json`): best Q ORCA 0.733 (success 0.767, contact 0.0083), AVOCADO 0.742 (0.775, 0.0083), BBPSO 0.575 (0.775, 0.025). Stage 2 (500 episodes): ORCA i=2 0.718 / 0.004; AVOCADO i=2 0.704 / 0.004; BBPSO i=6 0.722 / **0.052** (other candidates 0.056, 0.074). ORCA and AVOCADO at the `r` bound (declared). The analysis script `despliegue_marco3/sim/analizar_m3.py` was fixed before stage 2 and 149 M were seen; G-S uses a two-sided 97.5 % Wilson interval (z = 2.24).

**Package 3 error found and fixed before the physical series.** The frozen `despliegue_marco/controlador_marco.py` (audit F7) rejects `--marco M0` without `--permitir-m0-sin-escudo`, and the package 3 launch path did not pass it: every X_0|M0 run would have failed to start. `abordo_m3.main` now adds the flag only for planners in BRAZOS_0; any other planner in M0 is rejected (V15a|M0 checked). Command output unchanged; TCP smoke with GO passes for ORCA_0, AVOCADO_0, BBPSO_0.

**149 M primaries (2000 episodes per arm, 0 errors): all three BEAT.**

| V15a\|M15 − | Δ real success [CI] | Δcontact [CI] |
|---|---|---|
| ORCA_0\|M0 | +0.035 [+0.011, +0.059] | −0.0060 [−0.0134, +0.0007] |
| AVOCADO_0\|M0 | +0.050 [+0.025, +0.073] | −0.0045 [−0.0116, +0.0020] |
| BBPSO_0\|M0 | +0.034 [+0.013, +0.058] | −0.0490 [−0.0625, −0.0371] |

Per arm (real success / contact): V15a|M15 0.754 / 0.0045; V15a|MN 0.716 / 0.0005; ORCA_0 0.719 / 0.0105; AVOCADO_0 0.705 / 0.0090; BBPSO_0 0.720 / 0.0535; ORCA_A|MN 0.671 / 0; AVOCADO_A|MN 0.654 / 0; BBPSO_A|MN 0.673 / 0.0010. The advantage is concentrated in GUI×4 (+0.11 to +0.18); in the N = 2 and N = 3 mixes it is near 0 (−0.017 to +0.014), the same pattern as #130. V15a M15 − MN = +0.038 [+0.017, +0.060]: EN costs V15a ~4 pp of success and lowers its contacts from 0.45 % to 0.05 %.

**G-S: FAILS for all three** (contacts / Wilson 97.5 %): ORCA_0 21/2000 [0.0065, 0.0170]; AVOCADO_0 18/2000 [0.0053, 0.0151]; BBPSO_0 107/2000 [0.0433, 0.0659]. No retuned comparator is physically safe without the shield; by the pre-registered rule they run physically as X_A|MN, and the physical comparison is the secondary V15a|M15 − X_A|MN. Without a shield the comparators nearly match V15a's success, with 2× (ORCA, AVOCADO) to 12× (BBPSO) its contacts: the shield's "nerf" is the price of their safety. **G-P3 OK** (P3: 24/24 episodes reproduced).

| Secondary | ORCA | AVOCADO | BBPSO |
|---|---|---|---|
| V15a\|MN − X_A\|MN (replication of #130) | +0.044 | +0.061 | +0.042 |
| X_0\|M0 − X_A\|MN (shield cost) | +0.048 | +0.050 | +0.046 |
| **V15a\|M15 − X_A\|MN** | **+0.083 [+0.058, +0.107]** | **+0.100 [+0.075, +0.124]** | **+0.081 [+0.055, +0.104]** |

Prediction for the physical series: V15a|M15 ~8–10 pp above each X_A|MN, with 0.35–0.45 pp more contacts.

### Physical series (11 Dec 2026, `sesion_20261211`)

**Setup.** Robots on the Orin hotspot, laptop on DroneOps for Motive only, SSH through the Orin (`despliegue_marco3/serie133.py` with `SWAN_RED=orin`; `despliegue_marco3/red_orin.sh`, `despliegue_marco3/aislar_dds_orin.sh`); checklist `despliegue_marco3/DIA_20261211.md`. Planned order: 4 interleaved blocks of 4 arms with alternating direction, 16 runs (block 1 V15a, ORCA, AVOCADO, BBPSO; block 2 BBPSO, V15a, ORCA, AVOCADO; block 3 AVOCADO, BBPSO, V15a, ORCA; block 4 ORCA, AVOCADO, BBPSO, V15a). New `cal_ot.json` (body N = rN).

**G4′:** V15a|M15, ORCA_A|MN, AVOCADO_A|MN pass (0 % > 150 ms). **BBPSO_A|MN fails on r1** (p95 142 ms, > 150 ms 4.3 %; r2–r4 pass). Decision (author): run as is, with 4 robots.

**Incidents and operational changes (infrastructure, same for all arms):**
- Run 1 `mrc_V15a_M15_1`: r2 and r4 deadlocked head-on near the centre (OT centres 0.197 m); operator STOP. M1 2/4, M1_90 1/4, minimum footprint −0.051 m ⇒ **r2–r4 contact**. The script marks it invalid (Δarm 108.1 s), an artefact of the clock-offset estimate for an almost stationary r2 (GO reached all four within 0.87 s). Reading: valid-failed; both readings reported, not repeated.
- New positioner `despliegue_marco3/posicionar_ot.py` + on-board `despliegue_marco3/puente_mando.py` (rotate in place, then advance straight). On-board logs append to `~/v14a/registros/<tag>_rN.jsonl` and 10 Dec tags were reused; lines kept from the last `inicio` (originals in `sesion_20261211/mezclados_con_20261210/`).
- Run 4 `mrc_BBPSO_A_MN_1`: r4 orbited its goal at 0.22–0.29 m (goal ~85–90° to its right; the frame's nominal law gives radius v/ω ≈ d_goal), worsened by r4's right-turn dead zone; operator STOP after ~7 min. Common to all arms; not changed mid-series. From run 5, `despliegue_marco3/cierre_zona.py` stops all robots once every robot is within 0.25 m of its goal by OptiTrack for 2 s (1 s from run 8).
- Run 6 `mrc_V15a_M15_2`: r2 stopped by the actuation watchdog: under combined advance-and-turn commands its outer wheel did not turn. From run 7 a platform setting was changed on all four robots (the same for every arm within each block). From run 12r, r4 ran with a lower speed limit after repeated USB disconnects of its motor board.
- Run 8 `mrc_AVOCADO_A_MN_2` (arming spread 3.52 s > 3 s, M1 4/4) **taken as valid by decision (author)**. Two attempts without GO (r4 without odometry; no robot moved) are start failures, not runs. Run 12 `mrc_ORCA_A_MN_3`: r4 lost odometry ⇒ hardware failure, repeated. The author extended the series beyond 16 runs with rotating blocks.
- Run 19 `mrc_AVOCADO_A_MN_7`: r3's on-board ICP pose was wrong ((−1.15, −1.06) believed, (1.39, 1.18) actual) and r3 reported arrival; kept as valid by decision (author). OT orientation of r2/r3 became unusable (tilt ~90°), so OT is used for position only and automatic fine positioning was disabled.
- Run 22 `mrc_V15a_M15_7`: r2 blocked ~2 min beside the west wall, goal 0.66 m behind (β ≈ 126°), the V15a policy output u_N = (0, 0) persistently: policy deadlock, not hardware; r2 did not arrive (method result).
  *Re-analysis of the on-board log (15 Dec):* u_N was (0, 0) only in the last 30 s. In the 142 s before the stop, N13 asked to
  advance in 39 % of ticks and to turn at ±1.2 rad/s in 38 %; the minimum-speed rule zeroed the advance 411 times and the
  anti-reversal rule zeroed the turn 367 times, so only 3 % of sent commands moved r2 forward (see [`RESULTS.md`](../RESULTS.md)).
- **Series closed** by decision (author) after run 22.

### Final physical result (descriptive, small n, no confirmatory test)

Valid runs per method (GO to all four, no hardware failure; run 8 counted by the author's decision):

| Arm | Valid runs | M1 | Notes |
|---|---|---|---|
| V15a\|M15 | 5 (V15a_3–7) | 19/20 | r2 policy deadlock at the wall in V15a_7; V15a_1 valid-failed (2/4, r2–r4 contact); V15a_2 hardware failure of r2 |
| ORCA_A\|MN | 6 (ORCA_1, 2, 4–7) | 23/24 | ORCA_3 hardware failure of r4 (no log) |
| AVOCADO_A\|MN | 5 (AVOCADO_1, 2*, 5–7) | 19/20 | in AVOCADO_7 r3 reported arrival with a false ICP pose; OT counts it as not arrived |
| BBPSO_A\|MN | 5 (BBPSO_1–5) | 18/20 | |

Script summary (`analizar_fisico_m3 --tags` → `despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json`; AVOCADO_2 excluded by Δarm 3.5 s):

| Arm | Runs | M1 | M1_90 | Median arrival T | Shield fraction |
|---|---|---|---|---|---|
| V15a\|M15 | 5 | 19/20 | 19 | 38.5 s | 0.22 |
| AVOCADO_A\|MN | 4 | 15/16 | 15 | 41.4 s | 0.31 |
| BBPSO_A\|MN | 5 | 18/20 | 16 | 46.5 s | 0.09 |
| ORCA_A\|MN | 6 | 23/24 | 15 | 67.8 s | 0.39 |

Contacts with reliable OptiTrack: 0 in all valid runs.

