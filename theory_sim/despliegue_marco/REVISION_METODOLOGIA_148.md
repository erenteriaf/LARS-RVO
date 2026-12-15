# Review of the comparison methodology (package 2, study 148 M)

Read-only methodology cross-check (8 Dec 2026), computing only on existing JSON files.
The author checked R1's central claim against `comparadores/resultados/ajuste.json` (bank 130.97 M, 80 episodes per evaluation): ORCA
chosen 0.312 success with 0 contacts, highest-success 0.562 with 12.5 % contact episodes; AVOCADO chosen 0.362 (3.75 %), highest 0.537
(8.7 %). The rest is unverified, and the reviewer marks R5's hypothesis as unverified.

## Overall assessment

The study is sound in what it controls: seed-paired episodes, an intersection-union rule fixed before 148 M, parity gates, and a B1 arm
showing that the RL adds no success (the best design decision in the package). The M15 failure is reported honestly.

**Verdict:** the comparison is **not yet fair in the sense a reviewer cares about**. The +35 pp measures N13, an NH-ORCA-family planner
adapted to the platform during V13–V15, against comparators with their papers' parameters or retuned in another simulator under another
criterion. In `ajuste.json`, ORCA with T ≈ 1.0–1.1 s reached 0.53–0.56 success versus 0.31 for the chosen configuration, discarded only
by the 1000·contact penalty in an unshielded environment; in MN the shield handles contacts. For the thesis the result stands as "N13
inside the common framework against these configurations". A paper first needs a platform-tuned comparator in the same framework,
confirmed on bank 149 M (hours of work). The open question: how much of the +35 pp is platform adaptation (NH tracking T, body radius)
and how much is N13's own.

## Anchored comments

★ = central.

| | Topic | Effect | Fix |
|---|---|---|---|
| R1 ★ | Comparators not adapted to the platform; N13 is | Invalidates the general claim, not the pre-registered result | B1 |
| R2 ★ | _R retune not fair in the evaluated framework | Invalidates "Retuning does not close the gap" | B2 |
| R3 | MN is input-neutral, not development-neutral | Clarify | B3 |
| R4 | ε calibrated with a blind planner | Already declared | — |
| R5 | Fidelity of ORCA/AVOCADO | Weakens "faithful implementation" | B6 |
| R6 | Same input | Yes | one sentence |
| R7 | Contacts: bias and exposure | Clarify | B4 |
| R8 | Headline framework chosen after the data | Weakens slightly | wording |
| R9 ★ | Average hides heterogeneity by N | Weakens the aggregate | B4 |
| R10 ★ | Attribution to the RL | Reframe the thesis | B4 |
| R11 | External validity | Delimit | optional |
| R12 | Physical-run readiness | Weakens | preconditions |

**R1.** N13 uses T_NH 1.4 and R_ROBOT 0.18, tuned for V14; the comparators use T = 0.35 s and a 0.66 m pair radius
(2·R_B + 2·ε_max), the jamming mechanism of [#128](../LAB_NOTEBOOK.md#s128). ORCA in `ajuste.json`: T = 1.13 → 0.562 (12.5 %
contacts), T = 1.04 → 0.525 (10 %), chosen T = 0.37 → 0.312 (0 %). AVOCADO: 0.537 at T = 1.04 vs 0.362. BB-PSO inherited ORCA's T.

**R2.** _R was tuned in `v14r` without a shield (130.97 M, 36 × 80 episodes) on S = 1000·contact + J, radius not searched. BBPSO_R is
17 pp worse than literal in M15. Proposal: pre-registered retune in MN on 147 M with the primary criterion, equal budget, radius and T
searched, single evaluation on 149 M. Ladder: V15a − ORCA_aj|MN ≥ +15 pp ⇒ N13's own advantage holds; < +5 pp ⇒ it is platform
adaptation.

**R3.** C1/C2 travel with N13 in MN, so the method is N13 + C1 + C2. MN costs the comparators 4–6 pp against M0 and B1 ≈ 0. The
exploratory comparison against each comparator's best framework (+30 / +30 / +14 pp) answers this and belongs in the paper, labelled
not pre-registered (BBPSO|M0 has 19 % contacts).

**R4.** ε did not discriminate (2/40 contacts for every ε). Declaration 3 suffices.

