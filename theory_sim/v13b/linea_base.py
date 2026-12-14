"""V13: rendimiento del entorno y línea base B1 (N13 + E13, modo 'nominal') en desarrollo (ESPEC §8).

Uso (desde theory_sim):  .venv-rl/bin/python -m v13b.linea_base [rendimiento] [b1]
Escribe v13b/resultados/rendimiento.json y v13b/resultados/b1_desarrollo.json. Semillas 130 000 000 + k (desarrollo).
"""
import json
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from v13b import entorno as EN

OUT = Path(__file__).resolve().parent / 'resultados'
S0 = 130_000_000


def _episodio(args):
    estrato, k = args
    ep = EN.Episodio(EN.CfgEpisodio(estrato=estrato, modo='nominal'), S0 + k)
    ep.reset()
    t = time.time()
    n = 0
    while True:
        o, r, term, trunc, info = ep.step()
        n += ep.N
        if term or trunc:
            break
    m = info['metricas']
    m['semilla'] = S0 + k
    m['ticks_agente'] = n
    m['seg_pared'] = time.time() - t
    m['truncado'] = bool(trunc)
    return m


def rendimiento(segundos=60.0, estrato='mezcla'):
    """ticks de agente por segundo en UN proceso (estrato mezcla, episodios completos, incluye reset)."""
    _episodio((estrato, 999_000))                       # calentamiento (compilación numba en caché)
    t0 = time.time()
    n = ep_n = 0
    k = 0
    while time.time() - t0 < segundos:
        m = _episodio((estrato, 100_000 + k))
        n += m['ticks_agente']
        ep_n += 1
        k += 1
    dt = time.time() - t0
    return dict(estrato=estrato, ticks_agente=n, episodios=ep_n, segundos=dt, ticks_agente_por_s=n / dt,
                nota='un proceso, OPENBLAS_NUM_THREADS=1, episodios completos con reset; semillas 130 100 000 + k')


def resumir(M):
    N = len(M)
    ex = np.array([m['exito'] for m in M])
    cont = Counter(m['contacto'] for m in M if m['contacto'])
    J = np.array([m['J_sigma'] for m in M])
    inv = np.concatenate([m['inversiones_por_min'] for m in M])
    par = np.concatenate([m['frac_parado'] for m in M])
    esc = np.concatenate([m['frac_escudo'] for m in M])
    hol = np.array([m['holgura_min'] for m in M])
    lados = Counter(l for m in M for l in m['lados'])
    fam = Counter(m['familia'] for m in M)
    exf = {f: float(np.mean([m['exito'] for m in M if m['familia'] == f])) for f in fam}
    cf = {f: int(sum(1 for m in M if m['familia'] == f and m['contacto'])) for f in fam}

    def sub(mm):
        if not mm:
            return None
        return dict(n=len(mm), exito=float(np.mean([m['exito'] for m in mm])),
                    contactos=int(sum(1 for m in mm if m['contacto'])),
                    contactos_fuera_contrato=int(sum(1 for m in mm if m['contacto'] and m.get('episodio_fuera_contrato'))),
                    J_sigma=float(np.mean([m['J_sigma'] for m in mm])),
                    inversiones_por_min=float(np.median(np.concatenate([m['inversiones_por_min'] for m in mm]))),
                    frac_parado=float(np.mean(np.concatenate([m['frac_parado'] for m in mm]))),
                    frac_escudo=float(np.mean(np.concatenate([m['frac_escudo'] for m in mm]))),
                    truncados=int(sum(m['truncado'] for m in mm)),
                    lados=dict(Counter(l for m in mm for l in m['lados'])))
    familias = {f: sub([m for m in M if m['familia'] == f]) for f in sorted(fam)}
    llc = [x for m in M for x in m.get('llego_donde_creia', [])]

    def ic(p, n):
        z = 1.96
        c = (p + z * z / (2 * n)) / (1 + z * z / n)
        h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        return [float(c - h), float(c + h)]
    return dict(
        episodios=N, exito=float(ex.mean()), exito_ic95_wilson=ic(ex.mean(), N),
        contactos_por_tipo=dict(cont), episodios_con_contacto=int(sum(cont.values())),
        frac_contacto=float(sum(cont.values()) / N), contacto_ic95_wilson=ic(sum(cont.values()) / N, N),
        J_sigma_media=float(J.mean()), J_sigma_mediana=float(np.median(J)),
        inversiones_por_min_mediana=float(np.median(inv)), inversiones_por_min_media=float(inv.mean()),
        frac_parado_media=float(par.mean()), frac_parado_mediana=float(np.median(par)),
        frac_escudo_media=float(esc.mean()), holgura_min_mediana=float(np.median(hol)),
        truncados=int(sum(m['truncado'] for m in M)),
        lados_encuentros_frente=dict(lados),
        fantasmas_moviles_por_tick=float(np.mean([m['fantasmas_moviles_por_tick'] for m in M])),
        fantasmas_estaticos_por_tick=float(np.mean([m['fantasmas_estaticos_por_tick'] for m in M])),
        por_familia=dict(n=dict(fam), exito=exf, contactos=cf),
        episodios_con_robot_fuera_de_contrato=int(sum(bool(m.get('episodio_fuera_contrato', any(m['fuera_contrato']))) for m in M)),
        contactos_en_episodios_fuera_contrato=int(sum(1 for m in M if m['contacto'] and m.get('episodio_fuera_contrato',
                                                                                                any(m['fuera_contrato'])))),
        episodios_baja_vis=int(sum(1 for m in M if m.get('baja_vis'))),
        contactos_en_baja_vis=int(sum(1 for m in M if m.get('baja_vis') and m['contacto'])),
        exito_baja_vis=sub([m for m in M if m.get('baja_vis')]), exito_vis_normal=sub([m for m in M if not m.get('baja_vis')]),
        frac_agentes_llego_donde_creia=float(np.mean(llc)) if llc else None,
        tabla_familias=familias)


