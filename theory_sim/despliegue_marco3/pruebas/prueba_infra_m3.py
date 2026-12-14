"""[findings §AAAAAA-133, B2] Pruebas sin robots de los arreglos de infraestructura del paquete 3 (criterio exacto en cada una).

  T-I1  agenda: con ticks de 105 ms (como BBPSO_A a bordo) la agenda del paquete 2 da periodo 200 ms; la de m3 da 105 ms. Con ticks
        de 40 ms ambas dan 100 ms (los brazos rápidos no cambian). Reloj simulado (sin dormir de verdad).
  T-I2  pose: odometría o corrección ICP selladas 0–50 ms después de `ahora` -> pose (antes None); > 50 ms o edad > 0.30 s -> None,
        igual que antes; con sello anterior a `ahora` el resultado es idéntico al original.
  T-I3  vigía: mando (0.144, 0.547) con odometría 0 -> aviso a 3 s y alto a 8 s; con odometría que se mueve o mando 0 -> nada.
  T-I6  barrera del lanzador: GO a todos (en paralelo) sólo cuando todos los .out tienen LISTO_GO; si falta uno, no hay GO.
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco3.pruebas.prueba_infra_m3
"""
import math
import sys
import types

import numpy as np

from despliegue_marco3 import abordo_m3 as A3


class _Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.t += max(0.0, s)


class _C:
    def __init__(self, reloj, dur, n):
        self.reloj, self.dur, self.n = reloj, dur, n
        self.inicios = []
        self.estado, self.motivo, self.t_llego = 'ARMADO', '', None

    def tick(self):
        self.inicios.append(self.reloj.t)
        self.reloj.t += self.dur
        if len(self.inicios) >= self.n:
            self.estado, self.motivo = 'ALTO', 'fin de prueba'
        return None, None

    def out(self, *_):
        pass

    def estado_linea(self, *_):
        return ''


def _bucle_p2(c, reloj, n):
    """agenda de despliegue_marco/controlador_marco.main (copiada sólo para la prueba)."""
    nxt = reloj()
    while True:
        c.tick()
        now = reloj()
        if c.estado == 'ALTO':
            return
        nxt += 0.1
        if now > nxt:
            nxt += (int((now - nxt) / 0.1) + 1) * 0.1
        reloj.dormir(max(0.0, nxt - reloj()))


def t_i1():
    a = types.SimpleNamespace(hasta_llegar=True, duracion=90, seguir_al_llegar=False)
    ok = True
    for dur, esperado_p2, esperado_m3 in ((0.105, 0.200, 0.105), (0.040, 0.100, 0.100), (0.095, 0.100, 0.100), (0.160, 0.200, 0.160)):
        r = _Reloj()
        c = _C(r, dur, 50)
        _bucle_p2(c, r, 50)
        p2 = float(np.median(np.diff(c.inicios)))
        r = _Reloj()
        c = _C(r, dur, 50)
        A3.bucle(c, a, reloj=r, dormir=r.dormir)
        m3 = float(np.median(np.diff(c.inicios)))
        bien = abs(p2 - esperado_p2) < 1e-9 and abs(m3 - esperado_m3) < 1e-9
        ok &= bien
        print('T-I1 tick %3.0f ms: periodo paquete 2 %.0f ms, paquete 3 %.0f ms  %s' % (dur * 1e3, p2 * 1e3, m3 * 1e3, 'OK' if bien else 'FALLA'))
    return ok


class _Fuente:
    """misma regla que arena_loc/mapa_icp.FuenteMapa.pose (sin ICP)."""

    def __init__(self, t_corr):
        self.ultima_correccion = t_corr
        self.edad_max = 0.5
        self.odom_ref = (0.0, 0.0, 0.0)

    def pose(self, ahora, odom):
        if self.odom_ref is None or not 0 <= ahora - self.ultima_correccion <= self.edad_max:
            return None
        if not 0 <= ahora - odom[0] <= .30:
            return None
        return (odom[0], tuple(odom[1]))


