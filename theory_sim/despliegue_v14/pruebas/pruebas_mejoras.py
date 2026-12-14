"""V14r: pruebas sintéticas de las mejoras de despliegue C1–C4 (sin robots ni red). Uso (desde theory_sim):
  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 [V14_PAQUETE=v14r] .venv-rl/bin/python -m despliegue_v14.pruebas.pruebas_mejoras
Corre con cualquiera de los dos paquetes (las propiedades no dependen de los márgenes)."""
import json
import math
import os
import subprocess
import sys

import numpy as np

from despliegue_v14 import nucleo_v14 as NV
from despliegue_v14 import rodeo as RO

RES = []
RAIZ = NV.RAIZ


def caso(nombre, ok, detalle=''):
    RES.append((nombre, bool(ok)))
    print('%-5s %s %s' % ('OK' if ok else 'FALLA', nombre, detalle), flush=True)


N = 360
ANG = np.linspace(-math.pi, math.pi, N, endpoint=False)


def scan(t, rr):
    return dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / N, poses=(0.0, 0.0, 0.0))


def scan_pared_delante(rho, ancho=0.9):
    """pared plana a rho m delante del robot (rumbo +X del robot)."""
    rr = np.full(N, np.inf)
    # LIDAR girado 180° (T_BL_SWAN): el frente del robot es el ángulo ±π del láser
    for i, a in enumerate(ANG):
        b = a + math.pi if a < 0 else a - math.pi       # ángulo en el marco del robot
        if abs(b) < 1.2 and math.cos(b) > 1e-3 and rho / math.cos(b) < 6.0 and abs(rho * math.tan(b)) < ancho:
            rr[i] = rho / math.cos(b)
    return rr


def scan_objeto(x, y, r=0.04):
    """objeto pequeño (disco de radio r) en (x, y) del marco del robot; resto vacío."""
    rr = np.full(N, np.inf)
    for i, a in enumerate(ANG):
        b = a + math.pi if a < 0 else a - math.pi
        c, s = math.cos(b), math.sin(b)
        bb = x * c + y * s
        disc = bb * bb - (x * x + y * y - r * r)
        if disc >= 0 and bb > 0:
            rr[i] = bb - math.sqrt(disc)
    return rr


def ctl(**kw):
    return NV.ControladorV14('nominal', 0.20, 0.5, None, T_BL=NV.T_BL_SWAN, **kw)


# ---------------------------------------------------------------- C1: zona muerta
def c1():
    # (a) lógica con escudo simulado: mismas entradas en las dos llamadas
    orig = NV.ES.escudo
    llamadas = []

    def falso(est, pis, ten, vmed, u, vmax, eps):
        llamadas.append((id(est), id(pis), id(ten), vmed, tuple(u), vmax, eps))
        if len(llamadas) % 2 == 1:
            return 0.03, 0.0, dict(idx=1, intervino=True, margen=0.0)
        return u[0], u[1], dict(idx=0 if FALSO['admite'] else 1, intervino=not FALSO['admite'], margen=0.0)
    FALSO = dict(admite=True)
    NV.ES.escudo = falso
    try:
        for admite, esperado in ((True, 0.05), (False, 0.0)):
            FALSO['admite'] = admite
            llamadas.clear()
            c = ctl(v_min=0.05)
            c.paso(0.0, [scan(0.0, scan_objeto(2.0, 2.0))], (0.0, (0.0, 0.0, 0.0), (0.0, 0.0)), (0.0, (0.0, 0.0, 0.0)), (2.0, 0.0))
            v, w, inf = c.paso(0.1, [scan(0.1, scan_objeto(2.0, 2.0))], (0.1, (0.0, 0.0, 0.0), (0.0, 0.0)), (0.1, (0.0, 0.0, 0.0)),
                               (2.0, 0.0))
            caso('C1 escudo simulado admite=%s -> v=%.2f' % (admite, esperado), abs(v - esperado) < 1e-12, 'v=%.3f llamadas=%d' % (v, len(llamadas)))
            a, b = llamadas[-2], llamadas[-1]
            caso('C1 la 2.ª llamada al escudo usa las mismas entradas salvo v', a[:4] == b[:4] and a[5:] == b[5:] and b[4][0] == 0.05
                 and a[4][1] == b[4][1], str((a[4], b[4])))
            c0 = ctl(v_min=0.0)
            llamadas.clear()
            v0, _, _ = c0.paso(0.1, [scan(0.1, scan_objeto(2.0, 2.0))], (0.1, (0.0, 0.0, 0.0), (0.0, 0.0)), (0.1, (0.0, 0.0, 0.0)), (2.0, 0.0))
            caso('C1 desactivado (v_min = 0): v queda en lo que dio el escudo', abs(v0 - 0.03) < 1e-12 and len(llamadas) == 1, 'v=%.3f' % v0)
    finally:
        NV.ES.escudo = orig
    # (b) con el escudo real: pared delante a distancias entre 0.26 y 0.8 m, robot quieto; con v_min nunca sale 0 < v < v_min, y el
    # candidato (v_min, ω) que se mandó es admisible según el mismo escudo
    malos, subidos, ceros, n = 0, 0, 0, 0
    for rho in np.arange(0.26, 0.80, 0.01):
        c = ctl(v_min=0.05)
        for k in range(8):
            t = 0.1 * k
            v, w, inf = c.paso(t, [scan(t, scan_pared_delante(rho))], (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0)), (3.0, 0.0))
            n += 1
            if 0.0 < v < 0.05 - 1e-12:
                malos += 1
            if inf.get('v_min') == 0.05:
                subidos += 1
                per = inf['per']
                _, _, ic = NV.ES.escudo(per['estructura'], per['pistas'], per['tentativas'], 0.0, (0.05, w), 0.20, NV.ES.EPS_MOVIL)
                if ic['intervino']:
                    malos += 1
            if inf.get('v_min') == 0.0:
                ceros += 1
    caso('C1 pared delante (escudo real): nunca 0 < v < v_min', malos == 0, 'ticks %d, subidos a v_min %d, puestos a 0 %d, malos %d' % (n, subidos, ceros, malos))


