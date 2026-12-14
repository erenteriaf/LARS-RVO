"""V14: pruebas de las correcciones de la revisión del 2026-11-15 (VERIFICACION_INFORME.md, F1–F8 y menor 6). Sin robots ni red
(sólo 127.0.0.1 para el relevo en memoria). Uso (desde theory_sim):
  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 .venv-rl/bin/python -m despliegue_v14.pruebas.pruebas_revision
"""
import math
import socket
import sys
import time

import numpy as np

from despliegue_v14 import nucleo_v14 as NV
from despliegue_v14 import controlador_v14 as CV
from despliegue_v14 import enlace as EL
from despliegue_v14 import marcos as M
from despliegue_v14 import nucleo_relevo as NR
from despliegue_v14 import protocolo as P

RES = []


def caso(nombre, ok, detalle=''):
    RES.append((nombre, bool(ok)))
    print('%-4s %s %s' % ('OK' if ok else 'FALLA', nombre, detalle), flush=True)


def barrido_sintetico(t):
    n = 360
    a = np.linspace(-math.pi, math.pi, n, endpoint=False)
    rr = np.where(np.abs(a) < 2.0, 1.5, np.inf)
    return dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / n, poses=(0.0, 0.0, 0.0))


def correr_nucleo(pose_fn, odom_fn=None, geocerca=None, n=6):
    c = NV.ControladorV14('nominal', 0.20, 0.5, None, T_BL=NV.T_BL_SWAN, geocerca=geocerca)
    out = []
    for k in range(n):
        t = 0.1 * k
        od = odom_fn(t) if odom_fn else (t, (0.0, 0.0, 0.0), (0.0, 0.0))
        v, w, inf = c.paso(t, [barrido_sintetico(t)], od, pose_fn(t), (2.0, 0.0))
        out.append((v, w, inf['motivos']))
    return out


def f1():
    # caso del revisor: pose (0, 0, nan) con la meta a 2 m -> antes (0, −1.2) sin motivo; ahora (0, 0) con motivo
    r = correr_nucleo(lambda t: (t, (0.0, 0.0, float('nan'))))
    caso('F1 núcleo: rumbo NaN -> (0, 0)', all(v == 0.0 and w == 0.0 and 'no_finito' in m for v, w, m in r), str(r[-1]))
    r = correr_nucleo(lambda t: (t, (0.0, 0.0, math.radians(90.0))))
    caso('F1 núcleo: control (rumbo 90°, meta a la derecha) da giro no nulo', any(w != 0.0 for v, w, m in r), str(r[-1][:2]))
    r = correr_nucleo(lambda t: (t, (0.0, 0.0, 0.0)), odom_fn=lambda t: (t, (0.0, float('nan'), 0.0), (0.0, 0.0)))
    caso('F1 núcleo: odometría NaN -> (0, 0)', all(v == 0.0 and w == 0.0 and 'no_finito' in m for v, w, m in r), str(r[-1]))
    r = correr_nucleo(lambda t: (t, (0.0, 0.0, 0.0)), odom_fn=lambda t: (t, (0.0, 0.0, 0.0), (0.0, float('inf'))))
    caso('F1 núcleo: twist inf -> (0, 0)', all(v == 0.0 and w == 0.0 for v, w, m in r), str(r[-1]))
    q = lambda yaw: [0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2)]   # noqa: E731
    yup = [math.sin(math.pi / 4), 0.0, 0.0, math.cos(math.pi / 4)]      # cuerpo girado 90° sobre x (Motive en Y-up)
    casos = [('válido', [0, 0, 0.14], q(0.5), True), ('quat NaN', [0, 0, 0.14], [0, 0, float('nan'), 1.0], False),
             ('quat no normalizado', [0, 0, 0.14], [0, 0, 0.5, 0.5], False), ('Y-up (90°)', [0, 0, 0.14], yup, False),
             ('inclinado 8°', [0, 0, 0.14], [math.sin(math.radians(4)), 0, 0, math.cos(math.radians(4))], True),
             ('pos NaN', [float('nan'), 0, 0.14], q(0.1), False)]
    for nom, pos, qq, esperado in casos:
        r, mot = EL.rumbo_ot(pos, qq)
        caso('F1 ReceptorOT: %s -> %s' % (nom, 'válido' if esperado else 'descartado'), (r is not None) == esperado, mot)
    r, _ = EL.rumbo_ot([0, 0, 0], q(0.5))
    caso('F1 ReceptorOT: rumbo correcto', abs(r - 0.5) < 1e-9)
    # el receptor real descarta el cuadro con cuaternión NaN y conserva el último válido
    rec = EL.ReceptorOT(47997, '15')
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    import json
    for qq in (q(0.3), [0, 0, float('nan'), 1.0]):
        s.sendto(json.dumps({'t': 0, 'mono': time.monotonic(), 'n': 1, 'cuerpos': {'15': {'id': 15, 'pos': [1.0, 2.0, 0.14], 'quat': qq,
                                                                                          'error': 0.0, 'valido': True}}}).encode(),
                 ('127.0.0.1', 47997))
        time.sleep(0.15)
    u = rec.ultimo()
    caso('F1 ReceptorOT por UDP: el cuadro NaN no reemplaza al válido', u is not None and abs(u[3] - 0.3) < 1e-9 and rec.n_invalidos == 1,
         str(dict(rec.motivo_invalido)))
    rec.parar()


