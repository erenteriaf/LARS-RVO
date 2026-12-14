"""[v15] copia de despliegue_v14/pruebas/humo_tcp.py contra despliegue_v15/controlador_v15 (modo nominal sin política; con
--modo alfa|mov exige las políticas seleccionadas y su manifiesto). Texto original:
V14: prueba de humo de extremo a extremo SIN robots ni red externa (sólo 127.0.0.1).

Un mundo falso (arena cuadrada de 4 m, un poste fijo, robot uniciclo con retardo de primer orden) alimenta el MISMO núcleo de relevo
(despliegue_v14.nucleo_relevo.Nucleo, el que corre dentro del contenedor Humble) con odometría (30 Hz), barridos (7 Hz, láser girado
180°) y TF estática, y manda la pose de «OptiTrack» por UDP como ot_difusor.py. El controlador real (controlador_v14.main) se conecta,
debe ARMAR, mover el robot hacia la meta y terminar con LLEGO (o ALTO por archivo, con --alto). Comprueba el registro.

Uso (desde theory_sim):  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 .venv-rl/bin/python -m despliegue_v14.pruebas.humo_tcp
    [--alto] [--modo nominal|alfa|mov] [--sesgo adelante|invertida] [--rayos-invertidos] [--frenado recta|giro [--w 1.2]]
    [--paquete v13b|v14r]   (se pasa tal cual al controlador; v14r activa también las mejoras C1–C4)
    [--solo-mundo SEGUNDOS]   (sólo mundo + relevo, para lanzar el controlador aparte; ver pruebas/alto_fondo.sh)
"""
import json
import math
import os
import socket
import sys
import tempfile
import threading
import time

from despliegue_v15 import controlador_v15 as CV
from despliegue_v14 import nucleo_relevo as NR

PUERTO, PUERTO_OT = 47991, 47995
DELTA = math.radians(121.75)
POSTE = (0.35, 0.45, 0.036)


