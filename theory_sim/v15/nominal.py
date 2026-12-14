"""V13: controlador nominal N13 (ESPEC §5; modelo_v13.tex §5). Todo en el marco del robot; sin pose global (sólo la meta relativa).

1. v_pref = min(V_MAX, K_G·d_g)·(cos β, sin β) hacia la meta CREÍDA.
2. Duras, por sector: v·n_k <= max(ρ_k − R_B − C0, 0)/TAU_S (el corte en cero deja v = 0 siempre factible y permite alejarse).
   Pistas confirmadas NO móviles: discos estáticos de radio 2·R_B + C0, v·n_j <= max(d_j − 2R_B − C0, 0)/TAU_S (duras).
3. Blandas: pistas confirmadas MÓVILES como semiplanos ORCA (radio 2·R_B + M_ORCA, horizonte TAU_D, fracción α):
   punto = v_i + α·u, con v_i = (v medida, 0) y u la corrección mínima de RVO2 hacia la pata del lado elegido.
4. Desempate de lado enclavado por encuentro (pista móvil a <= D_ENC que se acerca): b = ŵ × r con ŵ la dirección de mi velocidad
   preferida relativa a la del otro (b > 0: el otro pasa por mi izquierda). |b| < B0 -> lado «I» (dejo al otro a mi izquierda, me
   abro a mi derecha); |b| >= B0 -> el lado natural. Se enclava hasta d > D_ENC o que el otro quede atrás (r·ŵ < 0); una sola
   re-decisión por encuentro, tras T_LATCH, si el lado natural es claramente el contrario (|b| >= B0 con el otro signo).
   Con la convención de v12b_v3.geom.u_vector_side, «I» es la pata derecha (pref = −1) y «D» la izquierda (pref = +1).
5. LP de RVO2 (`v12.orca_dd.solve_lp`, duras primero) y conversión no holónoma `v12c.geom_c.nh_control_stable` (T_NH).
6. σ_ef = 0.5 + (σ − 0.5)·exp(−t_b/T_SIGMA), con t_b el tiempo bloqueado (rapidez medida < 0.02, sin haber llegado, con una pista
   móvil a < 1.2 m); vuelve a cero al reanudar. α objetivo = clip(α(σ_ef) + 0.5·a, ½, 3/2) con a la acción del modelo V13-α (0 en los
   demás modos), y α real con pendiente |Δα| <= 0.1 por tick EN TODOS LOS MODOS (DESVIACIÓN declarada: así 'alfa' con a = 0 coincide
   exactamente con 'nominal' aunque σ_ef salte al reanudar la marcha).
7. Llegada: frena al creerse a <= ARRIVE_STOP y mantiene; reabre si se cree a > ARRIVE_REOPEN.

V14 (variables de entorno leídas AL IMPORTAR; sin definir = comportamiento V13 exacto):
- V13B_CAUTELA: 'orig' | 'M_lo,M_hi,f_lo,f_hi,g_lo,g_hi'. Con números y ac = clip(α, 0, 1), en `resolver`: radio ORCA
  2R_B + M_lo + ac·(M_hi − M_lo), horizonte ORCA TAU_D·(f_lo + ac·(f_hi − f_lo)) y divisor de las pistas NO móviles
  TAU_S·(g_lo + ac·(g_hi − g_lo)). Los sectores siguen con TAU_S. (M_ORCA/TAU_D no se usan en ningún otro sitio del nominal.)
- V13B_T_INV: tiempo mínimo entre inversiones de giro (s), por defecto 1.0.
- V13B_TIPO: 'orig' | 'enc' (F1). Con 'enc', una pista que estaba en un encuentro (self.enc) y pierde la marca de móvil sigue
  tratándose como móvil (ORCA blando con su lado enclavado, velocidad 0; sin disco duro ni rodeo) hasta que el encuentro termina
  o la pista desaparece.
- V13B_DIR: 'orig' | 'theta0_grados,T_c' (F3). Compromiso de dirección de v_H antes de la conversión NH (ver `_dir_paso`).
- V13B_ALFA (en params): α(σ) y recorte de α (ver params.alpha_de_sigma / ALFA_MIN / ALFA_MAX / ALFA_AMP).
"""
import math
import os

import numpy as np

