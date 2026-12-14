"""V14: prueba de PARIDAD de nucleo_v14.ControladorV14 con la simulación (v13b.entorno, perfil v14).

Corre episodios de v13b.entorno (estrato 'nominal', semillas 130 900 600–603) en modo 'nominal' y en modo 'alfa' con la política
seleccionada (rl/results/v14/alfa/politica_seleccionada.npz, inferencia NumPy) y, en paralelo, alimenta un ControladorV14 por robot con
los MISMOS barridos (interceptando Percepcion.barrido del entorno), la odometría de la planta (última muestra + twist), la pose creída del
entorno (Loc: perfil 'externa', con su t_corr) y la meta. Compara tick a tick el mando enviado por el entorno (u_env) con el del
controlador, y la observación del entorno con la del controlador. Tolerancia 1e-9.

Accesos a internos del entorno (sólo en esta prueba, sin tocar v13b): percep[i].barrido (envoltorio que registra y delega), planta.odom_pose
/ odom_twist, loc[i].t_corr, bel, th_odo inicial, llego.

Paquete: V14_PAQUETE=v13b (por defecto) o v14r, o `--paquete v14r` como PRIMER argumento (lo fija antes de importar el núcleo). El
controlador se construye con las mejoras C1–C3 DESACTIVADAS (valores por omisión del constructor): la paridad es con la simulación sin
ellas. Con v14r el resultado va a resultados/paridad_v14r.json; con v13b a resultados/paridad.json SÓLO si pasa (si no, a
resultados/paridad_fallida_<paquete>.json).

Uso (desde theory_sim):
  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 .venv-rl/bin/python -m despliegue_v14.prueba_paridad [semillas...]
"""
import json
import math
import os
import sys
import time
from pathlib import Path

if sys.argv[1:3] == ['--paquete', 'v14r'] or sys.argv[1:3] == ['--paquete', 'v13b']:
    os.environ['V14_PAQUETE'] = sys.argv[2]
    del sys.argv[1:3]

from despliegue_v14 import nucleo_v14 as NV  # noqa: E402  (fija el perfil v14 ANTES de importar v13b)

import numpy as np  # noqa: E402

EN = NV.EN      # entorno del paquete elegido con V14_PAQUETE (v13b por defecto | v14r)
EX = NV.EX

AQUI = Path(__file__).resolve().parent
POLITICAS = {m: NV.RAIZ / 'rl' / 'results' / 'v14' / m / 'politica_seleccionada.npz' for m in ('alfa', 'mov')}
SEMILLAS = (130_900_600, 130_900_601, 130_900_602, 130_900_603)
TOL = 1e-9


