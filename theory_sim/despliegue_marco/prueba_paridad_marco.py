#!/usr/bin/env python3
"""[paquete 2, §AAAAAA-129 compuerta G1] Paridad simulación ↔ núcleo a bordo para los 12 brazos (planificador × marco).

Igual que despliegue_v15/prueba_paridad_v15.py: cada robot del episodio (entorno v15 con la sustitución de sim_marco.sustituir) tiene un
ControladorMarco que recibe EXACTAMENTE lo que recibió la percepción del entorno en ese tick. Se compara el mando enviado tick a tick y,
en V15a, la observación. Criterio: 0.0 exacto. Además (G1-b): con (B1h|B1|V15a, M15) el episodio de sim_marco da las MISMAS métricas
que v15.evaluar._nominal / v15.mappo.episodio (sin sustitución alguna).
Uso (desde theory_sim): .venv-rl/bin/python -m despliegue_marco.prueba_paridad_marco [--n 3]
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from despliegue_marco import marco as MA  # noqa: E402  (fija el perfil v15 antes de importar v15)
from despliegue_marco import sim_marco as SM  # noqa: E402
from despliegue_v15 import nucleo_v15 as NU  # noqa: E402
from v15 import entorno as EN  # noqa: E402

SEM0 = 147_900_000          # banco de desarrollo 147 M (§129), subrango de pruebas


def un_episodio(semilla, brazo):
    planificador, marco = brazo.split('|')
    N = EN.Episodio(EN.CfgEpisodio(), semilla).reset()[0].shape[0]
    sig = [1.0, 0.0, 0.67, 0.33][:N]
    modo = 'alfa' if planificador == 'V15a' else 'nominal'
    variante = 'mano' if planificador == 'B1h' else 'aprendida'
    ep = EN.Episodio(EN.CfgEpisodio(modo=modo, variante=variante, sigmas=tuple(sig), guiones=tuple([None] * N)), semilla)
    obs, info = ep.reset()
    SM.sustituir(ep, planificador, marco)
    log = [[] for _ in range(N)]
    for i in range(N):
        orig = ep.percep[i].barrido

        def rec(t_s, rr, a0, da, op, src=None, i=i, orig=orig):
            log[i].append(dict(t_s=t_s, ranges=np.array(rr), a0=a0, da=da, poses=np.array(op), fuente=src))
            return orig(t_s, rr, a0, da, op, src)
        ep.percep[i].barrido = rec
    C = [MA.ControladorMarco(planificador, marco, sig[i], id_robot=i + 1, semilla=i + 1, fuera=ep._fuera_mapa, t_pose_max=1e9,
                             t_lidar_max=1e9, t_odom_max=1e9, vigilancias=False, T_BL=(0.0, 0.0, 0.0)) for i in range(N)]
    pol_env = [NU.Politica(MA.POLITICA_V15A, 'alfa') for _ in range(N)] if planificador == 'V15a' else None
    peor_u = peor_o = 0.0
    ticks = 0
    while True:
        u_nuc, o_nuc = [], []
        for i in range(N):
            ts, p = ep.planta.odom_pose(i)
            v, w = ep.planta.odom_twist(i)
            ve, we, inf = C[i].paso(ep.t, log[i], (ts, tuple(p), (v, w)), (ep.t, ep.bel[i], ep.loc[i].t_corr), ep.metas[i])
            log[i] = []
            u_nuc.append((ve, we))
            o_nuc.append(inf['obs'])
        acc = None
        if pol_env is not None:
            acc = np.zeros((N, 2))
            for i in range(N):
                if not ep.llego[i]:
                    acc[i] = np.clip(pol_env[i].paso(obs[i], float(np.float32(info['sigma_ef'][i]))), -1, 1)
                    if o_nuc[i] is not None:
                        peor_o = max(peor_o, float(np.max(np.abs(o_nuc[i] - obs[i]))))
        obs, r, te, tr, info = ep.step(acc)
        for i in range(N):
            peor_u = max(peor_u, abs(u_nuc[i][0] - ep.u_env[i, 0]), abs(u_nuc[i][1] - ep.u_env[i, 1]))
        ticks += 1
        if te or tr:
            break
    return dict(semilla=semilla, N=N, brazo=brazo, ticks=ticks, peor_mando=peor_u, peor_obs=peor_o,
                capas=[dict(c.capas.n) for c in C], llegaron=[bool(c.llego) for c in C], llegaron_env=[bool(x) for x in ep.llego])


def paridad_metricas(n=3):
    """G1-b: sim_marco sin sustitución = v15.evaluar / v15.mappo (mismas métricas)."""
    from v15 import evaluar as EV
    from v15 import mappo as MP
    peor = []
    for k in range(n):
        s = SEM0 + 500 + k
        for brazo, var in (('B1h|M15', 'mano'), ('B1|M15', 'aprendida')):
            a = SM.episodio_brazo(brazo, 'mezcla', s, 'heterogeneo')
            sig = EV.sigmas_de(s, len(a['sigmas']), 'heterogeneo')
            b = EV._nominal('mezcla', s, sig, var)
            peor.append((brazo, s, _igual(a, b)))
        a = SM.episodio_brazo('V15a|M15', 'mezcla', s, 'heterogeneo')
        cfg = MP.CfgEntreno(modelo='alfa', estrato='mezcla', p_guion=0.0, variante='aprendida')
        _, b = MP.episodio(SM._actor(), cfg, s, determinista=True, guiones=[None] * len(a['sigmas']), sigmas=a['sigmas'], etapa='B')
        peor.append(('V15a|M15', s, _igual(a, b)))
    return peor


def _igual(a, b):
    dif = []
    for k, v in b.items():
        if k not in a:
            continue
        va = a.get(k)
        vb = v.tolist() if isinstance(v, np.ndarray) else v
        if va != vb and not (isinstance(vb, float) and isinstance(va, float) and np.isnan(va) and np.isnan(vb)):
            if str(va) != str(vb):
                dif.append(k)
    return dif


def main(n=3):
    out = []
    for brazo in SM.BRAZOS:
        for k in range(n):
            r = un_episodio(SEM0 + 10 * k, brazo)
            out.append(r)
            print('%-12s semilla %d N=%d ticks %4d  peor |Δu| %.3g  peor |Δobs| %.3g  llegadas %s/%s' % (
                brazo, r['semilla'], r['N'], r['ticks'], r['peor_mando'], r['peor_obs'], r['llegaron'], r['llegaron_env']), flush=True)
    peor = max(max(r['peor_mando'], r['peor_obs']) for r in out)
    print('G1-a PARIDAD núcleo↔sim %s (peor %.3g)' % ('OK' if peor == 0.0 else 'FALLA', peor))
    pm = paridad_metricas(n)
    malos = [x for x in pm if x[2]]
    for x in pm:
        print('G1-b %-9s semilla %d  diferencias: %s' % (x[0], x[1], x[2] or 'ninguna'))
    print('G1-b MÉTRICAS sim_marco = v15 %s' % ('OK' if not malos else 'FALLA'))
    return peor == 0.0 and not malos


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=3)
    sys.exit(0 if main(ap.parse_args().n) else 1)
