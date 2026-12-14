#!/usr/bin/env python3
"""métricas de una corrida a bordo: metricas_corrida.py TAG plan.json (desde theory_sim)."""
import json, math, sys
import numpy as np
D = "despliegue_v14/registros/sesion_20261119/"
tag, plan = sys.argv[1], json.load(open(sys.argv[2]))
META = {p['robot']: tuple(p['meta']) for p in plan}
L = [json.loads(l) for l in open(D + tag + "_lanzador.jsonl")]
ot = [d for d in L if d['k'] == 'pose_ot']
fin = [d for d in L if d['k'] == 'fin'][-1]
print('mínimas entre centros:', {k: round(v, 2) for k, v in fin['minimas'].items()})
for r in sorted(META):
    t = [json.loads(l) for l in open(D + f"{tag}_r{r}.jsonl")]
    tk = [d for d in t if d.get('k') == 'tick' and d.get('estado') == 'ARMADO' and d.get('pose')]
    arm = next(d['t'] for d in t if d.get('que') == 'ARMADO'); lle = next((d['t'] for d in t if d.get('que') == 'LLEGO'), None)
    last, fl, giro = 0, 0, 0.0
    for i, d in enumerate(tk):
        w = (d.get('cmd') or [0, 0])[1]
        if i:
            giro += abs(math.remainder(d['pose'][2] - tk[i-1]['pose'][2], 2*math.pi))
        if abs(w) >= 0.2:
            s = 1 if w > 0 else -1
            fl += bool(last and s != last); last = s
    O = np.array([d['pos'][str(r)] for d in ot if str(r) in d['pos']])
    largo = np.sum(np.linalg.norm(np.diff(O, axis=0), axis=1)); recta = math.dist(O[0], META[r])
    v = np.array([abs((d.get('vw') or [0])[0]) for d in tk]); dur = (lle or tk[-1]['t']) - arm
    esc = 100*np.mean([d.get('cat') == 'ESCUDO' for d in tk])
    print(f"r{r}: {'LLEGO' if lle else 'NO llegó'} {dur:.0f}s | recorrido x{largo/recta:.2f} | giro {math.degrees(giro):.0f}° | inversiones {fl} ({60*fl/dur:.1f}/min) | parado {100*np.mean(v<0.02):.0f}% | escudo {esc:.0f}% | final OT a {math.dist(O[-1], META[r]):.2f} m")
