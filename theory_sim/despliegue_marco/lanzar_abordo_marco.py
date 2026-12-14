#!/usr/bin/env python3
"""[paquete 2, findings §AAAAAA-129] Lanzador de la LAPTOP para el marco común a bordo. Es el de despliegue_v15/lanzar_abordo_v15.py
(OptiTrack sólo para la pose inicial, archivo de rescate, vigilancia de separaciones, ALTO a todos con Ctrl-C) con UN cambio: cada robot
corre despliegue_marco/abordo_marco.sh control -> controlador_marco.py --planificador P --marco M. Las funciones auxiliares se importan
de lanzar_abordo_v15 (no se copian); main() es la de ese archivo con la construcción del comando cambiada.
Uso (desde theory_sim, con export SWAN_SESION=sesion_AAAAMMDD):
  .venv-rl/bin/python despliegue_marco/lanzar_abordo_marco.py --tag X --planificador ORCA --marco MN \
      --plan comparadores/plan_comparacion_ida.json [--duracion 90] [--solo-observar]
"""
import argparse
import itertools
import json
import math
import signal
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from despliegue_v15 import lanzar_abordo_v15 as LV  # noqa: E402

SUP, SES, PUERTO, RSSH, GEOCERCA = LV.SUP, LV.SES, LV.PUERTO, LV.RSSH, LV.GEOCERCA
pose_ot, ultimo_cuadro, ssh, alto_todos = LV.pose_ot, LV.ultimo_cuadro, LV.ssh, LV.alto_todos
ABORDO_MARCO = '~/v14a/theory_sim/despliegue_marco/abordo_marco.sh'
PLANIFICADORES = ('V15a', 'B1', 'B1h', 'ORCA', 'AVOCADO', 'BBPSO', 'ORCA_R', 'AVOCADO_R', 'BBPSO_R')
MARCOS = ('M15', 'MN', 'M0')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--planificador', required=True, choices=PLANIFICADORES)
    ap.add_argument('--marco', required=True, choices=MARCOS)
    ap.add_argument('--plan', required=True)
    ap.add_argument('--duracion', type=float, default=90)
    ap.add_argument('--hasta-llegar', action='store_true')
    ap.add_argument('--umbral', type=float, default=0.40, help='separación mínima entre centros para el ALTO de emergencia (m)')
    ap.add_argument('--solo-observar', action='store_true', help='los controladores calculan y registran pero nunca arman')
    ap.add_argument('--sin-rescate', action='store_true', help='OptiTrack sólo da la pose inicial (sin archivo de rescate)')
    ap.add_argument('--mapa', default='mapa_arena_20261119b.npz', help='archivo en arena_loc/ (b = arena actual, 22:30)')
    ap.add_argument('--con-bloqueos', action='store_true',
                    help='vuelve a los bloqueos anteriores (FALLO por ticks lentos, datos > 0.5 s, T_INV 3 s, ALTO automático de la laptop). '
                         'Por omisión (pedido del usuario 2026-11-19): SIN bloqueos; sólo Ctrl-C detiene a todos')
    ap.add_argument('--registrar-barridos', action='store_true', help='guardar barridos crudos a bordo (más CPU y SD)')
    a = ap.parse_args()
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
        extra = ['--planificador', a.planificador, '--marco', a.marco, '--sigma', str(p.get('sigma', 0.5)), '--v_max', '0.20',
                 '--meta=%g,%g' % tuple(p['meta']), '--fuente-pose', 'mapa', '--pose-inicial=%.4f,%.4f,%.2f' % (x, y, math.degrees(th)),
                 '--rayos-invertidos', '--duracion', '%g' % a.duracion, '--mapa', '/ts/arena_loc/' + a.mapa]
        if not a.sin_rescate:
            extra += ['--archivo-rescate', '/reg/rescate.txt']
        if not a.con_bloqueos:
            extra.append('--sin-bloqueos')
        if not a.registrar_barridos:
            extra.append('--no-registrar-barridos')
        for flag, on in (('--hasta-llegar', a.hasta_llegar), ('--solo-observar', a.solo_observar)):
            if on:
                extra.append(flag)
        cmds[r] = '%s control robot%d %d %s_r%d %s' % (ABORDO_MARCO, r, PUERTO[r], a.tag, r, ' '.join(extra))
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