class Mundo:
    def __init__(self, nuc, pose0, sesgo='adelante'):
        """sesgo: orden temporal de los rayos del barrido falso: 'adelante' (rayo i en t_s + i·ti, lo que supone V14) o 'invertida'
        (rayo i en t_s + (n−1−i)·ti); t_s = sello = instante del primer rayo en el tiempo."""
        self.sesgo = sesgo
        self.nuc = nuc
        self.q = list(pose0)
        self.v = self.w = 0.0
        self.cmd = (0.0, 0.0)
        self.emitir_ot = True
        self.vivo = True
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.max_v = 0.0

    invertir_w = False                       # prueba de F4: el «firmware» gira al revés de lo mandado

    def publicar(self, v, w):
        self.cmd = (v, -w if self.invertir_w else w)

    def rayo(self, x, y, a):
        c, s = math.cos(a), math.sin(a)
        best = 12.0
        for lim, eje in ((2.0, 0), (-2.0, 0), (2.0, 1), (-2.0, 1)):
            d = (c if eje == 0 else s)
            if abs(d) > 1e-9:
                tt = (lim - (x if eje == 0 else y)) / d
                if 0 < tt < best:
                    best = tt
        px, py, r = POSTE
        fx, fy = x - px, y - py
        b = fx * c + fy * s
        disc = b * b - (fx * fx + fy * fy - r * r)
        if disc >= 0:
            tt = -b - math.sqrt(disc)
            if 0 < tt < best:
                best = tt
        return best

    def correr(self):
        dt = 0.02
        k = 0
        while self.vivo:
            t0 = time.monotonic()
            a = 1.0 - math.exp(-dt / 0.15)
            self.v += a * (self.cmd[0] - self.v)
            self.w += a * (self.cmd[1] - self.w)
            self.max_v = max(self.max_v, self.v)
            x, y, th = self.q
            self.q = [x + self.v * dt * math.cos(th), y + self.v * dt * math.sin(th), th + self.w * dt]
            now_w, now_m = time.time(), time.monotonic()
            if k % 2 == 0:              # odometría 25 Hz
                x, y, th = self.q
                self.nuc.push({'t': 'odom', 'sec': now_w, 'frame': 'odom', 'child': 'base_link', 'p': [x, y, 0.0],
                               'q': [0.0, 0.0, math.sin(th / 2), math.cos(th / 2)], 'v': self.v, 'w': self.w, 'rel': now_m,
                               'ros': now_w})
            if k % 7 == 0:              # barrido ~7 Hz, láser girado 180°
                n, da, st = 360, 2 * math.pi / 360, 0.13
                ti = st / n
                rr = []
                for i in range(n):
                    kk = i if self.sesgo == 'adelante' else n - 1 - i
                    dti = (kk * ti) - st                       # instante del rayo respecto de ahora (<= 0)
                    xr, yr, thr = self.q[0] + self.v * dti * math.cos(self.q[2]), self.q[1] + self.v * dti * math.sin(self.q[2]), \
                        self.q[2] + self.w * dti
                    rr.append(round(self.rayo(xr, yr, thr + math.pi + (-math.pi + i * da)), 4))
                self.nuc.push({'t': 'scan', 'sec': now_w - st, 'frame': 'laser', 'a0': -math.pi, 'da': da, 'ti': 0.13 / n, 'st': 0.13,
                               'rmin': 0.15, 'rmax': 12.0, 'ranges': rr, 'nnan': 0, 'npinf': 0, 'nninf': 0, 'rel': now_m, 'ros': now_w},
                              kind='scan')
            if k % 50 == 0:
                self.nuc.push({'t': 'tfs', 'parent': 'base_link', 'child': 'laser', 'sec': now_w, 'p': [0.0, 0.0, 0.1],
                               'q': [0.0, 0.0, 1.0, 0.0], 'rel': now_m, 'ros': now_w}, keep_as='base_link>laser')
            x, y, th = self.q
            yb = th - DELTA
            msg = {'t': now_w, 'mono': now_m, 'n': k, 'cuerpos': {'15': {'id': 15, 'pos': [x, y, 0.14], 'quat': [0.0, 0.0, math.sin(yb / 2),
                                                                                                             math.cos(yb / 2)],
                                                                  'error': 0.0, 'valido': True}}}
            if self.emitir_ot:
                self.s.sendto(json.dumps(msg).encode(), ('127.0.0.1', PUERTO_OT))
            k += 1
            time.sleep(max(0.0, dt - (time.monotonic() - t0)))


