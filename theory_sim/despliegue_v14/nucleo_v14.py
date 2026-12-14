"""V14: núcleo del controlador de UN robot, SIN ROS y sin E/S (puro y reproducible fuera de línea).

Reproduce para un robot la cadena de `v13b.entorno.Episodio` (`_percibir_todo` + `step` + `_obs`), importando el código de v13b (no lo
copia) con el perfil V13B_PERFIL=v14 fijado ANTES de importarlo:

  barridos nuevos -> Percepcion.barrido;  odometría de ahora -> Percepcion.salida(t, odom)
  -> meta relativa con la pose de OptiTrack (x, y, rumbo del ROBOT ya corregido)
  -> N13.preparar(t, per, d_g, β, v_med, Δθ_odom) -> u_N = N13.resolver(N13.alfa_siguiente(0))
  -> observación (113) -> política (modo 'alfa' o 'mov', μ determinista, recortada a [−1, 1])
  -> N13.comprometer -> ũ recortado -> pendiente (1.5 m/s², 3 rad/s² respecto del último mando ENVIADO) -> Q (zona muerta)
  -> E13 (escudo) -> corrección (0, ω) con |ω| < Q_W1 -> mando
  + vigilancias (pose de OptiTrack caducada, LIDAR caducado, odometría caducada, ALTO) y recorte final a los límites.

Interfaz por tick (10 Hz): `ControladorV14.paso(t, barridos, odom, pose_ot, meta, sigma=None, alto=False) -> (v, ω, info)`.
  t        instante del tick (s, MISMO reloj que todos los sellos que entran).
  barridos lista (en orden de sello) de dict(t_s, ranges, a0, da, poses[, fuente]) llegados desde el tick anterior; `poses` es la pose
           de ODOMETRÍA (3,) común o (n, 3) una por rayo (ver `HistorialOdom.poses_en`). Marco del láser: T_BL del constructor.
  odom     (t_odom, (x, y, θ), (v, ω)): última muestra de odometría (marco odom); se extrapola en arco hasta t como en el entorno.
  pose_ot  (t_ot, (x, y, θ_robot)) en el marco de la arena (OptiTrack) o None. θ_robot = rumbo del cuerpo rígido + desfase del robot.
  meta     (x, y) en el marco de la arena.
  sigma    prioridad propia σ (por defecto la del constructor). Sin comunicación entre robots: cada robot sólo usa la suya.

Paquete de simulación: V14_PAQUETE = v13b (por defecto, el del entrenamiento) | v14r (márgenes a la mitad; ver v14r/__init__.py). Se lee
AL IMPORTAR. Con v14r, ControladorV14 admite además mejoras OPCIONALES de despliegue, TODAS desactivadas por defecto en el constructor
(así la paridad con la simulación sigue exacta) y activadas por controlador_v14.py sólo con --paquete v14r:
  v_min        (C1) tras el escudo, si 0 < v < v_min se prueba con el MISMO escudo el candidato (v_min, ω): admisible -> v_min, si no 0.
  t_inv_final  (C2) bloqueo de inversiones de giro T_INV en la salida final de TODOS los modos. Se aplica ANTES del escudo (sobre el
               mando ya con pendiente y Q): el escudo valida entonces el ω que de verdad se manda (ω = 0 tras el escudo cambiaría la
               trayectoria que el escudo aprobó). El escudo nunca exige girar: sólo conserva ω o lo pone a 0. Tras el escudo sólo se
               vigila el caso v = 0 (corrección Q_W1 / zona muerta), donde quitar el giro no puede crear riesgo.
  meta_ocupada (C3) radio (m) alrededor de la meta en que una pista confirmada cuenta como «meta ocupada»; con el robot a < d_meta_prox de
               la meta y sin avanzar (rapidez medida < V_QUIETO) t_sin_avanzar s -> llegada con motivo LLEGO_PROXIMIDAD.

Llegada: como en el entorno (d_g <= ARRIVE y |v| < 0.02 m/s con la pose CREÍDA, porque en el robot no hay verdad), enclavada: a partir de
ahí manda (0, 0). En la prueba de paridad se usa la llegada del entorno (`llegada_externa`).
"""
import hashlib
import importlib
import json
import math
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]                 # theory_sim
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# ---------------------------------------------------------------- perfil v14 ANTES de importar v13b
PAQUETES = ('v13b', 'v14r', 'v14s')
PAQUETE = os.environ.get('V14_PAQUETE', 'v13b').strip() or 'v13b'
if PAQUETE not in PAQUETES:
    raise RuntimeError('nucleo_v14: V14_PAQUETE=%r no es uno de %s' % (PAQUETE, PAQUETES))
CAUTELA_PAQUETE = {'v13b': '0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.85', 'v14r': '0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85',
                   'v14s': '0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85'}
