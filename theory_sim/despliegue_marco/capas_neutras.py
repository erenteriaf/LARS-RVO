"""[paquete 2, findings §AAAAAA-129 + enmiendas 1–2] Capas de los marcos MN (neutro) y M0 (puro), con la MISMA interfaz que
`v15.capas.Capas` (llegada, desconocidos, salida, enviado; atributos llego / motivo_llegada / n), para sustituir al objeto capas de V15
sin tocar v15/.

MN — criterios de neutralidad (fijados antes de evaluar):
  N1 entradas: percepción, twist medido, mando propuesto y (sólo C5) meta relativa; nunca σ, α, lados ni estado del planificador.
  N2 el escudo sólo FRENA: el primero admisible de la secuencia fija de E13 (propuesto, v·{0.75, 0.5, 0.25}, (0, ω), (0, 0)).
  N3 parámetros de la especificación o de mediciones del marco (ε de pista quieta: calibrado con un planificador «ciego», enmienda 2).
  N4 no genera movimiento que el planificador no propuso, salvo la maniobra de C5 neutra (disparo y forma independientes del planificador).
Frontera método/marco (enmienda 2, H2): C1 (v mínima) y C2 (anti-inversiones) son parte de los brazos N13 (V15a, B1, B1h) y viajan con
ellos también en MN (`envoltura_n13=True`, mismo código y orden que v15.capas con EN en lugar de E13); los comparadores no las llevan.
Se mantienen para todos: pendiente, Q (zona muerta), desconocidos, llegada por pose creída + C3, parar en llegada.

EN = el predicado geométrico de E13 (núcleos numba de `v15.escudo` sin cambios) con márgenes neutros; con `MARGENES_E13` es E13 bit a bit
(prueba). Los núcleos usan R_B + RZ + C0_v15 + ε(s), así que los márgenes se fijan con RZ y ε por categoría de obstáculo.

M0 — marco «puro» (secundario, H9-a): sin pendiente, Q, escudo ni C1–C5; sólo llegada por pose creída (sin C3) y recorte a límites.
"""
import math
from collections import deque

from v15 import capas as CA
from v15 import escudo as ES
from v15 import params as PR

# --------------------------------------------------------------------------------------------------- márgenes
MARGENES_E13 = dict(r_par=2.0 * PR.R_ROBOT, c0=PR.C0, eps_movil=ES.EPS_MOVIL, eps_quieta=ES.EPS_ESTATICA)
EPS_QUIETA_N = 0.0           # CALIBRADO 2026-12-08 con despliegue_marco/calibrar_eps.py (regla de la enmienda 2, H1): 200 episodios
                             # 147.1 M con planificador ciego; 0 contactos robot-robot con TODOS los ε {0, .025, .05, .10, .15} -> el menor
MARGENES_N = dict(r_par=2.0 * PR.R_B,         # 0.4602: discos que cubren a cada SWAN (E13: 2·R_ROBOT = 0.36, elegido por desempeño)
                  c0=0.05,                    # especificación original (E13: 0.025, elegido por desempeño)
                  eps_movil=0.15,             # medido: error de velocidad de pistas p90 0.19 m/s (igual que E13)
                  eps_quieta=EPS_QUIETA_N)

# --------------------------------------------------------------------------------------------------- C5 neutra (a priori)
T_VENTANA = 5.0              # s sin progreso para disparar
D_DESPLAZ = 0.10             # m: ∫|v_med|dt mínimo en la ventana
D_PROGRESO = 0.10            # m: reducción mínima de la distancia creída a la meta en la ventana
D_MOVIL_CERCA = 2.0          # m: con una pista MÓVIL más cerca no se dispara (ceder el paso no es un atasco)
W_MANIOBRA = 0.8             # rad/s (giro en el sitio; el mismo valor que la C5 de V15)
TOL_GIRO = math.radians(15.0)
T_GIRO_MAX = 3.0
V_AVANCE = 0.10              # m/s (la mitad de v_max)
T_AVANCE = 2.0
T_ENFRIAR = 3.0
HUECO_MAX = 1.0              # s: un hueco mayor entre muestras reinicia la ventana (auditoría F2: ciclos de 200–300 ms a bordo)


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def margenes_vigentes():
    mg = dict(MARGENES_N)
    mg['eps_quieta'] = EPS_QUIETA_N
    if mg['eps_quieta'] is None:
        raise RuntimeError('ε de pista quieta de EN sin calibrar (despliegue_marco/calibrar_eps.py, §129 enmienda 2)')
    return mg


