# Read-only verification of the V14 deployment (15 Nov 2026)

**Verdict: READY WITH CONDITIONS.** The core (exact parity in nominal, alfa and mov), the watchdogs and the relay work offline.
Before RL or paired runs, 3 small faults must be fixed (F1–F3) and 2 checks added to PF-1 (F4, F5). PF-1 and single-robot
`nominal` runs (a)–(c) can proceed as is, provided the manual id and heading protocol is followed.

Read-only cross-check. Everything ran offline on the laptop, without robots, network, ROS or Docker. No project
file was modified except this report; `resultados/paridad.json` and `resultados/repeticion_*.json` were not overwritten (module
functions were called without their `main`).

## The 10 checks

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Correct policies | **OK** (F3) | Both `politica_seleccionada.npz` match `politica_seed2.npz` and the `actor` of `{alfa,mov}/B/seed2/chk.pt` tensor by tensor (42 tensors, difference 0). sha256: alfa `e6f56ed1…`, mov `50f9ae79…`. Mismatched mode/policy raises ValueError. The checkpoint normalizes returns only, so NumPy inference without a normalizer is correct. |
| 2 | Parity | **OK** | 4 seeds × 5 configurations, 4052 ticks, command and observation difference 0.0. Parity does NOT cover per-ray pose, T_BL = π, OptiTrack extrapolation, arrival, watchdogs, the TCP loop or clock conversion; these were reviewed separately (Section 2). |
| 3 | Per-tick chain | **OK** | `nucleo_v14.py:272-353` follows perception → N13 → obs 113 → policy → commit → clipped ũ → slope → Q → E13, as `entorno.step`. σ enters only through `obs[112]` and `N13.sigma` (α(σ) = 0.5 + 0.5·(0.5 − σ): 0.65 / 0.5 / 0.35 for σ = 0.2 / 0.5 / 0.8). The core rejects explicit `V13B_*` and `V13B_PERFIL=orig`. |
| 4 | Safety | **OK with faults** (F1, F6, F7) | A 1.5 s cut of OptiTrack, LIDAR or odometry stops non-zero output after 0.31 / 0.33 / 0.31 s. The STOP file (`ALTO`) works. The relay is a literal copy of v12d and publishes non-zero only when ARMED, with command ≤ 0.25 s and obs ≤ 0.6 s old. Faults: a NaN heading yields (0, −1.2) without stopping (F1); odometry jumps are not detected (F6); `pkill -INT` does not reach controllers launched by `lanzar_par_ot.sh` (F7). |
| 5 | Frames and units | **OK / NOT VERIFIABLE** (F5) | OptiTrack heading is Z-up with the same formula everywhere. Heading offsets +121.75 / −118.41° (`d012.pkl`). **Ids confirmed from data:** body 15 speed correlates 0.982 with robot1 odometry (0.363 with robot2), body 14 0.973 with robot2. T_BL from the static TF (5° tolerance). Not verified: sign of ω on the robot and LaserScan ray time order (F5). |
| 6 | Topics and start-up | **OK** | Relay defaults to `/robotN/{scan,odom,tf,tf_static,cmd_vel}`; robot1 uses `--odom-topic /odom --cmd-topic /cmd_vel`. A v14 relay with `vmax` 0.31 is rejected; a v14 client against a v12d relay fails at handshake. The v14 relay arms any client that declares no version; acceptable because the controllers check it. |
| 7 | Arguments | **OK, minor faults** (F8) | Rejected: `--v_max` 0.31, 0, nan; `--sigma` 1.2, nan; `--wmax` ≠ 1.2; mov without `--politica`; malformed goals; robot3 without `--cuerpo-ot`. Wrongly accepted: `--desfase-rumbo nan` (F1), `--meta 1e9,0` (F8), unknown robot with `--cuerpo-ot` but no `--puerto-ot` (later TypeError). |
| 8 | Offline replay (mov) | **OK** | 0 exceptions, 0 commands outside [0, 0.20] × [−1.2, 1.2], compute ≤ 7.7 ms per tick. Note: mov's proposed ω is saturated at 1.2 rad/s half of the time, and the shield intervenes in 14–43 % of ticks. |
| 9 | Arena protocol | **FAIL (documentation)** (F2, F3, F4, F9) | Has PF-1 before RL, id check, 0.20 first, the 10 cm push and abort criteria. Missing: the V14-M step, per-robot `--desfase-rumbo`/`--cuerpo-ot` in `lanzar_par_ot.sh`, ω sign and ray order checks at 1.2 rad/s, ALTO roles, a plan if PF-1 fails at 0.20, and relay restart between `--vmax 0.30` and 0.20. |
| 10 | Open risks | see Section 4 | |

## 1. Faults and proposed fixes

