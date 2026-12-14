#!/usr/bin/env python3
"""arena_loc: «robot, ve a (x, y)» EN VIVO con la pose que da la arena (LIDAR + odometría), sin OptiTrack ni SLAM.

Habla con el MISMO relevo Humble de V14 (despliegue_v14/relevo.sh, protocolo v14-despliegue-1) por TCP local: recibe odometría,
barridos y TF estática; manda (v, ω) con sello y `obs`; ALTO enclavado con ACK. Sólo un cliente a la vez por relevo: no correr junto
a controlador_v14.py del mismo robot.

  1. Espera barridos y odometría; detecta la arena y arranca con la pista de rumbo (--rumbo-inicial, ±40° basta en arena cuadrada)
     o con --pose-inicial. Sin pista no arranca (la arena es simétrica).
  2. Arma cuando el localizador es confiable; navega (gira en el sitio, avanza corrigiendo el rumbo, frena al llegar).
  3. Guarda frontal: si hay retornos en el corredor de enfrente (ancho del robot) más cerca que d_parar + v·t_reac, no avanza
     (sí gira). No es evasión: es un freno de emergencia para la capa ir-a-punto.
  4. Si la pose deja de ser confiable (N barridos sin paredes), se detiene en ESPERA hasta re-engancharse.
ALTO: Enter, Ctrl-C, `touch ALTO` en arena_loc/ o despliegue_v14/alto.sh.

  ./relevo.sh robot2 47812 --vmax 0.20 --wmax 1.2                            # (en despliegue_v14/, otra terminal)
  ../.venv-rl/bin/python -m arena_loc.ir_a --robot robot2 --puerto 47812 --meta 1.0,-0.5 --rumbo-inicial 180 --desfase-reloj 0.02
  (desde theory_sim/; añadir --solo-observar para ver la pose sin mover el robot)
"""
import argparse
import collections
import math
import os
import signal
import sys
import threading
import time
from pathlib import Path

import numpy as np

from despliegue_v14 import enlace as EL
from despliegue_v14 import marcos as M
from despliegue_v14 import protocolo as P

from .geometria import Arena, puntos_de_barrido, wrap
from .localizador import LocalizadorArena
from .navegador import Navegador

AQUI = Path(__file__).resolve().parent
VERSION = 'arena_loc-ir_a-1'
PERIODO = 0.05
N_BARRIDOS_ARMAR = 10
LISTO_T = 1.0                    # s seguidos confiable antes de armar
T_ODOM_MAX = 0.35                # s; odometría más vieja -> no se manda movimiento
LASER_TOL = math.radians(5.0)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='Ir a (x, y) en la arena con localización por paredes (sin OptiTrack).')
    ap.add_argument('--robot', required=True)
    ap.add_argument('--puerto', type=int, required=True)
    ap.add_argument('--meta', required=True, help='x,y en el marco de la arena (origen al centro, ejes paralelos a las paredes), m')
    ap.add_argument('--rumbo-final', type=float, default=None, help='grados; rumbo al llegar (opcional)')
    ap.add_argument('--rumbo-inicial', type=float, default=None, help='grados; pista de rumbo del arranque (±40° basta)')
    ap.add_argument('--pose-inicial', default=None, help='x,y,grados aproximados (alternativa a --rumbo-inicial)')
    ap.add_argument('--arena', default='3.94,3.94', help='W,H medidos de la arena (m); por defecto la del 2026-11-11')
    ap.add_argument('--v_max', '--vmax', dest='v_max', type=float, default=0.20)
    ap.add_argument('--wmax', type=float, default=1.2)
    ap.add_argument('--desfase-reloj', type=float, default=0.0)
    ap.add_argument('--laser-yaw', type=float, default=180.0)
    ap.add_argument('--rayos-invertidos', action='store_true')
    ap.add_argument('--d-parar', type=float, default=0.30, help='m; guarda frontal desde el centro del robot')
    ap.add_argument('--solo-observar', action='store_true')
    ap.add_argument('--solo-girar', action='store_true', help='[2026-11-27] no se traslada: gira en el sitio a --rumbo-final')
    ap.add_argument('--sin-reversa', action='store_true', help='[2026-11-27] nunca retroceder (gira en el sitio); el relevo rechaza v < 0')
    ap.add_argument('--duracion', type=float, default=120.0)
    ap.add_argument('--registro', default=None)
    ap.add_argument('--archivo-alto', default=str(AQUI / 'ALTO'))
    ap.add_argument('--sin-teclado', action='store_true')
    argv = list(sys.argv[1:] if argv is None else argv)
    for i in range(len(argv) - 1):                      # «--meta -1.2,1.3»: argparse lo tomaría por una opción
        if argv[i] in ('--meta', '--pose-inicial', '--arena', '--rumbo-inicial', '--rumbo-final') and argv[i + 1].startswith('-'):
            argv[i], argv[i + 1] = '%s=%s' % (argv[i], argv[i + 1]), None
    a = ap.parse_args([x for x in argv if x is not None])
    if a.rumbo_inicial is None and a.pose_inicial is None:
        ap.error('hace falta --rumbo-inicial o --pose-inicial (la arena es simétrica)')
    return a