# ---------------------------------------------------------------- C2: bloqueo de inversiones en la salida final
def c2():
    def correr(t_inv, modo_w):
        c = ctl(t_inv_final=t_inv)
        k = [0]

        def resolver(al):
            return 0.10, modo_w(k[0] * 0.1), dict(vH=(0.10, 0.0))
        c.n13.resolver = resolver
        sal = []
        for k[0] in range(80):
            t = 0.1 * k[0]
            v, w, inf = c.paso(t, [scan(t, scan_objeto(2.5, 2.5))], (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0)), (3.0, 0.0))
            sal.append((t, w))
        return sal

    def inversiones(sal, T):
        """pares (t1, w1) (t2, w2) con |w| >= Q_W1 de signo contrario y t2 − t1 < T, sin giro >= Q_W1 intermedio... (el último antes)."""
        ult = None
        malos = 0
        for t, w in sal:
            if abs(w) >= NV.PR.Q_W1:
                if ult is not None and math.copysign(1, w) != ult[1] and t - ult[0] < T:
                    malos += 1
                ult = (t, math.copysign(1, w))
        return malos
    zig = lambda t: 0.6 if int(t / 1.0) % 2 == 0 else -0.6      # el modelo pide cambiar de sentido cada 1 s      # noqa: E731
    una = lambda t: 0.6 if t < 1.0 else -0.6                    # un solo cambio de sentido, a t = 1 s                  # noqa: E731
    con, sin = correr(3.0, zig), correr(0.0, zig)
    con1 = correr(3.0, una)
    caso('C2 sin bloqueo (t_inv_final = 0) hay inversiones < 3 s (control)', inversiones(sin, 3.0) > 0, 'inversiones %d' % inversiones(sin, 3.0))
    caso('C2 con t_inv_final = 3: ninguna inversión de giro >= Q_W1 en < 3 s', inversiones(con, 3.0) == 0, 'inversiones %d' % inversiones(con, 3.0))
    giros = [w for _, w in con if abs(w) >= NV.PR.Q_W1]
    caso('C2 sigue girando en el mismo sentido (el bloqueo no anula todo)', len(giros) > 10 and all(g > 0 for g in giros[:5]), 'giros %d' % len(giros))
    t_pos = max(t for t, w in con1 if w >= NV.PR.Q_W1)
    t_neg = min([t for t, w in con1 if w <= -NV.PR.Q_W1] or [math.inf])
    caso('C2 un solo cambio pedido a t = 1 s: el giro contrario pasa >= 3 s después del último giro', t_neg - t_pos >= 3.0 and t_neg < 6.0,
         'último giro + %.1f s, primero − %.1f s' % (t_pos, t_neg))


