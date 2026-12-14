"""[v15] Núcleo del controlador de UN robot para V15 — SIN ROS y sin E/S (puro y reproducible fuera de línea).

Importa el paquete de entrenamiento `v15` (no lo copia; perfil 'v15' por omisión) y reproduce, para un robot, la cadena de
`v15.entorno.Episodio` (`_percibir_todo` + `step` + `_obs`):
  barridos -> Percepcion.barrido; odometría de ahora -> Percepcion.salida(t, odom)
  -> pose creída (localización a bordo mapa+ICP, o la que se le dé) -> desconocidos (fuera del mapa) -> historia de pistas por id
  -> llegada por pose creída + C3 (v15.capas)  -> si llegó: (0, 0)
  -> N13.preparar -> u_N -> observación (127) -> política NumPy (μ determinista, recortada a [−1, 1])
  -> acción de V15 (α: α y factor de ceder s con |Δs| <= 0.1; M: corrección con pendiente limitada)
  -> v15.capas.salida (pendiente, Q, C2, E13, C1, C2, C5, parar en llegada) -> vigilancias -> mando.
La variante ('mano' / 'aprendida') la fija la POLÍTICA (.npz, campo `variante`); el nominal usa la regla α(σ) sólo en 'mano'.
C4 (rodeo con submetas) NO existe en V15.

Interfaz por tick (10 Hz): `ControladorV15.paso(t, barridos, odom, pose, meta, alto=False, inhibir=False) -> (v, ω, info)`.
  barridos  lista de dict(t_s, ranges, a0, da, poses[, fuente]) (poses de ODOMETRÍA por rayo, ver poses_rayos)
  odom      (t_odom, (x, y, θ), (v, ω))
  pose      (t_pose, (x, y, θ), t_corr) en el marco de la arena, o None. t_corr: instante de la última corrección de la localización
            (entra en la observación: min((t − t_corr)/10, 1)).
  meta      (x, y) en el marco de la arena.
Prueba de paridad con la simulación: `despliegue_v15/prueba_paridad_v15.py` (todas las capas activas).
"""
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
if os.environ.get('V13B_PERFIL', 'v15') != 'v15' or any(k.startswith('V13B_') and k != 'V13B_PERFIL' for k in os.environ) \
        or 'V15_R_ROBOT' in os.environ:
    raise RuntimeError('nucleo_v15: el despliegue usa SÓLO el perfil v15 congelado (quita V13B_* / V15_* del entorno)')
os.environ['V13B_PERFIL'] = 'v15'
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')

import numpy as np  # noqa: E402

from v15 import capas as CA  # noqa: E402
from v15 import entorno as EN  # noqa: E402
from v15 import exportar as EX  # noqa: E402
from v15 import nominal as NO  # noqa: E402
from v15 import params as PR  # noqa: E402
from v15 import percepcion as PE  # noqa: E402
from v15 import perfil as PF  # noqa: E402

T_BL_SWAN = (0.0, 0.0, math.pi)
MODOS = ('nominal', 'alfa', 'mov')
PAQUETE = 'v15'


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''):
            h.update(b)
    return h.hexdigest()


def huella_paquete():
    """sha256 de v15/*.py frente al protocolo congelado del entrenamiento (rl/results/v15/protocol.json)."""
    hs = {p.name: sha256(p) for p in sorted((RAIZ / 'v15').glob('*.py'))}
    prot = RAIZ / 'rl' / 'results' / 'v15' / 'protocol.json'
    ref = json.load(open(prot)).get('sha256', {}) if prot.exists() else None
    distintos = None if ref is None else sorted(set(k for k in ref if hs.get(k) != ref[k]) | set(k for k in hs if k not in ref))
    return dict(sha256=hs, distintos_del_protocolo=distintos, perfil=dict(PF.RESUMEN), paquete='v15')


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


