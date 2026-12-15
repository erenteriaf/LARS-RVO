# LARS-RVO

*Learned Adaptive Responsibility Sharing for Reciprocal Velocity Obstacles*

Four differential-drive robots cross an arena without communicating with each other. A reinforcement-learning policy, running
on board each robot, decides how much of each avoidance manoeuvre the robot takes on, given a private priority.

Integrative project, Multi-Robot Systems, Tecnológico de Monterrey, 2026. Author: Emiliano Rafael Renteria Flores.

<p align="center"><a href="media/arena_robots.mp4"><img src="media/arena_robots.gif" alt="Four robots crossing the arena" width="100%"></a></p>

<p align="center"><em>The four robots in the arena (real time; click for the video).</em></p>

<p align="center"><img src="media/arena_final_series.gif" alt="Final physical series replayed from OptiTrack"></p>

<p align="center"><em>Final physical series, 11 Dec 2026: one run per planner in the same scenario, replayed from OptiTrack at 4× speed. Each robot crosses to the opposite corner; colour is its priority σ.</em></p>

## Problem

The robots are four Manchester Robotics differential-drive platforms ([manchester-robotics.com](https://manchester-robotics.com)),
each with a Jetson Nano 2GB and an RPLIDAR A1. Each robot knows only its LIDAR scan, its odometry, a fixed map of the arena, its goal and
its priority σ ∈ [0, 1]. No robot receives data from another, directly or through the laptop. When two paths cross, the robot with the
higher σ should pass first, without contact and without deadlock, in a 3.94 m arena.

## Method

1. **Nominal planner N13.** Turns LIDAR tracks into ORCA velocity constraints, solves the RVO2 linear program and maps the
   result to a nonholonomic command.
2. **MAPPO policy with a recurrent network.** Adjusts α, the share of each avoidance the robot takes on, from σ and what it
   perceives. V14 trains it on top of N13. V15 trains it with the deployment layers inside the environment and learns the
   right of way without a hand-written rule.
3. **Deployment layers.** Safety shield, deadlock release and arrival by estimated pose.
4. **On-board execution.** The whole loop runs on each robot's Jetson Nano; the laptop only starts the runs and measures.

<p align="center"><img src="media/sim_v15_vs_n13.gif" alt="V15 against N13 without the policy"></p>

<p align="center"><em>The same four-robot scenario (seed 149 000 208) with V15 and with N13 alone. With V15 the σ = 1 robot passes first and all four arrive by 25.7 s; with N13 alone the last arrival is at 38.4 s. Seed chosen for illustration: in aggregate V15 matches N13 in success and is about 1 s faster (<a href="theory_sim/LAB_NOTEBOOK.md#s129">#129</a>).</em></p>

## Model

At each 0.1 s tick, robot $`i`$ solves the RVO2 linear program for a velocity $`v`$. Every neighbour $`j`$ contributes an ORCA
half-plane in which robot $`i`$ takes the share $`\alpha_i`$ of the avoidance $`u_{ij}`$; LIDAR sectors add hard constraints:

```math
v_i^{\star} = \arg\min_{v} \lVert v - v_i^{\mathrm{pref}} \rVert
\quad \text{s.t.} \quad \big(v - (v_i + \alpha_i u_{ij})\big)\cdot n_{ij} \ge 0 \;\; \forall j, \qquad
v \cdot n_k \le b_k \;\; \forall k, \qquad \lVert v \rVert \le v_{\max}\, h(\alpha_i)\, s_i .
```

$`v_i`$ is the velocity committed on the previous tick. $`\alpha = 1/2`$ is reciprocal ORCA. A larger α also widens the avoidance radius, lengthens the horizon and lowers the cruise
factor $`h(\alpha) = 1 - 0.15\,\alpha`$. The policy outputs $`a_i = (a_\alpha, a_s) \in [-1, 1]^2`$, which moves α and the
yield factor $`s`$ at no more than 0.1 per tick:

```math
\alpha_i^{\ast} = \mathrm{clip}(0.5 + 0.5\, a_\alpha,\; 0,\; 1), \qquad
s_i^{\ast} = \mathrm{clip}\big(1 + 0.7\, a_s,\; 0.3,\; 1/h(\alpha_i)\big).
```

$`a = 0`$ is exactly N13. The mean action has a symmetric branch that never receives σ as input and a priority branch gated by the effective
priority:

```math
\mu_i = \mu_0(o_i) + \big(2\,\sigma_{\mathrm{ef},i} - 1\big)\, \mu_\sigma(o_i, \sigma_i), \qquad
\sigma_{\mathrm{ef}} = 0.5 + (\sigma - 0.5)\, e^{-\max(0,\, t_b - 6)/3},
```

where $`t_b`$ is the time the robot has been blocked: a high-priority robot that cannot move eventually yields. Both branches
are recurrent (GRU) and the policy is trained with MAPPO and a critic that sees the true state. The reward is cooperative: each
robot receives the sum of every learning robot's progress term, weighted ten to one by priority inside a conflict. A
right-of-way potential

```math
\Psi_{ij} = -45\, \lvert \sigma_i - \sigma_j \rvert\, \mathrm{clip}\!\left(\frac{A_L - A_H}{0.3},\, 0,\, 1\right),
```

where $`A`$ is each robot's progress toward its goal since the conflict began and $`L`$, $`H`$ are the lower- and higher-priority
robots, is paid to both as its per-tick change. A conflict therefore costs at most $`\Psi`$ when it closes, and yielding in the
right order costs nothing. Penalties for contact, low clearance and oscillation complete the reward. The full formulation, with the code that computes each term, is in
[`theory_sim/MODEL.md`](theory_sim/MODEL.md).

## Methodology: from the arena to the policy

**Measurement.** The arena is a 3.94 m square with boxes along the walls and boards across the corners. An OptiTrack system
(Motive, NatNet 4.2, about 124 Hz) tracks one rigid body per robot. A single client on the laptop
(`theory_sim/despliegue_v14/ot_difusor.py`) records the stream and relays poses to the robots. OptiTrack enters the controller
only as the initial pose and as a logged fallback (below). All physical metrics are computed afterwards from the OptiTrack record: arrival (robot within 0.25 m of its
goal), robot–robot contact (distance between footprints) and arrival time.

**Localization.** The first deployment used `slam_toolbox` on each robot. On 11 Nov its pose jumped 1.0–1.5 m and robots
stopped up to 1.6 m from their goals ([#74](theory_sim/LAB_NOTEBOOK.md#s74)). A localizer that fits the four walls replaced it
([#75](theory_sim/LAB_NOTEBOOK.md#s75)), but the real arena is not a rectangle. The deployed version matches each scan against
a fixed point map of the arena with 2D ICP and corrects the odometry with the result. The map is built once from stationary
scans taken at known OptiTrack poses. OptiTrack gives the initial pose and a rescue pose that the robot uses only after more
than 1 s without an accepted correction; every use is logged. In a stationary on-board check the pose was within 3–8 cm of OptiTrack
([#97](theory_sim/LAB_NOTEBOOK.md#s97)); over the 20 Nov runs the 95th-percentile error was 8–12 cm
([#102](theory_sim/LAB_NOTEBOOK.md#s102)).

<p align="center"><img src="media/lidar_scan_on_map.gif" alt="LIDAR scan matched to the arena map"></p>

<p align="center"><em>Robot r1's raw scan (left) and the same scan placed on the arena map with the on-board pose (right). Walls appear sharp; the other robots return only a few rays each (numbers). V14 on board, 20 Nov 2026.</em></p>

<p align="center"><img src="media/onboard_localization.gif" alt="On-board pose against OptiTrack"></p>

<p align="center"><em>Same run: OptiTrack trajectory (solid) against the pose each robot estimates on board (dashed), and the error over time.</em></p>

**Deployment framework.** Each Jetson runs a micro-ROS agent connected to the motor board (`/odom`, `/cmd_vel`), the
`swan-lidar` service (`/scan`), and a ROS 2 Humble container with two processes: a relay between ROS 2 and TCP, which sends a
zero command when data is older than 0.25 s, and the controller at 10 Hz. Before each series the laptop syncs the package over
SSH; the controller does not start unless the sha256 of its code and policy match the frozen manifest. The laptop then sends
each robot its start pose, goal, σ and a start signal. DDS is blocked on the WiFi interface: otherwise ROS 2 on one robot
discovers the others, which breaks the no-communication rule and, as measured on 10 Dec, saturates the WiFi (0.3–1.4 s
latency).

**What the policy sees and does.** Every 0.1 s the controller builds the same observation as the simulator; a parity test
replays simulated episodes through the deployed code and compares the commands tick by tick. The observation holds:

- the LIDAR scan in 36 sectors, current and previous;
- up to three neighbour tracks extracted from the scan: relative position, velocity, age, and time and distance of closest
  approach;
- distance and bearing to the goal, measured velocity, last commands and N13's nominal command;
- the robot's own σ. It never sees another robot's σ.

The policy outputs two numbers: a correction to α, which N13 uses in its linear program, and a yield factor that scales the
robot's cruise speed down to 0.3. Both are rate-limited. The shield checks the resulting command against the LIDAR before it
reaches the wheels.

<p align="center"><img src="media/arena_vs_simulation.gif" alt="Arena against simulation"></p>

<p align="center"><em>The same start poses, goals and priorities in the arena (left, OptiTrack) and in the simulator (right). V14 on board, 20 Nov 2026.</em></p>

**Evaluation.** Every confirmatory simulation study was pre-registered in
[`theory_sim/LAB_NOTEBOOK.md`](theory_sim/LAB_NOTEBOOK.md) before it ran. V14 and V15 hypotheses had to pass on two seed banks;
the comparator studies used one held-out bank (149 M). Physical series follow a frozen protocol with the planners
interleaved. A run counts only if all robots armed within 3 s, every hash matched and all on-board logs are complete. Physical
results are descriptive.

## Results

The final comparison, with per-robot arena measures and how each method failed, is summarized in [`RESULTS.md`](RESULTS.md).

| study | result | source |
|---|---|---|
| V14, simulation (banks 137 M and 138 M) | V14-M lowers the priority-weighted time cost J_σ to 0.64 of the nominal planner with no more contacts. V14-α misses the required reduction (0.97 > 0.95). In neither does priority order the arrivals | [#73](theory_sim/LAB_NOTEBOOK.md#s73) |
| V14 on board, arena 19–20 Nov | 8 configurations, 32/32 arrivals, final error 0.09–0.13 m | [#102](theory_sim/LAB_NOTEBOOK.md#s102) |
| V15, simulation (banks 143 M and 144 M) | V15-α with learned priority passes every hypothesis: P_ok 0.548, against 0.489 / 0.507 (banks 143 M / 144 M) for N13 with the hand rule; 3–4 % faster; contact rate 0.28 % | [#121](theory_sim/LAB_NOTEBOOK.md#s121) |
| V15 in the arena, 27 Nov | 5 valid runs, every robot arrives, 0 contacts. P_ok 0.43, below the physical criterion of 0.65 | [#126](theory_sim/LAB_NOTEBOOK.md#s126) |
| Comparison in simulation (149 M), each method in its native frame | V15 beats NH-ORCA, DD-AVOCADO and BB-PSO + RVO in success by 3.5, 5.0 and 3.4 pp. The advantage is concentrated in the symmetric four-robot swap | [#133](theory_sim/LAB_NOTEBOOK.md#s133) |
| Attribution: V15 against N13 without the policy, same layers | 148 M, V15's frame (pre-registered secondary): success −0.2 pp [−2.1, +1.6], P_ok +13.1 pp [+10.4, +15.8], about 1 s faster. 149 M, neutral frame (replication): success −0.4 pp [−2.5, +1.6], P_ok +10.8 pp | [#129](theory_sim/LAB_NOTEBOOK.md#s129), [`REPORTE_B12_149.md`](theory_sim/despliegue_marco/REPORTE_B12_149.md) |
| Final physical series, 11 Dec | Comparators run tuned and behind the neutral shield; without it they fail the safety gate. Robots ending within 0.25 m of their goal (valid runs): V15 19/20, NH-ORCA 23/24, DD-AVOCADO 15/16, BB-PSO 18/20; within 90 s: 19/20, 15/24, 15/16, 16/20. Median arrival 38.5, 67.8, 41.4 and 46.5 s. 0 contacts in valid runs; one further V15 run, excluded by the validity script for a clock artefact, ended in an r2–r4 contact with 2/4 arrivals. A platform setting changed on all robots from run 7, r4 ran with a lower speed limit from run 12r, and BB-PSO missed the timing gate on r1 | [#133](theory_sim/LAB_NOTEBOOK.md#s133), [`metricas.json`](theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json) |

P_ok is the fraction of conflicts between robots whose priorities differ by at least 0.5 in which the higher-priority robot
makes at least 0.1 m more progress; ties count as incorrect. Against N13 without the policy, V15 leaves success unchanged and
raises P_ok: the success advantage over the comparators belongs to N13, and the policy contributes the order of passage. The
physical series (4–6 valid runs per method) is descriptive and cannot rank the planners.

## Repository

| folder | contents |
|---|---|
| [`theory_sim/`](theory_sim/) | V14 and V15 models, comparison methods, localization, deployment packages, results and lab notebook |
| [`robot/`](robot/) | software on the robot: Jetson services and container, LIDAR driver, network and DDS isolation |
| [`Observer_GUI/optitrack/`](Observer_GUI/optitrack/) | NatNet client for OptiTrack Motive |
| [`media/`](media/) | the video and animations above |
| [`theory_sim/MODEL.md`](theory_sim/MODEL.md) | the V15 model: observation, action, network, reward and training objective |

Folder names are the ones that ran on the robots: several scripts compute relative paths, and the manifests check every file
by path and sha256. Documentation is in English; code comments and identifiers are in Spanish, as they were written during the
project.

## Usage

```bash
cd theory_sim
python3.12 -m venv .venv-rl && .venv-rl/bin/pip install -r requirements-rl.lock.txt
for t in v15/tests v14r/tests arena_loc/pruebas comparadores/pruebas despliegue_marco/pruebas; do .venv-rl/bin/python -m pytest -q $t; done
```

Each suite runs in its own process: the `v15` tests set `V13B_PERFIL=v15`, which breaks the `v14r` tests if they share a
process. Training, confirmatory and deployment commands are in [`theory_sim/README.md`](theory_sim/README.md).

## Data not included

The raw arena logs (3.2 GB), large simulation outputs and the robots' Docker image are not in the repository. None is needed
to run the controllers or the tests; the per-session metrics derived from them are included.

## License

MIT ([`LICENSE`](LICENSE)). Code taken from RVO2 and AVOCADO keeps its license; see [`THIRD_PARTY.md`](THIRD_PARTY.md).
