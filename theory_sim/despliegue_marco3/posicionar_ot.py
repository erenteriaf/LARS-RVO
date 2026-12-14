#!/usr/bin/env python3
"""[2026-12-11, §133 operación] Posicionador por OptiTrack: «girar en el sitio, luego avanzar recto». MUEVE MOTORES.

Por qué: `serie133 posicionar` (despliegue_v15.serie_correr) traslada con el planificador nominal a bordo si el robot está a > 0.35 m
y sólo afina con ir_a si queda a ≤ 0.40 m; un robot que queda en medio (r4 a 0.43 m, 19:05) no se vuelve a mover. Además r4 no gira a la
derecha mientras avanza (zona muerta de su motor, §132), justo lo que hace el nominal. Aquí el lazo es en la laptop con OptiTrack
(misma pose y calibración que `estado`) y el robot sólo recibe dos tipos de mando, que todos los robots ejecutan bien:
  GIRO   v = 0,           |ω| 0.9–1.2 rad/s hacia el rumbo al objetivo (sentido más corto)
  AVANCE v = 0.08–0.15,   ω = 0 (recto); si el rumbo al objetivo se va > 20° (35° a < 0.15 m) vuelve a GIRO
Rumbo final libre (§132/§133). Un robot a la vez, del más lejano al más cercano. A bordo corre `despliegue_marco3.puente_mando`
(sesión normal con el relevo: vigilante 0.35 s, corte por LIDAR frontal < 0.25 m, sólo v ≥ 0).
Seguridad en la laptop: OT viejo (> 0.3 s) ⇒ (0, 0); otro robot a < 0.35 m del punto 0.15 m adelante ⇒ no avanza; sin progreso de 2 cm
en 6 s ⇒ abandona ese robot; 45 s máximo por robot. No toca planificador, marco, análisis ni nada hasheado.

  export SWAN_RED=orin SWAN_SESION=sesion_20261211      (desde theory_sim)
  .venv-rl/bin/python -m despliegue_marco3.posicionar_ot ida|regreso [--robots 4] [--tol 0.10]
  .venv-rl/bin/python -m despliegue_marco3.posicionar_ot ida --simular     # sin robots: unicíclo con la zona muerta de r4
"""
import argparse
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
if os.environ.get('SWAN_RED', '').lower() == 'orin':
    os.environ.pop('SWAN_DIRECTO', None)

V_MIN, V_MAX, W_MIN, W_MAX = 0.08, 0.15, 0.9, 1.2
E_GIRO, E_SALIR_GIRO, E_GIRO_CERCA = math.radians(20), math.radians(8), math.radians(35)
D_CERCA, R_OTRO, ADELANTE = 0.15, 0.35, 0.15
T_MAX, T_ATASCO, D_PROGRESO = 30.0, 6.0, 0.02


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def ley(pose, meta, fase):
    """(v, ω, fase nueva) para pose (x, y, θ rad) y meta (x, y)."""
    dx, dy = meta[0] - pose[0], meta[1] - pose[1]
    d = math.hypot(dx, dy)
    e = wrap(math.atan2(dy, dx) - pose[2])
    lim = E_GIRO_CERCA if d < D_CERCA else E_GIRO
    if fase == 'AVANCE' and abs(e) > lim:
        fase = 'GIRO'
    if fase == 'GIRO' and abs(e) < E_SALIR_GIRO:
        fase = 'AVANCE'
    if fase == 'GIRO':
        return 0.0, math.copysign(min(W_MAX, max(W_MIN, 2.5 * abs(e))), e), fase
    return min(V_MAX, max(V_MIN, 0.6 * d)), 0.0, fase