# ---------------------------------------------------------------- C3: meta ocupada
def c3(meta_ocupada=0.5, obj=(0.55, 0.0), meta=(0.6, 0.0), v_med=0.0, n=60):
    c = ctl(meta_ocupada=meta_ocupada)
    llego_t = None
    for k in range(n):
        t = 0.1 * k
        v, w, inf = c.paso(t, [scan(t, scan_objeto(*obj))], (t, (0.0, 0.0, 0.0), (v_med, 0.0)), (t, (0.0, 0.0, 0.0)), meta)
        if inf['llego'] and llego_t is None:
            llego_t = t
    return c, llego_t, inf


def c3_pruebas():
    c, t, inf = c3()
    caso('C3 pista a 0.05 m de la meta, robot a 0.6 m y quieto: LLEGO_PROXIMIDAD tras >= 2 s', t is not None and 2.0 <= t <= 4.0 and
         inf['llegada_motivo'] == 'LLEGO_PROXIMIDAD' and inf['u'] == (0.0, 0.0), 't=%s motivo=%s' % (t, inf['llegada_motivo']))
    c, t, inf = c3(meta_ocupada=0.0)
    caso('C3 desactivado (0): no declara llegada', t is None, str(t))
    c, t, inf = c3(obj=(0.55, 0.9))
    caso('C3 pista a 0.9 m de la meta (> 0.5): no declara', t is None, str(t))
    c, t, inf = c3(meta=(1.2, 0.0), obj=(1.0, 0.0))
    caso('C3 robot a 1.2 m de la meta (> 0.7): no declara', t is None, str(t))
    c, t, inf = c3(v_med=0.1)
    caso('C3 robot avanzando (rapidez medida 0.1): no declara', t is None, str(t))
    c, t, inf = c3(obj=(5.0, 5.0))
    caso('C3 sin pistas: no declara', t is None and inf['llegada_motivo'] is None, str(t))
    c1_, t, _ = c3()
    caso('C3 contador de mejoras', c1_.n_mejoras['llegada_proximidad'] == 1, str(c1_.n_mejoras))
    # con una submeta (meta_real distinta) se evalúa contra la real
    c = ctl(meta_ocupada=0.5)
    ll = None
    for k in range(60):
        t = 0.1 * k
        v, w, inf = c.paso(t, [scan(t, scan_objeto(0.55, 0.0))], (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0)), (0.0, 0.5),
                           llegada_externa=False, meta_real=(0.6, 0.0))
        if inf['llego'] and ll is None:
            ll = t
    caso('C3 con submeta activa se evalúa contra la meta real', ll is not None and 2.0 <= ll <= 4.0, str(ll))


# ---------------------------------------------------------------- C4: rodeo
def puntos_scan(puntos, n=360):
    """barrido (dict) con ranges a partir de puntos (x, y) en el marco del robot, tf = (0, 0, 0) (marco láser = marco base)."""
    rr = [math.inf] * n
    da = 2 * math.pi / n
    for x, y in puntos:
        a = math.atan2(y, x)
        i = int(round((a + math.pi) / da)) % n
        rr[i] = min(rr[i], math.hypot(x, y))
    return dict(ranges=rr, a0=-math.pi, da=da)


PARED_FONDO = [(3.0 * math.cos(a), 3.0 * math.sin(a)) for a in np.linspace(-math.pi, math.pi, 120, endpoint=False)]