def f_args():
    base = ['--robot', 'robot1', '--puerto', '47811', '--meta', '1.2,0']

    def rechaza(extra, base=base):
        try:
            CV.parse_args(base + extra)
        except SystemExit:
            return True
        return False
    caso('F1 args: --desfase-rumbo nan rechazado', rechaza(['--desfase-rumbo', 'nan']))
    caso('F1 args: --desfase-rumbo 200 rechazado', rechaza(['--desfase-rumbo', '200']))
    caso('F8 args: --meta 12,0 rechazada', rechaza([], ['--robot', 'robot1', '--puerto', '47811', '--meta', '12,0']))
    caso('F8 args: --meta 1.9,0 rechazada (margen 0.3)', rechaza([], ['--robot', 'robot1', '--puerto', '47811', '--meta', '1.9,0']))
    caso('F8 args: --meta inf rechazada', rechaza([], ['--robot', 'robot1', '--puerto', '47811', '--meta', 'inf,0']))
    a = CV.parse_args(base + ['--arena=-3,3,-3,3', '--meta', '2.5,0'])
    caso('F8 args: --arena configurable', a.meta == (2.5, 0.0) and a.geocerca == (-3.3, 3.3, -3.3, 3.3))
    caso('menor: robot desconocido sin --puerto-ot rechazado',
         rechaza([], ['--robot', 'robot5', '--puerto', '47815', '--meta', '0,0', '--cuerpo-ot', '9', '--desfase-rumbo', '0']))
    a = CV.parse_args(base + ['--modo', 'mov'])
    caso('F3 args: mov usa la política mov por defecto', a.politica == str(CV.POLITICA_MOV))
    a = CV.parse_args(base + ['--modo', 'alfa'])
    caso('F3 integridad: alfa por defecto pasa', CV.comprobar_integridad(a, NV, EL) == [])
    a = CV.parse_args(base + ['--modo', 'mov'])
    caso('F3 integridad: mov por defecto pasa', CV.comprobar_integridad(a, NV, EL) == [])
    a = CV.parse_args(base + ['--modo', 'mov', '--politica', str(CV.POLITICA_ALFA)])
    e = CV.comprobar_integridad(a, NV, EL)
    caso('F3 integridad: política con sha distinto -> error', len(e) == 1 and 'sha256' in e[0], e[0][:90] if e else '')
    try:
        CV.main(base + ['--modo', 'mov', '--politica', str(CV.POLITICA_ALFA), '--archivo-alto', '/nonexistent/ALTO'])
        caso('F3 main: no arranca con sha distinto', False)
    except SystemExit as ex:
        caso('F3 main: no arranca con sha distinto', 'NO ARRANCA' in str(ex), str(ex)[:80])


def f8():
    r = correr_nucleo(lambda t: (t, (2.5, 0.0, math.pi)), geocerca=(-2.3, 2.3, -2.3, 2.3))
    caso('F8 núcleo: pose fuera de la geocerca -> (0, 0)', all(v == 0.0 and w == 0.0 and 'geocerca' in m for v, w, m in r), str(r[-1]))
    r = correr_nucleo(lambda t: (t, (0.0, 0.0, 0.0)), geocerca=(-2.3, 2.3, -2.3, 2.3))
    caso('F8 núcleo: pose dentro -> se mueve', any(v > 0.0 for v, w, m in r), str(r[-1][:2]))


