#!/usr/bin/env python3
"""[paquete 2, findings §AAAAAA-129] Ayudante del operador para una corrida FÍSICA del marco común en la escena de la comparación
(Intercambio diagonal ×4, planes congelados comparadores/plan_comparacion_{ida,regreso}.json, 90 s).

Reutiliza sin modificarlos: comparadores.corrida (salidas, chequeo de salida, bajar registros, resumen) y comparadores.posicionar_cmp
(traslado + ajuste fino + chequeo con OptiTrack). Sólo cambia el lanzador: despliegue_marco/lanzar_abordo_marco.py.
Etiqueta: mrc_<PLANIFICADOR>_<MARCO>_<n> (n = siguiente libre en la sesión).

Uso (desde theory_sim, con export SWAN_SESION=sesion_AAAAMMDD):
  .venv-rl/bin/python -m despliegue_marco.corrida_marco --brazo ORCA|MN --sentido ida [--posicionar] [--seco] [--forzar]
  .venv-rl/bin/python -m despliegue_marco.corrida_marco --precalentar --brazo BBPSO|MN    # 20 s --solo-observar (compila numba a bordo)
  .venv-rl/bin/python -m despliegue_marco.corrida_marco --bajar TAG
"""
import argparse
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))

from comparadores import corrida as C  # noqa: E402
from despliegue_marco.marco import MARCOS, PLANIFICADORES  # noqa: E402

DURACION = 90


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--brazo', help='PLANIFICADOR|MARCO, p. ej. V15a|MN')
    ap.add_argument('--sentido', choices=('ida', 'regreso'), default='ida')
    ap.add_argument('--posicionar', action='store_true')
    ap.add_argument('--seco', action='store_true', help='sólo imprime el comando')
    ap.add_argument('--forzar', action='store_true', help='corre aunque el chequeo de salida falle (queda registrado)')
    ap.add_argument('--precalentar', action='store_true', help='20 s --solo-observar en todos los robots (no arma)')
    ap.add_argument('--bajar', metavar='TAG')
    a = ap.parse_args(argv)
    SUP = C.sesion()
    if a.bajar:
        C.bajar(SUP, a.bajar)
        C.resumen(SUP, a.bajar)
        return 0
    if not a.brazo or '|' not in a.brazo:
        ap.error('--brazo PLANIFICADOR|MARCO')
    pl, mc = a.brazo.split('|')
    if pl not in PLANIFICADORES or mc not in MARCOS:
        ap.error('planificador en %s y marco en %s' % (PLANIFICADORES, MARCOS))
    plan = C.plan_de(a.sentido)
    if a.precalentar:
        import time
        tag, extra = 'mrcpre_%s_%s_%s' % (pl, mc, time.strftime('%H%M%S')), ['--solo-observar', '--duracion', '20']
    else:
        n = 1
        while any(SUP.SES.glob('mrc_%s_%s_%d_*' % (pl, mc, n))):
            n += 1
        tag, extra = 'mrc_%s_%s_%d' % (pl, mc, n), ['--duracion', str(DURACION)]
        if a.posicionar and not a.seco:
            from comparadores import posicionar_cmp
            posicionar_cmp.posicionar(C.salidas(a.sentido))
        ok, lineas = C.chequeo_salida(SUP, a.sentido)
        print('\n'.join(lineas), flush=True)
        if not ok and not a.forzar and not a.seco:
            print('PARO: chequeo de salida no superado (--posicionar o --forzar)', flush=True)
            return 2
    cmd = [str(RAIZ / '.venv-rl' / 'bin' / 'python'), str(AQUI / 'lanzar_abordo_marco.py'), '--tag', tag.replace('|', '_'),
           '--planificador', pl, '--marco', mc, '--plan', str(plan)] + extra
    print('COMANDO:', ' '.join(cmd), flush=True)
    if a.seco:
        return 0
    rc = subprocess.run(cmd, cwd=RAIZ).returncode
    C.bajar(SUP, tag)
    C.resumen(SUP, tag)
    print('LISTO %s (rc %d)' % (tag, rc), flush=True)
    return rc


if __name__ == '__main__':
    sys.exit(main())