def c4():
    TF = (0.0, 0.0, 0.0)
    meta = (2.0, 0.0)
    # (a) atasco con el lado derecho (y < 0) ocupado: el rodeo sale por la izquierda, a 0.4–0.6 m
    der = [(0.2 + 0.05 * i, -0.45) for i in range(10)]
    sc = puntos_scan(PARED_FONDO + der)
    r = RO.Rodeo(meta)
    sub, ev, t = None, None, 0.0
    while t < 3.9:
        sub, ev = r.paso(t, (0.0, 0.0, 0.0), sc, TF)
        t += 0.1
    caso('C4 3.9 s sin progresar: aún no interviene', sub is None and ev is None, '')
    sub, ev = r.paso(4.0, (0.0, 0.0, 0.0), sc, TF)
    caso('C4 a los 4 s sin progresar: submeta hacia el lado más libre (izquierda), a 0.4–0.6 m',
         ev == 'rodeo' and sub is not None and sub[1] > 0.2 and 0.39 <= math.hypot(*sub) <= 0.61, '%s %s' % (ev, sub))
    # (b) la mitad del tiempo = no progresa: a los 6 s prueba el otro lado
    t = 4.0
    sub2, ev2 = sub, None
    while t < 10.6:
        t += 0.1
        sub2, ev2 = r.paso(t, (0.0, 0.0, 0.0), sc, TF)
        if ev2 is not None:
            break
    caso('C4 sin progreso hacia la submeta a los 6 s: 2.º intento (el otro lado está ocupado: repite el libre)',
         ev2 == 'rodeo' and 6.0 <= t - 4.0 <= 6.3 and r.intentos == 2 and sub2[1] > 0.0, '%s %s t=%.1f' % (ev2, sub2, t))
    # lados libres a ambos: segundo intento = lado contrario
    sc2 = puntos_scan(PARED_FONDO)
    r = RO.Rodeo(meta)
    lados, t, sub = [], 0.0, None
    for _ in range(400):
        sub, ev = r.paso(t, (0.0, 0.0, 0.0), sc2, TF)
        if ev == 'rodeo':
            lados.append(math.copysign(1, sub[1]))
        t += 0.1
    caso('C4 3 intentos como máximo; el 2.º en el lado contrario; luego meta original', len(lados) == 3 and lados[1] == -lados[0] and
         r.agotado and sub is None, str(lados))
    caso('C4 agotado: no vuelve a intervenir', r.paso(t + 50, (0.0, 0.0, 0.0), sc2, TF) == (None, None), '')
    # (c) alcanzar la submeta -> retomar la meta original
    r = RO.Rodeo(meta)
    t = 0.0
    sub = None
    while sub is None and t < 6:
        sub, ev = r.paso(t, (0.0, 0.0, 0.0), sc2, TF)
        t += 0.1
    sub_, ev = r.paso(t, (sub[0], sub[1], 0.0), sc2, TF)
    caso('C4 submeta alcanzada: retoma la meta original', sub_ is None and ev == 'retomar_meta' and r.intentos == 1, str(ev))
    # (d) avanzar >= 5 cm en 4 s no es atasco; menos sí
    for vel, esperado in ((0.02, False), (0.005, True)):
        r = RO.Rodeo(meta)
        disparo = False
        for k in range(200):
            t = 0.1 * k
            s_, e_ = r.paso(t, (vel * t, 0.0, 0.0), sc2, TF)
            disparo = disparo or e_ == 'rodeo'
        caso('C4 avance %.3f m/s -> atasco=%s' % (vel, esperado), disparo == esperado, str(disparo))
    # (e) oscilando (se mueve pero no se acerca) también cuenta como no-progreso
    r = RO.Rodeo(meta)
    disparo = False
    for k in range(100):
        t = 0.1 * k
        s_, e_ = r.paso(t, (0.1 * math.sin(2 * t), 0.08 * math.cos(2 * t), 0.3), sc2, TF)
        disparo = disparo or e_ == 'rodeo'
    caso('C4 oscilar sin acercarse (no sólo inmovilidad) dispara el rodeo', disparo, '')
    # (e2) rodear un obstáculo (se aleja de la meta pero se desplaza mucho) NO es atasco; con extension_max=None sí (pedido literal)
    for ext, esperado in ((RO.EXTENSION_MAX, False), (None, True)):
        r = RO.Rodeo(meta, extension_max=ext)
        disparo = False
        for k in range(150):
            t = 0.1 * k
            ang = 0.25 * t
            s_, e_ = r.paso(t, (0.6 * math.cos(ang) - 0.6, 0.6 * math.sin(ang), 0.3), sc2, TF)       # arco de ~0.1 m/s
            disparo = disparo or e_ == 'rodeo'
        caso('C4 rodear (se aleja de la meta pero se desplaza) con extension_max=%s -> atasco=%s' % (ext, esperado), disparo == esperado, str(disparo))
    # (f) cerca de la meta no interviene
    r = RO.Rodeo(meta)
    disparo = any(r.paso(0.1 * k, (1.9, 0.0, 0.0), sc2, TF)[1] for k in range(100))
    caso('C4 a < 0.18 m de la meta no interviene', not disparo, '')
    # (g) sin opción (rodeado): no inventa submeta, consume intento
    cerco = [(0.45 * math.cos(a), 0.45 * math.sin(a)) for a in np.linspace(-math.pi, math.pi, 90, endpoint=False)]
    r = RO.Rodeo(meta)
    evs = [r.paso(0.1 * k, (0.0, 0.0, 0.0), puntos_scan(PARED_FONDO + cerco), TF) for k in range(60)]
    caso('C4 rodeado por todos lados: sin_opcion y sin submeta', any(e == 'sin_opcion' for _, e in evs) and all(s is None for s, _ in evs),
         str([e for _, e in evs if e]))
    # (h) la submeta respeta los límites de la arena
    r = RO.Rodeo(meta, limites=(-1.7, 1.7, -0.3, 0.3))
    sub = None
    for k in range(60):
        s_, e_ = r.paso(0.1 * k, (0.0, 0.0, 0.0), sc2, TF)
        sub = s_ or sub
    caso('C4 la submeta cae dentro de los límites (|y| <= 0.3)', sub is None or abs(sub[1]) <= 0.3 + 1e-9, str(sub))
    # (i) rumbo del robot distinto del de la meta: la dirección se pasa al marco del robot
    r = RO.Rodeo((0.0, 2.0))
    der = [(0.0 - 0.45, 0.2 + 0.05 * i) for i in range(10)]     # puntos en el marco del robot (yaw = 90°): lado «derecho» de la meta = +x mundo
    sc3 = puntos_scan(PARED_FONDO + [(0.2 + 0.05 * i, 0.45) for i in range(10)])   # marco robot (yaw 90°): +y robot = −x mundo
    sub = None
    for k in range(60):
        s_, e_ = r.paso(0.1 * k, (0.0, 0.0, math.pi / 2), sc3, TF)
        sub = s_ or sub
    caso('C4 con yaw 90°: elige el lado libre en el marco del mundo (x > 0; el ocupado es −x)', sub is not None and sub[0] > 0.2, str(sub))


