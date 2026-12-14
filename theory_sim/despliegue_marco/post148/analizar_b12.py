#!/usr/bin/env python3
"""[findings §AAAAAA-130] Análisis prerregistrado del confirmatorio 149 M de B1/B2 (comparadores adaptados en MN).

Primarias (3): V15a|MN − X_A|MN, X ∈ {ORCA, AVOCADO, BBPSO}: Δexito_real (bootstrap pareado estratificado por celda, 4000 réplicas,
p unilateral, Holm a α = 0.025 sobre 3) y Δcontactos (Newcombe pareado, z de α/3, margen 0.5 pp); «supera» = ambas (intersección-unión).
Escalera de lectura sobre la estimación puntual de Δ_A. Secundarias descriptivas con IC 97.5 %.
Uso: .venv-rl/bin/python -m despliegue_marco.post148.analizar_b12 [resultados/sim_149_b12.json]
"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from despliegue_marco import analizar_sim as AS  # noqa: E402

COMP = ('ORCA', 'AVOCADO', 'BBPSO')
MARGEN = 0.005
ALFA = 0.025


def escalon(d, lo=None, hi=None):
    if lo is not None and any(lo < u <= hi for u in (0.05, 0.15)):
        return 'entre escalones (IC [%+.3f, %+.3f] cruza un umbral); estimación puntual en %s' % (lo, hi, escalon(d)[0])
    if d >= 0.15:
        return 'A: la ventaja propia de N13 se sostiene frente al comparador ajustado'
    if d >= 0.05:
        return 'B: ventaja parcial; parte de la brecha de 148 M era adaptación a la plataforma'
    return 'C: la brecha de 148 M se debía sobre todo a la configuración de los comparadores (plataforma + parámetros) en este marco'


def fraccion(B, X):
    """A5: f_X = (X_A − X)/(V15a − X), razón de medias pareadas con bootstrap estratificado de los mismos índices."""
    a, x, xa = 'V15a|MN', X + '|MN', X + '_A|MN'
    ks = sorted(set(B[a]) & set(B[x]) & set(B[xa]))
    num = np.array([AS.exito_real(B[xa][k]) - AS.exito_real(B[x][k]) for k in ks])
    den = np.array([AS.exito_real(B[a][k]) - AS.exito_real(B[x][k]) for k in ks])
    est = AS.estratos(ks)
    rng = np.random.default_rng(130)
    bs = []
    for _ in range(AS.NB):
        idx = np.concatenate([e[rng.integers(0, len(e), len(e))] for e in est])
        bs.append(num[idx].mean() / den[idx].mean())
    return float(num.mean() / den.mean()), float(np.quantile(bs, 0.0125)), float(np.quantile(bs, 0.9875)), len(ks)


def main(argv=None):
    ruta = Path(argv[0]) if argv else AQUI.parent / 'resultados' / 'sim_149_b12.json'
    R, B = AS.cargar(ruta)
    out = dict(prerregistro='findings §AAAAAA-130', archivo=str(ruta), brazos={b: AS.resumen_brazo(list(M.values())) for b, M in B.items()})
    filas = []
    for X in COMP:
        a, b = 'V15a|MN', '%s_A|MN' % X
        D, lo, hi, n, bs = AS.diferencia(B, a, b, AS.exito_real)
        p = float((np.sum(bs <= 0.0) + 1) / (len(bs) + 1))
        ks, MA, MB = AS.pares(B, a, b)
        Dc, Lc, Uc, tab = AS.newcombe_pareado([AS.contacto(m) for m in MA], [AS.contacto(m) for m in MB], AS._z(ALFA / 3))
        filas.append(dict(comparador=X + '_A', n=n, d_exito=D, ic_exito=[lo, hi], p_exito=p, d_contacto=Dc, ic_contacto=[Lc, Uc],
                          tabla_contacto=tab, no_inferior=Uc <= MARGEN, escalon=escalon(D, lo, hi)))
    rech, padj = AS.holm([r['p_exito'] for r in filas], ALFA)
    for r, h, pa in zip(filas, rech, padj):
        r.update(holm_rechaza=bool(h), p_holm=pa, supera=bool(h and r['no_inferior']))
    out['primarias'] = filas
    sec = []
    planes = []
    for X in COMP:
        planes += [('V15a − X_P', 'V15a|MN', X + '_P|MN'), ('V15a − X (réplica)', 'V15a|MN', X + '|MN'),
                   ('X_A − X', X + '_A|MN', X + '|MN'), ('X_P − X', X + '_P|MN', X + '|MN'), ('B1 − X_A', 'B1|MN', X + '_A|MN'),
                   ('X_A − X_P', X + '_A|MN', X + '_P|MN')]
        planes += [('V15a − X_PH', 'V15a|MN', X + '_PH|MN'), ('V15a − X_Ae', 'V15a|MN', X + '_Ae|MN'),
                   ('B1s − X_A', 'B1s|MN', X + '_A|MN'), ('X_Ae − X_A', X + '_Ae|MN', X + '_A|MN')]
    planes += [('V15a − B1', 'V15a|MN', 'B1|MN'), ('B1 − B1s', 'B1|MN', 'B1s|MN')]
    for tipo, a, b in planes:
        if a not in B or b not in B:
            continue
        f = dict(tipo=tipo, a=a, b=b)
        for etq, fn in (('exito_real', AS.exito_real), ('contacto', AS.contacto), ('T_restringido', AS.t_restringido)):
            D, lo, hi, n, _ = AS.diferencia(B, a, b, fn)
            f[etq] = [D, lo, hi]
        sec.append(f)
    out['secundarias'] = sec
    out['fraccion_A'] = {X: fraccion(B, X) for X in COMP if '%s_A|MN' % X in B}
    out['errores'] = {b: sum(1 for m in M if 'error' in m) for b, M in R['brazos'].items()}
    if any(out['errores'].get(b, 0) for b in ['V15a|MN'] + ['%s_A|MN' % X for X in COMP]):
        out['aviso_A7'] = 'hay errores en un brazo primario: falta la sensibilidad «error = fracaso» (A7)'
    # por N de robots (R9, declarado en el prerregistro como secundaria)
    porN = {}
    for X in COMP:
        for b in ('%s_A|MN' % X, '%s|MN' % X):
            ks, MA, MB = AS.pares(B, 'V15a|MN', b)
            for etq, sel in (('N=2', lambda m: m['N'] == 2 and m['familia_celda'] == 'mezcla'),
                             ('N=3', lambda m: m['N'] == 3 and m['familia_celda'] == 'mezcla'),
                             ('N=4', lambda m: m['N'] == 4 and m['familia_celda'] == 'mezcla'),
                             ('GUI×4', lambda m: m['familia_celda'] != 'mezcla')):
                d = [AS.exito_real(x) - AS.exito_real(y) for x, y in zip(MA, MB) if sel(x)]
                porN.setdefault('V15a − ' + b, {})[etq] = [float(np.mean(d)) if d else None, len(d)]
    out['por_N'] = porN
    sal = ruta.with_suffix('.analisis.json')
    sal.write_text(json.dumps(out, indent=1, default=float))
    print('%-16s %6s %6s %6s %7s %6s' % ('brazo', 'éxito', 'real', 'llegan', 'contac', 'T'))
    for b, s in out['brazos'].items():
        print('%-16s %6.3f %6.3f %6.3f %7.4f %6.1f' % (b, s['exito'], s['exito_real'], s['robots_llegan'], s['contactos'], s['T_restringido']))
    print('\nPRIMARIAS (149 M, MN)')
    for r in filas:
        print('V15a − %-10s Δ=%+.3f [%+.3f, %+.3f] p_holm=%.4f %s | Δc=%+.4f [%+.4f, %+.4f] %s ⇒ %s | %s' % (
            r['comparador'], r['d_exito'], *r['ic_exito'], r['p_holm'], 'rechaza' if r['holm_rechaza'] else 'no', r['d_contacto'],
            *r['ic_contacto'], 'no inferior' if r['no_inferior'] else 'NO no-inferior', 'SUPERA' if r['supera'] else 'no se demuestra',
            r['escalon']))
    print('\nSECUNDARIAS (Δ exito_real [IC 97.5 %] | Δ contacto | Δ T)')
    for f in sec:
        print('%-20s %-14s − %-14s %+.3f [%+.3f, %+.3f] | %+.4f | %+.1f' % (f['tipo'], f['a'], f['b'], *f['exito_real'], f['contacto'][0],
                                                                         f['T_restringido'][0]))
    print('\nf_X = (X_A − X)/(V15a − X):', {k: [round(x, 3) for x in v[:3]] for k, v in out['fraccion_A'].items()})
    print('errores por brazo:', out['errores'], out.get('aviso_A7', ''))
    print('\nPOR N (Δ exito_real, n)')
    for k, v in porN.items():
        print('%-22s %s' % (k, '  '.join('%s %+.3f (%d)' % (e, x[0], x[1]) for e, x in v.items() if x[0] is not None)))
    print('guardado', sal)


if __name__ == '__main__':
    main(sys.argv[1:])