def episodio(semilla, modo, sigmas=None):
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', modo=modo, sigmas=sigmas), semilla)
    registro = {}

    def envolver(i, P):
        orig = P.barrido

        def barrido(t_s, ranges, a0, da, poses_rayos, fuente=None):
            registro[i].append(dict(t_s=t_s, ranges=np.array(ranges, copy=True), a0=a0, da=da,
                                    poses=np.array(poses_rayos, copy=True), fuente=None if fuente is None else np.array(fuente)))
            return orig(t_s, ranges, a0, da, poses_rayos, fuente)
        P.barrido = barrido

    # reset ANTES de envolver crea las percepciones; para capturar los barridos del reset (no hay en t = 0) se envuelve después
    obs_env, info = ep.reset()
    N = ep.N
    for i in range(N):
        registro[i] = []
        envolver(i, ep.percep[i])
    pol_env = [EX.PoliticaNP(str(POLITICAS[modo])) for _ in range(N)] if modo != 'nominal' else None
    h_env = [p.h0() for p in pol_env] if pol_env else None
    ctl = []
    for i in range(N):
        c = NV.ControladorV14(modo, ep.v_max, float(ep.sig_c[i]), str(POLITICAS[modo]) if modo != 'nominal' else None, T_BL=(0.0, 0.0, 0.0),
                              t_ot_max=math.inf, t_lidar_max=math.inf, t_odom_max=math.inf, extrapolar_pose=False,
                              llegada_propia=False)
        c.th_odo = float(ep.th_odo[i])            # el entorno arranca Δθ con el rumbo inicial (la odometría arranca en la verdad)
        c.t_ult_barrido = -1.0
        ctl.append(c)
    peor_u, peor_obs, n_ticks, n_cmp = 0.0, 0.0, 0, 0
    t_tick = []
    alfas = []
    cob = dict(escudo=0, pistas_moviles=0, pistas=0, a_no_nulo=0)
    while True:
        t = ep.t
        u_ctl = np.zeros((N, 2))
        for i in range(N):
            ts, p = ep.planta.odom_pose(i)
            tw = ep.planta.odom_twist(i)
            bar = registro[i]
            registro[i] = []
            t0 = time.perf_counter()
            v, w, inf = ctl[i].paso(t, bar, (ts, tuple(p), tw), (ep.loc[i].t_corr, ep.bel[i]), tuple(ep.metas[i]),
                                    llegada_externa=bool(ep.llego[i]))
            t_tick.append(time.perf_counter() - t0)
            u_ctl[i] = (v, w)
            if inf['obs'] is not None and not ep.llego[i]:
                peor_obs = max(peor_obs, float(np.max(np.abs(inf['obs'] - obs_env[i]))))
            if not ep.llego[i]:
                alfas.append(inf['alfa'])
                cob['escudo'] += bool(inf['escudo'] and inf['escudo']['intervino'])
                cob['pistas'] += bool(inf['per']['pistas'])
                cob['pistas_moviles'] += any(p['movil'] for p in inf['per']['pistas'])
                cob['a_no_nulo'] += bool(inf['a'] is not None and float(np.asarray(inf['a']).reshape(-1)[0]) != 0.0)
        acc = None
        if modo != 'nominal':
            sig = info['sigma_ef'].astype(np.float32)
            acc = np.zeros((N, 2 if modo == 'mov' else 1))
            for i in range(N):
                mu, h_env[i] = pol_env[i].paso(obs_env[i], float(sig[i]), h_env[i], 'B')
                acc[i] = np.clip(mu, -1.0, 1.0)
        obs_env, r, term, trunc, info = ep.step(acc)
        d = float(np.max(np.abs(ep.u_env - u_ctl)))
        peor_u = max(peor_u, d)
        n_ticks += 1
        n_cmp += N
        if d > TOL:
            print('  DIFERENCIA en t=%.1f: entorno %s controlador %s' % (t, ep.u_env.tolist(), u_ctl.tolist()), flush=True)
        if term or trunc:
            break
    m = info['metricas']
    return dict(semilla=semilla, modo=modo, N=N, v_max=ep.v_max, ticks=n_ticks, comparaciones=n_cmp, max_dif_mando=peor_u,
                max_dif_obs=peor_obs, cobertura=cob, exito=m['exito'], contacto=m['contacto'], t_fin=m['t_fin'],
                alfa_media=float(np.mean(alfas)) if alfas else None, alfa_std=float(np.std(alfas)) if alfas else None,
                t_paso_ms=dict(p50=1e3 * float(np.median(t_tick)), p95=1e3 * float(np.percentile(t_tick, 95)),
                               max=1e3 * float(np.max(t_tick))))


def main(argv):
    sem = [int(x) for x in argv] or list(SEMILLAS)
    res = []
    for s in sem:
        for modo, sig in (('nominal', None), ('alfa', None), ('alfa', 'distintas'), ('mov', None), ('mov', 'distintas')):
            if sig == 'distintas':
                n = EN.Episodio(EN.CfgEpisodio(estrato='nominal'), s).reset()[0].shape[0]
                sig = tuple([0.2, 0.8, 0.5, 0.5][:n])
            r = episodio(s, modo, sig)
            r['sigmas'] = sig
            res.append(r)
            print(json.dumps(r), flush=True)
    ok = all(r['max_dif_mando'] <= TOL and r['max_dif_obs'] <= 1e-6 for r in res)
    tot = dict(episodios=len(res), ticks=sum(r['ticks'] for r in res), comparaciones=sum(r['comparaciones'] for r in res),
               max_dif_mando=max(r['max_dif_mando'] for r in res), max_dif_obs=max(r['max_dif_obs'] for r in res), paridad=ok)
    print('TOTAL', json.dumps(tot))
    out = AQUI / 'resultados'
    out.mkdir(exist_ok=True)
    nombre = ('paridad.json' if NV.PAQUETE == 'v13b' else 'paridad_%s.json' % NV.PAQUETE) if ok else 'paridad_fallida_%s.json' % NV.PAQUETE
    json.dump(dict(total=tot, episodios=res, huella=NV.huella_paquete(), paquete=NV.PAQUETE, mejoras='desactivadas'), open(out / nombre, 'w'), indent=1)
    print('guardado', out / nombre)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