from v15 import params as PR
from v15 import perfil as PF
from v12 import orca_dd as OD
from v12b_v3 import geom as GB
from v12c import geom_c as GC

V_BLOQ = 0.02
V_DIR = 0.03            # [fase 1b paso 6] |v_H| por debajo del cual no se gira hacia su dirección
D_RODEO = 1.2           # [fase 1b paso 6] alcance del rodeo de discos estáticos
A_RODEO = math.radians(35.0)
B_RODEO = 2.0 * PR.R_ROBOT + PR.C0 + 0.15   # [v15, S2R-3] 0.535 m con R_ROBOT 0.18 (V14: 0.66 = 2R_B + C0 + 0.15)
def _leer_t_inv():
    txt = PF.valor('V13B_T_INV')
    try:
        v = float(txt)
    except ValueError:
        v = float('nan')
    if not math.isfinite(v) or v < 0.0:
        raise ValueError('V13B_T_INV=%r no es un número >= 0' % txt)
    return v


def _leer_cautela():
    txt = PF.valor('V13B_CAUTELA')
    if txt == 'orig':
        return 'orig'
    try:
        v = tuple(float(x) for x in txt.split(','))
    except ValueError:
        v = ()
    if len(v) not in (6, 8) or not all(math.isfinite(x) for x in v):
        raise ValueError("V13B_CAUTELA=%r no es 'orig' ni seis números 'M_lo,M_hi,f_lo,f_hi,g_lo,g_hi' "
                         "(u ocho, con ',h_lo,h_hi')" % txt)
    if v[2] <= 0 or v[3] <= 0 or v[4] <= 0 or v[5] <= 0:
        raise ValueError('V13B_CAUTELA=%r: f_lo, f_hi, g_lo y g_hi deben ser > 0' % txt)
    if 2.0 * PR.R_ROBOT + min(v[0], v[1]) <= 0:
        raise ValueError('V13B_CAUTELA=%r: el radio ORCA 2R_B + M debe ser > 0' % txt)
    if len(v) == 8 and not (0.0 < v[6] <= 1.0 and 0.0 < v[7] <= 1.0):
        raise ValueError('V13B_CAUTELA=%r: h_lo y h_hi deben estar en (0, 1]' % txt)
    return v


def _leer_tipo():
    txt = PF.valor('V13B_TIPO')
    if txt not in ('orig', 'enc'):
        raise ValueError("V13B_TIPO=%r no es 'orig' ni 'enc'" % txt)
    return txt


def _leer_dir():
    txt = PF.valor('V13B_DIR')
    if txt == 'orig':
        return 'orig'
    try:
        v = tuple(float(x) for x in txt.split(','))
    except ValueError:
        v = ()
    if len(v) != 2 or not all(math.isfinite(x) for x in v) or not (0.0 <= v[0] <= 180.0) or v[1] < 0.0:
        raise ValueError("V13B_DIR=%r no es 'orig' ni 'theta0_grados,T_c' con 0 <= θ0 <= 180 y T_c >= 0" % txt)
    return (math.radians(v[0]), v[1])        # (θ0 en rad, T_c en s)


TIPO = _leer_tipo()
DIR = _leer_dir()
D_DIR = 1.5             # [F3] sin ninguna pista a < D_DIR m se reinicia el compromiso de dirección
T_INV = _leer_t_inv()   # [fase 1b] tiempo mínimo entre giros de signo contrario (director: 1 s); V14: V13B_T_INV
CAUTELA = _leer_cautela()


def cautela_efectiva(alpha):
    """(radio ORCA, horizonte ORCA, divisor de las pistas NO móviles, h) con la fracción α; h es el factor de la rapidez de crucero
    (V_MAX_ef = v_max·h), 1.0 en orig y con seis números."""
    if CAUTELA == 'orig':
        return 2.0 * PR.R_ROBOT + PR.M_ORCA, PR.TAU_D, PR.TAU_S, 1.0
    m_lo, m_hi, f_lo, f_hi, g_lo, g_hi = CAUTELA[:6]
    ac = min(1.0, max(0.0, float(alpha)))
    h = 1.0 if len(CAUTELA) == 6 else CAUTELA[6] + ac * (CAUTELA[7] - CAUTELA[6])
    return (2.0 * PR.R_ROBOT + m_lo + ac * (m_hi - m_lo), PR.TAU_D * (f_lo + ac * (f_hi - f_lo)),
            PR.TAU_S * (g_lo + ac * (g_hi - g_lo)), h)
