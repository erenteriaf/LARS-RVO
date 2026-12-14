"""[v15] Escribe despliegue_v15/manifiesto_v15.json con el sha256 de las políticas SELECCIONADAS (rl/results/v15/<modo>/
politica_seleccionada_<variante>.npz) y de v15/*.py. controlador_v15 rechaza cualquier política cuyo sha no esté aquí.
Uso (desde theory_sim, tras la selección del orquestador): .venv-rl/bin/python despliegue_v15/manifiesto_v15.py"""
import hashlib
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


if __name__ == '__main__':
    out = {}
    for m in ('alfa', 'mov'):
        for v in ('aprendida', 'mano'):
            p = RAIZ / 'rl' / 'results' / 'v15' / m / ('politica_seleccionada_%s.npz' % v)
            if p.exists():
                out['%s_%s' % (m, v)] = sha(p)
    out['_v15'] = {p.name: sha(p) for p in sorted((RAIZ / 'v15').glob('*.py'))}
    (Path(__file__).resolve().parent / 'manifiesto_v15.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != '_v15'}, indent=1))
