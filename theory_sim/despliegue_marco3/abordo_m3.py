#!/usr/bin/env python3
"""[findings §AAAAAA-133] Controlador A BORDO del paquete 3. Es `despliegue_marco/post148/abordo_b12.py` → `controlador_marco.py`
(se IMPORTAN, no se copian: mismo núcleo, capas, relevo, sello al final del cálculo, guarda de edad, armado, ALTO, registro) con:

  B1  brazos X_0 (comparadores re-ajustados en M0, `conf_abordo_m3.json`), construidos EXACTAMENTE como la simulación
      (`despliegue_marco3/sim/ajuste_m0.py` → b12.kw_adaptador / b12.PRr); los X_A de §130 siguen registrados por abordo_b12.
  I1  agenda del lazo: si un tick termina tarde, el siguiente empieza YA y la rejilla se re-ancla (nunca se salta un hueco de 100 ms
      entero, que es lo que dejaba a BBPSO_A en 200 ms). Se registra el periodo real de cada tick.
  I2  odometría (o corrección ICP) sellada hasta 50 ms DESPUÉS del inicio del tick: se acepta (es el dato más fresco). Antes la pose se
      descartaba y la ventana de LISTO se reiniciaba (r3, BBPSO_A_MN_1: 15 s de retraso al armar).
  I3  vigía de actuación: mando |v| ≥ 0.08 o |ω| ≥ 0.6 durante 3 s seguidos con odometría |v| < 0.01 y |ω| < 0.05 → evento
      `actuacion_muerta`; a los 8 s seguidos → ALTO de ese robot (r4 en BBPSO_A_MN_4, r1 sin batería).
  I6  barrera de arranque (`--esperar-go RUTA`): el robot queda LISTO sin armar hasta que aparece el archivo GO, que lanzar_m3.py crea
      en todos los robots a la vez cuando todos imprimieron LISTO_GO (r3 arrancó su proceso 6 s tarde en tres corridas de §132).
Ninguno toca el planificador ni las capas: el mando de cada tick es el mismo que daría controlador_marco con las mismas entradas.

Laptop:   .venv-rl/bin/python -m despliegue_marco3.abordo_m3 --generar        (tras la etapa 2 de M0; escribe conf + manifiesto)
A bordo:  python -m despliegue_marco3.abordo_m3 --planificador ORCA_0 --marco M0 [args de controlador_marco]
"""
import hashlib
import json
import math
import os
import signal
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

CONF = AQUI / 'conf_abordo_m3.json'
MANIFIESTO = AQUI / 'manifiesto_m3.json'
METODO = {'ORCA': 'orca', 'AVOCADO': 'avocado', 'BBPSO': 'bbpso'}
BRAZOS_0 = {'ORCA_0': 'ORCA', 'AVOCADO_0': 'AVOCADO', 'BBPSO_0': 'BBPSO'}

PERIODO = 0.1              # s (DC de la simulación)
TOL_FUTURO = 0.05          # s: I2
VIGIA_V, VIGIA_W = 0.08, 0.6           # I3: mando «claramente distinto de cero»
VIGIA_ODOM_V, VIGIA_ODOM_W = 0.01, 0.05
VIGIA_AVISO, VIGIA_ALTO = 3.0, 8.0     # s seguidos


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cargar():
    return json.loads(CONF.read_text()) if CONF.exists() else dict(brazos={}, fuente=None)


def integridad():
    if not MANIFIESTO.exists() or not CONF.exists():
        return ['falta despliegue_marco3/%s o %s' % (MANIFIESTO.name, CONF.name)]
    ref = json.loads(MANIFIESTO.read_text())
    act = {'abordo_m3.py': sha(AQUI / 'abordo_m3.py'), 'conf_abordo_m3.json': sha(CONF)}
    return ['despliegue_marco3/%s distinto del manifiesto' % f for f in act if ref.get(f) != act[f]]


