# V15 model

This note states the V15 controller as it is implemented. Each equation names the code that computes it. Parameter values are
those of the deployed variant, V15a (`variante='aprendida'`, profile `V13B_PERFIL=v15`).

## 1. Setting

$`N`$ robots share an arena and do not communicate. Robot $`i`$ has a goal $`g_i`$ and a private priority $`\sigma_i \in [0, 1]`$. The
problem is a decentralized partially observable Markov game: at each control tick ($`\Delta t = 0.1`$ s) robot $`i`$ receives an
observation $`o_i^t`$ built from its own sensors, keeps a recurrent state $`h_i^t`$, and draws an action $`a_i^t`$ from a policy
$`\pi_\theta`$ shared by all robots. During training only, a critic also sees a privileged state $`s^t`$ (true poses and
velocities of every robot).

## 2. Observation

$`o_i^t \in \mathbb{R}^{127}`$ (`v15/entorno.py`, layout in `v15/red.py`):

| indices | content |
|---|---|
| 0–71 | LIDAR range in 36 sectors, current and previous scan |
| 72–95, 113–124 | up to 3 neighbour tracks, 12 features each: relative position and velocity, age, time and distance of closest approach, mask |
| 96–111 | goal (distance, bearing), own state (measured $`v`$, $`\omega`$, last commands), N13 nominal command, encounter state |
| 112 | own priority $`\sigma_i`$ |
| 125–126 | current $`\alpha_i`$ and yield factor $`s_i`$ |

No component carries another robot's priority.

## 3. Nominal planner N13 and the responsibility share α

N13 (`v15/nominal.py`) turns the observation into a holonomic velocity $`v \in \mathbb{R}^2`$ by a linear program, then into a
unicycle command $`(v, \omega)`$.

**Hard constraints.** Each LIDAR sector $`k`$ at angle $`\phi_k`$ with range $`\rho_k`$ bounds the velocity along that direction:

```math
v \cdot n_k \le b_k, \qquad n_k = (\cos\phi_k, \sin\phi_k), \qquad b_k = \frac{\max(\rho_k - R_B - C_0,\, 0)}{\tau_s} ,
```

with $`\tau_s = 0.75`$ s, $`R_B = 0.23`$ m the disc that covers the robot body and $`C_0 = 0.025`$ m a clearance margin. Static
tracks add constraints of the same form, with $`2R + C_0`$ in place of $`R_B + C_0`$ and a horizon $`\tau_e(\alpha)`$; $`R = 0.18`$ m
is the protection radius of each robot.

**Soft constraints (ORCA).** For each moving track $`j`$, with relative position $`p_{ij}`$ and relative velocity $`v_{ij}`$
(computed from $`v_i`$, the holonomic velocity committed on the previous tick, not the measured one), RVO2
gives the smallest change $`u_{ij}`$ that leaves the truncated velocity obstacle of radius $`R_c(\alpha)`$ and horizon
$`\tau_d(\alpha)`$, and its outward normal $`n_{ij}`$. Robot $`i`$ takes the share $`\alpha_i`$ of that change:

```math
\mathrm{ORCA}_{ij}^{\alpha} = \left\{ v : \big(v - (v_i + \alpha_i u_{ij})\big) \cdot n_{ij} \ge 0 \right\}.
```

Standard reciprocal ORCA is $`\alpha = 1/2`$. With $`\alpha_i \to 0`$ robot $`i`$ leaves the avoidance to the other; with
$`\alpha_i \to 1`$ it takes all of it. When a head-on encounter has already chosen a side, $`u_{ij}`$ is projected on that leg of
the cone (`u_lado`).

**Program.**

```math
v_i^{\star} = \arg\min_{v} \lVert v - v_i^{\mathrm{pref}} \rVert
\quad \text{s.t.} \quad v \cdot n_k \le b_k \;\forall k, \quad v \in \bigcap_j \mathrm{ORCA}_{ij}^{\alpha}, \quad \lVert v \rVert \le \bar v_i ,
```

```math
\bar v_i = v_{\max}\, h(\alpha_i)\, s_i, \qquad v_i^{\mathrm{pref}} = \min(\bar v_i,\, K_G d_{g,i})\, \hat e_{g,i}.
```

If the soft constraints are infeasible, RVO2's three-dimensional fallback relaxes them while the hard ones hold (`v12/orca_dd.py`).

**Caution grows with α.** α also sets how far ahead and how wide robot $`i`$ looks (`cautela_efectiva`, profile
`V13B_CAUTELA = 0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85`):

```math
R_c(\alpha) = 2R + 0.01 + 0.165\,\alpha, \qquad \tau_d(\alpha) = 4\,(0.35 + 1.65\,\alpha), \qquad
\tau_e(\alpha) = 0.75\,(0.35 + 1.65\,\alpha), \qquad h(\alpha) = 1 - 0.15\,\alpha ,
```

