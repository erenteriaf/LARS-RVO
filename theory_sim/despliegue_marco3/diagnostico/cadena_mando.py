#!/usr/bin/env python3
"""[paquete 3, diagnóstico de la serie §132] Dónde se pierde el mando en cada brazo: por tick ARMADO (antes de LLEGO) compara
u_prop (planificador) → u_pre_c2 (pendiente + cuantización) → u_q (C2) → EN (escudo neutro) → enviado. Sólo lee registros.
Uso: SWAN_SESION=sesion_20261210 .venv-rl/bin/python -m despliegue_marco3.diagnostico.cadena_mando
"""
import json, os, sys, math
from pathlib import Path
import numpy as np
RAIZ = Path(__file__).resolve().parents[2]
SES = RAIZ / 'despliegue_v14' / 'registros' / os.environ.get('SWAN_SESION', 'sesion_20261210')

def leer(p):
    return [json.loads(l) for l in open(p) if l.strip()]

def robot(tag, r):
    f = SES / ('%s_r%d.jsonl' % (tag, r))
    if not f.exists():
        return None
    L = leer(f)
    ev = [d for d in L if d.get('k') == 'evento']
    ll = next((e['t'] for e in ev if e.get('que') == 'LLEGO'), None)
    tk = [d for d in L if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and (ll is None or d['t'] < ll)]
    if not tk:
        return None
    up = np.array([d.get('u_prop') or [0, 0] for d in tk], float)
    pre = np.array([d.get('u_pre_c2') or [0, 0] for d in tk], float)
    uq = np.array([d.get('u_q') or [0, 0] for d in tk], float)
    env = np.array([d.get('enviado') or [0, 0] for d in tk], float)
    esc = [d.get('escudo') or {} for d in tk]
    idx = np.array([e.get('idx', 0) for e in esc])
    adm = np.array([e.get('admisible', True) for e in esc])
    od = np.array([(d.get('vw') or [np.nan, np.nan]) for d in tk], float)
    fin = next((e for e in ev if e.get('que') == 'marco_fin'), {})
    t = np.array([d['t'] for d in tk])
    dt = np.diff(t) if len(t) > 1 else np.array([0.1])
    pist = [d.get('pistas') or [] for d in tk]
    # pistas: cercanas (< 1 m), móviles, quietas
    n_cerca = np.array([sum(1 for p in ps if p.get('d', 9) < 1.0) for ps in pist])
    n_quieta_cerca = np.array([sum(1 for p in ps if p.get('d', 9) < 1.0 and not p.get('movil')) for ps in pist])
    c5 = fin.get('capas_n', {})
    return dict(n=len(tk), dur=float(t[-1] - t[0]) if len(t) > 1 else 0.0,
                v_prop=float(np.mean(up[:, 0])), v_env=float(np.mean(env[:, 0])),
                v_od=float(np.nanmean(od[:, 0])) if od.size else float('nan'),
                en_int=float(np.mean(idx > 0)), en_paro=float(np.mean(idx >= len(ES_CANDS) - 2)),
                en_noadm=float(np.mean(~adm)),
                v_perdida_pend=float(np.mean(np.maximum(up[:, 0] - pre[:, 0], 0))),
                v_perdida_en=float(np.mean(np.maximum(uq[:, 0] - env[:, 0], 0))),
                prop_parado=float(np.mean(np.abs(up[:, 0]) < 0.02)), env_parado=float(np.mean(np.abs(env[:, 0]) < 0.02)),
                pistas_cerca=float(np.mean(n_cerca > 0)), quieta_cerca=float(np.mean(n_quieta_cerca > 0)),
                c5n=c5.get('c5n_disparo', 0), inv_final=c5.get('inv_final', 0), dt_p95=float(np.percentile(dt, 95)),
                llego=ll is not None)

ES_CANDS = [0, 1, 2, 3, 4, 5]   # propuesto, v·.75, .5, .25, (0, ω), (0, 0)

def main():
    tags = sorted({p.name.rsplit('_r', 1)[0] for p in SES.glob('mrc_*_r?.jsonl')})
    filas = {}
    print('%-20s %-2s %5s %5s | %5s %5s %5s | %5s %5s %5s | %5s %5s | %5s %5s | %3s %4s %4s' % (
        'corrida', 'r', 'n', 'dur', 'vprop', 'venv', 'vod', 'ENint', 'ENpar', 'noadm', 'pPend', 'pEN', 'prop0', 'env0', 'c5', 'cerc', 'quie'))
    for tag in tags:
        for r in (1, 2, 3, 4):
            x = robot(tag, r)
            if x is None:
                continue
            filas['%s_r%d' % (tag, r)] = x
            print('%-20s r%d %5d %5.1f | %5.3f %5.3f %5.3f | %5.2f %5.2f %5.2f | %5.3f %5.3f | %5.2f %5.2f | %3d %4.2f %4.2f' % (
                tag[4:], r, x['n'], x['dur'], x['v_prop'], x['v_env'], x['v_od'], x['en_int'], x['en_paro'], x['en_noadm'],
                x['v_perdida_pend'], x['v_perdida_en'], x['prop_parado'], x['env_parado'], x['c5n'], x['pistas_cerca'], x['quieta_cerca']))
    # por brazo
    print('\npor brazo (media sobre robots-corrida):')
    br = {}
    for k, x in filas.items():
        b = k[4:].rsplit('_MN_', 1)[0]
        br.setdefault(b, []).append(x)
    for b, xs in br.items():
        m = lambda c: np.mean([x[c] for x in xs])
        print('  %-10s n=%2d  v_prop %.3f  v_env %.3f  EN interviene %.2f  EN para %.2f  pérdida EN %.3f  pérdida pendiente %.3f  prop parado %.2f  env parado %.2f' % (
            b, len(xs), m('v_prop'), m('v_env'), m('en_int'), m('en_paro'), m('v_perdida_en'), m('v_perdida_pend'), m('prop_parado'), m('env_parado')))
    out = RAIZ / 'despliegue_marco3' / 'diagnostico' / ('cadena_mando_%s.json' % SES.name)
    out.write_text(json.dumps(filas, indent=1))
    print('guardado', out)

if __name__ == '__main__':
    main()