class Puente:
    """sesión de mando a bordo por ssh (despliegue_marco3.puente_mando)."""

    def __init__(self, r):
        rssh = str(RAIZ / 'despliegue_abordo' / 'rssh.sh')
        cmd = ("docker exec -i v14a bash -c 'cd /ts && exec /opt/v14/bin/python -u -m despliegue_marco3.puente_mando "
               "--robot robot%d --puerto %d'" % (r, 47810 + r))
        self.p = subprocess.Popen([rssh, 'r%d' % r, cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, bufsize=1)
        self.lineas, self.armado = [], threading.Event()
        threading.Thread(target=self._leer, daemon=True).start()

    def _leer(self):
        for ln in self.p.stdout:
            ln = ln.rstrip()
            self.lineas.append(ln)
            if ln.startswith('ARMADO'):
                self.armado.set()

    def mando(self, v, w):
        try:
            self.p.stdin.write('%.3f %.3f\n' % (v, w))
            self.p.stdin.flush()
            return True
        except (BrokenPipeError, OSError):
            return False

    def cerrar(self):
        try:
            self.p.stdin.write('fin\n')
            self.p.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        try:
            self.p.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.p.kill()
        return [x for x in self.lineas if x.startswith(('FIN', 'LISTO', 'error'))]


class OT:
    """poses de OptiTrack con la calibración de la sesión (igual que `serie133 estado`)."""

    def __init__(self):
        from comparadores import posicionar_cmp as PC
        self.SC = PC.SC
        self.flujo = self.SC.SUP.FlujoCSV(self.SC.SUP.CSV_OT)

    def poses(self):
        self.flujo.leer()
        fr = self.flujo.ultimo or {}
        out = {}
        for r in self.SC.ROBOTS:
            b = self.SC.SUP.CAL[r][0]
            if b not in fr or int(fr[b]['valido']) != 1 or time.monotonic() - float(fr[b]['mono']) > 0.3:
                out[r] = None
                continue
            x, y, th, _ = self.SC.LA.pose_ot(fr[b], r)
            out[r] = (x, y, th)
        return out


class Simulado:
    """unicíclo con la zona muerta medida en r4 (§132): con v > 0 y ω < 0 avanza poco y no gira; giro horario puro al 55 %."""

    def __init__(self, poses):
        self.P = {r: list(p) for r, p in poses.items()}
        self.cmd = {r: (0.0, 0.0) for r in poses}

    def paso(self, dt):
        for r, (v, w) in self.cmd.items():
            x, y, th = self.P[r]
            if r == 4 and w < 0:
                v, w = (0.3 * v, 0.0) if v > 0 else (0.0, 0.55 * w)
            self.P[r] = [x + v * math.cos(th) * dt, y + v * math.sin(th) * dt, wrap(th + w * dt)]

    def poses(self):
        return {r: tuple(p) for r, p in self.P.items()}


def llevar(r, meta, fuente, puente, tol, out, reloj=time.monotonic, dormir=time.sleep):
    fase, t0 = 'GIRO', reloj()
    mejor_d, mejor_e, t_mejor = math.inf, math.inf, t0
    nxt = t0
    while True:
        now = reloj()
        P = fuente.poses()
        p = P.get(r)
        if p is None:
            puente.mando(0.0, 0.0)
            if now - t0 > T_MAX:
                return False, 'sin OptiTrack'
        else:
            d = math.hypot(meta[0] - p[0], meta[1] - p[1])
            e = abs(wrap(math.atan2(meta[1] - p[1], meta[0] - p[0]) - p[2]))
            if d <= tol:
                puente.mando(0.0, 0.0)
                return True, 'Δ %.3f m en %.1f s' % (d, now - t0)
            # progreso: baja la distancia (avance) o baja el error de rumbo (giro)
            if d < mejor_d - D_PROGRESO or e < mejor_e - math.radians(5):
                t_mejor = now
            mejor_d, mejor_e = min(mejor_d, d), min(mejor_e, e)
            if fase == 'AVANCE' and e > mejor_e + math.radians(15):
                mejor_e = e                                  # al volver a GIRO el error de rumbo sube: se reinicia su mínimo
            if now - t_mejor > T_ATASCO:
                puente.mando(0.0, 0.0)
                return False, 'sin progreso %.0f s (Δ %.3f m)' % (T_ATASCO, d)
            if now - t0 > T_MAX:
                puente.mando(0.0, 0.0)
                return False, 'tiempo agotado (Δ %.3f m)' % d
            previa = fase
            v, w, fase = ley(p, meta, fase)
            if fase == 'GIRO' and previa != 'GIRO':          # nueva maniobra de giro (p. ej. se pasó): su progreso cuenta de nuevo
                mejor_e, t_mejor = math.inf, now
            if v > 0:
                ax, ay = p[0] + ADELANTE * math.cos(p[2]), p[1] + ADELANTE * math.sin(p[2])
                if any(q is not None and k != r and math.hypot(q[0] - ax, q[1] - ay) < R_OTRO for k, q in P.items()):
                    v = 0.0
            if not puente.mando(v, w):
                return False, 'puente caído'
        nxt += 0.1
        dormir(max(0.0, nxt - reloj()))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('sentido', choices=('ida', 'regreso'))
    ap.add_argument('--robots', type=int, nargs='*', default=None)
    ap.add_argument('--tol', type=float, default=0.10)
    ap.add_argument('--simular', action='store_true')
    ap.add_argument('--paralelo', action='store_true')
    a = ap.parse_args(argv)
    out = lambda s: print(s, flush=True)   # noqa: E731
    from comparadores import corrida as C
    metas = {r: tuple(xy) for r, xy in C.salidas(a.sentido).items()}
    reloj, dormir = time.monotonic, time.sleep
    if a.simular:
        ini = {1: (0.6, -0.6, 0.0), 2: (-1.10, -0.93, math.pi), 3: (0.5, 0.5, 0.3), 4: (-0.67, 1.14, math.radians(-72))}
        fuente = Simulado({r: ini[r] for r in metas})
        T = [0.0]

        def reloj():
            return T[0]

        def dormir(dt):
            n = max(1, int(round(dt / 0.01)))
            for _ in range(n):
                fuente.paso(dt / n)
            T[0] += dt

        class PS:                                            # puente simulado
            def __init__(self, r): self.r = r
            def mando(self, v, w): fuente.cmd[self.r] = (v, w); return True
            def cerrar(self): fuente.cmd[self.r] = (0.0, 0.0); return ['FIN simulado']
        hacer_puente = PS
    else:
        fuente = OT()
        hacer_puente = Puente
    P = fuente.poses()
    pend = []
    for r, m in metas.items():
        if a.robots and r not in a.robots:
            continue
        if P.get(r) is None:
            out('r%d: SIN OptiTrack, no se mueve' % r)
            continue
        d = math.hypot(m[0] - P[r][0], m[1] - P[r][1])
        out('r%d: pos (%+.2f, %+.2f, %+4.0f°) meta (%+.2f, %+.2f) Δ %.3f m%s' % (r, P[r][0], P[r][1], math.degrees(P[r][2]), m[0], m[1], d,
                                                                              '' if d > a.tol else '  OK'))
        if d > a.tol:
            pend.append((d, r))
    ok_todos = [True]

    def uno(r, d, fuente_r):
        out('== r%d: GIRO+AVANCE hacia (%+.2f, %+.2f), Δ %.3f m' % (r, metas[r][0], metas[r][1], d))
        pu = hacer_puente(r)
        if not a.simular and not pu.armado.wait(25):
            out('r%d: el puente no armó: %s' % (r, ' | '.join(pu.cerrar() + pu.lineas[-3:])))
            ok_todos[0] = False
            return
        try:
            ok, txt = llevar(r, metas[r], fuente_r, pu, a.tol, out, reloj, dormir)
        finally:
            fin = pu.cerrar()
        out('r%d: %s %s  [%s]' % (r, 'LLEGO' if ok else 'NO LLEGO', txt, ' | '.join(fin)))
        if not ok:
            ok_todos[0] = False
    if a.paralelo and not a.simular:                     # [11-dic ~20:05] los 4 a la vez (cada hilo con su lector de OT)
        hilos = [threading.Thread(target=uno, args=(r, d, OT())) for d, r in pend]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
    else:
        for d, r in sorted(pend, reverse=True):
            uno(r, d, fuente)
    ok_todos = ok_todos[0]
    P = fuente.poses()
    for r, m in metas.items():
        if P.get(r):
            out('final r%d: Δ %.3f m' % (r, math.hypot(m[0] - P[r][0], m[1] - P[r][1])))
    return 0 if ok_todos else 1


if __name__ == '__main__':
    sys.exit(main())