so $`R_c \in [0.37, 0.535]`$ m, $`\tau_d \in [1.4, 8.0]`$ s and the cruise factor $`h \in [0.85, 1]`$.

## 4. Action

$`a_i^t = (a_\alpha, a_s) \in [-1, 1]^2`$. Both components move a target, and the realised value follows the target at a bounded
rate (`alfa_siguiente`, `entorno.py`):

```math
\alpha^{\ast} = \mathrm{clip}\!\big(\alpha_0(\sigma_{\mathrm{ef}}) + 0.5\, a_\alpha,\; 0,\; 1\big), \qquad
\alpha^{t} = \alpha^{t-1} + \mathrm{clip}(\alpha^{\ast} - \alpha^{t-1},\, -0.1,\, 0.1),
```

```math
s^{\ast} = \mathrm{clip}\!\big(1 + 0.7\, a_s,\; 0.3,\; 1/h(\alpha^t)\big), \qquad
s^{t} = s^{t-1} + \mathrm{clip}(s^{\ast} - s^{t-1},\, -0.1,\, 0.1).
```

The base rule is $`\alpha_0(\sigma) = 0.5 + p\,(0.5 - \sigma)`$. In the hand-rule variant $`p = 0.5`$; in the deployed learned
variant $`p = 0`$, so $`\alpha_0 = 0.5`$ for every robot and any dependence of α on priority is learned. $`a = 0`$ reproduces N13
exactly ($`\alpha = 0.5`$, $`s = 1`$). Since $`s \le 1/h`$, the cruise speed never exceeds $`v_{\max} = 0.20`$ m/s.

## 5. Policy

The actor (`v15/red.py`) is a Gaussian policy with two recurrent branches:

```math
a_i^t \sim \mathcal{N}\!\big(\mu_i^t,\, \mathrm{diag}(e^{2\ell})\big), \qquad
\mu_i^t = \mu_0(o_i^t, h_i^{t-1}) + \big(2\,\sigma_{\mathrm{ef},i}^t - 1\big)\, \mu_\sigma(o_i^t, \sigma_i, h_i^{t-1}).
```

- $`\mu_0`$, the symmetric branch, does not see σ: convolutions over the sectors, a max-pooled MLP over the tracks, an MLP over
  the rest, then GRU(128, 64) and a linear head initialised at zero.
- $`\mu_\sigma`$, the priority branch, has the same structure with a GRU of 32 and σ in its input.
- The gate $`2\sigma_{\mathrm{ef}} - 1`$ is $`-1`$ for the lowest priority, $`0`$ at $`\sigma = 0.5`$ and $`+1`$ for the highest. It
  vanishes at neutral priority and changes sign about it; because $`\mu_\sigma`$ also receives σ, the corrections for σ and
  $`1 - \sigma`$ need not be mirror images.

The effective priority decays while a robot is blocked, so that a high-priority robot that cannot move eventually yields:

```math
\sigma_{\mathrm{ef}} = 0.5 + (\sigma - 0.5)\, \exp\!\left(-\frac{\max(0,\, t_b - 6)}{3}\right),
```

with $`t_b`$ the time (s) the robot has been stopped ($`\lvert v \rvert < 0.02`$ m/s) short of its goal while a moving track is
within 1.2 m. On the robots the mean $`\mu_i^t`$ is applied
(deterministic policy).

## 6. Reward

For robot $`i`$ at each tick (`_recompensas`, `v15/entorno.py`), with $`d_i`$ the true distance to the goal:

```math
r_i^{\mathrm{task}} = -\Delta t + \gamma\,\Phi(s') - \Phi(s) + 2\cdot\mathbb{1}[\text{arrives with } d_i \le 0.25\ \mathrm{m}],
\qquad \Phi = -\frac{d_i}{v_{\max}} .
```

The arrival itself is declared by the robot from its estimated pose, as on board; the bonus is paid only if the true pose is
within 0.25 m. The full reward is

```math
r_i = \sum_{j \in \{i\} \cup \mathcal{L}} w_j\, r_j^{\mathrm{task}} \;+\; \Delta\Psi_i \;-\; 100\,\mathbb{1}[\text{contact}]
\;+\; r_i^{\mathrm{clear}} \;+\; r_i^{\mathrm{smooth}} ,
```

where $`\mathcal{L}`$ is the set of learning robots (scripted obstacles excluded) and:

**Priority weights.** Inside a disputed conflict window (a pair with different σ, defined below)
$`w_j = N e^{\beta\sigma_j} / \sum_k e^{\beta\sigma_k}`$ with $`\beta = \ln 10`$, so σ = 1 weighs ten times σ = 0; outside a
window $`w_j = 1`$.

**Right of way.** A conflict window opens once per pair $`(i, j)`$ when both are more than 0.5 m from their goals, closer than
1.5 m, and their straight-to-goal paths reach a closest approach within 8 s and 0.8 m. It closes past 2.0 m, at an arrival,
or when the pair keeps separating. Let $`A_k`$ be the progress of robot $`k`$ toward its goal since the window opened, and let
$`H`$ and $`L`$ be the higher- and lower-priority robots of the pair:

```math
\Psi_{ij}(t) = -\lambda_c\, \lvert\sigma_i - \sigma_j\rvert\, \mathrm{clip}\!\left(\frac{A_L - A_H}{0.3},\, 0,\, 1\right), \qquad \lambda_c = 45 .
```

Both robots receive $`\Delta\Psi`$ every tick (`v15/conflictos.py`). The sum over a window is $`\Psi(t_{\mathrm{close}}) \le 0`$:
creating conflicts never pays, yielding correctly costs nothing, and the signal arrives while the conflict is still open.

**Clearance.** With $`c_r`$ and $`c_e`$ the true clearances to robots and to static obstacles,

```math
r_i^{\mathrm{clear}} = -4\,\Delta t\left[\left(\frac{\max(0,\, 0.04 - c_r)}{0.04}\right)^{2} + \left(\frac{\max(0,\, 0.10 - c_e)}{0.10}\right)^{2}\right].
```

**Smoothness.** $`r_i^{\mathrm{smooth}}`$ adds: $`-0.5\,\Delta t\,(\lvert\Delta v\rvert/v_{\max} + \lvert\Delta\omega\rvert/\omega_{\max})`$ for
the change the deployment layers make to the planned command; $`-0.05\,(\lvert v^t - v^{t-1}\rvert/v_{\max} + \lvert\omega^t - \omega^{t-1}\rvert/\omega_{\max})`$ on
the sent command; $`-0.5`$ when the decided turn rate reverses sign within 3 s; $`-0.02\,\lvert\omega\rvert\,\Delta t`$;
$`-5`$ for passing an oncoming robot on the left; and $`-0.5\,\Delta t`$ per tick stopped for more than 2 s without arriving.
$`\omega_{\max} = 1.2`$ rad/s.

## 7. Training

MAPPO with parameter sharing (`v15/mappo.py`). The critic $`V_\phi(o_i, s)`$ is an MLP 256 × 2 over the observation and a
42-dimensional privileged state. For each robot,

```math
\mathcal{L}(\theta, \phi) = -\,\mathbb{E}\Big[\min\big(\rho\,\hat A,\; \mathrm{clip}(\rho, 1 - \epsilon, 1 + \epsilon)\,\hat A\big)\Big]
+ c_v\, \mathbb{E}\big[(V_\phi - \hat R)^2\big] - c_H\, \mathbb{E}\big[\mathcal{H}(\pi_\theta)\big],
\qquad \rho = \frac{\pi_\theta(a \mid o, h)}{\pi_{\theta_{\mathrm{old}}}(a \mid o, h)} ,
```

with $`\hat A`$ from GAE($`\gamma`$, $`\lambda`$) and normalised per batch.

| parameter | value |
|---|---|
| $`\gamma`$; $`\lambda`$ (stage A / B) | 0.995; 0.95 / 0.97 |
| $`\epsilon`$; $`c_v`$; $`c_H`$ | 0.2; 0.5; 0.003 (0.01 in the first 30 % of stage B) |
| optimiser | Adam, learning rate 3·10⁻⁴ → 3·10⁻⁵, gradient norm ≤ 0.5 |
| batch | 16 workers, 16 384 agent steps per iteration, 4 epochs, 8 minibatches, sequences of 32 ticks |

**Two stages.** Stage A trains $`\mu_0`$ and the critic with every σ = 0.5, where the gate is zero. Stage B freezes $`\mu_0`$ and
trains $`\mu_\sigma`$ and the critic with σ drawn from {0, 0.25, 0.5, 0.75, 1} (probabilities 0.225, 0.225, 0.10, 0.225, 0.225), and all σ equal
in 20 % of episodes. Because the gate is zero at $`\sigma_{\mathrm{ef}} = 0.5`$, stage B leaves the stage-A policy unchanged at
neutral priority. In stage A one robot per episode is, with probability 0.3, a scripted partner (assertive, timid or
still), so that $`\mu_0`$ meets partners that do not react like itself.

## 8. Evaluation metrics

- **Success**: every robot declares arrival before the time limit, every true final pose is within 0.25 m of its goal, and no
  contact occurs.
- **P_ok**: over closed conflict windows whose robots differ in priority by $`\lvert\Delta\sigma\rvert \ge 0.5`$, the fraction in
  which the higher-priority robot made more progress, by a margin of at least 0.1 m. Ties count as incorrect.
- **Contacts**: footprint overlap between robots, from true poses in simulation and from OptiTrack in the arena.

Results and pre-registered criteria: [#121](LAB_NOTEBOOK.md#s121) (V15 confirmatory),
[`REPORTE_B12_149.md`](despliegue_marco/REPORTE_B12_149.md) (attribution against N13 without the policy).
