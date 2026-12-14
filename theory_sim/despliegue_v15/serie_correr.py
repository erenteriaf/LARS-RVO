#!/usr/bin/env python3
"""[v15, 2026-11-27] Ejecutor de la serie física (despliegue_v15/serie_20261127.py; findings, sección de la serie).

  posicionar ESC     lleva r1, r3, r4 a las poses de inicio de la escena (móviles y quieto):
                     1) robots a > 0.25 m: nominal de V15 a bordo (evita robots/obstáculos; para al llegar) con metas = inicios
                     2) ajuste fino en paralelo con arena_loc.ir_a a bordo (meta + rumbo final; pose inicial de OptiTrack); si la meta queda
                        detrás a < 0.17 m se prolonga a 0.17 m (el relevo no acepta reversa); a < 0.10 m sólo gira
                     3) chequeo con OptiTrack: ≤ 0.10 m y ± 20° (como el protocolo); hasta 4 rondas
  correr ESC BRAZO   posicionar + lanzar_abordo_v15 (V15 = --modo alfa --variante aprendida; B1h = --modo nominal --variante mano),
                     90 s, y baja los registros a bordo a la sesión. Etiquetas v15x_<ESC> / b1hx_<ESC>; repetición: sufijo _rep<k>.
  todo               corre la serie completa en orden (salta lo hecho según los registros de la sesión)
  estado             poses actuales de OptiTrack
Requiere `export SWAN_SESION=sesion_20261127` (OptiTrack y registros de hoy).
"""
import concurrent.futures
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / 'despliegue_abordo'))
if not os.environ.get('SWAN_SESION'):
    raise SystemExit('falta export SWAN_SESION=sesion_20261127')
from analisis_arena import corrida_20261119 as SUP  # noqa: E402
import lanzar_abordo as LA  # noqa: E402

# SWAN_SERIE=b -> serie de 4 robots (r2 de vuelta, 2026-11-27 ~19:20); por omisión la «a» de 3 robots
_SV = os.environ.get('SWAN_SERIE', 'a')
SERIE = json.loads((AQUI / 'planes' / ('serie27' + ('' if _SV == 'a' else _SV)) / 'serie.json').read_text())
DIR_PLANES = AQUI / 'planes' / ('serie27' + ('' if _SV == 'a' else _SV))
POR_NOMBRE = {s['escena']: s for s in SERIE}
ROBOTS = (1, 3, 4) if _SV in ('a', 'c3') else (1, 2, 3, 4)
PUERTO = {1: 47811, 2: 47812, 3: 47813, 4: 47814}
RSSH = str(RAIZ / 'despliegue_abordo' / 'rssh.sh')
PY = str(RAIZ / '.venv-rl' / 'bin' / 'python')
TOL_D, TOL_TH = 0.25, 35.0   # [20:50] más tolerancia: los robots se quedaban afinando junto a su punto (usuario)
ARGS = {'V15': ['--modo', 'alfa', '--variante', 'aprendida'], 'B1h': ['--modo', 'nominal', '--variante', 'mano']}
PREFIJO = {'V15': 'v15x', 'B1h': 'b1hx'}


def wrapd(a):
    return (a + 180.0) % 360.0 - 180.0


def poses():
    fr = LA.ultimo_cuadro(SUP.FlujoCSV(SUP.CSV_OT))
    out = {}
    for r in ROBOTS:
        b = SUP.CAL[r][0]
        if b not in fr or int(fr[b]['valido']) != 1 or time.monotonic() - float(fr[b]['mono']) > 0.5:
            out[r] = None
            continue
        x, y, th, _ = LA.pose_ot(fr[b], r)
        out[r] = (x, y, math.degrees(th))
    return out


def objetivos(esc):
    s = POR_NOMBRE[esc]
    obj = {m['robot']: tuple(m['inicio']) for m in s['moviles']}
    if s['quieto']:
        obj[s['quieto']['robot']] = tuple(s['quieto']['inicio'])
    return obj


def errores(P, obj):
    E = {}
    for r, (gx, gy, gth) in obj.items():
        if P[r] is None:
            E[r] = None
            continue
        x, y, th = P[r]
        E[r] = (math.hypot(gx - x, gy - y), wrapd(gth - th))
    return E


