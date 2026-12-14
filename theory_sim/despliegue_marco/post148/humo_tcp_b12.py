"""[findings §130, preparación física] Humo de extremo a extremo SIN robots (sólo 127.0.0.1) de la ruta a bordo de los X_A: el mundo
falso y el relevo real de despliegue_v15/pruebas/humo_tcp_v15.py, con abordo_b12.main (= controlador_marco.main con los X_A
registrados) en lugar de controlador_v15. Igual que despliegue_marco/pruebas/humo_tcp_marco.py.
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.post148.humo_tcp_b12 BBPSO_A MN [--alto]
"""
import sys
import types

from despliegue_v15.pruebas import humo_tcp_v15 as H
from despliegue_marco.post148 import abordo_b12 as AB


def _main(planificador, marco):
    def m(args):
        out, i = [], 0
        while i < len(args):
            if args[i] in ('--modo', '--variante'):
                i += 2
                continue
            out.append(args[i])
            i += 1
        return AB.main(out + ['--planificador', planificador, '--marco', marco])
    return m


if __name__ == '__main__':
    p, mc = sys.argv[1], sys.argv[2]
    H.CV = types.SimpleNamespace(main=_main(p, mc))
    sys.exit(H.main(sys.argv[3:]))
