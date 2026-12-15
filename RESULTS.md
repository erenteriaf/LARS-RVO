# LARS-RVO — Final results

Emiliano Rafael Renteria Flores · Tecnológico de Monterrey · December 2026

LARS learns how much of each collision-avoidance manoeuvre a robot takes on (its responsibility share α in reciprocal velocity
obstacles), given a private priority σ. The deployed controller, V15a, is the hand-designed RVO planner N13, whose α a trained
recurrent policy chooses at every tick, followed by safety and anti-oscillation layers. We compare it with three established
collision-avoidance methods: NH-ORCA, DD-AVOCADO and BB-PSO + RVO.

**Evidence levels.** The simulation primaries in section 1 and the earlier V15 test cited in section 2 are preregistered and
confirmatory. The decomposition in section 2 (N13 without the policy against V15a and the other methods) is a descriptive
secondary analysis. The physical series is descriptive by protocol (5–6 runs per method in the main set); its intervals and
p-values were computed after seeing the data and are exploratory.

## Summary

1. **In simulation, V15a beats the three established methods in success by 3.4–5.0 points.** The gain comes almost entirely from
   symmetric four-robot swaps.
2. **The gain in success comes from the hand-designed planner, not from learning.** N13 without the policy is as successful as
   V15a (−0.4 points). What learning adds is the order of passage: the higher-priority robot passes first 10.8 points more often.
3. **In the arena, V15a arrived fastest and moved with far less oscillation.** It reversed its turning direction 1.3 times per
   minute, against 9–27 for the other methods. With 5–6 runs per method, the series does not rank arrival times with confidence.
4. **The methods fail in opposite ways.** ORCA locked all four robots in the centre for about 100 s, then always recovered.
   V15a never locked as a group, but once left one robot stuck beside a wall, never to recover.

## 1. Simulation: each method in its native frame (149 M seeds, 2000 episodes per method)

| method | real success | episodes with contact |
|---|---|---|
| V15a (own layers) | **0.754** | 0.45 % |
| NH-ORCA, tuned, no shield | 0.719 | 1.05 % |
| DD-AVOCADO, tuned, no shield | 0.705 | 0.90 % |
| BB-PSO + RVO, tuned, no shield | 0.720 | 5.35 % |

V15a minus each method, with paired bootstrap 97.5 % intervals and Holm correction: +3.5 [+1.1, +5.9] against ORCA,
+5.0 [+2.5, +7.3] against AVOCADO, and +3.4 [+1.3, +5.8] against BB-PSO. V15a is non-inferior in contacts to all three.

Two qualifications:

- **The advantage depends on the scenario.** In symmetric four-robot swaps V15a gains 11–18 points; in mixes of 2–3 robots, about
  0. The arena used the swap.
- **None of the three methods passed the physical safety gate without a shield** (contacts ≤ 0.5 %). In the arena they therefore
  ran behind the neutral shield EN, where they make 0–0.10 % contacts and reach 0.65–0.67 real success.

