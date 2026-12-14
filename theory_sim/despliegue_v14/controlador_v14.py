#!/usr/bin/env python3
"""Controlador V14 de UN SWAN (percepción egocéntrica + N13 + E13 + política RL), arquitectura de v12d:

  robotN (Jetson: firmware + micro-ROS + RPLIDAR, ROS 2 Humble)  <-- DDS -->  relevo.sh (contenedor Humble, relevo_control_humble.py)
        <-- TCP 127.0.0.1:P -->  controlador_v14.py (ESTE proceso, laptop, theory_sim/.venv-rl: numpy + numba)
  ot_difusor.py (NatNet de Motive, laptop)  -- UDP 127.0.0.1:Q -->  controlador_v14.py

Este proceso NO usa rclpy: el código de v13b necesita numba/numpy (Python 3.12 de .venv-rl), que no existen en el contenedor Humble
(Python 3.10). Lo que hace de «nodo ROS» es el relevo (mismos tópicos, sesión, perro guardián de 0.25 s y ALTO que en v12d).
Cada controlador usa SÓLO el LIDAR, la odometría, la pose de OptiTrack de SU cuerpo rígido, SU meta y SU σ (sin comunicación entre robots).

Por tick de 10 Hz: barridos nuevos (pose de odometría por rayo, interpolada) + última odometría + pose de OptiTrack (rumbo del cuerpo +
desfase del robot) -> nucleo_v14.ControladorV14.paso -> mando al relevo. Estados NO_LISTO -> ARMADO -> FALLO | ALTO | LLEGO (los tres
últimos enclavados: para volver a mover se reinicia el proceso). Mientras está NO_LISTO el núcleo corre igual pero con el mando
inhibido (cero), así la pendiente arranca de cero al armar.

Arma (si no es --solo-observar) cuando, durante 1 s seguidos: saludo válido, odometría <= 0.3 s, >= 5 barridos procesados y el último
<= 0.5 s, pose de OptiTrack válida <= 0.3 s, extrínseca del láser por TF estática coherente con --laser-yaw, núcleo precalentado.
ALTO: Ctrl-C / SIGTERM, Enter en la terminal (si es interactiva), crear el --archivo-alto (por defecto despliegue_v14/ALTO) o ./alto.sh.
Paquete de simulación: --paquete v13b (por defecto: el del entrenamiento, comportamiento idéntico al de antes) | v14r (márgenes a la mitad,
ver v14r/__init__.py). Con v14r se activan por defecto las mejoras de despliegue C1–C4 (--v-min, --t-inv-final, --meta-ocupada, --rodeo;
--sin-mejoras las apaga todas); con v13b están apagadas (paridad exacta con la simulación). El paquete y las mejoras quedan en el registro.
Registro JSONL (formato de v12d, legible con diag_v13/load.py): inicio, evento, odom, barrido, tick, diag_relevo, fin.
"""
import argparse
import collections
import math
import os
import signal
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))

POLITICA = {'alfa': RAIZ / 'rl' / 'results' / 'v14' / 'alfa' / 'politica_seleccionada.npz',
            'mov': RAIZ / 'rl' / 'results' / 'v14' / 'mov' / 'politica_seleccionada.npz'}
POLITICA_ALFA, POLITICA_MOV = POLITICA['alfa'], POLITICA['mov']
# sha256 esperados de las políticas seleccionadas (semilla 2, etapa B; comprobados 2026-11-15 contra el informe de verificación)
SHA_ESPERADO = {'alfa': 'e6f56ed1525daf9b3397a45d2cfcc5d9c7d31ac5bb1302e884c3383d612d017d',
                'mov': '50f9ae790c20f1058fd6cd9f132306290719a7623fa92e72d6cc97902b91f3a8'}
