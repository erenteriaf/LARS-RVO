"""fase 2: red, puerta de prioridad, GAE con truncamiento, etapa B congelada, reanudación exacta, exportación y episodios pareados."""
import json

import numpy as np
import pytest
import torch

from v14r import entorno as EN
from v14r import evaluar as EV
from v14r import exportar as EX
from v14r import mappo as MP
from v14r import protocolo as PT
from v14r import red as RD

S = 130_950_000


def _obs(B=3, T=5, seed=0):
    g = torch.Generator().manual_seed(seed)
    o = torch.rand(B, T, RD.OBS, generator=g)
    o[..., 72 + 7] = 1.0
    o[..., 72 + 15] = 0.0
    return o


@pytest.mark.parametrize('d', [1, 2])
def test_formas_y_politica_inicial_cero(d):
    a = RD.Actor(d)
    o = _obs()
    hs, hp = a.h0(3)
    for etapa in ('A', 'B'):
        mu, ls, hs2, hp2, mu0, mus = a(o, torch.rand(3, 5), hs, hp, etapa)
        assert mu.shape == (3, 5, d) and ls.shape == (d,) and hs2.shape == (1, 3, 64)
        assert torch.all(mu == 0)                                     # cabezas en cero: la política inicial es N13
        assert torch.allclose(ls, torch.full((d,), RD.LOGSTD_0))
    assert RD.Critico()(o, torch.rand(3, 5, RD.PRIV)).shape == (3, 5)
    sin_sigma = o.clone()
    sin_sigma[..., 112] = 0.123
    torch.nn.init.normal_(a.sim.cabeza.weight)
    assert torch.equal(a.sim(o, hs)[0], a.sim(sin_sigma, hs)[0])     # la rama simétrica no recibe σ


def test_puerta_de_prioridad():
    a = RD.Actor(2)
    for p in a.parameters():
        torch.nn.init.normal_(p, std=0.3) if p.dim() > 1 else None
    torch.nn.init.normal_(a.prio.cabeza.weight)
    torch.nn.init.normal_(a.sim.cabeza.weight)
    o = _obs()
    hs, hp = a.h0(3)
    mu, _, _, _, mu0, mus = a(o, torch.full((3, 5), 0.5), hs, hp, 'B')
    assert torch.equal(mu, mu0) and mus.abs().max() > 0                # σ_ef = 0.5 -> μ = μ0 EXACTO
    muA = a(o, torch.full((3, 5), 0.5), hs, hp, 'A')[0]
    assert torch.equal(mu, muA)
    mu1 = a(o, torch.full((3, 5), 1.0), hs, hp, 'B')[0]
    assert torch.allclose(mu1, mu0 + mus)


def test_gae_con_truncamiento_a_mano():
    r = np.array([1.0, 0.0, 2.0])
    v = np.array([0.5, 1.0, 1.5])
    g, l = 0.9, 0.8
    # truncado: arranque con V' = 4
    d2 = 2.0 + g * 4.0 - 1.5
    d1 = 0.0 + g * 1.5 - 1.0
    d0 = 1.0 + g * 1.0 - 0.5
    a2 = d2
    a1 = d1 + g * l * a2
    a0 = d0 + g * l * a1
    adv, ret = MP.gae(r, v, 4.0, False, g, l)
    assert np.allclose(adv, [a0, a1, a2]) and np.allclose(ret, adv + v)
    # terminal: V' = 0 aunque se pase un valor
    adv_t, _ = MP.gae(r, v, 4.0, True, g, l)
    assert np.isclose(adv_t[2], 2.0 - 1.5)


def _cfg(tmp, etapa='A', desde='', it=2):
    return MP.CfgEntreno(modelo='mov', etapa=etapa, semilla=S, directorio=str(tmp), iteraciones=it, n_trab=2, pasos_iter=600,
                         dispositivo='cpu', cada_chk=1, desde_A=desde)


def _estado(E):
    return {k: v.clone() for k, v in list(E.actor.state_dict().items()) + [('c_' + k, v) for k, v in E.critico.state_dict().items()]}


def test_reanudacion_exacta(tmp_path):
    E = MP.Entrenador(_cfg(tmp_path / 'seguido', it=4))
    E.entrenar()
    ref = _estado(E)
    E1 = MP.Entrenador(_cfg(tmp_path / 'partido', it=4))
    E1.entrenar(hasta=2)
    E2 = MP.Entrenador(_cfg(tmp_path / 'partido', it=4))          # reanuda del punto de control
    assert E2.it == 2
    E2.entrenar()
    got = _estado(E2)
    assert all(torch.equal(ref[k], got[k]) for k in ref)
    regs = [json.loads(x) for x in open(tmp_path / 'partido' / 'registro.jsonl')]
    assert [r['it'] for r in regs] == [1, 2, 3, 4]


