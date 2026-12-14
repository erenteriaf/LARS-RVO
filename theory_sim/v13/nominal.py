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
"""
import math

import numpy as np

from v13 import params as PR
from v12 import orca_dd as OD
from v12b_v3 import geom as GB
from v12c import geom_c as GC

V_BLOQ = 0.02
V_DIR = 0.03            # [fase 1b paso 6] |v_H| por debajo del cual no se gira hacia su dirección
D_RODEO = 1.2           # [fase 1b paso 6] alcance del rodeo de discos estáticos
A_RODEO = math.radians(35.0)
B_RODEO = 0.66          # [fase 1b] también si el paso recto quedaría a < 0.66 m (2R_B + C0 + 0.15)
T_INV = 1.0             # [fase 1b] tiempo mínimo entre giros de signo contrario (decisión del director: 1 s, no 3 s)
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

    def __init__(self, v_max, sigma=0.5, w_max=PR.W_MAX, alpha_fija=None):
        self.v_max, self.w_max, self.sigma = float(v_max), float(w_max), float(sigma)
        self.alpha_fija = alpha_fija
        self.t_b = 0.0
        self.llegado = False
        self.alpha = PR.alpha_de_sigma(self.sigma) if alpha_fija is None else float(alpha_fija)
        self.enc = {}                     # id de pista -> dict(lado, t, redec)
        self._en_enc = set()
        self.vH = (0.0, 0.0)
        self.w_sgn = 0.0
        self.t_w = -1e9
        self.P = np.zeros((N_LINEAS, 2))
        self.D = np.zeros((N_LINEAS, 2))
        self.lado_cercano = 0             # 0 ninguno, 1 «I», 2 «D» (con la pista móvil más cercana en encuentro)

    def sigma_ef(self):
        return PR.sigma_ef(self.sigma, self.t_b)

    def _lados(self, t, moviles, vpref):
        """actualiza los encuentros y devuelve {id: pref} (−1 «I», +1 «D»)."""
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
            if e is None and d <= D_VISTA and delante:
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
        a_obj = min(1.5, max(0.5, PR.alpha_de_sigma(self.sigma_ef()) + 0.5 * float(a_alfa)))
        return self.alpha + min(DALFA_MAX, max(-DALFA_MAX, a_obj - self.alpha))

    def comprometer(self, a, vH, w=0.0):
        """fija α, la velocidad holónoma que el robot pasa a seguir (referencia de ORCA en el tick siguiente) y el giro mandado."""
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
            vpref = self._rodeo(per['pistas'], vpref, sp, d_g)
        lados = self._lados(t, moviles, vpref)
        self.lado_cercano = 0
        if self._en_enc:
            near = min((p for p in moviles if p['id'] in self._en_enc), key=lambda p: p['x'] ** 2 + p['y'] ** 2)
            self.lado_cercano = 1 if lados[near['id']] < 0 else 2
        c, sn = math.cos(dth), math.sin(dth)
        vref = (c * self.vH[0] + sn * self.vH[1], -sn * self.vH[0] + c * self.vH[1])
        self._prep = dict(per=per, moviles=moviles, vpref=vpref, lados=lados, v_med=float(v_med), vref=vref, t=float(t))

    def _rodeo(self, pistas, vpref, sp, d_g):
        """fase 1b paso 6 (c): si una pista confirmada NO móvil (un robot parado o llegado) tapa la dirección preferida (a menos de
        D_RODEO y a menos de A_RODEO de la línea), la velocidad preferida pasa a la tangente que la deja a la IZQUIERDA (rodeo por la
        derecha, la misma convención que el desempate de lado). Sin esto, el LP proyecta v_pref sobre el disco duro, el robot se
        arrima de frente hasta 2R_B + C0 y se queda con v_H ≈ 0 (32 % del tiempo de navegación en el estrato nominal)."""
        ux, uy = vpref[0] / sp, vpref[1] / sp
        mejor = None
        for p in pistas:
            if p['movil']:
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

    def resolver(self, alpha):
        """mando nominal con la fracción α (estado ya preparado; no modifica el estado)."""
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
        for p in pistas:
            if p['movil'] or k >= N_LINEAS - 8:
                continue
            d = math.hypot(p['x'], p['y'])
            if d < 1e-6:
                continue
            b = max(d - 2.0 * PR.R_B - PR.C0, 0.0) / PR.TAU_S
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
        Rc = 2.0 * PR.R_B + PR.M_ORCA
        for p in moviles:
            if k >= N_LINEAS:
                break
            if math.hypot(p['x'], p['y']) > D_VISTA:
                continue
            pref = lados.get(p['id'], 0)
            ux, uy, dx, dy = u_lado(p['x'], p['y'], vix - p['vx'], viy - p['vy'], Rc, PR.TAU_D, PR.DC, pref)
            P[k, 0], P[k, 1] = vix + alpha * ux, viy + alpha * uy
            D[k, 0], D[k, 1] = dx, dy
            k += 1
        info['n_duras'], info['n_blandas'] = n_hard, k - n_hard
        vx, vy, fail = OD.solve_lp(P, D, k, n_hard, vm, vpref[0], vpref[1])
        info['lp_blando_falla'] = bool(fail)
        info['vH'] = (vx, vy)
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
