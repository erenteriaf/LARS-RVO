#!/usr/bin/env python3
"""[paquete 2, findings §AAAAAA-129] Controlador A BORDO del marco común. Es `despliegue_v15/controlador_v15.py` (se IMPORTA, no se copia:
mismo relevo, armado, ALTO, localización mapa+ICP, desconocidos, registro) con tres cambios, iguales para TODOS los brazos:
  1. el núcleo es `despliegue_marco.marco.ControladorMarco(planificador, marco, …)` en lugar de ControladorV15;
  2. el mando se SELLA (`t_env`) al terminar el cálculo del tick, no al empezarlo (§128 propuesta b; auditoría H7). La vigencia de los
     datos sigue en `obs` (relevo: OBS_MAX 0.6 s);
  3. guarda de edad (auditoría H7): si al enviar, la edad del dato más viejo (ahora − obs) supera T_P + DC = 0.45 s (lo que suponen
     E13/EN), se manda cero ese tick y se cuenta. Se registran dt del tick, edad al enviar y ciclos > 100 ms.
Banderas nuevas: --planificador V15a|B1|B1h|ORCA|AVOCADO|BBPSO|ORCA_R|AVOCADO_R|BBPSO_R  --marco M15|MN|M0  [--id-robot N]
(--modo/--variante/--politica se derivan del planificador; no se aceptan a mano). Todas las demás, las de controlador_v15.py.
Uso a bordo: despliegue_marco/abordo_marco.sh control robotN PUERTO ETIQUETA --planificador X --marco Y [args de controlador_v15]
"""
import math
import os
import signal
import sys
import threading
import time
import types
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))

from despliegue_v15 import controlador_v15 as CV  # noqa: E402  (ligero: sin numba hasta main)

EDAD_MAX = 0.45            # s = T_P + DC (latencia que suponen E13 y EN)
PLANIFICADORES = ('V15a', 'B1', 'B1h', 'ORCA', 'AVOCADO', 'BBPSO', 'ORCA_R', 'AVOCADO_R', 'BBPSO_R')
MARCOS = ('M15', 'MN', 'M0')


