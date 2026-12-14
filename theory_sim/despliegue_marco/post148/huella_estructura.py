#!/usr/bin/env python3
"""[§129, auditoría fase 4, H1-b; sensibilidad NO prerregistrada en origen] Re-ejecuta (determinista) cada episodio con contacto de
ESTRUCTURA y comprueba si la HUELLA real (HU.POLI, la misma de los contactos robot-robot) entra en la estructura en algún sub-paso,
muestreando el contorno cada 5 mm con el signo de holgura_estructura (negativo dentro de un cubo o fuera de la arena).
Uso: .venv-rl/bin/python -m despliegue_marco.post148.huella_estructura resultados/sim_148_primarios.json
"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI.parent))


def contorno(paso=0.005):
    import numpy as np
    from v15 import huella as HU
    P = HU.POLI
    pts = []
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        n = max(1, int(math.ceil(math.hypot(*(b - a)) / paso)))
        for s in range(n):
            pts.append(a + (b - a) * s / n)
    return np.array(pts)


def uno(args):
    brazo, semilla, tipo, familia, N = args
    import numpy as np
    from despliegue_marco import sim_marco as SM
    from v15 import entorno as EN
    from v15 import evaluar as EV
    from v15 import planta as PL
    from v15 import params as PR
    C = contorno()
    pl, mc = brazo.split('|')
    Nr = EV._N_de(semilla, 'mezcla', familia, N)
    sig = EV.sigmas_de(semilla, Nr, tipo)
    ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='alfa' if pl == 'V15a' else 'nominal', familia=familia, N=N, sigmas=tuple(sig),
                                    guiones=tuple([None] * Nr), variante='mano' if pl == 'B1h' else 'aprendida'), semilla)
    obs, info = ep.reset()
    SM.sustituir(ep, pl, mc)
    actor = SM._actor() if pl == 'V15a' else None
    if actor is not None:
        import torch
        hs, hp = actor.h0(ep.N)
    hmin_h, hmin_d = math.inf, math.inf
    while True:
        acc = None
        if actor is not None:
            sg = info['sigma_ef'].astype(np.float32)
            with torch.no_grad():
                mu, _, hs, hp, _, _ = actor(torch.from_numpy(obs[:, None, :]), torch.from_numpy(sg[:, None]), hs, hp, 'B')
            acc = np.clip(mu[:, 0].numpy().astype(np.float64), -1.0, 1.0)
        obs, _, te, tr, info = ep.step(acc)
        P = ep.planta
        idx = [(P.k - s) % PL.H_HIST for s in range(EN.NSUB)]
        for i in range(ep.N):
            for k in idx:
                x, y, th = P.hist_q[i, k, :3]
                hmin_d = min(hmin_d, ep.esc.holgura_estructura(x, y) - PR.R_B)
                c, s = math.cos(th), math.sin(th)
                for px, py in C:
                    h = ep.esc.holgura_estructura(x + c * px - s * py, y + s * px + c * py)
                    if h < hmin_h:
                        hmin_h = h
        if te or tr:
            break
    m = info['metricas']
    return dict(brazo=brazo, semilla=semilla, tipo=tipo, contacto=m['contacto'], holgura_disco_min=hmin_d, holgura_huella_min=hmin_h,
                toque_huella=hmin_h < 0.0)


def main():
    ruta = sys.argv[1]
    R = json.loads(Path(ruta).read_text())
    jobs = []
    for brazo, M in R['brazos'].items():
        for m in M:
            if m.get('contacto') == 'estructura':
                fam = None if m.get('familia_celda', 'mezcla') == 'mezcla' else m['familia_celda']
                jobs.append((brazo, m['semilla'], m['tipo'], fam, 4 if fam else None))
    from v15 import mappo as MP
    from despliegue_marco import sim_marco as SM
    with ProcessPoolExecutor(16, initializer=SM._ini, mp_context=MP.mp.get_context('spawn')) as ex:
        res = list(ex.map(uno, jobs, chunksize=1))
    for r in res:
        print('%-10s %d %-12s contacto=%s disco %.4f huella %.4f toque=%s' % (r['brazo'], r['semilla'], r['tipo'], r['contacto'],
                                                                         r['holgura_disco_min'], r['holgura_huella_min'], r['toque_huella']))
    sal = Path(ruta).with_suffix('.huella_estructura.json')
    sal.write_text(json.dumps(res, indent=1, default=float))
    print('guardado', sal)


if __name__ == '__main__':
    main()
