"""Adaptador PURO de un método comparador a un SWAN (robot diferencial con percepción LIDAR egocéntrica).

Expone la interfaz de N13 (`preparar`, `alfa_siguiente`, `resolver`, `comprometer`, atributos `alpha`, `t_b`, `lado_cercano`, `sigma`,
`sigma_ef()`), así que el MISMO objeto sirve:
  - en el entorno de simulación V14 (`v14r.entorno.Episodio`: se sustituye `ep.n13[i]`; ver sim_swan.py), y
  - en el despliegue físico (nucleo_comparador.ControladorComparador).

Qué hace por tick (y nada más):
  1. Traduce la percepción de V14 a la Situacion del método, en un marco F con la orientación de la odometría y el origen en el robot
     (F no gira con el robot: la evidencia de AVOCADO usa Δv entre pasos; la velocidad actual de BB-PSO y ORCA no se re-rota):
       vecinos   = pistas CONFIRMADAS del rastreador LIDAR (posición, velocidad); recíproco = pista móvil, pasivo = pista quieta;
                   radio = R_B (disco que cubre el SWAN)
       obst      = puntos de ESTRUCTURA (paredes/cajas) del último barrido, el más cercano por cada uno de 36 sectores de 10°
       v_pref    = min(v_max, K_G·d_meta) hacia la meta creída (nula al creerse llegado)
       meta      = meta creída (OptiTrack sólo para esto, como V14)
       prioridad = σ propia (sólo la usa bbpso; P_i del artículo)
  2. Llama al método UNA vez (en `preparar`: el estado interno —opinión de AVOCADO— avanza una vez por tick).
  3. Convierte la velocidad holónoma v_H a (v, ω) con el controlador de seguimiento de NH-ORCA (Alonso-Mora et al. 2013, ecs. de
     DD-AVOCADO 9–10; `v12b_v3.geom.nh_control_safe`), T = 0.35 s, y recorta a [0, v_max] × [−ω_max, ω_max].
NO hay: escudo E13, cuantización/zona muerta, bloqueo de inversiones de giro, rodeo, v mínima, ni paro de proximidad.
"""
import math

import numpy as np

from comparadores.metodos import Situacion, Vecino
from comparadores.metodos.avocado_dd import AVOCADO, CfgAVOCADO, CfgORCA
from comparadores.metodos.bbpso import BBPSO, CfgBBPSO
from v12b_v3 import geom as GB

METODOS = ('orca', 'avocado', 'bbpso', 'bbpso_voraz')
N_SECT_OBST = 36
A_MAX_SWAN = 1.5          # m/s² (PEND_V de la plataforma SWAN); a_max de BB-PSO (el artículo usa 2.0, el del robot JetAuto)


def crear_metodo(nombre, PR, v_max, semilla=0, **kw):
    if nombre == 'avocado':
        return AVOCADO(CfgAVOCADO(**kw), semilla=semilla, b_via=PR.B, w_max=PR.W_MAX)
    if nombre == 'orca':
        return AVOCADO(CfgORCA(**kw), semilla=semilla, b_via=PR.B, w_max=PR.W_MAX)
    if nombre in ('bbpso', 'bbpso_voraz'):
        return BBPSO(CfgBBPSO(voraz=nombre == 'bbpso_voraz', **kw))
    raise ValueError('método %r no es uno de %s' % (nombre, METODOS))


def obst_por_sector(estr, n=N_SECT_OBST):
    """punto de estructura más cercano por sector angular (marco del robot)."""
    if estr is None or len(estr) == 0:
        return np.zeros((0, 2))
    E = np.asarray(estr, float)
    d = np.hypot(E[:, 0], E[:, 1])
    s = ((np.arctan2(E[:, 1], E[:, 0]) + math.pi) / (2 * math.pi) * n).astype(int) % n
    out = []
    for k in np.unique(s):
        m = s == k
        out.append(E[m][int(np.argmin(d[m]))])
    return np.array(out)


def _rot(th, x, y):
    c, s = math.cos(th), math.sin(th)
    return c * x - s * y, s * x + c * y


