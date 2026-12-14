#!/usr/bin/env python3
"""[2026-12-11 §133 operación, pedido del usuario] Control manual con teclado de UN robot, entre corridas. MUEVE MOTORES.
Usa el mismo puente a bordo que posicionar_ot (vigilante 0.35 s, corte por LIDAR frontal < 0.25 m, sin reversa).
  .venv-rl/bin/python -m despliegue_marco3.teleop_teclado 3 [ida|regreso]
Teclas: w avanzar · a/d girar en el sitio izq/der · q/e avanzar girando izq/der · espacio parar · +/- velocidad · x salir
"""
import math, os, select, sys, termios, time, tty
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if os.environ.get('SWAN_RED', '').lower() == 'orin':
    os.environ.pop('SWAN_DIRECTO', None)
from despliegue_marco3.posicionar_ot import Puente, OT

def main():
    r = int(sys.argv[1]); sentido = sys.argv[2] if len(sys.argv) > 2 else None
    meta = None
    if sentido:
        from comparadores import corrida as C
        meta = tuple(C.salidas(sentido)[r])
    ot = OT()
    print('armando puente r%d ...' % r, flush=True)
    pu = Puente(r)
    if not pu.armado.wait(25):
        print('no armó:', pu.cerrar(), pu.lineas[-3:]); return 1
    print(__doc__.split('\n')[3], flush=True)
    v_av, w_g = 0.12, 1.0
    cmd = (0.0, 0.0)
    fd = sys.stdin.fileno(); viejo = termios.tcgetattr(fd); tty.setcbreak(fd)
    t_imp = 0.0
    try:
        while True:
            if select.select([fd], [], [], 0.1)[0]:
                k = os.read(fd, 1).decode(errors='ignore')
                if k == 'x': break
                cmd = {'w': (v_av, 0.0), 'a': (0.0, w_g), 'd': (0.0, -w_g), 'q': (v_av, 0.6 * w_g), 'e': (v_av, -0.6 * w_g),
                       ' ': (0.0, 0.0)}.get(k, cmd)
                if k == '+': v_av = min(0.18, v_av + 0.02)
                if k == '-': v_av = max(0.06, v_av - 0.02)
            if not pu.mando(*cmd):
                print('\npuente caído'); break
            if time.monotonic() - t_imp > 0.5:
                t_imp = time.monotonic(); p = ot.poses().get(r)
                s = 'sin OT' if p is None else 'pos (%+.2f, %+.2f) %+4.0f°' % (p[0], p[1], math.degrees(p[2]))
                if p is not None and meta: s += '  Δ meta %.2f m' % math.hypot(meta[0] - p[0], meta[1] - p[1])
                print('\r  mando v %.2f ω %+.2f | %s | vel %.2f      ' % (cmd[0], cmd[1], s, v_av), end='', flush=True)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, viejo)
        print('\n', pu.cerrar())

if __name__ == '__main__':
    sys.exit(main())
