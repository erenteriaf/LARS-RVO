# Package 2 (common framework): simulation study, bank 148 M

Pre-registration: [#129](../LAB_NOTEBOOK.md#s129) with amendments 1–3, the fixed n and the audit declarations, all written before
148 M was touched. Run on 8 Dec 2026. Code frozen in `resultados/hashes_estudio_148.sha256`, verified intact after the primaries.
0 episodes with errors.

**Cross-check of the results (phase 4): passed with conditions.** The key numbers were recomputed from the JSON files and match.
Conditions H1–H4 and recommendations H5–H8 are applied here. Analyses added by the audit are marked **sensitivity / exploratory (not
pre-registered)**; they were declared in the notebook before being run. The primary verdicts do not change.

## What was compared

All arms share the V15 framework: perception, belief pose, unknowns, arrival, plant, scenes and seeds, with episodes paired across arms.
Only the planner and the layers change.

| | |
|---|---|
| **Planners** | `V15a`: N13 + RL policy V15-α. `B1`: N13 without RL. `B1h`: N13 + hand-written α(σ) rule. `ORCA`, `AVOCADO`, `BBPSO`: literal configuration from the paper. |
| **Frameworks** | `M15`: V15 layers as is (E13 + C1, C2, C3, C5). `MN`: neutral layers (EN shield with physical margins that only brakes + neutral C5 on lack of progress). |

Cells: heterogeneous σ (600), extremes (600), equal (400), GUI Swap ×4 with extremes (400): 2000 episodes per arm.

**Primary measure, real success (`exito_real`):** all robots arrive, none has a contact, and each reached its TRUE goal, not only the believed one.
"V15a beats X in framework F" requires both: lower bound of the 97.5 % CI of Δ real success > 0 (Holm over 6), and upper bound of
Δcontacts (paired Newcombe, Bonferroni) ≤ +0.5 pp.

## Main result

Holm rejects in all six comparisons.

| framework | comparison | Δ real success [97.5 % CI] | Δ contacts [CI] | non-inferior (≤ 0.5 pp) | verdict |
|---|---|---|---|---|---|
| M15 | V15a − ORCA | **+0.541** [0.516, 0.568] | +0.25 pp [−0.14, +0.76] | no | **not shown** |
| M15 | V15a − AVOCADO | **+0.543** [0.517, 0.570] | +0.25 pp [−0.14, +0.76] | no | **not shown** |
| M15 | V15a − BBPSO | **+0.549** [0.524, 0.576] | +0.20 pp [−0.23, +0.72] | no | **not shown** |
| MN | V15a − ORCA | **+0.352** [0.327, 0.379] | +0.05 pp [−0.30, +0.44] | yes | **BEATS** |
| MN | V15a − AVOCADO | **+0.352** [0.326, 0.380] | +0.05 pp [−0.30, +0.44] | yes | **BEATS** |
| MN | V15a − BBPSO | **+0.206** [0.180, 0.232] | +0.05 pp [−0.30, +0.44] | yes | **BEATS** |

In the neutral framework V15a beats all three comparators under the full pre-registered rule. In M15 the success gap is larger (+0.54),
but contact non-inferiority at 0.5 pp is NOT shown: V15a had 5 contact episodes of 2000, the comparators 0–1. The margin reached is
≈ 0.8 pp and is reported as such; the contact definition was frozen before the data were seen, so the verdict stands.

**What "contact" measures (audit, H1).** Robot–robot contacts use the real oriented footprint (CAD polygon + 0.01 m). Contacts with
structure (walls, cubes) use the circumscribed disc R_B = 0.230 m of the v15 environment, which is conservative. Of V15a|M15's 5 contacts,
4 are with structure. The 18 structure-contact episodes in the M15 and MN primaries were re-run deterministically: the disc penetrates
0.0–12 mm, while the real footprint was outside in all 18 (≥ 5.6 mm, typically ~0.1 m) at the disc contact, which ends the episode.
Sensitivity (declared beforehand, not pre-registered): (a) counting robot–robot contacts only, M15 meets non-inferiority (upper bounds
0.44 / 0.44 / 0.39 pp; MN 0.35 pp); (b) with the footprint against structure, none of V15a's 4 structure contacts was a touch when the
episode ended. What would have happened had the episode continued is not observed. Meanwhile the comparators spend 55 % of the time
stopped in M15 and 62–67 % of their episodes time out.

### Per arm (2000 episodes each)

| arm | success (belief) | real success | robots arriving | contacts | restricted T (s) | timeout | P_ok |
|---|---|---|---|---|---|---|---|
| V15a\|M15 | 0.957 | **0.784** | 0.986 | 0.25 % | 29.3 | 4.1 % | 0.561 |
| B1\|M15 | 0.958 | **0.786** | 0.985 | 0.30 % | 30.4 | 4.0 % | 0.429 |
| B1h\|M15 | 0.955 | **0.780** | 0.985 | 0.30 % | 30.6 | 4.3 % | 0.509 |
| ORCA\|M15 | 0.367 | **0.242** | 0.458 | 0 | 72.0 | 63.3 % | 0.396 |
| AVOCADO\|M15 | 0.378 | **0.241** | 0.462 | 0 | 71.7 | 62.2 % | 0.404 |
| BBPSO\|M15 | 0.331 | **0.234** | 0.559 | 0.05 % | 73.3 | 67.0 % | 0.730 |
| V15a\|MN | 0.929 | **0.732** | 0.977 | 0.05 % | 32.1 | 7.0 % | 0.554 |
| B1\|MN | 0.939 | **0.732** | 0.980 | 0.10 % | 33.0 | 6.0 % | 0.424 |
| B1h\|MN | 0.932 | **0.729** | 0.978 | 0.15 % | 33.1 | 6.7 % | 0.488 |
| ORCA\|MN | 0.507 | **0.379** | 0.581 | 0 | 65.0 | 49.3 % | 0.382 |
| AVOCADO\|MN | 0.512 | **0.380** | 0.586 | 0 | 64.6 | 48.8 % | 0.378 |
| BBPSO\|MN | 0.711 | **0.525** | 0.797 | 0 | 57.6 | 28.9 % | 0.488 |

In-place-turn fraction, shield fraction and per-cell values are in `resultados/sim_148_primarios.analisis.json`. The belief-vs-real gap
(≈ 17–20 pp for N13 arms, 10–19 pp for comparators) is episodes where every robot "arrived" by its own localization but one was far from
its true goal: mostly shared localization, also each planner's approach and C3 arrival; not decomposed. ORCA/AVOCADO P_ok is descriptive,
since they ignore σ (declaration H10). By cell, the comparators collapse in the symmetric GUI ×4 swap (0.5–22 %) while the N13 arms stay
at 0.67–0.75.

## Secondary (descriptive, 97.5 % CI)

### No RL contribution to success is detected

| comparison | Δ real success | Δ contacts | Δ T (s) |
|---|---|---|---|
| V15a − B1 \| M15 | −0.002 [−0.021, +0.016] | −0.05 pp [−0.40, +0.30] | −1.1 [−1.5, −0.8] |
| V15a − B1 \| MN | +0.000 [−0.021, +0.021] | −0.05 pp [−0.25, +0.15] | −0.8 [−1.2, −0.5] |
| B1h − B1 \| M15 | −0.005 [−0.023, +0.013] | 0 | +0.1 |
| B1h − B1 \| MN | −0.003 [−0.024, +0.018] | +0.05 pp | +0.1 |

The CI excludes effects above ~2 pp; with no pre-registered equivalence margin this is absence of a difference, not equivalence. The
advantage over the comparators belongs to N13. The RL adds ~1 s less (≈ 3 %, CI excludes 0) and higher P_ok, the share of conflicts
resolved in favour of the higher σ, which is its training objective (CI by stratified episode resampling, added at the audit):

| comparison | ΔP_ok [97.5 % CI] | conflicts |
|---|---|---|
| V15a − B1 \| M15 | **+0.131** [+0.104, +0.158] | ~2950 |
| V15a − B1 \| MN | **+0.130** [+0.104, +0.156] | ~2950 |
| B1h − B1 \| M15 | +0.080 [+0.053, +0.105] | |
| B1h − B1 \| MN | +0.064 [+0.039, +0.088] | |

The learned policy beats the hand-written rule. BBPSO|M15 has higher P_ok (0.730) at 23 % success: it resolves few conflicts, but
"well". N13 without RL reproduces V15a's gaps: B1 − ORCA / AVOCADO / BBPSO = +0.543 / +0.545 / +0.551 (M15) and +0.352 / +0.352 /
+0.206 (MN), all CIs far from 0.

### Framework sensitivity (arm|M15 − arm|MN)

| arm | Δ real success | Δ T (s) |
|---|---|---|
| V15a | +0.052 [+0.031, +0.073] | −2.8 |
| B1 | +0.054 [+0.035, +0.074] | −2.5 |
| B1h | +0.052 [+0.032, +0.072] | −2.5 |
| ORCA | −0.137 [−0.158, −0.116] | +7.0 |
| AVOCADO | −0.139 [−0.160, −0.117] | +7.1 |
| BBPSO | −0.291 [−0.316, −0.266] | +15.7 |

M15, whose layers were built with N13, favours N13 (+5 pp). MN favours the comparators (+14 to +29 pp) but changes two things at once,
which the study does not separate: it removes C1 (v_min) and C2 (anti-reversal) and adds the neutral C5. In M15, C2 (designed against
N13's hesitation) cancels turns ~5.7 times more often for the comparators (2.06–2.14 M vs 0.37–0.39 M over 2000 episodes); in MN, C5n
fires ~7 times per episode for ORCA/AVOCADO and < 1 for N13. MN is neutral by design (criteria fixed before the study, blind to the
planner) and was not chosen by outcome; both frameworks were primary. In the one more favourable to the comparators (MN) the gap is
+21 to +35 pp.

### Secondary arms (600 episodes, paired with the first 180/180/120/120 of each cell)

This subset is harder than the full set (every arm drops 1–4 pp; V15a|MN 0.705 vs 0.732, ORCA|MN 0.342 vs 0.379), so _R (retuned) and
M0 (no layers) arms are always compared paired on these 600 seeds. All _R arms have 0 contacts.

| comparison (Δ real success) | M15 | MN |
|---|---|---|
| ORCA_R − ORCA | −0.035 [−0.070, +0.000] | −0.015 [−0.052, +0.022] (tie) |
| AVOCADO_R − AVOCADO | **+0.100** [+0.065, +0.135] | **+0.067** [+0.028, +0.108] |
| BBPSO_R − BBPSO | **−0.173** [−0.212, −0.135] | **−0.053** [−0.097, −0.008] |
| V15a − ORCA_R | +0.558 [0.510, 0.605] | +0.378 [0.328, 0.427] |
| V15a − AVOCADO_R | +0.437 [0.388, 0.483] | +0.282 [0.233, 0.328] |
| V15a − BBPSO_R | +0.692 [0.647, 0.735] | +0.252 [0.203, 0.300] |

Retuning does not close the gap. **MN vs pure (M0):**

| planner | Δ real success (MN − M0) | Δ contacts |
|---|---|---|
| B1 | +0.008 [−0.035, +0.050] | **−18.7 pp** [−22.3, −15.2] |
| ORCA | −0.063 [−0.102, −0.025] | −0.17 pp |
| AVOCADO | −0.045 [−0.080, −0.010] | −0.17 pp |
| BBPSO | −0.057 [−0.102, −0.013] | **−19.3 pp** [−23.0, −16.0] |

MN costs the comparators 4–6 pp of success (EN braking and C5n not separated) and removes almost all contacts of the planners that
collide without a shield (B1|M0 18.8 %, BBPSO|M0 19.3 %). Pure ORCA and AVOCADO rarely collide (0.17 %), probably because their velocity
constraint already avoids close approaches.

**Exploratory (NOT pre-registered, n = 600).** The comparators do better pure than in either primary framework. V15a|MN − X|M0:
ORCA +0.300 [0.247, 0.350], AVOCADO +0.303 [0.253, 0.353], BBPSO +0.142 [0.095, 0.190] (BBPSO|M0 has 19.3 % contacts, V15a|MN 0 %).
Consistent with the primary result; not part of the pre-registered inference.

## Contacts by mechanism (deterministic re-run with traces, audit declaration 4)

Structure contacts (R_B disc) in the primaries: V15a|M15 4, B1|M15 4, B1h|M15 4, V15a|MN 1, B1|MN 2, B1h|MN 3; with the real footprint
none is a touch. Robot–robot: V15a|M15 1 (planner turn), B1|M15 2 (one C5 turn, one planner turn), B1h|M15 2 (C5 turn), BBPSO|M15 1
(planner turn); 0 in MN, none attributed to C5n. Every robot–robot contact in M15 happens while turning in place, the gap named in
declaration 1. Secondary arms: B1|M0 113 contact episodes (89 structure, 15 approach, 9 planner turn); BBPSO|M0 116 (87 planner turn,
25 approach, 4 structure); ORCA|M0 and AVOCADO|M0 1 each, by approach. Without a shield BB-PSO collides mostly turning in place (its
particles propose turns without translation); N13 mostly with structure.

## Answer: does the LARS package beat the prior methods?

1. **Everything equal except the planner** (MN): V15a beats ORCA, AVOCADO and BB-PSO by +35, +35 and +21 pp of real success with no more
   contacts, meeting the full pre-registered rule. This is the comparison reported.
2. **With the V15 layers** (M15): the gap is larger (+54 pp) but formally "not shown"; V15a's 0.25 % contacts (4 of 5 with structure)
   fail the 0.5 pp margin, while the comparators time out in 62–67 % of episodes. Counting robot–robot only, or the footprint against
   structure, it would pass (not pre-registered).
3. **The advantage does not come from the RL.** B1 matches V15a's success in both frameworks (CI ±2 pp). The RL adds ~1 s and more
   respect for σ (ΔP_ok +0.13 [+0.10, +0.16]). Proposed wording: "the N13 planner inside the V15 framework beats the comparators; no
   effect of the learned policy on success is detected, and it improves time and respect for σ".

## Declared limitations (written before looking at 148 M)

1. No shield (E13 or EN) protects against in-place turns once two robots are inside the margin: both model the own body as a disc. The
   C5n turn is not watched either.
2. A ~0.4 s start-up blindness (track confirmation) leaves configurations starting closer than ~0.6 m outside the guarantee.
3. ε_quieta = 0 comes from the calibration rule, not a safety proof: the calibration did not discriminate.
4. MN contacts are classified by mechanism; a contact during the C5n turn would be attributed to the framework. None occurred.

## Limitations

- V15a runs out of distribution in MN (trained with M15 layers) and still does not lose to B1|MN.
- The comparators' literal configuration is the paper's, for robots of another size and dynamics; retuned "_R" arms are secondary.
- Simulation only. The package 2 physical runs ("a couple of runs") are a descriptive demonstration.
- Shared localization explains most of the 10–20 pp of episodes that "arrive" without truly arriving; per-arm variation not decomposed.
- ORCA and AVOCADO give almost identical aggregates, but this is not a configuration error: ORCA has α ≡ 0.5 throughout, while AVOCADO's
  mean α is 0.91 (M15) / 0.94 (MN), range 0.66–0.99. Arrival times are identical in 867 episodes (M15) and 730 (MN), mostly episodes
  where no robot arrives in either arm (784 / 546), the rest probably without interaction.
- Structure contact in the v15 environment uses the R_B disc, not the footprint (conservative).

## Files

In `despliegue_marco/resultados/`: episodes `sim_148_primarios.json`, `sim_148_secundarios.json`; analysis `*.analisis.json`,
`sim_148_primarios.analisis.out`; power `sim_148_primarios.potencia.json`; contacts `*.contactos.json`; figures `fig1_exito.png` …
`fig6_secundarios.png`; audit (sensitivity / exploratory) `sim_148_post_auditoria.json` / `.out`,
`sim_148_primarios.huella_estructura.json`. Audit scripts in `despliegue_marco/post148/`: `extra.py`, `huella_estructura.py`,
`fig6_pareado.py`. `sim_148_secundarios.analisis.json` was computed on the union of both episode files so that secondary arms pair with
the primaries on the same seeds, as pre-registered. `fig6` was redone (audit, H2): all bars use the paired 600 subset.
