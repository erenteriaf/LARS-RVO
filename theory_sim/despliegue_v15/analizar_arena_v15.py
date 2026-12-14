#!/usr/bin/env python3
"""[v15] Análisis de corridas de ARENA con las MISMAS definiciones que la simulación (prerregistro findings §AAAAAA-109; MET D1–D7).

Entradas por corrida (TAG): <ses>/<TAG>_lanzador.jsonl (plan con metas y σ, reloj de la laptop), <ses>/<TAG>_r<N>.jsonl (registro a
bordo: ARMADO/LLEGO y mandos, reloj del robot; se alinea por UTC con su registro 'inicio') y el CSV de OptiTrack de la sesión (cuaterniones
-> rumbo con la calibración CAL de la sesión, como lanzar_abordo.pose_ot).
Métricas por corrida:
  conflictos / P_ok   v15.conflictos.Conflictos sobre posiciones de OptiTrack remuestreadas a 10 Hz desde el primer ARMADO (metas del
                      plan; llegada = LLEGO a bordo). Conflictos con |Δσ| >= 0.5: aciertos, total y empates (empate = NO acierto).
  contactos           v15.huella.distancia entre las huellas orientadas (OptiTrack a 50 Hz; supuesto declarado: el centro del cuerpo de
                      Motive coincide con el eje/LIDAR; sin calibración cuerpo -> eje); se informa la mínima por par y los cuadros < 0.
  tiempo              LLEGO − ARMADO a bordo (s); no llegó -> None.
  titubeo             inversiones (|ω| >= 0.2, signo opuesto al último |ω| >= 0.2 a < 3 s) por minuto de navegación, sobre el ω de
                      DECISIÓN (`u_pre_c2`, V15; en registros de V14 no existe y se usa `u_q`, que ya trae C2: se marca) y sobre el ENVIADO (`u`).
  recorrido/recta     longitud de la trayectoria de OptiTrack entre ARMADO y LLEGO / distancia del inicio a la meta.
  giro excedente      Σ|Δθ| de OptiTrack en esa ventana − |wrap(θ0 − rumbo inicial a la meta)| (grados); se descartan saltos > 0.3 rad
                      entre cuadros (cuerpo de Motive volteado; se cuentan en saltos_rumbo_ot) y el rumbo se promedia en ventanas de 0.1 s
                      antes de sumar (el ruido de Motive a 124 Hz se acumula).
Agregado (criterio físico prerregistrado): P̂_ok = media de las proporciones por corrida (corridas con >= 1 conflicto |Δσ| >= 0.5) y
límite inferior unilateral 95 % (t de Student sobre las corridas); pasa si P̂_ok >= 0.65 y límite > 0.5, con 0 contactos.

Uso (desde theory_sim):
  .venv-rl/bin/python despliegue_v15/analizar_arena_v15.py TAG [TAG ...] [--ses DIR] [--csv OT.csv] [--salida archivo.json]
  (por omisión --ses y --csv son los de analisis_arena/corrida_20261119.py, la sesión que usa lanzar_abordo.py; CAL de ese módulo)
"""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from analisis_arena import corrida_20261119 as SUP  # noqa: E402
from v15 import conflictos as CO  # noqa: E402
from v15 import huella as HU  # noqa: E402

W_INV, T_INV = 0.20, 3.0


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz)


def rumbo(q, robot, cal):
    """rumbo del ROBOT desde el cuaternión del cuerpo de Motive (q_ref y desfase de la sesión), como lanzar_abordo.pose_ot."""
    _, qr, dsf, _ = cal[robot]
    r = tuple(float(v) for v in qr.split(','))
    x, y, z, w = qmul(q, (-r[0], -r[1], -r[2], r[3]))
    return wrap(math.atan2(2*(x*y + w*z), 1 - 2*(y*y + z*z)) + math.radians(dsf))


def leer_ot(csv, t0, t1, cal):
    """{robot: arreglo (k, 4) [mono, x, y, θ]} de los cuadros válidos con mono en [t0, t1]."""
    import pandas as pd
    D = pd.read_csv(csv, usecols=['id', 'x', 'y', 'qx', 'qy', 'qz', 'qw', 'valido', 'mono'])
    D = D[(D.mono >= t0) & (D.mono <= t1) & (D.valido == 1)]
    out = {}
    for robot, (body, *_r) in cal.items():
        S = D[D.id == int(body)]
        if len(S):
            th = np.array([rumbo(q, robot, cal) for q in S[['qx', 'qy', 'qz', 'qw']].to_numpy()])
            out[robot] = np.column_stack([S.mono.to_numpy(), S.x.to_numpy(), S.y.to_numpy(), th])
    return out


def remuestrear(A, ts):
    """posición (interpolada) y rumbo (interpolado sin envolver) en los instantes ts."""
    th = np.unwrap(A[:, 3])
    return np.column_stack([np.interp(ts, A[:, 0], A[:, 1]), np.interp(ts, A[:, 0], A[:, 2]), np.interp(ts, A[:, 0], th)])