# ---------------------------------------------------------------- odometría (igual que despliegue_v14)
class HistorialOdom:
    def __init__(self, maxlen=400, max_gap=0.15):
        self.a = np.zeros((0, 6))
        self.maxlen, self.max_gap = maxlen, max_gap
        self._th_unw = None

    def __len__(self):
        return self.a.shape[0]

    def agregar(self, t, pose, v, w):
        if len(self) and t <= self.a[-1, 0]:
            return False
        th = float(pose[2])
        if self._th_unw is not None:
            th = self._th_unw + wrap(th - self._th_unw)
        self._th_unw = th
        self.a = np.vstack([self.a[-(self.maxlen - 1):], [[t, pose[0], pose[1], th, v, w]]])
        return True

    def ultima(self):
        if not len(self):
            return None
        r = self.a[-1]
        return float(r[0]), (float(r[1]), float(r[2]), wrap(float(r[3]))), (float(r[4]), float(r[5]))

    def poses_en(self, ts):
        ts = np.atleast_1d(np.asarray(ts, float))
        A = self.a
        out = np.empty((ts.shape[0], 3))
        i = np.searchsorted(A[:, 0], ts, side='right') - 1
        for k, (tk, ik) in enumerate(zip(ts, i)):
            if ik < 0:
                r = A[0]
                p = EN.arc((r[1], r[2], r[3]), r[4], r[5], tk - r[0])
            elif ik >= A.shape[0] - 1 or A[ik + 1, 0] - A[ik, 0] > self.max_gap:
                r = A[ik]
                p = EN.arc((r[1], r[2], r[3]), r[4], r[5], tk - r[0])
            else:
                r0, r1 = A[ik], A[ik + 1]
                f = (tk - r0[0]) / (r1[0] - r0[0])
                p = (r0[1] + f * (r1[1] - r0[1]), r0[2] + f * (r1[2] - r0[2]), r0[3] + f * (r1[3] - r0[3]))
            out[k] = p
        return out


def poses_rayos(hist, t_s, n, ti, invertidos=False):
    k = np.arange(n)
    if invertidos:
        k = (n - 1) - k
    return hist.poses_en(t_s + k * float(ti))


# ---------------------------------------------------------------- política
class Politica:
    """v15.exportar.PoliticaNP con su estado de GRU; comprueba modelo y variante."""

    def __init__(self, ruta, modo):
        P = np.load(ruta, allow_pickle=False)
        self.modelo, self.etapa, self.d = str(P['modelo']), str(P['etapa']), int(P['d'])
        self.variante = str(P['variante'])
        if self.modelo != modo or self.d != 2 or self.variante not in PR.VARIANTES:
            raise ValueError('política %s: modelo %r, d=%d, variante %r; se pidió el modo %r' % (ruta, self.modelo, self.d, self.variante, modo))
        for k in P.files:
            if k.startswith('p__') and not np.all(np.isfinite(P[k])):
                raise ValueError('política %s: %s no finito' % (ruta, k))
        self.meta = str(P['meta']) if 'meta' in P.files else ''
        self.np = EX.PoliticaNP(ruta)
        self.sha = sha256(ruta)
        self.ruta = str(ruta)
        self.h = self.np.h0()

    def reiniciar(self):
        self.h = self.np.h0()

    def paso(self, obs, sig_ef):
        mu, self.h = self.np.paso(obs, sig_ef, self.h, self.etapa)
        return np.asarray(mu, float)