class IrA:
    def __init__(self, a, out=print):
        self.a, self.out = a, out
        W, H = (float(x) for x in a.arena.split(','))
        self.arena = Arena(W, H)
        self.meta = tuple(float(x) for x in a.meta.split(','))
        self.log = EL.Registro(a.registro)
        self.rel = EL.ClienteRelevo(a.robot, a.puerto, a.v_max, a.wmax, a.desfase_reloj, log=self.log, out=out)
        self.rel.on_odom, self.rel.on_scan, self.rel.on_tfs = self._odom, self._scan, self._tfs
        self.rel.on_fallo = lambda m: self.enclavar('FALLO', m)
        self.loc = LocalizadorArena(self.arena)
        self.nav = Navegador(self.arena, v_max=a.v_max, w_max=a.wmax, **({'d_reversa': 0.0} if a.sin_reversa else {}))   # [2026-11-27] el relevo rechaza v < 0
        self.meta_ef = self.nav.fijar_meta(self.meta, None if a.rumbo_final is None else math.radians(a.rumbo_final))
        self.lock = threading.Lock()
        self.odom = collections.deque(maxlen=400)          # (t_adq, x, y, θ desenrollado, v, w, rel)
        self.pend = collections.deque(maxlen=4)
        self.statics = M.StaticTree()
        self.scan_frame = None
        self.T_BL = None
        self.estado, self.motivo = 'NO_LISTO', ''
        self.alto_ev = threading.Event()
        self.seq = 0
        self.n_barridos = 0
        self.listo_desde = None
        self.ult_scan_rel = None
        self.ult_pts = None
        self.malos = collections.Counter()

    # ---------------------------------------------------------------- telemetría (hilo lector)
    def _odom(self, m, t_rx):
        try:
            if M.strip(m.get('frame')) != 'odom' or M.strip(m.get('child')) != 'base_link':
                raise ValueError('marcos de odometría %s→%s' % (m.get('frame'), m.get('child')))
            x, y, th = M.planar(m.get('p'), m.get('q'))
            v, w = P.num(m, 'v'), P.num(m, 'w')
            t, lat, _ = self.rel.reloj(m)
        except (ValueError, P.ProtocolError) as ex:
            self.malos['odom: %s' % str(ex)[:50]] += 1
            return
        if lat < -EL.LAT_NEG_TOL:
            self.enclavar('FALLO', 'reloj: odometría con latencia %.3f s (revisa --desfase-reloj)' % lat)
            return
        with self.lock:
            if self.odom and t <= self.odom[-1][0]:
                self.malos['odom hacia atrás'] += 1
                return
            if self.odom:
                th = self.odom[-1][3] + float(wrap(th - self.odom[-1][3]))
            self.odom.append((t, x, y, th, v, w, P.num(m, 'rel')))

    def _scan(self, m, t_rx):
        try:
            d = EL.decodificar_scan(m, self.scan_frame)
            t, lat, _ = self.rel.reloj(m)
        except (ValueError, P.ProtocolError) as ex:
            self.malos['scan: %s' % str(ex)[:50]] += 1
            return
        if lat < -EL.LAT_NEG_TOL:
            self.enclavar('FALLO', 'reloj: barrido con latencia %.3f s' % lat)
            return
        d.update(t_acq=t, rel=P.num(m, 'rel'))
        with self.lock:
            self.scan_frame = d['frame']
            self.pend.append(d)

    def _tfs(self, m, t_rx):
        try:
            with self.lock:
                self.statics.add(m.get('parent'), m.get('child'), M.planar(m.get('p'), m.get('q')))
        except ValueError as ex:
            self.malos['tf: %s' % str(ex)[:50]] += 1

    # ---------------------------------------------------------------- utilidades
    def enclavar(self, estado, motivo):
        if self.estado in ('ALTO', 'FALLO'):
            return
        self.estado, self.motivo = estado, motivo
        self.out('%s: %s' % (estado, motivo))
        self.log.write('evento', t=round(time.monotonic(), 4), que=estado, motivo=motivo)
        self.alto_ev.set()

    def _odom_en(self, t):
        """(pose odom (x, y, θ), (v, w)) interpolada al instante t, o None si t está fuera de la historia."""
        with self.lock:
            od = list(self.odom)
        if len(od) < 2 or t < od[0][0] or t > od[-1][0] + 0.10:
            return None
        A = np.array([o[:6] for o in od])
        i = int(np.searchsorted(A[:, 0], t))
        if i >= len(A):                                     # un poco después de la última: extrapolar con su twist
            o = A[-1]
            dt = t - o[0]
            return np.array(M.arc((o[1], o[2], o[3]), o[4], o[5], dt)), (o[4], o[5])
        a0, a1 = A[max(i - 1, 0)], A[i]
        f = 0.0 if a1[0] == a0[0] else (t - a0[0]) / (a1[0] - a0[0])
        p = a0[1:4] + f * (a1[1:4] - a0[1:4])
        return np.array([p[0], p[1], float(wrap(p[2]))]), (a0[4] + f * (a1[4] - a0[4]), a0[5] + f * (a1[5] - a0[5]))

    def _laser(self):
        if self.scan_frame is None:
            return 'sin barridos'
        r = self.statics.chain(self.scan_frame, 'base_link')
        if r is None:
            return 'sin TF estática %s→base_link' % self.scan_frame
        T, _ = r
        if abs(float(wrap(T[2] - math.radians(self.a.laser_yaw)))) > LASER_TOL or math.hypot(T[0], T[1]) > 0.10:
            return 'TF del láser (%.2f, %.2f, %.0f°) ≠ (0, 0, %.0f°)' % (T[0], T[1], math.degrees(T[2]), self.a.laser_yaw)
        if self.T_BL is None:
            self.out('láser→base por TF: yaw %.1f°' % math.degrees(T[2]))
        self.T_BL = tuple(T)
        return None

    def guarda(self, v):
        """v permitido por la guarda frontal (sólo frena el avance; el giro en el sitio siempre se permite)."""
        if v <= 0.0 or self.ult_pts is None or not len(self.ult_pts):
            return v, None
        p = self.ult_pts
        lim = self.a.d_parar + v * 0.6
        m = (p[:, 0] > 0.0) & (p[:, 0] < lim) & (np.abs(p[:, 1]) < 0.25)
        if m.sum() >= 2:
            return 0.0, float(p[m, 0].min())
        return v, None

    # ---------------------------------------------------------------- ciclo
    def procesar_barridos(self):
        info = None
        while True:
            with self.lock:
                if not self.pend:
                    break
                d = self.pend.popleft()
            if self.T_BL is None:
                continue
            od = self._odom_en(d['t_acq'])
            if od is None:
                self.malos['barrido sin odometría a su sello'] += 1
                continue
            odom, tw = od
            pts, _ = puntos_de_barrido(d['ranges'], d['a0'], d['da'], self.T_BL, twist=tw, ti=d['ti'],
                                       orden='invertida' if self.a.rayos_invertidos else 'adelante')
            self.n_barridos += 1
            self.ult_pts, self.ult_scan_rel = pts, d['rel']
            if not self.loc.listo:
                a = self.a
                if a.pose_inicial:
                    x, y, h = (float(s) for s in a.pose_inicial.split(','))
                    r = self.loc.iniciar_global(pts, odom, pose_pista=(x, y, math.radians(h)))
                else:
                    r = self.loc.iniciar_global(pts, odom, rumbo_pista=math.radians(a.rumbo_inicial))
                if r['ok']:
                    self.out('ARRANQUE: pose en la arena (%.3f, %.3f, %.1f°) por %s; %d puntos en pared' % (
                        r['pose'][0], r['pose'][1], math.degrees(r['pose'][2]), r['desempate'], r['n']))
                    self.log.write('evento', t=round(time.monotonic(), 4), que='arranque', pose=r['pose'], desempate=r['desempate'],
                                   hipotesis=r['hipotesis'])
                else:
                    self.malos['arranque: %s' % r['motivo'][:50]] += 1
                info = dict(arranque=r['ok'])
            else:
                info = self.loc.barrido(pts, odom)
                if info['redeteccion'] and info['redeteccion'].get('accion') in ('salto', 'reenganche'):
                    self.out('vigilancia: %s' % info['redeteccion'])
                    self.log.write('evento', t=round(time.monotonic(), 4), que='vigilancia', **info['redeteccion'])
        return info

    def tick(self):
        a = self.a
        t0 = time.monotonic()
        if os.path.exists(a.archivo_alto):
            self.enclavar('ALTO', 'archivo %s' % a.archivo_alto)
        laser_mot = self._laser()
        info = self.procesar_barridos()
        with self.lock:
            ult = self.odom[-1] if self.odom else None
        motivos = []
        pose = None
        v = w = 0.0
        est_nav = None
        freno = None
        if ult is None:
            motivos.append('sin odometría')
        elif t0 - ult[0] > T_ODOM_MAX:
            motivos.append('odometría de hace %.2f s' % (t0 - ult[0]))
        if laser_mot:
            motivos.append('láser: ' + laser_mot)
        if not self.loc.listo:
            motivos.append('localizador sin arrancar')
        if self.n_barridos < N_BARRIDOS_ARMAR:
            motivos.append('barridos %d/%d' % (self.n_barridos, N_BARRIDOS_ARMAR))
        if self.loc.listo and ult is not None:
            dt = max(0.0, t0 - ult[0])
            odom_now = np.array(M.arc((ult[1], ult[2], float(wrap(ult[3]))), ult[4], ult[5], min(dt, 0.2)))
            pose = self.loc.pose(odom_now)
            conf = self.loc.confiable()
            if not conf:
                motivos.append('pose no confiable')
            v, w, est_nav = self.nav.mando(pose, conf)
            v, freno = self.guarda(v)
        if a.solo_observar:
            motivos.append('--solo-observar')
        if self.estado == 'NO_LISTO':
            if motivos:
                self.listo_desde = None
            else:
                self.listo_desde = self.listo_desde or t0
                if t0 - self.listo_desde >= LISTO_T:
                    if self.rel.armar():
                        self.estado = 'ARMADO'
                        if a.solo_girar and pose is not None:   # [2026-11-27] meta = la pose creída al armar: sólo gira al rumbo final
                            self.meta_ef = self.nav.fijar_meta((float(pose[0]), float(pose[1])),
                                                               None if a.rumbo_final is None else math.radians(a.rumbo_final))
                            v = w = 0.0
                        self.out('ARMADO → meta (%.2f, %.2f)%s' % (self.meta_ef[0], self.meta_ef[1],
                                                                 ' (recortada)' if self.nav.meta_recortada else ''))
                        self.log.write('evento', t=round(t0, 4), que='ARMADO')
                    else:
                        self.enclavar('FALLO', 'el relevo no confirmó el armado')
        enviado = None
        if self.estado == 'ARMADO':
            if motivos:                                      # pierde condiciones: manda cero (sigue armado; reanuda solo)
                v = w = 0.0
            obs = min(ult[6], self.ult_scan_rel) if (ult is not None and self.ult_scan_rel is not None) else (ult[6] if ult else t0)
            self.seq += 1
            if self.rel.mando(self.seq, t0, obs, v, w):
                enviado = (v, w)
            else:
                self.enclavar('FALLO', 'el envío del mando falló')
            if est_nav == 'LLEGO':
                self.estado = 'LLEGO'
                self.out('LLEGO: pose (%.3f, %.3f, %.1f°), meta a %.3f m' % (pose[0], pose[1], math.degrees(pose[2]),
                                                                           self.nav.distancia(pose)))
                self.log.write('evento', t=round(t0, 4), que='LLEGO', pose=pose)
        self.log.write('tick', t=round(t0, 4), estado=self.estado, nav=est_nav, pose=None if pose is None else [round(float(x), 4) for x in pose],
                       sigma=[round(float(x), 4) for x in np.sqrt(np.diag(self.loc.P))] if self.loc.listo else None,
                       cmd=[round(v, 4), round(w, 4)], enviado=enviado, freno=freno, motivos=motivos,
                       loc=None if not info else {k: info[k] for k in ('ok', 'n', 'rms', 'paredes') if k in info})
        return pose, est_nav, motivos

    def cerrar(self, motivo):
        self.rel.on_fallo = None                             # el stop propio pone al relevo en ALTO: no es un fallo
        ack =self.rel.parar(motivo) if self.rel.ses else None
        self.log.write('fin', t=round(time.monotonic(), 4), motivo=motivo, estado=self.estado, alto_confirmado=ack is not None,
                       malos=dict(self.malos), stats=self.loc.stats)
        self.out('fin (%s); ALTO confirmado por el relevo: %s; descartes: %s' % (motivo, ack is not None, dict(self.malos)))
        self.rel.cerrar()
        self.log.close()
        return ack is not None


