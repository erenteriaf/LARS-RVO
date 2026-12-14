#!/usr/bin/env python3
"""V14: análisis de un registro de prueba_frenado.py (PF-1) y, con OptiTrack, calibración del desfase de rumbo cuerpo -> robot.

Tiempos en el monotónico de la laptop. Odometría: t_adq (sello del robot mapeado). OptiTrack: columna `mono` de ot_difusor.py (o la
pose `ot` registrada en cada mando si no se da el CSV).

recta: t_on = primer mando no nulo enviado; t_off = primer mando nulo después. Retardo de arranque = t(v_odom >= 10 % de v) − t_on;
       τ63 = t(v_odom >= 63 %) − t_on; rapidez máxima; retardo de frenado = t(|v_odom| <= 0.01 tras t_off) − t_off; distancia de
       frenado desde t_off por odometría, por el rango al frente del LIDAR (mediana ±10°) y por OptiTrack; comparación con v·T_B
       (T_B = 0.55 s del escudo) y con v·(T_P + DC + T_B) (= 1.0 s, contrato completo).
giro:  lo mismo con ω (retardo, τ63, sobrepaso = ω_max/ω − 1) y el ángulo girado tras t_off (odometría y OptiTrack). Además
       el SIGNO de ω: ω media de odometría y giro de odometría y de OptiTrack durante el mando frente a la ω mandada
       (`signo_odom_ok`, `signo_ot_ok`; aviso «SIGNO DE ω INVERTIDO»). Ojo: las métricas de retardo usan |ω| en el sentido mandado.
desfase de rumbo (recta con OptiTrack): media circular de atan2(Δy, Δx) − rumbo del cuerpo en las muestras con rapidez > 0.05 m/s.
Uso:  analizar_frenado.py registro.jsonl [--ot optitrack.csv --cuerpo 15]
"""
import argparse
import csv
import json
import math

import numpy as np


