"""V13: entorno multiagente (ESPEC §6). Ticks comunes de 10 Hz (SIMPLIFICACIÓN S2: el desfase entre controladores va dentro del
retardo de actuación).

Ciclo de un tick para el agente i (en t):
  observación o_i(t) (calculada al final del tick anterior, junto con u_N(t) de N13 «preparado» con la percepción de t)
  -> acción (según el modo) -> ũ -> pendiente (1.5 m/s², 3 rad/s² respecto del último mando ENVIADO) -> Q (zona muerta) -> E13 -> planta
  -> 10 pasos de 10 ms -> barridos con sello en (t, t + DC] (verdad en el sello, S1) que se entregan tras su latencia
  -> percepción, localización, N13.preparar y observación en t + DC.

Modos de acción (por agente que aprende; los de guion ignoran la acción):
  'nominal': sin política (línea base B1).
  'alfa' (V13-α): a ∈ [−1, 1]; α = clip(α(σ_ef) + 0.5·a, ½, 3/2) con |Δα| <= 0.1 por tick; mando = N13 con esa α.
  'mov' (V13-M): a ∈ [−1, 1]²; ũ = sat(u_N + (a_v·V_MAX, a_ω·W_MAX)).
  La acción que entra es ya la TOTAL (el entrenador hace a = a_0 + (2σ_ef − 1)·a_σ). Con a = 0, 'alfa' y 'mov' dan exactamente lo mismo
  que 'nominal' (en los tres modos α sigue la misma pendiente; ver nominal.py).
Guiones (etapa A): 'asertivo' (N13 con α = ½ fija), 'timido' (α = 3/2), 'ciego' (va a su meta a <= 0.15 m/s sin percepción ni escudo,
con su propio disco físico), 'quieto' (mando cero; su meta es su inicio).

OBSERVACIÓN (113, float32, en este orden):
  [0:36]   ρ_k/3 del último barrido; [36:72] ρ_k/3 del anterior (sectores de 10° centrados en k·10°, marco del robot ahora)
  [72:96]  3 pistas confirmadas más cercanas × (x, y, v_x, v_y, edad/1 s, fracción de aciertos, móvil, máscara); posición relativa y
           velocidad DEL OTRO expresada en mi marco (no la relativa: mi propia velocidad va en «propio»); ceros con máscara 0
  [96:100] min(d_g, 3)/3, cos β, sin β, min(tiempo desde la última corrección de localización/10 s, 1)
  [100:106] v/V_MAX y ω/W_MAX medidos; último mando enviado (v/V_MAX, ω/W_MAX); penúltimo (v/V_MAX, ω/W_MAX)
  [106:108] u_N normalizado (v/V_MAX, ω/W_MAX)
  [108:112] lado enclavado con la pista móvil en encuentro más cercana, one-hot {ninguno, I, D}; t_b/T_SIGMA (recortado a 10)
  [112]    σ_i
ESTADO PRIVILEGIADO para el crítico (37, float32):
  [0:27]  hasta 3 otros robots (agentes y quietos) por distancia real × (x, y relativos y v_x, v_y relativas [v_j − v_i] en el marco
          real del robot, σ_j, ŵ_j (0 si es un quieto extra), llegó, de guion o quieto, máscara)
  [27:34] error real de la pose creída (dx, dy en el marco real del robot, dθ), meta real relativa (x, y en el marco real), ŵ_i, V_MAX
  [34:37] etiqueta real (1) / fantasma (0) de las 3 pistas de la observación (0 en los huecos; la máscara está en la observación)
RECOMPENSA (por agente y tick; componentes en info['r']): ver `_recompensas`.
"""
import math
from dataclasses import dataclass

import numpy as np

from v14s import escudo as ES
from v14s import mundo as MU
from v14s import nominal as NO
from v14s import params as PR
from v14s import percepcion as PE
from v14s import planta as PL

OBS_DIM = 113
PRIV_DIM = 37
SEMILLA_MIN, SEMILLA_MAX = 130_000_000, 139_999_999   # bancos de V13 (130 desarrollo; 131–133 entrenamiento; 134 validación; ...)


def semilla_valida(semilla):
    """entero en 130–139 M, o tupla de enteros (semilla de entrenamiento en 130–139 M, iteración, trabajador, índice) para los
    episodios de entrenamiento, derivados con SeedSequence."""
    if isinstance(semilla, (tuple, list)):
        return len(semilla) >= 1 and all(int(x) >= 0 for x in semilla) and SEMILLA_MIN <= int(semilla[0]) <= SEMILLA_MAX
    return SEMILLA_MIN <= int(semilla) <= SEMILLA_MAX
NSUB = int(round(PR.DC / PR.DT_PHYS))
V_QUIETO = 0.02


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def compose(a, b):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2])


def inverse(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-c * a[0] - s * a[1], s * a[0] - c * a[1], -a[2])


def arc(p, v, w, dt):
    x, y, th = p
    if abs(w) < 1e-6:
        return (x + v * dt * math.cos(th), y + v * dt * math.sin(th), th)
    th2 = th + w * dt
    return (x + v / w * (math.sin(th2) - math.sin(th)), y - v / w * (math.cos(th2) - math.cos(th)), th2)