def instalar():
    """registra los X_A (abordo_b12) y los X_0 (este paquete) en el núcleo congelado (idempotente)."""
    from despliegue_marco.post148 import abordo_b12 as AB
    from despliegue_marco import marco as MA
    AB.instalar()
    if getattr(MA, '_abordo_m3', False):
        return
    conf = cargar()['brazos']
    anterior = MA.crear_planificador

    def crear_planificador(planificador, v_max, sigma, id_robot=0, semilla=0):
        if planificador in conf:
            from comparadores.adaptador import AdaptadorComparador
            m, kw, r = AB.kw_adaptador(conf[planificador]['metodo'], conf[planificador]['conf'])
            return AdaptadorComparador(m, AB.PRr(r), v_max, sigma=sigma, id_robot=id_robot, semilla=semilla, **kw)
        return anterior(planificador, v_max, sigma, id_robot, semilla)

    MA.crear_planificador = crear_planificador
    MA.PLANIFICADORES = tuple(MA.PLANIFICADORES) + tuple(b for b in conf if b not in MA.PLANIFICADORES)
    MA.COMPARADORES = dict(MA.COMPARADORES, **{b: (METODO[c['metodo']], 'ajustado_m0') for b, c in conf.items()})
    MA._abordo_m3 = True


# ------------------------------------------------------------------------------------------------ I2
def tolerar_futuro(fuente):
    """envuelve fuente.pose(ahora, odom): si la odometría o la última corrección ICP están selladas hasta TOL_FUTURO después de
    `ahora` (llegaron durante el tick), se evalúa en ese instante; el resto del criterio no cambia."""
    if fuente is None or getattr(fuente, '_m3_futuro', False):
        return fuente
    orig = fuente.pose
    fuente.n_futuro = 0

    def pose(ahora, odom):
        ult = getattr(fuente, 'ultima_correccion', -math.inf)
        exc = max(float(odom[0]) if odom is not None else -math.inf, ult if math.isfinite(ult) else -math.inf) - ahora
        if 0.0 < exc <= TOL_FUTURO:
            fuente.n_futuro += 1
            ahora = ahora + exc
        return orig(ahora, odom)

    fuente.pose = pose
    fuente._m3_futuro = True
    return fuente


# ------------------------------------------------------------------------------------------------ I3
class Vigia:
    def __init__(self):
        self.desde = None
        self.avisado = False
        self.n_aviso = 0

    def paso(self, t, armado, enviado, vw):
        """devuelve None | 'aviso' | 'alto'."""
        malo = (armado and enviado is not None and vw is not None and
                (abs(enviado[0]) >= VIGIA_V or abs(enviado[1]) >= VIGIA_W) and
                abs(vw[0]) < VIGIA_ODOM_V and abs(vw[1]) < VIGIA_ODOM_W)
        if not malo:
            self.desde, self.avisado = None, False
            return None
        if self.desde is None:
            self.desde = t
        dur = t - self.desde
        if dur >= VIGIA_ALTO:
            return 'alto'
        if dur >= VIGIA_AVISO and not self.avisado:
            self.avisado = True
            self.n_aviso += 1
            return 'aviso'
        return None


