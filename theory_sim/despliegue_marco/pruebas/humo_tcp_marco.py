"""[§129 compuerta G4] Humo de extremo a extremo SIN robots (sólo 127.0.0.1): el mundo falso y el relevo real de
despliegue_v15/pruebas/humo_tcp_v15.py, con el controlador del paquete 2 (controlador_marco.main) en lugar de controlador_v15.
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.pruebas.humo_tcp_marco PLANIFICADOR MARCO [--alto]
"""
import sys
import types

from despliegue_v15.pruebas import humo_tcp_v15 as H
from despliegue_marco import controlador_marco as CM


def _main(planificador, marco):
    def m(args):
        out, i = [], 0
        while i < len(args):
            if args[i] in ('--modo', '--variante'):
                i += 2
                continue
            out.append(args[i])
            i += 1
        return CM.main(out + ['--planificador', planificador, '--marco', marco])
    return m


if __name__ == '__main__':
    p, mc = sys.argv[1], sys.argv[2]
    H.CV = types.SimpleNamespace(main=_main(p, mc))
    sys.exit(H.main(sys.argv[3:]))
