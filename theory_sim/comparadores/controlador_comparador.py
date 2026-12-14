#!/usr/bin/env python3
"""Controlador físico de UN SWAN con un método comparador PURO (orca | avocado | bbpso | bbpso_voraz).

Reusa SIN modificarla la infraestructura de `despliegue_v14/controlador_v14.py` (relevo TCP, OptiTrack, TF del láser, compuerta de
armado, registro JSONL, ALTO por Enter / Ctrl-C / archivo / alto.sh, FALLO por fallas de infraestructura: relevo caído, reloj, salto de
odometría, ticks lentos) y sustituye su núcleo (`ControladorV14`: N13 + política + escudo E13) por `ControladorComparador` (método puro).

Todos los argumentos de controlador_v14.py valen (robot, puerto, meta, v_max, σ, desfase de reloj/rumbo, cuerpo y q_ref de OptiTrack,
--rayos-invertidos, --solo-observar, --hasta-llegar, --duracion, --registro, --archivo-alto, …) MENOS los que eligen el núcleo de V14
(--modo, --politica, --paquete, --rodeo, --v-min, --t-inv-final, --meta-ocupada, --sin-mejoras, --r-robot, --t-inv-nominal,
--d-encuentro, --parar-en-llegada, --desbloqueo), que se rechazan. [2026-11-23] A BORDO como V14: --fuente-pose mapa --mapa … --pose-inicial …
--archivo-rescate … --sin-bloqueos --desconocidos (misma localización, mismas tolerancias de datos y misma percepción que V14).
Propios:
  --metodo orca|avocado|bbpso|bbpso_voraz   (obligatorio)
  --config literal|reajustado               (obligatorio) parámetros congelados en comparadores/configs.py (§AAAAAA-94);
                           BB-PSO siempre con la envoltura NH-ORCA (D8) y la cota por componente (caja, §AAAAAA-91)
  --semilla N              semilla del ruido de AVOCADO / base de BB-PSO (por defecto: 1009 para bbpso, 0 para avocado)
σ (--sigma) es la prioridad P_i de BB-PSO; ORCA y AVOCADO no tienen prioridad (se registra y no se usa).

  .venv-rl/bin/python -m comparadores.controlador_comparador --metodo avocado --config literal --robot robot3 --puerto 47813 --meta 1.0,0.0 \
      --v_max 0.20 --desfase-reloj 0.03 --cuerpo-ot 17 --desfase-rumbo 0.1 --ot-qref=... --rayos-invertidos [--solo-observar]
"""
import argparse
import math
import os
import re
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

PROHIBIDOS = ('--modo', '--politica', '--paquete', '--rodeo', '--no-rodeo', '--v-min', '--t-inv-final', '--meta-ocupada',
              '--sin-mejoras', '--inicio-arena', '--dimensiones-arena', '--SOLO-PRUEBAS-sin-comprobar-sha',
              '--r-robot', '--t-inv-nominal', '--d-encuentro', '--parar-en-llegada', '--desbloqueo', '--rodeo-estatico')


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=True)
    ap.add_argument('--metodo', required=True, choices=('orca', 'avocado', 'bbpso', 'bbpso_voraz'))
    ap.add_argument('--semilla', type=int, default=None)
    ap.add_argument('--config', required=True, choices=('literal', 'reajustado'))
    propios, resto = ap.parse_known_args(argv)
    for x in resto:
        if x.split('=')[0] in PROHIBIDOS:
            ap.error('%s elige el núcleo de V14; el comparador es puro y no lo admite' % x.split('=')[0])
    return propios, resto


def kw_metodo(p):
    from comparadores.configs import kw_de
    kw = kw_de(p.config, p.metodo)
    if p.metodo.startswith('bbpso'):
        kw['semilla_base'] = 1009 if p.semilla is None else p.semilla
    return kw


