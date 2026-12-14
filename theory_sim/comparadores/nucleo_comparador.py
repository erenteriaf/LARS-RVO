"""Núcleo PURO del controlador comparador de UN robot (sin ROS, sin E/S). Sustituye a `despliegue_v14.nucleo_v14.ControladorV14`
dentro de `despliegue_v14.controlador_v14.Controlador` (ver controlador_comparador.py) con la MISMA interfaz `paso(...)`.

Cadena por tick (10 Hz):
  barridos nuevos -> Percepcion.barrido (rastreador de v13b, el mismo de V14);  odometría extrapolada -> Percepcion.salida
  -> meta relativa con la pose de OptiTrack (como V14)
  -> AdaptadorComparador (método puro + seguimiento NH-ORCA) -> (v, ω) recortado a [0, v_max] × [−ω_max, ω_max] -> mando.
NO hay: escudo, cuantización/zona muerta, pendiente, bloqueo de inversiones, v mínima, geocerca, paro por proximidad, rodeo
(decisión del usuario 2026-11-18: «métodos puros, si colisionan so be it»).
Sí hay (infraestructura, no decide movimiento): ALTO manual del operador (enclavado); mando cero mientras falten datos (pose de
OptiTrack > 0.3 s, último barrido > 0.5 s, odometría > 0.3 s, entradas no finitas): sin entrada el método no tiene qué calcular;
llegada (d <= ARRIVE y |v| < 0.02 m/s con la pose creída, enclavada), la misma definición que V14.
"""
import math
import time

import numpy as np

from despliegue_v14 import nucleo_v14 as NV
from comparadores.adaptador import AdaptadorComparador, METODOS

PR, PE, EN = NV.PR, NV.PE, NV.EN