def parse_args(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    import argparse
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('--planificador', choices=PLANIFICADORES, required=True)
    ap.add_argument('--marco', choices=MARCOS, required=True)
    ap.add_argument('--id-robot', type=int, default=None, help='id para el método (semilla interna); por omisión el número del robot')
    ap.add_argument('--permitir-m0-sin-escudo', dest='permitir_m0', action='store_true')
    m, resto = ap.parse_known_args(argv)
    for prohibido in ('--modo', '--variante', '--politica'):
        if any(x == prohibido or x.startswith(prohibido + '=') for x in resto):
            raise SystemExit('%s se deriva de --planificador; no lo pases a mano' % prohibido)
    modo = 'alfa' if m.planificador == 'V15a' else 'nominal'
    variante = 'mano' if m.planificador == 'B1h' else 'aprendida'
    a = CV.parse_args(resto + ['--modo', modo, '--variante', variante])
    a.planificador, a.marco = m.planificador, m.marco
    if m.marco == 'M0' and not m.permitir_m0:              # auditoría F7: M0 no tiene escudo
        raise SystemExit('--marco M0 corre SIN escudo: sólo con --permitir-m0-sin-escudo (secundario de simulación, §129)')
    num = ''.join(ch for ch in a.robot if ch.isdigit())
    a.id_robot = m.id_robot if m.id_robot is not None else int(num or 0)
    return a


def nucleo_marco(a):
    """espacio de nombres con la interfaz del módulo nucleo_v15 que usa CV.Controlador, cuyo ControladorV15 construye un ControladorMarco."""
    from despliegue_v15 import nucleo_v15 as NV
    from despliegue_marco import marco as MA
    ns = types.SimpleNamespace(**{k: getattr(NV, k) for k in dir(NV) if not k.startswith('__')})

    def fabrica(modo, sigma, politica, variante=None, **kw):
        return MA.ControladorMarco(a.planificador, a.marco, sigma, politica=politica if a.planificador == 'V15a' else None,
                                   id_robot=a.id_robot, semilla=a.id_robot, **kw)
    ns.ControladorV15 = fabrica
    return ns, MA


class ControladorM(CV.Controlador):
    def __init__(self, a, NV, EL, M, P, MA):
        super().__init__(a, NV, EL, M, P)
        self.MA = MA
        self.cont_marco = dict(ticks_enviados=0, cero_por_edad=0, ciclos_lentos=0, edad_max=0.0, dt_max=0.0)
        self._marca = None                                 # (edad, cero_por_edad) del último mando, para el registro por tick
        orig = self.rel.mando

        def mando(seq, t_env, obs, v, w, _orig=orig):
            t_fin = time.monotonic()                       # 2. sello al terminar el cálculo
            edad = t_fin - float(obs)                      # desde la recepción en el relevo
            inf = self.info_ult                            # auditoría F4: también desde la ADQUISICIÓN (odometría y último barrido)
            if inf is not None and math.isfinite(inf.get('edad_odom', math.nan)):
                ea = max(inf['edad_odom'], inf['edad_lidar'] if inf.get('edad_lidar') is not None else 0.0)
                edad = max(edad, (t_fin - inf['t']) + ea)
            self.cont_marco['edad_max'] = max(self.cont_marco['edad_max'], edad)
            cero = (v != 0.0 or w != 0.0) and edad > EDAD_MAX
            if cero:                                       # 3. guarda de edad
                self.cont_marco['cero_por_edad'] += 1
                v, w = 0.0, 0.0
                self.ctl.u_env = (0.0, 0.0)                # auditoría F1: el núcleo sabe que mandó cero (como sus vigilancias)
            self._marca = (round(edad, 4), cero)
            self.cont_marco['ticks_enviados'] += 1
            return _orig(seq, t_fin, obs, v, w)
        self.rel.mando = mando
        self.log.write('evento', t=round(time.monotonic(), 4), que='marco', planificador=a.planificador, marco=a.marco,
                       id_robot=a.id_robot, hashes_marco=MA.hashes_paquete(), edad_max=EDAD_MAX, sello='fin_del_calculo',
                       capas=type(self.ctl.capas).__name__, planificador_clase=type(self.ctl.n13).__name__,
                       margenes_en=getattr(self.ctl.capas, 'mg', None))

    def _registrar(self, t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar):
        m, self._marca = self._marca, None
        if m is not None and m[1]:
            enviado = (0.0, 0.0)                           # auditoría F1: el registro dice lo que de verdad se mandó
        r = super()._registrar(t0, dt, info, crudos, odom, ot, pose_ot, enviado, motivos_armar)
        if m is not None:                                  # registro por tick de la guarda (compacto)
            self.log.write('marco_tick', t=round(t0, 4), edad=m[0], cero_por_edad=m[1], dt_tick=round(dt, 5))
        return r

    def tick(self):
        t0 = time.monotonic()
        r = super().tick()
        dt = time.monotonic() - t0
        self.cont_marco['dt_max'] = max(self.cont_marco['dt_max'], dt)
        self.cont_marco['ciclos_lentos'] += int(dt > 0.100)
        return r

    def cerrar(self, motivo):
        self.log.write('evento', t=round(time.monotonic(), 4), que='marco_fin', **self.cont_marco,
                       capas_n=dict(self.ctl.capas.n))
        super().cerrar(motivo)


EN_LAZO = ('comparadores/adaptador.py', 'comparadores/configs.py', 'comparadores/metodos/__init__.py', 'comparadores/metodos/avocado_dd.py',
           'comparadores/metodos/bbpso.py', 'comparadores/metodos/geometria.py')


def comparadores_en_lazo_intactos():
    """los archivos de comparadores/ que entran en el lazo deben coincidir con comparadores/congelado_20261123.sha256 (a bordo no están
    los 16 del congelado: sólo se comprueban estos)."""
    import hashlib
    ref = {}
    lista = RAIZ / 'comparadores' / 'congelado_20261123.sha256'
    if not lista.exists():
        return ['falta %s' % lista]
    for ln in lista.read_text().splitlines():
        if ln.strip():
            h, f = ln.split(None, 1)
            ref[f.strip().lstrip('*')] = h
    err = []
    for f in EN_LAZO:
        p = RAIZ / f
        if f not in ref or not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != ref[f]:
            err.append('%s ausente o distinto del congelado' % f)
    return err


def comprobar_integridad_marco(a, NV, EL, MA):
    from despliegue_marco import manifiesto_marco as MM
    errores = CV.comprobar_integridad(a, NV, EL)
    errores += comparadores_en_lazo_intactos()
    errores += MM.comprobar()                          # auditoría F5
    if a.marco == 'MN':
        from despliegue_marco import capas_neutras as CN
        if CN.EPS_QUIETA_N is None:
            errores.append('ε de pista quieta de EN sin calibrar')
    return errores


def main(argv=None):
    a = parse_args(argv)
    if os.path.exists(a.archivo_alto):
        raise SystemExit('existe el archivo de alto %s: bórralo antes de arrancar' % a.archivo_alto)
    if a.registro is None:
        (AQUI / 'registros').mkdir(exist_ok=True)
        a.registro = str(AQUI / 'registros' / ('%s_%s_%s_%s.jsonl' % (a.robot, a.planificador, a.marco, datetime.now().strftime('%Y%m%d_%H%M%S'))))
    NV, MA = nucleo_marco(a)
    from despliegue_v14 import enlace as EL, marcos as M, protocolo as P
    P.check_limits(a.v_max, a.wmax)
    errores = comprobar_integridad_marco(a, NV, EL, MA)
    if errores and not a.sin_sha:
        raise SystemExit('NO ARRANCA: ' + '; '.join(errores))
    c = ControladorM(a, NV, EL, M, P, MA)
    c.out('registro %s; planificador %s, marco %s, σ %.2f, meta %s' % (a.registro, a.planificador, a.marco, a.sigma, a.meta))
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
        t_end = math.inf if a.hasta_llegar else time.monotonic() + a.duracion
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
