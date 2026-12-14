#!/usr/bin/env python3
"""[2026-11-29, findings §AAAAAA-128, punto J5] Reproducción FUERA DE LÍNEA, tick por tick, de ORCA / AVOCADO con lo registrado a bordo en
la serie `ser_*` del 2026-11-27, y contrafactuales. No toca ningún archivo congelado: importa `metodos.avocado_dd`, `adaptador` y
`v12b_v3.geom` tal cual y repite lo que hace `AdaptadorComparador.preparar` con las entradas registradas.

Entradas por tick (registro a bordo): `pistas_robot` (marco del robot) e ids de `pistas`, `d_meta`, `beta`, `od` (rumbo de odometría =
marco F del adaptador), `pose` (ICP) y la v_H comprometida del tick ANTERIOR (`vH_robot` del evento `comparador`, girada a F).
Estructura: los barridos NO se registraron (`--no-registrar-barridos`): se usan los puntos del mapa en el marco del robot (el más
cercano por sector de 10° dentro de 2.5 m), declarado. Por eso se mide primero la FIDELIDAD (misma región NH que el registro).

Contrafactuales (un paso, misma v_H de referencia):
  todo          todas las pistas registradas (fidelidad)
  sin_fant      sin las pistas FANTASMA (> 0.40 m de todo robot real según OptiTrack) — prerregistrado (§128 J5)
  recip         [exploratorio] las pistas que SÍ son robots reales pasan a recíprocas (α = ½ o opinión), sin fantasmas
  sin_estr      [exploratorio] sin estructura (paredes/cajas), con todas las pistas
  sin_pistas    [exploratorio] sólo estructura + P_AHV
Uso: SWAN_SESION=sesion_20261127 .venv-rl/bin/python -m comparadores.reproduccion_atasco_20261127
"""
import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault('SWAN_SESION', 'sesion_20261127')
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import numpy as np  # noqa: E402

from comparadores import analisis_serie_20261127 as AS  # noqa: E402

TAGS = ['ser_ORCAL_1', 'ser_AVOCADOL_1', 'ser_AVOCADOL_2', 'ser_BBPSOL_1', 'ser_BBPSOL_2']
VARIANTES = ('todo', 'sin_fant', 'recip', 'sin_estr', 'sin_pistas')


def rot(th, x, y):
    c, s = math.cos(th), math.sin(th)
    return c * x - s * y, s * x + c * y


