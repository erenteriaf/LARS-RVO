#!/usr/bin/env python3
"""[§129, auditoría fase 4, H2] fig6 rehecha: TODAS las barras sobre el subconjunto pareado de 600 episodios (reemplaza la fig6 original,
que mezclaba n = 2000 y n = 600). Uso: .venv-rl/bin/python -m despliegue_marco.post148.fig6_pareado"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI.parent))
from despliegue_marco import figuras_marco as FM  # noqa: E402

S = json.loads((AQUI / 'resultados' / 'sim_148_post_auditoria.json').read_text())['sub600']
B = {b: dict(exito_real=v['exito_real']) for b, v in S.items()}
FM.barras(B, 'exito_real', 'Éxito real en el subconjunto pareado (n = 600 por brazo): literal, reajustado y puro', 'fig6_secundarios.png',
          'fracción', marcos=('M15', 'MN', 'M0'), plan=['V15a', 'B1', 'ORCA', 'AVOCADO', 'BBPSO', 'ORCA_R', 'AVOCADO_R', 'BBPSO_R'])
print('fig6 rehecha')
