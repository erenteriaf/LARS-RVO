#!/usr/bin/env python3
"""[V14] COPIA de despliegue_v12d/alto.py (2026-11-14): sólo cambia el paquete importado.
ALTO de emergencia (findings §AAAAAA-28; auditoría 0126 B6): pide ALTO a cada relevo por su puerto de ALTO (control + 1000) y espera
su confirmación, que el relevo sólo manda DESPUÉS de publicar un cero con el ALTO ya enclavado. Informa qué robot confirmó.
Una confirmación TCP/DDS no demuestra ruedas detenidas: mira el robot. Código de salida 0 sólo si TODOS confirmaron."""
import argparse
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from despliegue_v14 import protocolo as P  # noqa: E402


def alto(port, motivo='alto.sh', timeout=1.5):
    t0 = time.monotonic()
    try:
        with socket.create_connection(('127.0.0.1', port + P.ALTO_OFFSET), timeout=timeout) as s:
            s.settimeout(timeout)
            s.sendall(P.encode({'t': 'alto', 'motivo': motivo}))
            lb = P.LineBuffer(P.MAX_LINE_CTL)
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    return False, 'el relevo cerró sin responder', time.monotonic() - t0
                lines = lb.feed(chunk)
                if lines:
                    m = P.decode(lines[0])
                    return m.get('t') == 'alto_ok', m, time.monotonic() - t0
    except (OSError, P.ProtocolError) as ex:
        return False, 'sin respuesta: %s' % ex, time.monotonic() - t0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('puertos', type=int, nargs='*', default=[47811, 47812], help='puertos de CONTROL de los relevos')
    ap.add_argument('--motivo', default='alto.sh')
    a = ap.parse_args(argv)
    todos = True
    res = {}
    hilos = [threading.Thread(target=lambda p=p: res.__setitem__(p, alto(p, a.motivo))) for p in a.puertos]
    for h in hilos:                                      # pide ALTO a TODOS a la vez (auditoría 0128 I6): no espera el ACK del primero
        h.start()
    for h in hilos:
        h.join()
    for p in a.puertos:
        ok, info, dt = res[p]
        todos = todos and ok
        if ok:
            print('relevo %s (puerto %d): ALTO CONFIRMADO en %.3f s (cero publicado; estado %s)' % (info.get('robot'), p, dt, info.get('estado')),
                  flush=True)
        else:
            print('relevo puerto %d: ALTO SIN CONFIRMAR (%s) -> usa robot_gui /api/stop o el corte físico' % (p, info), flush=True)
    return 0 if todos else 1


if __name__ == '__main__':
    sys.exit(main())