def reproducir(tag, r, OT, mapa, metodo, semilla):
    from despliegue_v14 import nucleo_v14 as NV
    from comparadores.adaptador import obst_por_sector, crear_metodo
    from comparadores.configs import kw_de
    from comparadores.metodos import Situacion, Vecino
    from v12b_v3 import geom as GB
    PR = NV.PR
    T = AS.leer_jsonl(AS.SES / ('%s_r%d.jsonl' % (tag, r)))
    O = OT[r]
    lanz = AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % tag))
    arr = next(d for d in lanz if d['k'] == 'arranque')
    fin = [d for d in lanz if d['k'] == 'fin'][-1]
    dl, _, _ = AS.alinear(T, O, arr['t'], fin['t'])
    tk = {round(d['t'], 4): d for d in T if d.get('k') == 'tick'}
    cm = [d for d in T if d.get('k') == 'comparador']
    kw = kw_de('literal', metodo)
    ms = {v: crear_metodo(metodo, PR, 0.20, semilla=semilla, **kw) for v in VARIANTES}
    T_nh = ms['todo'].cfg.T
    _, w_trk = ms['todo'].rect(0.20)
    otros = [o for o in OT if o != r]
    filas = []
    vH_prev_F = np.zeros(2)
    th_prev = None
    th_F = 0.0
    k = 0
    for c in cm:
        d = tk.get(round(c['t'], 4))
        if d is None or d.get('pose') is None or d.get('od') is None or d.get('d_meta') is None:
            continue
        th_odo = d['od'][2]
        th_F += 0.0 if th_prev is None else (th_odo - th_prev)
        th_prev = th_odo
        reg_log = c['diag'].get('region_nh')
        if reg_log is None:          # llegado / sin cálculo
            vH_prev_F = np.zeros(2)
            continue
        k += 1
        tl = d['t'] + dl
        pos = []
        for o in otros:
            if OT[o][0, 0] <= tl <= OT[o][-1, 0]:
                x, y, _ = AS.interp_ot(OT[o], np.array([tl]))
                pos.append((float(x[0]), float(y[0])))
        pw, pr = d.get('pistas') or [], d.get('pistas_robot') or []
        if len(pw) != len(pr):
            continue
        fant = [min((math.hypot(p['p'][0] - x, p['p'][1] - y) for x, y in pos), default=math.inf) > AS.D_FANT for p in pw]
        px, py, pth = d['pose']
        M = mapa - (px, py)
        cc, ss = math.cos(pth), math.sin(pth)
        Mr = np.column_stack([cc * M[:, 0] + ss * M[:, 1], -ss * M[:, 0] + cc * M[:, 1]])
        Mr = Mr[np.hypot(Mr[:, 0], Mr[:, 1]) <= 4.0]
        ob = obst_por_sector(Mr)
        obF = np.stack([math.cos(th_F) * ob[:, 0] - math.sin(th_F) * ob[:, 1], math.sin(th_F) * ob[:, 0] + math.cos(th_F) * ob[:, 1]], 1) \
            if len(ob) else np.zeros((0, 2))
        dg, b = d['d_meta'], d['beta']
        sp = min(0.20, PR.K_G * dg)
        vp = rot(th_F, sp * math.cos(b), sp * math.sin(b))
        g = rot(th_F, dg * math.cos(b), dg * math.sin(b))
        fila = dict(t=d['t'], tl=tl, reg_log=reg_log, vH_log=c.get('vH_robot'), n_pistas=len(pw), n_fant=int(sum(fant)),
                    enviado=d.get('enviado'), lp_log=c['diag'].get('lp_falla'))
        # radio par y distancia a la pista más cercana (no fantasma / fantasma)
        dist_real = [math.hypot(q[0], q[1]) for q, f in zip(pr, fant) if not f]
        dist_f = [math.hypot(q[0], q[1]) for q, f in zip(pr, fant) if f]
        fila['d_real_min'] = min(dist_real, default=math.inf)
        fila['d_fant_min'] = min(dist_f, default=math.inf)
        fila['n_real_solape'] = int(sum(x < 2 * PR.R_B + 2 * 0.10 for x in dist_real))
        fila['real_quieta_cerca'] = int(sum(1 for q, f in zip(pr, fant) if not f and not q[4] and math.hypot(q[0], q[1]) < 1.2))
        for v in VARIANTES:
            vec = []
            for (q, p, f) in zip(pr, pw, fant):
                if v in ('sin_fant', 'recip') and f:
                    continue
                if v == 'sin_pistas':
                    continue
                qx, qy = rot(th_F, q[0], q[1])
                qvx, qvy = rot(th_F, q[2], q[3])
                recip = bool(q[4]) or (v == 'recip' and not f)
                vec.append(Vecino(p=np.array([qx, qy]), v=np.array([qvx, qvy]), r=float(PR.R_B), id=int(p['id']), reciproco=recip))
            sit = Situacion(p=np.zeros(2), v=vH_prev_F.copy(), r=float(PR.R_B), v_pref=np.array(vp), meta=np.array(g), v_max=0.20,
                            a_max=math.inf, dt=float(PR.DC), vecinos=vec, obst=(np.zeros((0, 2)) if v == 'sin_estr' else obF), r_obst=0.0,
                            prioridad=0.5, t=float(d['t']), k=k, id_propio=r)
            vH, dd = ms[v].elegir(sit, rumbo=th_F)
            hx, hy = rot(-th_F, vH[0], vH[1])
            vv, ww, region = GB.nh_control_safe(hx, hy, T_nh, 0.20, w_trk, PR.B)
            fila[v] = dict(region=region, vH=(round(hx, 4), round(hy, 4)), v=vv, w=ww, lp=bool(dd['lp_falla']))
        filas.append(fila)
        # referencia del siguiente tick = la v_H REGISTRADA (comprometida a bordo), en F
        hx, hy = c.get('vH_robot', (0.0, 0.0))
        vH_prev_F = np.array(rot(th_F, hx, hy))
    return filas