def cuantizar(v, w):
    """Q: zona muerta del mando [esp §1]."""
    if 0.0 < v < PR.Q_V0:
        v = 0.0
    elif PR.Q_V0 <= v < PR.Q_V1:
        v = PR.Q_V1
    if v == 0.0:
        aw = abs(w)
        if aw < PR.Q_W0:
            w = 0.0
        elif aw < PR.Q_W1:
            w = math.copysign(PR.Q_W1, w)
    return v, w


@dataclass
class CfgEpisodio:
    estrato: str = 'mezcla'
    modo: str = 'nominal'          # 'nominal' | 'alfa' | 'mov'
    N: int = None
    familia: str = None
    escena: object = None          # mundo.Escena fija (p. ej. mundo.escena_11nov())
    v_max: float = None            # por defecto U{0.20, 0.30}
    sigmas: tuple = None           # σ por agente (por defecto 0.5)
    guiones: tuple = None          # por agente: None | 'asertivo' | 'timido' | 'ciego' | 'quieto'
    sigma_conducta: tuple = None   # σ con que ACTÚA cada agente (N13, observación); por defecto = sigmas. El brazo B2 actúa con 0.5
                                   # aunque las prioridades reales (pesos de J_σ y de la recompensa) sean distintas
    T_max: float = None            # por defecto, según V_MAX: 60 s (V_MAX >= 0.20) o 100 s (V_MAX = 0.13) [fase 2b]
    p_quieto: float = 0.3
    n_cubos: int = None
    percep: object = None          # percepcion.PercepCfg (por defecto percepcion.CFG)
    eps_movil: float = None        # tasa de ε(s) del escudo para pistas móviles (por defecto escudo.EPS_MOVIL)


# ---------------------------------------------------------------- localización (sólo para la meta)
class Loc:
    """perfiles 'externa', 'mapa' y 'medido' (ESPEC §1). Devuelve la pose creída en el marco del mundo."""

    def __init__(self, L, rng, pose0, odo0):
        self.L, self.rng = L, rng
        self.t_corr = 0.0
        e0 = (0.0, 0.0, L.err_rumbo0)
        if L.perfil == 'externa':
            self.hueco_hasta = -1.0
            self.fix = None
        elif L.perfil == 'mapa':
            self.e = np.array([0.0, 0.0, L.err_rumbo0])
            self.prox_corr = 0.0
        else:
            bel0 = compose(tuple(pose0), e0)
            self.T_mo = compose(bel0, inverse(tuple(odo0)))
            self.prox_salto = L.t_salto0
        self.bel = compose(tuple(pose0), e0)

    def actualizar(self, t, verdad, odo):
        L, rng = self.L, self.rng
        if L.perfil == 'externa':
            if t >= self.hueco_hasta:
                if rng.random() < PR.DC / 20.0:                   # [cand] un hueco cada ~20 s, de hasta 0.3 s
                    self.hueco_hasta = t + float(rng.uniform(0.0, 0.3))
                    self.fix = (self.bel, tuple(odo))
                else:
                    self.bel = (verdad[0] + rng.normal(0, L.sig_p), verdad[1] + rng.normal(0, L.sig_p),
                                verdad[2] + rng.normal(0, L.sig_th))
                    self.t_corr = t - L.lat
                    return self.bel
            # durante el hueco: última pose corregida + odometría
            b0, o0 = self.fix
            self.bel = compose(b0, compose(inverse(o0), tuple(odo)))
            return self.bel
        if L.perfil == 'mapa':
            k = PR.DC / L.ou_tau
            self.e += -k * self.e + math.sqrt(2.0 * k) * np.array([L.ou_p, L.ou_p, L.ou_th]) * rng.normal(size=3)
            if rng.random() < PR.DC * L.tasa_salto_mapa:
                self.e += np.array([rng.normal(0, 0.1), rng.normal(0, 0.1), math.radians(rng.normal(0, 5.0))])
            if t >= self.prox_corr:
                self.t_corr = t
                self.prox_corr = t + 0.2
            self.bel = compose(tuple(verdad), tuple(self.e))
            return self.bel
        # medido: odometría entre correcciones + saltos
        if t >= self.prox_salto:
            bel = compose(self.T_mo, tuple(odo))
            dth = math.radians(float(rng.uniform(5.0, 21.0))) * (1 if rng.random() < 0.5 else -1)
            dp = float(rng.uniform(0.05, 0.40))
            ph = float(rng.uniform(-math.pi, math.pi))
            nb = (bel[0] + dp * math.cos(ph), bel[1] + dp * math.sin(ph), bel[2] + dth)
            self.T_mo = compose(nb, inverse(tuple(odo)))
            self.t_corr = t
            self.prox_salto = t + float(rng.exponential(1.0 / L.tasa_salto))
        self.bel = compose(self.T_mo, tuple(odo))
        return self.bel