# ---------------------------------------------------------------- controlador
class ControladorV15:
    def __init__(self, modo='nominal', sigma=0.5, politica=None, variante=None, T_BL=T_BL_SWAN, fuera=None, t_pose_max=2.0,
                 t_lidar_max=2.0, t_odom_max=2.0, percep_cfg=None, vigilancias=True):
        """variante: la de la política (obligatoria y debe coincidir si se da); en modo 'nominal' sin política, la variante del nominal
        ('aprendida' = sin regla, 'mano' = con regla α(σ)). fuera: función W (K, 2) marco arena -> máscara «fuera del mapa» (desconocidos);
        None = sin desconocidos. t_*_max: datos más viejos -> mando cero (tolerancias «sin bloqueos» de la arena: 2 s)."""
        if modo not in MODOS:
            raise ValueError('modo %r' % modo)
        if not (0.0 <= sigma <= 1.0):
            raise ValueError('σ=%r fuera de [0, 1]' % sigma)
        self.modo = modo
        self.pol = None
        if modo != 'nominal':
            if politica is None:
                raise ValueError('el modo %r necesita una política (.npz)' % modo)
            self.pol = politica if isinstance(politica, Politica) else Politica(politica, modo)
            if variante is not None and variante != self.pol.variante:
                raise ValueError('variante %r distinta de la de la política (%r)' % (variante, self.pol.variante))
            variante = self.pol.variante
        variante = variante or 'aprendida'
        self.variante = variante
        self.v_max, self.w_max = PR.V_MAX_V15, PR.W_MAX
        self.sigma = float(sigma)
        self.fuera = fuera
        self.t_pose_max, self.t_lidar_max, self.t_odom_max = t_pose_max, t_lidar_max, t_odom_max
        self.vigilancias = bool(vigilancias)          # False SÓLO en la prueba de paridad (el entorno no tiene vigilancias)
        self.percep = PE.Percepcion(percep_cfg or PE.CFG, T_BL)
        self.n13 = NO.N13(self.v_max, self.sigma, pend=PR.pend_regla(variante))
        self.capas = CA.Capas()
        self.hist = {}
        self.s_ag = 1.0
        self.c_mov = np.zeros(2)
        self.u_env = (0.0, 0.0)
        self.u_env_prev = (0.0, 0.0)
        self.uN = (0.0, 0.0)
        self.th_odo = None
        self.t_ult_barrido = None
        self.llego = False
        self.alto = False
        self.k = 0
        self.n_paradas = {'pose': 0, 'lidar': 0, 'odom': 0, 'sin_pose': 0, 'alto': 0, 'no_finito': 0, 'inhibido': 0}

    def precalentar(self):
        """compila numba y ejercita la cadena con datos sintéticos en una instancia aparte (no toca el estado de ESTE controlador)."""
        c = ControladorV15('nominal', self.sigma, None, variante=self.variante, T_BL=self.percep.T_BL, vigilancias=False)
        n = 360
        ang = np.linspace(-math.pi, math.pi, n, endpoint=False)
        rr = np.where(np.abs(ang) < 2.0, 1.5, np.inf)
        rr[100:103] = 0.8
        t0 = time.perf_counter()
        for k in range(8):
            t = 0.1 * k
            c.paso(t, [dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / n, poses=(0.0, 0.0, 0.0))],
                   (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0), t), (2.0, 0.0))
        if self.pol is not None:
            h = self.pol.h
            self.pol.paso(np.zeros(EN.OBS_DIM, np.float32), 0.5)
            self.pol.h = h
        return time.perf_counter() - t0

    # -- observación (idéntica a v15.entorno.Episodio._obs) --------------------------------------------------------------
    def observacion(self, per, dg, b, tw, t_corr, t):
        o = np.zeros(EN.OBS_DIM, np.float32)
        o[0:36] = per['sectores'] / 3.0
        o[36:72] = per['sectores_prev'] / 3.0
        for k, p in enumerate(per['pistas'][:3]):
            o[72 + 8 * k:80 + 8 * k] = (p['x'], p['y'], p['vx'], p['vy'], min(p['edad'], 5.0), p['frac'], float(p['movil']), 1.0)
        o[96:100] = (min(dg, 3.0) / 3.0, math.cos(b), math.sin(b), min((t - t_corr) / 10.0, 1.0))
        vm, wm = self.v_max, self.w_max
        o[100:106] = (tw[0] / vm, tw[1] / wm, self.u_env[0] / vm, self.u_env[1] / wm, self.u_env_prev[0] / vm, self.u_env_prev[1] / wm)
        o[106:108] = (self.uN[0] / vm, self.uN[1] / wm)
        o[108 + self.n13.lado_cercano] = 1.0
        o[111] = min(self.n13.t_b / PR.T_SIGMA, 10.0)
        o[112] = self.sigma
        for k, p in enumerate(per['pistas'][:3]):
            o[113 + 4 * k:117 + 4 * k] = EN.rasgos_pista(p, tw[0], self.hist.get(p['id']), vm)
        if self.modo == 'mov':
            o[125:127] = (self.c_mov[0] / vm, self.c_mov[1] / wm)
        else:
            o[125:127] = (self.n13.alpha, self.s_ag)
        return o

    # -- un tick ------------------------------------------------------------------------------------------------------------
    def paso(self, t, barridos, odom, pose, meta, alto=False, inhibir=False, llegada_externa=None):
        tp0 = time.perf_counter()
        vm, wm = self.v_max, self.w_max
        info = dict(t=t, k=self.k, motivos=[])
        self.k += 1
        t_od, p_od, tw = odom
        if not all(math.isfinite(float(x)) for x in [t, t_od] + list(p_od) + list(tw)):
            self.n_paradas['no_finito'] += 1
            self.u_env_prev, self.u_env = self.u_env, (0.0, 0.0)
            per = dict(sectores=np.full(PE.K_SECT, PE.CFG.R_SECT), sectores_prev=np.full(PE.K_SECT, PE.CFG.R_SECT),
                       estructura=np.zeros((0, 2)), pistas=[], tentativas=[])
            info.update(motivos=['no_finito'], od=None, tw=(0.0, 0.0), bel=None, per=per, u_N=(0.0, 0.0), u_prop=(0.0, 0.0), u_pre_c2=None,
                        u_q=None, escudo=None, u=(0.0, 0.0), u_escudo=(0.0, 0.0), mu=None, a=None, alfa=self.n13.alpha, s=self.s_ag,
                        c_mov=tuple(self.c_mov), sigma_ef=self.n13.sigma_ef(), t_b=self.n13.t_b, lado=self.n13.lado_cercano,
                        llego=self.llego, llegada_motivo=self.capas.motivo_llegada, d_g=float('nan'), beta=float('nan'), obs=None,
                        capas=dict(self.capas.n), edad_odom=float('nan'), edad_lidar=None, edad_ot=None, tiempos=dict(total=0.0))
            return 0.0, 0.0, info
        for bb in barridos:
            if not (math.isfinite(bb['t_s']) and np.all(np.isfinite(np.asarray(bb['poses'], float)))):
                continue
            self.percep.barrido(bb['t_s'], bb['ranges'], bb['a0'], bb['da'], bb['poses'], bb.get('fuente'))
            self.t_ult_barrido = bb['t_s'] if self.t_ult_barrido is None else max(self.t_ult_barrido, bb['t_s'])
        tw = (float(tw[0]), float(tw[1]))
        od = EN.arc(tuple(p_od), tw[0], tw[1], t - t_od)
        per = self.percep.salida(t, od)
        bel, t_corr = None, None
        if pose is not None and all(math.isfinite(float(x)) for x in list(pose[1]) + [pose[0]]):
            t_p, p_p, t_corr = pose
            bel = tuple(float(x) for x in p_p)
            if t > t_p:
                bel = EN.arc(bel, tw[0], tw[1], t - t_p)
        dth = 0.0 if self.th_odo is None else od[2] - self.th_odo
        self.th_odo = od[2]
        if self.fuera is not None and bel is not None:
            per, nd = CA.Capas.desconocidos(per, bel, self.fuera)
            info['desconocidos'] = nd
        EN.actualizar_historia(self.hist, per['pistas'], t)
        if llegada_externa is not None:
            self.llego = self.llego or bool(llegada_externa)
            self.capas.llego = self.llego
        elif bel is not None:
            self.llego = self.capas.llegada(t, bel, meta, tw[0], per)
        n = self.n13
        mu = a = obs = None
        ut = (0.0, 0.0)
        ic = {}
        dg = b = float('nan')
        if self.llego or bel is None:
            ve, we = 0.0, 0.0
            self.uN = (0.0, 0.0)
            if bel is None:
                info['motivos'].append('sin_pose')
        else:
            dx, dy = meta[0] - bel[0], meta[1] - bel[1]
            dg, b = math.hypot(dx, dy), wrap(math.atan2(dy, dx) - bel[2])
            n.preparar(t, per, dg, b, tw[0], dth)
            v_, w_, infN = n.resolver(n.alfa_siguiente(0.0))
            self.uN, uN_vH = (v_, w_), infN.get('vH', (0.0, 0.0))
            obs = self.observacion(per, dg, b, tw, t_corr if t_corr is not None else t, t)
            if self.pol is not None:
                mu = self.pol.paso(obs, float(np.float32(n.sigma_ef())))
                a = np.clip(mu, -1.0, 1.0)
            # acción -> ũ (como v15.entorno.step)
            a_al, s_new = 0.0, 1.0
            if self.modo == 'alfa':
                a_al = float(a[0])
                h = NO.cautela_efectiva(n.alfa_siguiente(a_al))[3]
                s_obj = min(1.0 / h, max(0.3, 1.0 + 0.7 * float(a[1])))
                s_new = self.s_ag + min(0.1, max(-0.1, s_obj - self.s_ag))
            self.s_ag = s_new
            if a_al != 0.0 or s_new != 1.0:
                al = n.alfa_siguiente(a_al)
                v2, w2, inf2 = n.resolver(al, s_new)
                n.comprometer(al, inf2.get('vH', (0.0, 0.0)), w2)
                ut = (v2, w2)
            else:
                n.comprometer(n.alfa_siguiente(0.0), uN_vH, self.uN[1])
                ut = tuple(self.uN)
            if self.modo == 'mov':
                c = self.c_mov
                c[0] += min(0.02, max(-0.02, float(a[0]) * vm - c[0]))
                c[1] += min(0.06, max(-0.06, float(a[1]) * wm - c[1]))
                ut = (ut[0] + c[0], ut[1] + c[1])
            ut = (min(vm, max(0.0, ut[0])), min(wm, max(-wm, ut[1])))
            ve, we, ic = self.capas.salida(t, ut, self.u_env, per, tw[0], dg, b, vm)
            self.capas.enviado(t, ve, we)
        # vigilancias (el estado interno ya avanzó; sólo cambia lo que se manda)
        parar = []
        if alto or self.alto:
            self.alto = True
            parar.append('alto')
        if inhibir:
            parar.append('inhibido')
        if self.vigilancias:
            if pose is not None and t - pose[0] > self.t_pose_max:
                parar.append('pose')
            if self.t_ult_barrido is None or t - self.t_ult_barrido > self.t_lidar_max:
                parar.append('lidar')
            if t - t_od > self.t_odom_max:
                parar.append('odom')
        for m in parar:
            self.n_paradas[m] += 1
        u_escudo = (ve, we)                          # salida del modelo (capas) antes de las vigilancias
        if parar:
            ve, we = 0.0, 0.0
        ve = min(vm, max(0.0, ve))
        we = min(wm, max(-wm, we))
        self.u_env_prev = self.u_env
        self.u_env = (ve, we)
        info['motivos'] += parar
        info.update(od=od, tw=tw, bel=bel, per=per, u_N=tuple(self.uN), u_prop=ut, u_pre_c2=ic.get('u_pre_c2'), u_q=ic.get('u_q'),
                    escudo=ic.get('escudo'), u=(ve, we), mu=mu, a=a, alfa=n.alpha, s=self.s_ag, c_mov=tuple(self.c_mov),
                    sigma_ef=n.sigma_ef(), t_b=n.t_b, lado=n.lado_cercano, llego=self.llego, llegada_motivo=self.capas.motivo_llegada,
                    d_g=dg, beta=b, obs=obs, capas=dict(self.capas.n), u_escudo=u_escudo, edad_odom=t - t_od,
                    edad_lidar=None if self.t_ult_barrido is None else t - self.t_ult_barrido,
                    edad_ot=None if pose is None else t - pose[0], tiempos=dict(total=time.perf_counter() - tp0))
        return ve, we, info


def pistas_mundo(per_pistas, bel):
    """pistas del marco del robot al de la arena con la pose creída (para registrar/visualizar; igual que nucleo_v14)."""
    c, s = math.cos(bel[2]), math.sin(bel[2])
    return [dict(id=int(p['id']), x=bel[0] + c * p['x'] - s * p['y'], y=bel[1] + s * p['x'] + c * p['y'], xr=p['x'], yr=p['y'], vx=p['vx'],
                 vy=p['vy'], edad=p['edad'], frac=p['frac'], movil=bool(p['movil'])) for p in per_pistas]
