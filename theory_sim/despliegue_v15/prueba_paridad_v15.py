"""[v15, S2R-3] Paridad simulación ↔ núcleo a bordo CON TODAS LAS CAPAS ACTIVAS (llegada propia por pose creída, C1–C3, C5,
desconocidos, parar en llegada), localización 'mapa', estrato 'mezcla', 2–4 robots + quietos, las dos variantes, modelos α y M.

Para cada robot del episodio, un ControladorV15 recibe EXACTAMENTE lo que recibió la percepción del entorno en ese tick (barridos con su
pose de odometría, odometría con su latencia, pose creída y su t_corr, función «fuera del mapa» de la escena) y su propia copia NumPy de
la política. Se compara, tick a tick, la observación (127) y el mando enviado. Criterio: 0.0 exacto (mismo código y mismas entradas).

Uso (desde theory_sim):  .venv-rl/bin/python despliegue_v15/prueba_paridad_v15.py [--n 6] [--politica-alfa RUTA] [--politica-mov RUTA]
Sin rutas usa políticas aleatorias (pesos perturbados) exportadas al scratchpad/tmp: la paridad no depende de que la política sea buena.
"""
import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from despliegue_v15 import nucleo_v15 as NU  # noqa: E402  (fija el perfil v15 antes de importar v15)
from v15 import entorno as EN  # noqa: E402
from v15 import exportar as EX  # noqa: E402


def politica_aleatoria(modelo, variante, d):
    import torch
    from v15 import red as RD
    torch.manual_seed(7)
    a = RD.Actor(2, variante)
    with torch.no_grad():
        for p in a.parameters():
            p.add_(0.3 * torch.randn_like(p))
    ruta = Path(d) / ('pol_%s_%s.npz' % (modelo, variante))
    EX.exportar(a, ruta, modelo)
    return str(ruta)


def un_episodio(semilla, modelo, ruta, sigmas_fn):
    N = EN.Episodio(EN.CfgEpisodio(), semilla).reset()[0].shape[0]
    pol = NU.Politica(ruta, modelo)
    sig = sigmas_fn(N)
    ep = EN.Episodio(EN.CfgEpisodio(modo=modelo, variante=pol.variante, sigmas=tuple(sig), guiones=tuple([None] * N)), semilla)
    obs, info = ep.reset()
    log = [[] for _ in range(N)]
    for i in range(N):
        orig = ep.percep[i].barrido

        def rec(t_s, rr, a0, da, op, src=None, i=i, orig=orig):
            log[i].append(dict(t_s=t_s, ranges=np.array(rr), a0=a0, da=da, poses=np.array(op), fuente=src))
            return orig(t_s, rr, a0, da, op, src)
        ep.percep[i].barrido = rec
    C = [NU.ControladorV15(modelo, sig[i], NU.Politica(ruta, modelo), fuera=ep._fuera_mapa, t_pose_max=1e9, t_lidar_max=1e9,
                         t_odom_max=1e9, vigilancias=False, T_BL=(0.0, 0.0, 0.0)) for i in range(N)]   # vigilancias fuera: el entorno no las tiene
    pol_env = [NU.Politica(ruta, modelo) for _ in range(N)]
    peor_u = peor_o = 0.0
    ticks = 0
    while True:
        # entradas del tick t para cada núcleo (las que el entorno usó en _percibir_todo de este instante)
        u_nuc, o_nuc = [], []
        for i in range(N):
            ts, p = ep.planta.odom_pose(i)
            v, w = ep.planta.odom_twist(i)
            ve, we, inf = C[i].paso(ep.t, log[i], (ts, tuple(p), (v, w)), (ep.t, ep.bel[i], ep.loc[i].t_corr), ep.metas[i])
            log[i] = []
            u_nuc.append((ve, we))
            o_nuc.append(inf['obs'])
        acc = np.zeros((N, 2))
        for i in range(N):
            if not ep.llego[i]:
                mu = pol_env[i].paso(obs[i], float(np.float32(info['sigma_ef'][i])))
                acc[i] = np.clip(mu, -1, 1)
                if o_nuc[i] is not None:
                    peor_o = max(peor_o, float(np.max(np.abs(o_nuc[i] - obs[i]))))
        obs, r, te, tr, info = ep.step(acc)
        for i in range(N):
            peor_u = max(peor_u, abs(u_nuc[i][0] - ep.u_env[i, 0]), abs(u_nuc[i][1] - ep.u_env[i, 1]))
        ticks += 1
        if te or tr:
            break
    return dict(semilla=semilla, N=N, modelo=modelo, variante=pol.variante, ticks=ticks, peor_mando=peor_u, peor_obs=peor_o,
                capas=[c.capas.n for c in C], llegaron=[bool(c.llego) for c in C], llegaron_env=[bool(x) for x in ep.llego])


def main(n=6, rutas=None, modelos=('alfa', 'mov')):
    rutas = rutas or {}
    out = []
    with tempfile.TemporaryDirectory() as d:
        for modelo in modelos:
            for variante in ('aprendida', 'mano'):
                ruta = rutas.get((modelo, variante)) or politica_aleatoria(modelo, variante, d)
                for k in range(n):
                    r = un_episodio(140_980_000 + 100 * k + (0 if modelo == 'alfa' else 50), modelo, ruta,
                                    lambda N: [1.0, 0.0, 1.0, 0.0][:N])
                    out.append(r)
                    print('%s %-9s semilla %d N=%d ticks %4d  peor |Δu| %.3g  peor |Δobs| %.3g  llegadas %s/%s' % (
                        modelo, variante, r['semilla'], r['N'], r['ticks'], r['peor_mando'], r['peor_obs'], r['llegaron'],
                        r['llegaron_env']), flush=True)
    peor = max(max(r['peor_mando'], r['peor_obs']) for r in out)
    print('PARIDAD %s (peor %.3g)' % ('OK' if peor == 0.0 else 'FALLA', peor))
    return peor


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=6)
    ap.add_argument('--seleccionadas', default='', help='modelos (alfa,mov) cuyas políticas SELECCIONADAS de rl/results/v15 se usan')
    a = ap.parse_args()
    rutas, modelos = {}, ('alfa', 'mov')
    if a.seleccionadas:
        modelos = tuple(a.seleccionadas.split(','))
        base = Path(__file__).resolve().parents[1] / 'rl' / 'results' / 'v15'
        rutas = {(m, v): str(base / m / ('politica_seleccionada_%s.npz' % v)) for m in modelos for v in ('aprendida', 'mano')}
    sys.exit(0 if main(a.n, rutas, modelos) == 0.0 else 1)