PERFIL_V14 = {'V13B_PERFIL': 'v14', 'V13B_PISTA': 'radial', 'V13B_ESTR': 'r2',
              'V13B_CAUTELA': CAUTELA_PAQUETE[PAQUETE], 'V13B_ALFA': '0.5,0.5,0.5', 'V13B_T_INV': '3',
              'V13B_T_NH': '1.4', 'V13B_TIPO': 'orig', 'V13B_DIR': 'orig'}
_explicitas = {k: v for k, v in os.environ.items() if k.startswith('V13B_') and k != 'V13B_PERFIL'}
if _explicitas:
    raise RuntimeError('nucleo_v14: hay variables V13B_* definidas en el entorno (%s); el despliegue usa SÓLO el perfil v14' % _explicitas)
if os.environ.get('V13B_PERFIL', 'v14') != 'v14':
    raise RuntimeError('nucleo_v14: V13B_PERFIL=%r (debe ser v14 o no estar definida)' % os.environ['V13B_PERFIL'])
os.environ['V13B_PERFIL'] = 'v14'
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
# [2026-11-19] Bloqueo de inversiones de giro del nominal (T_INV del perfil v14 = 3 s) configurable con V14_T_INV_NOMINAL (s). En el robot real
# (sobrepaso de ω ×1.3–1.9 y retardo) el bloqueo de 3 s sin nadie cerca produce zigzag hacia la meta (findings §AAAAAA-98). Sin la
# variable, el perfil queda exactamente como se entrenó (paridad).
_t_inv_nom = os.environ.get('V14_T_INV_NOMINAL', '').strip()
if _t_inv_nom:
    if not (_t_inv_nom.replace('.', '', 1).isdigit() and float(_t_inv_nom) >= 0.0):
        raise RuntimeError('nucleo_v14: V14_T_INV_NOMINAL=%r no es un número >= 0' % _t_inv_nom)
    os.environ['V13B_T_INV'] = _t_inv_nom
    PERFIL_V14['V13B_T_INV'] = _t_inv_nom

import numpy as np  # noqa: E402

PF = importlib.import_module(PAQUETE + '.perfil')

if PF.RESUMEN != PERFIL_V14:
    raise RuntimeError('nucleo_v14: perfil efectivo %s distinto del v14 esperado %s (¿se importó el paquete antes con otro perfil?)'
                       % (PF.RESUMEN, PERFIL_V14))

EN = importlib.import_module(PAQUETE + '.entorno')     # sólo constantes y funciones puras: OBS_DIM, cuantizar, arc, wrap
ES = importlib.import_module(PAQUETE + '.escudo')
EX = importlib.import_module(PAQUETE + '.exportar')
NO = importlib.import_module(PAQUETE + '.nominal')
PR = importlib.import_module(PAQUETE + '.params')
PE = importlib.import_module(PAQUETE + '.percepcion')

T_BL_SWAN = (0.0, 0.0, math.pi)          # láser -> base de los SWAN (LIDAR girado 180°; diag_v13 usa −π, equivalente)
T_OT_MAX = 0.30                          # s: pose de OptiTrack más vieja -> parar
T_LIDAR_MAX = 0.50                       # s: último barrido procesado más viejo (por su sello) -> parar
T_ODOM_MAX = 0.30                        # s: última odometría más vieja -> parar (no estaba en el pedido; ver README)
V_QUIETO = EN.V_QUIETO                   # 0.02 m/s (llegada)
DESFASE_RUMBO = {'robot1': math.radians(121.75), 'robot2': math.radians(-118.41)}   # diag_v13/d012 (par_ot_213317)
MODOS = ('nominal', 'alfa', 'mov')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''):
            h.update(b)
    return h.hexdigest()


MANIFIESTO_V14R = Path(__file__).resolve().parent / 'manifiesto_v14r.json'


def huella_paquete():
    """sha256 de <paquete>/*.py y comparación con la referencia congelada. v13b: rl/results/v14/protocol.json (el que congeló el
    entrenamiento V14). v14r: despliegue_v14/manifiesto_v14r.json (escrito por manifiesto_v14r.py; v14r no tiene protocolo propio).
    `distintos_del_protocolo` = nombres que difieren, faltan o sobran (None si no hay referencia)."""
    d = RAIZ / PAQUETE
    hs = {p.name: sha256(p) for p in sorted(d.glob('*.py'))}
    ref = None
    if PAQUETE == 'v13b':
        prot = RAIZ / 'rl' / 'results' / 'v14' / 'protocol.json'
        if prot.exists():
            ref = json.load(open(prot)).get('sha256', {})
    elif (Path(__file__).resolve().parent / ('manifiesto_%s.json' % PAQUETE)).exists():   # v14r, v14s
        ref = json.load(open(Path(__file__).resolve().parent / ('manifiesto_%s.json' % PAQUETE))).get('sha256', {})
    distintos = None
    if ref is not None:
        distintos = sorted(k for k in ref if hs.get(k) != ref[k]) if PAQUETE == 'v13b' else sorted(
            set(k for k in ref if hs.get(k) != ref[k]) | set(k for k in hs if k not in ref))
    return dict(sha256=hs, distintos_del_protocolo=distintos, perfil=dict(PF.RESUMEN), paquete=PAQUETE)


