#!/usr/bin/env python3
"""V14: UN solo cliente NatNet (Motive) para toda la sesión: graba el CSV de verdad externa (mismo formato que
Observer_GUI/optitrack/natnet_cliente.py, legible con diag_v13/load.py) y reenvía cada cuadro, con el monotónico de la laptop al
recibirlo, como datagrama JSON a 127.0.0.1:<puerto> de cada controlador. Así hay una sola conexión unicast con Motive (no una por
controlador) y el registro de verdad y el control usan los MISMOS cuadros. Sólo biblioteca estándar; sólo lectura de Motive.

Uso:  python3 ot_difusor.py --servidor 192.168.50.141 --csv registros/X/optitrack.csv --puertos 47911 47912 [--duracion 900]
Cada controlador filtra SU cuerpo; ninguno recibe la pose del otro robot por aquí para controlar (sólo la propia).
"""
import argparse
import json
import math
import socket
import sys
import time
from pathlib import Path

OT_DIR = Path(__file__).resolve().parents[2] / 'Observer_GUI' / 'optitrack'
sys.path.insert(0, str(OT_DIR))
import natnet_cliente as N  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--servidor', default='192.168.50.141')
    ap.add_argument('--local', default='')
    ap.add_argument('--csv', required=True)
    ap.add_argument('--puertos', type=int, nargs='+', default=[47911, 47912])
    ap.add_argument('--duracion', type=float, default=None)
    a = ap.parse_args()
    # [2026-11-26] si el CSV ya existe se AGREGA (antes 'w' lo borraba: reiniciar el difusor a media sesión perdía el OptiTrack de las
    # corridas ya hechas); el encabezado sólo va en un archivo nuevo.
    nuevo = not Path(a.csv).exists() or Path(a.csv).stat().st_size == 0
    f = open(a.csv, 'a')
    if nuevo:
        f.write('t_recepcion,cuadro,cuerpo,id,x,y,z,qx,qy,qz,qw,error,valido,mono\n')
    else:
        print('AVISO: %s ya existe; se agregan cuadros al final (no se borra nada)' % a.csv, flush=True)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dst = [('127.0.0.1', p) for p in a.puertos]
    ult = [0.0]
    n = [0]

    def on_cuadro(t, k, cuerpos):
        mono = time.monotonic()
        n[0] += 1
        for nombre, c in cuerpos.items():
            f.write('%.6f,%d,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%.6f\n' % (
                (t, k, nombre, c['id']) + tuple(c['pos']) + tuple(c['quat']) + (c['error'], c['valido'], mono)))
        msg = json.dumps({'t': t, 'mono': mono, 'n': k, 'cuerpos': {
            str(nm): {'id': c['id'], 'pos': list(c['pos']), 'quat': list(c['quat']), 'error': c['error'], 'valido': c['valido']}
            for nm, c in cuerpos.items()}}).encode()
        for d in dst:
            try:
                s.sendto(msg, d)
            except OSError:
                pass
        if t - ult[0] >= 1.0:
            ult[0] = t
            f.flush()
            print('  '.join('%s/id%d (%.3f, %.3f) z %.3f rumbo %.1f°%s' % (
                nm, c['id'], c['pos'][0], c['pos'][1], c['pos'][2], math.degrees(N.rumbo_plano(c['quat'])),
                '' if c['valido'] else ' [NO VÁLIDO]') for nm, c in sorted(cuerpos.items())), flush=True)

    cli = N.ClienteNatNet(a.servidor, a.local, on_cuadro)
    try:
        cli.correr(a.duracion)
    except KeyboardInterrupt:
        pass
    finally:
        f.close()
    print('cuadros recibidos: %d' % n[0])


if __name__ == '__main__':
    main()
