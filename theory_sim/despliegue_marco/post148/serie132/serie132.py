#!/usr/bin/env python3
"""[findings §132] Ayudante de la serie física de 4 brazos intercalados (V15a, AVOCADO_A, BBPSO_A, ORCA_A en MN).
No modifica nada congelado: llama a post148/corrida_b12 y a comparadores.posicionar_cmp.
Uso (desde theory_sim):
  .venv-rl/bin/python -m despliegue_marco.post148.serie132.serie132 estado ida|regreso      # Δ de cada robot a su salida (OptiTrack)
  .venv-rl/bin/python -m despliegue_marco.post148.serie132.serie132 posicionar ida|regreso  # lleva a ≤ 0.25 m los que estén lejos (mueve motores)
  .venv-rl/bin/python -m despliegue_marco.post148.serie132.serie132 correr "BRAZO|MN" ida|regreso   # sólo si los 4 están a ≤ 0.25 m
  .venv-rl/bin/python -m despliegue_marco.post148.serie132.serie132 validez TAG              # armado < 2 s, NO ARRANCA, llegadas
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
os.environ.setdefault('SWAN_DIRECTO', '1')
os.environ.setdefault('SWAN_SESION', 'sesion_20261210')
PY = str(RAIZ / '.venv-rl' / 'bin' / 'python')
SES = RAIZ / 'despliegue_v14' / 'registros' / os.environ['SWAN_SESION']
LOGS = Path(__file__).resolve().parent / 'logs'
TOL = 0.25          # §132: radio de LLEGO, rumbo libre

# §132, 19:55: r1 se apagó (batería) ⇒ el usuario sigue con r2, r3, r4. Con `export SERIE132_SIN_R1=1` (NO uses SWAN_ROBOTS: el congelado
# comparadores/corrida.py sólo acepta 1,2,3,4 o 1,3,4) se parchean EN MEMORIA comparadores.corrida.ROBOTS = (2,3,4) y plan_de → planes sin r1
# de esta carpeta (mismas esquinas, metas y σ que los congelados de 4 robots). Ningún archivo congelado cambia.
sys.path.insert(0, str(RAIZ))
os.environ.setdefault('SWAN_SERIE', 'b')       # igual que con 4 robots (posicionar_cmp); ROBOTS del posicionador se sobrescribe
from comparadores import corrida as _C  # noqa: E402
if os.environ.get('SERIE132_SIN_R1') == '1':
    _AQUI = Path(__file__).resolve().parent
    _C.ROBOTS = (2, 3, 4)
    _C.plan_de = lambda sentido: _AQUI / ('plan_%s_sin_r1.json' % sentido)
ROBOTS = _C.ROBOTS


def estado(sentido, brazo='V15a|MN'):
    out = subprocess.run([PY, '-m', 'despliegue_marco.post148.corrida_b12', '--brazo', brazo, '--sentido', sentido, '--seco'],
                         cwd=RAIZ, capture_output=True, text=True, timeout=90).stdout
    filas = [l for l in out.splitlines() if l.startswith('robot')]
    D = {}
    for l in filas:
        m = re.search(r'robot(\d).*Δ ([\d.]+) m', l)
        if m:
            D[int(m.group(1))] = float(m.group(2))
    print('\n'.join(filas))
    lejos = [r for r in ROBOTS if D.get(r) is None or D[r] > TOL]
    print('EN POSICIÓN (≤ %.2f m, rumbo libre)' % TOL if not lejos else 'LEJOS: %s' % lejos, flush=True)
    return lejos


def posicionar(sentido):
    from comparadores import corrida as C
    from comparadores import posicionar_cmp as P
    P.SC.TOL_D, P.SC.TOL_TH = TOL, 180.0
    return P.posicionar(C.salidas(sentido))


def validez(tag):
    res = {}
    for r in ROBOTS:
        f = SES / ('%s_r%d.jsonl' % (tag, r))
        if not f.exists():
            res[r] = 'SIN REGISTRO'
            continue
        T = [d for d in map(json.loads, f.open()) if d.get('k') == 'tick']
        a = [d['t'] for d in T if d.get('estado') == 'ARMADO']
        res[r] = round(a[0] - T[0]['t'], 1) if a and T else None
    arm = [v for v in res.values() if isinstance(v, float)]
    ok = len(arm) == len(ROBOTS) and max(arm) - min(arm) < 2.0
    outs = ' '.join((SES / ('%s_r%d.out' % (tag, r))).read_text(errors='ignore') for r in ROBOTS
                    if (SES / ('%s_r%d.out' % (tag, r))).exists())
    noarr = 'NO ARRANCA' in outs
    print('armado (s desde el primer tick, por robot):', res)
    print('VALIDEZ armado<2s: %s | NO ARRANCA: %s => %s' % (ok, noarr, 'VÁLIDA (a reserva de analizar_fisico_b12)'
                                                             if ok and not noarr else 'INVÁLIDA'))
    return ok and not noarr


def correr(brazo, sentido):
    if os.environ.get('SERIE132_SIN_R1') == '1':
        print('Con SERIE132_SIN_R1=1 usa serie132/correr_hasta_llegar.py (aplica el plan sin r1 en el mismo proceso).')
        return 2
    if estado(sentido, brazo):
        print('NO SE LANZA: hay robots fuera de %.2f m (posicionar o pedir al usuario que los acerque)' % TOL)
        return 3
    LOGS.mkdir(exist_ok=True)
    log = LOGS / ('%s_%s.log' % (brazo.replace('|', '_'), sentido))
    i = 1
    while log.exists():
        i += 1
        log = LOGS / ('%s_%s_%d.log' % (brazo.replace('|', '_'), sentido, i))
    with log.open('w') as fh:
        rc = subprocess.run([PY, '-m', 'despliegue_marco.post148.corrida_b12', '--brazo', brazo, '--sentido', sentido, '--forzar'],
                            cwd=RAIZ, stdout=fh, stderr=subprocess.STDOUT).returncode
    txt = log.read_text(errors='ignore')
    print('log:', log, 'rc', rc)
    for l in txt.splitlines():
        if re.search(r'LLEGO:|ALTO:|LISTO|ticks \d+|NO ARRANCA', l) and 'edades' not in l:
            print(l)
    m = re.search(r'LISTO (\S+)', txt)
    if m:
        validez(m.group(1))
    return rc


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    sub = a[0]
    if sub == 'estado':
        sys.exit(1 if estado(a[1]) else 0)
    if sub == 'posicionar':
        sys.exit(0 if posicionar(a[1]) else 1)
    if sub == 'correr':
        sys.exit(correr(a[1], a[2]))
    if sub == 'validez':
        sys.exit(0 if validez(a[1]) else 1)
    sys.exit(__doc__)
