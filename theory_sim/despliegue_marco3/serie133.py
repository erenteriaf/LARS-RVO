#!/usr/bin/env python3
"""[findings §AAAAAA-133, B3] Ayudante de la serie física del paquete 3 (como post148/serie132, sin tocar nada congelado).
Corre todo EN ESTE PROCESO por despliegue_marco3.corrida_m3 (lanzar_m3: barrera GO; abordo_m3: I1–I3; siempre --hasta-llegar).

  export SWAN_RED=orin SWAN_SESION=sesion_AAAAMMDD [SERIE133_SIN_R1=1]       (desde theory_sim; red de la Orin)
  export SWAN_DIRECTO=1 SWAN_SESION=sesion_AAAAMMDD [SERIE133_SIN_R1=1]      (sin Orin: robots en DroneOps)
  .venv-rl/bin/python -m despliegue_marco3.serie133 estado ida|regreso            # Δ de cada robot a su salida (OptiTrack)
  .venv-rl/bin/python -m despliegue_marco3.serie133 posicionar ida|regreso        # MUEVE MOTORES: lleva a ≤ 0.25 m a los lejanos
  .venv-rl/bin/python -m despliegue_marco3.serie133 g4 "BRAZO|MARCO"              # pasada de 20 s sin armar + G4′
  .venv-rl/bin/python -m despliegue_marco3.serie133 correr "BRAZO|MARCO" ida|regreso   # sólo si todos están a ≤ 0.25 m
  .venv-rl/bin/python -m despliegue_marco3.serie133 validez TAG                   # análisis adaptado de esa corrida (OT alineado)
  .venv-rl/bin/python -m despliegue_marco3.serie133 plan                          # orden de la serie y qué ya se corrió
Con SERIE133_SIN_R1=1 se usan los planes sin r1 de post148/serie132 (mismas esquinas, metas y σ) y robots (2, 3, 4).
"""
import functools
import io
import json
import os
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
# Red (2026-12-11): SWAN_RED=orin ⇒ robots en el hotspot de la Orin (host_environment, 10.42.0.1N) y rssh.sh salta por la Orin (USB
# 192.168.55.1); se QUITA SWAN_DIRECTO aunque venga exportado. Sin SWAN_RED (o =droneops) queda como el 10-dic: SWAN_DIRECTO=1.
if os.environ.get('SWAN_RED', '').lower() == 'orin':
    os.environ.pop('SWAN_DIRECTO', None)
else:
    os.environ.setdefault('SWAN_DIRECTO', '1')
os.environ.setdefault('SWAN_SERIE', 'b')
PY = str(RAIZ / '.venv-rl' / 'bin' / 'python')
TOL = 0.25                                            # §132/§133: radio de LLEGO, rumbo libre
from comparadores import corrida as C  # noqa: E402

if os.environ.get('SERIE133_SIN_R1') == '1':
    _P132 = RAIZ / 'despliegue_marco' / 'post148' / 'serie132'
    C.ROBOTS = (2, 3, 4)
    C.plan_de = lambda sentido: _P132 / ('plan_%s_sin_r1.json' % sentido)
    C.bajar = functools.partial(C.bajar, robots=C.ROBOTS)
    C.resumen = functools.partial(C.resumen, robots=C.ROBOTS)
ROBOTS = C.ROBOTS
from despliegue_marco3 import corrida_m3 as CM3  # noqa: E402  (parchea corrida_marco: lanzar_m3 + --hasta-llegar)

# Orden propuesto (§133 B3): 4 brazos en bloques intercalados, sentido alternado; cada bloque deja a los robots en la salida del siguiente.
# Los brazos de los comparadores se fijan con G-S (resultados/sim_149_m3.analisis.json): X_0|M0 si pasa, si no X_A|MN.
BLOQUES = [('V15a|M15', 'ORCA', 'AVOCADO', 'BBPSO'), ('BBPSO', 'V15a|M15', 'ORCA', 'AVOCADO'),
           ('AVOCADO', 'BBPSO', 'V15a|M15', 'ORCA'), ('ORCA', 'AVOCADO', 'BBPSO', 'V15a|M15')]


def brazo_fisico(X):
    if '|' in X:
        return X
    f = RAIZ / 'despliegue_marco3' / 'resultados' / 'sim_149_m3.analisis.json'
    if not f.exists():
        raise SystemExit('falta %s: corre el análisis de 149 M (G-S decide el brazo de %s)' % (f, X))
    return json.loads(f.read_text())['G_S']['%s_0' % X]['brazo_fisico']


def orden():
    out, k = [], 0
    for b in BLOQUES:
        for X in b:
            out.append((brazo_fisico(X), 'ida' if k % 2 == 0 else 'regreso'))
            k += 1
    return out