def main(argv=None):
    p, resto = parse(argv)
    from despliegue_v14 import controlador_v14 as CV
    a = CV.parse_args(resto + ['--modo', 'nominal', '--paquete', 'v13b', '--no-rodeo', '--sin-mejoras'])
    if os.path.exists(a.archivo_alto):
        raise SystemExit('existe el archivo de alto %s: bórralo antes de arrancar' % a.archivo_alto)
    if a.registro is None:
        (AQUI / 'registros').mkdir(exist_ok=True)
        a.registro = str(AQUI / 'registros' / ('%s_%s_%s_%s.jsonl' % (a.robot, p.metodo, p.config, datetime.now().strftime('%Y%m%d_%H%M%S'))))
    from despliegue_v14 import nucleo_v14 as NV, enlace as EL, marcos as M, protocolo as P
    from comparadores.nucleo_comparador import ControladorComparador
    P.check_limits(a.v_max, a.wmax)
    errores = CV.comprobar_integridad(a, NV, EL)          # percepción de v13b == la congelada de V14
    if errores:
        raise SystemExit('NO ARRANCA: ' + '; '.join(errores))
    kw = kw_metodo(p)
    m = re.search(r'(\d+)$', a.robot)
    id_rob = int(m.group(1)) if m else 0
    sem = (p.semilla if p.semilla is not None else 0) if p.metodo in ('orca', 'avocado') else 0

    class ControladorC(CV.Controlador):
        def tick(self):
            info, mot = super().tick()
            if info is not None:
                d = info.get('metodo_diag') or {}
                self.log.write('comparador', t=round(info['t'], 4), metodo=p.metodo, config=p.config, n_desc=int(info.get('desconocidos', 0)),
                               diag={k: (v if isinstance(v, (int, float, bool, str, type(None))) else str(v)) for k, v in d.items()
                                     if k not in ('vH_robot',)},
                               vH_robot=[round(float(x), 4) for x in d.get('vH_robot', (0.0, 0.0))])
            return info, mot

    c = ControladorC(a, NV, EL, M, P)
    tol = dict(t_ot_max=2.0, t_lidar_max=2.0, t_odom_max=2.0) if a.sin_bloqueos else {}     # mismas tolerancias que V14 (controlador_v14)
    c.ctl = ControladorComparador(p.metodo, a.v_max, a.sigma, id_robot=id_rob, semilla=sem, T_BL=NV.T_BL_SWAN, **tol, **kw)
    if a.desconocidos and getattr(c, 'fuente_arena', None) is not None and hasattr(c.fuente_arena, 'arbol'):
        c.ctl.mapa_arbol = c.fuente_arena.arbol        # misma percepción que V14 a bordo (objetos fuera del mapa -> pistas quietas)
    hs = {q.relative_to(AQUI).as_posix(): EL.sha256(q) for q in sorted(AQUI.rglob('*.py'))}
    c.log.write('evento', t=round(time.monotonic(), 4), que='comparador', metodo=p.metodo, config=p.config, kw=kw, semilla=sem, id_robot=id_rob,
                T_nh=c.ctl.ad.T_nh, puro=True, fuente_pose=a.fuente_pose, sin_bloqueos=bool(a.sin_bloqueos),
                desconocidos=c.ctl.mapa_arbol is not None, hashes_comparadores=hs,
                nota='núcleo V14 sustituido: sin N13/política/E13/Q/pendiente/geocerca/C1–C4; el «inicio» dice modo nominal porque '
                     'controlador_v14 se construyó así antes de sustituir el núcleo')
    c.out('registro %s; MÉTODO PURO %s [%s] %s, meta %s, σ %.2f, v_max %.2f, T_nh %.2f' % (a.registro, p.metodo, p.config, kw, a.meta, a.sigma,
                                                                                     a.v_max, c.ctl.ad.T_nh))
    c.out('SIN escudo, SIN geocerca, SIN paro por proximidad. ALTO manual: Enter, Ctrl-C, touch %s o ./alto.sh %d'
          % (a.archivo_alto, a.puerto))
    c.out('precalentando… %.2f s' % c.ctl.precalentar())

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
        c.out('conectado al relevo en %d (%s); %s' % (a.puerto, P.VERSION, 'SÓLO OBSERVAR' if a.solo_observar else 'armará cuando todo esté listo'))
        t_end = math.inf if a.hasta_llegar else time.monotonic() + a.duracion
        nxt = time.monotonic()
        last_print = -1e9
        while time.monotonic() < t_end:
            info, mot = c.tick()
            now = time.monotonic()
            if now - last_print >= 1.0:
                last_print = now
                c.out(c.estado_linea(info, mot).replace(' α ', ' %s α ' % p.metodo))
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
    finally:
        c.cerrar(motivo)


if __name__ == '__main__':
    main()