# ids de Motive: confirmados con par_ot_213317 (rapidez OT del cuerpo 15 ~ odometría de robot1, corr 0.98; 14 ~ robot2, 0.97). El
# docstring de Observer_GUI/optitrack/natnet_cliente.py («swan01 id 14, swan02 id 15») está equivocado. VERIFICAR el día de la prueba.
CUERPO_OT = {'robot1': '15', 'robot2': '14'}
ARENA = (-2.0, 2.0, -2.0, 2.0)          # rectángulo de la arena 4×4 de los registros (marco de OptiTrack), m
MARGEN_META = 0.30                      # la meta debe quedar a >= esto dentro del rectángulo
MARGEN_GEOCERCA = 0.30                  # pose de OptiTrack fuera del rectángulo AMPLIADO en esto -> mando cero (pausa)
ODOM_SALTO_P, ODOM_SALTO_TH = 0.10, math.radians(10.0)   # F6: margen sobre |v|·Δt y |ω|·Δt (×1.5) entre muestras de odometría
PUERTO_OT = {'robot1': 47911, 'robot2': 47912, 'robot3': 47913, 'robot4': 47914}
DESFASE_RUMBO_GRADOS = {'robot1': 121.75, 'robot2': -118.41}   # diag_v13/d012 (par_ot_213317): rumbo robot = rumbo cuerpo + desfase
LISTO_T = 1.0
N_BARRIDOS_ARMAR = 5
TICK_LENTO = 0.25
N_TICK_LENTO = 3
LASER_TOL = math.radians(5.0)
ODOM_V_MAX, ODOM_W_MAX = 0.6, 3.0
LAT_MAX = {'odom': 0.40, 'scan': 0.60}


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='Controlador V14 de un SWAN (habla con relevo.sh por TCP y con ot_difusor.py por UDP).')
    ap.add_argument('--robot', required=True, help='robot1 | robot2 | ... (debe coincidir con el relevo)')
    ap.add_argument('--puerto', type=int, required=True, help='puerto TCP del relevo de este robot (ALTO = puerto + 1000)')
    ap.add_argument('--modo', choices=('nominal', 'alfa', 'mov'), default='nominal')
    ap.add_argument('--sigma', type=float, default=0.5, help='prioridad propia σ ∈ [0, 1] (0.5 = simétrica)')
    ap.add_argument('--v_max', '--vmax', dest='v_max', type=float, default=0.20,
                    help='m/s, igual al --vmax del relevo; entrenado con 0.20 y 0.30 (y 0.13)')
    ap.add_argument('--wmax', type=float, default=1.2, help='rad/s; debe ser 1.2 (el de entrenamiento) e igual al del relevo')
    ap.add_argument('--meta', required=True, help='x,y de la meta en el marco de OptiTrack (m)')
    ap.add_argument('--politica', default=None, help='.npz exportado (modo alfa: por defecto rl/results/v14/alfa/politica_seleccionada.npz)')
    ap.add_argument('--fuente-pose', choices=('optitrack','arena','mapa'), default='optitrack')
    ap.add_argument('--mapa', default=str(AQUI.parent / 'arena_loc' / 'mapa_arena_20261119.npz'),
                    help='[mapa] puntos fijos de la arena en el marco de OptiTrack (arena_loc/mapa_icp.py)')
    ap.add_argument('--pose-inicial', help='[mapa] x,y,rumbo_grados al inicio (de OptiTrack, sólo para ubicarse)')
    ap.add_argument('--sin-bloqueos', action='store_true',
                    help='[2026-11-19, pedido del usuario] sin FALLO por ticks lentos ni por saltos de odometría; datos viejos tolerados '
                         'hasta 2 s (en vez de 0.3–0.5 s). Siguen: escudo E13 (parte del modelo), ALTO manual y llegada')
    ap.add_argument('--t-inv-nominal', type=float, default=None,
                    help='s; bloqueo de inversiones de giro DENTRO del nominal (perfil v14 = 3 s). 0 = sin bloqueo')
    ap.add_argument('--r-robot', type=float, default=None, help='[v14s] radio de protección de cada robot frente a otros robots (m)')
    ap.add_argument('--rodeo-estatico', action='store_true',
                    help='C4 sólo sin robots en movimiento a < 1.5 m (atascos contra cosas quietas, no al ceder el paso)')
    ap.add_argument('--desconocidos', action='store_true',
                    help='[mapa] retornos fuera del mapa de la arena (y lejos de pistas) se tratan como robots quietos (cuerpo completo)')
    ap.add_argument('--desbloqueo', type=float, default=0.0,
                    help='C5: s quieto con el escudo cortando y la meta a > 60° -> giro en el sitio hacia la meta (0 = apagado)')
    ap.add_argument('--parar-en-llegada', action='store_true',
                    help='mando cero al entrar a ARRIVE (0.15 m) de la meta en vez de buscar 5 cm (evita girar en el sitio junto a la meta)')
    ap.add_argument('--d-encuentro', type=float, default=None,
                    help='m; C2 (bloqueo de inversiones en la salida) sólo con una pista a menos de esta distancia')
    ap.add_argument('--archivo-rescate', default=None,
                    help='[mapa] archivo "x y rumbo_rad" que escribe la laptop; se lee SÓLO si el robot lleva > 1 s sin localizarse')
    ap.add_argument('--inicio-arena', help='x,y de la marca física asignada al inicio (m)')
    ap.add_argument('--dimensiones-arena', default='3.94,3.94', help='ancho,alto entre paredes (m)')
    ap.add_argument('--cuerpo-ot', default=None, help='id o nombre del cuerpo rígido de Motive (por defecto robot1=15, robot2=14)')
    ap.add_argument('--ot-qref', default=None, help='qx,qy,qz,qw del cuerpo con el robot plano mirando a +X (ot_qref.py); corrige un cuerpo de Motive girado')
    ap.add_argument('--desfase-rumbo', type=float, default=None, help='grados: rumbo robot = rumbo cuerpo + esto (calibrar_rumbo)')
    ap.add_argument('--puerto-ot', type=int, default=None, help='puerto UDP local de ot_difusor.py para este robot')
    ap.add_argument('--desfase-reloj', type=float, default=0.0, help='reloj del robot − reloj de la laptop (s), medido el día')
    ap.add_argument('--marco-odom', default='odom')
    ap.add_argument('--marco-base', default='base_link')
    ap.add_argument('--laser-yaw', type=float, default=180.0, help='yaw esperado de la TF base_link->láser (grados)')
    ap.add_argument('--solo-observar', action='store_true', help='calcula y registra; nunca arma (el relevo publica ceros)')
    ap.add_argument('--duracion', type=float, default=180.0)
    ap.add_argument('--paquete', choices=('v13b', 'v14r', 'v14s'), default=None,
                    help='paquete de simulación del núcleo (por defecto: variable V14_PAQUETE o v13b). v14r: márgenes a la mitad + mejoras C1–C4 activas')
    ap.add_argument('--rodeo', action=argparse.BooleanOptionalAction, default=None,
                    help='C4: submeta lateral al no progresar hacia la meta (>= 5 cm en 4 s); 3 intentos como máximo. Por defecto: sí con v14r')
    ap.add_argument('--v-min', type=float, default=None,
                    help='C1: m/s; tras el escudo, si 0 < v < v_min se prueba (v_min, ω) con el escudo; 0 = apagado. Por defecto 0.05 con v14r')
    ap.add_argument('--t-inv-final', type=float, default=None,
                    help='C2: s; sin inversión de giro antes de este tiempo en la salida de TODOS los modos; 0 = apagado. Por defecto 3.0 con v14r')
    ap.add_argument('--meta-ocupada', type=float, default=None,
                    help='C3: m; pista confirmada a menos de esto de la meta + robot a < 0.7 m y quieto 2 s -> LLEGO_PROXIMIDAD; 0 = apagado. Por defecto 0.5 con v14r')
    ap.add_argument('--sin-mejoras', action='store_true', help='apaga C1–C4 aunque el paquete sea v14r (paridad con la simulación)')
    ap.add_argument('--hasta-llegar', action='store_true',
                    help='sin corte por duración; termina al llegar o ante ALTO/FALLO; conserva todas las vigilancias')
    ap.add_argument('--registro', default=None)
    ap.add_argument('--no-registrar-barridos', dest='registrar_barridos', action='store_false')
    ap.add_argument('--archivo-alto', default=str(AQUI / 'ALTO'), help='si este archivo aparece: ALTO enclavado')
    ap.add_argument('--seguir-al-llegar', action='store_true', help='no terminar 2 s después de llegar')
    ap.add_argument('--arena', default=','.join('%g' % x for x in ARENA),
                    help='xmin,xmax,ymin,ymax del rectángulo de la arena en OptiTrack (meta a >= %.2f m dentro; geocerca %.2f m fuera)'
                         % (MARGEN_META, MARGEN_GEOCERCA))
    ap.add_argument('--rayos-invertidos', action='store_true',
                    help='el driver entrega los rayos en orden temporal inverso (decidir con orden_rayos.py sobre un giro de PF-1)')
    ap.add_argument('--SOLO-PRUEBAS-sin-comprobar-sha', dest='sin_sha', action='store_true',
                    help='NO comprobar el sha256 de la política ni la huella de v13b (sólo pruebas; nunca en la arena)')
    a = ap.parse_args(argv)
    paq = os.environ.get('V14_PAQUETE', 'v13b').strip() or 'v13b'
    if a.paquete is not None and 'despliegue_v14.nucleo_v14' in sys.modules and sys.modules['despliegue_v14.nucleo_v14'].PAQUETE != a.paquete:
        ap.error('el núcleo ya se importó con el paquete %s' % sys.modules['despliegue_v14.nucleo_v14'].PAQUETE)
    if a.paquete is not None and 'V14_PAQUETE' in os.environ and paq != a.paquete:
        ap.error('--paquete %s contradice V14_PAQUETE=%s' % (a.paquete, paq))
    a.paquete = a.paquete or paq
    if a.paquete not in ('v13b', 'v14r', 'v14s'):
        ap.error('V14_PAQUETE=%r no es v13b ni v14r' % a.paquete)
    os.environ['V14_PAQUETE'] = a.paquete                      # ANTES de importar el núcleo
    if a.r_robot is not None:
        if a.paquete != 'v14s' or not (math.isfinite(a.r_robot) and 0.05 <= a.r_robot <= 0.30):
            ap.error('--r-robot sólo con --paquete v14s y en [0.05, 0.30] m')
        os.environ['V14S_R_ROBOT'] = '%g' % a.r_robot
    if a.t_inv_nominal is not None:
        if not (math.isfinite(a.t_inv_nominal) and 0.0 <= a.t_inv_nominal <= 10.0):
            ap.error('--t-inv-nominal en [0, 10] s')
        os.environ['V14_T_INV_NOMINAL'] = '%g' % a.t_inv_nominal
    v14r = a.paquete in ('v14r', 'v14s') and not a.sin_mejoras
    if a.rodeo is None:
        a.rodeo = v14r and a.fuente_pose != 'arena'
    if a.v_min is None:
        a.v_min = 0.05 if v14r else 0.0
    if a.t_inv_final is None:
        a.t_inv_final = 3.0 if v14r else 0.0
    if a.meta_ocupada is None:
        a.meta_ocupada = 0.5 if v14r else 0.0
    if a.sin_mejoras and a.rodeo:
        ap.error('--sin-mejoras es incompatible con --rodeo')
    if not (0.0 <= a.v_min <= 0.15 and 0.0 <= a.t_inv_final <= 30.0 and 0.0 <= a.meta_ocupada <= 2.0):
        ap.error('--v-min en [0, 0.15], --t-inv-final en [0, 30], --meta-ocupada en [0, 2]')
    if a.hasta_llegar and a.seguir_al_llegar:
        ap.error('--hasta-llegar es incompatible con --seguir-al-llegar')
    try:
        arena = tuple(float(x) for x in a.arena.split(','))
    except ValueError:
        arena = ()
    if len(arena) != 4 or not all(math.isfinite(x) for x in arena) or arena[0] >= arena[1] or arena[2] >= arena[3]:
        ap.error('--arena debe ser xmin,xmax,ymin,ymax finitos y ordenados')
    a.arena = arena
    try:
        mx, my = (float(x) for x in a.meta.split(','))
    except ValueError:
        ap.error('--meta debe ser x,y')
    if not (math.isfinite(mx) and math.isfinite(my)):
        ap.error('--meta no finita')
    a.meta = (mx, my)
    if not (arena[0] + MARGEN_META <= mx <= arena[1] - MARGEN_META and arena[2] + MARGEN_META <= my <= arena[3] - MARGEN_META):
        ap.error('--meta (%.2f, %.2f) fuera de la arena %s menos %.2f m' % (mx, my, arena, MARGEN_META))
    a.geocerca = (arena[0] - MARGEN_GEOCERCA, arena[1] + MARGEN_GEOCERCA, arena[2] - MARGEN_GEOCERCA, arena[3] + MARGEN_GEOCERCA)
    if not (0.0 < a.v_max <= 0.30):
        ap.error('--v_max fuera de (0, 0.30]')
    if abs(a.wmax - 1.2) > 1e-9:
        ap.error('--wmax debe ser 1.2 (la política y N13 se entrenaron con W_MAX = 1.2)')
    if not (0.0 <= a.sigma <= 1.0):
        ap.error('--sigma fuera de [0, 1]')
    if a.modo in POLITICA and a.politica is None:
        a.politica = str(POLITICA[a.modo])
    if a.modo == 'nominal' and a.politica is not None:
        ap.error('--modo nominal no usa --politica')
    if a.fuente_pose == 'arena':
        if a.rodeo:
            ap.error('el experimento arena usa únicamente la meta final')
        try:
            inicio = tuple(float(v) for v in (a.inicio_arena or '').split(','))
            dims = tuple(float(v) for v in a.dimensiones_arena.split(','))
        except ValueError:
            ap.error('arena requiere --inicio-arena=x,y y dimensiones válidas')
        if (len(inicio) != 2 or len(dims) != 2 or not all(math.isfinite(v) for v in inicio+dims)
                or any(d <= .6 or max(abs(i),abs(m)) > d/2-.30 for i,m,d in zip(inicio,a.meta,dims))):
            ap.error('inicio, dimensiones o meta de arena inválidos')
        a.inicio_arena, a.dimensiones_arena = inicio, dims
        a.geocerca = (-dims[0]/2-.30, dims[0]/2+.30, -dims[1]/2-.30, dims[1]/2+.30)
        if not math.isfinite(a.desfase_reloj) or abs(a.desfase_reloj)>1:
            ap.error('desfase de reloj inválido')
        return a
    if a.fuente_pose == 'mapa':                       # [2026-11-19] localización a bordo por mapa + ICP (marco de OptiTrack)
        try:
            pi = tuple(float(v) for v in (a.pose_inicial or '').split(','))
        except ValueError:
            pi = ()
        if len(pi) != 3 or not all(math.isfinite(v) for v in pi) or not (arena[0] < pi[0] < arena[1] and arena[2] < pi[1] < arena[3]):
            ap.error('mapa requiere --pose-inicial=x,y,rumbo_grados dentro de la arena')
        a.pose_inicial = (pi[0], pi[1], math.radians(pi[2]))
        if not os.path.exists(a.mapa):
            ap.error('no existe el mapa %s' % a.mapa)
        if not math.isfinite(a.desfase_reloj) or abs(a.desfase_reloj) > 1:
            ap.error('desfase de reloj inválido')
        return a
    a.cuerpo_ot = a.cuerpo_ot or CUERPO_OT.get(a.robot)
    if a.cuerpo_ot is None:
        ap.error('--cuerpo-ot es obligatorio para %s' % a.robot)
    if a.desfase_rumbo is None:
        if a.robot not in DESFASE_RUMBO_GRADOS:
            ap.error('--desfase-rumbo es obligatorio para %s (calíbralo con analizar_frenado.py)' % a.robot)
        a.desfase_rumbo = DESFASE_RUMBO_GRADOS[a.robot]
    try:
        from despliegue_v14 import enlace as _EL   # ligero (sin numba)
        a.ot_qref = _EL.leer_qref(a.ot_qref)
    except ValueError as e:
        ap.error(str(e))
    if not (math.isfinite(a.desfase_rumbo) and -180.0 <= a.desfase_rumbo <= 180.0):
        ap.error('--desfase-rumbo debe ser finito y estar en [-180, 180] grados')
    a.puerto_ot = a.puerto_ot or PUERTO_OT.get(a.robot)
    if a.puerto_ot is None:
        ap.error('--puerto-ot es obligatorio para %s' % a.robot)
    if not math.isfinite(a.desfase_reloj) or abs(a.desfase_reloj) > 1.0:
        ap.error('--desfase-reloj fuera de [-1, 1] s')
    return a