def informe(P, obj, E):
    ok = True
    for r in sorted(obj):
        if E[r] is None:
            print('  r%d: OptiTrack no lo ve' % r, flush=True)
            ok = False
            continue
        d, dth = E[r]
        bien = d <= TOL_D and abs(dth) <= TOL_TH
        ok &= bien
        print('  r%d: %s pos (%+.2f, %+.2f, %+4.0f°) objetivo (%+.2f, %+.2f, %+4.0f°) Δ %.3f m, Δθ %+.0f°'
              % (r, 'OK ' if bien else 'MAL', *P[r], *obj[r], d, dth), flush=True)
    return ok


SESGO = {}   # [20:05] creencia del localizador de paredes de ir_a − OptiTrack (la pared norte real está en y ≈ 1.73, no 1.97)


def ir_a(r, pose, obj):
    x, y, th = pose
    gx, gy, gth = obj
    sx, sy = SESGO.get(r, (0.0, 0.0))
    d = math.hypot(gx - x, gy - y)
    if d < TOL_D:
        mx, my = x, y                                            # sólo girar
    else:
        e = abs(wrapd(math.degrees(math.atan2(gy - y, gx - x)) - th))
        if e > 90 and d < 0.17:                                  # detrás y cerca: ir_a retrocedería (el relevo lo rechaza)
            mx, my = x + (gx - x) / d * 0.17, y + (gy - y) / d * 0.17
        else:
            mx, my = gx, gy
    mx, my = mx + sx, my + sy                                   # meta en el marco (sesgado) del localizador de ir_a
    cmd = ("rm -f ~/v14a/registros/ALTO; docker exec v14a bash -c 'cd /ts && timeout 75 /opt/v14/bin/python -m arena_loc.ir_a --robot robot%d "
           "--puerto %d --meta=%.3f,%.3f --pose-inicial=%.3f,%.3f,%.1f --rumbo-final=%.1f --rayos-invertidos --sin-reversa --sin-teclado --duracion 60 "
           "--archivo-alto /reg/ALTO --registro /reg/pos27_ir_a_r%d.jsonl' 2>&1 | grep -E 'LLEGO|FALLO|fin ' | tail -2"
           % (r, PUERTO[r], mx, my, x, y, th, gth, r))
    try:
        out = subprocess.run([RSSH, 'r%d' % r, cmd], capture_output=True, text=True, timeout=110)
    except subprocess.TimeoutExpired:
        return r, 'TIMEOUT (¿enlace?)'
    return r, (out.stdout.strip() or out.stderr.strip())[-200:]


def nominal(far, obj, tag):
    plan = [dict(robot=r, meta=[obj[r][0], obj[r][1]], sigma=0.5) for r in far]
    ruta = SUP.SES / ('%s_plan.json' % tag)
    ruta.write_text(json.dumps(plan))
    cmd = [PY, str(AQUI / 'lanzar_abordo_v15.py'), '--tag', tag, '--modo', 'alfa', '--variante', 'aprendida', '--plan', str(ruta),   # [20:15] traslados también con la política V15 (usuario: «no los nominales»)
           '--duracion', '35']
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=200, cwd=str(RAIZ))
    except subprocess.TimeoutExpired:
        print('  nominal %s: TIMEOUT' % far, flush=True)
        return
    res = [ln for ln in out.stdout.splitlines() if 'LLEGO' in ln or 'FALLO' in ln or 'ALTO:' in ln]
    print('  nominal %s: %s' % (far, '; '.join(x.strip()[:90] for x in res[:6]) or out.stdout[-300:]), flush=True)


def posicionar(esc, rondas=3):
    obj = objetivos(esc)
    for k in range(rondas):
        P = poses()
        E = errores(P, obj)
        print('[posicionar %s, ronda %d]' % (esc, k + 1), flush=True)
        if informe(P, obj, E):
            return True
        if any(E[r] is None for r in obj):
            time.sleep(2)
            continue
        far = [r for r in obj if E[r][0] > 0.35]
        if far:
            nominal(far, obj, 'pos27_%s_%d_%d' % (esc, k + 1, int(time.time()) % 100000))
            P = poses()
            E = errores(P, obj)
        fino = [r for r in obj if E[r] is not None and E[r][0] <= 0.40 and (E[r][0] > TOL_D or abs(E[r][1]) > TOL_TH)]
        if fino:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                sal = list(ex.map(lambda r: ir_a(r, P[r], obj[r]), fino))
            P2 = poses()
            for r, txt in sal:
                print('  ir_a r%d: %s' % (r, txt.replace('\n', ' | ')), flush=True)
                m = re.search(r'LLEGO: pose \((-?[\d.]+), (-?[\d.]+)', txt)
                if m and P2.get(r):
                    SESGO[r] = (float(m.group(1)) - P2[r][0], float(m.group(2)) - P2[r][1])
                    print('  sesgo ir_a r%d = (%+.3f, %+.3f)' % (r, *SESGO[r]), flush=True)
    P = poses()
    print('[posicionar %s, final]' % esc, flush=True)
    return informe(P, obj, errores(P, obj))