def estado(sentido, brazo='V15a|M15'):
    buf = io.StringIO()
    with redirect_stdout(buf):
        CM3.CR.main(['--brazo', brazo, '--sentido', sentido, '--seco'])
    filas = [ln for ln in buf.getvalue().splitlines() if ln.startswith('robot')]
    D = {}
    for ln in filas:
        m = re.search(r'robot(\d).*Δ ([\d.]+) m', ln)
        if m:
            D[int(m.group(1))] = float(m.group(2))
    print('\n'.join(filas))
    lejos = [r for r in ROBOTS if D.get(r) is None or D[r] > TOL]
    print('EN POSICIÓN (≤ %.2f m, rumbo libre)' % TOL if not lejos else 'LEJOS: %s' % lejos, flush=True)
    return lejos


def posicionar(sentido):
    from comparadores import posicionar_cmp as P
    P.SC.TOL_D, P.SC.TOL_TH = TOL, 180.0
    return P.posicionar(C.salidas(sentido))


def g4(brazo):
    sup = C.sesion()
    antes = set(p.name for p in sup.SES.glob('mrcpre_*_lanzador.jsonl'))
    CM3.CR.main(['--precalentar', '--brazo', brazo])
    nuevos = sorted(set(p.name for p in sup.SES.glob('mrcpre_*_lanzador.jsonl')) - antes)
    if not nuevos:
        print('G4′: no apareció la pasada mrcpre_*')
        return False
    tag = nuevos[-1][:-len('_lanzador.jsonl')]
    rc = subprocess.run([PY, '-m', 'despliegue_marco3.analisis.analizar_fisico_m3', '--g4p', tag], cwd=RAIZ).returncode
    return rc == 0


def validez(tag):
    return subprocess.run([PY, '-m', 'despliegue_marco3.analisis.analizar_fisico_m3', '--tags', tag], cwd=RAIZ).returncode == 0


def correr(brazo, sentido):
    if estado(sentido, brazo):
        print('NO SE LANZA: hay robots fuera de %.2f m (posicionar o acercarlos a mano)' % TOL, flush=True)
        return 3
    sup = C.sesion()
    pl, mc = brazo.split('|')
    antes = set(p.name for p in sup.SES.glob('mrc_%s_%s_*_lanzador.jsonl' % (pl, mc)))
    rc = CM3.CR.main(['--brazo', brazo, '--sentido', sentido, '--forzar'])
    nuevos = sorted(set(p.name for p in sup.SES.glob('mrc_%s_%s_*_lanzador.jsonl' % (pl, mc))) - antes)
    if nuevos:
        tag = nuevos[-1][:-len('_lanzador.jsonl')]
        go = sup.SES / ('%s_go.json' % tag)
        print('barrera:', go.read_text() if go.exists() else 'sin registro de GO', flush=True)
        if os.environ.get('SERIE_RAPIDA') == '1':       # [11-dic ~20:00, usuario: «reduce el tiempo entre corridas»]
            subprocess.Popen(['nice', '-n', '10', PY, '-m', 'despliegue_marco3.analisis.analizar_fisico_m3', '--tags', tag],
                             cwd=RAIZ, stdout=open(sup.SES / ('%s_validez.out' % tag), 'w'), stderr=subprocess.STDOUT,
                             start_new_session=True)
            print('validez en segundo plano -> %s_validez.out' % tag, flush=True)
        else:
            validez(tag)
    return rc


def plan():
    sup = C.sesion()
    hechos = {}
    ida = json.loads(Path(C.plan_de('ida')).read_text())
    for p in sorted(sup.SES.glob('mrc_*_lanzador.jsonl'), key=lambda q: q.stat().st_mtime):
        t = p.name[:-len('_lanzador.jsonl')]
        L = [json.loads(x) for x in p.open()]
        a = next((d for d in L if d.get('k') == 'arranque'), None)
        if a:
            pl, mc, _ = t[4:].rsplit('_', 2)
            m2 = {d['robot']: list(d['meta']) for d in a['plan']}
            s = 'ida' if all(m2.get(d['robot']) == list(d['meta']) for d in ida) else 'regreso'
            hechos.setdefault((pl + '|' + mc, s), []).append(t)
    vistos = {}
    for i, (b, s) in enumerate(orden(), 1):
        k = vistos[(b, s)] = vistos.get((b, s), 0) + 1
        h = hechos.get((b, s), [])
        print('%2d  %-14s %-8s %s' % (i, b, s, ('hecha: %s' % h[k - 1]) if len(h) >= k else 'pendiente'))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    sub = a[0]
    if sub == 'estado':
        sys.exit(1 if estado(a[1]) else 0)
    if sub == 'posicionar':
        sys.exit(0 if posicionar(a[1]) else 1)
    if sub == 'g4':
        sys.exit(0 if g4(a[1]) else 1)
    if sub == 'correr':
        sys.exit(correr(a[1], a[2]))
    if sub == 'validez':
        sys.exit(0 if validez(a[1]) else 1)
    if sub == 'plan':
        sys.exit(plan())
    sys.exit(__doc__)