**R5.** Criterion A1 against the papers failed ([#91](../LAB_NOTEBOOK.md#s91)): on the public 10-agent circle ORCA arrived in 0 %,
AVOCADO in 71 %. Write "reproduces the safety, not the liveness, of the public example"; BB-PSO does reproduce tables 5 and 6. AVOCADO's
logged α includes passive neighbours at α = 1, so "mean α 0.91" does not prove adaptation. Unverified: in a jam both may solve the same LP.

**R6.** All see the same perception output; V15a's extra observation (own σ, localization age, track history) is part of the method.

**R7.** The R_B disc penalizes N13, which passes closer to walls (conservative). Per-episode counts ignore exposure: comparators are stopped
55 % of the time, so non-inferiority is weak safety evidence; safety comes from the framework (B1|M0: 18.8 % contacts). Report contacts per
moving robot-minute.

**R8.** Both frameworks were primary; "the comparison reported" was written after M15 failed. Amendments and multiplicity handling
are correct. Report both frameworks; write "p < 0.002, 4000-replicate limit" (p_holm 0.0015 is the floor); justify the 0.5 pp margin.

**R9.** Paired Δ real success in MN by number of robots (computed in this review):

| | N = 2 | N = 3 | N = 4 | GUI ×4 |
|---|---|---|---|---|
| V15a − ORCA | +19 pp | +35 pp | +40 pp | +61 pp |
| V15a − BBPSO | +7 pp [+4, +11] | +13 pp | +29 pp | +45 pp |

The aggregate depends on the cell mix (GUI ×4 weighs 20 %). Comparator failures are mostly jams, not slowness.

**R10.** V15a ≈ B1 in success (±2 pp). ΔP_ok is the training measure (reward `derecho_paso`), on conflicts detected after the fact (2947
vs 2956 across arms); add a P_ok defined in advance. Framing, in order: (1) the common framework, which also makes N13 safe; (2) N13 as a
platform-adapted reciprocal planner; (3) the RL policy as an on-board refinement of σ priorities at no detectable cost.

**R11.** N = 2–4, 4×4 m, v_max 0.20 and the scene generator used to build N13: its home ground. State the scope in the abstract.

**R12.** No frozen analysis script or randomization procedure for the `mrc_*` runs; r4 and G4 pending. r4 does not execute (0.09, ±1.05),
which BB-PSO sends in 53–80 % of ticks ([#128](../LAB_NOTEBOOK.md#s128)); unfixed, BBPSO is a lower bound.

## Package 2 physical runs

2–4 runs can show that every planner runs on board in the same framework and whether the predicted mechanism appears (148 M GUI ×4
in-place-turn fraction: V15a|MN median 0.09, p90 0.13; BBPSO|MN median 0.41, p10 0.27; ORCA|MN p10 0.42; no overlap). They cannot show
success differences (the clean order V15a 2/2, BBPSO 0/2 has probability ≈ 0.27 given simulated 0.67 and 0.22) or safety (0 contacts in
4 runs bounds the per-run rate at ≈ 53 %, 95 %).

**Design:** V15a|MN and BBPSO|MN, two runs each, ABBA order, opening arm drawn with a logged seed; robot↔corner assignment, σ plan, map and
battery threshold held equal. **Preconditions:** r4 fixed; G4 measured (cycles > 100 ms < 5 % with BBPSO+EN); analysis script hashed;
exact-scene predictions (B5) registered. **Metrics:** (M1) robots ≤ 0.25 m from goal per OptiTrack; (M2) fraction of ticks turning in
place (|v| < 0.02, |ω| ≥ 0.2); (M3) footprint contacts, minimum clearance; (M4) arrival time; (M5) `cero_por_edad`, dt p95, cycles
> 100 ms. Runs graded "consistent"/"discrepant" against B5 bands. Validity: robots arm within < 2 s, no "NO ARRANCA", `cero_por_edad`
≤ 2 %, exit check without `--forzar`; one repeat at most for an invalid run; an operator STOP is a valid failure; all runs reported.

## Proposed cheap analyses

New scripts in `despliegue_marco/post148/`. Reviewer's unmeasured estimate: tens of minutes at 600 episodes, hours for BB-PSO.

| | Analysis | Bank and n | Resolves |
|---|---|---|---|
| B1 ★ | ORCA, AVOCADO with the best `ajuste.json` configurations (T ≈ 1.04–1.13) and a variant with N13's radius (R_B = 0.18), in MN | choose on 147 M; confirm on 149 M, n = 600–2000 | R1 |
| B2 | Pre-registered retune in MN, primary criterion | 147 M tune; 149 M evaluation | R2 |
| B3 | B1\|MN without C1/C2; ORCA\|MN without C5n | 600 paired seeds | R3 |
| B4 | By-N table, arrival CDF, contacts per robot-minute, per-episode P_ok | `sim_148_primarios.json` | R7, R9, R10 |
| B5 | Exact physical scene, V15a\|MN and BBPSO\|MN | ~200 new seeds | physical predictions |
| B6 | AVOCADO α with reciprocal neighbours only | ~20 episodes | R5 |

## Proposed replacement wording

**Main result:**
> In simulation (4×4 m arena, 2–4 SWAN robots, 2000 paired episodes per arm), with perception, localization, arrival and a brake-only
> shield common to all methods (framework MN, defined as neutral before the study), N13 with the learned policy completed 73 % of
> episodes, against 38 % for NH-ORCA and DD-AVOCADO and 53 % for BB-PSO in their published configurations (+35, +35 and +21 pp; 97.5 %
> CI far from 0), with no more contacts (non-inferiority at 0.5 pp). With 2 robots the gap is +19 pp against NH-ORCA and +7 pp against
> BB-PSO.

**RL:**
> The success advantage comes from the N13 planner, not from the learned policy: without it (B1) success is the same (Δ = 0.000, 97.5 %
> CI [−0.021, +0.021]). The policy increases respect for the σ priority, its training measure (ΔP_ok +0.13 [0.10, 0.16]), and reduces
> arrival time by ~1 s, at no detectable cost in success or contacts.

Also: M15 shows a larger advantage (+54 pp) but fails contact non-inferiority (upper bound 0.76 pp > 0.5 pp); the bounded retune does not
establish well-tuned comparator performance; MN is neutral in inputs (criteria N1–N4), not in development, and costs the comparators
4–6 pp; the physical runs demonstrate deployment and mechanism only.

Final recommendation: read [REPORTE_MARCO_148.md](REPORTE_MARCO_148.md) start to end as an outside reader; after six audit rounds it
mixes pre-registered and post-hoc material in more places than are marked.