# ---------------------------------------------------------------- episodio
class Episodio:
    def __init__(self, cfg, semilla):
        if not semilla_valida(semilla):
            raise ValueError('semilla %r fuera de los bancos de V13 (130 000 000–139 999 999)' % (semilla,))
        if cfg.modo not in ('nominal', 'alfa', 'mov'):
            raise ValueError('modo %r' % cfg.modo)
        self.cfg = cfg
        self.semilla = tuple(int(x) for x in semilla) if isinstance(semilla, (tuple, list)) else int(semilla)
        self._ent = list(self.semilla) if isinstance(self.semilla, tuple) else [self.semilla]

    # -- construcción -----------------------------------------------------------------------------------------
    def reset(self):
        cfg = self.cfg
        # generadores separados (episodios pareados entre brazos): esc = escena, visibilidad, V_MAX y robots (sólo en reset);
        # por agente: LIDAR, detecciones/pérdidas de barrido y localización; uno para los fantasmas móviles. El número de números
        # aleatorios que consume cada uno por tick no depende de las acciones, así que la misma semilla da la misma escena, plantas y
        # procesos de sensor en todos los brazos.
        ss = np.random.SeedSequence(self._ent)
        hijos = ss.spawn(2)
        rng = self.rng = np.random.default_rng(hijos[0])
        self.rng_fm = np.random.default_rng(hijos[1])
        esc = cfg.escena if cfg.escena is not None else MU.generar_escena(rng, cfg.N, cfg.familia, cfg.n_cubos, cfg.p_quieto)
        self.esc = esc
        N = self.N = len(esc.inicios)
        Q = len(esc.quietos)
        self.n_rob = N + Q
        self.sig = np.array(cfg.sigmas if cfg.sigmas is not None else [0.5] * N, float)
        self.sig_c = np.array(cfg.sigma_conducta, float) if cfg.sigma_conducta is not None else self.sig.copy()
        self.guion = list(cfg.guiones) if cfg.guiones is not None else [None] * N
        w = np.array([PR.peso(s) for s in self.sig])
        self.w_hat = N * w / w.sum()
        self.robots = [PR.sortear_robot(rng, cfg.estrato) for _ in range(self.n_rob)]
        self.baja_vis = False
        # fase 1b paso 2: V_MAX según la visibilidad (condición física declarada al usuario). En «mezcla», «medido» y «baja_vis» el
        # episodio es de visibilidad baja con p = 0.25 (siempre en «baja_vis»): cada robot es «poco» con p = 0.5 (al menos uno) y
        # V_MAX = 0.13; si no, todos «visible» y V_MAX ∈ {0.20, 0.30}. En los demás estratos, todos «visible».
        if cfg.estrato in ('mezcla', 'medido', 'baja_vis'):
            self.baja_vis = cfg.estrato == 'baja_vis' or rng.random() < PR.P_BAJA_VIS
        if self.baja_vis:
            poco = rng.random(self.n_rob) < PR.P_POCO_BAJA
            if not poco.any():
                poco[int(rng.integers(self.n_rob))] = True
            for r, pc in zip(self.robots, poco):
                r.sensor.clase = 'poco' if pc else 'visible'
            vm = PR.V_MAX_BAJA
        else:
            for r in self.robots:
                r.sensor.clase = 'visible'
            vm = float(PR.V_MAX_OPC[int(rng.integers(2))])
        self.v_max = float(cfg.v_max) if cfg.v_max is not None else vm
        self.T_max = float(cfg.T_max) if cfg.T_max is not None else (PR.T_MAX if self.v_max >= 0.20 - 1e-9 else PR.T_MAX_BAJA)
        poses0 = list(esc.inicios) + list(esc.quietos)
        self.metas = np.array(list(esc.metas) + [q[:2] for q in esc.quietos], float)
        for i in range(N):
            if self.guion[i] == 'quieto':
                self.metas[i] = esc.inicios[i][:2]
        self.planta = PL.Planta(self.robots, poses0)
        # visibilidad por par ordenado (observador i, blanco j): desviación por episodio
        self.pdesv = rng.uniform(-PR.PDET_DESV, PR.PDET_DESV, size=(self.n_rob, self.n_rob))
        if cfg.estrato == 'nominal':
            self.pdesv[:] = 0.0
        sub = np.random.SeedSequence(self._ent + [7]).spawn(3 * N)
        self.rng_lidar = [np.random.default_rng(sub[3 * i]) for i in range(N)]
        self.rng_det = [np.random.default_rng(sub[3 * i + 1]) for i in range(N)]
        rng_loc = [np.random.default_rng(sub[3 * i + 2]) for i in range(N)]
        self.lidar = [MU.Lidar(self.robots[i].sensor, esc.segs, self.rng_lidar[i], esc.lim) for i in range(N)]
        self.percep = [PE.Percepcion(cfg.percep or PE.CFG) for _ in range(N)]
        self.pend = [[] for _ in range(N)]
        self.loc = [Loc(self.robots[i].loc, rng_loc[i], poses0[i], self.planta.odo[i]) for i in range(N)]
        # fantasmas móviles (A4): 0–FM_MAX objetos pequeños sin cuerpo que cruzan el interior
        self.fm = []
        self.fm_tasa = float(self.rng_fm.uniform(0.0, PR.FM_TASA_MAX)) if cfg.estrato in PR.FM_ESTRATOS else 0.0
        self.n13 = []
        for i in range(N):
            g = self.guion[i]
            af = PR.alfa_guion(g)          # V14: ½ / 3/2 en orig; con V13B_ALFA numérico max(0, base − 0.4) / 1
            self.n13.append(NO.N13(self.v_max, self.sig_c[i], alpha_fija=af))
        self.t = 0.0
        self.k = 0
        self.llego = np.zeros(N, bool)
        self.T_lleg = np.full(N, np.nan)
        self.contacto = None
        self.u_env = np.zeros((N, 2))
        self.u_env_prev = np.zeros((N, 2))
        self.u_env_prev2 = np.zeros((N, 2))
        self.uN = np.zeros((N, 2))
        self.bel = [tuple(p) for p in poses0[:N]]
        self.per = [None] * N
        self.tw_med = {}
        self.uN_vH = [(0.0, 0.0)] * N
        self.th_odo = [float(p[2]) for p in poses0[:N]]
        self.d_true = np.array([self._d_meta(i) for i in range(N)])
        self.w_last_sgn = np.zeros(N)
        self.t_last_sgn = np.full(N, -1e9)
        self.t_quieto = np.zeros(N)
        self.enc = {}
        # métricas
        self.M = dict(inversiones=np.zeros(N, int), t_nav=np.zeros(N), parado=np.zeros(N), giro=np.zeros(N), dist=np.zeros(N),
                      escudo=np.zeros(N, int), ticks=np.zeros(N, int), fant_mov=0, fant_est=0, reales=0, ticks_tot=0,
                      holgura_min=np.inf, lados=[], contactos=dict(robot=0, estructura=0),
                      alfa_n=np.zeros(N, int), alfa_m=np.zeros(N), alfa_M2=np.zeros(N))   # V14: α comprometida por N13 (Welford)
        self._percibir_todo()
        return self._obs_todo(), self._info_paso(None)

    # -- utilidades ---------------------------------------------------------------------------------------------
    def _d_meta(self, i):
        q = self.planta.q[i]
        return math.hypot(self.metas[i, 0] - q[0], self.metas[i, 1] - q[1])

    def _odom_ahora(self, i):
        ts, p = self.planta.odom_pose(i)
        v, w = self.planta.odom_twist(i)
        return arc(tuple(p), v, w, self.t - ts), (v, w)

    def _percibir_todo(self):
        """entrega barridos, percepción, localización y N13.preparar en el instante actual."""
        for i in range(self.N):
            q = self.pend[i]
            while q and q[0][0] <= self.t + 1e-9:
                _, ts, rr, src, op = q.pop(0)
                self.percep[i].barrido(ts, rr, -math.pi, 2.0 * math.pi / PR.N_RAYOS, op, src)
            od, tw = self._odom_ahora(i)
            self.tw_med[i] = tw
            self.per[i] = self.percep[i].salida(self.t, od)
            self.bel[i] = self.loc[i].actualizar(self.t, self.planta.q[i], od)
            if self.guion[i] in ('ciego', 'quieto') or self.llego[i]:
                continue
            dg, b = self._meta_rel(i)
            n = self.n13[i]
            dth = od[2] - self.th_odo[i]
            n.preparar(self.t, self.per[i], dg, b, tw[0], dth)
            v, w, inf = n.resolver(n.alfa_siguiente(0.0))
            self.uN[i] = (v, w)
            self.uN_vH[i] = inf.get('vH', (0.0, 0.0))
        for i in range(self.N):
            self.th_odo[i] = self._odom_ahora(i)[0][2]

    def _meta_rel(self, i):
        b = self.bel[i]
        dx, dy = self.metas[i, 0] - b[0], self.metas[i, 1] - b[1]
        return math.hypot(dx, dy), wrap(math.atan2(dy, dx) - b[2])

    # -- observación ----------------------------------------------------------------------------------------------
    def _obs(self, i):
        o = np.zeros(OBS_DIM, np.float32)
        per = self.per[i]
        o[0:36] = per['sectores'] / 3.0
        o[36:72] = per['sectores_prev'] / 3.0
        for k, p in enumerate(per['pistas'][:3]):
            o[72 + 8 * k:80 + 8 * k] = (p['x'], p['y'], p['vx'], p['vy'], min(p['edad'], 5.0), p['frac'], float(p['movil']), 1.0)
        dg, b = self._meta_rel(i)
        o[96:100] = (min(dg, 3.0) / 3.0, math.cos(b), math.sin(b), min((self.t - self.loc[i].t_corr) / 10.0, 1.0))
        tw = self.tw_med[i]
        vm, wm = self.v_max, PR.W_MAX
        o[100:106] = (tw[0] / vm, tw[1] / wm, self.u_env[i, 0] / vm, self.u_env[i, 1] / wm, self.u_env_prev[i, 0] / vm,
                      self.u_env_prev[i, 1] / wm)
        o[106:108] = (self.uN[i, 0] / vm, self.uN[i, 1] / wm)
        lado = self.n13[i].lado_cercano
        o[108 + lado] = 1.0
        o[111] = min(self.n13[i].t_b / PR.T_SIGMA, 10.0)
        o[112] = self.sig_c[i]
        return o

    def _obs_todo(self):
        return np.stack([self._obs(i) for i in range(self.N)])

    def privilegiado(self, i):
        """estado privilegiado (37) del agente i para el crítico; ver el docstring del módulo."""
        s = np.zeros(PRIV_DIM, np.float32)
        q = self.planta.q
        qi = q[i]
        c, sn = math.cos(qi[2]), math.sin(qi[2])
        vi, wi = self.planta.twist(i)
        vix, viy = vi * c, vi * sn
        otros = sorted([j for j in range(self.n_rob) if j != i], key=lambda j: (q[j, 0] - qi[0]) ** 2 + (q[j, 1] - qi[1]) ** 2)
        for k, j in enumerate(otros[:3]):
            dx, dy = q[j, 0] - qi[0], q[j, 1] - qi[1]
            vj, _ = self.planta.twist(j)
            rvx, rvy = vj * math.cos(q[j, 2]) - vix, vj * math.sin(q[j, 2]) - viy
            es_ag = j < self.N
            s[9 * k:9 * k + 9] = (c * dx + sn * dy, -sn * dx + c * dy, c * rvx + sn * rvy, -sn * rvx + c * rvy,
                                  self.sig[j] if es_ag else 0.5, self.w_hat[j] if es_ag else 0.0,
                                  float(self.llego[j]) if es_ag else 1.0, float((not es_ag) or self.guion[j] is not None), 1.0)
        b = self.bel[i]
        ex, ey = b[0] - qi[0], b[1] - qi[1]
        gx, gy = self.metas[i, 0] - qi[0], self.metas[i, 1] - qi[1]
        s[27:34] = (c * ex + sn * ey, -sn * ex + c * ey, wrap(b[2] - qi[2]), c * gx + sn * gy, -sn * gx + c * gy, self.w_hat[i],
                    self.v_max)
        for k, p in enumerate(self.per[i]['pistas'][:3]):
            s[34 + k] = 1.0 if (p['_src'] is not None and p['_src'] >= 0) else 0.0
        return s

    def privilegiado_todo(self):
        return np.stack([self.privilegiado(i) for i in range(self.N)])

    # -- paso -----------------------------------------------------------------------------------------------------
    def step(self, acciones=None):
        cfg = self.cfg
        N, vm, wm = self.N, self.v_max, PR.W_MAX
        u_prop = np.zeros((N, 2))
        u_q = np.zeros((N, 2))
        info_esc = [None] * N
        self.u_env_prev2 = self.u_env_prev.copy()
        self.u_env_prev = self.u_env.copy()
        for i in range(N):
            g = self.guion[i]
            if self.llego[i] or g == 'quieto':
                self.u_env[i] = (0.0, 0.0)
                self.planta.enviar(i, 0.0, 0.0)
                continue
            if g == 'ciego':
                dg, b = self._meta_rel(i)
                v = min(0.15, dg) * max(0.0, math.cos(b)) if dg > PR.ARRIVE_STOP else 0.0
                w = min(wm, max(-wm, 1.5 * b)) if dg > PR.ARRIVE_STOP else 0.0
                ut = (v, w)
            else:
                n = self.n13[i]
                a = 0.0
                if g is None and cfg.modo == 'alfa' and acciones is not None:
                    a = float(np.clip(np.asarray(acciones[i]).reshape(-1)[0], -1.0, 1.0))
                if a != 0.0:
                    al = n.alfa_siguiente(a)
                    v_, w_, inf_ = n.resolver(al)
                    n.comprometer(al, inf_.get('vH', (0.0, 0.0)), w_)
                    ut = (v_, w_)
                else:
                    n.comprometer(n.alfa_siguiente(0.0), self.uN_vH[i], self.uN[i, 1])
                    ut = tuple(self.uN[i])
                # V14 (sólo métricas): α comprometida en este tick de navegación (antes de llegar)
                self.M['alfa_n'][i] += 1
                d_a = n.alpha - self.M['alfa_m'][i]
                self.M['alfa_m'][i] += d_a / self.M['alfa_n'][i]
                self.M['alfa_M2'][i] += d_a * (n.alpha - self.M['alfa_m'][i])
                if g is None and cfg.modo == 'mov' and acciones is not None:
                    a = np.clip(np.asarray(acciones[i], float).reshape(-1)[:2], -1.0, 1.0)
                    ut = (ut[0] + a[0] * vm, ut[1] + a[1] * wm)
                ut = (min(vm, max(0.0, ut[0])), min(wm, max(-wm, ut[1])))
            u_prop[i] = ut
            # pendiente respecto del último mando enviado, y Q
            v0, w0 = self.u_env[i]
            v = v0 + min(PR.PEND_V * PR.DC, max(-PR.PEND_V * PR.DC, ut[0] - v0))
            w = w0 + min(PR.PEND_W * PR.DC, max(-PR.PEND_W * PR.DC, ut[1] - w0))
            v, w = cuantizar(v, w)
            u_q[i] = (v, w)
            if g == 'ciego':
                ve, we = v, w
            else:
                per = self.per[i]
                ve, we, ie = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], self.tw_med[i][0], (v, w), vm,
                                             ES.EPS_MOVIL if cfg.eps_movil is None else cfg.eps_movil)
                info_esc[i] = ie
                if ie['intervino']:
                    self.M['escudo'][i] += 1
            if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
                # fase 1b paso 6: el escudo puede devolver (0, ω) con ω pequeño (el ω del propuesto venía con v > 0 y no se
                # cuantizó); por debajo de Q_W1 la rueda no gira (zona muerta) y el robot quedaba parado para siempre
                we = math.copysign(PR.Q_W1, we)
            self.u_env[i] = (ve, we)
            self.planta.enviar(i, ve, we)
        for j in range(N, self.n_rob):
            self.planta.enviar(j, 0.0, 0.0)
        # planta y barridos
        t0 = self.t
        self.planta.avanzar(NSUB)
        self.k += 1
        self.t = round(self.k * PR.DC, 10)
        self._barridos(t0, self.t)
        # contactos y holguras (sobre los 10 pasos)
        cont, holg = self._contactos()
        self._percibir_todo()
        d_new = np.array([self._d_meta(i) for i in range(N)])
        r, comp = self._recompensas(d_new, u_q, cont, holg)
        self.d_true = d_new
        terminado = self.contacto is not None or bool(self.llego.all())
        truncado = (not terminado) and self.t >= self.T_max - 1e-9
        info = self._info_paso(info_esc)
        info['r'] = comp
        info['u_prop'] = u_prop
        info['u_q'] = u_q
        if terminado or truncado:
            info['metricas'] = self.metricas()
        return self._obs_todo(), r, terminado, truncado, info

    def _fantasmas_moviles(self):
        """avanza un tick los fantasmas móviles (rebotan en |x|, |y| <= 1.6) y hace aparecer nuevos con la tasa del episodio. Consume
        siempre los mismos números aleatorios por tick (independiente de las acciones)."""
        r = self.rng_fm
        u = r.random(6)
        for g in self.fm:
            g[0] += g[2] * PR.DC
            g[1] += g[3] * PR.DC
            for k in (0, 1):
                if abs(g[k]) > 1.6:
                    g[k] = math.copysign(1.6, g[k])
                    g[k + 2] = -g[k + 2]
        self.fm = [g for g in self.fm if g[4] > self.t]
        if self.fm_tasa > 0.0 and len(self.fm) < PR.FM_MAX and u[0] < self.fm_tasa * PR.DC:
            v = PR.FM_V[0] + (PR.FM_V[1] - PR.FM_V[0]) * u[1]
            a = 2.0 * math.pi * u[2]
            self.fm.append([-1.6 + 3.2 * u[3], -1.6 + 3.2 * u[4], v * math.cos(a), v * math.sin(a),
                            self.t + PR.FM_DUR[0] + (PR.FM_DUR[1] - PR.FM_DUR[0]) * u[5]])

    def _barridos(self, t0, t1):
        P = self.planta
        self._fantasmas_moviles()
        for i in range(self.N):
            rng = self.rng_det[i]
            L = self.lidar[i]
            while L.next_t <= t1 + 1e-9:
                ts = L.next_t
                L.next_t += 1.0 / L.s.fs
                if rng.random() < L.s.p_perdida:
                    continue
                tsg = round(ts / PR.DT_PHYS) * PR.DT_PHYS
                qi = P.pose_en(i, tsg)
                cab, ids = [], []
                for j in range(self.n_rob):
                    if j == i:
                        continue
                    qj = P.pose_en(j, tsg)
                    d = math.hypot(qj[0] - qi[0], qj[1] - qi[1])
                    if rng.random() < PR.pdet(self.robots[j].sensor.clase, d, self.pdesv[i, j]):
                        cab.append((qj[0], qj[1], PR.R_H))
                        ids.append(j)
                for k in range(PR.FM_MAX):                 # siempre FM_MAX sorteos por barrido (independiente de las acciones)
                    u = rng.random()
                    if k < len(self.fm):
                        g = self.fm[k]
                        d = math.hypot(g[0] - qi[0], g[1] - qi[1])
                        if u < PR.pdet('visible', d):
                            cab.append((g[0], g[1], PR.R_H))
                            ids.append(2500 + k)
                w_true = P.hist_q[i, P._idx(tsg), 4]
                rr, src = L.barrido(qi, w_true, cab, ids)
                op = P.odom_en(i, tsg)[:3]
                self.pend[i].append((tsg + L.s.lat, tsg, rr, src, op))
            self.pend[i].sort(key=lambda x: x[0])

    def _contactos(self):
        """contacto (primer tipo encontrado) y holgura mínima real de cada agente durante el tick."""
        P = self.planta
        N, R = self.N, self.n_rob
        idx = [(P.k - s) % PL.H_HIST for s in range(NSUB)]
        Q = P.hist_q[:, idx, :2]                                  # (R, NSUB, 2)
        holg = np.full(N, np.inf)
        cont = [None] * N
        for i in range(N):
            for j in range(R):
                if j == i:
                    continue
                d = float(np.min(np.hypot(Q[i, :, 0] - Q[j, :, 0], Q[i, :, 1] - Q[j, :, 1]))) - 2.0 * PR.R_B
                holg[i] = min(holg[i], d)
                if d < 0.0 and cont[i] is None:
                    cont[i] = 'robot'
            for s in range(0, NSUB, 2):
                hs = self.esc.holgura_estructura(Q[i, s, 0], Q[i, s, 1]) - PR.R_B
                holg[i] = min(holg[i], hs)
                if hs < 0.0 and cont[i] is None:
                    cont[i] = 'estructura'
        for i in range(N):
            if cont[i] is not None and self.contacto is None:
                self.contacto = cont[i]
                self.M['contactos'][cont[i]] += 1
        self.M['holgura_min'] = min(self.M['holgura_min'], float(np.min(holg)))
        return cont, holg

    # -- recompensa -----------------------------------------------------------------------------------------------
    def _recompensas(self, d_new, u_q, cont, holg):
        """tarea = −DC + γΦ(s′) − Φ(s) (Φ = −d_g real/V_MAX) + 2 al llegar (cero si ya había llegado);
        r_i = ŵ_i·tarea_i + Σ_{j≠i, j aprende} ŵ_j·tarea_j  (κ = 1)
            + contacto −100 + cercanía −4·DC·[max(0, 0.10 − c_i)/0.10]² + escudo −0.5·DC·(|Δv|/V_MAX + |Δω|/W_MAX) [ũ tras pendiente y Q]
            + suavidad −0.05·(|Δv^c|/V_MAX + |Δω^c|/W_MAX) [mandos enviados] + inversión −0.5 + giro −0.02·|ω real|·DC + lado −5
            + bloqueo −0.5·DC (quieto, sin llegar, más de 2 s)."""
        N, vm, wm = self.N, self.v_max, PR.W_MAX
        P = self.planta
        tarea = np.zeros(N)
        llega_ahora = np.zeros(N, bool)
        for i in range(N):
            if self.llego[i]:
                continue
            v, w = P.twist(i)
            if d_new[i] <= PR.ARRIVE and abs(v) < V_QUIETO:
                llega_ahora[i] = True
            tarea[i] = -PR.DC + (PR.GAMMA * (-d_new[i] / vm) - (-self.d_true[i] / vm)) + (2.0 if llega_ahora[i] else 0.0)
        aprende = np.array([g is None for g in self.guion])
        comp = {k: np.zeros(N) for k in ('tarea_propia', 'tarea_equipo', 'contacto', 'cercania', 'escudo', 'suavidad', 'inversion',
                                         'giro', 'lado', 'bloqueo')}
        for i in range(N):
            comp['tarea_propia'][i] = self.w_hat[i] * tarea[i]
            comp['tarea_equipo'][i] = sum(self.w_hat[j] * tarea[j] for j in range(N) if j != i and aprende[j])
            if cont[i] is not None:
                comp['contacto'][i] = -100.0
            comp['cercania'][i] = -4.0 * PR.DC * (max(0.0, 0.10 - holg[i]) / 0.10) ** 2
            if not self.llego[i] and self.guion[i] not in ('quieto',):
                comp['escudo'][i] = -0.5 * PR.DC * (abs(self.u_env[i, 0] - u_q[i, 0]) / vm + abs(self.u_env[i, 1] - u_q[i, 1]) / wm)
            comp['suavidad'][i] = -0.05 * (abs(self.u_env[i, 0] - self.u_env_prev[i, 0]) / vm +
                                           abs(self.u_env[i, 1] - self.u_env_prev[i, 1]) / wm)
            # inversión de giro (ω enviada, |ω| >= Q_W1, signo opuesto al anterior a < 3 s)
            wc = self.u_env[i, 1]
            if abs(wc) >= PR.Q_W1:
                sg = math.copysign(1.0, wc)
                if self.w_last_sgn[i] != 0 and sg != self.w_last_sgn[i] and self.t - self.t_last_sgn[i] < 3.0:
                    comp['inversion'][i] = -0.5
                    self.M['inversiones'][i] += 1
                self.w_last_sgn[i] = sg
                self.t_last_sgn[i] = self.t
            v, w = P.twist(i)
            comp['giro'][i] = -0.02 * abs(w) * PR.DC
            if not self.llego[i]:
                self.M['t_nav'][i] += PR.DC
                self.M['giro'][i] += abs(w) * PR.DC
                self.M['dist'][i] += abs(v) * PR.DC
                self.M['ticks'][i] += 1
                if abs(v) < V_QUIETO and not llega_ahora[i]:
                    self.t_quieto[i] += PR.DC
                    self.M['parado'][i] += PR.DC
                else:
                    self.t_quieto[i] = 0.0
                if self.t_quieto[i] > 2.0 and self.guion[i] != 'quieto':
                    comp['bloqueo'][i] = -0.5 * PR.DC
        for i, pen in self._lado().items():
            comp['lado'][i] += pen
        for i in range(N):
            if llega_ahora[i]:
                self.llego[i] = True
                self.T_lleg[i] = self.t
        r = sum(comp.values())
        # fantasmas (procedencia oculta) para las métricas
        for i in range(N):
            for p in self.per[i]['pistas']:
                if p['_src'] is None or p['_src'] < 0:
                    if p['movil']:
                        self.M['fant_mov'] += 1
                    else:
                        self.M['fant_est'] += 1
                else:
                    self.M['reales'] += 1
            self.M['ticks_tot'] += 1
        return r, comp

    def _lado(self):
        """encuentros de frente (verdad): rumbos opuestos ±45° y |b| inicial < 0.3 m al entrar a D_ENC; al cruzarse (el otro pasa de
        delante a detrás de mí) se registra el lado. −5 si pasé con el otro a mi DERECHA (paso por la izquierda)."""
        P = self.planta
        pen = {}
        mov = [i for i in range(self.N) if self.guion[i] not in ('quieto',)]
        for a in range(len(mov)):
            for bb in range(a + 1, len(mov)):
                i, j = mov[a], mov[bb]
                qi, qj = P.q[i], P.q[j]
                d = math.hypot(qj[0] - qi[0], qj[1] - qi[1])
                key = (i, j)
                e = self.enc.get(key)
                if e is None:
                    if d <= PR.D_ENC and abs(wrap(qi[2] - qj[2] - math.pi)) <= math.radians(45):
                        vi, _ = P.twist(i)
                        vj, _ = P.twist(j)
                        rvx = vi * math.cos(qi[2]) - vj * math.cos(qj[2])
                        rvy = vi * math.sin(qi[2]) - vj * math.sin(qj[2])
                        n = math.hypot(rvx, rvy)
                        if n > 0.02:
                            b = (rvx * (qj[1] - qi[1]) - rvy * (qj[0] - qi[0])) / n
                            if abs(b) < 0.3:
                                self.enc[key] = dict(b0=b, hecho={i: False, j: False})
                    continue
                if d > PR.D_ENC + 0.3:
                    del self.enc[key]
                    continue
                for (me, ot) in ((i, j), (j, i)):
                    if e['hecho'][me]:
                        continue
                    qm, qo = P.q[me], P.q[ot]
                    c, s = math.cos(qm[2]), math.sin(qm[2])
                    rx = c * (qo[0] - qm[0]) + s * (qo[1] - qm[1])
                    ry = -s * (qo[0] - qm[0]) + c * (qo[1] - qm[1])
                    if rx <= 0.0:
                        e['hecho'][me] = True
                        izq = ry < 0.0                     # el otro quedó a mi derecha: pasé por la izquierda
                        self.M['lados'].append('izquierda' if izq else 'derecha')
                        if izq:
                            pen[me] = pen.get(me, 0.0) - 5.0
        return pen

    # -- info y métricas -----------------------------------------------------------------------------------------
    def _info_paso(self, info_esc):
        return dict(t=self.t, sigma_ef=np.array([n.sigma_ef() for n in self.n13]), t_b=np.array([n.t_b for n in self.n13]),
                    escudo=info_esc, llego=self.llego.copy(), v_max=self.v_max, estrato=self.cfg.estrato)

    def metricas(self):
        N, M = self.N, self.M
        T = np.where(self.llego, self.T_lleg, self.T_max)
        if self.contacto is not None:
            T = np.full(N, 2.0 * self.T_max)
        Js = float(np.mean(self.w_hat * T))
        nav = np.maximum(M['t_nav'], 1e-9)
        return dict(estrato=self.cfg.estrato, familia=self.esc.familia, N=N, n_quietos=self.n_rob - N, v_max=self.v_max,
                    exito=bool(self.llego.all() and self.contacto is None), contacto=self.contacto, contactos=dict(M['contactos']),
                    holgura_min=float(M['holgura_min']), T_llegada=[None if np.isnan(x) else float(x) for x in self.T_lleg],
                    J_sigma=Js, inversiones_por_min=[float(M['inversiones'][i] / (nav[i] / 60.0)) if M['t_nav'][i] > 0 else 0.0
                                                     for i in range(N)],
                    frac_parado=[float(M['parado'][i] / nav[i]) if M['t_nav'][i] > 0 else 0.0 for i in range(N)],
                    giro_por_metro=[float(M['giro'][i] / max(M['dist'][i], 1e-3)) for i in range(N)],
                    lados=list(M['lados']), frac_escudo=[float(M['escudo'][i] / max(M['ticks'][i], 1)) for i in range(N)],
                    fantasmas_moviles_por_tick=M['fant_mov'] / max(M['ticks_tot'], 1),
                    fantasmas_estaticos_por_tick=M['fant_est'] / max(M['ticks_tot'], 1),
                    pistas_reales_por_tick=M['reales'] / max(M['ticks_tot'], 1), t_fin=self.t,
                    fuera_contrato=[bool(r.fuera_contrato) for r in self.robots[:N]],
                    episodio_fuera_contrato=bool(any(r.fuera_contrato for r in self.robots)), baja_vis=self.baja_vis,
                    clases=[r.sensor.clase for r in self.robots], perfiles_loc=[r.loc.perfil for r in self.robots[:N]],
                    fm_tasa=self.fm_tasa, T_max=self.T_max, d_meta_final=[float(x) for x in self.d_true],
                    llego_donde_creia=[bool(self._meta_rel(i)[0] <= PR.ARRIVE) for i in range(N)],
                    alfa_media=[float(M['alfa_m'][i]) if M['alfa_n'][i] else None for i in range(N)],
                    alfa_std=[float(math.sqrt(max(0.0, M['alfa_M2'][i] / M['alfa_n'][i]))) if M['alfa_n'][i] else None
                              for i in range(N)],
                    guiones=list(self.guion))