def t_i2():
    ok = True
    casos = [  # (t_odom - ahora, t_corr - ahora, esperado_original, esperado_m3)
        (-0.05, -0.08, True, True), (+0.02, -0.08, False, True), (+0.049, -0.08, False, True), (+0.06, -0.08, False, False),
        (-0.35, -0.08, False, False), (-0.05, +0.03, False, True), (-0.05, +0.07, False, False), (-0.05, -0.6, False, False)]
    for do, dc, e0, e3 in casos:
        ahora = 50.0
        f0 = _Fuente(ahora + dc)
        f3 = A3.tolerar_futuro(_Fuente(ahora + dc))
        odom = (ahora + do, (1.0, 2.0, 0.3), (0.0, 0.0))
        r0, r3 = f0.pose(ahora, odom) is not None, f3.pose(ahora, odom) is not None
        mismo = (f0.pose(ahora, odom) == f3.pose(ahora, odom)) if (do <= 0 and dc <= 0) else True
        bien = r0 == e0 and r3 == e3 and mismo
        ok &= bien
        print('T-I2 odom %+5.0f ms, ICP %+5.0f ms: original %-5s m3 %-5s  %s' % (do * 1e3, dc * 1e3, r0, r3, 'OK' if bien else 'FALLA'))
    return ok


def t_i3():
    ok = True
    for nombre, env, vw, armado, esperado in (('motor muerto', (0.144, 0.547), (0.0, 0.0), True, ('aviso', 3.0, 'alto', 8.0)),
                                              ('giro muerto', (0.0, 1.2), (0.0, 0.01), True, ('aviso', 3.0, 'alto', 8.0)),
                                              ('se mueve', (0.144, 0.547), (0.09, 0.6), True, ()),
                                              ('mando chico', (0.05, 0.3), (0.0, 0.0), True, ()),
                                              ('no armado', (0.144, 0.547), (0.0, 0.0), False, ())):
        v = A3.Vigia()
        evs = []
        for k in range(100):
            t = 0.1 * k
            e = v.paso(t, armado, env, vw)
            if e and (not evs or evs[-2] != e):
                evs += [e, round(t, 1)]
        bien = tuple(evs) == esperado
        ok &= bien
        print('T-I3 %-13s -> %s  %s' % (nombre, evs, 'OK' if bien else 'FALLA'))
    v = A3.Vigia()                                        # se reinicia si vuelve a moverse
    evs = [v.paso(0.1 * k, True, (0.144, 0.5), (0.0, 0.0) if k % 25 else (0.1, 0.5)) for k in range(200)]
    bien = 'alto' not in evs
    ok &= bien
    print('T-I3 intermitente (se mueve cada 2.5 s) -> sin alto: %s  %s' % (bien, 'OK' if bien else 'FALLA'))
    return ok


def t_i6():
    import tempfile
    import threading
    import time
    from pathlib import Path
    from despliegue_marco3 import lanzar_m3 as LM
    d = Path(tempfile.mkdtemp())
    for r in (2, 3, 4):
        (d / ('t_r%d.out' % r)).write_text('arrancando\n')
    llamadas = []

    def ssh(r, cmd, timeout=None):
        llamadas.append((r, cmd))
        return types.SimpleNamespace(stdout='GO ok')

    def escribir():
        for r, s in ((2, 0.3), (4, 0.3), (3, 0.9)):
            time.sleep(s)
            with open(d / ('t_r%d.out' % r), 'a') as f:
                f.write('[robot%d] LISTO_GO robot%d\n' % (r, r))
    threading.Thread(target=escribir).start()
    reg = LM.barrera('t', [2, 3, 4], d, salida=lambda *_: None, ssh=ssh, espera=5, paso=0.05)
    ok1 = reg['go'] and sorted(c[0] for c in llamadas) == [2, 3, 4] and all(' go GO_t' in c[1] for c in llamadas) and \
        max(reg['listos_s'].values()) >= 1.0
    llamadas.clear()
    (d / 't2_r2.out').write_text('LISTO_GO\n')
    (d / 't2_r3.out').write_text('nada\n')
    reg2 = LM.barrera('t2', [2, 3], d, salida=lambda *_: None, ssh=ssh, espera=0.5, paso=0.05)
    ok2 = (not reg2['go']) and reg2['faltan'] == [3] and not llamadas
    print('T-I6 todos listos -> GO a los 3: %s; falta r3 -> sin GO: %s' % ('OK' if ok1 else 'FALLA', 'OK' if ok2 else 'FALLA'))
    return ok1 and ok2


def main():
    r = [t_i1(), t_i2(), t_i3(), t_i6()]
    print('PRUEBAS INFRA m3:', 'OK' if all(r) else 'FALLA', r)
    return 0 if all(r) else 1


if __name__ == '__main__':
    sys.exit(main())