def clase_m3(base, datos):
    class ControladorM3(base):
        def __init__(self, a, *args):
            super().__init__(a, *args)
            tolerar_futuro(self.fuente_arena)
            self.vigia = Vigia()
            self._ult = None
            self.t_tick_ant = None
            self.cont_m3 = dict(ticks=0, periodo_max=0.0, periodos_gt_150=0, futuro=0, aviso_actuacion=0)
            self.go = getattr(a, 'esperar_go', None) if not a.solo_observar else None
            self.listo_go_desde = None
            self.t_go = None
            if self.go:
                a.solo_observar = True                    # sólo bloquea el armado (controlador_v15: compuerta '--solo-observar')
            c = datos['brazos'].get(a.planificador)
            self.log.write('evento', t=round(time.monotonic(), 4), que='m3', planificador=a.planificador, marco=a.marco, conf=c,
                           fuente=datos.get('fuente'), hashes_m3={'abordo_m3.py': sha(AQUI / 'abordo_m3.py'),
                                                                   'conf_abordo_m3.json': sha(CONF) if CONF.exists() else None},
                           agenda='re-ancla', tol_futuro=TOL_FUTURO,
                           vigia=dict(v=VIGIA_V, w=VIGIA_W, odom_v=VIGIA_ODOM_V, odom_w=VIGIA_ODOM_W, aviso=VIGIA_AVISO, alto=VIGIA_ALTO))

        def _registrar(self, t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar):
            r = super()._registrar(t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar)
            self._ult = (t0, None if odom is None else odom[2], enviado)
            return r

        def tick(self):
            t0 = time.monotonic()
            periodo = None if self.t_tick_ant is None else t0 - self.t_tick_ant
            self.t_tick_ant = t0
            self._ult = None
            r = super().tick()
            self._barrera(t0, r)
            self.cont_m3['ticks'] += 1
            if periodo is not None:
                self.cont_m3['periodo_max'] = max(self.cont_m3['periodo_max'], periodo)
                self.cont_m3['periodos_gt_150'] += int(periodo > 0.150)
            if self.fuente_arena is not None:
                self.cont_m3['futuro'] = getattr(self.fuente_arena, 'n_futuro', 0)
            self.log.write('m3_tick', t=round(t0, 4), periodo=None if periodo is None else round(periodo, 5))
            if self._ult is not None:
                t, vw, env = self._ult
                ev = self.vigia.paso(t, self.estado == 'ARMADO', env, vw)
                if ev == 'aviso':
                    self.cont_m3['aviso_actuacion'] += 1
                    self.log.write('evento', t=round(t, 4), que='actuacion_muerta', enviado=list(env), vw=list(vw), s=VIGIA_AVISO)
                    self.out('AVISO: actuación muerta %.0f s (mando %s, odometría %s)' % (VIGIA_AVISO, env, vw))
                elif ev == 'alto':
                    self.log.write('evento', t=round(t, 4), que='actuacion_muerta_alto', s=VIGIA_ALTO)
                    self.pedir_alto('actuación muerta %.0f s (fallo de hardware: mando sin movimiento)' % VIGIA_ALTO)
            return r

        def _barrera(self, t0, r):
            if not self.go or self.t_go is not None:
                return
            mot = r[1] if isinstance(r, tuple) and len(r) > 1 else None
            if self.estado == 'NO_LISTO' and mot == ['--solo-observar']:
                if self.listo_go_desde is None:
                    self.listo_go_desde = t0
                    self.out('LISTO_GO %s' % self.a.robot)        # lanzar_m3.py espera esta línea de todos los robots
                    self.log.write('evento', t=round(t0, 4), que='listo_go')
            else:
                self.listo_go_desde = None
            if os.path.exists(self.go):
                self.t_go = t0
                self.a.solo_observar = False
                self.log.write('evento', t=round(t0, 4), que='go', archivo=self.go, listo_desde=self.listo_go_desde)
                self.out('GO recibido (%s)' % self.go)

        def cerrar(self, motivo):
            self.log.write('evento', t=round(time.monotonic(), 4), que='m3_fin', t_go=self.t_go, **self.cont_m3)
            super().cerrar(motivo)

    return ControladorM3


