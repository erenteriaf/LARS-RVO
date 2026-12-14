#!/usr/bin/env python3
"""[2026-11-19] Barrido de configuraciones del Intercambio diagonal ×4 a bordo (pedido del usuario: probar modelos α y M y configuraciones hasta
encontrar la mejor). Corre una configuración tras otra alternando ida y regreso (cada corrida empieza donde terminó la anterior), comprueba con
OptiTrack antes de cada corrida que los 4 robots estén en sus esquinas de inicio (< 0.40 m) y se detiene si alguno no llega o si algo falla.
Tras cada corrida baja los registros de los robots y agrega una fila de métricas a comparacion/barrido.csv.

Uso (desde theory_sim):  .venv-rl/bin/python despliegue_abordo/barrido_config.py --inicio regreso CONFIG [CONFIG ...]
CONFIG = modelo:radio:sigma   p. ej.  alfa:0.18:dist   mov:0.14:igual
"""
import argparse
import csv
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(AQUI))
import error_localizacion as EL  # noqa: E402
from analisis_arena import corrida_20261119 as SUP  # noqa: E402

SES = ROOT / 'despliegue_v14' / 'registros' / 'sesion_20261119'
IDA = {1: (-1.1, 1.1), 2: (1.1, 1.1), 3: (-1.1, -1.1), 4: (1.1, -1.1)}
REGRESO = {1: (1.1, -1.1), 2: (-1.1, -1.1), 3: (1.1, 1.1), 4: (-1.1, 1.1)}
SIGMA = {'dist': {1: 1.0, 2: 0.67, 3: 0.33, 4: 0.0}, 'igual': {1: 0.5, 2: 0.5, 3: 0.5, 4: 0.5}}
PY = str(ROOT / '.venv-rl' / 'bin' / 'python')
CSV = SES / 'comparacion' / 'barrido.csv'


def posiciones():
    f = SUP.FlujoCSV(SUP.CSV_OT)
    time.sleep(0.4)
    f.leer()
    return {r: (float(f.ultimo[r]['x']), float(f.ultimo[r]['y'])) for r in (1, 2, 3, 4) if r in f.ultimo}