class ControladorComparador:
    def __init__(self, metodo, v_max=0.20, sigma=0.5, id_robot=0, semilla=0, T_BL=NV.T_BL_SWAN, t_ot_max=NV.T_OT_MAX,
                 t_lidar_max=NV.T_LIDAR_MAX, t_odom_max=NV.T_ODOM_MAX, extrapolar_pose=True, llegada_propia=True, percep_cfg=None,
                 **kw_metodo):
        if metodo not in METODOS:
            raise ValueError('método %r no es uno de %s' % (metodo, METODOS))
        if not (math.isfinite(v_max) and 0.0 < v_max <= 0.30 + 1e-9):
            raise ValueError('v_max=%r fuera de (0, 0.30]' % v_max)
        self.metodo = metodo
        self.modo = 'comparador:' + metodo
        self.v_max, self.w_max = float(v_max), float(PR.W_MAX)
        self.sigma = float(sigma)
        self.kw_metodo = dict(kw_metodo)
        self.ad = AdaptadorComparador(metodo, PR, self.v_max, sigma=self.sigma, id_robot=id_robot, semilla=semilla, **kw_metodo)
        self.n13 = self.ad                      # nombre que usa controlador_v14 en su línea de estado / registro
        self.pol = None
        self.percep = PE.Percepcion(percep_cfg or PE.CFG, T_BL)
        self.t_ot_max, self.t_lidar_max, self.t_odom_max = t_ot_max, t_lidar_max, t_odom_max
        self.extrapolar_pose = extrapolar_pose
        self.llegada_propia = llegada_propia
        # [2026-11-23] a bordo con --desconocidos: la MISMA percepción que V14 (objetos fuera del mapa -> pistas quietas), con la función de
        # nucleo_v14 sin copiarla (ControladorV14._desconocidos sólo usa mapa_arbol y d_fuera_mapa)
        self.mapa_arbol = None
        self.d_fuera_mapa = 0.20
        self.th_odo = None
        self.t_ult_barrido = None
        self.u_env = (0.0, 0.0)
        self.llego = False
        self.alto = False
        self.k = 0
        self.n_paradas = {'ot': 0, 'lidar': 0, 'odom': 0, 'sin_pose': 0, 'alto': 0, 'no_finito': 0, 'inhibido': 0,
                          'barrido_no_finito': 0}

    def precalentar(self):
        c = ControladorComparador(self.metodo, self.v_max, self.sigma, T_BL=self.percep.T_BL, **self.kw_metodo)
        n = 360
        a = np.linspace(-math.pi, math.pi, n, endpoint=False)
        rr = np.where(np.abs(a) < 2.0, 1.5, np.inf)
        rr[100:103] = 0.8
        t0 = time.perf_counter()
        for k in range(8):
            t = 0.1 * k
            c.paso(t, [dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / n, poses=(0.0, 0.0, 0.0))],
                   (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0)), (2.0, 0.0))
        return time.perf_counter() - t0

    def _info_vacia(self, t, info, tp0):
        info.update(od=None, tw=(0.0, 0.0), bel=None, per=NV._per_vacia(), u_N=(0.0, 0.0), u_prop=(0.0, 0.0), u_q=(0.0, 0.0),
                    u_escudo=(0.0, 0.0), u=(0.0, 0.0), escudo=None, mu=None, a=None, alfa=self.ad.alpha, sigma_ef=self.sigma, t_b=0.0,
                    lado=0, llego=self.llego, d_g=float('nan'), beta=float('nan'), obs=None, edad_ot=None,
                    edad_lidar=None if self.t_ult_barrido is None else t - self.t_ult_barrido, edad_odom=float('nan'),
                    llegada_motivo=None, metodo_diag={}, tiempos=dict(barridos=0.0, salida=0.0, nominal=0.0, politica=0.0, escudo=0.0,
                                                                     total=time.perf_counter() - tp0))
        return 0.0, 0.0, info

    def paso(self, t, barridos, odom, pose_ot, meta, sigma=None, alto=False, llegada_externa=None, inhibir=False, meta_real=None):
        tp0 = time.perf_counter()
        if sigma is not None and float(sigma) != self.sigma:
            self.sigma = self.ad.sigma = float(sigma)
        info = dict(t=t, k=self.k, motivos=[])
        self.k += 1
        t_od, p_od, tw = odom
        if not NV._finitos([t, t_od] + list(p_od) + list(tw)):
            self.n_paradas['no_finito'] += 1
            self.u_env = (0.0, 0.0)
            info['motivos'].append('no_finito')
            return self._info_vacia(t, info, tp0)
        if pose_ot is not None and not NV._finitos([pose_ot[0]] + list(pose_ot[1])):
            info['motivos'].append('no_finito')
            self.n_paradas['no_finito'] += 1
            pose_ot = None
        for b in barridos:
            if not (math.isfinite(b['t_s']) and np.all(np.isfinite(np.asarray(b['poses'], float)))):
                self.n_paradas['barrido_no_finito'] += 1
                continue
            self.percep.barrido(b['t_s'], b['ranges'], b['a0'], b['da'], b['poses'], b.get('fuente'))
            self.t_ult_barrido = b['t_s'] if self.t_ult_barrido is None else max(self.t_ult_barrido, b['t_s'])
        tp1 = time.perf_counter()
        tw = (float(tw[0]), float(tw[1]))
        od = NV.arc(tuple(p_od), tw[0], tw[1], t - t_od)
        per = self.percep.salida(t, od)
        tp2 = time.perf_counter()
        bel = None
        if pose_ot is not None:
            t_ot, p_ot = pose_ot
            bel = tuple(float(x) for x in p_ot)
            if self.extrapolar_pose and t > t_ot:
                bel = NV.arc(bel, tw[0], tw[1], t - t_ot)
        if self.mapa_arbol is not None and bel is not None:
            per = NV.ControladorV14._desconocidos(self, per, bel, info)
        dth = 0.0 if self.th_odo is None else od[2] - self.th_odo
        self.th_odo = od[2]
        if llegada_externa is not None:
            self.llego = self.llego or bool(llegada_externa)
        elif self.llegada_propia and bel is not None and not self.llego:
            dg0, _ = NV.ControladorV14.meta_rel(bel, meta)
            if dg0 <= PR.ARRIVE and abs(tw[0]) < NV.V_QUIETO:
                self.llego = True
        v = w = 0.0
        dg = b_ = float('nan')
        diag = {}
        if bel is None:
            info['motivos'].append('sin_pose')
        elif not self.llego:
            dg, b_ = NV.ControladorV14.meta_rel(bel, meta)
            self.ad.preparar(t, per, dg, b_, tw[0], dth)
            v, w, inf = self.ad.resolver()
            self.ad.comprometer(None)
            diag = inf.get('metodo', {})
        else:
            dg, b_ = NV.ControladorV14.meta_rel(bel, meta)
        tp3 = time.perf_counter()
        u_met = (v, w)
        parar = []
        if alto or self.alto:
            self.alto = True
            parar.append('alto')
        if inhibir:
            parar.append('inhibido')
        if pose_ot is not None and t - pose_ot[0] > self.t_ot_max:
            parar.append('ot')
        if self.t_ult_barrido is None or t - self.t_ult_barrido > self.t_lidar_max:
            parar.append('lidar')
        if t - t_od > self.t_odom_max:
            parar.append('odom')
        if not (math.isfinite(v) and math.isfinite(w)):
            parar.append('no_finito')
        for m in parar:
            self.n_paradas[m] += 1
        if bel is None:
            self.n_paradas['sin_pose'] += 1
        if parar:
            v, w = 0.0, 0.0
        v = min(self.v_max, max(0.0, v))
        w = min(self.w_max, max(-self.w_max, w))
        self.u_env = (v, w)
        info['motivos'] += parar
        info.update(od=od, tw=tw, bel=bel, per=per, u_N=u_met, u_prop=u_met, u_q=u_met, u_escudo=u_met, u=(v, w), escudo=None, mu=None,
                    a=None, alfa=self.ad.alpha, sigma_ef=self.sigma, t_b=0.0, lado=0, llego=self.llego, d_g=dg, beta=b_, obs=None,
                    edad_ot=None if pose_ot is None else t - pose_ot[0],
                    edad_lidar=None if self.t_ult_barrido is None else t - self.t_ult_barrido, edad_odom=t - t_od,
                    llegada_motivo=None, metodo_diag=diag,
                    tiempos=dict(barridos=tp1 - tp0, salida=tp2 - tp1, nominal=tp3 - tp2, politica=0.0, escudo=0.0,
                                 total=time.perf_counter() - tp0))
        return v, w, info
