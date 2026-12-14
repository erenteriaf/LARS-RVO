#!/usr/bin/env python3
"""[2026-11-19] Lanzador de la LAPTOP para el despliegue A BORDO (mando de sesión + observador; nunca en el lazo de control).

Cada robot corre a bordo relevo + controlador_v14 con --fuente-pose mapa (ICP contra el mapa de la arena, marco de OptiTrack).
La laptop sólo:
  1. lee OptiTrack al arrancar y le da a cada robot su pose inicial (--pose-inicial), su meta y la orden de arrancar (todos a la vez);
  2. mantiene en cada robot un archivo de RESCATE con su pose de OptiTrack (~2 Hz) que el robot lee ÚNICAMENTE si lleva > 1 s sin
     localizarse (decisión del usuario: OptiTrack sólo ayuda al inicio y cuando el robot se pierde; cada uso queda contado a bordo);
  3. mide con OptiTrack y, como paro de emergencia, manda ALTO a todos si dos robots quedan a < --umbral m entre centros, si uno sale
     de la geocerca, si OptiTrack se congela o si el usuario pulsa Ctrl-C.
La vigilancia usa sólo POSICIONES (no se cae si Motive marca inclinado un cuerpo).

Uso (desde theory_sim):
  .venv-rl/bin/python despliegue_abordo/lanzar_abordo.py --tag X --modo alfa|mov \
      --plan '[{"robot":3,"meta":[-1.1,-1.1],"sigma":0.5}, ...]' [--duracion 90] [--hasta-llegar] [--solo-observar] [--sin-rescate]
[2026-11-23] comparadores NO-RL PUROS con la misma infraestructura a bordo (mapa+ICP, rescate, sin bloqueos, desconocidos, registro):
  .venv-rl/bin/python despliegue_abordo/lanzar_abordo.py --tag X --metodo orca|avocado|bbpso|bbpso_voraz --config literal|reajustado --plan …
  (sin --modo; se ignoran las opciones propias del núcleo V14: --paquete, --r-robot, rodeo, parar-en-llegada, meta-ocupada, desbloqueo)
"""
import argparse
import concurrent.futures
import itertools
import json
import math
import signal
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
sys.path.insert(0, str(ROOT))
from analisis_arena import corrida_20261119 as SUP  # noqa: E402  (FlujoCSV, CAL, CSV_OT)

PUERTO = {1: 47811, 2: 47812, 3: 47813, 4: 47814}
SES = SUP.SES
RSSH = str(AQUI / 'rssh.sh')
ABORDO = '~/v14a/theory_sim/despliegue_abordo/abordo.sh'
GEOCERCA = 1.85            # |x|, |y| máximos de un centro de robot (marco OptiTrack)


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz)


def pose_ot(row, robot):
    """(x, y, rumbo_rad, inclinación_grados) del robot con su q_ref y desfase de la sesión; el rumbo se calcula aunque el cuerpo de Motive
    aparezca inclinado (sólo se usa para AYUDAR a ubicarse; la inclinación se informa)."""
    _, qr, dsf, _ = SUP.CAL[robot]
    q = tuple(float(row[k]) for k in ('qx', 'qy', 'qz', 'qw'))
    r = tuple(float(v) for v in qr.split(','))
    c = qmul(q, (-r[0], -r[1], -r[2], r[3]))
    x, y, z, w = c
    ex = (1 - 2*(y*y + z*z), 2*(x*y + w*z))                      # eje x del robot en el mundo
    ezz = 1 - 2*(x*x + y*y)
    th = math.atan2(ex[1], ex[0]) + math.radians(dsf)
    return float(row['x']), float(row['y']), math.atan2(math.sin(th), math.cos(th)), math.degrees(math.acos(max(-1.0, min(1.0, ezz))))


def ultimo_cuadro(flow, espera=0.4):
    time.sleep(espera)
    flow.leer()
    return flow.ultimo or {}


def ssh(robot, cmd, **kw):
    return subprocess.run([RSSH, 'r%d' % robot, cmd], capture_output=True, text=True, **kw)


