# Package 2: platform-adapted comparators (B-P / B-A), bank 149 M

Pre-registration: [#130](../LAB_NOTEBOOK.md#s130) + amendment 1 (A1–A13), written before running; tuned configurations and script
hashes frozen before the reserve bank 149 M was touched. Single evaluation: 17 arms × 2000 paired episodes in framework MN, 0 errors,
fingerprints matching the frozen ones.

**Cross-check:** no blocking issues. All primary and secondary tables were recomputed from the JSON and
match; hashes, the unused status of 149 M and the absence of cross-arm contamination were verified. Conditions 1–7 and recommendations
8–13 are applied. Anything not pre-registered is marked **(descriptive, not pre-registered)**.

## The question

In 148 M, V15a|MN beat ORCA, AVOCADO and BB-PSO by +35, +35 and +21 pp of real success. The methodology review (R1/R2,
[REVISION_METODOLOGIA_148.md](REVISION_METODOLOGIA_148.md)) noted that N13 carries SWAN-specific constants (tracking T 1.4 s, pair
radius 0.41–0.49 m, receding horizon 3–6 s) and the comparators do not (T 0.35 s, pair radius 0.66 m, τ 2.5 s), and that `_R` was tuned
in another simulator. How much of the gap survives with the same platform constants (B-P) or own tuning in the SAME framework (B-A)?

## What was compared

All arms use MN; only the planner, its parameters and, in `_Ae` arms, the C1/C2 wrapper change.

| arm | what it is |
|---|---|
| `V15a` | N13 + RL policy V15-α (not retuned in MN) |
| `B1` | N13 without RL (with the C1/C2 wrapper, as in 148 M) |
| `B1s` | N13 without RL and WITHOUT the C1/C2 wrapper |
| `X` | literal configuration from the paper (148 M replica) |
| `X_P` | literal + N13 platform constants: T 1.4, r 0.18, ε_max 0.05 ⇒ pair radius 0.46 m |
| `X_PH` | X_P + N13 horizons (τ 4.7, τ_obst 0.75); ORCA and AVOCADO only |
| `X_A` | **tuned in MN** on 147 M (below); the primary comparator |
| `X_Ae` | X_A + N13's C1/C2 wrapper |

X ∈ {ORCA, AVOCADO, BB-PSO}. Cells as in 148 M: heterogeneous σ 600, extremes 600, equal 400, GUI Swap ×4 400.

### Tuning (development on 147 M, not inference)

Equal budget per method. Stage 1: 36 configurations × 120 paired episodes (seeds: literal, X_P, best of `ajuste.json`, for BB-PSO its
_R with literal |RV| = 50; then 5 Latin-hypercube and 28 Bayesian-optimization points, GP Matérn 5/2 + EI; r ∈ [0.15, 0.23], T up to
2 s). Criterion Q = real success − 10·max(0, c − 0.005). Stage 2: top 3 re-evaluated on 500 new 147 M episodes; X_A = max Q. 5 820
episodes per method.

| method | Q literal | Q X_P | best Q stage 1 | Q stage 2 (chosen) | chosen configuration |
|---|---|---|---|---|---|
| ORCA | 0.283 | 0.167 | 0.767 | 0.692 | T 1.35, ε 0.107, r 0.177, τ 5.25, τ_obst 1.87 |
| AVOCADO | 0.292 | 0.175 | 0.725 | 0.670 | T 1.76, ε 0.112, r 0.220, τ 3.31, τ_obst 3.58, a 1.13, κ 8.19, ε_e 4.60, δ 0.53 |
| BB-PSO | 0.508 | 0.200 | 0.725 | 0.724 | T_nh 0.67, ε 0.099, r 0.171, d_safe 0.80, α 2.61, β 6.26, T_h 2.24 |

No choice sits on the boundary (< 2 %); gate G-130b passed in all 6 arms. Stage 1 → 2 regressed to the mean (−7.5 / −5.5 / −0.1 pp):
stage-1 Q1 values of 0.68–0.77 form a noise-dominated plateau, so X_A reads as a lower bound. Stage 2 predicted 149 M well (X_A 0.688 /
0.671 / 0.695; BB-PSO 2.9 pp below its 0.724).

## Main result (primaries)

| comparison | Δ real success [97.5 % CI] | Holm p | Δ contacts [CI] | non-inferior | verdict | ladder |
|---|---|---|---|---|---|---|
| V15a − ORCA_A | **+5.9 pp** [+3.5, +8.5] | 0.0007 | +0.05 pp [−0.24, +0.38] | yes | **beats** | between rungs (B by point estimate) |
| V15a − AVOCADO_A | **+7.6 pp** [+5.1, +10.2] | 0.0007 | +0.05 pp [−0.24, +0.38] | yes | **beats** | B |
| V15a − BBPSO_A | **+5.2 pp** [+2.7, +7.6] | 0.0007 | 0.00 pp [−0.33, +0.33] | yes | **beats** | between rungs (B by point estimate) |

n = 2000 pairs; one-sided p at the bootstrap floor (1/4001). Contacts: X_A 0 / 0 / 1 vs V15a 1; near 0 %, non-inferiority is almost
automatic and safety comes mostly from the neutral shield (EN).

**Pre-registered reading.** V15a beats all three tuned comparators under the full rule, by +5 to +8 pp, not +21 to +35: rung B ("partial
advantage") by point estimate, "between rungs B and C" for ORCA and BB-PSO, whose CI crosses +5 pp. Since X_P is worse than literal,
rung B's "platform adaptation" reads as "configuration (platform + parameters)" (as in A5); the verdict does not change.

### How much of the gap to the literals the tuning closes

f_X = (X_A − X)/(V15a − X), the fraction of the gap to the literal closed by tuning (secondary A5), on the 149 M gap:

| method | gap to literal (V15a − X) | tuning gain (X_A − X) | **f_X** [97.5 % CI] |
|---|---|---|---|
| ORCA | +37.9 pp | +32.0 pp | **0.84** [0.79, 0.90] |
| AVOCADO | +38.0 pp | +30.3 pp | **0.80** [0.74, 0.86] |
| BB-PSO | +20.9 pp | +15.8 pp | **0.75** [0.65, 0.86] |


## Per arm (2000 episodes each)

| arm | success (belief) | real success | robots arriving | contacts | restricted T (s) | P_ok | shield fraction |
|---|---|---|---|---|---|---|---|
| V15a | 0.936 | **0.747** | 0.979 | 0.05 % | 31.9 | 0.53 | 0.25 |
| B1 | 0.942 | 0.751 | 0.980 | 0 | 32.8 | 0.42 | 0.25 |
| B1s | 0.946 | 0.757 | 0.982 | 0.05 % | 30.2 | 0.40 | 0.24 |
| ORCA | 0.498 | 0.368 | 0.577 | 0 | 65.1 | 0.38 | 0.13 |
| AVOCADO | 0.503 | 0.367 | 0.578 | 0 | 65.1 | 0.39 | 0.13 |
| BB-PSO | 0.718 | 0.537 | 0.801 | 0 | 57.2 | 0.50 | 0.16 |
| ORCA_P | 0.275 | 0.219 | 0.306 | 0.30 % | 72.4 | 0.36 | 0.74 |
| AVOCADO_P | 0.278 | 0.226 | 0.310 | 0.30 % | 72.2 | 0.37 | 0.74 |
| BBPSO_P | 0.378 | 0.242 | 0.666 | 1.30 % | 61.0 | 0.74 | 0.41 |
| ORCA_PH | 0.329 | 0.272 | 0.366 | 0 | 69.1 | 0.37 | 0.61 |
| AVOCADO_PH | 0.323 | 0.269 | 0.362 | 0 | 69.8 | 0.39 | 0.61 |
| **ORCA_A** | 0.859 | **0.688** | 0.897 | 0 | 44.0 | 0.40 | 0.32 |
| **AVOCADO_A** | 0.854 | **0.671** | 0.920 | 0 | 45.7 | 0.40 | 0.28 |
| **BBPSO_A** | 0.911 | **0.695** | 0.969 | 0.05 % | 41.0 | 0.61 | 0.16 |
| ORCA_Ae | 0.829 | 0.655 | 0.874 | 0 | 46.6 | 0.40 | 0.34 |
| AVOCADO_Ae | 0.806 | 0.623 | 0.888 | 0 | 49.4 | 0.39 | 0.29 |
| BBPSO_Ae | 0.725 | 0.545 | 0.891 | 0.05 % | 53.1 | 0.70 | 0.15 |

Literal replica vs 148 M: 0.368 / 0.367 / 0.537 vs 0.379 / 0.380 / 0.526 (V15a 0.747 vs 0.732), within sampling error. P_ok (respect
for the σ priority), descriptive: V15a − B1 = +10.8 pp [+8.2, +13.4], computed in the audit.

## Secondary (descriptive, 97.5 % CI)

### Where does the residual advantage come from?

| comparison | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| B1s − X_A (N13 without RL or C1/C2) | +7.0 [+4.4, +9.4] | +8.6 [+6.0, +11.3] | +6.2 [+3.7, +8.6] |
| B1 − X_A | +6.4 [+3.9, +8.9] | +8.1 [+5.6, +10.5] | +5.7 [+3.3, +8.2] |
| X_Ae − X_A (wrapper on the comparator) | −3.2 [−5.7, −0.7] | −4.9 [−7.2, −2.4] | −14.9 [−17.5, −12.4] |
| V15a − X_Ae | +9.1 [+6.6, +11.7] | +12.4 [+9.9, +15.1] | +20.2 [+17.5, +22.7] |

| comparison | Δ real success |
|---|---|
| V15a − B1 (RL contribution) | −0.4 pp [−2.5, +1.6] |
| B1 − B1s (C1/C2 contribution to N13) | −0.5 pp [−2.5, +1.5] |

N13 without RL and C1/C2 (B1s) keeps the advantage: it belongs to the N13 planner as developed for this platform and simulator
(V13–V15), not to the RL (no effect detected, as in 148 M) or C1/C2. Added untuned to the X_A, C1/C2 hurts them (−3 / −5 / −15 pp); an X
tuned with the wrapper was not tested. X_A without wrapper is the fair comparison.

### Partial platform translation makes things worse

| comparison | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| V15a − X_P (pre-registered) | +52.8 [+50.0, +55.4] | +52.1 [+49.3, +54.7] | +50.4 [+47.7, +53.1] |
| X_P − X (pre-registered) | −14.9 [−17.3, −12.4] | −14.1 [−16.6, −11.6] | −29.5 [−32.3, −26.8] |
| X_A − X_P (frozen script) | +46.9 [+44.2, +49.6] | +44.5 [+41.6, +47.4] | +45.3 [+42.4, +48.0] |
| X_PH − X (means; descriptive, not pre-registered) | −9.6 | −9.8 | — |

N13's T and radius on literal parameters (X_P) cost 14–30 pp; adding its horizons (X_PH) recovers little, and the shield acts far more
(0.61–0.74 vs 0.13). Parameters are coupled, so only joint tuning adapts a method: **X_A, not X_P, is the adapted comparator.**

### Heterogeneity by number of robots and cell (pre-registered secondary, R9)

Δ real success V15a − X_A [97.5 % CI]. Means from the frozen script; CIs from `post148/porN_ic.py`, written AFTER seeing the means (same
stratified bootstrap). No multiplicity correction (21 CIs against the X_A); with Bonferroni over 21, no N = 2 or N = 3 interval
excludes 0, nor AVOCADO N = 4 ([−2.5, +16.3], audit).

| group (n) | ORCA_A | AVOCADO_A | BBPSO_A |
|---|---|---|---|
| N = 2, mixed cells (706) | +0.8 [−1.7, +3.5] | +3.4 [+0.6, +6.4] | +2.3 [−0.7, +5.2] |
| N = 3 (501) | −1.6 [−6.6, +3.4] | +3.6 [−1.8, +8.8] | +1.4 [−3.6, +6.2] |
| N = 4 (393) | +10.2 [+3.6, +16.8] | +6.6 [+0.3, +13.0] | +9.4 [+2.8, +16.3] |
| GUI Swap ×4 (400) | +20.3 [+13.8, +27.0] | +21.0 [+14.5, +27.8] | +11.0 [+4.5, +17.5] |

By cell (V15a − X_A):

| cell | ORCA_A | AVOCADO_A | BBPSO_A |
|---|---|---|---|
| heterogeneous | +1.3 [−2.8, +5.5] | +3.8 [−0.7, +8.3] | +3.2 [−1.3, +7.7] |
| extremes | +4.8 [+0.7, +9.2] | +4.8 [+1.0, +8.8] | +6.2 [+1.8, +10.3] |
| equal | +0.3 [−4.8, +5.5] | +4.0 [−1.3, +9.2] | +1.0 [−4.3, +6.0] |
| GUI ×4 | +20.3 [+13.8, +27.0] | +21.0 [+14.5, +27.8] | +11.0 [+4.5, +17.5] |

Real success by N (descriptive, not pre-registered):

| arm | N = 2 | N = 3 | N = 4 | GUI ×4 |
|---|---|---|---|---|
| V15a | 0.874 | 0.741 | 0.588 | 0.688 |
| ORCA_A | 0.865 | 0.756 | 0.486 | 0.485 |
| AVOCADO_A | 0.840 | 0.705 | 0.522 | 0.477 |
| BBPSO_A | 0.851 | 0.727 | 0.494 | 0.578 |

**The advantage concentrates in the symmetric four-robot swap (+11 to +21 pp) and, less, in four robots in mixed scenes (+7 to +10 pp).**
With two or three robots it is small (−1.6 to +3.6 pp, upper bound ≤ +9 pp; AVOCADO_A N = 2 +3.4 [+0.6, +6.4] excludes 0 uncorrected).
Not an equivalence test.

Pooled mixed cells (descriptive, not pre-registered, audit):

| | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| Δ in mixed cells [97.5 % CI] | +2.4 [−0.1, +4.9] | +4.3 [+1.6, +6.9] | +3.8 [+1.1, +6.4] |
| share of the overall gap from GUI ×4 (20 % of episodes) | 68 % | 55 % | 42 % |

GUI ×4 was in the tuning bank (24 of 120 episodes).

### Time

Restricted T 31.9 s vs 44.0 / 45.7 / 41.0 s; ΔT = −12.0 [−13.0, −11.0], −13.8 [−14.7, −12.8], −9.1 [−9.7, −8.4] s (audit; descriptive).
Partly mechanical: a failed episode counts T_max.

## Answer to the question

1. **Ladder: rung B for all three; ORCA and BB-PSO between B and C.** Tuning in the same framework closes 75–84 % of the gap to the
   literals (97.5 % CI 65–90 %).
2. **N13 keeps a smaller, localized advantage:** +5 to +8 pp with no more contacts (Holm over 3), concentrated in four-robot scenes,
   above all the symmetric swap; small with two or three robots.
3. **It is not the RL or C1/C2** (B1s keeps it).
4. **The comparator tuning is a lower bound** (5 820 episodes per method against N13's V13–V15 development on this platform).

### Summary (replaces "+21 to +35 pp")

> In a common framework with neutral layers, and with each comparator tuned in the same framework under the same criterion
> (36 evaluations, 28 of them by Bayesian optimization, plus a second validation stage on new episodes), the N13 planner beats ORCA,
> AVOCADO and BB-PSO by 5–8 points of real success with no more contacts (paired bootstrap, Holm; non-inferiority margin 0.5 pp). The
> advantage concentrates in the symmetric four-robot swap (+11 to +21 points) and, less, in four robots in mixed scenes; with two or
> three robots the difference is small. Against the published configurations the gap is 21–38 points, but tuning closes 75 % to 84 % of
> it (97.5 % CI 65–90 %). We detect no effect of the learned policy on success; it does increase respect for the σ priority (P_ok +11
> points, descriptive).

The comparison with the literals can stay as secondary, noting that those configurations were published for another platform.

## Implications for the package 2 physical runs

**Correction (9 Dec 2026, after the audit):** the first version said "with 2 robots". The package 2 physical scene is the **diagonal
swap with 4 robots**, frozen plan, 90 s. Corrected 9 Dec 2026.

- **The physical comparator must be X_A**, or the physical test repeats R1/R2; X_A needs an on-board path in `post148/` with parity
  against simulation (the frozen package only knew literal and _R).
- **Nearest simulated cell: GUI Swap ×4**, the largest advantage (+20.3 / +21.0 / +11.0 pp; V15a 0.69 vs BBPSO_A 0.58). The exact arena
  scene is not simulated; prediction B5 (M1 arrival, M2 in-place-turn bands) is missing.
- **2–4 runs remain a descriptive demonstration:** at 0.69 vs 0.58 not even a clean order separates the arms; the mechanism can be seen
  if B5 bands do not overlap.
- **Pending from 148:** hashed analysis script and randomized ABBA order; r4's command problem; BB-PSO + EN timing on the Jetson
  (BBPSO_A costs 15 s of CPU per episode on the laptop, 5× ORCA_A); B5.

## Limitations

- **Budget asymmetry in favour of N13** (V13–V15 development vs 5 820 tuning episodes per method). V15a being out of distribution in MN
  does not offset it: the RL does not matter for success (V15a ≈ B1 ≈ B1s).
- **Local advantage.** N13 was developed in this simulator, including the GUI ×4 family where the advantage concentrates (V15 calibration
  MET-8, confirmatory [#109](../LAB_NOTEBOOK.md#s109)); the comparators saw it in 24 of 120 tuning episodes with one configuration for all
  cells. Part of the +5–8 pp may be simulator-specific.
- **Untranslatable structure:** no comparator analogue of N13's τ_d(α) horizon, hard still tracks or cruise (A2).
- **GUI ×4 weight:** 20 % of episodes, 42–68 % of the gap. "N = 4" and "symmetry" are not fully separable.
- C1/C2 was added to the X_A without retuning; MN only (no X_A in M15 or M0).
- **GP with fixed length scale, 36 evaluations** (A11): the 9-D AVOCADO search is nearly random; longer tuning might close part of the gap.
- **Q resolution** (A13): one contact costs 3.3 pp of Q at 120 episodes; X_A have 0–1 contacts in 149 M, so no practical effect.
- **Simulation only.**

## Files

In `despliegue_marco/`:

| content | files |
|---|---|
| tuning 147 M | `resultados/b12_ajuste_147.json` / `.out`, `resultados/b12_etapa2_147.json` / `.out`, `resultados/b12_compuerta_b.out` |
| episodes 149 M | `resultados/sim_149_b12.json`, `resultados/sim_149_b12.out` |
| analysis | `resultados/sim_149_b12.analisis.json` / `.out`, `resultados/sim_149_b12.porN_ic.json` / `.out` |
| code | `post148/b12.py` (tuning), `post148/b12_enm.py` (stage 2, gate, 149 M), `post148/analizar_b12.py` (primaries), `post148/porN_ic.py` (CIs by N and cell) |
