#!/usr/bin/env python3
"""[findings §AAAAAA-133, G-P3] Compuerta de la ruta a bordo de los X_0 (despliegue_marco3/abordo_m3.py). Criterio exacto:
  P1  kw y radio de abordo_m3 = los de la simulación (ajuste_m0.conf_0 -> b12.kw_adaptador / b12.PRr) para ORCA_0, AVOCADO_0, BBPSO_0;
      integridad de los manifiestos (b12 y m3) OK.
  P2  paridad núcleo a bordo ↔ simulación (= paridad_b12 P2): ControladorMarco('X_0', 'M0') recibe lo mismo que la percepción del
      entorno y manda EXACTAMENTE lo mismo, tick a tick (peor |Δu| = 0.0). También V15a|M15 (el otro brazo nativo).
  P3  la ruta a bordo, en sim_marco, reproduce los episodios guardados de 149 M de §133 (exito_real, contacto, T_llegada, llego_real).
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco3.paridad_m3 [--n 3] [--k 2]
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from despliegue_marco3 import abordo_m3 as A3  # noqa: E402


def p1():
    from despliegue_marco.post148 import abordo_b12 as AB
    from despliegue_marco.post148 import b12 as B
    from despliegue_marco3.sim import ajuste_m0 as AJ
    c0 = AJ.conf_0()
    ok = True
    for b, c in A3.cargar()['brazos'].items():
        X = c['metodo']
        igual = AB.kw_adaptador(X, c['conf']) == B.kw_adaptador(X, c0[X]) and AB.PRr(c['conf']['r']).R_B == B.PRr(c0[X]['r']).R_B
        ok &= igual
        print('P1 %-10s kw/r idénticos a la simulación: %s' % (b, igual), flush=True)
    ok &= set(A3.cargar()['brazos']) == set(A3.BRAZOS_0)
    err = AB.integridad() + A3.integridad()
    print('P1 integridad manifiestos:', err or 'OK', flush=True)
    return ok and not err


def p2(n):
    from despliegue_marco import prueba_paridad_marco as PP
    peor = 0.0
    for brazo in [b + '|M0' for b in A3.BRAZOS_0] + ['V15a|M15']:
        for k in range(n):
            r = PP.un_episodio(PP.SEM0 + 10 * k, brazo)
            peor = max(peor, r['peor_mando'])
            print('P2 %-12s semilla %d N=%d ticks %4d peor |Δu| %.3g llegadas %s/%s' % (
                brazo, r['semilla'], r['N'], r['ticks'], r['peor_mando'], r['llegaron'], r['llegaron_env']), flush=True)
    print('P2 paridad núcleo↔sim', 'OK' if peor == 0.0 else 'FALLA', '(peor %.3g)' % peor, flush=True)
    return peor == 0.0


def p3(k):
    from despliegue_marco import sim_marco as SM
    from despliegue_marco3.sim import ajuste_m0 as AJ
    R = json.loads(AJ.EVAL.read_text())
    SM._ini()
    ok = True
    for b in A3.BRAZOS_0:
        guardados = R['brazos'][b + '|M0']
        vistos = {}
        for m in guardados:
            c = (m['tipo'], m.get('familia_celda'))
            if len(vistos.setdefault(c, [])) < k:
                vistos[c].append(m)
        for c, ms in vistos.items():
            for m in ms:
                fam = None if m.get('familia_celda') in (None, 'mezcla') else m['familia_celda']
                N = m['N'] if fam else None
                x = SM._uno((b + '|M0', 'mezcla', m['semilla'], m['tipo'], fam, N))
                campos = ('exito_real', 'contacto', 'T_llegada', 'llego_real')
                igual = all(json.dumps(x.get(f), default=str) == json.dumps(m.get(f), default=str) for f in campos)
                ok &= igual
                print('P3 %-12s %-28s semilla %d  %s' % (b + '|M0', '/'.join(str(z) for z in c), m['semilla'], 'igual' if igual else
                                                          'DIFIERE %s' % {f: (x.get(f), m.get(f)) for f in campos}), flush=True)
    print('P3 reproduce 149 M (§133)', 'OK' if ok else 'FALLA', flush=True)
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=3)
    ap.add_argument('--k', type=int, default=2)
    a = ap.parse_args(argv)
    A3.instalar()
    r = [p1(), p2(a.n), p3(a.k)]
    print('COMPUERTA G-P3 (X_0 a bordo):', 'OK' if all(r) else 'FALLA', r)
    return 0 if all(r) else 1


if __name__ == '__main__':
    sys.exit(main())
