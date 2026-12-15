# Addendum to the frozen physical protocol (26 Nov 2026, before the first run)

`PROTOCOLO_FISICO.md` ([#113](../LAB_NOTEBOOK.md#s113)) is unchanged. After a mathematical audit
([#116](../LAB_NOTEBOOK.md#s116)/[#117](../LAB_NOTEBOOK.md#s117)) this addendum adds declarations to its section 10. The session
moved from 24 Nov but keeps the table `default_rng(20261124)`. NH-ORCA, AVOCADO (public `src/Agent.cpp`), BB-PSO and DD-AVOCADO
(Robotics 15(4):72) were checked equation by equation against their sources and match.

1. **Rectangular P_AHV** for ORCA, AVOCADO and BB-PSO's D8 wrapper (DD-AVOCADO's choice; 64–68 % of the polygon). With the
   polygon (200 ep.) ORCA/AVOCADO get worse and BBPSOL improves 4.5 points (51.5 → 56 %), below the pre-registered threshold of
   5: the rectangle stays.
2. **ORCAL uses DD-AVOCADO's values** (ε 0.10, T 0.35 s, τ 2.5 s) instead of NH-ORCA's (E 0.01 m, τ 7 s), so ORCA vs AVOCADO
   isolates the opinion term.
3. **Static obstacles:** fixed half-plane v·n ≤ (‖q‖ − R)/τ_obst per 10° sector, more conservative than the paper's ORCA line.
4. **AVOCADO:** still tracks get share 1; observers dropped after 5 s; neighbour velocities from the LIDAR tracker; noise
   σ = 1e-4.
5. **Perception handicap for all three comparators** (LIDAR tracker instead of exact state, [#118](../LAB_NOTEBOOK.md#s118)–[#119](../LAB_NOTEBOOK.md#s119)).
   With exact state in simulation, ORCAL goes 39 % → 48.5 % success, AVOCADOL 39.5 % → 48.5 %, BBPSOL 51.5 % → 50 %, and all
   contacts drop to 0; nominal V14 drops 75 % → 64.5 %.
6. **DD-AVOCADO differences:** OCA reference = current velocity, as in the authors' code (the text's preferred velocity
   collides even at α = ½, [#90](../LAB_NOTEBOOK.md#s90)); 10 Hz for all arms instead of 0.05 s; LIDAR instead of motion capture;
   SWAN limits (v_max 0.20 m/s, ω_max 1.2 rad/s) with the same ε_max and T.
7. **27 Nov, three robots and V15-α** ([#122](../LAB_NOTEBOOK.md#s122)): with r2 disabled, runs use r1, r3, r4
   (`plan_comparacion_{ida,regreso}_3r.json`, `export SWAN_ROBOTS=1,3,4`), reported separately. V15-α enters under section 8
   ([#121](../LAB_NOTEBOOK.md#s121)); draw `default_rng(20261126)`: B1 k1, B2 k9, B3 k2, B4 k1.
