#!/usr/bin/env python3
"""[§129, auditoría fase 4, H1-a/H2/H3/H6/H7] análisis adicionales NO prerregistrados en origen (declarados en findings antes de correr).
Uso: .venv-rl/bin/python -m despliegue_marco.post148.extra COMBINADO.json"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI.parent))
from despliegue_marco import analizar_sim as A  # noqa: E402

COMP = ('ORCA', 'AVOCADO', 'BBPSO')


def main():
    R, B = A.cargar(sys.argv[1])
    out = {}
    print('== H1-a: regla primaria con sólo contactos robot-robot')
    out['h1a'] = []
    for F in ('M15', 'MN'):
        for X in COMP:
            a, b = 'V15a|' + F, '%s|%s' % (X, F)
            ks, MA, MB = A.pares(B, a, b)
            xa = np.array([A.contacto_robot(m) for m in MA])
            xb = np.array([A.contacto_robot(m) for m in MB])
            d, lo, hi, _ = A.newcombe_pareado(xa, xb, A._z(A.ALFA / 6))
            out['h1a'].append(dict(marco=F, comp=X, d=d, lo=lo, hi=hi, na=int(xa.sum()), nb=int(xb.sum())))
            print('%s V15a−%-8s robot-robot %d vs %d  Δ %+.4f [%+.4f, %+.4f]  NI≤0.005: %s' % (F, X, xa.sum(), xb.sum(), d, lo, hi, hi <= 0.005))
    print('== H2: secundarios frente a su literal, pareados (n=600)')
    out['h2'] = []
    pares = [('%s_R|%s' % (X, F), '%s|%s' % (X, F)) for F in ('M15', 'MN') for X in COMP]
    pares += [('%s|M0' % X, '%s|MN' % X) for X in ('B1',) + COMP]
    for a, b in pares:
        D, lo, hi, n, _ = A.diferencia(B, a, b, A.exito_real)
        out['h2'].append(dict(a=a, b=b, d=D, lo=lo, hi=hi, n=n))
        print('%-14s − %-12s n=%d Δexito_real %+.3f [%+.3f, %+.3f]' % (a, b, n, D, lo, hi))
    sub = set(B['ORCA|M0'])
    out['sub600'] = {}
    for b in B:
        M = [B[b][k] for k in sorted(sub & set(B[b]))]
        out['sub600'][b] = dict(n=len(M), exito_real=A.media(A.exito_real, M), contactos=A.media(A.contacto, M))
    print('subconjunto 600:', {b: round(v['exito_real'], 3) for b, v in out['sub600'].items()})
    print('== H3: capas por brazo (sumas sobre episodios)')
    out['h3'] = {}
    for b in B:
        M = list(B[b].values())
        s = A.resumen_brazo(M)
        out['h3'][b] = dict(n=len(M), inv_final=s['inv_final'], v_min=s['v_min'], llegada_proximidad=s['llegada_proximidad'], c5=s['c5'],
                            c5n=s['c5n'])
        print('%-14s n=%4d inv_final %8d  v_min %8d  LLprox %4d  C5 %5d  C5n %6d' % (b, len(M), s['inv_final'], s['v_min'],
                                                                                   s['llegada_proximidad'], s['c5'], s['c5n']))
    print('== H6: alfa por episodio')
    out['h6'] = {}
    for b in ('ORCA|M15', 'AVOCADO|M15', 'ORCA|MN', 'AVOCADO|MN'):
        al = np.array([np.mean(m['alfa_media']) for m in B[b].values()])
        out['h6'][b] = dict(media=float(al.mean()), mn=float(al.min()), mx=float(al.max()))
        print(b, out['h6'][b])
    for F in ('M15', 'MN'):
        ks, MO, MA = A.pares(B, 'ORCA|' + F, 'AVOCADO|' + F)
        ident = [k for k, x, y in zip(ks, MO, MA) if x['T_llegada'] == y['T_llegada']]
        nada = sum(1 for k in ident if all(t is None for t in B['ORCA|' + F][k]['T_llegada']))
        out['h6'][F] = dict(identicos=len(ident), ninguno_llega=nada)
        print(F, 'T_llegada idénticos', len(ident), 'de ellos ninguno llega', nada)
    print('== H7: ΔP_ok pareado (bootstrap estratificado de la razón de sumas)')
    out['h7'] = []
    for F in ('M15', 'MN'):
        for a, b in (('V15a|' + F, 'B1|' + F), ('B1h|' + F, 'B1|' + F)):
            ks, MA, MB = A.pares(B, a, b)
            oa = np.array([m['p_ok'][0] for m in MA], float)
            ta = np.array([m['p_ok'][1] for m in MA], float)
            ob = np.array([m['p_ok'][0] for m in MB], float)
            tb = np.array([m['p_ok'][1] for m in MB], float)
            est = A.estratos(ks)
            rng = np.random.default_rng(129)
            bs = []
            for _ in range(4000):
                idx = np.concatenate([rng.choice(e, len(e)) for e in est])
                bs.append(oa[idx].sum() / ta[idx].sum() - ob[idx].sum() / tb[idx].sum())
            d = oa.sum() / ta.sum() - ob.sum() / tb.sum()
            lo, hi = np.quantile(bs, [0.0125, 0.9875])
            out['h7'].append(dict(a=a, b=b, d=float(d), lo=float(lo), hi=float(hi), conf_a=int(ta.sum()), conf_b=int(tb.sum())))
            print('%s − %s ΔP_ok %+.3f [%+.3f, %+.3f]  conflictos %d / %d' % (a, b, d, lo, hi, ta.sum(), tb.sum()))
    sal = AQUI / 'resultados' / 'sim_148_post_auditoria.json'
    sal.write_text(json.dumps(out, indent=1, default=float))
    print('guardado', sal)


if __name__ == '__main__':
    main()