huella_v13b = huella_paquete        # nombre histórico


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def arc(p, v, w, dt):
    return EN.arc(p, v, w, dt)


# ---------------------------------------------------------------- odometría: historial e interpolación por rayo
class HistorialOdom:
    """muestras (t, x, y, θ, v, ω) de odometría crecientes en t (reloj del controlador). `poses_en(ts)` interpola (θ sin envolver) y,
    fuera del intervalo, extrapola en arco con el twist de la muestra extrema; hueco > max_gap entre muestras -> arco desde la anterior."""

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
        """(t, (x, y, θ), (v, ω)) o None."""
        if not len(self):
            return None
        r = self.a[-1]
        return float(r[0]), (float(r[1]), float(r[2]), wrap(float(r[3]))), (float(r[4]), float(r[5]))

    def poses_en(self, ts):
        ts = np.atleast_1d(np.asarray(ts, float))
        A = self.a
        out = np.empty((ts.shape[0], 3))
        i = np.searchsorted(A[:, 0], ts, side='right') - 1          # muestra anterior (o −1)
        for k, (tk, ik) in enumerate(zip(ts, i)):
            if ik < 0:
                r = A[0]
                p = arc((r[1], r[2], r[3]), r[4], r[5], tk - r[0])
            elif ik >= A.shape[0] - 1 or A[ik + 1, 0] - A[ik, 0] > self.max_gap:
                r = A[ik]
                p = arc((r[1], r[2], r[3]), r[4], r[5], tk - r[0])
            else:
                r0, r1 = A[ik], A[ik + 1]
                f = (tk - r0[0]) / (r1[0] - r0[0])
                p = (r0[1] + f * (r1[1] - r0[1]), r0[2] + f * (r1[2] - r0[2]), r0[3] + f * (r1[3] - r0[3]))
            out[k] = p
        return out


def poses_rayos(hist, t_s, n, ti, invertidos=False):
    """pose de odometría de cada rayo de un barrido con sello t_s (instante del PRIMER rayo, convención de LaserScan) y paso ti.
    invertidos=True (F5): el rayo de índice i se tomó en t_s + (n − 1 − i)·ti (driver que entrega los rayos en orden temporal inverso;
    decidirlo con orden_rayos.py sobre un giro de PF-1)."""
    k = np.arange(n)
    if invertidos:
        k = (n - 1) - k
    return hist.poses_en(t_s + k * float(ti))