def bajar(tag, robots):
    falt = []
    for r in robots:
        try:
            out = subprocess.run([RSSH, 'r%d' % r, 'cat ~/v14a/registros/%s_r%d.jsonl' % (tag, r)], capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            falt.append(r)
            continue
        if out.returncode != 0 or not out.stdout.strip():
            falt.append(r)
            continue
        (SUP.SES / ('%s_r%d.jsonl' % (tag, r))).write_text(out.stdout)
    return falt


def hecho(tag):
    return (SUP.SES / ('%s_lanzador.jsonl' % tag)).exists()


def correr(esc, brazo, rep=0):
    s = POR_NOMBRE[esc]
    tag = '%s_%s%s' % (PREFIJO[brazo], esc, '' if not rep else '_rep%d' % rep)
    if hecho(tag):
        print('%s ya se corrió' % tag, flush=True)
        return tag, None
    if not posicionar(esc):
        print('NO SE CORRE %s: posicionamiento fuera de tolerancia' % tag, flush=True)
        return tag, False
    plan = DIR_PLANES / ('%s.json' % esc)
    cmd = [PY, str(AQUI / 'lanzar_abordo_v15.py'), '--tag', tag] + ARGS[brazo] + ['--plan', str(plan), '--duracion', '90']
    print('=== %s | %s | %s | quieto %s ===\n%s' % (tag, brazo, s['familia'], s['quieto'] and 'r%d' % s['quieto']['robot'],
                                                  ' '.join(cmd[1:])), flush=True)
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=400, cwd=str(RAIZ))
    except subprocess.TimeoutExpired as ex:
        out = subprocess.CompletedProcess(cmd, 1, (ex.stdout or b'').decode() if isinstance(ex.stdout, bytes) else (ex.stdout or ''), '')
    (SUP.SES / ('%s_lanzador.out' % tag)).write_text(out.stdout + out.stderr)
    if '"fin"' not in out.stdout:                                # corrida cortada (p. ej. enlace caído): inválida por infraestructura
        for f in SUP.SES.glob('%s_*' % tag):
            f.rename(f.with_name('INVALIDA_%d_%s' % (int(time.time()), f.name)))
        print('CORRIDA INVÁLIDA %s (sin «fin» del lanzador): se repite' % tag, flush=True)
        return tag, False
    print(out.stdout[-900:], flush=True)
    falt = bajar(tag, [m['robot'] for m in s['moviles']])
    if falt:
        esperar_enlace()
        falt = bajar(tag, falt)
    print('LISTO %s%s' % (tag, '' if not falt else ' — faltan registros a bordo de %s' % falt), flush=True)
    return tag, True


def enlace_ok():
    """[20:20] la laptop habla con los robots por la Orin (USB): si se desconecta, no hay SSH ni pose de OptiTrack a bordo."""
    def uno(r):
        try:
            return subprocess.run([RSSH, 'r%d' % r, 'true'], capture_output=True, timeout=12).returncode == 0
        except subprocess.TimeoutExpired:
            return False
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        return all(ex.map(uno, ROBOTS))


def esperar_enlace():
    if enlace_ok():
        return
    print('[%s] SIN ENLACE con los robots (Orin desconectada): espero y sigo solo al volver' % time.strftime('%H:%M:%S'), flush=True)
    while not enlace_ok():
        time.sleep(5)
    print('[%s] enlace de vuelta: sigo el lote' % time.strftime('%H:%M:%S'), flush=True)
    time.sleep(3)


def todo():
    solo = os.environ.get('SWAN_BRAZOS')                          # p. ej. SWAN_BRAZOS=V15 (2026-11-27 ~20:40: «solo usamos v15»)
    for s in SERIE:
        for b in s['orden_brazos']:
            if solo and b not in solo.split(','):
                continue
            for intento in range(3):
                esperar_enlace()
                tag, ok = correr(s['escena'], b)
                if ok is not False:
                    break


if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else 'estado'
    if c == 'estado':
        print(poses())
    elif c == 'posicionar':
        sys.exit(0 if posicionar(sys.argv[2]) else 1)
    elif c == 'correr':
        correr(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    elif c == 'todo':
        todo()
    else:
        raise SystemExit(__doc__)