### Blocking for RL and paired runs (d)–(f); small changes

**F1. A non-finite OptiTrack heading produces a NON-ZERO command without any stop.** `enlace.py:302-304` validates only
position, not the quaternion; `controlador_v14.py:98-101` accepts `--desfase-rumbo nan`; `nucleo_v14.py:284-291` and `368`
check finiteness only on the shield OUTPUT, and the NaN is lost on the way (`max(0.0, nan)` = 0.0). With pose `(0, 0, nan)` the
core sends **(0.0, −1.2)** every tick with `motivos = []`: turning in place at maximum ω indefinitely. Fix: (a) in
`ReceptorOT._bucle`, reject frames with a non-finite quaternion, |‖q‖ − 1| > 0.05 or tilt > 10° (this also catches Motive in
Y-up); (b) require a finite `--desfase-rumbo` in [−180, 180]; (c) in `ControladorV14.paso`, treat non-finite `bel`, `od` or `tw`
as `sin_pose`/`no_finito`.

**F2. `lanzar_par_ot.sh` cannot pass per-robot values.** Extra arguments (`"$@"`, lines 24-28) go to BOTH controllers, so a
recalibrated heading offset or id cannot be set per robot, and `-- --cuerpo-ot 15` makes **both controllers follow the same
body**. Fix: variables `CUERPO_R1`/`CUERPO_R2` and `RUMBO_R1`/`RUMBO_R2` passed as `--cuerpo-ot`/`--desfase-rumbo`; reject
`CUERPO_R1 == CUERPO_R2` and those flags inside `"$@"`.

**F3. V14-M is not integrated in the package or the protocol.** `controlador_v14.py:38` defines only `POLITICA_ALFA`, mov
requires `--politica`, the protocol has no mov step, and no policy is compared with an expected sha. Fix: add
`POLITICA_MOV = RAIZ/'rl/results/v14/mov/politica_seleccionada.npz'`; add
`SHA_ESPERADO = {'alfa': 'e6f56ed1525daf9b3397a45d2cfcc5d9c7d31ac5bb1302e884c3383d612d017d',
'mov': '50f9ae790c20f1058fd6cd9f132306290719a7623fa92e72d6cc97902b91f3a8'}` and refuse to start on mismatch; add step (f) mov to
the README. Until then the working command (relative to `despliegue_v14/`) is
`./lanzar_par_ot.sh mov 0.20 X2,Y2 X1,Y1 0.5 0.5 -- --politica ../rl/results/v14/mov/politica_seleccionada.npz`.

### Conditions before (d)/(e)/(f)

**F4. The sign of ω is not checked explicitly.** `analizar_frenado.py:52` multiplies odometry ω by `copysign(1, ref)`; a robot
turning the wrong way gives `t10 = None` and overshoot ≈ −2 but no "SIGN INVERTED". Fix: report `signo_odom_ok` and `signo_ot_ok`
and require both in PF-1.

**F5. Ray time order is assumed, not verified.** `nucleo_v14.py:152-154` (`t_s + i·ti`) assumes ray index grows with time from
the stamp. RPLIDAR drivers reorder and invert by angle, so the real order may be reversed, in which case de-skewing DOUBLES the
distortion: ±ω·T ≈ ±0.17 rad at the ends at 1.2 rad/s, about 17 cm at 1 m (training used a residual of N(0, 0.02·|ω|),
`v13b/mundo.py:312`). A test on `par_ot_213317` was inconclusive because v12d turned at ≤ 0.4 rad/s ("forward" won 66/146 and
96/190 scans against 56/146 and 54/190 "reversed", mm differences). Fix: repeat with `prueba_frenado` logs from the PF-1 turn at
1.2 rad/s; if "reversed" wins, add an order parameter (`t_s + (n−1−i)·ti`) in `poses_rayos`.

**F6. Odometry jumps or resets are not detected** (`controlador_v14.py:184-191`, `nucleo_v14.py:115-123`). If the micro-ROS
agent or the motor board restarts, structure memory and tracks in the odometry frame are displaced. Fix: in `_odom`, if
‖Δp‖ > |v|·Δt + 0.05 m or |Δθ| > |ω|·Δt + 5°, `enclavar('FALLO', 'salto de odometría')`.

**F7. `alto.sh` does not reach paired controllers by SIGINT.** Background processes of a non-interactive shell inherit SIGINT
ignored (`SIG_IGN` confirmed), so `pkill -INT` (`alto.sh:11`) does nothing. Mitigated today because `alto.sh:8` writes the ALTO
file first, read every tick (≤ 0.1 s), and the relay latches on its ALTO port. Fix: install `signal.signal(signal.SIGINT,
on_term)` in `controlador_v14.main` or use `pkill -TERM`.