def main(argv=None):
    a = parse_args(argv)
    if os.path.exists(a.archivo_alto):
        print('existe %s: bórralo para empezar' % a.archivo_alto)
        return 2
    c = IrA(a)
    c.log.write('inicio', version=VERSION, mono=time.monotonic(), utc=time.strftime('%Y-%m-%dT%H:%M:%S%z'), args=vars(a),
                arena=[c.arena.W, c.arena.H], meta_efectiva=c.meta_ef)
    c.rel.conectar()
    signal.signal(signal.SIGTERM, lambda *_: c.enclavar('ALTO', 'SIGTERM'))
    if not a.sin_teclado and sys.stdin.isatty():
        threading.Thread(target=lambda: (sys.stdin.readline(), c.enclavar('ALTO', 'Enter')), daemon=True).start()
    t_fin = time.monotonic() + a.duracion
    t_imp = 0.0
    motivo = 'duración agotada'
    try:
        while time.monotonic() < t_fin:
            t0 = time.monotonic()
            pose, est, mot = c.tick()
            if c.estado in ('ALTO', 'FALLO'):
                motivo = '%s: %s' % (c.estado, c.motivo)
                break
            if c.estado == 'LLEGO':
                motivo = 'llegó'
                break
            if t0 - t_imp > 1.0:
                t_imp = t0
                c.out('%s %s pose %s %s' % (c.estado, est or '-', 'sin pose' if pose is None else '(%.2f, %.2f, %.0f°)' % (
                    pose[0], pose[1], math.degrees(pose[2])), '; '.join(mot)))
            time.sleep(max(0.0, PERIODO - (time.monotonic() - t0)))
    except KeyboardInterrupt:
        motivo = 'Ctrl-C'
    ok = c.cerrar(motivo)
    return 0 if (ok or c.rel.ses is None) else 1


if __name__ == '__main__':
    sys.exit(main())