def metricas(tag, metas, robots=(1, 2, 3, 4), obst=None):
    L = [json.loads(ln) for ln in open(SES / f'{tag}_lanzador.jsonl')]
    ot = [d for d in L if d['k'] == 'pose_ot']
    fin = [d for d in L if d['k'] == 'fin'][-1]
    filas = {}
    for r in robots:
        t = [json.loads(ln) for ln in open(SES / f'{tag}_r{r}.jsonl')]
        tk = [d for d in t if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and d.get('pose')]
        arm = next((d['t'] for d in t if d.get('que') == 'ARMADO'), None)
        lle = next((d['t'] for d in t if d.get('que') == 'LLEGO'), None)
        if arm is None or not tk:                                  # no armó: se registra como no llegada
            filas[r] = dict(llego=False, tiempo=float('nan'), recorrido=float('nan'), giro=float('nan'), inv_min=float('nan'),
                            parado=float('nan'), error_ot=float('nan'), loc_p95=float('nan'), alfa_med=float('nan'))
            continue
        last, fl, giro = 0, 0, 0.0
        for i, d in enumerate(tk):
            w = (d.get('cmd') or [0, 0])[1]
            if i:
                giro += abs(math.remainder(d['pose'][2] - tk[i - 1]['pose'][2], 2 * math.pi))
            if abs(w) >= 0.2:
                s = 1 if w > 0 else -1
                fl += bool(last and s != last)
                last = s
        O = np.array([d['pos'][str(r)] for d in ot if str(r) in d['pos']])
        largo = float(np.sum(np.linalg.norm(np.diff(O, axis=0), axis=1)))
        recta = math.dist(O[0], metas[r])
        v = np.array([abs((d.get('vw') or [0])[0]) for d in tk])
        dur = (lle or tk[-1]['t']) - arm
        To, Po, Tb, Pb, _ = EL.serie(tag, r)
        off = EL.alinear(To, Po, Tb, Pb)
        e = np.hypot(np.interp(Tb + off, To, Po[:, 0]) - Pb[:, 0], np.interp(Tb + off, To, Po[:, 1]) - Pb[:, 1])
        al = np.array([float(d.get('alfa', np.nan)) for d in tk], float)
        d_obst = float(np.min(np.hypot(O[:, 0] - obst[0], O[:, 1] - obst[1]))) if obst is not None else float('nan')
        filas[r] = dict(d_obst=d_obst, llego=lle is not None, tiempo=dur, recorrido=largo / recta, giro=math.degrees(giro), inv_min=60 * fl / dur,
                        parado=100 * float(np.mean(v < 0.02)), error_ot=math.dist(O[-1], metas[r]), loc_p95=float(np.percentile(e, 95)),
                        alfa_med=float(np.nanmedian(al)))
    return filas, min(fin['minimas'].values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inicio', choices=('ida', 'regreso'), required=True, help='sentido de la PRIMERA corrida')
    ap.add_argument('--prefijo', default='bar')
    ap.add_argument('--robots', type=int, nargs='+', default=[1, 2, 3, 4], help='robots que corren (los demás quedan como obstáculo)')
    ap.add_argument('configs', nargs='+')
    a = ap.parse_args()
    sentido = a.inicio
    nuevo = not CSV.exists()
    CSV.parent.mkdir(exist_ok=True)
    with open(CSV, 'a', newline='') as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(['corrida', 'modelo', 'radio', 'sigma', 'sentido', 'robot', 'sigma_robot', 'llego', 'tiempo_s', 'recorrido_x', 'giro_g',
                        'inv_min', 'parado_pct', 'error_final_m', 'loc_p95_m', 'alfa_med', 'sep_min_m'])
        for k, cfg in enumerate(a.configs):
            modelo, radio, sig = cfg.split(':')
            metas, ini = (IDA, REGRESO) if sentido == 'ida' else (REGRESO, IDA)
            pos = posiciones()
            lejos = {r: round(math.dist(pos[r], ini[r]), 2) for r in a.robots if r in pos and math.dist(pos[r], ini[r]) > 0.40}
            if any(r not in pos for r in a.robots) or lejos:
                print('DETENIDO: robots fuera de su esquina de inicio', lejos, flush=True)
                return 1
            tag = '%s_%s_%s_%s_%d' % (a.prefijo, modelo, radio.replace('.', ''), sig, int(time.time()) % 100000)
            plan = [dict(robot=r, meta=list(metas[r]), sigma=SIGMA[sig][r]) for r in a.robots]
            print('=== %d/%d %s (%s) ===' % (k + 1, len(a.configs), cfg, sentido), flush=True)
            cmd = [PY, str(AQUI / 'lanzar_abordo.py'), '--tag', tag, '--modo', modelo, '--paquete', 'v14s', '--r-robot', radio,
                   '--plan', json.dumps(plan), '--duracion', '90', '--registrar-barridos']
            p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=600)
            if p.returncode != 0:
                print('DETENIDO: el lanzador falló\n', p.stdout[-1500:], p.stderr[-800:], flush=True)
                return 1
            for r in a.robots:
                out = subprocess.run([str(AQUI / 'rssh.sh'), 'r%d' % r, 'cat ~/v14a/registros/%s_r%d.jsonl' % (tag, r)], capture_output=True, text=True,
                                     timeout=120)
                (SES / ('%s_r%d.jsonl' % (tag, r))).write_text(out.stdout)
            obst = pos.get(1) if 1 not in a.robots else None
            filas, sep = metricas(tag, metas, a.robots, obst)
            for r, x in filas.items():
                w.writerow([tag, modelo, radio, sig, sentido, r, SIGMA[sig][r], x['llego'], round(x['tiempo'], 1), round(x['recorrido'], 2), round(x['giro']),
                            round(x['inv_min'], 1), round(x['parado']), round(x['error_final'] if 'error_final' in x else x['error_ot'], 3),
                            round(x['loc_p95'], 3), round(x['alfa_med'], 2), round(sep, 3)])
            fh.flush()
            med = lambda c: np.mean([x[c] for x in filas.values()])   # noqa: E731
            if obst is not None:
                print('   distancia mínima al robot1 inmóvil (obstáculo): %.2f m' % min(x.get('d_obst', 9) for x in filas.values()), flush=True)
            print('%s: llegaron %d/%d | tiempo medio %.1f s (máx %.0f) | recorrido x%.2f | giro %.0f° | inv %.1f/min | sep mín %.2f m | error final %.2f m | loc p95 %.2f m'
                  % (tag, sum(x['llego'] for x in filas.values()), len(filas), med('tiempo'), max(x['tiempo'] for x in filas.values()), med('recorrido'),
                     med('giro'), med('inv_min'), sep, med('error_ot'), max(x['loc_p95'] for x in filas.values())), flush=True)
            if not all(x['llego'] for x in filas.values()):
                print('DETENIDO: no llegaron todos', flush=True)
                return 1
            sentido = 'regreso' if sentido == 'ida' else 'ida'
            time.sleep(3)
    print('BARRIDO COMPLETO', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