# ---------------------------------------------------------------- política
class Politica:
    """envoltorio de v13b.exportar.PoliticaNP (inferencia SÓLO NumPy, sin torch) con su estado de GRU."""

    def __init__(self, ruta, modo):
        P = np.load(ruta, allow_pickle=False)
        self.modelo, self.etapa, self.d = str(P['modelo']), str(P['etapa']), int(P['d'])
        self.meta = str(P['meta']) if 'meta' in P.files else ''
        esperado = {'alfa': ('alfa', 1), 'mov': ('mov', 2)}[modo]
        if (self.modelo, self.d) != esperado:
            raise ValueError('política %s es modelo %r con d=%d; el modo %r exige %s' % (ruta, self.modelo, self.d, modo, esperado))
        for k in P.files:
            if k.startswith('p__') and not np.all(np.isfinite(P[k])):
                raise ValueError('política %s: %s no finito' % (ruta, k))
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
class ControladorV14:
    def __init__(self, modo='nominal', v_max=0.20, sigma=0.5, politica=None, T_BL=T_BL_SWAN, t_ot_max=T_OT_MAX,
                 t_lidar_max=T_LIDAR_MAX, t_odom_max=T_ODOM_MAX, extrapolar_pose=True, llegada_propia=True, percep_cfg=None,
                 eps_movil=None, geocerca=None, v_min=0.0, t_inv_final=0.0, meta_ocupada=0.0, d_meta_prox=0.7, t_sin_avanzar=2.0,
                 d_encuentro=None, parar_en_llegada=False, desbloqueo=0.0):
        """geocerca: (xmin, xmax, ymin, ymax) en el marco de OptiTrack o None; con la pose creída fuera -> mando cero (pausa).
        v_min, t_inv_final, meta_ocupada: mejoras C1–C3 de despliegue (ver docstring del módulo); 0 = desactivada (paridad exacta)."""
        if modo not in MODOS:
            raise ValueError('modo %r no es uno de %s' % (modo, MODOS))
        if not (math.isfinite(v_max) and 0.0 < v_max <= 0.30 + 1e-9):
            raise ValueError('v_max=%r fuera de (0, 0.30]' % v_max)
        if not (0.0 <= sigma <= 1.0):
            raise ValueError('σ=%r fuera de [0, 1]' % sigma)
        if modo != 'nominal' and politica is None:
            raise ValueError('el modo %r necesita una política (.npz)' % modo)
        self.modo = modo
        self.v_max = float(v_max)
        self.w_max = PR.W_MAX                       # 1.2 rad/s: el de entrenamiento (normaliza la observación); no se cambia
        self.sigma = float(sigma)
        self.pol = None
        if modo != 'nominal':
            self.pol = politica if isinstance(politica, Politica) else Politica(politica, modo)
        self.eps_movil = ES.EPS_MOVIL if eps_movil is None else eps_movil
        self.t_ot_max, self.t_lidar_max, self.t_odom_max = t_ot_max, t_lidar_max, t_odom_max
        self.extrapolar_pose = extrapolar_pose
        self.geocerca = None if geocerca is None else tuple(float(x) for x in geocerca)
        self.llegada_propia = llegada_propia
        if not (v_min >= 0.0 and t_inv_final >= 0.0 and meta_ocupada >= 0.0 and d_meta_prox > 0.0 and t_sin_avanzar >= 0.0):
            raise ValueError('v_min, t_inv_final, meta_ocupada, d_meta_prox, t_sin_avanzar deben ser >= 0 (> 0 d_meta_prox)')
        self.v_min, self.t_inv_final, self.meta_ocupada = float(v_min), float(t_inv_final), float(meta_ocupada)
        self.d_meta_prox, self.t_sin_avanzar = float(d_meta_prox), float(t_sin_avanzar)
        # [2026-11-19] C2 sólo en encuentros: con d_encuentro (m) el bloqueo de salida actúa sólo si hay una pista a menos de esa distancia;
        # None = siempre (comportamiento anterior, paridad)
        self.d_encuentro = None if d_encuentro is None else float(d_encuentro)
        # [2026-11-19] parar al entrar en el radio de llegada (ARRIVE = 0.15 m, el mismo criterio de LLEGO) en vez de seguir buscando
        # ARRIVE_STOP = 5 cm: en el robot real el error de pose de pocos cm se vuelve β grande y el robot gira en el sitio junto a la meta
        self.parar_en_llegada = bool(parar_en_llegada)
        # [2026-11-20] objetos DESCONOCIDOS: retornos del barrido que no están en el mapa de la arena ni junto a una pista se agregan como
        # pistas quietas (cuerpo de robot completo). Un robot apagado sólo deja ver la cabeza de su LIDAR y quedaba como «estructura»
        # (0.255 m al punto) -> contacto de cuerpos (findings §AAAAAA-104). Lo activa el controlador con la KD del mapa (fuente mapa).
        self.mapa_arbol = None
        self.d_fuera_mapa = 0.20
        # [2026-11-20] C5 giro de desbloqueo: quieto, con el escudo cortando el avance >= desbloqueo s y la meta a > 60° del frente -> giro en
        # el sitio hacia la meta (0, ±0.8 rad/s) hasta |β| < 30°. Girar sin avanzar no acerca el disco del robot a nada. 0 = apagado.
        self.desbloqueo = float(desbloqueo)
        self.t_bloq = None
        self.girando = False
        self.escape = None          # [2026-11-20] maniobra de escape: None | ('girar', t0, signo) | ('avanzar', t0)
        self.w_sgn_f, self.t_w_f = 0, -math.inf          # último giro >= Q_W1 ENVIADO (signo, instante) para C2
        self.t_quieto = None                              # desde cuándo la rapidez medida < V_QUIETO (C3)
        self.motivo_llegada = None
        self.n_mejoras = {'v_min_sube': 0, 'v_min_cero': 0, 'inv_final': 0, 'llegada_proximidad': 0, 'desbloqueo': 0}
        self.percep = PE.Percepcion(percep_cfg or PE.CFG, T_BL)
        self.n13 = NO.N13(self.v_max, self.sigma)
        self.u_env = (0.0, 0.0)                     # último mando ENVIADO (tras escudo y vigilancias)
        self.u_env_prev = (0.0, 0.0)
        self.uN = (0.0, 0.0)
        self.th_odo = None
        self.t_ult_barrido = None                   # sello del último barrido procesado
        self.llego = False
        self.alto = False
        self.k = 0
        self.n_paradas = {'ot': 0, 'lidar': 0, 'odom': 0, 'sin_pose': 0, 'alto': 0, 'no_finito': 0, 'inhibido': 0,
                          'geocerca': 0, 'barrido_no_finito': 0}

    # -- utilidades ---------------------------------------------------------------------------------------------
    def precalentar(self):
        """compila numba y ejercita la cadena con datos sintéticos (instancia aparte: no toca el estado de ESTE controlador)."""
        c = ControladorV14('nominal', self.v_max, self.sigma, None, self.percep.T_BL)
        n = 360
        a = np.linspace(-math.pi, math.pi, n, endpoint=False)
        rr = np.where(np.abs(a) < 2.0, 1.5, np.inf)
        rr[100:103] = 0.8
        t0 = time.perf_counter()
        for k in range(8):
            t = 0.1 * k
            c.paso(t, [dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / n, poses=(0.0, 0.0, 0.0))],
                   (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0)), (2.0, 0.0))
        if self.pol is not None:
            p = self.pol
            h = p.h
            p.paso(np.zeros(EN.OBS_DIM, np.float32), 0.5)
            p.h = h
        return time.perf_counter() - t0

    def _cero(self, t, info, motivo, tp0):
        """mando cero sin avanzar percepción ni N13 (entradas inválidas); info completa para el registro."""
        self.n_paradas[motivo] += 1
        self.u_env_prev = self.u_env
        self.u_env = (0.0, 0.0)
        info['motivos'].append(motivo)
        n = self.n13
        info.update(od=None, tw=(0.0, 0.0), bel=None, per=_per_vacia(), u_N=(0.0, 0.0), u_prop=(0.0, 0.0), u_q=(0.0, 0.0),
                    u_escudo=(0.0, 0.0), u=(0.0, 0.0), escudo=None, mu=None, a=None, alfa=n.alpha, sigma_ef=n.sigma_ef(), t_b=n.t_b,
                    lado=n.lado_cercano, llego=self.llego, d_g=float('nan'), beta=float('nan'), obs=None, edad_ot=None,
                    edad_lidar=None if self.t_ult_barrido is None else t - self.t_ult_barrido, edad_odom=float('nan'),
                    tiempos=dict(barridos=0.0, salida=0.0, nominal=0.0, politica=0.0, escudo=0.0, total=time.perf_counter() - tp0))
        return 0.0, 0.0, info

    def _desconocidos(self, per, bel, info):
        E = np.asarray(per.get('estructura', np.zeros((0, 2))), float).reshape(-1, 2)
        if not len(E):
            return per
        c, s = math.cos(bel[2]), math.sin(bel[2])
        W = np.column_stack([bel[0] + c * E[:, 0] - s * E[:, 1], bel[1] + s * E[:, 0] + c * E[:, 1]])
        d, _ = self.mapa_arbol.query(W, distance_upper_bound=self.d_fuera_mapa)
        U = E[~np.isfinite(d) & (np.hypot(E[:, 0], E[:, 1]) < 2.5)]
        for p in per['pistas']:
            if len(U):
                U = U[np.hypot(U[:, 0] - p['x'], U[:, 1] - p['y']) > 0.35]
        if not len(U):
            return per
        k = np.floor(U / 0.30).astype(np.int64)
        _, inv = np.unique(k, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        extra = []
        for g in range(inv.max() + 1):
            G = U[inv == g]
            if len(G) < 2:                       # un rayo suelto no basta
                continue
            extra.append(dict(id=-(g + 1), x=float(G[:, 0].mean()), y=float(G[:, 1].mean()), vx=0.0, vy=0.0, vxs=0.0, vys=0.0, edad=5.0,
                              frac=1.0, movil=False, conf=True, _src='desconocido', dt_ext=0.0, t_med=0.0))
        if not extra:
            return per
        per = dict(per)
        per['pistas'] = sorted(list(per['pistas']) + extra, key=lambda p: math.hypot(p['x'], p['y']))
        info['desconocidos'] = len(extra)
        return per

    @staticmethod
    def meta_rel(bel, meta):
        dx, dy = meta[0] - bel[0], meta[1] - bel[1]
        return math.hypot(dx, dy), wrap(math.atan2(dy, dx) - bel[2])

    def observacion(self, per, dg, b, tw, t_corr, t):
        """idéntica a v13b.entorno.Episodio._obs (113, float32)."""
        o = np.zeros(EN.OBS_DIM, np.float32)
        o[0:36] = per['sectores'] / 3.0
        o[36:72] = per['sectores_prev'] / 3.0
        for k, p in enumerate(per['pistas'][:3]):
            o[72 + 8 * k:80 + 8 * k] = (p['x'], p['y'], p['vx'], p['vy'], min(p['edad'], 5.0), p['frac'], float(p['movil']), 1.0)
        o[96:100] = (min(dg, 3.0) / 3.0, math.cos(b), math.sin(b), min((t - t_corr) / 10.0, 1.0))
        vm, wm = self.v_max, PR.W_MAX
        o[100:106] = (tw[0] / vm, tw[1] / wm, self.u_env[0] / vm, self.u_env[1] / wm, self.u_env_prev[0] / vm, self.u_env_prev[1] / wm)
        o[106:108] = (self.uN[0] / vm, self.uN[1] / wm)
        o[108 + self.n13.lado_cercano] = 1.0
        o[111] = min(self.n13.t_b / PR.T_SIGMA, 10.0)
        o[112] = self.sigma
        return o

    # -- un tick ------------------------------------------------------------------------------------------------
    def paso(self, t, barridos, odom, pose_ot, meta, sigma=None, alto=False, llegada_externa=None, inhibir=False, meta_real=None):
        """alto: ALTO enclavado (mando cero para siempre). inhibir: mando cero en ESTE tick sin enclavar (controlador desarmado:
        así la pendiente arranca de cero al armar). llegada_externa: sólo para la prueba de paridad (llegada del entorno).
        meta_real: meta final cuando `meta` es una submeta (rodeo); la «meta ocupada» (C3) se evalúa contra ella (por defecto `meta`)."""
        tp0 = time.perf_counter()
        if sigma is not None and float(sigma) != self.sigma:
            self.sigma = float(sigma)
            self.n13.sigma = self.sigma
        vm, wm = self.v_max, self.w_max
        info = dict(t=t, k=self.k, motivos=[])
        self.k += 1
        # 0. entradas no finitas (F1, revisión 2026-11-15): odometría no finita -> mando cero SIN tocar el estado; barrido con poses no
        #    finitas -> se descarta; pose de OptiTrack no finita -> como si no hubiera pose (mando cero)
        t_od, p_od, tw = odom
        if not _finitos([t, t_od] + list(p_od) + list(tw)):
            return self._cero(t, info, 'no_finito', tp0)
        if pose_ot is not None and not _finitos([pose_ot[0]] + list(pose_ot[1])):
            info['motivos'].append('no_finito')
            self.n_paradas['no_finito'] += 1
            pose_ot = None
        # 1. barridos (en el orden recibido)
        for b in barridos:
            if not (math.isfinite(b['t_s']) and np.all(np.isfinite(np.asarray(b['poses'], float)))):
                self.n_paradas['barrido_no_finito'] += 1
                continue
            self.percep.barrido(b['t_s'], b['ranges'], b['a0'], b['da'], b['poses'], b.get('fuente'))
            self.t_ult_barrido = b['t_s'] if self.t_ult_barrido is None else max(self.t_ult_barrido, b['t_s'])
        tp1 = time.perf_counter()
        # 2. odometría de ahora y percepción
        tw = (float(tw[0]), float(tw[1]))
        od = arc(tuple(p_od), tw[0], tw[1], t - t_od)
        per = self.percep.salida(t, od)
        tp2 = time.perf_counter()
        # 3. pose creída (OptiTrack) y meta relativa
        if pose_ot is not None:
            t_ot, p_ot = pose_ot
            bel = tuple(float(x) for x in p_ot)
            if self.extrapolar_pose and t > t_ot:
                bel = arc(bel, tw[0], tw[1], t - t_ot)    # latencia de OptiTrack (decenas de ms) con el twist de odometría
            t_corr = t_ot
        else:
            bel, t_corr = None, None
        dth = 0.0 if self.th_odo is None else od[2] - self.th_odo
        self.th_odo = od[2]
        if self.mapa_arbol is not None and bel is not None:
            per = self._desconocidos(per, bel, info)
        info.update(od=od, tw=tw, bel=bel, per=per)
        # 4. llegada
        if llegada_externa is not None:
            self.llego = self.llego or bool(llegada_externa)
        elif self.llegada_propia and bel is not None and not self.llego:
            dg0, _ = self.meta_rel(bel, meta)
            if dg0 <= PR.ARRIVE and abs(tw[0]) < V_QUIETO:
                self.llego = True
        # C3: meta ocupada -> LLEGO_PROXIMIDAD (sólo con la llegada propia: llegada_externa es True/False sólo en pruebas)
        if self.meta_ocupada > 0.0 and bel is not None and not self.llego and llegada_externa is not True:
            if abs(tw[0]) < V_QUIETO:
                self.t_quieto = t if self.t_quieto is None else self.t_quieto
            else:
                self.t_quieto = None
            mr = meta if meta_real is None else meta_real
            if (self.t_quieto is not None and t - self.t_quieto >= self.t_sin_avanzar
                    and math.hypot(mr[0] - bel[0], mr[1] - bel[1]) < self.d_meta_prox):
                c, s_ = math.cos(bel[2]), math.sin(bel[2])
                for p in per['pistas']:
                    if math.hypot(bel[0] + c * p['x'] - s_ * p['y'] - mr[0], bel[1] + s_ * p['x'] + c * p['y'] - mr[1]) < self.meta_ocupada:
                        self.llego = True
                        self.motivo_llegada = 'LLEGO_PROXIMIDAD'
                        self.n_mejoras['llegada_proximidad'] += 1
                        info['motivos_llegada'] = 'LLEGO_PROXIMIDAD'
                        break
        n = self.n13
        mu = a = None
        obs = None
        tp3 = tp4 = time.perf_counter()
        if self.llego or bel is None:
            ut = u_q = (0.0, 0.0)
            self.uN = (0.0, 0.0)
            dg, b = self.meta_rel(bel, meta) if bel is not None else (float('nan'), float('nan'))
            ve, we, ie = 0.0, 0.0, None
            if bel is None:
                info['motivos'].append('sin_pose')
        else:
            # 5. N13 preparado y u_N (como entorno._percibir_todo)
            dg, b = self.meta_rel(bel, meta)
            n.preparar(t, per, dg, b, tw[0], dth)
            v_, w_, infN = n.resolver(n.alfa_siguiente(0.0))
            self.uN, uN_vH = (v_, w_), infN.get('vH', (0.0, 0.0))
            tp3 = time.perf_counter()
            # 6. observación y política
            obs = self.observacion(per, dg, b, tw, t_corr, t)
            if self.pol is not None:
                sig_ef = float(np.float32(n.sigma_ef()))    # como mappo.episodio (info['sigma_ef'].astype(float32))
                mu = self.pol.paso(obs, sig_ef)
                a = np.clip(mu, -1.0, 1.0)
            tp4 = time.perf_counter()
            # 7. acción -> ũ (como entorno.step)
            aa = 0.0
            if self.modo == 'alfa':
                aa = float(np.clip(np.asarray(a).reshape(-1)[0], -1.0, 1.0))
            if aa != 0.0:
                al = n.alfa_siguiente(aa)
                v2, w2, inf2 = n.resolver(al)
                n.comprometer(al, inf2.get('vH', (0.0, 0.0)), w2)
                ut = (v2, w2)
            else:
                n.comprometer(n.alfa_siguiente(0.0), uN_vH, self.uN[1])
                ut = tuple(self.uN)
            if self.modo == 'mov':
                am = np.clip(np.asarray(a, float).reshape(-1)[:2], -1.0, 1.0)
                ut = (ut[0] + am[0] * vm, ut[1] + am[1] * wm)
            ut = (min(vm, max(0.0, ut[0])), min(wm, max(-wm, ut[1])))
            # 8. pendiente respecto del último mando enviado y Q
            v0, w0 = self.u_env
            v = v0 + min(PR.PEND_V * PR.DC, max(-PR.PEND_V * PR.DC, ut[0] - v0))
            w = w0 + min(PR.PEND_W * PR.DC, max(-PR.PEND_W * PR.DC, ut[1] - w0))
            v, w = EN.cuantizar(v, w)
            encuentro = self.d_encuentro is None or any(math.hypot(p['x'], p['y']) < self.d_encuentro for p in per['pistas'])
            info['encuentro'] = bool(encuentro)
            if (encuentro and self.t_inv_final > 0.0 and abs(w) >= PR.Q_W1 and self.w_sgn_f != 0 and math.copysign(1.0, w) != self.w_sgn_f
                    and t - self.t_w_f < self.t_inv_final):
                w = 0.0                                 # C2: sin inversión de giro antes de t_inv_final s (como el nominal)
                self.n_mejoras['inv_final'] += 1
                info['inv_final'] = True
            u_q = (v, w)
            # 9. escudo E13
            ve, we, ie = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], tw[0], (v, w), vm, self.eps_movil)
            if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
                we = math.copysign(PR.Q_W1, we)
            if self.v_min > 0.0 and 0.0 < ve < self.v_min:
                # C1: por debajo de la zona muerta del motor el robot no se mueve: se prueba v_min con el mismo escudo y las mismas entradas
                vc, wc, ic = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], tw[0], (self.v_min, we), vm, self.eps_movil)
                if not ic['intervino']:
                    ve = self.v_min
                    self.n_mejoras['v_min_sube'] += 1
                else:
                    ve = 0.0
                    self.n_mejoras['v_min_cero'] += 1
                info['v_min'] = ve
                if ve == 0.0 and 0.0 < abs(we) < PR.Q_W1:
                    we = math.copysign(PR.Q_W1, we)
            if (encuentro and self.t_inv_final > 0.0 and ve == 0.0 and abs(we) >= PR.Q_W1 and self.w_sgn_f != 0
                    and math.copysign(1.0, we) != self.w_sgn_f and t - self.t_w_f < self.t_inv_final):
                we = 0.0                                 # C2 (v = 0: quitar el giro no puede crear riesgo)
                self.n_mejoras['inv_final'] += 1
                info['inv_final'] = True
        if self.desbloqueo > 0.0 and bel is not None and not self.llego and math.isfinite(b):
            cortado = (ie is not None and ie.get('intervino') and ve == 0.0)
            if abs(tw[0]) < V_QUIETO and (cortado or self.girando or self.escape is not None):
                self.t_bloq = t if self.t_bloq is None else self.t_bloq
            elif self.escape is None:
                self.t_bloq = None
            # obstáculo más cercano a < 0.7 m (pistas y estructura), su rumbo en el marco del robot
            cand = [(math.hypot(p['x'], p['y']), math.atan2(p['y'], p['x'])) for p in per['pistas']]
            E = np.asarray(per.get('estructura', np.zeros((0, 2))), float).reshape(-1, 2)
            if len(E):
                dE = np.hypot(E[:, 0], E[:, 1]); kE = int(np.argmin(dE))
                cand.append((float(dE[kE]), math.atan2(E[kE, 1], E[kE, 0])))
            obst = min(cand) if cand else None
            obst = obst if (obst is not None and obst[0] < 0.7) else None
            if self.escape is not None:
                fase = self.escape[0]
                if fase == 'girar':
                    if obst is None or abs(obst[1]) >= math.radians(100.0) or t - self.escape[1] > 4.0:
                        self.escape = ('avanzar', t)
                    else:
                        ve, we = 0.0, 0.8 * self.escape[2]
                if self.escape is not None and self.escape[0] == 'avanzar':
                    va, wa, ia = ES.escudo(per['estructura'], per['pistas'], per['tentativas'], tw[0], (0.10, 0.0), vm, self.eps_movil)
                    if t - self.escape[1] > 2.0 or va <= 0.0:
                        self.escape, self.t_bloq = None, None
                    else:
                        ve, we = va, wa
                info['escape'] = None if self.escape is None else self.escape[0]
            elif self.girando and abs(b) < math.radians(30.0):
                self.girando = False
                self.t_bloq = None
            elif self.t_bloq is not None and t - self.t_bloq >= self.desbloqueo:
                if abs(b) > math.radians(60.0):
                    if not self.girando:
                        self.n_mejoras['desbloqueo'] += 1
                    self.girando = True
                elif obst is not None and abs(obst[1]) < math.radians(90.0):
                    # meta adelante pero bloqueado por algo adelante: girar ALEJÁNDOSE del obstáculo y luego avanzar (escudo activo)
                    self.escape = ('girar', t, -1.0 if obst[1] > 0 else 1.0)
                    self.n_mejoras['escape'] = self.n_mejoras.get('escape', 0) + 1
                    self.girando = False
                    ve, we = 0.0, 0.8 * self.escape[2]
                    info['escape'] = 'girar'
            if self.girando and self.escape is None:
                ve, we = 0.0, math.copysign(0.8, b)
                info['desbloqueo'] = True
        if self.parar_en_llegada and bel is not None and not self.llego and dg <= PR.ARRIVE:
            ve, we = 0.0, 0.0
            info['parar_en_llegada'] = True
        tp5 = time.perf_counter()
        u_esc = (ve, we)
        # 10. vigilancias (después de calcular: el estado interno avanza igual; sólo cambia lo que se manda)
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
        if not (math.isfinite(ve) and math.isfinite(we)):
            parar.append('no_finito')
        if bel is not None and self.geocerca is not None:
            xa, xb, ya, yb = self.geocerca
            if not (xa <= bel[0] <= xb and ya <= bel[1] <= yb):
                parar.append('geocerca')
        for m in parar:
            self.n_paradas[m] += 1
        if bel is None:
            self.n_paradas['sin_pose'] += 1
        if parar:
            ve, we = 0.0, 0.0
        # 11. recorte final a los límites
        ve = min(vm, max(0.0, ve))
        we = min(wm, max(-wm, we))
        self.u_env_prev = self.u_env
        self.u_env = (ve, we)
        if abs(we) >= PR.Q_W1:
            self.w_sgn_f, self.t_w_f = int(math.copysign(1.0, we)), t
        info['motivos'] += parar
        info['llegada_motivo'] = self.motivo_llegada
        info.update(u_N=tuple(self.uN), u_prop=tuple(ut), u_q=tuple(u_q), u_escudo=u_esc, u=(ve, we), escudo=ie, mu=mu, a=a,
                    alfa=n.alpha, sigma_ef=n.sigma_ef(), t_b=n.t_b, lado=n.lado_cercano, llego=self.llego, d_g=dg, beta=b, obs=obs,
                    edad_ot=None if pose_ot is None else t - pose_ot[0],
                    edad_lidar=None if self.t_ult_barrido is None else t - self.t_ult_barrido, edad_odom=t - t_od,
                    tiempos=dict(barridos=tp1 - tp0, salida=tp2 - tp1, nominal=tp3 - tp2, politica=tp4 - tp3, escudo=tp5 - tp4,
                                 total=time.perf_counter() - tp0))
        return ve, we, info


def _finitos(xs):
    try:
        return all(math.isfinite(float(x)) for x in xs)
    except (TypeError, ValueError):
        return False


def _per_vacia():
    k = PE.K_SECT
    return dict(sectores=np.full(k, PE.CFG.R_SECT), sectores_prev=np.full(k, PE.CFG.R_SECT), estructura=np.zeros((0, 2)), pistas=[],
                tentativas=[], t_barrido=None)


def pistas_mundo(per_pistas, bel):
    """pistas del marco del robot al de la arena con la pose creída (para registrar/visualizar)."""
    c, s = math.cos(bel[2]), math.sin(bel[2])
    out = []
    for p in per_pistas:
        out.append(dict(id=int(p['id']), x=bel[0] + c * p['x'] - s * p['y'], y=bel[1] + s * p['x'] + c * p['y'],
                        xr=p['x'], yr=p['y'], vx=p['vx'], vy=p['vy'], edad=p['edad'], frac=p['frac'], movil=bool(p['movil'])))
    return out
