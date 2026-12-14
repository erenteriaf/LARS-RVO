#!/usr/bin/env python3
"""[findings §130, preparación física] Compuerta de la ruta a bordo de los X_A (post148/abordo_b12.py). Tres pruebas, criterio exacto:
  P1  kw y radio de abordo_b12 = los de b12 (la ruta de 149 M) para ORCA_A, AVOCADO_A, BBPSO_A; integridad del manifiesto OK.
  P2  paridad núcleo a bordo ↔ simulación (= G1-a de prueba_paridad_marco): ControladorMarco('X_A', 'MN') recibe lo mismo que la
      percepción del entorno y debe mandar EXACTAMENTE lo mismo, tick a tick (peor |Δu| = 0.0).
  P3  la ruta a bordo, en sim_marco, reproduce los episodios guardados de 149 M (exito_real, contacto, T_llegada, llego_real).
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.post148.paridad_b12 [--n 3] [--k 2]
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from despliegue_marco.post148 import abordo_b12 as AB  # noqa: E402


def p1():
    from despliegue_marco.post148 import b12_enm as E
    from despliegue_marco.post148 import b12 as B
    cA = E.conf_A()
    ok = True
    for b, c in AB.cargar()['brazos'].items():
        X = c['metodo']
        igual = AB.kw_adaptador(X, c['conf']) == B.kw_adaptador(X, cA[X]) and AB.PRr(c['conf']['r']).R_B == B.PRr(cA[X]['r']).R_B
        ok &= igual
        print('P1 %-10s kw/r idénticos a b12: %s' % (b, igual), flush=True)
    err = AB.integridad()
    print('P1 integridad manifiesto:', err or 'OK', flush=True)
    return ok and not err


def p2(n):
    from despliegue_marco import prueba_paridad_marco as PP
    peor = 0.0
    for b in AB.BRAZOS:
        for k in range(n):
            r = PP.un_episodio(PP.SEM0 + 10 * k, b + '|MN')
            peor = max(peor, r['peor_mando'])
            print('P2 %-12s semilla %d N=%d ticks %4d peor |Δu| %.3g llegadas %s/%s' % (
                b + '|MN', r['semilla'], r['N'], r['ticks'], r['peor_mando'], r['llegaron'], r['llegaron_env']), flush=True)
    print('P2 paridad núcleo↔sim', 'OK' if peor == 0.0 else 'FALLA', '(peor %.3g)' % peor, flush=True)
    return peor == 0.0


def p3(k):
    from despliegue_marco import sim_marco as SM
    from despliegue_marco.post148 import b12 as B
    R = json.loads(B.EVAL.read_text())
    SM._ini()
    ok = True
    for b in AB.BRAZOS:
        guardados = R['brazos'][b + '|MN']
        vistos = {}
        for m in guardados:                                   # k primeros episodios de cada celda
            c = (m['tipo'], m.get('familia_celda'))
            if len(vistos.setdefault(c, [])) < k:
                vistos[c].append(m)
        for c, ms in vistos.items():
            for m in ms:
                fam = None if m.get('familia_celda') in (None, 'mezcla') else m['familia_celda']
                N = m['N'] if fam else None
                x = SM._uno((b + '|MN', 'mezcla', m['semilla'], m['tipo'], fam, N))
                campos = ('exito_real', 'contacto', 'T_llegada', 'llego_real')
                igual = all(json.dumps(x.get(f), default=str) == json.dumps(m.get(f), default=str) for f in campos)
                ok &= igual
                print('P3 %-12s %-28s semilla %d  %s' % (b + '|MN', '/'.join(str(z) for z in c), m['semilla'], 'igual' if igual else
                                                          'DIFIERE %s' % {f: (x.get(f), m.get(f)) for f in campos}), flush=True)
    print('P3 reproduce 149 M', 'OK' if ok else 'FALLA', flush=True)
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=3)
    ap.add_argument('--k', type=int, default=2)
    a = ap.parse_args(argv)
    AB.instalar()
    r = [p1(), p2(a.n), p3(a.k)]
    print('COMPUERTA b12 a bordo:', 'OK' if all(r) else 'FALLA', r)
    return 0 if all(r) else 1


if __name__ == '__main__':
    sys.exit(main())