def main(argv):
    alto = '--alto' in argv
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d   # noqa: E731
    modo = opt('--modo', 'nominal')
    sesgo = opt('--sesgo', 'adelante')
    paq = opt('--paquete', None)
    tmp = tempfile.mkdtemp(prefix='humo_v14_')
    reg = os.path.join(tmp, 'robot1.jsonl')
    archivo_alto = os.path.join(tmp, 'ALTO')
    mundo = [None]
    nuc = NR.Nucleo('robot1', PUERTO, 0.20, 1.2, lambda v, w: mundo[0] and mundo[0].publicar(v, w), info={'topicos': 'falsos'},
                    log=lambda s: None)
    mundo[0] = Mundo(nuc, (-0.8, 0.0, 0.3), sesgo)
    mundo[0].emitir_ot = '--pose-arena' not in argv
    mundo[0].invertir_w = '--w-invertida' in argv
    nuc.start()
    def temporizador():                     # el timer de 20 Hz del relevo Humble
        while True:
            nuc.emit()
            time.sleep(NR.PERIOD)
    threading.Thread(target=temporizador, daemon=True).start()
    threading.Thread(target=mundo[0].correr, daemon=True).start()
    if '--solo-mundo' in argv:                # sólo el mundo falso y el relevo (para lanzar el controlador aparte, p. ej. en 2.º plano)
        t_fin = time.monotonic() + float(opt('--solo-mundo', '30'))
        print('MUNDO LISTO', flush=True)
        try:
            while time.monotonic() < t_fin and not nuc.closing:
                time.sleep(0.1)
        finally:
            mundo[0].vivo = False
            nuc.begin_shutdown('fin del mundo falso')
            nuc.close()
        print('MUNDO FIN estado del relevo: %s' % nuc.snapshot()['estado'], flush=True)
        return 0
    if alto:
        threading.Timer(8.0, lambda: open(archivo_alto, 'w').close()).start()
    if '--frenado' in argv:                   # prueba_frenado.py + analizar_frenado.py contra el mismo mundo falso
        from despliegue_v14 import prueba_frenado as PFR
        tipo = argv[argv.index('--frenado') + 1]
        try:
            PFR.main(['--robot', 'robot1', '--puerto', str(PUERTO), '--puerto-ot', str(PUERTO_OT), '--tipo', tipo, '--v', '0.20',
                      '--w', opt('--w', '0.8'), '--vmax', '0.20', '--t-mando', '2.5', '--t-despues', '2.0', '--registro', reg,
                      '--archivo-alto', archivo_alto])
        finally:
            mundo[0].vivo = False
            nuc.begin_shutdown('fin de la prueba')
            nuc.close()
        import subprocess
        aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        subprocess.run([sys.executable, os.path.join(aqui, 'analizar_frenado.py'), reg], check=True)
        if tipo == 'giro':
            subprocess.run([sys.executable, os.path.join(aqui, 'orden_rayos.py'), reg], check=True)
            print('orden verdadero de los rayos del mundo falso: %s' % sesgo)
        print('desfase de rumbo verdadero del mundo falso: %.2f°' % math.degrees(DELTA))
        return 0
    try:
        CV.main(['--robot', 'robot1', '--puerto', str(PUERTO), '--puerto-ot', str(PUERTO_OT), '--modo', modo, '--meta', '0.9,0.0',
                 '--v_max', '0.20', '--duracion', '25', '--registro', reg, '--archivo-alto', archivo_alto]
                + (['--fuente-pose', 'arena', '--inicio-arena=-0.8,0', '--dimensiones-arena=4,4'] if '--pose-arena' in argv else [])
                + (['--rayos-invertidos'] if '--rayos-invertidos' in argv else []) + ['--variante', opt('--variante', 'mano')]
                + (argv[argv.index('--extra') + 1:] if '--extra' in argv else []))   # [2026-11-19] args extra al controlador (al final)
    finally:
        mundo[0].vivo = False
        nuc.begin_shutdown('fin de la prueba')
        nuc.close()
    recs = [json.loads(l) for l in open(reg)]
    ev = [r['que'] for r in recs if r['k'] == 'evento']
    ticks = [r for r in recs if r['k'] == 'tick']
    env = [r for r in ticks if r.get('enviado')]
    fin = [r for r in recs if r['k'] == 'fin'][0]
    x, y, th = mundo[0].q
    res = dict(eventos=ev, ticks=len(ticks), ticks_enviados=len(env), v_max_real=round(mundo[0].max_v, 3),
               pose_final=[round(x, 3), round(y, 3)], d_meta_final=round(math.hypot(0.9 - x, y), 3), fin_motivo=fin['motivo'],
               alto_confirmado=fin['alto_confirmado'], paradas=fin['paradas'], malos=fin['malos'],
               t_tick_ms_max=max(r['dt_tick'] for r in ticks) * 1e3, registro=reg)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    ok = 'ARMADO' in ev and len(env) >= (1 if alto else 10) and fin['alto_confirmado'] and (('ALTO' in ev) if alto else ('LLEGO' in ev))
    if '--pose-arena' in argv:
        ok = ok and all(r['ot'] is None for r in ticks) and fin['ot'] is None and (alto or res['d_meta_final'] <= .15)
    print('HUMO', 'OK' if ok else 'FALLA')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