def b1(n=200, estratos=('nominal', 'medido', 'mezcla'), procesos=18):
    res = {}
    for e in estratos:
        t = time.time()
        with Pool(procesos) as p:
            M = p.map(_episodio, [(e, k) for k in range(n)], chunksize=1)
        res[e] = resumir(M)
        res[e]['segundos'] = time.time() - t
        res[e]['episodios_detalle'] = [dict(semilla=m['semilla'], familia=m['familia'], N=m['N'], v_max=m['v_max'], exito=m['exito'],
                                            contacto=m['contacto'], J_sigma=m['J_sigma'], T_llegada=m['T_llegada'],
                                            holgura_min=m['holgura_min']) for m in M]
        r = res[e]
        print('%-8s éxito %.3f  contactos %s (fuera de contrato %d)  J_σ %.1f  inv/min %.1f  parado %.2f  escudo %.2f  trunc %d'
              '  (%.0f s)' % (e, r['exito'], r['contactos_por_tipo'],
                              r['contactos_en_episodios_fuera_contrato'], r['J_sigma_media'], r['inversiones_por_min_mediana'],
                              r['frac_parado_media'], r['frac_escudo_media'], r['truncados'], r['segundos']), flush=True)
    res['semillas'] = '130 000 000 + k, k = 0..%d (las mismas en cada estrato)' % (n - 1)
    return res


if __name__ == '__main__':
    args = sys.argv[1:]
    opt = {}
    while '--estratos' in args or '--n' in args or '--salida' in args:
        for k in ('--estratos', '--n', '--salida'):
            if k in args:
                i = args.index(k)
                opt[k] = args[i + 1]
                del args[i:i + 2]
    que = args or ['rendimiento', 'b1']
    OUT.mkdir(parents=True, exist_ok=True)
    if 'rendimiento' in que:
        r = rendimiento()
        print('rendimiento: %.0f ticks de agente por segundo (un proceso, %d episodios)' % (r['ticks_agente_por_s'], r['episodios']))
        json.dump(r, open(OUT / 'rendimiento.json', 'w'), indent=1)
    if 'b1' in que:
        est = tuple(opt.get('--estratos', 'nominal,mezcla,medido,baja_vis,pose').split(','))
        r = b1(n=int(opt.get('--n', 200)), estratos=est)
        json.dump(r, open(opt.get('--salida', OUT / 'b1_desarrollo.json'), 'w'), indent=1, ensure_ascii=False, default=float)
