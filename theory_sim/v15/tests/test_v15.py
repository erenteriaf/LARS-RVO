"""[v15] Pruebas mínimas antes de congelar (IMP «pruebas mínimas», S2R, REC, MET).

Uso (desde theory_sim):  PYTHONPATH=. .venv-rl/bin/python -m pytest -q v15/tests/test_v15.py
"""
import math
import tempfile
from pathlib import Path

import numpy as np
import pytest
import torch

from v15 import conflictos as CO
from v15 import entorno as EN
from v15 import exportar as EX
from v15 import huella as HU
from v15 import mappo as MP
from v15 import params as PR
from v15 import perfil as PF
from v15 import protocolo as PT
from v15 import red as RD

SEM = [140_950_000 + k for k in range(6)]


def correr(cfg, semilla, acc_fn=None, max_ticks=None):
    ep = EN.Episodio(cfg, semilla)
    obs, info = ep.reset()
    k = 0
    while True:
        a = None if acc_fn is None else acc_fn(ep, k)
        obs, r, te, tr, info = ep.step(a)
        k += 1
        if te or tr or (max_ticks and k >= max_ticks):
            return ep, info


def huella_ep(ep):
    return (tuple(np.round(ep.planta.q.ravel(), 12)), tuple(np.round(ep.u_env.ravel(), 12)), ep.t)


# ---------------------------------------------------------------- perfil, rutas, bancos
def test_perfil_y_rutas():
    assert PF.PERFIL == 'v15' and PF.RESUMEN['V15_R_ROBOT'] == '0.18' and PF.RESUMEN['V13B_T_INV'] == '0'
    assert abs(PR.R_ROBOT - 0.18) < 1e-12
    assert 'v15' in str(PT.RESULTADOS) and 'v14' not in str(PT.RESULTADOS)
    for f in Path(PT.V13).glob('*.py'):
        txt = f.read_text()
        assert 'from v14' not in txt.replace('from v14s import exportar as EX14', ''), f
    assert not EN.semilla_valida(139_000_000) and EN.semilla_valida(140_000_000)


# ---------------------------------------------------------------- a = 0 ⇒ nominal (bit-exacto)
@pytest.mark.parametrize('modo', ['alfa', 'mov'])
@pytest.mark.parametrize('variante', ['mano', 'aprendida'])
def test_accion_cero_es_nominal(modo, variante):
    for s in SEM[:3]:
        sig = None
        ep0, i0 = correr(EN.CfgEpisodio(modo='nominal', variante=variante), s)
        N = ep0.N
        sig = tuple([1.0, 0.0, 0.5, 0.25][:N])
        ep0, i0 = correr(EN.CfgEpisodio(modo='nominal', variante=variante, sigmas=sig), s)
        ep1, i1 = correr(EN.CfgEpisodio(modo=modo, variante=variante, sigmas=sig), s, lambda ep, k: np.zeros((ep.N, 2)))
        assert huella_ep(ep0) == huella_ep(ep1)
        assert i0['metricas']['T_llegada'] == i1['metricas']['T_llegada']


# ---------------------------------------------------------------- etapa A común
def test_etapa_A_igual_entre_variantes():
    a = RD.Actor(2, 'aprendida')
    with torch.no_grad():
        for p in a.sim.parameters():
            p.add_(0.05 * torch.randn_like(p))
    for s in SEM[:2]:
        out = []
        for v in ('aprendida', 'mano'):
            cfg = MP.CfgEntreno(modelo='alfa', etapa='A', variante=v, p_guion=0.3)
            tr, m = MP.episodio(a, cfg, (140_950_000, 0, 0, s - SEM[0]))
            out.append((m['T_llegada'], [t['r'].sum() for t in tr]))
        assert out[0] == out[1]


# ---------------------------------------------------------------- compuerta: σ_ef = 0.5 ⇒ μ = μ0 (torch y NumPy)
def test_compuerta_y_paridad():
    a = RD.Actor(2, 'aprendida')
    with torch.no_grad():
        for p in a.parameters():
            p.add_(0.05 * torch.randn_like(p))
    obs = torch.randn(3, 7, RD.OBS)
    hs, hp = a.h0(3)
    mu, _, _, _, mu0, _ = a(obs, torch.full((3, 7), 0.5), hs, hp, 'B')
    assert torch.equal(mu, mu0)
    with tempfile.TemporaryDirectory() as d:
        for v in ('aprendida', 'mano'):
            b = RD.Actor(2, v)
            with torch.no_grad():
                for p in b.parameters():
                    p.add_(0.05 * torch.randn_like(p))
            ruta = Path(d) / ('p_%s.npz' % v)
            EX.exportar(b, ruta, 'alfa')
            o = np.random.default_rng(0).normal(size=(40, RD.OBS)).astype(np.float32)
            assert EX.paridad(b, ruta, o, np.linspace(0, 1, 40)) < 1e-5
            assert EX.PoliticaNP(ruta).variante == v


# ---------------------------------------------------------------- episodios pareados
def test_generadores_no_dependen_de_las_acciones():
    s = SEM[3]
    rng = np.random.default_rng(1)
    estados = []
    for fn in (lambda ep, k: np.zeros((ep.N, 2)), lambda ep, k: rng.uniform(-1, 1, size=(ep.N, 2))):
        ep, _ = correr(EN.CfgEpisodio(modo='mov', sigmas=None), s, fn, max_ticks=60)
        estados.append([ep.rng.bit_generator.state, ep.rng_fm.bit_generator.state] +
                       [g.bit_generator.state for g in ep.rng_lidar + ep.rng_det] + [L.rng.bit_generator.state for L in ep.loc])
    assert estados[0] == estados[1]