class AdaptadorComparador:
    def __init__(self, metodo, PR, v_max, sigma=0.5, id_robot=0, semilla=0, T_nh=0.35, bbpso_dd=False, eps_max=None, **kw_metodo):
        """kw_metodo: parámetros de CfgAVOCADO/CfgORCA (T, eps_max, tau, tau_obst, a, kappa, eps_e, delta_A, …) o de CfgBBPSO.
        T_nh y eps_max: para BB-PSO, horizonte del seguimiento y ε_max de la envoltura D8; para ORCA/AVOCADO, eps_max va a su Cfg."""
        if eps_max is not None and metodo in ('orca', 'avocado'):
            kw_metodo['eps_max'] = eps_max
        self.PR = PR
        self.nombre = metodo
        self.v_max, self.w_max = float(v_max), float(PR.W_MAX)
        self.sigma = float(sigma)
        self.id_robot = int(id_robot)
        self.T_nh = float(T_nh)
        self.m = crear_metodo(metodo, PR, self.v_max, semilla=semilla, **kw_metodo)
        if metodo in ('orca', 'avocado'):
            # w_max efectivo del rectángulo P_AHV y del seguimiento (v12 a1.3); DD-AVOCADO usa el mismo T para ambos
            self.T_nh = self.m.cfg.T
            _, self.w_trk = self.m.rect(self.v_max)
        else:
            self.w_trk = self.w_max
        # D8: envoltura NH-ORCA para BB-PSO (P_AHV con el mismo T y ε_max que NH-ORCA/DD-AVOCADO; radios + ε_max)
        self.bbpso_dd = bool(bbpso_dd) and metodo.startswith('bbpso')
        self.eps_dd = (0.10 if eps_max is None else float(eps_max)) if self.bbpso_dd else 0.0
        if self.bbpso_dd:
            from v12 import orca_dd as OD
            self.w_trk = min(self.w_max, 0.999 * 2.0 * self.v_max / PR.B)
            self.rect_dd = OD.pahv(self.T_nh, self.v_max, self.w_trk, PR.B, self.eps_dd)
        self.th = 0.0                 # orientación acumulada (odometría) del marco F
        self.vH = np.zeros(2)         # velocidad holónoma comprometida, en F
        self.llegado = False
        self.alpha = 0.5
        self.t_b = 0.0
        self.lado_cercano = 0
        self.k = 0
        self._res = None
        self.diag = {}
        self.ids_moviles = set()      # ids de pistas vistas móviles alguna vez (D5″)

    def sigma_ef(self):
        return self.sigma

    def alfa_siguiente(self, a=0.0):
        return self.alpha

    def preparar(self, t, per, d_g, beta, v_med, dth=0.0):
        PR = self.PR
        self.th += float(dth)
        th = self.th
        if self.llegado and d_g > PR.ARRIVE_REOPEN:
            self.llegado = False
        if not self.llegado and d_g <= PR.ARRIVE_STOP:
            self.llegado = True
        self.k += 1
        if self.llegado:
            self._res = (0.0, 0.0, np.zeros(2), dict(llegado=True))
            return
        sp = min(self.v_max, PR.K_G * d_g)
        vpx, vpy = _rot(th, sp * math.cos(beta), sp * math.sin(beta))
        gx, gy = _rot(th, d_g * math.cos(beta), d_g * math.sin(beta))
        vec = []
        for p in per['pistas']:
            if p['movil']:
                self.ids_moviles.add(int(p['id']))
            px, py = _rot(th, p['x'], p['y'])
            vx, vy = _rot(th, p['vx'], p['vy'])
            vec.append(Vecino(p=np.array([px, py]), v=np.array([vx, vy]), r=float(PR.R_B) + self.eps_dd, id=int(p['id']),
                              reciproco=bool(p['movil']), fresco=float(p.get('t_med', 0.0)) <= PR.DC + 1e-6,
                              fue_movil=int(p['id']) in self.ids_moviles))
        ob = obst_por_sector(per['estructura'])
        if len(ob):
            c, s = math.cos(th), math.sin(th)
            ob = np.stack([c * ob[:, 0] - s * ob[:, 1], s * ob[:, 0] + c * ob[:, 1]], 1)
        a_max = A_MAX_SWAN if self.nombre.startswith('bbpso') else math.inf
        sit = Situacion(p=np.zeros(2), v=self.vH.copy(), r=float(PR.R_B) + self.eps_dd, v_pref=np.array([vpx, vpy]),
                        meta=np.array([gx, gy]), v_max=self.v_max, a_max=a_max, dt=float(PR.DC), vecinos=vec, obst=ob, r_obst=0.0,
                        prioridad=self.sigma, t=float(t), k=self.k, id_propio=self.id_robot,
                        poligono=(self.rect_dd + (th,)) if self.bbpso_dd else None)
        if self.nombre in ('orca', 'avocado'):
            vH, d = self.m.elegir(sit, rumbo=th)
        else:
            vH, d = self.m.elegir(sit)
        vH = np.asarray(vH, float)
        # a robot: v_H en el marco del robot -> seguimiento NH-ORCA
        hx, hy = _rot(-th, vH[0], vH[1])
        v, w, region = GB.nh_control_safe(hx, hy, self.T_nh, self.v_max, self.w_trk, PR.B)
        v = min(self.v_max, max(0.0, v))
        w = min(self.w_max, max(-self.w_max, w))
        if self.nombre == 'avocado' and d.get('alfa_media') is not None:
            self.alpha = d['alfa_media']
        elif self.nombre == 'orca':
            self.alpha = 0.5
        d = dict(d, region_nh=region, vH_robot=(hx, hy), n_vecinos=len(vec), n_obst=int(len(ob)))
        self._res = (v, w, vH, d)

    def resolver(self, alpha=None):
        v, w, vH, d = self._res
        hx, hy = _rot(-self.th, vH[0], vH[1])
        info = dict(t_b=0.0, sigma_ef=self.sigma, alpha=self.alpha, llegado=self.llegado, lado=0, vH=(hx, hy), metodo=d)
        self.diag = d
        return v, w, info

    def comprometer(self, a, vH=None, w=0.0):
        self.vH = np.asarray(self._res[2], float).copy()
