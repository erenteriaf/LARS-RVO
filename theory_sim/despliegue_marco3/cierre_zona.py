#!/usr/bin/env python3
"""[2026-12-11 ~19:35, §133 operación, pedido del usuario: «si está en la zona, llegó»] Cierre de corrida por zona de llegada.

Corre en la laptop junto a `serie133 correr`. Espera el `_lanzador.jsonl` nuevo de la corrida, lee las metas de su registro `arranque` y
sigue las poses de OptiTrack (misma calibración que `estado`). Cuando TODOS los robots están a ≤ 0.25 m de su meta (LLEGA_PROT del
protocolo, con el que ya se mide M1) de forma sostenida 2 s, manda ALTO a los 4: la corrida termina normal y M1 no cambia de definición.
Evita que un robot que ya está en su esquina orbite o titubee indefinidamente en modo --hasta-llegar. No toca nada a bordo ni hasheado.

  .venv-rl/bin/python -m despliegue_marco3.cierre_zona     (lanzarlo justo antes de `serie133 correr`)
"""
import ast
import json
import math
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / 'despliegue_abordo'))
if os.environ.get('SWAN_RED', '').lower() == 'orin':
    os.environ.pop('SWAN_DIRECTO', None)

ZONA, SOSTENIDO, ESPERA_MAX, DURA_MAX = 0.25, 1.0, 900.0, 1500.0


def main():
    from despliegue_marco3.posicionar_ot import OT
    from despliegue_v15 import lanzar_abordo_v15 as LV
    ses = RAIZ / 'despliegue_v14' / 'registros' / os.environ.get('SWAN_SESION', 'sesion_20261211')
    antes = set(p.name for p in ses.glob('mrc_*_lanzador.jsonl'))
    t0 = time.monotonic()
    lz = None
    if len(sys.argv) > 1:                               # corrida ya en curso: --tag TAG
        lz = ses / ('%s_lanzador.jsonl' % sys.argv[-1])
    while lz is None:                                   # la corrida nueva
        nuevos = [p for p in ses.glob('mrc_*_lanzador.jsonl') if p.name not in antes]
        if nuevos:
            lz = nuevos[0]
        elif time.monotonic() - t0 > ESPERA_MAX:
            print('cierre_zona: no apareció corrida nueva', flush=True)
            return 1
        time.sleep(0.5)
    metas = None
    while metas is None:
        for ln in lz.read_text(errors='replace').splitlines():
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if d.get('k') == 'arranque':
                metas = {int(x['robot']): tuple(x['meta']) for x in (d['plan'] if isinstance(d['plan'], list) else ast.literal_eval(d['plan']))}
                break
        time.sleep(0.5)
    print('cierre_zona: %s metas %s' % (lz.name[:-len('_lanzador.jsonl')], metas), flush=True)
    ot = OT()
    t_dentro = None
    while time.monotonic() - t0 < DURA_MAX:
        if '"k": "fin"' in lz.read_text(errors='replace')[-20000:]:
            print('cierre_zona: la corrida terminó sola', flush=True)
            return 0
        P = ot.poses()
        dentro = all(P.get(r) is not None and math.hypot(P[r][0] - m[0], P[r][1] - m[1]) <= ZONA for r, m in metas.items())
        if dentro:
            t_dentro = t_dentro or time.monotonic()
            if time.monotonic() - t_dentro >= SOSTENIDO:
                ds = {r: round(math.hypot(P[r][0] - m[0], P[r][1] - m[1]), 3) for r, m in metas.items()}
                print('cierre_zona: todos en zona (≤ %.2f m) %s ⇒ ALTO' % (ZONA, ds), flush=True)
                print(LV.alto_todos(sorted(metas), 'fin_todos_en_zona_025'), flush=True)
                return 0
        else:
            t_dentro = None
        time.sleep(0.2)
    return 1


if __name__ == '__main__':
    sys.exit(main())