def _obstaculos_m(estructura, pistas, tentativas, v_max, mg):
    """(Z, Z0, V, RZ, RATE): geometría y modo de pistas de E13 (`ES._obstaculos`), márgenes de `mg` por categoría."""
    Z, Z0, V, RZ, RATE = ES._obstaculos(estructura, pistas, tentativas, v_max, mg['eps_movil'], ES.PISTA)
    ne, npi = len(estructura), len(pistas)
    dC0 = mg['c0'] - PR.C0
    rz_rob = mg['r_par'] - PR.R_B + dC0
    RZ = RZ.copy()
    RATE = RATE.copy()
    RZ[:ne] = dC0
    RATE[:ne] = 0.0
    for k, p in enumerate(pistas):
        RZ[ne + k] = rz_rob
        RATE[ne + k] = mg['eps_movil'] if p['movil'] else mg['eps_quieta']
    RZ[ne + npi:] = rz_rob
    RATE[ne + npi:] = v_max
    return Z, Z0, V, RZ, RATE


def escudo_neutro(estructura, pistas, tentativas, v_med, u_prop, v_max, margenes=None):
    """EN: misma secuencia de candidatos que E13 (sólo frena), márgenes neutros. Devuelve (v, ω, info) como `v15.escudo.escudo`.
    Sin σ ni estado del planificador (N1). `margenes`: dict r_par, c0, eps_movil, eps_quieta (por omisión los neutros vigentes)."""
    mg = margenes_vigentes() if margenes is None else margenes
    v, w = float(u_prop[0]), float(u_prop[1])
    cands = [(v, w)] + [(v * e, w) for e in ES.ESCALAS] + [(0.0, w), (0.0, 0.0)]
    seg = ES.PISTA == 'segmento'
    Z, Z0, V, RZ, RATE = _obstaculos_m(estructura, pistas, tentativas, v_max, mg)
    if seg:
        Z, V, RZ, RATE, Z0 = ES._filtrar(Z, V, RZ, RATE, max(v, abs(v_med)), Z0)
    else:
        Z, V, RZ, RATE = ES._filtrar(Z, V, RZ, RATE, max(v, abs(v_med)))
    traj = ES.np.empty((ES.N_MUESTRAS, 2))
    margen = 1e9
    for i, (vc, wc) in enumerate(cands):
        ES._trayectoria(float(v_med), vc, wc, ES.T_HOLD, ES.T_RAMPA, traj)
        if Z.shape[0] == 0:
            margen = 1e9
        elif seg:
            margen = ES._margen_seg(traj, Z, Z0, V, RZ, RATE)
        else:
            margen = ES._margen(traj, Z, V, RZ, RATE)
        if margen >= 0.0 or i == len(cands) - 1:
            return vc, wc, dict(idx=i, intervino=i > 0, margen=float(margen), admisible=margen >= 0.0)


def direccion_libre(sectores, b):
    """ángulo (marco del robot) del sector de 10° más libre dentro de ±90° de la meta; empates: el más cercano a la meta y, si siguen
    empatados (simétricos), el de ángulo positivo."""
    best = None
    K = len(sectores)
    for k in range(K):
        a = wrap(2.0 * math.pi * k / K)
        if abs(wrap(a - b)) > math.pi / 2 + 1e-9:
            continue
        key = (-round(float(sectores[k]), 2), round(abs(wrap(a - b)), 9), -a)
        if best is None or key < best[0]:
            best = (key, a)
    return b if best is None else best[1]