def alto_todos(robots, motivo):
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(robots)) as ex:
        res = list(ex.map(lambda r: (r, ssh(r, '%s alto %s' % (ABORDO, motivo.replace(' ', '_')[:40]), timeout=20).stdout.strip()), robots))
    return dict(res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--modo', choices=('alfa', 'mov', 'nominal'), default=None)
    ap.add_argument('--metodo', choices=('orca', 'avocado', 'bbpso', 'bbpso_voraz'), default=None,
                    help='[2026-11-23] comparador NO-RL puro (comparadores/) en vez del núcleo V14')
    ap.add_argument('--config', choices=('literal', 'reajustado'), default=None, help='configuración del comparador (comparadores/configs.py)')
    ap.add_argument('--plan', required=True)
    ap.add_argument('--duracion', type=float, default=90)
    ap.add_argument('--hasta-llegar', action='store_true')
    ap.add_argument('--umbral', type=float, default=0.40, help='separación mínima entre centros para el ALTO de emergencia (m)')
    ap.add_argument('--solo-observar', action='store_true', help='los controladores calculan y registran pero nunca arman')
    ap.add_argument('--sin-rescate', action='store_true', help='OptiTrack sólo da la pose inicial (sin archivo de rescate)')
    ap.add_argument('--sin-mejoras', action='store_true', help='apaga C1–C4 de v14r')
    ap.add_argument('--paquete', choices=('v14r', 'v14s'), default='v14r', help='v14s = radio de protección entre robots 0.10 m')
    ap.add_argument('--mapa', default='mapa_arena_20261119b.npz', help='archivo en arena_loc/ (b = arena actual, 22:30)')
    ap.add_argument('--r-robot', type=float, default=None, help='[v14s] radio de protección entre robots (m)')
    ap.add_argument('--sin-rodeo', action='store_true',
                    help='apaga C4; por omisión C4 activo SÓLO sin robots en movimiento a < 1.5 m (--rodeo-estatico)')
    ap.add_argument('--sin-parar-en-llegada', action='store_true')
    ap.add_argument('--desbloqueo', type=float, default=2.0, help='C5 giro de desbloqueo (s; 0 = apagado)')
    ap.add_argument('--sin-desconocidos', action='store_true', help='no tratar como robots los objetos fuera del mapa')
    ap.add_argument('--meta-ocupada', type=float, default=0.35,
                    help='C3: radio (m) alrededor de la meta en que una pista la «ocupa» (v14r: 0.5; 0.35 evita tomar la tabla de la esquina por robot)')
    ap.add_argument('--con-bloqueos', action='store_true',
                    help='vuelve a los bloqueos anteriores (FALLO por ticks lentos, datos > 0.5 s, T_INV 3 s, ALTO automático de la laptop). '
                         'Por omisión (pedido del usuario 2026-11-19): SIN bloqueos; sólo Ctrl-C detiene a todos')
    ap.add_argument('--registrar-barridos', action='store_true', help='guardar barridos crudos a bordo (más CPU y SD)')
    a = ap.parse_args()
    if (a.modo is None) == (a.metodo is None):
        ap.error('elige exactamente uno: --modo (V14) o --metodo (comparador)')
    if a.metodo is not None and a.config is None:
        ap.error('--metodo requiere --config literal|reajustado')
    if not a.tag.replace('_', '').isalnum():
        ap.error('tag sólo letras/números/_')
    plan = json.loads(Path(a.plan).read_text() if a.plan.endswith('.json') else a.plan)
    robots = [p['robot'] for p in plan]
    if len(set(robots)) != len(robots) or any(r not in PUERTO for r in robots):
        ap.error('robots repetidos o desconocidos')
    SES.mkdir(parents=True, exist_ok=True)
    log = open(SES / ('%s_lanzador.jsonl' % a.tag), 'x')

    def ev(k, **kw):
        log.write(json.dumps(dict(k=k, t=time.monotonic(), utc=time.time(), **kw), ensure_ascii=False) + '\n')
        log.flush()

    flow = SUP.FlujoCSV(SUP.CSV_OT)
    fr = ultimo_cuadro(flow)
    inicio = {}
    for r in robots:
        body = SUP.CAL[r][0]
        if body not in fr or int(fr[body]['valido']) != 1:
            ap.error('OptiTrack no ve a robot%d' % r)
        if time.monotonic() - float(fr[body]['mono']) > 0.5:
            ap.error('OptiTrack congelado')
        inicio[r] = pose_ot(fr[body], r)
    print('pose inicial (OptiTrack):', {r: '(%.2f, %.2f, %.0f°) incl %.0f°' % (p[0], p[1], math.degrees(p[2]), p[3]) for r, p in inicio.items()},
          flush=True)
    cmds = {}
    for p in plan:
        r = p['robot']
        x, y, th, _ = inicio[r]
        if a.metodo is not None:                              # [2026-11-23] comparador puro: mismos datos e infraestructura que V14
            # semilla del ruido de AVOCADO distinta por robot (auditoría §110); BB-PSO ya separa robots por id (base 1009 como en la sim)
            extra = ['--metodo', a.metodo, '--config', a.config] + (['--semilla', str(r)] if a.metodo in ('orca', 'avocado') else []) + ['--sigma', str(p.get('sigma', 0.5)), '--v_max', '0.20',
                     '--meta=%g,%g' % tuple(p['meta']), '--fuente-pose', 'mapa', '--pose-inicial=%.4f,%.4f,%.2f' % (x, y, math.degrees(th)),
                     '--rayos-invertidos', '--duracion', '%g' % a.duracion, '--mapa', '/ts/arena_loc/' + a.mapa]
            if not a.sin_rescate:
                extra += ['--archivo-rescate', '/reg/rescate.txt']
            if not a.con_bloqueos:
                extra.append('--sin-bloqueos')
            if not a.sin_desconocidos:
                extra.append('--desconocidos')
            if not a.registrar_barridos:
                extra.append('--no-registrar-barridos')
            for flag, on in (('--hasta-llegar', a.hasta_llegar), ('--solo-observar', a.solo_observar)):
                if on:
                    extra.append(flag)
            cmds[r] = '%s comparador robot%d %d %s_r%d %s' % (ABORDO, r, PUERTO[r], a.tag, r, ' '.join(extra))
            continue
        extra = ['--modo', a.modo, '--sigma', str(p.get('sigma', 0.5)), '--v_max', '0.20', '--paquete', a.paquete,
                 '--meta=%g,%g' % tuple(p['meta']), '--fuente-pose', 'mapa', '--pose-inicial=%.4f,%.4f,%.2f' % (x, y, math.degrees(th)),
                 '--rayos-invertidos', '--duracion', '%g' % a.duracion]
        if not a.sin_rescate:
            extra += ['--archivo-rescate', '/reg/rescate.txt']
        if r == 1:
            pass                                              # robot1: el relevo a bordo ya usa /odom y /cmd_vel
        if not a.con_bloqueos:
            extra += ['--sin-bloqueos', '--t-inv-nominal', '0', '--d-encuentro', '1.6']
        if a.r_robot is not None:
            extra += ['--r-robot', '%g' % a.r_robot]
        extra += ['--mapa', '/ts/arena_loc/' + a.mapa] + (['--no-rodeo'] if a.sin_rodeo else ['--rodeo', '--rodeo-estatico'])
        if not a.sin_parar_en_llegada:
            extra.append('--parar-en-llegada')
        extra += ['--meta-ocupada', '%g' % a.meta_ocupada, '--desbloqueo', '%g' % a.desbloqueo]
        if not a.sin_desconocidos:
            extra.append('--desconocidos')
        if not a.registrar_barridos:
            extra.append('--no-registrar-barridos')
        for flag, on in (('--hasta-llegar', a.hasta_llegar), ('--solo-observar', a.solo_observar), ('--sin-mejoras', a.sin_mejoras)):
            if on:
                extra.append(flag)
        cmds[r] = '%s control robot%d %d %s_r%d %s' % (ABORDO, r, PUERTO[r], a.tag, r, ' '.join(extra))
    ev('arranque', plan=plan, inicio=inicio, comandos=cmds, args=vars(a))
    rescate = {}
    if not a.sin_rescate:                                     # un SSH persistente por robot: escribe su pose de OptiTrack en un archivo
        for r in robots:
            rescate[r] = subprocess.Popen([RSSH, 'r%d' % r, 'F=~/v14a/registros/rescate.txt; while read -r l; do echo "$l" > $F.tmp && mv -f $F.tmp $F; done'],
                                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
    procs, outs = {}, {}
    for r, c in cmds.items():                                 # arranque simultáneo
        outs[r] = open(SES / ('%s_r%d.out' % (a.tag, r)), 'x')
        procs[r] = subprocess.Popen([RSSH, 'r%d' % r, c], stdin=subprocess.DEVNULL, stdout=outs[r], stderr=subprocess.STDOUT)
    print('ARRANCADOS:', robots, flush=True)
    motivo, mins, t0, last, last_resc = 'terminación normal', {}, time.monotonic(), 0.0, 0.0

    def stop(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        while any(p.poll() is None for p in procs.values()):
            frames = flow.leer() or []
            for f in frames:
                ts = max(float(x['mono']) for x in f.values())
                pos = {}
                for r in robots:
                    b = SUP.CAL[r][0]
                    if b in f and int(f[b]['valido']) == 1:
                        pos[r] = (float(f[b]['x']), float(f[b]['y']))
                        if a.con_bloqueos and max(abs(pos[r][0]), abs(pos[r][1])) > GEOCERCA:
                            raise RuntimeError('geocerca: robot%d en %s' % (r, pos[r]))
                ds = {'%d-%d' % (i, j): math.dist(pos[i], pos[j]) for i, j in itertools.combinations(sorted(pos), 2)}
                for k, d in ds.items():
                    mins[k] = min(mins.get(k, math.inf), d)
                    if a.con_bloqueos and d < a.umbral:
                        raise RuntimeError('separación %s = %.3f m < %.2f' % (k, d, a.umbral))
                ev('pose_ot', pos=pos, distancias=ds, mono=ts)
            if a.con_bloqueos and flow.ultimo and time.monotonic() - max(float(x['mono']) for x in flow.ultimo.values()) > 1.0:
                raise RuntimeError('OptiTrack congelado > 1 s')
            if rescate and time.monotonic() - last_resc > 0.5 and flow.ultimo:
                last_resc = time.monotonic()
                for r, pr in rescate.items():
                    b = SUP.CAL[r][0]
                    if b in flow.ultimo and int(flow.ultimo[b]['valido']) == 1 and pr.poll() is None:
                        x, y, th, _ = pose_ot(flow.ultimo[b], r)
                        try:
                            pr.stdin.write('%.4f %.4f %.5f\n' % (x, y, th))
                            pr.stdin.flush()
                        except BrokenPipeError:
                            pass
            if time.monotonic() - last > 5:
                last = time.monotonic()
                print(json.dumps(dict(t=round(last - t0, 1), minimas={k: round(v, 3) for k, v in mins.items()})), flush=True)
            if not a.hasta_llegar and time.monotonic() - t0 > a.duracion + 240:
                raise RuntimeError('plazo total excedido')
            time.sleep(0.05)
    except KeyboardInterrupt:
        motivo = 'Ctrl-C del usuario'
    except Exception as e:                                     # noqa: BLE001
        motivo = str(e)
    finally:
        if motivo != 'terminación normal':
            print('ALTO A TODOS:', motivo, flush=True)
            ev('alto', motivo=motivo, acks=alto_todos(robots, motivo))
        for p in procs.values():
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.terminate()
        for pr in rescate.values():
            try:
                pr.stdin.close()
            except (BrokenPipeError, OSError):
                pass
            pr.terminate()
        for o in outs.values():
            o.close()
        res = {r: [ln for ln in (SES / ('%s_r%d.out' % (a.tag, r))).read_text().splitlines()
                   if 'LLEGO:' in ln or 'FALLO' in ln or 'ALTO:' in ln or 'localización por mapa' in ln][:4] for r in robots}
        ev('fin', motivo=motivo, minimas=mins, resultado=res)
        print(json.dumps(dict(fin=motivo, minimas={k: round(v, 3) for k, v in mins.items()}, resultado=res), ensure_ascii=False, indent=1),
              flush=True)
    return 0 if motivo == 'terminación normal' else 1


if __name__ == '__main__':
    sys.exit(main())