# ---------------------------------------------------------------- opciones de la línea de órdenes
def args_por_defecto():
    cod = ('import json,sys; sys.path.insert(0, %r); from despliegue_v14 import controlador_v14 as CV; '
           'a = CV.parse_args(sys.argv[1:]); print(json.dumps(dict(p=a.paquete, rodeo=a.rodeo, vmin=a.v_min, tinv=a.t_inv_final, mo=a.meta_ocupada)))'
           % str(RAIZ))
    base = ['--robot', 'robot3', '--puerto', '47813', '--meta', '1,0', '--cuerpo-ot', '17', '--desfase-rumbo', '0.1', '--puerto-ot', '47913']

    def correr(extra, env_paq=None):
        env = {k: v for k, v in os.environ.items() if k != 'V14_PAQUETE'}
        if env_paq:
            env['V14_PAQUETE'] = env_paq
        p = subprocess.run([sys.executable, '-c', cod] + base + extra, cwd=str(RAIZ), env=env, capture_output=True, text=True)
        return p.returncode, (json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else p.stderr[-300:])
    rc, d = correr([])
    caso('args: por defecto v13b y todas las mejoras apagadas', rc == 0 and d == dict(p='v13b', rodeo=False, vmin=0.0, tinv=0.0, mo=0.0), str(d))
    rc, d = correr(['--paquete', 'v14r'])
    caso('args: --paquete v14r activa C1–C4', rc == 0 and d == dict(p='v14r', rodeo=True, vmin=0.05, tinv=3.0, mo=0.5), str(d))
    rc, d = correr(['--paquete', 'v14r', '--sin-mejoras'])
    caso('args: --paquete v14r --sin-mejoras las apaga', rc == 0 and d == dict(p='v14r', rodeo=False, vmin=0.0, tinv=0.0, mo=0.0), str(d))
    rc, d = correr(['--paquete', 'v14r', '--no-rodeo', '--v-min', '0.04'])
    caso('args: se desactivan una a una (--no-rodeo, --v-min 0.04)', rc == 0 and d['rodeo'] is False and d['vmin'] == 0.04 and d['tinv'] == 3.0, str(d))
    rc, d = correr([], env_paq='v14r')
    caso('args: V14_PAQUETE=v14r equivale a --paquete v14r', rc == 0 and d['p'] == 'v14r' and d['vmin'] == 0.05, str(d))
    rc, d = correr(['--paquete', 'v13b'], env_paq='v14r')
    caso('args: --paquete contradice V14_PAQUETE -> error', rc != 0, str(d)[-80:])


def main():
    c1()
    c2()
    c3_pruebas()
    c4()
    args_por_defecto()
    n_ok = sum(ok for _, ok in RES)
    print('PRUEBAS MEJORAS (paquete %s) %d/%d OK' % (NV.PAQUETE, n_ok, len(RES)))
    return 0 if n_ok == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