class CapasNeutras(CA.Capas):
    """MN. Hereda llegada (+ C3), desconocidos y enviado (estado de C2) de v15.capas.Capas; sustituye salida."""

    def __init__(self, envoltura_n13=False, margenes=None):
        super().__init__(eps_movil=MARGENES_N['eps_movil'], activas=True)
        self.mg = margenes_vigentes() if margenes is None else dict(margenes)
        self.envoltura_n13 = bool(envoltura_n13)
        self.hist = deque()                 # (t, |v_med|, d_g)
        self.maniobra = None                # None | dict(fase, t0, delta)
        self.n.update(c5n_disparo=0, c5n_giro_cortado=0, c5n_avance_cortado=0, en_intervino=0, en_sin_admisible=0)
        self.marco = 'MN'

    def _en(self, per, v_med, u, vm):
        return escudo_neutro(per['estructura'], per['pistas'], per['tentativas'], v_med, u, vm, self.mg)

    # -- C5 neutra ------------------------------------------------------------------------------------------------
    def _registrar(self, t, v_med, dg):
        if self.hist and t - self.hist[-1][0] > HUECO_MAX:
            self.hist.clear()
        self.hist.append((t, abs(v_med), dg))
        while self.hist and t - self.hist[0][0] > T_VENTANA + 1e-9:
            self.hist.popleft()

    def _atascado(self, t, per):
        if len(self.hist) < 2 or t - self.hist[0][0] < T_VENTANA - 0.05:
            return False
        h = list(self.hist)                       # auditoría F2: ∫|v|dt con el dt REAL entre muestras (a bordo el ciclo varía)
        desplaz = sum(b[1] * (b[0] - a[0]) for a, b in zip(h, h[1:]))
        progreso = self.hist[0][2] - self.hist[-1][2]
        if desplaz >= D_DESPLAZ or progreso >= D_PROGRESO:
            return False
        return not any(p['movil'] and math.hypot(p['x'], p['y']) < D_MOVIL_CERCA for p in per['pistas'])

    def _mando_maniobra(self, t, b):
        m = self.maniobra
        if m['fase'] == 'girar':
            err = wrap(m['delta'] + b)
            if abs(err) < TOL_GIRO or t - m['t0'] > T_GIRO_MAX:
                m.update(fase='avanzar', t0=t)
            else:
                return (0.0, math.copysign(W_MANIOBRA, err))
        if m['fase'] == 'avanzar':
            if t - m['t0'] > T_AVANCE:
                m.update(fase='enfriar', t0=t)
            else:
                return (V_AVANCE, 0.0)
        if m['fase'] == 'enfriar' and t - m['t0'] > T_ENFRIAR:
            self.maniobra = None
            self.hist.clear()
        return None

    # -- salida -------------------------------------------------------------------------------------------------------
    def salida(self, t, ut, u_env, per, v_med, dg, b, vm):
        info = {}
        fase = None
        if self.maniobra is not None and math.isfinite(b):
            um = self._mando_maniobra(t, b)
            if um is not None:
                ut = um
                fase = self.maniobra['fase']
        info['c5n'] = fase
        n13 = self.envoltura_n13 and fase is None          # la envoltura de N13 no toca la maniobra del marco
        v0, w0 = u_env
        v = v0 + min(PR.PEND_V * PR.DC, max(-PR.PEND_V * PR.DC, ut[0] - v0))
        w = w0 + min(PR.PEND_W * PR.DC, max(-PR.PEND_W * PR.DC, ut[1] - w0))
        v, w = CA.cuantizar(v, w)
        info['u_pre_c2'] = (v, w)
        encuentro = any(math.hypot(p['x'], p['y']) < CA.D_ENCUENTRO for p in per['pistas'])
        info['encuentro'] = encuentro
        if (n13 and encuentro and abs(w) >= PR.Q_W1 and self.w_sgn_f != 0 and math.copysign(1.0, w) != self.w_sgn_f
                and t - self.t_w_f < CA.T_INV_FINAL):
            w = 0.0
            self.n['inv_final'] += 1
        info['u_q'] = (v, w)
        ve, we, ie = self._en(per, v_med, (v, w), vm)
        info['escudo'] = ie
        if ie['intervino']:
            self.n['en_intervino'] += 1
        if not ie['admisible']:
            self.n['en_sin_admisible'] += 1
        if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
            we = math.copysign(PR.Q_W1, we)
        if n13 and 0.0 < ve < CA.V_MIN:
            vc, wc, ic = self._en(per, v_med, (CA.V_MIN, we), vm)
            if not ic['intervino']:
                ve = CA.V_MIN
                self.n['v_min_sube'] += 1
            else:
                ve = 0.0
                self.n['v_min_cero'] += 1
            if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
                we = math.copysign(PR.Q_W1, we)
        if (n13 and encuentro and ve == 0.0 and abs(we) >= PR.Q_W1 and self.w_sgn_f != 0
                and math.copysign(1.0, we) != self.w_sgn_f and t - self.t_w_f < CA.T_INV_FINAL):
            we = 0.0
            self.n['inv_final'] += 1
        if fase == 'girar' and ie['intervino']:
            self.n['c5n_giro_cortado'] += 1
        if fase == 'avanzar' and ve <= 0.0:
            self.n['c5n_avance_cortado'] += 1
            self.maniobra.update(fase='enfriar', t0=t)
        if not self.llego and math.isfinite(dg):
            self._registrar(t, v_med, dg)
            if self.maniobra is None and math.isfinite(b) and self._atascado(t, per):
                th = direccion_libre(per['sectores'], b)
                self.maniobra = dict(fase='girar', t0=t, delta=wrap(th - b))
                self.n['c5n_disparo'] += 1
                info['c5n'] = 'disparo'
        if not self.llego and dg <= PR.ARRIVE:
            ve, we = 0.0, 0.0
            self.n['parar_en_llegada'] += 1
        return ve, we, info


class CapasPuras(CA.Capas):
    """M0 (secundario): llegada por pose creída sin C3; el mando propuesto sale recortado a límites, sin pendiente, Q ni escudo."""

    def __init__(self):
        super().__init__(activas=False)
        self.marco = 'M0'

    def salida(self, t, ut, u_env, per, v_med, dg, b, vm):
        ve = min(vm, max(0.0, float(ut[0])))
        we = min(PR.W_MAX, max(-PR.W_MAX, float(ut[1])))
        return ve, we, dict(u_pre_c2=(ve, we), u_q=(ve, we), encuentro=False,
                            escudo=dict(idx=0, intervino=False, margen=float('nan'), admisible=True))
