"""[findings §AAAAAA-133] Humo de extremo a extremo SIN robots (sólo 127.0.0.1) de la ruta a bordo del paquete 3: el mundo falso y el
relevo real de despliegue_v15/pruebas/humo_tcp_v15.py, con despliegue_marco3.abordo_m3.main en lugar de controlador_v15 (igual que
post148/humo_tcp_b12.py). Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco3.pruebas.humo_tcp_m3 V15a M15 [--alto]
"""
import sys
import types

from despliegue_v15.pruebas import humo_tcp_v15 as H
from despliegue_marco3 import abordo_m3 as A3


def _main(planificador, marco, extra):
    def m(args):
        out, i = [], 0
        while i < len(args):
            if args[i] in ('--modo', '--variante'):
                i += 2
                continue
            out.append(args[i])
            i += 1
        return A3.main(out + ['--planificador', planificador, '--marco', marco] + extra)
    return m


def _go_tras(ruta, s):
    """I6: crea el archivo GO s segundos después de arrancar (como lanzar_m3.barrera)."""
    import os
    import threading
    import time

    def f():
        time.sleep(s)
        open(ruta, 'w').close()
    if os.path.exists(ruta):
        os.remove(ruta)
    threading.Thread(target=f, daemon=True).start()


if __name__ == '__main__':
    p, mc = sys.argv[1], sys.argv[2]
    resto = [x for x in sys.argv[3:] if x != '--sin-sha']
    extra = ['--SOLO-PRUEBAS-sin-comprobar-sha'] if '--sin-sha' in sys.argv else []
    if '--go-tras' in resto:                       # --go-tras S RUTA
        i = resto.index('--go-tras')
        s, ruta = float(resto[i + 1]), resto[i + 2]
        resto = resto[:i] + resto[i + 3:]
        extra += ['--esperar-go', ruta]
        _go_tras(ruta, s)
    H.CV = types.SimpleNamespace(main=_main(p, mc, extra))
    sys.exit(H.main(resto))
