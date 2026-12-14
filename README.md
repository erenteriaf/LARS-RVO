# LARS-RVO

*Learned Adaptive Responsibility Sharing for Reciprocal Velocity Obstacles*

Four differential-drive robots cross an arena without communicating with each other. A reinforcement-learning policy, running
on board each robot, decides how much of each avoidance manoeuvre the robot takes on, given a private priority.

Integrative project, Multi-Robot Systems, Tecnológico de Monterrey, 2026. Author: Emiliano Rafael Renteria Flores.

![Final physical series replayed from OptiTrack](media/arena_final_series.gif)

*Final physical series, 11 Dec 2026: one run per planner in the same scenario, replayed from OptiTrack at 4× speed. Each
robot crosses to the opposite corner; colour is its priority σ.*

## Problem

The robots are four Manchester Robotics differential-drive platforms ([manchester-robotics.com](https://manchester-robotics.com)),
each with a Jetson Nano 2GB and an RPLIDAR A1. Each robot knows only its LIDAR scan, its odometry, its goal and its priority
σ ∈ [0, 1]. No robot receives data from another, directly or through the laptop. When two paths cross, the robot with the
higher σ should pass first, without contact and without deadlock, in a 3.94 m arena.

## Method

1. **Nominal planner N13.** Turns LIDAR tracks into ORCA velocity constraints, solves the RVO2 linear program and maps the
   result to a nonholonomic command.
2. **MAPPO policy with a recurrent network.** Adjusts α, the share of each avoidance the robot takes on, from σ and what it
   perceives. V14 trains it on top of N13. V15 trains it with the deployment layers inside the environment and learns the
   right of way without a hand-written rule.
3. **Deployment layers.** Safety shield, deadlock release and arrival by estimated pose.
4. **On-board execution.** The whole loop runs on each robot's Jetson Nano; the laptop only starts the runs and measures.

![V15 in simulation](media/sim_v15.gif)

*One V15 episode in simulation with six robots (seed 149 000 101), 4× speed.*

## Methodology: from the arena to the policy

**Measurement.** The arena is a 3.94 m square with boxes along the walls and boards across the corners. An OptiTrack system
(Motive, NatNet 4.2, about 124 Hz) tracks one rigid body per robot. A single client on the laptop
(`theory_sim/despliegue_v14/ot_difusor.py`) records the stream and relays poses to the robots. OptiTrack is not part of the
control loop. All physical metrics are computed afterwards from the OptiTrack record: arrival (robot within 0.25 m of its
goal), robot–robot contact (distance between footprints) and arrival time.

**Localization.** The first deployment used `slam_toolbox` on each robot. On 11 Nov its pose jumped 1.0–1.5 m and robots
stopped up to 1.6 m from their goals ([§74](theory_sim/LAB_NOTEBOOK.md#s74)). A localizer that fits the four walls replaced it
([§75](theory_sim/LAB_NOTEBOOK.md#s75)), but the real arena is not a rectangle. The deployed version matches each scan against
a fixed point map of the arena with 2D ICP and corrects the odometry with the result. The map is built once from stationary
scans taken at known OptiTrack poses. OptiTrack gives the initial pose and a rescue pose that the robot uses only after more
than 1 s without an accepted correction; every use is logged. On board, the pose stayed within 3–8 cm of OptiTrack
([§97](theory_sim/LAB_NOTEBOOK.md#s97)).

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

**Evaluation.** Every simulation study was pre-registered in [`theory_sim/LAB_NOTEBOOK.md`](theory_sim/LAB_NOTEBOOK.md) before
it ran; a hypothesis passes only if it passes on two seed banks. Physical series follow a frozen protocol with the planners
interleaved. A run counts only if all robots armed within 3 s, every hash matched and all on-board logs are complete. Physical
results are descriptive.

## Results

| study | result | source |
|---|---|---|
| V14, simulation (banks 137 M and 138 M) | V14-M lowers the priority-weighted cost J_σ to 0.64 of the nominal planner with no more contacts. V14-α misses the required reduction (0.97 > 0.95). In neither does priority order the arrivals | [§73](theory_sim/LAB_NOTEBOOK.md#s73) |
| V14 on board, arena 19–20 Nov | 8 configurations, 32/32 arrivals, final error 0.09–0.13 m | [§102](theory_sim/LAB_NOTEBOOK.md#s102) |
| V15, simulation (banks 143 M and 144 M) | V15-α with learned priority passes every hypothesis: P_ok 0.548, against 0.489 and 0.507 for the hand rule; 4 % faster; contact rate 0.28 % | [§121](theory_sim/LAB_NOTEBOOK.md#s121) |
| V15 in the arena, 27 Nov | 5 valid runs, every robot arrives, 0 contacts. P_ok 0.43, below the physical criterion of 0.65 | [§126](theory_sim/LAB_NOTEBOOK.md#s126) |
| Comparison in simulation (149 M), each method in its native frame | V15 beats NH-ORCA, DD-AVOCADO and BB-PSO + RVO in success by 3.5, 5.0 and 3.4 pp. The advantage comes from the symmetric 4-robot swap | [§133](theory_sim/LAB_NOTEBOOK.md#s133) |
| Attribution (149 M, neutral frame) | V15 against N13 without RL: −0.4 pp success [−2.5, +1.6] and +10.8 pp P_ok | [`REPORTE_B12_149.md`](theory_sim/despliegue_marco/REPORTE_B12_149.md) |
| Final physical series, 11 Dec | Comparators run tuned and behind the neutral shield; without it they fail the safety gate. Robots ending within 0.25 m of their goal: V15 19/20, NH-ORCA 23/24, DD-AVOCADO 15/16, BB-PSO 18/20. Median arrival 38.5, 67.8, 41.4 and 46.5 s. 0 contacts | [`metricas.json`](theory_sim/despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json) |

P_ok is the fraction of conflicts in which the higher-priority robot passes first. The attribution row is the central
reading: the gain in success comes from the N13 planner; what learning adds is the order of passage. In the arena, with 4 to 6
runs per method, all four planners almost always arrive and none collides; the series has no power to rank them.

## Repository

| folder | contents |
|---|---|
| [`theory_sim/`](theory_sim/) | V14 and V15 models, comparison methods, localization, deployment packages, results and lab notebook |
| [`robot/`](robot/) | software on the robot: Jetson services and container, LIDAR driver, network and DDS isolation |
| [`Observer_GUI/optitrack/`](Observer_GUI/optitrack/) | NatNet client for OptiTrack Motive |
| [`media/`](media/) | the animations above |

Folder names are the ones that ran on the robots: several scripts compute relative paths, and the manifests check every file
by path and sha256. Reports, guides and the lab notebook are in Spanish, as they were written during the project.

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