# ---------------------------------------------------------------- huella
def test_huella():
    assert HU.distancia(0, 0, 0, 0.40, 0, math.pi) > 0                    # frente a frente a 0.40 m: sin contacto
    assert HU.distancia(0, 0, 0, 0.12, 0, math.pi) <= 0                   # a 0.12 m: contacto
    assert HU.distancia(0, 0, math.pi, 0.45, 0, 0) <= 0                   # trasera contra trasera a 0.45 m: contacto
    assert HU.distancia(0, 0, 0, 0.385, 0, 0) > 0                         # 0.385 (escudo) frente contra trasera: libre


# ---------------------------------------------------------------- conflictos / derecho de paso
def test_conflicto_frontal_guionado():
    # dos robots de frente; el de σ = 1 avanza y el de σ = 0 se detiene: Ψ = 0 y prevalece el de σ alta
    C = CO.Conflictos([1.0, 0.0], [(1.5, 0.0), (-1.5, 0.0)], [True, True], lam=3.0)
    pa, pb = [-1.5, 0.0], [0.6, 0.0]
    tot = [0.0, 0.0]
    for k in range(200):
        pa[0] += 0.02
        pb[1] = min(0.5, pb[1] + 0.01)                                    # el de σ baja se aparta
        d, _ = C.paso(0.1 * k, [tuple(pa), tuple(pb)], [False, False])
        tot = [tot[0] + d[0], tot[1] + d[1]]
    C.cerrar_todo(20.0)
    assert len(C.registro) == 1 and C.registro[0]['prevalece'] == 0
    assert abs(tot[0]) < 1e-12
    # al revés (cede el de σ alta): Ψ < 0 pagado a los dos por igual, y nunca positivo neto
    C = CO.Conflictos([1.0, 0.0], [(1.5, 0.0), (-1.5, 0.0)], [True, True], lam=3.0)
    pa, pb = [-0.6, 0.0], [1.5, 0.0]
    tot = [0.0, 0.0]
    for k in range(200):
        pb[0] -= 0.02
        pa[1] = min(0.5, pa[1] + 0.01)
        d, _ = C.paso(0.1 * k, [tuple(pa), tuple(pb)], [False, False])
        tot = [tot[0] + d[0], tot[1] + d[1]]
    C.cerrar_todo(20.0)
    assert C.registro[0]['prevalece'] == 1 and tot[0] < 0 and abs(tot[0] - tot[1]) < 1e-12
    # σ iguales: sin pago; un solo conflicto por par
    C = CO.Conflictos([0.5, 0.5], [(1.5, 0.0), (-1.5, 0.0)], [True, True], lam=3.0)
    pa, pb = [-1.0, 0.0], [1.0, 0.0]
    for k in range(400):
        pa[0] = -1.0 + 0.6 * math.sin(0.05 * k)
        pb[0] = -pa[0]
        d, _ = C.paso(0.1 * k, [tuple(pa), tuple(pb)], [False, False])
        assert d == [0.0, 0.0]
    C.cerrar_todo(40.0)
    assert len(C.registro) == 1


def test_derecho_de_paso_solo_aprendida():
    for v, cero in (('mano', True), ('aprendida', False)):
        tot, pos = 0.0, 0.0
        for s in SEM[:6]:
            N = EN.Episodio(EN.CfgEpisodio(), s).reset()[0].shape[0]
            ep = EN.Episodio(EN.CfgEpisodio(modo='nominal', variante=v, sigmas=tuple([1.0, 0.0, 1.0, 0.0][:N])), s)
            ep.reset()
            acum = np.zeros(N)
            while True:
                _, _, te, tr, info = ep.step(None)
                acum += info['r']['derecho_paso']
                tot += float(np.abs(info['r']['derecho_paso']).sum())
                if te or tr:
                    break
            pos = max(pos, float(acum.max()))
        assert (tot == 0.0) == cero
        assert pos <= 1e-9                       # nunca premio neto por episodio


# ---------------------------------------------------------------- factor de ceder
def test_factor_de_ceder():
    s = SEM[4]
    vals = []

    def fn(ep, k):
        vals.append(ep.s_ag.copy())
        a = np.zeros((ep.N, 2))
        a[:, 1] = 1.0 if k < 20 else -1.0
        return a
    ep, _ = correr(EN.CfgEpisodio(modo='alfa', variante='aprendida'), s, fn, max_ticks=60)
    V = np.array(vals)
    assert np.all(np.abs(np.diff(V, axis=0)) <= 0.1 + 1e-12)
    assert V.min() >= 0.3 - 1e-12 and V.max() <= 1.0 / 0.85 + 1e-9
    assert np.allclose(V[-1], 0.3)


# ---------------------------------------------------------------- reanudación exacta
def test_reanudacion_exacta():
    with tempfile.TemporaryDirectory() as d:
        def cfg(dd):
            return MP.CfgEntreno(modelo='alfa', etapa='A', semilla=140_970_000, directorio=dd, iteraciones=2, n_trab=1, pasos_iter=300,
                                 cada_chk=1, minilotes=2, epocas=1, dispositivo='cpu')
        E = MP.Entrenador(cfg(d + '/a'))
        E.entrenar()
        E1 = MP.Entrenador(cfg(d + '/b'))
        E1.entrenar(hasta=1)
        E2 = MP.Entrenador(cfg(d + '/b'))
        E2.entrenar()
        for (k, x), (_, y) in zip(E.actor.state_dict().items(), E2.actor.state_dict().items()):
            assert torch.equal(x, y), k
