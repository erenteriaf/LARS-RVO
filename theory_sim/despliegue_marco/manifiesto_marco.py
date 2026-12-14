#!/usr/bin/env python3
"""[§129 enmienda 3, F5] Escribe despliegue_marco/manifiesto_marco.json con los sha256 de lo que entra en el lazo y no cubren los otros
manifiestos (despliegue_marco/*.py, v12/avocado.py, v12/orca_dd.py, v12b_v3/geom.py). sincronizar_marco.sh lo regenera antes de copiar;
controlador_marco.py lo comprueba a bordo."""
import hashlib
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EXTRA = ('v12/avocado.py', 'v12/orca_dd.py', 'v12b_v3/geom.py')
RUTA = RAIZ / 'despliegue_marco' / 'manifiesto_marco.json'


def archivos():
    return sorted(['despliegue_marco/' + p.name for p in (RAIZ / 'despliegue_marco').glob('*.py')]) + list(EXTRA)


def calcular():
    return {f: hashlib.sha256((RAIZ / f).read_bytes()).hexdigest() for f in archivos()}


def comprobar():
    if not RUTA.exists():
        return ['falta %s' % RUTA.name]
    ref = json.loads(RUTA.read_text())
    act = calcular()
    return ['%s distinto del manifiesto' % f for f in sorted(set(ref) | set(act)) if ref.get(f) != act.get(f)]


if __name__ == '__main__':
    RUTA.write_text(json.dumps(calcular(), indent=1))
    print('manifiesto', RUTA, len(calcular()), 'archivos')
