#!/usr/bin/env python3
"""[findings §130, resultados] Secundaria prerregistrada «por número de robots y celda» CON IC 97.5 % (el script congelado
analizar_b12 sólo dio medias por N). Descriptivo. Bootstrap pareado estratificado por celda, 4000 réplicas, semilla 130.
Uso: .venv-rl/bin/python -m despliegue_marco.post148.porN_ic
"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from despliegue_marco import analizar_sim as AS  # noqa: E402

RUTA = AQUI.parent / 'resultados' / 'sim_149_b12.json'
GRUPOS_N = (('N=2', lambda m: m['N'] == 2 and m['familia_celda'] == 'mezcla'),
            ('N=3', lambda m: m['N'] == 3 and m['familia_celda'] == 'mezcla'),
            ('N=4', lambda m: m['N'] == 4 and m['familia_celda'] == 'mezcla'),
            ('GUI×4', lambda m: m['familia_celda'] != 'mezcla'))


def ic(ks, d):
    d = np.asarray(d, float)
    bs = AS.boot_estrat(d, AS.estratos(ks), semilla=130)
    return [float(d.mean()), float(np.quantile(bs, 0.0125)), float(np.quantile(bs, 0.9875)), len(d)]


def main():
    R, B = AS.cargar(RUTA)
    out = {'por_N': {}, 'por_celda': {}, 'exito_por_N': {}}
    brazos = ['V15a|MN', 'B1s|MN'] + ['%s%s|MN' % (X, s) for X in ('ORCA', 'AVOCADO', 'BBPSO') for s in ('', '_A')]
    for b in brazos:
        M = list(B[b].values())
        out['exito_por_N'][b] = {e: [float(np.mean([AS.exito_real(m) for m in M if sel(m)])), sum(1 for m in M if sel(m))]
                                 for e, sel in GRUPOS_N}
    for a, b in [('V15a|MN', '%s%s|MN' % (X, s)) for X in ('ORCA', 'AVOCADO', 'BBPSO') for s in ('_A', '')] + \
            [('B1s|MN', '%s_A|MN' % X) for X in ('ORCA', 'AVOCADO', 'BBPSO')]:
        ks, MA, MB = AS.pares(B, a, b)
        clave = '%s − %s' % (a, b)
        for e, sel in GRUPOS_N:
            idx = [i for i, m in enumerate(MA) if sel(m)]
            out['por_N'].setdefault(clave, {})[e] = ic([ks[i] for i in idx], [AS.exito_real(MA[i]) - AS.exito_real(MB[i]) for i in idx])
        for cel in sorted({(k[0], k[1]) for k in ks}):
            idx = [i for i, k in enumerate(ks) if (k[0], k[1]) == cel]
            out['por_celda'].setdefault(clave, {})['/'.join(cel)] = ic([ks[i] for i in idx],
                                                                       [AS.exito_real(MA[i]) - AS.exito_real(MB[i]) for i in idx])
    sal = RUTA.with_name('sim_149_b12.porN_ic.json')
    sal.write_text(json.dumps(out, indent=1))
    print('exito_real por N')
    for b, v in out['exito_por_N'].items():
        print('%-16s %s' % (b, '  '.join('%s %.3f (%d)' % (e, x[0], x[1]) for e, x in v.items())))
    for tabla in ('por_N', 'por_celda'):
        print('\n%s (Δ exito_real [IC 97.5 %%], n)' % tabla)
        for k, v in out[tabla].items():
            print('%-30s %s' % (k, '  '.join('%s %+.3f [%+.3f, %+.3f] (%d)' % (e, *x) for e, x in v.items())))
    print('guardado', sal)


if __name__ == '__main__':
    main()