def test_etapa_B_congela_la_rama_simetrica(tmp_path):
    EA = MP.Entrenador(_cfg(tmp_path / 'A', it=2))
    EA.entrenar()
    hA = MP.hash_tensores(EA.actor.sim)
    EB = MP.Entrenador(_cfg(tmp_path / 'B', etapa='B', desde=str(tmp_path / 'A' / 'chk.pt'), it=2))
    assert torch.equal(EB.actor.log_std_B, EA.actor.log_std_A)
    EB.entrenar()
    assert MP.hash_tensores(EB.actor.sim) == hA
    assert any(not torch.equal(a, b) for a, b in zip(EB.actor.prio.parameters(), RD.Actor(2).prio.parameters()))
    # con σ = 0.5 la acción de V13 (etapa B) es idéntica a la de la etapa A
    o = _obs(4, 7, seed=3)
    hs, hp = EB.actor.h0(4)
    muB = EB.actor(o, torch.full((4, 7), 0.5), hs, hp, 'B')[0]
    muA = EA.actor(o, torch.full((4, 7), 0.5), hs, hp, 'A')[0]
    assert torch.equal(muA, muB)


def test_paridad_exportacion(tmp_path):
    a = RD.Actor(2)
    for p in a.parameters():
        if p.dim() > 1:
            torch.nn.init.normal_(p, std=0.3)
    ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla'), S + 7)
    obs, info = ep.reset()
    O, Sg = [], []
    for _ in range(40):
        O.append(obs[0])
        Sg.append(float(np.clip(np.random.default_rng(len(O)).random(), 0, 1)))
        obs, *_ = ep.step()
    ruta = tmp_path / 'p.npz'
    EX.exportar(a, ruta, 'mov')
    assert EX.paridad(a, ruta, np.array(O), np.array(Sg), 'B') < 1e-5
    assert EX.paridad(a, ruta, np.array(O), np.array(Sg), 'A') < 1e-5
    pol = EX.PoliticaNP(ruta)
    h = pol.h0()
    m0, _ = pol.paso(O[5], 0.5, h, 'B')
    mA, _ = pol.paso(O[5], 0.5, h, 'A')
    assert np.array_equal(m0, mA)


def test_episodios_pareados_entre_brazos():
    """con la política inicial (μ = 0) los tres brazos dan EXACTAMENTE el mismo episodio; con acciones distintas, la escena, las plantas
    y el primer barrido son los mismos."""
    for s in (S + 1, S + 2):
        ms = {b: EV._uno((None, 'mov', b, 'mezcla', s, 'simetrico')) for b in ('B1', 'B2', 'V13')}
        for k in ('J_sigma', 'T_llegada', 'holgura_min', 'contacto', 'inversiones_por_min'):
            assert ms['B1'][k] == ms['B2'][k] == ms['V13'][k]
    e1 = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='mov'), S + 3)
    e2 = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='mov'), S + 3)
    o1, _ = e1.reset()
    o2, _ = e2.reset()
    assert np.array_equal(o1, o2) and repr(e1.robots) == repr(e2.robots)
    for _ in range(30):
        e1.step(np.full((e1.N, 2), 0.8))
        e2.step(np.full((e2.N, 2), -0.8))
    # los procesos de sensor y fantasmas no dependen de las acciones: mismas pérdidas, mismo ruido, mismos fantasmas móviles
    assert e1.fm == e2.fm and e1.lidar[0].p_w.tolist() == e2.lidar[0].p_w.tolist()
    assert all(a.bit_generator.state == b.bit_generator.state for a, b in zip(e1.rng_det, e2.rng_det))
    assert all(a.bit_generator.state == b.bit_generator.state for a, b in zip(e1.rng_lidar, e2.rng_lidar))


def test_protocolo(tmp_path):
    ruta = tmp_path / 'protocol.json'
    doc = PT.congelar(dict(iter_A=10), ruta)
    assert set(doc['sha256']) == {p.name for p in PT.V13.glob('*.py')}
    PT.verificar(ruta)
    d = json.loads(ruta.read_text())
    d['sha256']['red.py'] = '0' * 64
    ruta.write_text(json.dumps(d))
    with pytest.raises(RuntimeError):
        PT.verificar(ruta)
    with pytest.raises(RuntimeError):
        PT.congelar({}, ruta)
    (tmp_path / 'x.py').write_text('')
    with pytest.raises(RuntimeError):
        PT.congelar({}, tmp_path / 'otro.json')


def test_fase2b_tmax_guiones_exploracion():
    """T_MAX según V_MAX (60 s con >= 0.20; 100 s con 0.13), compañeros de la etapa A sin «ciego», log_std inicial −1.5."""
    for est, s in (('baja_vis', S + 30), ('nominal', S + 31)):
        ep = EN.Episodio(EN.CfgEpisodio(estrato=est), s)
        ep.reset()
        assert ep.T_max == (100.0 if ep.v_max < 0.2 else 60.0)
    assert EN.Episodio(EN.CfgEpisodio(estrato='nominal', T_max=2.0), S).reset() and True
    vistos = set()
    for k in range(300):
        rng = np.random.default_rng([S, k, 99])
        vistos.add(MP.GUIONES[int(rng.choice(len(MP.GUIONES), p=MP.P_GUIONES))])
    assert vistos == {'asertivo', 'timido', 'quieto'} and 'ciego' in MP.GUIONES_EVAL
    a = RD.Actor(2)
    assert torch.allclose(a.log_std_A, torch.full((2,), -1.5)) and (RD.LOGSTD_MIN, RD.LOGSTD_MAX) == (-3.0, -0.3)