D_BLOQ = 1.2
D_VISTA = 3.0           # [cand] alcance de ORCA y comienzo del encuentro
V_COMPROMISO = 0.05     # [cand] rapidez mínima del otro para leer su compromiso de lado
DALFA_MAX = 0.1
N_LINEAS = 64


def u_lado(rpx, rpy, rvx, rvy, R, tau, dt, pref):
    """corrección mínima de RVO2 con LADO IMPUESTO (pref = −1 pata derecha, +1 izquierda, 0 libre). Con lado impuesto y sin
    solapamiento se proyecta SIEMPRE sobre la pata elegida, también cuando RVO2 proyectaría sobre el círculo de corte: la pata es una
    recta de soporte del cono completo, que contiene al cono truncado, así que la restricción sigue siendo válida (más conservadora).
    DECISIÓN: en un frente puro la proyección sobre el círculo de corte empuja según el ruido lateral de w y abría a cada robot hacia
    el lado contrario al elegido. Sin lado impuesto es exactamente v12b_v3.geom.u_vector_side."""
    d2 = rpx * rpx + rpy * rpy
    if pref == 0 or d2 <= R * R:
        ux, uy, dx, dy, _ = GB.u_vector_side(rpx, rpy, rvx, rvy, R, tau, dt, pref, 1.0)
        return ux, uy, dx, dy
    leg = math.sqrt(d2 - R * R)
    if pref > 0:
        dx = (rpx * leg - rpy * R) / d2
        dy = (rpx * R + rpy * leg) / d2
    else:
        dx = -(rpx * leg + rpy * R) / d2
        dy = -(-rpx * R + rpy * leg) / d2
    t = rvx * dx + rvy * dy
    return t * dx - rvx, t * dy - rvy, dx, dy


