"""Escribe despliegue_v14/manifiesto_v14r.json: sha256 de v14r/*.py (v14r no tiene protocolo congelado propio como v13b; ver
nucleo_v14.huella_paquete). Sin numba ni torch. Uso (desde theory_sim):  .venv-rl/bin/python -m despliegue_v14.manifiesto_v14r [--comprobar]
Reescribirlo cada vez que cambie un .py de v14r (y repetir paridad y pruebas)."""
import hashlib
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = Path(__file__).resolve().parent / 'manifiesto_v14r.json'


def hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((RAIZ / 'v14r').glob('*.py'))}


if __name__ == '__main__':
    h = hashes()
    if '--comprobar' in sys.argv:
        ref = json.load(open(SALIDA))['sha256']
        dif = sorted(set(k for k in ref if h.get(k) != ref[k]) | set(k for k in h if k not in ref))
        print('distintos:', dif)
        sys.exit(1 if dif else 0)
    json.dump(dict(creado=time.strftime('%Y-%m-%d %H:%M:%S'), nota='sha256 de v14r/*.py (margenes a la mitad sobre v13b; ver v14r/__init__.py)',
                   sha256=h), open(SALIDA, 'w'), indent=1)
    print('escrito', SALIDA, len(h), 'archivos')