def inversiones(ts, ws):
    n, last, t_last = 0, 0, -1e9
    for t, w in zip(ts, ws):
        if abs(w) >= W_INV:
            s = 1 if w > 0 else -1
            if last and s != last and t - t_last < T_INV:
                n += 1
            last, t_last = s, t
    return n


def corrida(tag, ses, csv, cal):
    L = [json.loads(ln) for ln in open(ses / ('%s_lanzador.jsonl' % tag))]
    arr = next(d for d in L if d['k'] == 'arranque')
    fin = [d for d in L if d['k'] == 'fin']
    plan = arr['plan'] if isinstance(arr['plan'], list) else json.loads(arr['plan'])
    robots = [p['robot'] for p in plan]
    meta = {p['robot']: tuple(p['meta']) for p in plan}
    sig = {p['robot']: float(p.get('sigma', 0.5)) for p in plan}
    off_lap = arr['utc'] - arr['t']                                    # utc − mono de la laptop
    ev, ticks = {}, {}
    for r in robots:
        f = ses / ('%s_r%d.jsonl' % (tag, r))
        if not f.exists():
            continue
        T = [json.loads(ln) for ln in open(f)]
        ini = next(d for d in T if 'run' in d and 'mono' in d)
        off_rob = datetime.fromisoformat(ini['utc']).timestamp() - ini['mono']
        a = next((d['t'] for d in T if d.get('que') == 'ARMADO'), None)
        lle = next((d['t'] for d in T if d.get('que') == 'LLEGO'), None)
        a_l = None if a is None else a + off_rob - off_lap              # al reloj de la laptop (= mono del CSV)
        l_l = None if lle is None else lle + off_rob - off_lap
        ev[r] = dict(armado=a_l, llego=l_l, tiempo=None if (a is None or lle is None) else lle - a)
        ticks[r] = [d for d in T if d.get('k') == 'tick' and d.get('estado') == 'ARMADO']
    t0 = min(e['armado'] for e in ev.values() if e['armado'] is not None)
    t1 = fin[-1]['t'] if fin else max(d['t'] for d in L)
    OT = leer_ot(csv, t0 - 1.0, t1, cal)
    # --- conflictos a 10 Hz sobre OptiTrack
    ts = np.arange(t0, t1, 0.1)
    P = {r: remuestrear(OT[r], ts) for r in robots if r in OT}
    rs = [r for r in robots if r in P]
    C = CO.Conflictos([sig[r] for r in rs], [meta[r] for r in rs], [True] * len(rs), lam=0.0)
    for k, t in enumerate(ts):
        llego = [ev[r]['llego'] is not None and t >= ev[r]['llego'] for r in rs]
        C.paso(float(t - t0), [(P[r][k, 0], P[r][k, 1]) for r in rs], llego)
    C.cerrar_todo(float(ts[-1] - t0))
    ok, tot, emp = CO.p_ok(C.registro)
    # --- contactos con la huella (50 Hz)
    t50 = np.arange(t0, t1, 0.02)
    P50 = {r: remuestrear(OT[r], t50) for r in rs}
    pares = {}
    for a_ in range(len(rs)):
        for b_ in range(a_ + 1, len(rs)):
            i, j = rs[a_], rs[b_]
            dd = np.array([HU.distancia(*P50[i][k], *P50[j][k]) for k in range(len(t50))])
            pares['%d-%d' % (i, j)] = dict(d_min=float(dd.min()), cuadros_contacto=int((dd <= 0).sum()),
                                           centros_min=float(np.min(np.hypot(P50[i][:, 0] - P50[j][:, 0], P50[i][:, 1] - P50[j][:, 1]))))
    # [2026-11-27] contactos también contra los robots de la arena que NO están en el plan (robot QUIETO de la serie física)
    for q in sorted(set(OT) - set(rs)):
        if len(OT[q]) < 2:
            continue
        Q50 = remuestrear(OT[q], t50)
        for i in rs:
            dd = np.array([HU.distancia(*P50[i][k], *Q50[k]) for k in range(len(t50))])
            pares['%d-q%d' % (i, q)] = dict(d_min=float(dd.min()), cuadros_contacto=int((dd <= 0).sum()),
                                            centros_min=float(np.min(np.hypot(P50[i][:, 0] - Q50[:, 0], P50[i][:, 1] - Q50[:, 1]))))
    # --- por robot
    por = {}
    for r in rs:
        e = ev.get(r, {})
        a_, l_ = e.get('armado'), e.get('llego')
        fin_r = l_ if l_ is not None else t1
        m = (OT[r][:, 0] >= a_) & (OT[r][:, 0] <= fin_r) if a_ is not None else np.zeros(len(OT[r]), bool)
        O = OT[r][m]
        res = dict(sigma=sig[r], llego=l_ is not None, tiempo=e.get('tiempo'))
        if len(O) > 2:
            largo = float(np.sum(np.hypot(np.diff(O[:, 1]), np.diff(O[:, 2]))))
            recta = math.dist(O[0, 1:3], meta[r])
            dth = np.diff(np.unwrap(O[:, 3]))
            saltos = int((np.abs(dth) > 0.3).sum())               # > 0.3 rad entre cuadros de ~8 ms es imposible: cuerpo de Motive volteado
            th = np.concatenate([[0.0], np.cumsum(np.where(np.abs(dth) > 0.3, 0.0, dth))])
            # el ruido del rumbo de Motive a 124 Hz se acumula al sumar |Δθ|: se promedia en ventanas de 0.1 s (10 Hz, como la simulación)
            b_ = np.floor((O[:, 0] - O[0, 0]) / 0.1).astype(int)
            th10 = np.array([th[b_ == k].mean() for k in np.unique(b_)])
            giro = float(np.sum(np.abs(np.diff(th10))))
            g0 = abs(wrap(math.atan2(meta[r][1] - O[0, 2], meta[r][0] - O[0, 1]) - O[0, 3]))
            res.update(recorrido_recta=largo / max(recta, 1e-3) if l_ is not None else None, giro_total=math.degrees(giro),
                       giro_excedente=math.degrees(giro - g0), error_final_ot=math.dist(O[-1, 1:3], meta[r]), saltos_rumbo_ot=saltos)
        tk = ticks.get(r, [])
        if tk:
            tt = [d['t'] for d in tk]
            dec_k = 'u_pre_c2' if any(d.get('u_pre_c2') for d in tk) else 'u_q'
            wd = [(d.get(dec_k) or [0, 0])[1] for d in tk]
            we = [(d.get('u') or [0, 0])[1] for d in tk]
            minutos = max(1e-9, ((ev[r]['tiempo'] or (tt[-1] - tt[0]))) / 60.0)
            res.update(inv_decision_min=inversiones(tt, wd) / minutos, inv_enviado_min=inversiones(tt, we) / minutos,
                       senal_decision=dec_k)
        por[r] = res
    return dict(tag=tag, robots=rs, sigmas=sig, conflictos=C.registro, p_ok=dict(aciertos=ok, total=tot, empates=emp,
                proporcion=ok / tot if tot else None), contactos=pares, hay_contacto=any(v['cuadros_contacto'] > 0 for v in pares.values()),
                por_robot=por)


