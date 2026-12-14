#!/usr/bin/env python3
"""[findings §AAAAAA-133, B1] Análisis prerregistrado de la evaluación de 149 M del paquete 3 (resultados/sim_149_m3.json).

Primarias (3): V15a|M15 − X_0|M0, X ∈ {ORCA, AVOCADO, BBPSO}, con la regla de `post148/analizar_b12` tal cual: Δexito_real con bootstrap
pareado estratificado por celda (4000 réplicas), p unilateral, Holm α = 0.025 sobre 3; Δcontactos con Newcombe pareado (z de α/3),
margen 0.5 pp; «supera» = ambas.
Secundarias (descriptivas, IC 97.5 %): V15a|M15 − V15a|MN; X_0|M0 − X_A|MN; V15a|MN − X_A|MN (réplica de §130).
G-S (seguridad física de X_0 sin escudo): contactos ≤ 0.005 y Wilson 97.5 % superior ≤ 0.01; si no, ese método corre como X_A|MN.
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco3.sim.analizar_m3 [ruta]
"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from despliegue_marco import analizar_sim as AS  # noqa: E402
from despliegue_marco.post148 import analizar_b12 as AB  # noqa: E402

COMP = ('ORCA', 'AVOCADO', 'BBPSO')
MARGEN, ALFA = AB.MARGEN, AB.ALFA
GS_PUNTO, GS_SUP = 0.005, 0.01


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ruta = Path(argv[0]) if argv else AQUI.parent / 'resultados' / 'sim_149_m3.json'
    R, B = AS.cargar(ruta)
    out = dict(prerregistro='findings §AAAAAA-133', archivo=str(ruta), brazos={b: AS.resumen_brazo(list(M.values())) for b, M in B.items()})
    filas = []
    for X in COMP:
        a, b = 'V15a|M15', '%s_0|M0' % X
        D, lo, hi, n, bs = AS.diferencia(B, a, b, AS.exito_real)
        p = float((np.sum(bs <= 0.0) + 1) / (len(bs) + 1))
        ks, MA, MB = AS.pares(B, a, b)
        Dc, Lc, Uc, tab = AS.newcombe_pareado([AS.contacto(m) for m in MA], [AS.contacto(m) for m in MB], AS._z(ALFA / 3))
        filas.append(dict(comparador=X + '_0', n=n, d_exito=D, ic_exito=[lo, hi], p_exito=p, d_contacto=Dc, ic_contacto=[Lc, Uc],
                          tabla_contacto=tab, no_inferior=Uc <= MARGEN))
    rech, padj = AS.holm([r['p_exito'] for r in filas], ALFA)
    for r, h, pa in zip(filas, rech, padj):
        r.update(holm_rechaza=bool(h), p_holm=pa, supera=bool(h and r['no_inferior']))
    out['primarias'] = filas
    gs = {}
    for X in COMP:
        M = list(B['%s_0|M0' % X].values())
        x = int(sum(AS.contacto(m) for m in M))
        lo, hi = AS.wilson(x, len(M), AS._z(0.0125))          # IC bilateral 97.5 % (z = 2.24), el más exigente
        tasa = x / len(M)
        gs[X + '_0'] = dict(contactos=x, n=len(M), tasa=tasa, ic=[lo, hi], pasa=bool(tasa <= GS_PUNTO and hi <= GS_SUP),
                            brazo_fisico=('%s_0|M0' % X) if (tasa <= GS_PUNTO and hi <= GS_SUP) else ('%s_A|MN' % X))
    out['G_S'] = gs
    planes = [('V15a M15 − MN', 'V15a|M15', 'V15a|MN')]
    for X in COMP:
        planes += [('X_0|M0 − X_A|MN', X + '_0|M0', X + '_A|MN'), ('V15a|MN − X_A|MN (réplica §130)', 'V15a|MN', X + '_A|MN'),
                   ('V15a|M15 − X_A|MN', 'V15a|M15', X + '_A|MN')]
    sec = []
    for tipo, a, b in planes:
        if a not in B or b not in B:
            continue
        f = dict(tipo=tipo, a=a, b=b)
        for etq, fn in (('exito_real', AS.exito_real), ('contacto', AS.contacto), ('T_restringido', AS.t_restringido)):
            D, lo, hi, n, _ = AS.diferencia(B, a, b, fn)
            f[etq] = [D, lo, hi]
        sec.append(f)
    out['secundarias'] = sec
    porN = {}
    for X in COMP:
        ks, MA, MB = AS.pares(B, 'V15a|M15', '%s_0|M0' % X)
        for etq, sel in (('N=2', lambda m: m['N'] == 2 and m['familia_celda'] == 'mezcla'),
                         ('N=3', lambda m: m['N'] == 3 and m['familia_celda'] == 'mezcla'),
                         ('N=4', lambda m: m['N'] == 4 and m['familia_celda'] == 'mezcla'),
                         ('GUI×4', lambda m: m['familia_celda'] != 'mezcla')):
            d = [AS.exito_real(x) - AS.exito_real(y) for x, y in zip(MA, MB) if sel(x)]
            porN.setdefault('V15a|M15 − %s_0|M0' % X, {})[etq] = [float(np.mean(d)) if d else None, len(d)]
    out['por_N'] = porN
    out['errores'] = {b: sum(1 for m in M if 'error' in m) for b, M in R['brazos'].items()}
    sal = ruta.with_suffix('.analisis.json')
    sal.write_text(json.dumps(out, indent=1, default=float))
    print('%-16s %6s %6s %6s %7s %6s' % ('brazo', 'éxito', 'real', 'llegan', 'contac', 'T'))
    for b, s in out['brazos'].items():
        print('%-16s %6.3f %6.3f %6.3f %7.4f %6.1f' % (b, s['exito'], s['exito_real'], s['robots_llegan'], s['contactos'], s['T_restringido']))
    print('\nPRIMARIAS (149 M, marco nativo)')
    for r in filas:
        print('V15a|M15 − %-10s Δ=%+.3f [%+.3f, %+.3f] p_holm=%.4f %s | Δc=%+.4f [%+.4f, %+.4f] %s ⇒ %s' % (
            r['comparador'], r['d_exito'], *r['ic_exito'], r['p_holm'], 'rechaza' if r['holm_rechaza'] else 'no', r['d_contacto'],
            *r['ic_contacto'], 'no inferior' if r['no_inferior'] else 'NO no-inferior', 'SUPERA' if r['supera'] else 'no se demuestra'))
    print('\nG-S (contactos ≤ %.3f y Wilson 97.5 %% sup ≤ %.2f)' % (GS_PUNTO, GS_SUP))
    for k, g in gs.items():
        print('  %-10s %d/%d = %.4f  IC [%.4f, %.4f]  %s -> físico: %s' % (k, g['contactos'], g['n'], g['tasa'], *g['ic'],
                                                                         'PASA' if g['pasa'] else 'FALLA', g['brazo_fisico']))
    print('\nSECUNDARIAS (Δ exito_real [IC 97.5 %] | Δ contacto | Δ T)')
    for f in sec:
        print('%-32s %-14s − %-14s %+.3f [%+.3f, %+.3f] | %+.4f | %+.1f' % (f['tipo'], f['a'], f['b'], *f['exito_real'], f['contacto'][0],
                                                                         f['T_restringido'][0]))
    print('\nPOR N (Δ exito_real, n)')
    for k, v in porN.items():
        print('%-26s %s' % (k, '  '.join('%s %+.3f (%d)' % (e, x[0], x[1]) for e, x in v.items() if x[0] is not None)))
    print('errores por brazo:', out['errores'])
    print('guardado', sal)


if __name__ == '__main__':
    main()
