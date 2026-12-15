"""Comparación entre métodos de la serie física 2026-12-11 (findings §133). ANÁLISIS EXPLORATORIO, NO PRERREGISTRADO.

El prerregistro de §133 fija el criterio físico como descriptivo (éxito/contacto por corrida, n pequeño); la comparación de métodos
viene de la simulación (149 M). Este script añade, después de ver los datos, medidas por robot leídas de los registros a bordo y
una incertidumbre por remuestreo de corridas. Todo lo que produce se reporta como exploratorio.

Conjuntos de corridas:
  principal  = todas las corridas con GO de los 4 robots y sin fallo de hardware; incluye V15a_M15_1 (ALTO del operador por
               seguridad ⇒ «válida fallida» según DIA_20261211 §C; su Δarm de 108 s es un artefacto del análisis) y
               AVOCADO_A_MN_2 (decisión del autor pese a Δarm 3.5 s).
  script     = las que analizar_fisico_m3 marca válidas (sin V15a_M15_1 ni AVOCADO_A_MN_2).
Excluidas siempre: V15a_M15_2 (fallo HW r2, vigía I3), ORCA_A_MN_3 (r4 sin registro), AVOCADO_A_MN_3/4 (sin GO).

Uso: .venv-rl/bin/python -m despliegue_marco3.analisis.comparar_metodos_20261211
"""
import json
import math
from pathlib import Path

import numpy as np

import os
RAIZ = Path(os.environ.get('LARS_RAIZ') or Path(__file__).resolve().parents[2])
SES = RAIZ / 'despliegue_v14/registros/sesion_20261211'
MET = RAIZ / 'despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json'
SIM = RAIZ / 'despliegue_marco3/resultados/sim149_gui4_por_brazo.json'
OUT = Path(os.environ.get('LARS_SALIDA') or RAIZ / 'despliegue_marco3/resultados/fisico_m3/sesion_20261211/comparacion_metodos.json')

T_MAX = 90.0          # igual que la simulación (v15/params.T_MAX) y que M1_90
Q_W1 = 0.20           # umbral de ω para contar una inversión (v15/params.Q_W1)
V_QUIETO = 0.02       # v15/entorno.V_QUIETO
BRAZOS = ['V15a|M15', 'ORCA_A|MN', 'AVOCADO_A|MN', 'BBPSO_A|MN']
EXCLUIDAS = {'mrc_V15a_M15_2', 'mrc_ORCA_A_MN_3', 'mrc_AVOCADO_A_MN_3', 'mrc_AVOCADO_A_MN_4'}
DECISION = {'mrc_V15a_M15_1', 'mrc_AVOCADO_A_MN_2'}
N_BOOT = 10000
RNG = np.random.default_rng(20261211)


def inversiones(ts, ws):
    """Inversiones de signo de ω con |ω| ≥ Q_W1 a menos de 3 s de la anterior (misma regla que v15/entorno)."""
    n, sg_prev, t_prev = 0, 0.0, -1e9
    for t, w in zip(ts, ws):
        if abs(w) >= Q_W1:
            sg = math.copysign(1.0, w)
            if sg_prev != 0 and sg != sg_prev and t - t_prev < 3.0:
                n += 1
            sg_prev, t_prev = sg, t
    return n


def robot(tag, r, rm):
    f = SES / ('%s_r%d.jsonl' % (tag, r))
    L = [json.loads(x) for x in open(f)]
    ini = next(d for d in L if 'args' in d)
    meta = np.array(ini['args']['meta'], float)
    tk = [d for d in L if d.get('k') == 'tick']
    arm = [d for d in tk if d.get('estado') == 'ARMADO' and d.get('pose') is not None]
    t0 = arm[0]['t']
    lleg = next((d['t'] for d in tk if d.get('estado') == 'LLEGO' and d['t'] >= t0), None)
    llega_ot = bool(rm['M1_llega_025'])
    T = (lleg - t0) if (lleg is not None and llega_ot) else None
    t_fin_nav = lleg if lleg is not None else arm[-1]['t']
    nav = [d for d in arm if d['t'] <= t_fin_nav]
    p0 = np.array(nav[0]['pose'][:2])
    d_recta = float(np.linalg.norm(meta - p0))
    od = [np.array(d['odom']['p'][:2]) for d in nav if d.get('odom')]
    recorrido = float(sum(np.linalg.norm(b - a) for a, b in zip(od, od[1:])))
    ts = [d['t'] for d in nav]
    mins = max((ts[-1] - ts[0]) / 60.0, 1e-6)
    inv_sis = inversiones(ts, [d['u'][1] for d in nav]) / mins
    inv_dec = inversiones(ts, [d['u_N'][1] for d in nav if d.get('u_N')]) / mins
    parado = float(np.mean([abs(d['odom']['vw'][0]) < V_QUIETO for d in nav if d.get('odom')]))
    return dict(T=T, T_restr=min(T, T_MAX) if T is not None else T_MAX, llega=llega_ot, llega_90=bool(rm['M1_90']),
                recorrido_recta=(recorrido / d_recta) if (llega_ot and d_recta > 0.3) else None, d_recta=d_recta,
                inv_sis_min=inv_sis, inv_dec_min=inv_dec, frac_parado=parado, giro_sitio=rm.get('M2_frac_giro_sitio'),
                escudo=rm.get('escudo_interviene'), tick_p95_ms=rm.get('dt_tick_p95_ms'), pista_lidar_min=rm.get('pista_lidar_min'))


