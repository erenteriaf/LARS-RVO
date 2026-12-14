"""[v15, REC-2] Prueba de ORÁCULO de la recompensa y CALIBRACIÓN de λ_c (antes del prerregistro). Políticas de guion, episodios
pareados (banco 140 1xx xxx), σ 'extremos' y 'heterogeneo', modelo α, variante aprendida:
  P0  nominal simétrico (a ≡ 0).
  P1  ceder frenando sólo en conflicto: a_s = −1 (s -> 0.3) mientras el agente tiene una ventana ABIERTA (verdad) con uno de σ mayor.
  P2  lento global: a_s = −0.571 (s -> 0.6) siempre que σ_i < 0.5 (regla rígida: NO debe ser lo mejor).
  P3  ceder coordinado por α en la ventana: el de σ menor α -> 1 (toda la evasión), el de σ mayor α -> 0.
  P4  P3 + el de σ menor frena a s -> 0.7.
Primera corrida (λ_c = 3, 2026-11-20): FALLA: P1 − P0 = −9.2 [−12.2, −6.4]; ceder cuesta tiempo a los DOS robots (el de σ alta también
llega más tarde): en la pila desplegada la prioridad no ahorra tiempo total, sólo lo reparte con pérdida. Por eso el término de derecho de
paso debe pagar por el ORDEN en sí: Ψ es lineal en λ_c con políticas fijas, así que con una corrida se obtiene R(λ) = R_sinΨ + (λ/3)·Ψ₃.
Regla (prerregistrada): λ_c = el menor de REJILLA tal que la mejor cesión (P1, P3 o P4) supera a P0 con IC 95 % > 0 Y supera a P2.
Uso: PYTHONPATH=. .venv-rl/bin/python -m v15.oraculo [--n 300] [--procesos 16]
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from v15 import entorno as EN
from v15 import evaluar as EV
from v15 import mappo as MP
from v15 import perfil as PF
from v15.protocolo import RESULTADOS

BASE = 140_100_000
REJILLA = (3.0, 6.0, 10.0, 15.0, 20.0, 30.0, 45.0)
POLITICAS = ('P0', 'P1', 'P2', 'P3', 'P4')


def _uno(args):
    pol, semilla, tipo = args
    N = EN.Episodio(EN.CfgEpisodio(), semilla).reset()[0].shape[0]
    sig = EV.sigmas_de(semilla, N, tipo)
    ep = EN.Episodio(EN.CfgEpisodio(modo='alfa', variante='aprendida', sigmas=tuple(sig), guiones=tuple([None] * N), lam_c=3.0), semilla)
    ep.reset()
    R = Psi = 0.0
    while True:
        a = np.zeros((N, 2))
        for i in range(N):
            if pol == 'P2':
                if ep.sig[i] < 0.5:
                    a[i, 1] = -0.571
                continue
            for (p, q) in ep.conf.abiertas:
                if i in (p, q):
                    o = q if p == i else p
                    if ep.sig[o] > ep.sig[i]:
                        if pol == 'P1':
                            a[i, 1] = -1.0
                        elif pol in ('P3', 'P4'):
                            a[i, 0], a[o, 0] = 1.0, -1.0
                            if pol == 'P4':
                                a[i, 1] = -0.43
        _, r, te, tr, info = ep.step(a)
        R += float(np.sum(r))
        Psi += float(np.sum(info['r']['derecho_paso']))
        if te or tr:
            m = info['metricas']
            return dict(semilla=semilla, tipo=tipo, R=R / N, Psi=Psi / N, p_ok=m['p_ok'], J=m['J_sigma'], J10=m['J_sigma10'], T=m['T_medio'],
                        contacto=m['contacto'])


def main(n=300, procesos=16):
    jobs = [(p, BASE + k, t) for p in POLITICAS for t in ('extremos', 'heterogeneo') for k in range(n // 2)]
    with ProcessPoolExecutor(procesos, initializer=MP._ini_trabajador, initargs=(PF.RESUMEN,), mp_context=MP.mp.get_context('spawn')) as ex:
        res = list(ex.map(_uno, jobs, chunksize=4))
    D = {p: [r for j, r in zip(jobs, res) if j[0] == p] for p in POLITICAS}
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(D['P0']), size=(4000, len(D['P0'])))

    def R(p, lam):
        return np.array([r['R'] - r['Psi'] + lam / 3.0 * r['Psi'] for r in D[p]])

    def dif(a, b, lam):
        x = R(a, lam) - R(b, lam)
        bs = x[idx].mean(1)
        return dict(media=float(x.mean()), ic95=[float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))])
    out = dict(n=len(D['P0']), por_politica={p: dict(R_lambda3=float(np.mean([r['R'] for r in D[p]])), Psi_lambda3=float(np.mean([r['Psi'] for r in D[p]])),
                                                     p_ok=sum(r['p_ok'][0] for r in D[p]) / max(1, sum(r['p_ok'][1] for r in D[p])),
                                                     J_sigma=float(np.mean([r['J'] for r in D[p]])), T_medio=float(np.mean([r['T'] for r in D[p]])),
                                                     contactos=sum(1 for r in D[p] if r['contacto'])) for p in D}, rejilla={})
    lam_c = None
    for lam in REJILLA:
        f = {p: dict(menos_P0=dif(p, 'P0', lam), menos_P2=dif(p, 'P2', lam)) for p in ('P1', 'P3', 'P4')}
        ok = [p for p in f if f[p]['menos_P0']['ic95'][0] > 0 and f[p]['menos_P2']['media'] > 0]
        out['rejilla'][str(lam)] = dict(cesiones=f, pasan=ok)
        if ok and lam_c is None:
            lam_c = lam
    out['lambda_c'] = lam_c
    out['pasa_con_lambda3'] = bool(out['rejilla']['3.0']['pasan'])
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    (RESULTADOS / 'oraculo.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(dict(por_politica=out['por_politica'], lambda_c=lam_c,
                          resumen={l: {p: round(v['cesiones'][p]['menos_P0']['media'], 2) for p in v['cesiones']} for l, v in out['rejilla'].items()}),
                     indent=1))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=300)
    ap.add_argument('--procesos', type=int, default=16)
    a = ap.parse_args()
    main(a.n, a.procesos)