**F8. No geofence or goal bounds.** `controlador_v14.py:76-82` accepts any finite goal; a typo such as `12,0` for `1.2,0` sends
the robot into the wall, protected only by the shield. Fix: require |x|, |y| ≤ arena limit (e.g. 2.0 m) and ALTO if the
OptiTrack pose leaves the arena rectangle minus 0.3 m.

**F9. Missing operational steps in the README:** who presses each ALTO (one person with `alto.sh`, one per robot on the physical
cut-off or `robot_gui /api/stop`, one watching the status line); restart relays when changing `--vmax` between PF-1 (0.30) and
(c) (0.20); fall back to v_max 0.13 (`V_MAX_BAJA`, also trained) if PF-1 fails at 0.20; recalibrate the heading offset daily
against +121.75 / −118.41° (needs F2); check z ≈ 0.14 m in `ot_difusor.py` output (Motive still Z-up).

### Minor

- `prueba_frenado.py:56,98` uses a fixed `--laser-yaw` instead of the TF; low risk, but should read the static TF.
- `controlador_v14.py:145-146` only WARNS if v13b differs from the frozen protocol; it should refuse to arm.
- `controlador_v14.py:280-281`: before ARMED, the GRU and N13 state advance with `u_env = 0` and `u_N ≠ 0`; probably harmless,
  but `ctl.pol.reiniciar()` on arming would remove it.
- `nucleo_relevo.py:365-388`: the relay does not check the client version (mitigated by the controllers).
- The real scan has n = 360 with `da` = 2π/359 (sim 2π/360): ~0.5° error at half turn, negligible.
- `Observer_GUI/optitrack/natnet_cliente.py:5`: the docstring ("swan01 id 14, swan02 id 15") contradicts the data (robot1 = 15,
  robot2 = 14).
- Running `prueba_paridad`/`repeticion` as in the README overwrites `resultados/*.json`.

## 2. What parity does not cover, reviewed separately

- **Per-ray pose** (`HistorialOdom.poses_en`) interpolates across gaps ≤ 0.15 s and extrapolates on an arc; correct.
- **OptiTrack** is stamped with the laptop's monotonic clock on receipt (`ot_difusor.py:363`), the controller's clock; Motive
  latency (tens of ms) is not subtracted. Extrapolation is bounded by the 0.3 s watchdog; invalid frames let the pose expire.
- **Arrival:** d ≤ 0.15 m with |v_odom| < 0.02, latched; then zero command and `stop` with ACK.
- **Watchdogs:** in the replay, LIDAR age by stamp is p50 0.29–0.30 s, p95 0.36–0.37 s, max 0.56–0.80 s against a 0.5 s threshold
  (1–4 pauses in 130 s). The margin is only ~0.2 s; a mis-measured `--desfase-reloj` would cause frequent stops.
- **Clocks:** an offset error shifts odometry and scan equally, so per-ray alignment holds; only absolute age shifts.

## 3. Tests run (offline)

Besides the results in the table above: TCP smoke tests (nominal, `--alto --modo alfa`, `--frenado recta`, `--frenado giro`)
passed and the braking test recovered a heading offset of 121.74° (true 121.75°); in the TCP mov test with sensor cuts the longest
tick was 10 ms.

## 4. Open risks, by severity

1. **Wrong OptiTrack body or heading offset.** No automatic check compares OptiTrack heading with odometry rotation or direction
   of motion; only the manual 10 cm push. Proposal: after 0.3 m or 30° from arming, FAIL if they differ by > 20°.
2. **ω at 1.2 rad/s never measured on the robot** (F4, F5). V14-M proposes |ω| = 1.2 half of the time; v12d never exceeded
   0.4 rad/s.
3. **V14-M behaviour:** 10.4 reversals/min in validation against 1.6 for nominal, J_σ/B1 0.68; the oscillation the author asked
   to reduce. A decision (author) is needed before the session.
4. Odometry reset mid-run (F6).
5. Non-finite inputs (F1): low probability, trivial fix.
6. LIDAR watchdog margin: measure the clock offset daily.
7. Static phantoms (~2.5 tracks per tick on robot1).
8. No ALTO roles (F7).
9. **The motor board's 500 ms command watchdog (not verified here)** is the last barrier, with the physical cut-off, if the relay
   dies.

## 5. Not verifiable without hardware

Sign of ω and response at 0.6 and 1.2 rad/s; braking distance against v·0.55 (PF-1); real ray order (F5); the motor board's
watchdog and a single `/cmd_vel` publisher; Motive Z-up with bodies 15/14 and current heading offsets; each robot's clock offset;
DDS transport with `PEERS`; the Humble relay in its container; detection of the other robot by distance (PF-2) and the real
phantom rate with moving robots.
