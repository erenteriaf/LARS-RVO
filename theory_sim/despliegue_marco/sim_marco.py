#!/usr/bin/env python3
"""[paquete 2, findings §AAAAAA-129] Evaluación en simulación del marco común: los 12 brazos (6 planificadores × 2 marcos) en el
entorno v15 SIN modificarlo, con episodios PAREADOS (misma semilla ⇒ misma escena, plantas, sensores y σ en todos los brazos).

La sustitución es la misma que a bordo: tras `Episodio.reset()` se cambia `ep.n13[i]` (comparadores) y `ep.capas[i]` (marco MN) y,
para los comparadores, se prepara el planificador nuevo en t = 0 (como comparadores/sim_diagonal4_20261127.py). Con (B1|B1h|V15a, M15)
no se cambia nada: el episodio es exactamente el de v15.evaluar / v15.mappo (compuerta G1).

Celdas (como el confirmatorio §109, estrato «mezcla»): heterogeneo (+0), extremos (+100 000), iguales (+200 000), GUI intercambio ×4
con extremos (+300 000). Bancos: 147 M desarrollo/humo, 148 M estudio (findings §129).
Uso (desde theory_sim):
  .venv-rl/bin/python -m despliegue_marco.sim_marco --banco 147 --n 4,4,2,2 --procesos 16 [--brazos V15a|M15,ORCA|MN,...]
Salida: despliegue_marco/resultados/sim_<banco>[_<etiqueta>].json (por episodio; se reescribe tras cada brazo).
"""
import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

CELDAS = (('heterogeneo', None, None, 0), ('extremos', None, None, 100_000), ('iguales', None, None, 200_000),
          ('extremos', 'gui_intercambio', 4, 300_000))
PRIMARIOS = tuple('%s|%s' % (p, m) for m in ('M15', 'MN') for p in ('V15a', 'B1', 'B1h', 'ORCA', 'AVOCADO', 'BBPSO'))
SECUNDARIOS = (tuple('%s|%s' % (p, m) for m in ('M15', 'MN') for p in ('ORCA_R', 'AVOCADO_R', 'BBPSO_R')) +
               tuple('%s|M0' % p for p in ('B1', 'ORCA', 'AVOCADO', 'BBPSO')))
BRAZOS = PRIMARIOS + SECUNDARIOS
BANCOS = {147: 'desarrollo_humo', 148: 'estudio', 149: 'reserva'}
_A = {}


def _actor():
    """actor torch de V15-α aprendida (como v15c.confirmatorio._pesos), cacheado por proceso."""
    if 'actor' not in _A:
        import torch
        from v15 import red as RD
        from despliegue_marco.marco import POLITICA_V15A
        P = dict(np.load(POLITICA_V15A, allow_pickle=False))
        a = RD.Actor(RD.D_ACC, 'aprendida')
        a.load_state_dict({k[3:].replace('__', '.'): torch.tensor(v, dtype=torch.float32) for k, v in P.items() if k.startswith('p__')})
        a.eval()
        _A['actor'] = a
    return _A['actor']


def sustituir(ep, planificador, marco):
    """cambia la ranura del planificador y/o las capas de un Episodio recién reiniciado (no toca nada más)."""
    from despliegue_marco import marco as MA
    for i in range(ep.N):
        if marco != 'M15':
            ep.capas[i] = MA.crear_capas(marco, planificador)
        ad = MA.crear_planificador(planificador, ep.v_max, float(ep.sig_c[i]), id_robot=i + 1, semilla=i + 1)
        if marco != 'M15' and ep.guion[i] not in ('ciego', 'quieto'):    # auditoría F8: las capas nuevas ven la llegada en t = 0
            ep.llego[i] = ep.capas[i].llegada(ep.t, ep.bel[i], ep.metas[i], ep.tw_med[i][0], ep.per[i])
        if ad is None:
            continue
        ep.n13[i] = ad
        if ep.guion[i] in ('ciego', 'quieto') or ep.llego[i]:
            continue
        dg, b = ep._meta_rel(i)
        ad.preparar(ep.t, ep.per[i], dg, b, ep.tw_med[i][0], 0.0)
        v, w, inf = ad.resolver()
        ep.uN[i] = (v, w)
        ep.uN_vH[i] = inf['vH']