class Controlador:
    def __init__(self, a, NV, EL, M, P):
        self.a, self.NV, self.EL, self.M, self.P = a, NV, EL, M, P
        self.out = lambda s: print('[%s] %s' % (a.robot, s), flush=True)
        self.log = EL.Registro(a.registro)
        self.lock = threading.RLock()
        self.estado, self.motivo = 'NO_LISTO', 'arranque'
        self.rel = EL.ClienteRelevo(a.robot, a.puerto, a.v_max, a.wmax, a.desfase_reloj, self.log, self.out)
        self.rel.on_odom, self.rel.on_scan, self.rel.on_tfs, self.rel.on_fallo = self._odom, self._scan, self._tfs, self._fallo_relevo
        self.hist = NV.HistorialOdom(400)
        self.odom_last = None                 # (t_adq, pose, (v, w), rel)
        self.pend = collections.deque()
        self.statics = M.StaticTree()
        self.scan_frame = None
        self.scan_last_sec = None
        self.scan_rel = None
        self.n_barridos = 0
        self.n_malos = collections.Counter()
        self.delta = math.radians(a.desfase_rumbo or 0.)
        tol = dict(t_ot_max=2.0, t_lidar_max=2.0, t_odom_max=2.0) if a.sin_bloqueos else {}
        self.ctl = NV.ControladorV14(a.modo, a.v_max, a.sigma, a.politica, T_BL=NV.T_BL_SWAN, geocerca=a.geocerca, v_min=a.v_min,
                                     t_inv_final=a.t_inv_final, meta_ocupada=a.meta_ocupada, d_encuentro=a.d_encuentro,
                                     parar_en_llegada=a.parar_en_llegada, desbloqueo=a.desbloqueo, **tol)
        self.rodeo = None
        self.info_ult = None
        if a.rodeo:
            from despliegue_v14.rodeo import Rodeo
            x0, x1, y0, y1 = a.arena
            self.rodeo = Rodeo(a.meta, limites=(x0 + MARGEN_META, x1 - MARGEN_META, y0 + MARGEN_META, y1 - MARGEN_META))
            self.crudo_ult = None
        self.fuente_arena = None
        self.ot = None
        if a.fuente_pose == 'arena':
            from arena_loc.fuente_v14 import FuenteArena
            self.fuente_arena = FuenteArena(a.inicio_arena, a.dimensiones_arena, a.rayos_invertidos)
        elif a.fuente_pose == 'mapa':
            from arena_loc.mapa_icp import FuenteMapa
            self.fuente_arena = FuenteMapa(a.mapa, a.pose_inicial, a.rayos_invertidos, a.archivo_rescate)
            if a.sin_bloqueos:
                self.fuente_arena.edad_max = 2.0
            if a.desconocidos:
                self.ctl.mapa_arbol = self.fuente_arena.arbol      # objetos fuera del mapa -> pistas quietas (cuerpo de robot)
        else:
            self.ot = EL.ReceptorOT(a.puerto_ot, a.cuerpo_ot, q_ref=a.ot_qref)
        self.alto_ev = threading.Event()
        self.alto_motivo = None
        self.listo_desde = None
        self.seq = 0
        self.n_lento = 0
        self.submeta = None
        self.t_llego = None
        self.laser = None
        self.run_id = uuid.uuid4().hex
        self.huella = NV.huella_v13b()
        paquete = sorted(AQUI.glob('*.py'))
        self.log.write('inicio', run=self.run_id, utc=datetime.now(timezone.utc).isoformat(), mono=time.monotonic(), version=P.VERSION,
                       args=vars(a), hashes={p.name: EL.sha256(p) for p in paquete}, huella_v13b=self.huella, paquete=NV.PAQUETE,
                       mejoras=dict(v_min=a.v_min, t_inv_final=a.t_inv_final, meta_ocupada=a.meta_ocupada, rodeo=bool(a.rodeo)),
                       politica_sha=None if self.ctl.pol is None else self.ctl.pol.sha,
                       politica_meta=None if self.ctl.pol is None else self.ctl.pol.meta)
        self.log.write('evento', t=round(time.monotonic(), 4), que='escena', version='v14-' + a.fuente_pose, T_mapa_arena=[0.0, 0.0, 0.0],
                       paredes=[], meta=list(a.meta))
        if a.sin_sha:
            self.log.write('evento', t=round(time.monotonic(), 4), que='SIN_COMPROBAR_SHA',
                           motivo='--SOLO-PRUEBAS-sin-comprobar-sha: política y v13b NO verificados')

    # ------------------------------------------------------------------ fallos y ALTO
    def _fallo_relevo(self, motivo):
        self.enclavar('FALLO', motivo)

    def enclavar(self, estado, motivo):
        with self.lock:
            if self.estado in ('FALLO', 'ALTO', 'LLEGO'):
                return False
            self.estado, self.motivo = estado, str(motivo)[:300]
        self.out('%s: %s' % (estado, motivo))
        self.log.write('evento', t=round(time.monotonic(), 4), que=estado, motivo=str(motivo)[:300])
        if self.rel.ses is not None and estado != 'LLEGO':
            self.rel.enviar({'t': 'stop', 'ses': self.rel.ses, 'motivo': str(motivo)[:120]})
        return True

    def pedir_alto(self, motivo):
        self.alto_motivo = self.alto_motivo or motivo
        self.alto_ev.set()

    # ------------------------------------------------------------------ telemetría del relevo (hilo lector)
    def _odom(self, m, t_rx):
        M, P = self.M, self.P
        try:
            frame, child = M.strip(m.get('frame')), M.strip(m.get('child'))
            if frame != self.a.marco_odom or child != self.a.marco_base:
                raise ValueError('odometría %s→%s ≠ %s→%s' % (frame, child, self.a.marco_odom, self.a.marco_base))
            pose = M.planar(m.get('p'), m.get('q'))
            v, w = P.num(m, 'v'), P.num(m, 'w')
            t_acq, lat, sec = self.rel.reloj(m)
            rel = P.num(m, 'rel')
        except (ValueError, P.ProtocolError) as ex:
            self.n_malos['odom: %s' % str(ex)[:60]] += 1
            return
        if lat < -self.EL.LAT_NEG_TOL:
            self.enclavar('FALLO', 'reloj: odometría con latencia %.3f s (revisa --desfase-reloj)' % lat)
            return
        if abs(v) > ODOM_V_MAX or abs(w) > ODOM_W_MAX or lat > LAT_MAX['odom']:
            self.n_malos['odom fuera de rango'] += 1
            return
        with self.lock:
            prev = self.odom_last
            if prev is not None and t_acq > prev[0]:
                # F6 (revisión 2026-11-15): salto o reinicio de la odometría (agente micro-ROS / firmware) -> FALLO enclavado: la
                # memoria de estructura y las pistas viven en el marco de odometría y quedarían desplazadas
                dt = t_acq - prev[0]
                dp = math.hypot(pose[0] - prev[1][0], pose[1] - prev[1][1])
                dth = abs(M.wrap(pose[2] - prev[1][2]))
                lim_p = 1.5 * max(abs(v), abs(prev[2][0])) * dt + ODOM_SALTO_P
                lim_th = 1.5 * max(abs(w), abs(prev[2][1])) * dt + ODOM_SALTO_TH
                if dp > lim_p or dth > lim_th:
                    salto = 'salto de odometría: %.3f m (máx %.3f), %.1f° (máx %.1f°) en %.3f s' % (
                        dp, lim_p, math.degrees(dth), math.degrees(lim_th), dt)
                    self.n_malos['salto de odometría'] += 1
                else:
                    salto = None
            else:
                salto = None
            if salto is None or self.a.sin_bloqueos:
                if not self.hist.agregar(t_acq, pose, v, w):
                    self.n_malos['odom repetida o hacia atrás'] += 1
                    return
                self.odom_last = (t_acq, pose, (v, w), rel)
        if salto is not None and not self.a.sin_bloqueos:
            self.enclavar('FALLO', salto)
            return
        self.log.write('odom', t=round(t_rx, 4), sec=sec, t_adq=round(t_acq, 4), lat=round(lat, 4), rel=round(rel, 4),
                       p=[round(x, 5) for x in pose], v=round(v, 4), w=round(w, 4))

    def _scan(self, m, t_rx):
        try:
            d = self.EL.decodificar_scan(m, self.scan_frame)
            t_acq, lat, sec = self.rel.reloj(m)
            rel = self.P.num(m, 'rel')
        except (ValueError, self.P.ProtocolError) as ex:
            self.n_malos['scan: %s' % str(ex)[:60]] += 1
            if 'frame del barrido cambió' in str(ex):
                self.enclavar('FALLO', str(ex))
            return
        if lat < -self.EL.LAT_NEG_TOL:
            self.enclavar('FALLO', 'reloj: barrido con latencia %.3f s (revisa --desfase-reloj)' % lat)
            return
        with self.lock:
            self.scan_frame = d['frame']
            if self.scan_last_sec is not None and sec <= self.scan_last_sec:
                self.n_malos['scan repetido o hacia atrás'] += 1
                return
            self.scan_last_sec = sec
            if lat > LAT_MAX['scan']:
                self.n_malos['scan latencia > %.2f' % LAT_MAX['scan']] += 1
                return
            d.update(t_acq=t_acq, lat=lat, sec=sec, rel=rel, t_rx=t_rx, cuentas={k: m.get(k, 0) for k in ('nnan', 'npinf', 'nninf')})
            if len(self.pend) >= 4:
                self.pend.popleft()
                self.n_malos['scan descartado (cola)'] += 1
            self.pend.append(d)

    def _tfs(self, m, t_rx):
        M = self.M
        try:
            T = M.planar(m.get('p'), m.get('q'))
            with self.lock:
                self.statics.add(m.get('parent'), m.get('child'), T)
        except ValueError as ex:
            self.n_malos['tf_static: %s' % str(ex)[:60]] += 1

    def _laser(self):
        """(T_base←láser, motivo)."""
        if self.scan_frame is None:
            return None, 'sin barridos'
        r = self.statics.chain(self.scan_frame, self.a.marco_base)
        if r is None:
            return None, 'sin TF estática %s→%s' % (self.scan_frame, self.a.marco_base)
        T, used = r
        if any(u in self.statics.changed for u in used):
            return None, 'la TF del láser cambió durante la sesión'
        if abs(self.M.wrap(T[2] - math.radians(self.a.laser_yaw))) > LASER_TOL or math.hypot(T[0], T[1]) > 0.10:
            return None, 'TF del láser (%.3f, %.3f, %.1f°) ≠ esperada (0, 0, %.1f°)' % (T[0], T[1], math.degrees(T[2]), self.a.laser_yaw)
        if self.laser is None or self.laser != T:
            self.laser = T
            self.out('láser %s→%s por TF: x=%.3f y=%.3f yaw=%.1f°' % (self.scan_frame, self.a.marco_base, T[0], T[1], math.degrees(T[2])))
            self.log.write('evento', t=round(time.monotonic(), 4), que='laser', T=T, aristas=used, frame=self.scan_frame)
            self.ctl.percep.T_BL = tuple(float(x) for x in T)
        return T, 'ok'

    # ------------------------------------------------------------------ tick
    def tick(self):
        NV, a = self.NV, self.a
        t0 = time.monotonic()
        if os.path.exists(a.archivo_alto):
            self.pedir_alto('archivo de alto %s' % a.archivo_alto)
        if self.alto_ev.is_set():
            self.enclavar('ALTO', self.alto_motivo or 'alto')
        T_bl, laser_motivo = self._laser()
        bar, crudos = [], []
        with self.lock:
            odom = self.odom_last
            while self.pend and odom is not None and T_bl is not None:
                d = self.pend.popleft()
                n = len(d['ranges'])
                poses = NV.poses_rayos(self.hist, d['t_acq'], n, d['ti'], self.a.rayos_invertidos)
                bar.append(dict(t_s=d['t_acq'], ranges=d['ranges'], a0=d['a0'], da=d['da'], poses=poses))
                crudos.append((d, poses))
                self.scan_rel = d['rel']
                self.n_barridos += 1
        if self.fuente_arena is not None:
            for d, poses in crudos:
                self.fuente_arena.barrido(d, poses, T_bl)
        ot = self.ot.ultimo() if self.ot is not None else None
        pose_ot = None if ot is None else (ot[0], (ot[1], ot[2], NV.wrap(ot[3] + self.delta)))
        if self.fuente_arena is not None and odom is not None:
            pose_ot = self.fuente_arena.pose(t0, odom)
        estado = self.estado
        motivos_armar = []
        if odom is None:
            v = w = 0.0
            info = None
            motivos_armar.append('sin odometría')
        else:
            inhibir = estado != 'ARMADO'
            # [2026-11-20] --rodeo-estatico: el rodeo sólo actúa si NO hay un robot en movimiento a < 1.5 m (ceder el paso no es un atasco)
            cede = (a.rodeo_estatico and self.info_ult is not None and
                    any(p.get('movil') and math.hypot(p['x'], p['y']) < 1.5 for p in self.info_ult['per']['pistas']))
            if (self.rodeo is not None and not cede and T_bl is not None and not inhibir and pose_ot and t0 - pose_ot[0] <= .30
                    and t0 - odom[0] <= .30):
                if crudos:
                    self.crudo_ult = crudos[-1][0]
                scan = self.crudo_ult if (self.crudo_ult is not None and t0 - self.crudo_ult['t_acq'] <= .5) else None
                sub, ev = self.rodeo.paso(t0, pose_ot[1], scan, T_bl)
                if ev is not None:
                    self.log.write('evento', t=t0, que='rodeo_' + ev, meta=a.meta, **self.rodeo.estado())
                    self.out('rodeo: %s %s (intentos %d/%d)' % (ev, '' if sub is None else tuple(round(x, 2) for x in sub),
                                                               self.rodeo.intentos, self.rodeo.max_intentos))
                self.submeta = sub
            v, w, info = self.ctl.paso(t0, bar, odom[:3], pose_ot, self.submeta or a.meta,
                                       llegada_externa=False if self.submeta else None,
                                       alto=estado in ('ALTO', 'FALLO'), inhibir=inhibir, meta_real=a.meta)
            self.info_ult = info
            if self.submeta:
                info['d_g'] = math.dist(pose_ot[1][:2], a.meta) if pose_ot else math.inf
        # compuerta de armado
        if self.rel.hola is None:
            motivos_armar.append('sin saludo del relevo')
        if T_bl is None:
            motivos_armar.append('láser: ' + laser_motivo)
        if odom is not None and t0 - odom[0] > self.ctl.t_odom_max:
            motivos_armar.append('odometría de hace %.2f s' % (t0 - odom[0]))
        if self.n_barridos < N_BARRIDOS_ARMAR:
            motivos_armar.append('barridos %d/%d' % (self.n_barridos, N_BARRIDOS_ARMAR))
        if info is not None:
            motivos_armar += [m for m in info['motivos'] if m not in ('inhibido',)]
        if pose_ot is None and self.ot is None:
            motivos_armar.append('sin pose confiable de arena')
        elif pose_ot is None:
            motivos_armar.append('sin OptiTrack del cuerpo %s (vistos: %s)' % (a.cuerpo_ot, sorted(self.ot.cuerpos_vistos)[:6]))
        if a.solo_observar:
            motivos_armar.append('--solo-observar')
        if info is not None and info['llego']:
            motivos_armar.append('ya en la meta')
        if estado == 'NO_LISTO':
            if motivos_armar:
                self.listo_desde = None
            else:
                self.listo_desde = self.listo_desde or t0
                if t0 - self.listo_desde >= LISTO_T:
                    if self.rel.armar():
                        with self.lock:
                            if self.estado == 'NO_LISTO':
                                self.estado, self.motivo = 'ARMADO', 'armado'
                                if self.ctl.pol is not None:
                                    self.ctl.pol.reiniciar()     # GRU desde cero al armar (como al inicio de un episodio)
                        self.out('ARMADO')
                        self.log.write('evento', t=round(time.monotonic(), 4), que='ARMADO')
                    else:
                        self.enclavar('FALLO', 'el relevo no confirmó el armado')
        enviado = None
        if self.estado == 'ARMADO' and info is not None:
            if info['llego']:
                self.rel.mando(self.seq + 1, t0, min(odom[3], self.scan_rel or odom[3]), 0.0, 0.0)
                prox = info.get('llegada_motivo') == 'LLEGO_PROXIMIDAD'
                self.enclavar('LLEGO', '%smeta a %.3f m' % ('LLEGO_PROXIMIDAD: meta ocupada, ' if prox else '',
                                                           info['d_g'] if math.isfinite(info['d_g']) else -1))
                if prox:
                    self.log.write('evento', t=round(time.monotonic(), 4), que='LLEGO_PROXIMIDAD', d_meta=info['d_g'])
                self.t_llego = t0
            else:
                self.seq += 1
                obs = min(odom[3], self.scan_rel) if self.scan_rel is not None else odom[3]
                if self.rel.mando(self.seq, t0, obs, v, w):
                    enviado = (v, w)
                else:
                    self.enclavar('FALLO', 'el envío del mando al relevo falló')
        dt = time.monotonic() - t0
        if self.estado == 'ARMADO':
            self.n_lento = self.n_lento + 1 if dt > TICK_LENTO else 0
            if self.n_lento >= N_TICK_LENTO and not self.a.sin_bloqueos:
                self.enclavar('FALLO', '%d ticks seguidos de más de %.2f s' % (self.n_lento, TICK_LENTO))
        self._registrar(t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar)
        return info, motivos_armar

    def _registrar(self, t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar):
        r4 = lambda x: None if x is None else [round(float(v), 4) for v in x]   # noqa: E731
        if self.a.registrar_barridos:
            for d, poses in crudos:
                self.log.write('barrido', t=round(t0, 4), sec=d['sec'], t_adq=round(d['t_acq'], 4), lat=round(d['lat'], 4),
                               rel=round(d['rel'], 4), st=d['st'], ti=d['ti'], cuentas=d['cuentas'], a0=d['a0'], da=d['da'],
                               ranges=[None if not math.isfinite(x) else x for x in d['ranges']],
                               T_odom_base=r4(poses[0]), T_odom_base_fin=r4(poses[-1]))
        rec = dict(t=round(t0, 4), estado=self.estado, motivo=self.motivo, compuerta=motivos_armar if self.estado != 'ARMADO' else
                   ([] if info is None else info['motivos']), dt_tick=round(dt, 5), enviado=r4(enviado),
                   publicado=self.rel.relevo.get('pub'), relevo=self.rel.relevo.get('estado'), seq=self.seq,
                   ot=None if ot is None else dict(t=round(ot[0], 4), x=round(ot[1], 4), y=round(ot[2], 4), rumbo_cuerpo=round(ot[3], 5),
                                                    error=ot[5], cuadro=ot[6]),
                   odom=None if odom is None else dict(t=round(odom[0], 4), p=r4(odom[1]), vw=r4(odom[2])))
        rec['fuente_pose'] = self.a.fuente_pose
        if self.fuente_arena is not None:
            rec['edad_pared'] = (round(t0-self.fuente_arena.ultima_correccion, 4)
                                  if math.isfinite(self.fuente_arena.ultima_correccion) else None)
            if self.a.fuente_pose == 'mapa' and self.fuente_arena.ultimo is not None:
                u = self.fuente_arena.ultimo
                rec['icp'] = dict(ok=u.get('ok'), fuente=u.get('fuente'), rms=None if u.get('rms') is None else round(float(u['rms']), 4),
                                  n=u.get('n'), motivo=u.get('motivo'))
                rec['loc_stats'] = dict(self.fuente_arena.stats)
        if info is not None:
            per = info['per']
            bel = info['bel']
            e = info['escudo']
            rec.update(pose=r4(bel), vw=r4(info['tw']), cmd=r4(info['u_escudo']), u=r4(info['u']), u_N=r4(info['u_N']),
                       u_prop=r4(info['u_prop']), u_q=r4(info['u_q']),
                       cat='PARADA' if info['motivos'] else ('ESCUDO' if (e and e['intervino']) else 'NORMAL'),
                       acc=None if e is None else e['idx'], escudo=None if e is None else dict(idx=e['idx'], margen=round(e['margen'], 4)),
                       llegada='LLEGO' if info['llego'] else 'NAVEGAR', d_meta=None if not math.isfinite(info['d_g']) else round(info['d_g'], 4),
                       beta=None if not math.isfinite(info['beta']) else round(info['beta'], 4),
                       alfa=round(info['alfa'], 5), a=r4(info['a']), mu=r4(info['mu']), sigma_ef=round(info['sigma_ef'], 5),
                       t_b=round(info['t_b'], 3), lado=info['lado'], od=r4(info['od']),
                       pose_err=dict(h=round(info['edad_odom'], 4), e=0.0), obs_edad=None if info['edad_lidar'] is None else
                       round(info['edad_lidar'], 4), edad_ot=None if info['edad_ot'] is None else round(info['edad_ot'], 4),
                       pistas=[dict(id=p['id'], p=[round(p['x'], 3), round(p['y'], 3)], v=[round(p['vx'], 3), round(p['vy'], 3)],
                                    edad=round(p['edad'], 2), frac=round(p['frac'], 2), movil=p['movil'],
                                    d=round(math.hypot(p['xr'], p['yr']), 3), rumbo=round(math.degrees(math.atan2(p['yr'], p['xr'])), 1))
                               for p in (self.NV.pistas_mundo(per['pistas'], bel) if bel is not None else [])],
                       pistas_robot=[[round(p['x'], 3), round(p['y'], 3), round(p['vx'], 3), round(p['vy'], 3), int(p['movil'])]
                                     for p in per['pistas']],
                       tentativas=[[round(p['x'], 3), round(p['y'], 3)] for p in per['tentativas']],
                       tiempos={k: round(v * 1e3, 3) for k, v in info['tiempos'].items()},
                       obs=None if info['obs'] is None else [round(float(x), 5) for x in info['obs']])
        if self.fuente_arena is not None:
            rec['edad_pose'] = rec.pop('edad_ot', None)
        self.log.write('tick', **rec)

    def estado_linea(self, info, motivos):
        a = self.a
        txt = '%s' % self.estado
        if info is None:
            return txt + ' | ' + '; '.join(motivos)
        txt += ' edades[odom %.2f lidar %s ot %s]' % (info['edad_odom'], '-' if info['edad_lidar'] is None else '%.2f' % info['edad_lidar'],
                                                     '-' if info['edad_ot'] is None else '%.2f' % info['edad_ot'])
        if info['bel'] is not None:
            b = info['bel']
            txt += ' pose(%.2f, %.2f, %.0f°) d_meta %.2f β %.0f°' % (b[0], b[1], math.degrees(b[2]), info['d_g'] if math.isfinite(info['d_g'])
                                                                     else -1, math.degrees(info['beta']) if math.isfinite(info['beta']) else 0)
        ps = info['per']['pistas']
        txt += ' pistas %d (móviles %d) [%s]' % (len(ps), sum(p['movil'] for p in ps), ', '.join(
            '%.2fm %+.0f°%s' % (math.hypot(p['x'], p['y']), math.degrees(math.atan2(p['y'], p['x'])), 'M' if p['movil'] else '')
            for p in ps[:4]))
        txt += ' α %.2f u_N(%.2f,%+.2f) u(%.2f,%+.2f)' % (info['alfa'], info['u_N'][0], info['u_N'][1], info['u'][0], info['u'][1])
        if info['escudo'] is not None and info['escudo']['intervino']:
            txt += ' ESCUDO'
        if motivos and self.estado != 'ARMADO':
            txt += ' | para armar: ' + '; '.join(motivos)
        elif info['motivos']:
            txt += ' | PARADO: ' + ','.join(info['motivos'])
        return txt.replace(' ot ', ' arena ') if self.fuente_arena is not None else txt

    def cerrar(self, motivo):
        self.enclavar('ALTO', 'fin: %s' % motivo)
        ack = self.rel.parar('fin: %s' % motivo)
        if ack:
            self.out('ALTO confirmado por el relevo (cero publicado, estado %s)' % ack.get('estado'))
        else:
            self.out('ALTO SIN CONFIRMACIÓN del relevo: verifica que el robot esté quieto')
        if self.a.fuente_pose == 'mapa' and self.fuente_arena is not None:
            self.out('localización por mapa: %s' % self.fuente_arena.stats)
        self.log.write('fin', t=round(time.monotonic(), 4), motivo=motivo, estado=self.estado, motivo_estado=self.motivo,
                       alto_confirmado=bool(ack), relevo=self.rel.relevo, n_msg=dict(self.rel.n_msg), malos=dict(self.n_malos),
                       paradas=self.ctl.n_paradas, ot=None if self.ot is None else dict(n=self.ot.n, invalidos=self.ot.n_invalidos, vistos=sorted(self.ot.cuerpos_vistos)))
        self.rel.cerrar()
        if self.ot is not None:
            self.ot.parar()
        self.log.close()


