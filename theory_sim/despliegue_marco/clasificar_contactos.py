#!/usr/bin/env python3
"""[§129, verificación del auditor fase 3, punto 4] Clasifica por MECANISMO cada episodio con contacto de un archivo de sim_marco:
re-ejecuta el episodio (determinista, mismo código congelado) con trazas y mira, en el último segundo antes del contacto, qué hacía cada
uno de los dos robots implicados (los dos más cercanos entre centros al terminar):
  arranque          el contacto ocurre en los primeros 2 s
  giro_C5n          alguno estaba en la fase «girar» de la maniobra de la C5 neutra (se atribuye al MARCO MN)
  giro_C5           alguno estaba en el giro de desbloqueo/escape de la C5 de V15 (marco M15)
  giro_planificador alguno giraba en el sitio (|v| < 0.02, |ω| ≥ 0.2) por mando del planificador
  acercamiento      lo demás (traslación)
y si la pista del otro, vista por cada uno, era móvil o quieta. Estructura: se informa aparte.
Uso: .venv-rl/bin/python -m despliegue_marco.clasificar_contactos resultados/sim_148_primarios.json [--procesos 16]
"""
import argparse
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))


def traza(args):
    brazo, semilla, tipo, familia, N = args
    import numpy as np
    from despliegue_marco import sim_marco as SM
    from v15 import entorno as EN
    from v15 import evaluar as EV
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
    hist = []
    while True:
        acc = None
        if actor is not None:
            sg = info['sigma_ef'].astype(np.float32)
            with torch.no_grad():
                mu, _, hs, hp, _, _ = actor(torch.from_numpy(obs[:, None, :]), torch.from_numpy(sg[:, None]), hs, hp, 'B')
            acc = np.clip(mu[:, 0].numpy().astype(np.float64), -1.0, 1.0)
        obs, _, te, tr, info = ep.step(acc)
        fila = []
        for i in range(ep.N):
            c = ep.capas[i]
            man = getattr(c, 'maniobra', None)
            fila.append(dict(v=float(ep.u_env[i, 0]), w=float(ep.u_env[i, 1]), c5n=None if man is None else man['fase'],
                             c5=bool(getattr(c, 'girando', False) or getattr(c, 'escape', None) is not None),
                             moviles=[bool(p['movil']) for p in ep.per[i]['pistas'][:2]]))
        hist.append((ep.t, fila))
        if te or tr:
            break
    m = info['metricas']
    out = dict(brazo=brazo, semilla=semilla, tipo=tipo, contacto=m['contacto'], t=float(ep.t))
    if m['contacto'] != 'robot':
        out['mecanismo'] = 'estructura' if m['contacto'] else 'sin contacto (no reproducido)'
        return out
    q = ep.planta.q
    n = ep.n_rob
    par = min(((i, j) for i in range(n) for j in range(i + 1, n)), key=lambda ij: math.hypot(q[ij[0]][0] - q[ij[1]][0], q[ij[0]][1] - q[ij[1]][1]))
    ag = [k for k in par if k < ep.N]
    ult = [f for (t, f) in hist if t >= ep.t - 1.0 - 1e-9]
    mec = 'acercamiento'
    if ep.t <= 2.0 + 1e-9:
        mec = 'arranque'
    elif any(f[k]['c5n'] == 'girar' for f in ult for k in ag):
        mec = 'giro_C5n'
    elif any(f[k]['c5'] for f in ult for k in ag):
        mec = 'giro_C5'
    elif any(abs(f[k]['v']) < 0.02 and abs(f[k]['w']) >= 0.2 for f in ult[-3:] for k in ag):
        mec = 'giro_planificador'
    out.update(mecanismo=mec, par=list(par), quieto_implicado=any(k >= ep.N for k in par),
               pista_movil=[hist[-1][1][k]['moviles'][:1] for k in ag])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('ruta')
    ap.add_argument('--procesos', type=int, default=16)
    a = ap.parse_args(argv)
    R = json.loads(Path(a.ruta).read_text())
    jobs = []
    for brazo, M in R['brazos'].items():
        for m in M:
            if 'error' not in m and m.get('contacto'):
                fam = None if m.get('familia_celda', 'mezcla') == 'mezcla' else m['familia_celda']
                jobs.append((brazo, m['semilla'], m['tipo'], fam, 4 if fam else None))
    from v15 import mappo as MP
    from despliegue_marco import sim_marco as SM
    with ProcessPoolExecutor(a.procesos, initializer=SM._ini, mp_context=MP.mp.get_context('spawn')) as ex:
        res = list(ex.map(traza, jobs, chunksize=1))
    por = {}
    for r in res:
        por.setdefault(r['brazo'], Counter())[r['mecanismo']] += 1
    for b, c in sorted(por.items()):
        print('%-14s %s' % (b, dict(c)))
    sal = Path(a.ruta).with_suffix('.contactos.json')
    sal.write_text(json.dumps(dict(por_brazo={b: dict(c) for b, c in por.items()}, episodios=res), indent=1))
    print('guardado', sal)


if __name__ == '__main__':
    main()