def f5():
    h = NV.HistorialOdom()
    for k in range(20):
        t = 0.05 * k
        h.agregar(t, (0.0, 0.0, 1.0 * t), 0.0, 1.0)
    a = NV.poses_rayos(h, 0.2, 360, 0.13 / 360)
    b = NV.poses_rayos(h, 0.2, 360, 0.13 / 360, invertidos=True)
    caso('F5 poses_rayos: invertidos = orden temporal inverso', np.allclose(a[::-1], b) and a[-1, 2] > a[0, 2])


def f6():
    a = CV.parse_args(['--robot', 'robot1', '--puerto', '47811', '--meta', '1.2,0', '--puerto-ot', '47998'])
    a.registro = None
    c = CV.Controlador(a, NV, EL, M, P)
    c.rel.hola = {'x': 1}

    def msg(x, y, th, v, w, dt):
        now = time.time() + dt
        return {'t': 'odom', 'sec': now - 0.05, 'frame': 'odom', 'child': 'base_link', 'p': [x, y, 0.0], 'q': M.quat_yaw(th), 'v': v,
                'w': w, 'rel': time.monotonic() + dt, 'ros': now}
    c._odom(msg(0.0, 0.0, 0.0, 0.2, 0.0, 0.0), 0)
    c._odom(msg(0.004, 0.0, 0.0, 0.2, 0.0, 0.02), 0)
    caso('F6 odometría normal aceptada', c.estado == 'NO_LISTO' and len(c.hist) == 2, c.estado)
    c._odom(msg(0.9, 0.0, 0.0, 0.2, 0.0, 0.04), 0)           # 0.9 m en 20 ms: reinicio/salto
    caso('F6 salto de 0.9 m -> FALLO enclavado', c.estado == 'FALLO' and 'salto de odometría' in c.motivo, c.motivo)
    c.ot.parar()
    c2 = CV.Controlador(a, NV, EL, M, P) if False else None   # noqa: F841
    a.puerto_ot = 47999
    c = CV.Controlador(a, NV, EL, M, P)
    c.rel.hola = {'x': 1}
    c._odom(msg(0.0, 0.0, 0.0, 0.0, 0.0, 0.0), 0)
    c._odom(msg(0.0, 0.0, math.radians(40), 0.0, 0.0, 0.03), 0)
    caso('F6 salto de rumbo de 40° quieto -> FALLO', c.estado == 'FALLO', c.motivo)
    c.ot.parar()


def menor6():
    nuc = NR.Nucleo('robot1', 47993, 0.20, 1.2, lambda v, w: None, log=lambda s: None)
    nuc.start()
    try:
        r = EL.ClienteRelevo('robot1', 47993, 0.20, 1.2, 0.0, out=lambda s: None)
        r.conectar()
        t0 = time.monotonic()
        while r.ses is None and time.monotonic() - t0 < 2:
            time.sleep(0.02)
        r.enviar({'t': 'armar', 'ses': r.ses, 'mono': time.monotonic(), 'vmax': 0.20, 'wmax': 1.2})   # sin versión
        time.sleep(0.2)
        st = nuc.snapshot()
        caso('menor 6: el relevo rechaza armar sin versión', st['estado'] == 'FALLO' and 'versión' in st['motivo'], st['motivo'])
        r.cerrar()
    finally:
        nuc.begin_shutdown('fin')
        nuc.close()
    nuc = NR.Nucleo('robot1', 47994, 0.20, 1.2, lambda v, w: None, log=lambda s: None)
    nuc.start()
    try:
        r = EL.ClienteRelevo('robot1', 47994, 0.20, 1.2, 0.0, out=lambda s: None)
        r.conectar()
        t0 = time.monotonic()
        while r.ses is None and time.monotonic() - t0 < 2:
            time.sleep(0.02)
        caso('menor 6: el cliente v14 (con versión) arma', r.armar(1.0), nuc.snapshot()['estado'])
        r.cerrar()
    finally:
        nuc.begin_shutdown('fin')
        nuc.close()


def main():
    f1()
    f_args()
    f8()
    f5()
    f6()
    menor6()
    n_ok = sum(ok for _, ok in RES)
    print('PRUEBAS %d/%d OK' % (n_ok, len(RES)))
    return 0 if n_ok == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