def comprobar_integridad(a, NV, EL):
    """F3 (revisión 2026-11-15): sha256 de la política == el esperado del modo; v13b == protocolo congelado de V14."""
    errores = []
    if a.politica is not None:
        sha = EL.sha256(a.politica)
        if sha != SHA_ESPERADO[a.modo]:
            errores.append('sha256 de %s = %s… ≠ esperado para %s %s…' % (a.politica, sha[:12], a.modo, SHA_ESPERADO[a.modo][:12]))
    d = NV.huella_paquete()['distintos_del_protocolo']
    if d is None or d:
        errores.append('%s difiere %s en %s' % (NV.PAQUETE, 'del protocolo congelado de V14' if NV.PAQUETE == 'v13b' else
                                              'del manifiesto despliegue_v14/manifiesto_v14r.json (¿falta?)', d))
    return errores


def main(argv=None):
    a = parse_args(argv)
    if os.path.exists(a.archivo_alto):
        raise SystemExit('existe el archivo de alto %s: bórralo antes de arrancar' % a.archivo_alto)
    if a.registro is None:
        (AQUI / 'registros').mkdir(exist_ok=True)
        a.registro = str(AQUI / 'registros' / ('%s_%s_%s.jsonl' % (a.robot, a.modo, datetime.now().strftime('%Y%m%d_%H%M%S'))))
    from despliegue_v14 import nucleo_v14 as NV, enlace as EL, marcos as M, protocolo as P   # pesado (numba): después de --help
    P.check_limits(a.v_max, a.wmax)
    if NV.PAQUETE != a.paquete:
        raise SystemExit('paquete del núcleo %s ≠ --paquete %s' % (NV.PAQUETE, a.paquete))
    errores = comprobar_integridad(a, NV, EL)
    if errores and not a.sin_sha:
        raise SystemExit('NO ARRANCA: ' + '; '.join(errores) + ' (sólo para pruebas: --SOLO-PRUEBAS-sin-comprobar-sha)')
    if a.sin_sha:
        for _ in range(3):
            print('[%s] *** ATENCIÓN: --SOLO-PRUEBAS-sin-comprobar-sha: política/paquete SIN verificar (%s) — NUNCA en la arena ***'
                  % (a.robot, '; '.join(errores) or 'coinciden igualmente'), flush=True)
    c = Controlador(a, NV, EL, M, P)
    c.out('registro %s; modo %s, fuente de pose %s, meta %s, σ %.2f, v_max %.2f' %
          (a.registro, a.modo, a.fuente_pose, a.meta, a.sigma, a.v_max))
    c.out('paquete %s; mejoras: v_min %.3f, t_inv_final %.1f, meta_ocupada %.2f, rodeo %s' %
          (NV.PAQUETE, a.v_min, a.t_inv_final, a.meta_ocupada, 'sí' if a.rodeo else 'no'))
    c.out('precalentando el núcleo (numba)… %.2f s' % c.ctl.precalentar())

    def on_term(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)   # F7: un proceso lanzado en segundo plano por un shell no interactivo hereda SIGINT IGNORADO
    if sys.stdin is not None and sys.stdin.isatty():
        def teclado():
            for _ in sys.stdin:
                c.pedir_alto('tecla Enter')
                return
        threading.Thread(target=teclado, daemon=True, name='teclado').start()
        c.out('ALTO: Enter en esta terminal, Ctrl-C, crear %s o ./alto.sh %d' % (a.archivo_alto, a.puerto))
    motivo = 'duración cumplida'
    try:
        c.rel.conectar()
        c.out('conectado al relevo en %d (%s); %s' % (a.puerto, P.VERSION, 'SÓLO OBSERVAR' if a.solo_observar else 'armará cuando todo esté listo'))
        t_end = math.inf if a.hasta_llegar else time.monotonic() + a.duracion
        if a.hasta_llegar:
            c.out('sin corte por duración: termina al llegar o ante ALTO/FALLO')
        nxt = time.monotonic()
        last_print = -1e9
        while time.monotonic() < t_end:
            info, mot = c.tick()
            now = time.monotonic()
            if now - last_print >= 1.0:
                last_print = now
                c.out(c.estado_linea(info, mot))
            if c.estado in ('FALLO', 'ALTO'):
                motivo = c.motivo
                break
            if c.estado == 'LLEGO' and not a.seguir_al_llegar and now - c.t_llego > 2.0:
                motivo = 'llegó'
                break
            nxt += 0.1
            if now > nxt:
                nxt += (int((now - nxt) / 0.1) + 1) * 0.1
            time.sleep(max(0.0, nxt - time.monotonic()))
    except KeyboardInterrupt:
        motivo = 'interrumpido (Ctrl-C/SIGTERM)'
    except Exception as ex:                                      # noqa: BLE001
        motivo = 'excepción: %r' % (ex,)
        raise
    finally:
        c.cerrar(motivo)


if __name__ == '__main__':
    main()