def cargar():
    D = json.load(open(MET))
    C = []
    for c in D['corridas']:
        if c['tag'] in EXCLUIDAS or c['n_robots'] != 4:
            continue
        R = {int(r): robot(c['tag'], int(r), rm) for r, rm in c['robots'].items()}
        Ts = [R[r]['T'] for r in R]
        C.append(dict(tag=c['tag'], brazo=c['brazo'], sentido=c['sentido'], valida_script=c['valida'],
                      decision=c['tag'] in DECISION, M1=c['M1'], M1_90=c['M1_90'],
                      contacto=bool(c['M3']['contacto_robot']), centros_min=c['M3']['centros_min'], huella_min=c['M3']['huella_min'],
                      exito_real=bool(c['M1_90'] == 4 and not c['M3']['contacto_robot']),
                      makespan=max(Ts) if all(t is not None for t in Ts) else None, robots=R))
    return C


def conjuntos(C):
    return {'principal': C,
            'script': [c for c in C if c['valida_script'] and not c['decision']]}


def metricas_brazo(cs):
    rob = [r for c in cs for r in c['robots'].values()]
    med = lambda xs: float(np.median(xs)) if xs else float('nan')
    rr = [r['recorrido_recta'] for r in rob if r['recorrido_recta'] is not None]
    Tl = [r['T'] for r in rob if r['T'] is not None]
    mk = [c['makespan'] for c in cs if c['makespan'] is not None]
    return dict(corridas=len(cs), robots=len(rob), llegan=float(np.mean([r['llega'] for r in rob])),
                llegan_90=float(np.mean([r['llega_90'] for r in rob])), exito_real=float(np.mean([c['exito_real'] for c in cs])),
                contactos=int(sum(c['contacto'] for c in cs)), T_restr=float(np.mean([r['T_restr'] for r in rob])),
                T_llegada_med=med(Tl), makespan_med=med(mk), recorrido_recta_med=med(rr),
                inv_sis_min=float(np.mean([r['inv_sis_min'] for r in rob])), inv_dec_min=float(np.mean([r['inv_dec_min'] for r in rob])),
                frac_parado=float(np.mean([r['frac_parado'] for r in rob])), giro_sitio=med([r['giro_sitio'] for r in rob]),
                escudo=float(np.mean([r['escudo'] for r in rob])), tick_p95_ms=med([r['tick_p95_ms'] for r in rob]),
                pista_lidar_min=float(np.min([r['pista_lidar_min'] for r in rob if r['pista_lidar_min'] is not None])),
                centros_min=float(np.min([c['centros_min'] for c in cs])))


def boot_dif(ca, cb, f):
    """IC 95 % de f(A) − f(B) remuestreando CORRIDAS dentro de cada brazo (los 4 robots de una corrida no son independientes)."""
    a, b = f(ca), f(cb)
    ds = []
    for _ in range(N_BOOT):
        ra = [ca[i] for i in RNG.integers(0, len(ca), len(ca))]
        rb = [cb[i] for i in RNG.integers(0, len(cb), len(cb))]
        x, y = f(ra), f(rb)
        if np.isfinite(x) and np.isfinite(y):
            ds.append(x - y)
    lo, hi = np.percentile(ds, [2.5, 97.5])
    return dict(d=float(a - b), ic95=[float(lo), float(hi)])