# ------------------------------------------------------------------------------------------------ main (= controlador_marco.main con I1)
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['--generar']:
        return generar()
    instalar()
    from despliegue_marco import marco as MA
    from despliegue_marco import controlador_marco as CM
    from despliegue_marco.post148 import abordo_b12 as AB
    CM.PLANIFICADORES = MA.PLANIFICADORES
    sin_sha = '--SOLO-PRUEBAS-sin-comprobar-sha' in argv
    err = AB.integridad() + integridad()
    if err and not sin_sha:
        raise SystemExit('NO ARRANCA (m3): ' + '; '.join(err))
    go = None
    if '--esperar-go' in argv:
        i = argv.index('--esperar-go')
        go = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    # §133: los X_0 (re-ajustados en M0, que pasaron G-S) son el ÚNICO uso físico previsto de M0. controlador_marco (congelado, auditoría
    # F7) exige --permitir-m0-sin-escudo para M0; aquí se añade sólo para BRAZOS_0. Cualquier otro planificador en M0 sigue rechazado.
    def _val(op):
        return argv[argv.index(op) + 1] if op in argv and argv.index(op) + 1 < len(argv) else None
    if _val('--marco') == 'M0' and '--permitir-m0-sin-escudo' not in argv:
        if _val('--planificador') not in BRAZOS_0:
            raise SystemExit('NO ARRANCA (m3): en M0 sólo corren %s (§133); %s no' % (sorted(BRAZOS_0), _val('--planificador')))
        argv = argv + ['--permitir-m0-sin-escudo']
    a = CM.parse_args(argv)
    a.esperar_go = go
    if os.path.exists(a.archivo_alto):
        raise SystemExit('existe el archivo de alto %s: bórralo antes de arrancar' % a.archivo_alto)
    if a.registro is None:
        (AQUI / 'registros').mkdir(exist_ok=True)
        a.registro = str(AQUI / 'registros' / ('%s_%s_%s_%s.jsonl' % (a.robot, a.planificador, a.marco,
                                                                      datetime.now().strftime('%Y%m%d_%H%M%S'))))
    NV, MA = CM.nucleo_marco(a)
    from despliegue_v14 import enlace as EL, marcos as M, protocolo as P
    P.check_limits(a.v_max, a.wmax)
    errores = CM.comprobar_integridad_marco(a, NV, EL, MA)
    if errores and not a.sin_sha:
        raise SystemExit('NO ARRANCA: ' + '; '.join(errores))
    datos = cargar()
    datos_b12 = AB.cargar()
    base = CM.ControladorM

    class ControladorB12(base):                           # mismo evento que abordo_b12 (trazabilidad de los X_A)
        def __init__(self, a_, *args):
            super().__init__(a_, *args)
            c = datos_b12['brazos'].get(a_.planificador)
            self.log.write('evento', que='b12', planificador=a_.planificador, conf=c, fuente=datos_b12['fuente'],
                           hashes_b12={'abordo_b12.py': sha(AB.AQUI / 'abordo_b12.py'), 'conf_abordo_b12.json': sha(AB.CONF)})

    c = clase_m3(ControladorB12, datos)(a, NV, EL, M, P, MA)
    c.out('registro %s; planificador %s, marco %s, σ %.2f, meta %s [paquete 3]' % (a.registro, a.planificador, a.marco, a.sigma, a.meta))
    c.out('precalentando el núcleo (numba)… %.2f s' % c.ctl.precalentar())

    def on_term(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    if sys.stdin is not None and sys.stdin.isatty():
        def teclado():
            for _ in sys.stdin:
                c.pedir_alto('tecla Enter')
                return
        threading.Thread(target=teclado, daemon=True, name='teclado').start()
    motivo = 'duración cumplida'
    try:
        c.rel.conectar()
        c.out('conectado al relevo en %d; %s' % (a.puerto, 'SÓLO OBSERVAR' if a.solo_observar else 'armará cuando todo esté listo'))
        motivo = bucle(c, a)
    except KeyboardInterrupt:
        motivo = 'interrumpido (Ctrl-C/SIGTERM)'
    except Exception as ex:                               # noqa: BLE001
        motivo = 'excepción: %r' % (ex,)
        raise
    finally:
        c.cerrar(motivo)


def bucle(c, a, reloj=time.monotonic, dormir=time.sleep):
    """= el lazo de controlador_marco.main salvo la agenda (I1): nxt = max(nxt + PERIODO, ahora)."""
    motivo = 'duración cumplida'
    t_end = math.inf if a.hasta_llegar else reloj() + a.duracion
    nxt = reloj()
    last_print = -1e9
    while reloj() < t_end:
        info, mot = c.tick()
        now = reloj()
        if now - last_print >= 1.0:
            last_print = now
            c.out(c.estado_linea(info, mot))
        if c.estado in ('FALLO', 'ALTO'):
            return c.motivo
        if c.estado == 'LLEGO' and not a.seguir_al_llegar and now - c.t_llego > 2.0:
            return 'llegó'
        nxt = max(nxt + PERIODO, now)                     # I1: re-ancla; tarde -> el siguiente tick empieza ya
        dormir(max(0.0, nxt - reloj()))
    return motivo


def generar():
    """laptop: escribe conf_abordo_m3.json desde la etapa 2 de M0 (la misma fuente que 149 M de §133) y el manifiesto."""
    from despliegue_marco3.sim import ajuste_m0 as AJ
    c0 = AJ.conf_0()
    if AJ.EVAL.exists():
        R = json.loads(AJ.EVAL.read_text())
        for b, X in BRAZOS_0.items():
            if R['conf'].get(b) != c0[X]:
                raise SystemExit('la conf de %s no coincide con la de 149 M (§133)' % b)
    datos = dict(fuente=dict(prerregistro='findings §AAAAAA-133', etapa2_m0_sha256=sha(AJ.ETAPA2), marco_nativo='M0'),
                 brazos={b: dict(metodo=X, conf=c0[X]) for b, X in BRAZOS_0.items()})
    CONF.write_text(json.dumps(datos, indent=1, sort_keys=True))
    escribir_manifiesto()
    print(json.dumps(datos, indent=1, sort_keys=True))
    return 0


def escribir_manifiesto():
    MANIFIESTO.write_text(json.dumps({'abordo_m3.py': sha(AQUI / 'abordo_m3.py'), 'conf_abordo_m3.json': sha(CONF)}, indent=1))
    print('escrito', MANIFIESTO.name)


if __name__ == '__main__':
    sys.exit(main())