def wrap(a):
    return (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi


def cruce(t, x, umbral, desde, arriba=True):
    m = (t >= desde) & ((x >= umbral) if arriba else (x <= umbral))
    i = np.nonzero(m)[0]
    return float(t[i[0]]) if i.size else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('registro')
    ap.add_argument('--ot', default=None)
    ap.add_argument('--cuerpo', default=None)
    ap.add_argument('--ot-qref', default=None)
    a = ap.parse_args()
    R = [json.loads(l) for l in open(a.registro)]
    ini = next(r for r in R if r['k'] == 'inicio')
    tipo = ini['args']['tipo']
    od = np.array([[r['t_adq'], r['p'][0], r['p'][1], r['p'][2], r['v'], r['w']] for r in R if r['k'] == 'odom'])
    md = [r for r in R if r['k'] == 'mando']
    sc = np.array([[r['t_adq'], np.nan if r.get('frente') is None else r['frente']] for r in R if r['k'] == 'barrido'])
    on = [r for r in md if r['v'] != 0.0 or r['w'] != 0.0]
    if not on:
        raise SystemExit('el registro no tiene mandos no nulos')
    t_on = on[0]['t']
    off = [r for r in md if r['t'] > t_on and r['v'] == 0.0 and r['w'] == 0.0]
    t_off = off[0]['t'] if off else next(r for r in R if r['k'] == 'fin')['t']
    ref = on[0]['v'] if tipo == 'recta' else on[0]['w']
    t = od[:, 0]
    x = od[:, 4] if tipo == 'recta' else od[:, 5] * math.copysign(1.0, ref)
    res = dict(tipo=tipo, mando=ref, t_mando=round(t_off - t_on, 3))
    avisos = []
    if tipo == 'giro':
        # F4 (revisión 2026-11-15): signo de ω mandado frente a medido; NO se normaliza
        m_on0 = (t >= t_on + 0.2) & (t <= t_off)
        w_med = float(np.mean(od[m_on0, 5])) if m_on0.any() else float('nan')
        th = np.unwrap(od[:, 3])
        i_on, i_off = int(np.searchsorted(t, t_on)), min(int(np.searchsorted(t, t_off)), len(t) - 1)
        dth_odo = float(th[i_off] - th[min(i_on, len(th) - 1)])
        res['w_odom_media_durante_mando'] = round(w_med, 4)
        res['giro_odom_durante_mando_grados'] = round(math.degrees(dth_odo), 2)
        res['signo_odom_ok'] = bool(np.sign(w_med) == np.sign(ref) and np.sign(dth_odo) == np.sign(ref))
        if not res['signo_odom_ok']:
            avisos.append('SIGNO DE ω INVERTIDO en odometría (mandado %+.2f, medido %+.3f rad/s, giro %+.1f°): NO seguir' % (
                ref, w_med, math.degrees(dth_odo)))
    t10, t63, t90 = (cruce(t, x, f * abs(ref), t_on) for f in (0.1, 0.63, 0.9))
    res.update(retardo_arranque_10=None if t10 is None else round(t10 - t_on, 3), tau63=None if t63 is None else round(t63 - t_on, 3),
               t90=None if t90 is None else round(t90 - t_on, 3))
    m_on = (t >= t_on) & (t <= t_off)
    res['max_odom'] = round(float(x[m_on].max()), 4) if m_on.any() else None
    res['sobrepaso'] = None if res['max_odom'] is None else round(res['max_odom'] / abs(ref) - 1.0, 3)
    t_stop = cruce(t, np.abs(x), 0.01 if tipo == 'recta' else 0.05, t_off, arriba=False)
    res['retardo_frenado'] = None if t_stop is None else round(t_stop - t_off, 3)
    i0 = int(np.searchsorted(t, t_off))
    if tipo == 'recta':
        p = od[:, 1:3]
        d_odo = float(np.linalg.norm(p[-1] - p[min(i0, len(p) - 1)]))
        res['frenado_odom_m'] = round(d_odo, 4)
        if len(sc) and np.isfinite(sc[:, 1]).any():
            f = sc[np.isfinite(sc[:, 1])]
            j = int(np.searchsorted(f[:, 0], t_off)) - 1
            if 0 <= j < len(f) - 1:
                res['frenado_lidar_m'] = round(float(f[j, 1] - np.min(f[j:, 1])), 4)
                res['avance_total_lidar_m'] = round(float(f[0, 1] - np.min(f[:, 1])), 4)
                res['avance_total_odom_m'] = round(float(np.linalg.norm(p[-1] - p[0])), 4)
        v = abs(ref)
        res['modelo_v_T_B_m'] = round(v * 0.55, 4)
        res['modelo_v_T_S_m'] = round(v * 1.0, 4)
    else:
        th = np.unwrap(od[:, 3])
        res['giro_tras_corte_odom_grados'] = round(float(np.degrees(abs(th[-1] - th[min(i0, len(th) - 1)]))), 2)
    # OptiTrack
    ot = None
    if a.ot:
        rows = []
        for r in csv.DictReader(open(a.ot)):
            if (r['cuerpo'] == a.cuerpo or r['id'] == a.cuerpo) and r['valido'] == '1' and 'mono' in r:
                q = [float(r[k]) for k in ('qx', 'qy', 'qz', 'qw')]
                if a.ot_qref:
                    import sys as _sys, os as _os
                    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
                    from despliegue_v14 import enlace as _EL
                    qr = _EL.leer_qref(a.ot_qref)
                    q = list(_EL.q_mul(q, (-qr[0], -qr[1], -qr[2], qr[3])))
                rows.append((float(r['mono']), float(r['x']), float(r['y']),
                             math.atan2(2 * (q[0] * q[1] + q[3] * q[2]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))))
        ot = np.array(rows) if rows else None
    elif any(r.get('ot') for r in md):
        ot = np.array([r['ot'] for r in md if r.get('ot')])
    if ot is not None and len(ot) > 10:
        to = ot[:, 0]
        k0 = int(np.searchsorted(to, t_off))
        if tipo == 'recta':
            res['frenado_ot_m'] = round(float(np.hypot(*(ot[-1, 1:3] - ot[min(k0, len(ot) - 1), 1:3]))), 4)
            dt = np.diff(to)
            vx, vy = np.diff(ot[:, 1]) / np.maximum(dt, 1e-3), np.diff(ot[:, 2]) / np.maximum(dt, 1e-3)
            # suavizado simple (ventana ~0.25 s) antes de la dirección de avance
            k = max(1, int(round(0.25 / max(np.median(dt), 1e-3))))
            ker = np.ones(k) / k
            vx, vy = np.convolve(vx, ker, 'same'), np.convolve(vy, ker, 'same')
            sp = np.hypot(vx, vy)
            mm = (sp > 0.05) & (to[1:] > t_on) & (to[1:] < t_off)
            if mm.sum() > 10:
                dd = wrap(np.arctan2(vy[mm], vx[mm]) - ot[1:, 3][mm])
                delta = math.atan2(np.mean(np.sin(dd)), np.mean(np.cos(dd)))
                res['desfase_rumbo_grados'] = round(math.degrees(delta), 2)
                res['desfase_rumbo_dispersion_grados'] = round(float(np.degrees(np.sqrt(np.mean(wrap(dd - delta) ** 2)))), 2)
                res['desfase_rumbo_n'] = int(mm.sum())
        else:
            h = np.unwrap(ot[:, 3])
            j_on = min(int(np.searchsorted(to, t_on)), len(h) - 1)
            dth_ot = float(h[min(k0, len(h) - 1)] - h[j_on])
            res['giro_ot_durante_mando_grados'] = round(math.degrees(dth_ot), 2)
            res['signo_ot_ok'] = bool(np.sign(dth_ot) == np.sign(ref))
            if not res['signo_ot_ok']:
                avisos.append('SIGNO DE ω INVERTIDO según OptiTrack (giro %+.1f° con ω mandada %+.2f): NO seguir' % (
                    math.degrees(dth_ot), ref))
            res['giro_tras_corte_ot_grados'] = round(float(np.degrees(abs(h[-1] - h[min(k0, len(h) - 1)]))), 2)
    res['avisos'] = avisos
    print(json.dumps(res, indent=1, ensure_ascii=False))
    for x in avisos:
        print('*** ' + x)


if __name__ == '__main__':
    main()
