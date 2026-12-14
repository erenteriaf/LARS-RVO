"""Pruebas de chequeo_previo.py SIN red de robots: casos sintéticos de OptiTrack/CSV/plan y el relevo en memoria de humo_tcp (127.0.0.1).
No hace ping ni toca rutas (main() no se ejecuta salvo --reponer-red, que sólo imprime). Uso (desde theory_sim):
  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 .venv-rl/bin/python -m despliegue_v14.pruebas.pruebas_chequeo"""
import contextlib
import io
import math
import os
import sys
import tempfile
import threading
import time
import types

from despliegue_v14 import chequeo_previo as CP
from despliegue_v14 import nucleo_relevo as NR

RES = []


def caso(nombre, ok, detalle=''):
    RES.append((nombre, bool(ok)))
    print('%-5s %s %s' % ('OK' if ok else 'FALLA', nombre, detalle), flush=True)


def cuerpo(nombre, ident, x, y, edad=0.05, quat=(0.0, 0.0, 0.0, 1.0), valido=1):
    return dict(nombre=nombre, id=ident, x=x, y=y, z=0.0, quat=quat, valido=valido, mono=0.0, edad=edad)


ARGS = types.SimpleNamespace(ot_edad=0.3, ot_inclinacion=10.0, meta_libre=0.6)


def ot():
    plan = [dict(robot=3, cuerpo_ot='17', q_ref=None, meta=(1.0, 0.0)), dict(robot=4, cuerpo_ot='15', q_ref=None, meta=(-1.0, 0.0))]

    def verde(cuerpos, n):
        return all(ok for ok, _ in CP.evaluar_ot(plan, cuerpos, ARGS)[n])
    base = [cuerpo('a', 17, -1.8, 0.0), cuerpo('b', 15, 1.5, 0.5)]
    caso('OT fresco, plano, metas libres: verde', verde(base, 3) and verde(base, 4), '')
    caso('OT viejo (0.5 s): rojo', not verde([cuerpo('a', 17, -1.8, 0.0, edad=0.5), base[1]], 3), '')
    caso('OT cuerpo ausente: rojo', not verde([base[1]], 3), '')
    s = math.sin(math.radians(15) / 2)
    inc = (s, 0.0, 0.0, math.cos(math.radians(15) / 2))
    caso('OT inclinado 15°: rojo (sin q_ref)', not verde([cuerpo('a', 17, -1.8, 0.0, quat=inc), base[1]], 3), '%.1f°' % CP.inclinacion(inc))
    caso('OT inclinado 15° se corrige con q_ref igual: verde', CP.inclinacion(inc, inc) < 1e-6, '')
    caso('OT valido=0: rojo', not verde([cuerpo('a', 17, -1.8, 0.0, valido=0), base[1]], 3), '')
    caso('meta del robot 3 con el robot 4 a 0.5 m: rojo para el 3', not verde([base[0], cuerpo('b', 15, 1.3, 0.4)], 3), '')
    caso('meta del robot 3 con el robot 4 a 0.7 m: verde', verde([base[0], cuerpo('b', 15, 1.3, 0.6)], 3), '')
    caso('meta ocupada por un cuerpo fuera del plan (a 0.3 m): rojo', not verde(base + [cuerpo('x', 99, 1.1, 0.2)], 3), '')


