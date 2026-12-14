#!/usr/bin/env python3
"""Error de la pose a bordo (mapa+ICP) frente a OptiTrack a lo largo de una corrida. Alinea el reloj del robot con el de la laptop
buscando el desfase que minimiza la distancia entre la pose creída y la de OptiTrack (robots con relojes distintos).
Uso: error_localizacion.py TAG [robot ...]   (desde theory_sim)"""
import json, math, sys
import numpy as np
D = "despliegue_v14/registros/sesion_20261119/"


def serie(tag, r):
    L = [json.loads(l) for l in open(D + tag + "_lanzador.jsonl")]
    ot = [(d['t'], d['pos'][str(r)]) for d in L if d['k'] == 'pose_ot' and str(r) in d['pos']]
    To = np.array([x[0] for x in ot]); Po = np.array([x[1] for x in ot])
    t = [json.loads(l) for l in open(D + f"{tag}_r{r}.jsonl")]
    tk = [d for d in t if d.get('k') == 'tick' and d.get('pose') and d.get('estado') in ('ARMADO', 'NO_LISTO', 'LLEGO')]
    Tb = np.array([d['t'] for d in tk]); Pb = np.array([d['pose'] for d in tk])
    return To, Po, Tb, Pb, tk


def alinear(To, Po, Tb, Pb):
    mejor = None
    base = To[0] - Tb[0]
    for off in np.arange(base - 30, base + 30, 0.05):
        x = np.interp(Tb + off, To, Po[:, 0], left=np.nan, right=np.nan)
        y = np.interp(Tb + off, To, Po[:, 1], left=np.nan, right=np.nan)
        e = np.hypot(x - Pb[:, 0], y - Pb[:, 1])
        m = np.isfinite(e)
        if m.sum() < 0.5 * len(e):
            continue
        s = np.nanmedian(e)
        if mejor is None or s < mejor[0]:
            mejor = (s, off)
    return mejor[1]


if __name__ == '__main__':
    tag = sys.argv[1]
    robots = [int(x) for x in sys.argv[2:]] or [1, 2, 3, 4]
    for r in robots:
        To, Po, Tb, Pb, tk = serie(tag, r)
        off = alinear(To, Po, Tb, Pb)
        x = np.interp(Tb + off, To, Po[:, 0]); y = np.interp(Tb + off, To, Po[:, 1])
        e = np.hypot(x - Pb[:, 0], y - Pb[:, 1])
        k = int(np.argmax(e > 0.10)) if (e > 0.10).any() else None
        print(f"{tag} r{r}: error med {np.median(e):.3f} p95 {np.percentile(e,95):.3f} máx {e.max():.3f} m | final {e[-1]:.3f}"
              + (f" | > 10 cm desde t={Tb[k]-Tb[0]:.1f}s en real ({x[k]:.2f},{y[k]:.2f})" if k is not None else ""))
        np.save(f"/tmp/claude-1000/-home-erenteria--claude-spares-spare-iuwD5J/ca607cdf-5ba9-4176-8361-a98580483ec8/scratchpad/err_{tag}_r{r}.npy",
                np.column_stack([Tb - Tb[0], x, y, Pb[:, 0], Pb[:, 1], Pb[:, 2], e]))