def resumir(filas):
    n = len(filas)
    if not n:
        return {}
    esB = lambda reg: reg == 'B'  # noqa: E731
    fid = np.mean([esB(f['reg_log']) == esB(f['todo']['region']) for f in filas])
    errv = [math.hypot(f['vH_log'][0] - f['todo']['vH'][0], f['vH_log'][1] - f['todo']['vH'][1]) for f in filas]
    giro_log = [f for f in filas if esB(f['reg_log'])]
    rep_B = [f for f in filas if esB(f['reg_log']) and esB(f['todo']['region'])]
    out = dict(ticks=n, fidelidad_region=float(fid), err_vH_mediana=float(np.median(errv)), err_vH_p90=float(np.percentile(errv, 90)),
               frac_B_log=len(giro_log) / n, frac_B_rep=float(np.mean([esB(f['todo']['region']) for f in filas])))
    for v in VARIANTES[1:]:
        out['frac_B_' + v] = float(np.mean([esB(f[v]['region']) for f in filas]))
        out['giro_que_desaparece_' + v] = (float(np.mean([not esB(f[v]['region']) for f in rep_B])) if rep_B else None)
    # causa en los ticks de giro reproducidos
    if rep_B:
        out['giro_con_robot_real_solapado'] = float(np.mean([f['n_real_solape'] > 0 for f in rep_B]))
        out['giro_con_lp_infactible'] = float(np.mean([f['todo']['lp'] for f in rep_B]))
        out['giro_con_robot_real_quieto_a_menos_1_2m'] = float(np.mean([f['real_quieta_cerca'] > 0 for f in rep_B]))
        out['giro_con_fantasma_a_menos_1m'] = float(np.mean([f['d_fant_min'] < 1.0 for f in rep_B]))
        out['d_real_min_mediana_en_giro'] = float(np.median([f['d_real_min'] for f in rep_B]))
    return out


def main():
    from scipy.spatial import cKDTree  # noqa: F401
    mapa = np.load(RAIZ / 'arena_loc' / 'mapa_arena_20261119b.npz')['puntos']
    vent = {}
    for t in AS.TAGS:
        L = AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % t))
        vent[t] = (next(d for d in L if d['k'] == 'arranque')['t'], [d for d in L if d['k'] == 'fin'][-1]['t'])
    OTall = AS.cargar_ot(vent)
    RES, FIL = {}, {}
    for tag in TAGS:
        L = AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % tag))
        arr = next(d for d in L if d['k'] == 'arranque')
        met = 'orca' if 'ORCA' in tag else ('avocado' if 'AVOCADO' in tag else None)
        if met is None:
            continue
        for r in sorted(int(x) for x in arr['comandos']):
            if not (AS.SES / ('%s_r%d.jsonl' % (tag, r))).exists():
                continue
            cmd = arr['comandos'][str(r)]
            sem = int(cmd.split('--semilla ')[1].split()[0])
            filas = reproducir(tag, r, OTall[tag], mapa, met, sem)
            s = resumir(filas)
            RES['%s_r%d' % (tag, r)] = s
            FIL['%s_r%d' % (tag, r)] = filas
            print(tag, r, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}), flush=True)
    AS.OUT.mkdir(parents=True, exist_ok=True)
    (AS.OUT / 'reproduccion_atasco.json').write_text(json.dumps(dict(resumen=RES, filas=FIL), default=float))
    print('guardado', AS.OUT / 'reproduccion_atasco.json')


if __name__ == '__main__':
    main()