def agregado(R):
    props = [r['p_ok']['proporcion'] for r in R if r['p_ok']['total']]
    out = dict(corridas=len(R), corridas_con_conflicto=len(props), contactos=sum(1 for r in R if r['hay_contacto']))
    if props:
        x = np.array(props, float)
        m = float(x.mean())
        if len(x) > 1:
            from scipy import stats
            lb = m - stats.t.ppf(0.95, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))
        else:
            lb = float('nan')
        out.update(P_ok=m, limite_inferior_95=float(lb), pasa_criterio=bool(m >= 0.65 and lb > 0.5 and out['contactos'] == 0))
    T = [v['tiempo'] for r in R for v in r['por_robot'].values() if v.get('tiempo') is not None]
    out.update(T_medio=float(np.mean(T)) if T else None,
               inv_decision_min=float(np.median([v['inv_decision_min'] for r in R for v in r['por_robot'].values() if 'inv_decision_min' in v] or [np.nan])),
               inv_enviado_min=float(np.median([v['inv_enviado_min'] for r in R for v in r['por_robot'].values() if 'inv_enviado_min' in v] or [np.nan])),
               recorrido_recta=float(np.nanmedian([v.get('recorrido_recta') or np.nan for r in R for v in r['por_robot'].values()])),
               giro_excedente=float(np.nanmedian([v.get('giro_excedente', np.nan) for r in R for v in r['por_robot'].values()])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('tags', nargs='+')
    ap.add_argument('--ses', default=str(SUP.SES))
    ap.add_argument('--csv', default=str(SUP.CSV_OT))
    ap.add_argument('--salida', default=None)
    a = ap.parse_args(argv)
    R = []
    for t in a.tags:
        r = corrida(t, Path(a.ses), a.csv, SUP.CAL)
        R.append(r)
        pr = r['por_robot']
        print('%s  P_ok %s/%s (empates %d)  contacto %s  min huella %s  | ' % (
            t, r['p_ok']['aciertos'], r['p_ok']['total'], r['p_ok']['empates'], r['hay_contacto'],
            {k: round(v['d_min'], 3) for k, v in r['contactos'].items()}) +
            ' '.join('r%d σ%.2f T=%s rr=%s giroexc=%s inv(d/e)=%.1f/%.1f' % (
                k, v['sigma'], None if v['tiempo'] is None else round(v['tiempo'], 1),
                None if v.get('recorrido_recta') is None else round(v['recorrido_recta'], 2),
                None if 'giro_excedente' not in v else round(v['giro_excedente']), v.get('inv_decision_min', float('nan')),
                v.get('inv_enviado_min', float('nan'))) for k, v in pr.items()), flush=True)
    ag = agregado(R)
    print(json.dumps(ag, indent=1))
    if a.salida:
        Path(a.salida).write_text(json.dumps(dict(corridas=R, agregado=ag), indent=1, default=float))
    return ag


if __name__ == '__main__':
    main()
