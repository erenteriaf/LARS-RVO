#!/usr/bin/env python3
"""[findings §131, precondición r4] ¿El robot ejecuta el mando «esquina» (0.09, ±1.05) que BB-PSO manda a menudo (§128: r4 se quedaba
quieto)? Reusa SIN modificarlo despliegue_v14/prueba_frenado.py (`--tipo giro`, mismo relevo, perro guardián, ALTO por archivo/Enter):
sólo envuelve el cliente del relevo para que, en la fase de mando, la v enviada sea --v-esquina en lugar de 0.

Dos pasadas: ω = +1.05 y ω = −1.05, 3 s cada una (y 3 s en cero después). PASA si, en cada una, la |ω| media de la odometría en los
últimos 2 s de la fase de mando es ≥ 0.7 rad/s. Imprime PASA/FALLA y deja los registros JSONL (--registro-base).

A bordo (contenedor v14a, con el relevo en marcha), p. ej. para robot4 (puerto como en abordo.sh):
  /opt/v14/bin/python -m despliegue_marco.post148.prueba_r4 --robot robot4 --puerto 5004 --vmax 0.20 --sin-ot --registro-base /reg/r4_pre
Analizar un registro ya existente:  .venv-rl/bin/python -m despliegue_marco.post148.prueba_r4 --analizar REG.jsonl
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))

W_ESQ, V_ESQ, UMBRAL, T_MANDO = 1.05, 0.09, 0.7, 3.0


def analizar(ruta, ultimos=2.0):
    L = [json.loads(x) for x in Path(ruta).read_text().splitlines() if x.strip()]
    mand = [d for d in L if d.get('k') == 'mando' and d.get('fase') == 'mando']
    if not mand:
        return None, 'sin fase de mando'
    t_fin = mand[-1]['t']
    w = [abs(d['w']) for d in L if d.get('k') == 'odom' and t_fin - ultimos <= d['t'] <= t_fin]
    v = [d['v'] for d in L if d.get('k') == 'odom' and t_fin - ultimos <= d['t'] <= t_fin]
    if not w:
        return None, 'sin odometría en la ventana'
    wm = sum(w) / len(w)
    return wm, '|ω| medio %.3f rad/s, v media %.3f m/s, n = %d (últimos %.0f s del mando)' % (wm, sum(v) / len(v), len(w), ultimos)


def una(argv_base, w, registro):
    from despliegue_v14 import prueba_frenado as PF
    base = PF.EL.ClienteRelevo

    class ClienteEsquina(base):
        def mando(self, seq, t_env, obs, v, w_):
            if v == 0.0 and w_ != 0.0:                       # fase de mando de --tipo giro ⇒ mando «esquina»
                v = V_ESQ
            return super().mando(seq, t_env, obs, v, w_)

    PF.EL.ClienteRelevo = ClienteEsquina
    try:
        PF.main(argv_base + ['--tipo', 'giro', '--w', '%g' % w, '--t-mando', '%g' % T_MANDO, '--t-despues', '3', '--registro', registro])
    finally:
        PF.EL.ClienteRelevo = base
    return analizar(registro)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['--analizar']:
        for r in argv[1:]:
            print(r, analizar(r)[1])
        return 0
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('--registro-base', required=True)
    ap.add_argument('--un-sentido', choices=('+', '-'), help='sólo una pasada (si el relevo no acepta dos sesiones seguidas)')
    a, resto = ap.parse_known_args(argv)
    ok = True
    signos = {'+': (W_ESQ,), '-': (-W_ESQ,), None: (W_ESQ, -W_ESQ)}[a.un_sentido]
    for w in signos:
        reg = '%s_w%+.2f.jsonl' % (a.registro_base, w)
        wm, txt = una(resto, w, reg)
        bien = wm is not None and wm >= UMBRAL
        ok &= bien
        print('r4 mando (%.2f, %+.2f): %s ⇒ %s' % (V_ESQ, w, txt, 'PASA' if bien else 'FALLA'), flush=True)
    print('PRECONDICIÓN r4%s:' % ('' if a.un_sentido is None else ' (sólo ω %s; hace falta también el otro)' % a.un_sentido),
          'PASA' if ok else 'FALLA', flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