Source: [#133](theory_sim/LAB_NOTEBOOK.md#s133), [`REPORTE_M3.md`](theory_sim/despliegue_marco3/REPORTE_M3.md).

## 2. What learning contributes (149 M, neutral frame; descriptive)

| comparison | real success | order of passage P_ok |
|---|---|---|
| N13 without the policy − the established methods | +5.7 to +8.1 points | — |
| V15a − N13 without the policy | −0.4 [−2.5, +1.6] | **+10.8 [+8.2, +13.4]** |

P_ok is the fraction of conflicts between robots whose priorities differ by at least 0.5 in which the higher-priority robot
passes first. In the earlier preregistered V15 test (banks 143 M and 144 M), the learned α also beat the same planner with α set
by a hand rule: P_ok 0.548 on both banks, against 0.489 and 0.507. It was 3–4 % faster, with the same contact rate (0.28 %), and
its oscillation in the sent command stayed within the preregistered limit.

**Reading.** The hand-designed planner carries the navigation performance; learning resolves who yields.

Source: [`REPORTE_B12_149.md`](theory_sim/despliegue_marco/REPORTE_B12_149.md), [#121](theory_sim/LAB_NOTEBOOK.md#s121).

## 3. Arena: final physical series (11 Dec 2026)

Four robots swap diagonal corners, with each method in interleaved blocks and alternating direction. The comparison methods are
tuned and run behind the shield. The main set holds every run in which all four robots got the start signal and none had a
hardware failure (22 runs).

| | V15a | NH-ORCA | DD-AVOCADO | BB-PSO |
|---|---|---|---|---|
| runs | 6 | 6 | 5 | 5 |
| robots ending ≤ 0.25 m from goal | 21/24 | 23/24 | 19/20 | 18/20 |
| robots ≤ 0.25 m from goal at 90 s | 20/24 | 15/24 | 19/20 | 16/20 |
| mean arrival per robot, capped at 90 s | **43.6 s** | 64.1 s | 52.7 s | 56.1 s |
| turning reversals per minute | **1.3** | 13.0 | 8.9 | 27.3 |
| path length / straight line (median) | **1.22** | 1.34 | 1.39 | 1.84 |
| runs with contact | 1 | 0 | 0 | 0 |
| control tick, p95 | 57 ms | 58 ms | 58 ms | 131 ms |

Goal distances come from OptiTrack. Arrival times come from the on-board arrival declaration, measured from arming. For two
robots (one NH-ORCA, one DD-AVOCADO) that declaration came after 90 s although OptiTrack had them within 0.25 m by then, so the
figure counts them as not arrived within 90 s.

![Arrival time per robot and planner](theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/figs/arrival_by_planner.png)

**Arrival time.** V15a's mean arrival is 20.5 s shorter than ORCA's [−41.7, +1.8], 9.1 s shorter than AVOCADO's [−25.4, +9.1]
and 12.4 s shorter than BB-PSO's [−25.8, +2.9]. These are 95 % intervals from resampling runs. V15a is faster than ORCA on all
four physical robots, but no interval excludes zero.

**Oscillation.** The difference in turning reversals is the largest and most stable in the series (permutation p = 0.002–0.003
against each method). It does not come from learning. V15a's planner output, before its output layers, reverses 15.8 times per
minute, as often as the established methods (10.7–36.7). Its hand-designed anti-reversal layer filters it out.

**Simulation as a predictor.** Excluding the first run, in which two robots locked face to face, V15a's mean arrival is 37 s
against 35 s simulated. For ORCA and BB-PSO the simulation also lands within 3 s; AVOCADO did about 11 s better in the arena than
predicted.

**How each method failed.**

| failure | V15a | NH-ORCA | DD-AVOCADO | BB-PSO |
|---|---|---|---|---|
| all four robots held near the centre 80–120 s, then arrive | — | 2 runs | — | — |
| one robot stuck, never recovers (operator stop) | 1 (beside a wall, goal behind it) | — | — | — |
| two robots locked face to face, with contact (operator stop) | 1 | — | — | — |
| orbit near the goal (operator stop) | — | — | — | 1 |
| localization: on-board estimate says arrived, OptiTrack does not | — | 1 | 1 | 1 |

In the stuck case, r2 stayed 0.56–0.74 m from its goal for the last 142 s of the run. N13 asked to advance in 39 % of ticks and
to turn at full rate (±1.2 rad/s) in 38 %. The output layers cancelled almost all of it: the minimum-speed rule, which defers to
the shield, zeroed the advance 411 times, and the anti-reversal rule zeroed the turn 367 times. Only 3 % of sent commands moved
the robot forward. In the last 30 s N13 itself output zero. The learned α varied between 0.16 and 0.72 without effect. The
layers that make V15a smooth and safe also produced its only unrecoverable failure.

The three localization failures occurred with the established methods and none with V15a. We cannot tell from three cases
whether oscillating turns degrade the scan matching.

Sources: [`metricas.json`](theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json),
[`comparacion_metodos.json`](theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/comparacion_metodos.json),
[`comparar_metodos_20261211.py`](theory_sim/despliegue_marco3/analisis/comparar_metodos_20261211.py). The script reads the raw
on-board logs, which are not in the repository; `comparacion_metodos.json` is its output, and the figure
([`figura_llegadas_20261211.py`](theory_sim/despliegue_marco3/analisis/figura_llegadas_20261211.py)) is drawn from that file.

## 4. Conclusions

1. **LARS works as designed on real robots.** Four robots without communication crossed the arena, and the controller ran fully on
   board. In the arena, V15a was the fastest and the smoothest of four methods.
2. **Learning added a specific capability, not overall performance.** The learned responsibility share decides who yields: the
   higher-priority robot passes first about 11 points more often. Success and smoothness come from the hand-designed planner and
   its layers. Learning complements the established method; it does not replace it.
3. **The trade-off is between collective slowness and rare individual dead ends.** The established methods lock as a group and
   recover through noise. V15a avoids group locks, but can strand a single robot in a case its layers did not anticipate. One case
   is not enough to estimate how often this happens.
4. **The training simulator predicts V15a's arrival time in the arena within a few seconds.** This supports using it to
   evaluate, not only to train.

**Next step (not tested).** Detect a robot that makes no progress far from its goal, and in that case release the
minimum-speed and anti-reversal rules and turn towards the goal. This targets the one failure the established methods do not have.

## 5. Limitations

- One physical scenario, the symmetric four-robot swap, which is the most favourable to V15a in simulation.
- 5–6 runs per method; 12 contrasts with no multiple-comparison correction. The physical comparison is descriptive.
- OptiTrack orientation was reliable for only 30 of 88 robot-runs. Contact and arrival use OptiTrack position, which agrees with
  the on-board estimate to 0.13 m or less in 90 % of robot-runs.
- The operator stopped three runs and repositioned robots by hand between runs.