def perm_p(ca, cb, f, n=20000):
    """p bilateral por permutación de etiquetas de CORRIDA (la unidad aleatorizada por el orden intercalado)."""
    obs = abs(f(ca) - f(cb))
    todas, na = ca + cb, len(ca)
    k = 0
    for _ in range(n):
        idx = RNG.permutation(len(todas))
        x = f([todas[i] for i in idx[:na]]) - f([todas[i] for i in idx[na:]])
        k += abs(x) >= obs - 1e-12
    return float((k + 1) / (n + 1))


F = {'T_restr': lambda cs: float(np.mean([r['T_restr'] for c in cs for r in c['robots'].values()])),
     'llegan_90': lambda cs: float(np.mean([r['llega_90'] for c in cs for r in c['robots'].values()])),
     'inv_sis_min': lambda cs: float(np.mean([r['inv_sis_min'] for c in cs for r in c['robots'].values()])),
     'recorrido_recta_med': lambda cs: float(np.median([r['recorrido_recta'] for c in cs for r in c['robots'].values()
                                                        if r['recorrido_recta'] is not None] or [np.nan]))}


def por_robot(cs):
    """T_restr por robot físico (r1..r4): controla que la diferencia no venga sólo de r4."""
    return {r: float(np.mean([c['robots'][r]['T_restr'] for c in cs])) for r in (1, 2, 3, 4)}


def main():
    C = cargar()
    S = conjuntos(C)
    sim = json.load(open(SIM)) if SIM.exists() else {}
    out = dict(nota='EXPLORATORIO, no prerregistrado (findings §133). Remuestreo y permutación por corrida.', conjuntos={})
    for nom, cs in S.items():
        B = {b: [c for c in cs if c['brazo'] == b] for b in BRAZOS}
        res = dict(brazos={b: metricas_brazo(B[b]) for b in BRAZOS if B[b]},
                   por_robot={b: por_robot(B[b]) for b in BRAZOS if B[b]}, contrastes={})
        for x in BRAZOS[1:]:
            if not B[x] or not B['V15a|M15']:
                continue
            res['contrastes']['V15a|M15 − ' + x] = {k: dict(**boot_dif(B['V15a|M15'], B[x], f), p_perm=perm_p(B['V15a|M15'], B[x], f))
                                                    for k, f in F.items()}
        out['conjuntos'][nom] = res
        print('\n== conjunto %s' % nom)
        print('%-13s %3s %3s %6s %6s %6s %6s %6s %6s %6s %6s %6s %6s %5s' % (
            'brazo', 'cor', 'rob', 'lleg', 'll90', 'éxito', 'Trestr', 'Tmed', 'mkspan', 'rec/r', 'inv_s', 'parado', 'escudo', 'p95'))
        for b, m in res['brazos'].items():
            print('%-13s %3d %3d %6.2f %6.2f %6.2f %6.1f %6.1f %6.1f %6.2f %6.1f %6.2f %6.2f %5.0f' % (
                b, m['corridas'], m['robots'], m['llegan'], m['llegan_90'], m['exito_real'], m['T_restr'], m['T_llegada_med'],
                m['makespan_med'], m['recorrido_recta_med'], m['inv_sis_min'], m['frac_parado'], m['escudo'], m['tick_p95_ms']))
            s = sim.get(b)
            if s:
                print('%-13s %3s %3s %6.2f %6s %6.2f %6.1f %6.1f %6.1f %6.2f %6.1f %6.2f %6.2f' % (
                    '  sim GUI×4', '', '', s['robots_llegan'], '', s['exito_real'], s['T_restr'], s['T_llegada_med'],
                    s['makespan_med'], s['recorrido_recta_med'], s['inv_sis_min'], s['frac_parado'], s['escudo']))
        for k, v in res['contrastes'].items():
            print('  ' + k + ': ' + '; '.join('%s %+.2f [%+.2f, %+.2f] p=%.3f' % (m, d['d'], d['ic95'][0], d['ic95'][1], d['p_perm'])
                                              for m, d in v.items()))
        print('  T_restr por robot: ' + '; '.join('%s %s' % (b.split('|')[0], ' '.join('%.0f' % t for t in v.values()))
                                                 for b, v in res['por_robot'].items()))
    out['corridas'] = [{k: v for k, v in c.items() if k != 'robots'} | {'robots': c['robots']} for c in C]
    out['sim_gui4'] = sim
    json.dump(out, open(OUT, 'w'), indent=1, default=float)
    print('\nguardado', OUT)


if __name__ == '__main__':
    main()