def episodio_brazo(brazo, estrato, semilla, tipo, familia=None, N=None):
    import torch
    from v15 import entorno as EN
    from v15 import evaluar as EV
    planificador, marco = brazo.split('|')
    Nr = EV._N_de(semilla, estrato, familia, N)
    sig = EV.sigmas_de(semilla, Nr, tipo)
    modo = 'alfa' if planificador == 'V15a' else 'nominal'
    variante = 'mano' if planificador == 'B1h' else 'aprendida'
    ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo=modo, familia=familia, N=N, sigmas=tuple(sig), guiones=tuple([None] * Nr),
                                    variante=variante), semilla)
    obs, info = ep.reset()
    sustituir(ep, planificador, marco)
    actor = _actor() if planificador == 'V15a' else None
    if actor is not None:
        hs, hp = actor.h0(ep.N)
    giro = np.zeros(ep.N, int)
    nav = np.zeros(ep.N, int)
    t0 = time.perf_counter()
    while True:
        llego = ep.llego.copy()
        acc = None
        if actor is not None:
            sg = info['sigma_ef'].astype(np.float32)
            with torch.no_grad():
                mu, _, hs, hp, _, _ = actor(torch.from_numpy(obs[:, None, :]), torch.from_numpy(sg[:, None]), hs, hp, 'B')
            acc = np.clip(mu[:, 0].numpy().astype(np.float64), -1.0, 1.0)
        obs, _, te, tr, info = ep.step(acc)
        for i in range(ep.N):
            if not llego[i]:
                nav[i] += 1
                giro[i] += int(abs(ep.u_env[i, 0]) < 0.02 and abs(ep.u_env[i, 1]) >= 0.2)
        if te or tr:
            break
    m = info['metricas']
    m = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in m.items() if k not in ('conflictos', 'lados')}   # pesados; P_ok va en p_ok
    m.update(brazo=brazo, planificador=planificador, marco=marco, sigmas=sig, semilla=int(semilla), tipo=tipo, familia_celda=familia or 'mezcla',
             frac_giro_sitio=(giro / np.maximum(nav, 1)).tolist(), capas_n=[dict(c.n) for c in ep.capas],
             seg_cpu=round(time.perf_counter() - t0, 2), t_fin=float(ep.t))
    return m


def _uno(args):
    try:
        return episodio_brazo(*args)
    except Exception as ex:                       # noqa: BLE001 — se registra y se informa; no se oculta
        import traceback
        return dict(error=repr(ex), traza=traceback.format_exc()[-2000:], brazo=args[0], semilla=int(args[2]), tipo=args[3])


def _ini():
    from v15 import mappo as MP
    from v15 import perfil as PF
    MP._ini_trabajador(PF.RESUMEN)
    os.environ['OPENBLAS_NUM_THREADS'] = '1'


def integridad():
    """v15 igual al protocolo congelado y comparadores congelados intactos; si no, no corre."""
    import subprocess
    from despliegue_v15 import nucleo_v15 as NV
    h = NV.huella_paquete()
    errores = []
    if h['distintos_del_protocolo']:
        errores.append('v15 difiere del protocolo: %s' % h['distintos_del_protocolo'])
    r = subprocess.run(['sha256sum', '-c', '--quiet', 'comparadores/congelado_20261123.sha256'], cwd=RAIZ, capture_output=True, text=True)
    if r.returncode != 0:
        errores.append('comparadores congelados alterados: %s' % (r.stdout + r.stderr)[:500])
    return errores


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--banco', type=int, required=True, choices=sorted(BANCOS))
    ap.add_argument('--n', default='4,4,2,2', help='episodios por celda: heterogeneo,extremos,iguales,gui')
    ap.add_argument('--brazos', default=','.join(BRAZOS), help='lista, o «primarios» / «secundarios» / «todos»')
    ap.add_argument('--procesos', type=int, default=16)
    ap.add_argument('--etiqueta', default='')
    a = ap.parse_args(argv)
    err = integridad()
    if err:
        raise SystemExit('NO CORRE: ' + '; '.join(err))
    n = [int(x) for x in a.n.split(',')]
    brazos = {'primarios': list(PRIMARIOS), 'secundarios': list(SECUNDARIOS), 'todos': list(BRAZOS)}.get(a.brazos) or \
        [b for b in a.brazos.split(',') if b]
    for b in brazos:
        if b not in BRAZOS:
            raise SystemExit('brazo %r no es uno de %s' % (b, BRAZOS))
    base = a.banco * 1_000_000
    jobs_celda = []
    for (tipo, fam, N, d), nn in zip(CELDAS, n):
        for s in range(base + d, base + d + nn):
            jobs_celda.append((tipo, fam, N, s))
    salida = AQUI / 'resultados' / ('sim_%d%s.json' % (a.banco, ('_' + a.etiqueta) if a.etiqueta else ''))
    salida.parent.mkdir(exist_ok=True)
    from despliegue_marco import marco as MA
    R = dict(prerregistro='findings §AAAAAA-129', banco=a.banco, uso=BANCOS[a.banco], n=n, hashes=MA.hashes_paquete(),
             brazos={})
    from v15 import mappo as MP
    with ProcessPoolExecutor(a.procesos, initializer=_ini, mp_context=MP.mp.get_context('spawn')) as ex:
        for b in brazos:
            t0 = time.time()
            jobs = [(b, 'mezcla', s, tipo, fam, N) for (tipo, fam, N, s) in jobs_celda]
            M = list(ex.map(_uno, jobs, chunksize=1))
            errs = [m for m in M if 'error' in m]
            R['brazos'][b] = M
            ok = [m for m in M if 'error' not in m]
            ex_ = np.mean([m['exito'] for m in ok]) if ok else float('nan')
            co = np.mean([m['contacto'] is not None for m in ok]) if ok else float('nan')
            print('%-12s n=%d errores=%d éxito=%.3f contacto=%.3f  %.0f s' % (b, len(M), len(errs), ex_, co, time.time() - t0), flush=True)
            for e in errs[:2]:
                print('   ERROR', e['semilla'], e['error'], e['traza'][-600:], flush=True)
            salida.write_text(json.dumps(R, default=lambda x: x.tolist() if hasattr(x, 'tolist') else str(x)))
    print('guardado', salida)


if __name__ == '__main__':
    main()
