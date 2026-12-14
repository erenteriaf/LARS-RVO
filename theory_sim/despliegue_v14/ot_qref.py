#!/usr/bin/env python3
"""[V14, 2026-11-17] Captura la orientación de referencia q_ref de un cuerpo rígido de Motive con el robot QUIETO, PLANO y mirando a +X
del mundo de OptiTrack. Se usa con --ot-qref en controlador_v14.py, prueba_frenado.py y analizar_frenado.py cuando el marco del cuerpo
en Motive está girado respecto del robot (findings §AAAAAA-82). Lee el CSV que escribe ot_difusor.py (últimos --seg segundos).
Uso:  ../.venv-rl/bin/python ot_qref.py registros/ot_X.csv 16 [--seg 2]
Imprime q_ref y la dispersión (si el robot se movió, no sirve)."""
import argparse
import csv
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv')
    ap.add_argument('cuerpo', help='id o nombre')
    ap.add_argument('--seg', type=float, default=2.0)
    ap.add_argument('--solo-inclinacion', action='store_true',
                    help='quita el rumbo de q_ref: corrige sólo la inclinación y conserva el rumbo del cuerpo (el robot no necesita mirar a +X; vale el --desfase-rumbo ya calibrado)')
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.csv)) if (r['cuerpo'] == a.cuerpo or r['id'] == a.cuerpo) and r['valido'] == '1']
    if not rows:
        raise SystemExit('sin cuadros válidos del cuerpo %s' % a.cuerpo)
    tmax = float(rows[-1]['mono'])
    qs = [[float(r[k]) for k in ('qx', 'qy', 'qz', 'qw')] for r in rows if float(r['mono']) >= tmax - a.seg]
    ref = qs[-1]
    acc = [0.0] * 4
    for q in qs:                                  # alinear signos (q y −q son la misma rotación) y promediar
        s = 1.0 if sum(x * y for x, y in zip(q, ref)) >= 0 else -1.0
        acc = [c + s * x for c, x in zip(acc, q)]
    n = math.sqrt(sum(c * c for c in acc))
    q0 = [c / n for c in acc]
    disp = max(math.degrees(2 * math.acos(min(1.0, abs(sum(x * y for x, y in zip(q, q0)))))) for q in qs)
    if a.solo_inclinacion:
        qx, qy, qz, qw = q0
        psi = math.atan2(2 * (qx * qy + qw * qz), 1 - 2 * (qy * qy + qz * qz))     # misma fórmula de rumbo que enlace.rumbo_ot
        rz = (0.0, 0.0, math.sin(-psi / 2), math.cos(-psi / 2))
        from despliegue_v14 import enlace as EL
        q0 = list(EL.q_mul(rz, q0))
    cz = 1 - 2 * (q0[0] ** 2 + q0[1] ** 2)
    print('cuerpo %s: %d cuadros en %.1f s; inclinación del marco del cuerpo %.1f°; dispersión máx. %.2f°'
          % (a.cuerpo, len(qs), a.seg, math.degrees(math.acos(max(-1, min(1, cz)))), disp))
    print('--ot-qref %.6f,%.6f,%.6f,%.6f' % tuple(q0))
    if disp > 2.0:
        print('AVISO: dispersión > 2°: ¿se movió el robot? repetir con el robot quieto')


if __name__ == '__main__':
    main()