class N13:
    """uso por tick: preparar(...) (actualiza t_b, llegada y encuentros), alfa_siguiente(a) (sin efecto), resolver(α) (sin efecto) y
    comprometer(α, v_H). `mando` hace las cuatro cosas. alpha_fija: α constante (agentes de guion asertivo/tímido)."""

    def __init__(self, v_max, sigma=0.5, w_max=PR.W_MAX, alpha_fija=None, pend=None):
        """[v15] pend: pendiente de la regla a mano α(σ) (params.pend_regla(variante)); None = la del perfil (V14)."""
        self.v_max, self.w_max, self.sigma = float(v_max), float(w_max), float(sigma)
        self.alpha_fija = alpha_fija
        self.pend = pend
        self.t_b = 0.0
        self.llegado = False
        if alpha_fija is not None:
            self.alpha = float(alpha_fija)
        elif PR.ALFA_CFG == 'orig':
            self.alpha = PR.alpha_de_sigma(self.sigma)
        else:                             # V14: el α inicial también se recorta a [ALFA_MIN, ALFA_MAX]
            self.alpha = min(PR.ALFA_MAX, max(PR.ALFA_MIN, PR.alpha_de_sigma(self.sigma, self.pend)))
        self.enc = {}                     # id de pista -> dict(lado, t, redec)
        self._en_enc = set()
        self.vH = (0.0, 0.0)
        self.w_sgn = 0.0
        self.t_w = -1e9
        self.P = np.zeros((N_LINEAS, 2))
        self.D = np.zeros((N_LINEAS, 2))
        self.lado_cercano = 0             # 0 ninguno, 1 «I», 2 «D» (con la pista móvil más cercana en encuentro)
        self.phi_c = None                 # [F3] dirección comprometida de v_H (marco del robot del tick actual; None = sin compromiso)
        self.cand = None                  # [F3] (signo de φ − φ_c, t de inicio) del candidato

    def sigma_ef(self):
        return PR.sigma_ef(self.sigma, self.t_b)

    def _lados(self, t, moviles, vpref, heredadas=frozenset()):
        """actualiza los encuentros y devuelve {id: pref} (−1 «I», +1 «D»). heredadas [F1]: ids que sólo pueden SEGUIR un
        encuentro ya abierto (no abren uno nuevo)."""
        out = {}
        vivos = set()
        self._en_enc = set()
        for p in moviles:
            rx, ry = p['x'], p['y']
            d = math.hypot(rx, ry)
            # b con la velocidad SUAVIZADA de la pista (desplazamiento en ~1 s): la del filtro (Q_ACC alto, para el escudo) tiene un
            # ruido de dirección de ~15° que a 1.8 m mueve b ±0.3 m y decidía el lado al azar
            wx, wy = vpref[0] - p['vxs'], vpref[1] - p['vys']
            wn = math.hypot(wx, wy)
            if wn < 1e-3:
                wx, wy, wn = rx, ry, max(d, 1e-9)
            wx, wy = wx / wn, wy / wn
            b = wx * ry - wy * rx
            delante = rx * wx + ry * wy > 0.0
            e = self.enc.get(p['id'])
            if e is not None:
                if d <= PR.D_ENC:
                    e['cerca'] = True
                if not delante or d > D_VISTA + 0.2 or (e['cerca'] and d > PR.D_ENC):
                    del self.enc[p['id']]                # terminó el encuentro
                    e = None
            # DECISIÓN (la especificación no dice cuándo EMPIEZA el encuentro): el lado se decide y se enclava en cuanto la pista móvil
            # que se acerca entra en el alcance de ORCA (D_VISTA), antes de que nadie maniobre, y se libera cuando, tras haber estado a
            # <= D_ENC, se separan a > D_ENC (o el otro queda atrás). Decidir recién a D_ENC daba lados incompatibles con desfases
            # laterales cercanos a B0 (cada robot veía su |b| a un lado distinto del umbral tras las primeras maniobras).
            if e is None and d <= D_VISTA and delante and p['id'] not in heredadas:
                regla = 'I' if (abs(b) < PR.B0 or b > 0.0) else 'D'
                e = dict(lado=regla, t=t, redec=False, cerca=d <= PR.D_ENC)
                self.enc[p['id']] = e
            if e is None:
                continue
            vivos.add(p['id'])
            # re-decisión: el OTRO se comprometió con el lado contrario = su propio movimiento (supuesto yo quieto) lo hace pasar por el
            # otro lado con |b_o| >= B0 (DECISIÓN: con el b de mi velocidad preferida, el lado «natural» cambia cuando YO vuelvo hacia
            # mi meta tras abrirme, y el enclavamiento se deshacía sin que el otro hubiera hecho nada)
            # Además, el otro debe estar YA del lado contrario (ry < −B0 con «I», ry > B0 con «D»): sin esto, cuando los dos se abren
            # y vuelven hacia sus metas, cada uno lee la vuelta del otro como compromiso contrario y los dos cambian de lado a la vez.
            vo = math.hypot(p['vxs'], p['vys'])
            contrario = (ry < -PR.B0) if e['lado'] == 'I' else (ry > PR.B0)
            if not e['redec'] and t - e['t'] >= PR.T_LATCH and vo > V_COMPROMISO and contrario:
                ox, oy = -p['vxs'] / vo, -p['vys'] / vo
                bo = ox * ry - oy * rx
                if abs(bo) >= PR.B0 and rx * ox + ry * oy > 0.0:
                    nat = 'I' if bo > 0.0 else 'D'
                    if nat != e['lado']:
                        e['lado'], e['t'], e['redec'] = nat, t, True
            out[p['id']] = -1 if e['lado'] == 'I' else 1
            self._en_enc.add(p['id'])
        for k in list(self.enc):
            if k not in vivos:
                del self.enc[k]
        return out

    def mando(self, t, per, d_g, beta, v_med, w_med=0.0, a_alfa=0.0):
        """per: salida de percepcion.Percepcion.salida. (d_g, β): meta creída relativa. Devuelve (v, ω, info)."""
        self.preparar(t, per, d_g, beta, v_med)
        a = self.alfa_siguiente(a_alfa)
        v, w, info = self.resolver(a)
        self.comprometer(a, info.get('vH', (0.0, 0.0)), w)
        return v, w, info

    def alfa_siguiente(self, a_alfa=0.0):
        """α del próximo tick con la acción a ∈ [−1, 1] (sin modificar el estado)."""
        if self.alpha_fija is not None:
            return self.alpha_fija
        a_obj = min(PR.ALFA_MAX, max(PR.ALFA_MIN, PR.alpha_de_sigma(self.sigma_ef(), self.pend) + PR.ALFA_AMP * float(a_alfa)))
        return self.alpha + min(DALFA_MAX, max(-DALFA_MAX, a_obj - self.alpha))

    def _dir_paso(self, vx, vy):
        """[F3] sin efecto: (φ_c nuevo, candidato nuevo, φ a usar o None = usar v_H tal cual) para la salida del LP (vx, vy)."""
        if math.hypot(vx, vy) < V_DIR or self.llegado:
            return self.phi_c, self.cand, None
        phi = math.atan2(vy, vx)
        if self.phi_c is None:
            return phi, None, None
        th0, t_c = DIR
        dif = math.atan2(math.sin(phi - self.phi_c), math.cos(phi - self.phi_c))
        if abs(dif) <= th0:
            return phi, None, None
        sg = 1 if dif > 0.0 else -1
        t = self._prep['t']
        t0 = self.cand[1] if (self.cand is not None and self.cand[0] == sg) else t
        if t - t0 >= t_c - 1e-9:
            return phi, None, None                 # el candidato lleva T_c al mismo lado: se adopta
        return self.phi_c, (sg, t0), self.phi_c

    def _dir_salida(self, vx, vy, n_hard, info):
        """[F3] v_H' = |v_H|·(cos φ_c, sin φ_c) mientras el candidato no se adopta; si viola una restricción DURA del LP, se
        reduce su módulo (misma dirección) hasta cumplirlas todas (puede quedar en 0)."""
        _, _, phi = self._dir_paso(vx, vy)
        if phi is None:
            return vx, vy
        ux, uy = math.cos(phi), math.sin(phi)
        s = math.hypot(vx, vy)
        P, D = self.P, self.D
        for i in range(n_hard):
            # válida si det(D, P − s·u) <= 0 (convención de v12.orca_dd): c0 − s·c1 <= 0
            c0 = D[i, 0] * P[i, 1] - D[i, 1] * P[i, 0]
            c1 = D[i, 0] * uy - D[i, 1] * ux
            if c0 - s * c1 > 0.0:
                s = max(0.0, c0 / c1) if c1 < 0.0 else 0.0
        info['dir_retenida'] = True
        info['vH_dir'] = (s * ux, s * uy)
        return s * ux, s * uy

    def comprometer(self, a, vH, w=0.0):
        """fija α, la velocidad holónoma que el robot pasa a seguir (referencia de ORCA en el tick siguiente) y el giro mandado."""
        if DIR != 'orig' and hasattr(self, '_prep'):
            self.phi_c, self.cand, _ = self._dir_paso(float(vH[0]), float(vH[1]))
        self.alpha = float(a)
        self.vH = (float(vH[0]), float(vH[1]))
        if abs(w) >= PR.Q_W1:
            self.w_sgn = math.copysign(1.0, w)
            self.t_w = self._prep['t'] if hasattr(self, '_prep') else 0.0

    def preparar(self, t, per, d_g, beta, v_med, dth=0.0):
        """dth: giro de odometría desde el tick anterior (para expresar la referencia de ORCA en el marco de ahora)."""
        vm = self.v_max
        pistas = per['pistas']
        moviles = [p for p in pistas if p['movil']]
        heredadas = frozenset()
        if TIPO == 'enc':
            # [F1] pistas NO móviles con un encuentro abierto (del tick anterior): siguen como móviles con velocidad 0
            her = [dict(p, vx=0.0, vy=0.0, vxs=0.0, vys=0.0, heredada=True) for p in pistas if not p['movil'] and p['id'] in self.enc]
            heredadas = frozenset(p['id'] for p in her)
            moviles = moviles + her
        # llegada (creída)
        if self.llegado and d_g > PR.ARRIVE_REOPEN:
            self.llegado = False
        if not self.llegado and d_g <= PR.ARRIVE_STOP:
            self.llegado = True
        # tiempo bloqueado y σ_ef
        cerca = any(math.hypot(p['x'], p['y']) < D_BLOQ for p in moviles)
        if abs(v_med) < V_BLOQ and not self.llegado and cerca:
            self.t_b += PR.DC
        else:
            self.t_b = 0.0
        sp = min(vm, PR.K_G * d_g)
        vpref = (sp * math.cos(beta), sp * math.sin(beta))
        if sp > 0.0:
            vpref = self._rodeo(per['pistas'], vpref, sp, d_g, heredadas)
        lados = self._lados(t, moviles, vpref, heredadas)
        if heredadas:
            # [F1] las heredadas cuyo encuentro terminó en este tick vuelven a ser no móviles (disco duro) ya en este tick
            fin = frozenset(i for i in heredadas if i not in self.enc)
            if fin:
                moviles = [p for p in moviles if p['id'] not in fin]
                heredadas = heredadas - fin
        self.lado_cercano = 0
        if self._en_enc:
            near = min((p for p in moviles if p['id'] in self._en_enc), key=lambda p: p['x'] ** 2 + p['y'] ** 2)
            self.lado_cercano = 1 if lados[near['id']] < 0 else 2
        if DIR != 'orig':
            # [F3] φ_c se guarda en el marco del robot del tick en que se fijó: se gira con el giro de odometría, como vref
            if self.llegado or not any(math.hypot(p['x'], p['y']) < D_DIR for p in pistas):
                self.phi_c, self.cand = None, None
            elif self.phi_c is not None:
                self.phi_c = math.atan2(math.sin(self.phi_c - dth), math.cos(self.phi_c - dth))
        c, sn = math.cos(dth), math.sin(dth)
        vref = (c * self.vH[0] + sn * self.vH[1], -sn * self.vH[0] + c * self.vH[1])
        self._prep = dict(per=per, moviles=moviles, vpref=vpref, lados=lados, v_med=float(v_med), vref=vref, t=float(t), sp=sp,
                          d_g=float(d_g), heredadas=heredadas)

    def _rodeo(self, pistas, vpref, sp, d_g, heredadas=frozenset()):
        """fase 1b paso 6 (c): si una pista confirmada NO móvil (un robot parado o llegado) tapa la dirección preferida (a menos de
        D_RODEO y a menos de A_RODEO de la línea), la velocidad preferida pasa a la tangente que la deja a la IZQUIERDA (rodeo por la
        derecha, la misma convención que el desempate de lado). Sin esto, el LP proyecta v_pref sobre el disco duro, el robot se
        arrima de frente hasta 2R_B + C0 y se queda con v_H ≈ 0 (32 % del tiempo de navegación en el estrato nominal)."""
        ux, uy = vpref[0] / sp, vpref[1] / sp
        mejor = None
        for p in pistas:
            if p['movil'] or p['id'] in heredadas:
                continue
            d = math.hypot(p['x'], p['y'])
            if d < 1e-6 or d > D_RODEO or d > d_g:
                continue
            nx, ny = p['x'] / d, p['y'] / d
            c = nx * ux + ny * uy
            # tapa la dirección preferida si está delante (ángulo < A_RODEO) y el paso en línea recta quedaría a menos de B_RODEO
            if c <= 0.0 or (c < math.cos(A_RODEO) and d * math.sqrt(max(0.0, 1.0 - c * c)) >= B_RODEO):
                continue
            if mejor is None or d < mejor[0]:
                mejor = (d, nx, ny)
        if mejor is None:
            return vpref
        _, nx, ny = mejor
        return (sp * ny, -sp * nx)

    def resolver(self, alpha, s=1.0):
        """mando nominal con la fracción α (estado ya preparado; no modifica el estado). [v15] s: factor de ceder; la rapidez de crucero
        es v_max·h(α)·s (s <= 1/h, así que nunca pasa de v_max); s = 1 da exactamente el nominal de V14."""
        vm = self.v_max
        per, moviles, vpref, lados = self._prep['per'], self._prep['moviles'], self._prep['vpref'], self._prep['lados']
        pistas = per['pistas']
        v_med = self._prep['v_med']
        info = dict(t_b=self.t_b, sigma_ef=self.sigma_ef(), alpha=alpha, llegado=self.llegado, lado=self.lado_cercano, n_duras=0,
                    n_blandas=0, lp_blando_falla=False)
        if self.llegado:
            return 0.0, 0.0, info
        P, D = self.P, self.D
        k = 0
        Rc, tau_d, tau_e, h = cautela_efectiva(alpha)    # V14 (orig: 2R_B + M_ORCA, TAU_D, TAU_S, 1)
        if s != 1.0:
            h = min(1.0, h * float(s))                   # [v15] factor de ceder
            info['s'] = float(s)
        if h < 1.0:
            # V14 (8 números): rapidez de crucero V_MAX_ef = v_max·h en v_pref, el LP, la conversión NH y el recorte de v. v_pref se
            # calculó en `preparar` con v_max (el encuentro/lado lo sigue usando así); aquí se reescala a |v_pref| = min(V_MAX_ef, K_G·d_g),
            # igual que si se recalculara (el rodeo sólo cambia la dirección, no el módulo).
            vm = vm * h
            sp, sp_ef = self._prep['sp'], min(vm, PR.K_G * self._prep['d_g'])
            if sp > 0.0:
                vpref = (vpref[0] * sp_ef / sp, vpref[1] * sp_ef / sp)
            info['h'] = h
        # duras: sectores
        rho = per['sectores']
        for s in range(rho.shape[0]):
            b = max(rho[s] - PR.R_B - PR.C0, 0.0) / PR.TAU_S
            if b >= vm:
                continue
            th = 2.0 * math.pi * s / rho.shape[0]
            nx, ny = math.cos(th), math.sin(th)
            P[k, 0], P[k, 1] = b * nx, b * ny
            D[k, 0], D[k, 1] = -ny, nx
            k += 1
            if k >= N_LINEAS - 8:
                break
        # duras: pistas confirmadas no móviles
        heredadas = self._prep['heredadas']
        for p in pistas:
            if p['movil'] or k >= N_LINEAS - 8 or p['id'] in heredadas:
                continue
            d = math.hypot(p['x'], p['y'])
            if d < 1e-6:
                continue
            b = max(d - 2.0 * PR.R_ROBOT - PR.C0, 0.0) / tau_e
            if b >= vm:
                continue
            nx, ny = p['x'] / d, p['y'] / d
            P[k, 0], P[k, 1] = b * nx, b * ny
            D[k, 0], D[k, 1] = -ny, nx
            k += 1
        n_hard = k
        # blandas: ORCA con las móviles. Referencia v_i = la velocidad holónoma que el robot seguía (la solución del tick anterior,
        # como RVO2 con velocity_ = newVelocity_); DECISIÓN: con la velocidad medida (v, 0) la referencia salta al girar en el sitio y
        # el lado oscila.
        vix, viy = self._prep['vref']
        for p in moviles:
            if k >= N_LINEAS:
                break
            if math.hypot(p['x'], p['y']) > D_VISTA:
                continue
            pref = lados.get(p['id'], 0)
            ux, uy, dx, dy = u_lado(p['x'], p['y'], vix - p['vx'], viy - p['vy'], Rc, tau_d, PR.DC, pref)
            P[k, 0], P[k, 1] = vix + alpha * ux, viy + alpha * uy
            D[k, 0], D[k, 1] = dx, dy
            k += 1
        info['n_duras'], info['n_blandas'] = n_hard, k - n_hard
        vx, vy, fail = OD.solve_lp(P, D, k, n_hard, vm, vpref[0], vpref[1])
        info['lp_blando_falla'] = bool(fail)
        info['vH'] = (vx, vy)
        if DIR != 'orig':
            # [F3] la referencia de ORCA (info['vH'], comprometer) sigue siendo la salida del LP; a la conversión NH entra v_H'
            vx, vy = self._dir_salida(vx, vy, n_hard, info)
        v, w, _ = GC.nh_control_stable(vx, vy, PR.T_NH, vm, self.w_max, PR.B)
        v = min(vm, max(0.0, v))
        w = min(self.w_max, max(-self.w_max, w))
        # fase 1b paso 6 (a): con |v_H| < V_DIR la dirección de v_H es ruido (el LP con ORCA infactible da ~0.01 m/s) y la
        # conversión NH la convertía en giros de ±1.2 rad/s que cambian de signo cada tick: se manda (0, 0).
        if math.hypot(vx, vy) < V_DIR:
            v, w = 0.0, 0.0
            info['parado_vH_chico'] = True
        # (b) no invertir el sentido de giro antes de T_INV desde el último giro >= Q_W1 en el otro sentido (el escudo nunca
        # exige girar: sólo frena)
        if abs(w) >= PR.Q_W1 and self.w_sgn != 0 and math.copysign(1.0, w) != self.w_sgn and self._prep['t'] - self.t_w < T_INV:
            w = 0.0
            info['inversion_bloqueada'] = True
        return v, w, info
