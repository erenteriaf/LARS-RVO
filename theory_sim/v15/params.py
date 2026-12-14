"""V13: parámetros del simulador, la percepción, N13 y E13 (v13/ESPEC_IMPLEMENTACION.md §1; v13/doc/modelo_v13.tex tabla 4).

Clases de cada valor:
  [esp]      fijado por la especificación (incluye las decisiones del usuario del 2026-11-12: V_MAX ∈ {0.20, 0.30}, W_MAX = 1.2)
  [11-nov]   medido en la prueba física del 2026-11-11 (findings §AAAAAA-37); una corrida, se usa como RANGO
  [cand]     candidato de desarrollo (decisión de implementación, se congela con el protocolo)
Nada de esto es un protocolo congelado.

Los estratos (`ESTRATOS`) concretan lo que la especificación nombra sin dar números (§6, «Estratos»); los valores por estrato son
[cand] y están documentados en `sortear_episodio`.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from v15 import perfil as PF

# ---------------------------------------------------------------- geometría [esp]
R_B = 0.2301            # disco que cubre el cuerpo, centrado en el eje (paredes, cajas, estructura)
R_ROBOT = float(PF.valor('V15_R_ROBOT'))   # [v15] del perfil (v15: 0.18, el desplegado)   # [v14s, pedido del usuario 2026-11-19] radio de protección de CADA robot
# frente a OTROS robots (pistas); configurable con V14S_R_ROBOT (lo fija controlador_v14 --r-robot). Comentario original:
                        # separación mínima entre centros del escudo 2·R_ROBOT + C0 = 0.225 m (v14r: 0.485 m)
R_H = 0.036             # cabeza LIDAR (Ø72 mm)
B = 0.2057              # vía
R_W = 0.0547            # radio de rueda

# ---------------------------------------------------------------- tiempos [esp]
DT_PHYS = 0.01
DC = 0.1                # tick de control
T_P = 0.35              # latencia de percepción supuesta por el escudo (p95 medido)
T_B = 0.55              # frenado equivalente d_b = v·T_B [fase 1b: 0.55; especificación original 0.35]
T_S = T_P + DC + T_B    # 1.00 (0.80 antes)

# ---------------------------------------------------------------- límites [esp]
V_MAX_OPC = (0.20, 0.30)
W_MAX = 1.2
PEND_V = 1.5            # m/s² (pendiente del mando, en el entorno)
PEND_W = 3.0            # rad/s²
PEND_RUEDA = 40.0       # rad/s² (firmware)
WD_RELEVO = 0.25        # s: el relevo pone cero si el mando es más viejo
WD_FIRMWARE = 0.5       # s: el firmware pone cero sin mensajes

# ---------------------------------------------------------------- holguras [esp]
C0 = 0.025          # v14r: 0.05 -> 0.025 (mitad; R_B no cambia)
M_ORCA = 0.10           # radio combinado ORCA = 2·R_B + M_ORCA
TAU_S = 0.75          # v14r: 1.5 -> 0.75 (mitad)
TAU_D = 4.0
B0 = 0.15
D_ENC = 1.5
T_LATCH = 1.5
T_SIGMA = 3.0
T_GRACIA = 6.0         # [v15, REC-11] σ_ef no decae durante los primeros 6 s de bloqueo (las cesiones típicas duran 2–3.5 s)
ARRIVE = 0.15           # llegada verdadera
ARRIVE_STOP = 0.05      # el controlador frena al creerse a <= 5 cm
ARRIVE_REOPEN = 0.15    # y reabre si se cree a > 0.15 m
K_G = 1.0               # v_pref = min(V_MAX, K_G·d_g)
T_NH = float(PF.valor('V13B_T_NH'))   # [cand] horizonte del control NH (v12: 0.70); V14: V13B_T_NH (perfil v14: 1.4)
if not (math.isfinite(T_NH) and T_NH > 0.0):
    raise ValueError('V13B_T_NH=%r debe ser > 0' % PF.valor('V13B_T_NH'))
T_MAX = 90.0            # [v15] 90 s, como la duración de las corridas a bordo (V14: 60 s con V_MAX >= 0.20)
T_MAX_BAJA = 100.0      # [fase 2b] con V_MAX = 0.13 (visibilidad baja)
GAMMA = 0.995

# ---------------------------------------------------------------- cuantizador Q [esp]
Q_V0, Q_V1 = 0.02, 0.04
Q_W0, Q_W1 = 0.10, 0.20   # [fase 1b: giro mínimo en el sitio 0.20, anulación < 0.10; antes 0.075 / 0.15]

# ---------------------------------------------------------------- fantasmas MÓVILES [fase 2, A4]
FM_ESTRATOS = ('mezcla', 'fantasmas', 'medido')
FM_MAX = 2                  # activos a la vez
FM_V = (0.05, 0.30)         # m/s
FM_DUR = (2.0, 10.0)        # s
FM_TASA_MAX = 0.25          # apariciones por segundo; la tasa del episodio es U[0, FM_TASA_MAX] (calibrada en la prueba de A4)

# ---------------------------------------------------------------- visibilidad y V_MAX [fase 1b paso 2]
P_BAJA_VIS = 0.25       # episodio de visibilidad baja
P_POCO_BAJA = 0.5       # en él, cada robot es «poco» con p = 0.5 (al menos uno)
V_MAX_BAJA = 0.13       # (d_det − 2·R_B − C0)/(2·(T_conf + T_S)) con d_det = 0.85, T_conf = 0.3, T_S = 1.0
T_CONF = 0.3


def v_max_visibilidad(d_det):
    """cota de rapidez por visibilidad (fase 1b): v <= (d_det − 2R_B − C0)/(2(T_conf + T_S))."""
    return (d_det - 2.0 * R_B - C0) / (2.0 * (T_CONF + T_S))

# ---------------------------------------------------------------- LIDAR [esp]
N_RAYOS = 360
SIG_RANGO = 0.002
R_MAX_LIDAR = 12.0
R_MIN_LIDAR = 0.15      # [cand] rango mínimo del RPLIDAR (los registros no tienen retornos < 0.108 m)
# visibilidad de la cabeza por barrido, por clase del blanco: nodos (d, p) [esp, de §AAAAAA-37.2]
PDET = {
    'visible': ((0.5, 0.95), (1.0, 0.70), (1.5, 0.75), (2.0, 0.65), (2.6, 0.60), (3.5, 0.20)),
    'poco': ((0.5, 1.0), (0.85, 0.52), (1.15, 0.20), (2.0, 0.15), (2.6, 0.05), (3.5, 0.0)),
}
P_POCO = 0.35
PDET_DESV = 0.15        # ± por episodio (por par ordenado)

# ---------------------------------------------------------------- arena [esp]
ARENA = 4.0
CUBO_LARGO, CUBO_FONDO = 0.6, 0.4
MARGEN_ESTRUCTURA = R_B + 0.25
SEP_INICIOS = 0.9


def _leer_alfa():
    """V14 (variable de entorno V13B_ALFA leída AL IMPORTAR): 'orig' (por defecto) o 'base,pend,amp'. Con números:
    α(σ) = base + pend·(0.5 − σ) y α objetivo = clip(α(σ_ef) + amp·a, 0, 1). Devuelve (cfg, α_min, α_max, amp)."""
    txt = PF.valor('V13B_ALFA')
    if txt == 'orig':
        return 'orig', 0.5, 1.5, 0.5
    try:
        v = tuple(float(x) for x in txt.split(','))
    except ValueError:
        v = ()
    if len(v) != 3 or not all(math.isfinite(x) for x in v):
        raise ValueError("V13B_ALFA=%r no es 'orig' ni tres números 'base,pend,amp'" % txt)
    return v, 0.0, 1.0, v[2]


ALFA_CFG, ALFA_MIN, ALFA_MAX, ALFA_AMP = _leer_alfa()


# ---------------------------------------------------------------- [v15] variantes y prioridad
VARIANTES = ('mano', 'aprendida')
V_MAX_V15 = 0.20        # [v15, S2R-3] v_max fija: la desplegada (sin 0.30 ni 0.13; las clases de visibilidad se mantienen)
BETA_PESO = math.log(10.0)   # [v15] pesos de entrenamiento w(σ) = exp(β σ): σ = 1 pesa 10 veces a σ = 0 (V14: 2^(2σ−1), 4:1)


def pend_regla(variante):
    """pendiente de la regla a mano α(σ) = base + pend·(0.5 − σ): 0.5 en 'mano' (la de V14), 0 en 'aprendida' (sin regla)."""
    if variante not in VARIANTES:
        raise ValueError('variante %r no es una de %s' % (variante, VARIANTES))
    return ALFA_CFG[1] if variante == 'mano' else 0.0


def alpha_de_sigma(s, pend=None):
    """α(σ) = 3/2 − σ [esp]; con V13B_ALFA numérico, base + pend·(0.5 − σ) (sin recortar). [v15] pend explícita (variante)."""
    if ALFA_CFG == 'orig':
        return 1.5 - s
    return ALFA_CFG[0] + (ALFA_CFG[1] if pend is None else pend) * (0.5 - s)


def alfa_guion(g):
    """α fija de los guiones: orig asertivo ½, tímido 3/2; con V13B_ALFA numérico asertivo max(0, base − 0.4), tímido 1.
    None para los demás."""
    if g == 'asertivo':
        return 0.5 if ALFA_CFG == 'orig' else max(0.0, ALFA_CFG[0] - 0.4)
    if g == 'timido':
        return 1.5 if ALFA_CFG == 'orig' else 1.0
    return None


def sigma_ef(s, t_b):
    """[v15] σ_ef = 0.5 + (σ − 0.5)·exp(−max(0, t_b − T_GRACIA)/T_SIGMA) (V14: sin gracia)."""
    return 0.5 + (s - 0.5) * math.exp(-max(0.0, t_b - T_GRACIA) / T_SIGMA)


def peso(s):
    """w(σ) = 2^(2σ−1) (V14; en V15 es el peso PRIMARIO de evaluación de J_σ, MET-6)."""
    return 2.0 ** (2.0 * s - 1.0)


def peso_v15(s):
    """[v15] peso de ENTRENAMIENTO dentro de las ventanas de conflicto disputadas: exp(β σ), 10:1."""
    return math.exp(BETA_PESO * s)


def pdet(clase, d, desv=0.0):
    nodos = PDET[clase]
    ds = [n[0] for n in nodos]
    ps = [n[1] for n in nodos]
    if d <= ds[0]:
        p = ps[0]
    else:
        p = float(np.interp(d, ds, ps, right=0.0))
    return min(1.0, max(0.0, p + desv))


# ---------------------------------------------------------------- realizaciones por robot y episodio
@dataclass
class PlantaP:
    d: tuple = (0.15, 0.15)          # retardo puro por rueda (l, r), s
    zeta: tuple = (0.5, 0.5)         # amortiguamiento por rueda
    wn: float = 6.5                  # rad/s
    dz: float = 0.45                 # zona muerta de rueda, rad/s
    g: tuple = (1.0, 1.0)            # ganancia por rueda
    dir_sgn: int = 0                 # sentido de giro con ganancia extra (+1 CCW, −1 CW, 0 ninguno)
    dir_f: float = 1.0
    d_w_extra: float = 0.0           # retardo adicional sólo de la componente de giro [fase 1b paso 3]
    s_th_pos: float = 1.0            # odometría: escala de giro CCW
    s_th_neg: float = 1.0            # odometría: escala de giro CW
    s_d: float = 1.0                 # odometría: escala de distancia
    kappa: float = 0.0               # odometría: deriva, rad/m
    lat_odo: float = 0.08            # latencia de la odometría, s
    k_w: float = 1.0                 # [v15] ganancia de giro del cuerpo (ω real / ω mandado)
    v_dz: float = 0.0                # [v15] zona muerta del cuerpo en v (m/s)
    w_dz: float = 0.0                # [v15] zona muerta del giro en el sitio (rad/s)


@dataclass
class SensorP:
    fs: float = 7.25                 # Hz
    lat: float = 0.30                # sello -> uso, s
    p_perdida: float = 0.0           # barridos perdidos
    clase: str = 'visible'           # cómo lo ven los demás
    p_w_rango: tuple = (0.85, 1.0)   # retorno de estructura por segmento
    racha: tuple = (3.0, 8.0)        # longitud de correlación angular de las pérdidas (rayos)
    tasa_trans: float = 0.0          # transitorios por barrido


@dataclass
class LocP:
    perfil: str = 'externa'          # 'externa' | 'mapa' | 'medido'
    err_rumbo0: float = 0.0          # rad, error del rumbo inicial creído
    # externa
    sig_p: float = 0.003
    sig_th: float = math.radians(0.5)
    lat: float = 0.02
    # mapa (OU)
    ou_p: float = 0.04
    ou_th: float = math.radians(2.5)
    ou_tau: float = 5.0
    tasa_salto_mapa: float = 1.0 / 60.0    # [v15, S2R-5] saltos de 0.1–0.3 m cada ~60 s
    sesgo: tuple = (0.0, 0.0)               # [v15, S2R-5] sesgo de posición por robot y episodio (|b| <= 0.07 m, como r3)
    # medido
    tasa_salto: float = 1.0 / 40.0
    t_salto0: float = 3.0


@dataclass
class RobotP:
    planta: PlantaP = field(default_factory=PlantaP)
    sensor: SensorP = field(default_factory=SensorP)
    loc: LocP = field(default_factory=LocP)
    fuera_contrato: bool = False     # retardo de cola (> 0.30 s)


ESTRATOS = ('nominal', 'pose', 'fantasmas', 'latencia', 'dinamica', 'medido', 'mezcla', 'baja_vis')


def _u(rng, a, b):
    return float(rng.uniform(a, b))


def _planta_aleatoria(rng, p_cola=0.02):
    """tabla 4 del documento / §1 de la especificación."""
    cola = []

    def ret():
        if rng.random() < p_cola:
            cola.append(True)
            return _u(rng, 0.45, 0.70)
        return _u(rng, 0.08, 0.30)            # [v15] 0.08–0.30 (medido 0.10–0.27)
    d = (ret(), ret())
    dir_sgn, dir_f = 0, 1.0
    if rng.random() < 0.2:
        dir_sgn = 1 if rng.random() < 0.5 else -1
        dir_f = _u(rng, 1.0, 1.45)
    # fase 1b: frenado equivalente d + 2ζ/ω_n <= 0.30 + 1.4/6 = 0.533 s <= T_B (dentro de contrato)
    zeta, wn = (_u(rng, 0.20, 0.70), _u(rng, 0.20, 0.70)), _u(rng, 6.0, 12.0)
    dz = _u(rng, 0.15, 0.35)
    P = PlantaP(d=d, zeta=zeta, wn=wn, dz=dz, d_w_extra=_u(rng, 0.0, 0.15),
                g=(_u(rng, 0.90, 1.10), _u(rng, 0.90, 1.10)), dir_sgn=dir_sgn, dir_f=dir_f,
                s_th_pos=_u(rng, 0.94, 1.10), s_th_neg=_u(rng, 0.94, 1.10), s_d=_u(rng, 0.98, 1.05),
                kappa=math.radians(_u(rng, -8.0, 4.0)), lat_odo=_u(rng, 0.07, 0.10))
    # [v15, S2R-5] ganancia de giro: 85 % U[0.8, 1.25], 15 % U[0.45, 0.8] (r4 midió 0.47); zona muerta del cuerpo
    P.k_w = _u(rng, 0.8, 1.25) if rng.random() < 0.85 else _u(rng, 0.45, 0.8)
    P.v_dz, P.w_dz = _u(rng, 0.02, 0.05), _u(rng, 0.10, 0.20)
    if P.k_w < 0.7:
        cola.append(True)                     # [v15, IMP-9] fuera del contrato del escudo (predice con el ω mandado)
    return P, bool(cola)


def _loc_aleatoria(rng, perfil=None):
    if perfil is None:
        u = rng.random()
        perfil = 'mapa' if u < 0.95 else 'medido'   # [v15] a bordo: mapa+ICP; 95 % mapa, 5 % medido (S2R proponía 15 %: con 15 % el
        # 90 % de las llegadas «medido» quedaban a > 0.25 m y el éxito real caía a 0.6; en la arena el error final fue 6–13 cm), 0 % externa
    L = LocP(perfil=perfil, err_rumbo0=math.radians(_u(rng, -8.0, 8.0)))
    if perfil == 'externa':
        L.lat = _u(rng, 0.010, 0.030)
    elif perfil == 'mapa':
        L.ou_p = _u(rng, 0.015, 0.06)              # [v15, S2R-5] p95 radial 4–15 cm (medido 5–19 cm con saltos)
        L.ou_th = math.radians(_u(rng, 2.0, 3.0))
        rb, ab = _u(rng, 0.0, 0.07), _u(rng, -math.pi, math.pi)
        L.sesgo = (rb * math.cos(ab), rb * math.sin(ab))
    else:
        L.t_salto0 = _u(rng, 1.0, 5.0)
    return L


def sortear_robot(rng, estrato):
    """realización de UN robot para el estrato dado (los valores por estrato son [cand]).

    nominal   planta nominal, odometría ideal, LIDAR 7.25 Hz / 0.30 s, estructura casi continua (p_w 0.85–1), sin transitorios,
              clase visible, localización externa sin error inicial.
    pose      nominal + localización «medido» (saltos 5–21°) + odometría aleatorizada + rumbo inicial ±8°.
    fantasmas nominal + p_w 0.4–0.6 y transitorios 0.15–0.3 por barrido.
    latencia  nominal + retardo 0.20–0.30 s (cola 0.45–0.70 con p = 0.1), LIDAR 6.5–7 Hz, latencia 0.33–0.40 s, 3 % de pérdidas,
              odometría con 0.10 s.
    dinamica  nominal + ζ 0.30–0.40, ω_n 4–6, zona muerta 0.50–0.60, ganancias 0.9–1.1 y factor direccional 1.2–1.45 siempre.
    medido    como el 11-nov: todo aleatorizado, p_w 0.4–0.7, transitorios; localización «externa» desde la fase 1b (antes «medido»).
    mezcla    aleatorización completa de la tabla 4 (el de entrenamiento).
    baja_vis  [fase 1b] planta y sensores nominales, episodio SIEMPRE de visibilidad baja (la clase y V_MAX los fija el entorno).
    Desde la fase 1b (paso 2) la clase de visibilidad de cada robot y V_MAX los decide el entorno por episodio (ver entorno.py).
    """
    if estrato not in ESTRATOS:
        raise ValueError('estrato desconocido %r' % estrato)
    R = RobotP()
    R.planta.dz, R.planta.d_w_extra = 0.25, 0.075                 # planta nominal de la fase 1b
    if estrato in ('nominal', 'baja_vis'):
        return R
    if estrato == 'pose':
        P, _ = _planta_aleatoria(rng, 0.0)
        R.planta.s_th_pos, R.planta.s_th_neg, R.planta.s_d, R.planta.kappa = P.s_th_pos, P.s_th_neg, P.s_d, P.kappa
        R.loc = _loc_aleatoria(rng, 'medido')
        return R
    if estrato == 'fantasmas':
        R.sensor.p_w_rango = (0.4, 0.6)
        R.sensor.tasa_trans = _u(rng, 0.15, 0.30)
        return R
    if estrato == 'latencia':
        cola = []

        def ret():
            if rng.random() < 0.1:
                cola.append(True)
                return _u(rng, 0.45, 0.70)
            return _u(rng, 0.20, 0.30)
        R.planta.d = (ret(), ret())
        R.fuera_contrato = bool(cola)
        R.planta.lat_odo = 0.10
        R.sensor.fs = _u(rng, 6.5, 7.0)
        R.sensor.lat = _u(rng, 0.33, 0.40)
        R.sensor.p_perdida = 0.03
        return R
    if estrato == 'dinamica':
        R.planta.zeta = (_u(rng, 0.20, 0.30), _u(rng, 0.20, 0.30))   # sobrepaso alto pero dentro de contrato
        R.planta.wn = _u(rng, 6.0, 8.0)
        R.planta.dz = _u(rng, 0.30, 0.35)
        R.planta.g = (_u(rng, 0.90, 1.10), _u(rng, 0.90, 1.10))
        R.planta.dir_sgn = 1 if rng.random() < 0.5 else -1
        R.planta.dir_f = _u(rng, 1.2, 1.45)
        return R
    # medido y mezcla
    P, cola = _planta_aleatoria(rng)
    R.planta, R.fuera_contrato = P, cola
    R.sensor = SensorP(fs=_u(rng, 6.5, 8.0), lat=_u(rng, 0.25, 0.40), p_perdida=_u(rng, 0.01, 0.03),
                       clase='poco' if rng.random() < (0.5 if estrato == 'medido' else P_POCO) else 'visible',
                       p_w_rango=(0.4, 0.7) if estrato == 'medido' else (0.4, 1.0), racha=(3.0, 8.0),
                       tasa_trans=_u(rng, 0.1, 0.3) if estrato == 'medido' else _u(rng, 0.0, 0.3))
    if estrato == 'medido':
        # fase 1b paso 4: localización externa (decisión L1 del usuario: OptiTrack); los saltos quedan en el estrato «pose»
        R.loc = _loc_aleatoria(rng, 'externa')
    else:
        R.loc = _loc_aleatoria(rng, None)
    return R


def frenado_equivalente(pp):
    """d + 2ζ/ω_n (s) del peor lado: distancia de frenado ≈ v·(esto) para la componente lineal."""
    return max(pp.d) + max(2.0 * z / pp.wn for z in pp.zeta)
