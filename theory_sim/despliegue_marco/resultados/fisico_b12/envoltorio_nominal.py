#!/usr/bin/env python3
"""DESVIACIÓN DECLARADA (2026-12-10, sesión física B12): `comparadores.analisis_serie_20261127.analizar` (hasheado en §131) lee
tiempos['nominal'] en cada tick ARMADO; los ticks del brazo V15a sólo traen tiempos['total'] y el análisis truena (KeyError).
Este envoltorio NO modifica ningún archivo hasheado: envuelve `leer_jsonl` para que, si falta 'nominal', se rellene con 'total'
(sólo alimenta la métrica de cómputo por tick) y marca los ticks rellenados. Luego ejecuta `analizar_fisico_b12` tal cual.
Uso: SWAN_SESION=... .venv-rl/bin/python despliegue_marco/resultados/fisico_b12/envoltorio_nominal.py [args de analizar_fisico_b12]
"""
import runpy, sys
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ))
import comparadores.analisis_serie_20261127 as AS
_orig = AS.leer_jsonl
RELLENOS = [0]
def leer_jsonl(p):
    L = _orig(p)
    for d in L:
        t = d.get('tiempos') if isinstance(d, dict) else None
        if isinstance(t, dict) and 'total' in t and 'nominal' not in t:
            t['nominal'] = t['total']; t['_nominal_relleno'] = True; RELLENOS[0] += 1
    return L
AS.leer_jsonl = leer_jsonl
sys.argv = ['analizar_fisico_b12'] + sys.argv[1:]
try:
    runpy.run_module('despliegue_marco.post148.analizar_fisico_b12', run_name='__main__', alter_sys=True)
finally:
    print('[envoltorio] ticks con nominal rellenado desde total: %d' % RELLENOS[0])