def csv_y_plan():
    with tempfile.TemporaryDirectory() as d:
        ruta = os.path.join(d, 'ot.csv')
        ahora = time.monotonic()
        with open(ruta, 'w') as f:
            f.write('t_recepcion,cuadro,cuerpo,id,x,y,z,qx,qy,qz,qw,error,valido,mono\n')
            for k in range(50):
                f.write('%.3f,%d,swan,17,%.3f,0.0,0.0,0,0,0,1,0.001,1,%.4f\n' % (k, k, 0.01 * k, ahora - 0.5 + 0.01 * k))
                f.write('%.3f,%d,viejo,16,0.0,0.0,0.0,0,0,0,1,0.001,1,%.4f\n' % (k, k, ahora - 30))
        c = CP.cuerpos_csv(ruta, time.monotonic())
        caso('CSV: último cuadro de cada cuerpo reciente; el de hace 30 s no cuenta', len(c) == 1 and c[0]['id'] == 17 and abs(c[0]['x'] - 0.49) < 1e-9
             and c[0]['edad'] < 0.1, str([(x['id'], x['edad']) for x in c]))
    plan = CP.cargar_plan('[{"robot":3,"cuerpo_ot":17,"meta":[1,0],"q_ref":"0.942758,-0.068114,0.326447,-0.000015"}]')
    caso('plan: valores por omisión (puerto 47813, ip 10.42.0.13, v_max 0.20)', plan[0]['puerto'] == 47813 and plan[0]['ip'] == '10.42.0.13' and
         plan[0]['v_max'] == 0.20 and plan[0]['q_ref'] is not None, '')
    try:
        CP.cargar_plan('[{"robot":3,"cuerpo_ot":17,"meta":[1,0]},{"robot":4,"cuerpo_ot":17,"meta":[0,0]}]')
        caso('plan: cuerpos OT repetidos -> error', False)
    except ValueError:
        caso('plan: cuerpos OT repetidos -> error', True)


def reponer():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = CP.main(['--reponer-red'])
    t = buf.getvalue()
    caso('--reponer-red sólo imprime (ruta + 2 iptables) y devuelve 0', rc == 0 and 'ip route replace 10.42.0.0/24 via 192.168.55.1' in t and
         t.count('iptables -I FORWARD') == 2, '')


def relevo():
    from despliegue_v14.pruebas import humo_tcp as H
    puerto = 47992
    mundo = [None]
    nuc = NR.Nucleo('robot1', puerto, 0.20, 1.2, lambda v, w: mundo[0] and mundo[0].publicar(v, w), info={'topicos': 'falsos'}, log=lambda s: None)
    mundo[0] = H.Mundo(nuc, (-0.8, 0.0, 0.3))
    nuc.start()

    def temporizador():
        while not nuc.closing:
            nuc.emit()
            time.sleep(NR.PERIOD)
    threading.Thread(target=temporizador, daemon=True).start()
    threading.Thread(target=mundo[0].correr, daemon=True).start()
    try:
        ok, txt, info = CP.chequear_relevo(1, puerto, 0.20, 1.2, 4.0, 180.0)
        caso('relevo en memoria entrega odom, scan y TF del láser en 4 s', ok, txt)
        time.sleep(0.5)
        ok, txt, _ = CP.chequear_relevo(1, puerto, 0.30, 1.2, 2.0, 180.0)
        caso('relevo con v_max distinto del suyo -> rojo (saludo)', not ok, txt[:90])
        time.sleep(0.5)
        ok, txt, _ = CP.chequear_relevo(1, puerto, 0.20, 1.2, 2.0, 90.0)
        caso('TF del láser con yaw esperado distinto -> rojo', not ok, txt[:90])
        ok, txt, _ = CP.chequear_relevo(1, 47999, 0.20, 1.2, 1.0, 180.0)
        caso('relevo inexistente -> rojo', not ok, txt[:90])
        time.sleep(0.5)
        ok, txt, _ = CP.chequear_relevo(1, puerto, 0.20, 1.2, 4.0, 180.0)
        caso('segundo chequeo tras desconectar (el relevo reabre la sesión)', ok, txt)
    finally:
        mundo[0].vivo = False
        nuc.begin_shutdown('fin de la prueba')
        nuc.close()


def main():
    ot()
    csv_y_plan()
    reponer()
    relevo()
    n_ok = sum(ok for _, ok in RES)
    print('PRUEBAS CHEQUEO %d/%d OK' % (n_ok, len(RES)))
    return 0 if n_ok == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
