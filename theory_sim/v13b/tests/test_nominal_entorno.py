"""N13, α(σ), σ_ef, entorno: llegada sola, frontal de 2 (sin contacto y por la derecha), acción cero ≡ nominal, determinismo,
observación, recompensa, truncamiento."""
import math
from multiprocessing import Pool

import numpy as np
import pytest

from v13b import entorno as EN
from v13b import mundo as MU
from v13b import nominal as NO
from v13b import params as PR

S0 = 130_000_000


def test_alpha_y_sigma_ef():
    assert PR.alpha_de_sigma(0.5) == 1.0 and PR.alpha_de_sigma(1.0) == 0.5 and PR.alpha_de_sigma(0.0) == 1.5
    for a in (0.0, 0.3, 0.5, 0.8, 1.0):
        for b in (0.0, 0.5, 1.0):
            assert PR.alpha_de_sigma(a) + PR.alpha_de_sigma(b) >= 1.0
    assert PR.sigma_ef(0.5, 7.0) == 0.5
    assert PR.sigma_ef(1.0, 0.0) == 1.0
    assert abs(PR.sigma_ef(1.0, PR.T_SIGMA) - (0.5 + 0.5 * math.exp(-1))) < 1e-12
    assert abs(PR.sigma_ef(0.0, 30.0) - 0.5) < 1e-4
    assert PR.peso(0.5) == 1.0 and PR.peso(1.0) == 2.0 and PR.peso(0.0) == 0.5


def test_sigma_ef_en_n13():
    n = NO.N13(0.3, sigma=1.0)
    per = dict(pistas=[dict(id=1, x=0.8, y=0.0, vx=0.0, vy=0.0, vxs=0.0, vys=0.0, movil=True)], sectores=np.full(36, 3.0))
    for k in range(30):
        n.preparar(k * 0.1, per, 2.0, 0.0, 0.0)            # parado, sin llegar, con una pista móvil a 0.8 m: bloqueado
    assert abs(n.t_b - 3.0) < 1e-9
    assert abs(n.sigma_ef() - PR.sigma_ef(1.0, 3.0)) < 1e-12
    n.preparar(3.1, per, 2.0, 0.0, 0.2)                    # reanuda la marcha
    assert n.t_b == 0.0 and n.sigma_ef() == 1.0


def _correr(cfg, semilla, acciones=None, max_ticks=10_000):
    ep = EN.Episodio(cfg, semilla)
    o, info = ep.reset()
    traza = [o.copy()]
    while True:
        a = None if acciones is None else acciones(ep)
        o, r, term, trunc, info = ep.step(a)
        traza.append((o.copy(), r.copy(), ep.planta.q.copy(), ep.u_env.copy()))
        if term or trunc or len(traza) > max_ticks:
            return ep, info, term, trunc, traza


def test_n13_solo_llega():
    for s in range(3):
        rng = np.random.default_rng(S0 + 900 + s)
        p0 = rng.uniform(-1.2, 1.2, 2)
        g = rng.uniform(-1.2, 1.2, 2)
        while np.hypot(*(g - p0)) < 1.5:
            g = rng.uniform(-1.2, 1.2, 2)
        esc = MU.Escena(MU._paredes((-2, 2, -2, 2)), [], np.array([[p0[0], p0[1], rng.uniform(-3, 3)]]), np.array([g]),
                        np.zeros((0, 3)), 'solo')
        ep, info, term, trunc, _ = _correr(EN.CfgEpisodio(estrato='nominal', escena=esc), S0 + 900 + s)
        m = info['metricas']
        assert term and m['exito'], m


def _lado_frontal(s):
    """(contacto, [lado de cada robot al cruzarse]) por verdad: 'D' si el otro quedó a mi izquierda (pasé por la derecha)."""
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', familia='frontal', N=2, p_quieto=0.0), S0 + s)
    ep.reset()
    prev, lados = {}, {}
    while True:
        o, r, term, trunc, info = ep.step()
        q = ep.planta.q
        for i, j in ((0, 1), (1, 0)):
            c, sn = math.cos(q[i, 2]), math.sin(q[i, 2])
            dx, dy = q[j, 0] - q[i, 0], q[j, 1] - q[i, 1]
            rx, ry = c * dx + sn * dy, -sn * dx + c * dy
            if (i, j) in prev and prev[(i, j)] > 0 >= rx and i not in lados:
                lados[i] = 'D' if ry > 0 else 'I'
            prev[(i, j)] = rx
        if term or trunc:
            return ep.contacto, [lados.get(0), lados.get(1)], info['metricas']['exito']


def test_frontal_de_2_sin_contacto_y_por_la_derecha():
    """ESPEC §8: N13 + E13, planta nominal, 20 semillas: sin contacto en ninguna y por la derecha (los dos) en >= 18."""
    with Pool(10) as p:
        R = p.map(_lado_frontal, range(20))
    contactos = [s for s, x in enumerate(R) if x[0] is not None]
    derecha = sum(1 for x in R if x[1] == ['D', 'D'])
    assert not contactos, 'contacto en las semillas %s' % contactos
    assert derecha >= 18, 'por la derecha en %d de 20: %s' % (derecha, [x[1] for x in R])


@pytest.mark.parametrize('estrato', ['nominal', 'mezcla'])
def test_accion_cero_igual_a_nominal(estrato):
    for s in (3, 7):
        base = _correr(EN.CfgEpisodio(estrato=estrato, modo='nominal'), S0 + s, max_ticks=250)[4]
        for modo, dim in (('alfa', 1), ('mov', 2)):
            tr = _correr(EN.CfgEpisodio(estrato=estrato, modo=modo), S0 + s, acciones=lambda ep: np.zeros((ep.N, dim)),
                         max_ticks=250)[4]
            assert len(tr) == len(base)
            assert np.array_equal(tr[0], base[0])
            for a, b in zip(tr[1:], base[1:]):
                for x, y in zip(a, b):
                    assert np.array_equal(x, y)


def test_accion_no_cero_cambia_algo():
    s = S0 + 3
    base = _correr(EN.CfgEpisodio(estrato='nominal', modo='nominal'), s, max_ticks=100)[4]
    tr = _correr(EN.CfgEpisodio(estrato='nominal', modo='mov'), s, acciones=lambda ep: np.full((ep.N, 2), -0.5), max_ticks=100)[4]
    assert not all(np.array_equal(a[2], b[2]) for a, b in zip(tr[1:], base[1:]))


def test_determinismo():
    a = _correr(EN.CfgEpisodio(estrato='mezcla'), S0 + 11, max_ticks=300)
    b = _correr(EN.CfgEpisodio(estrato='mezcla'), S0 + 11, max_ticks=300)
    assert len(a[4]) == len(b[4])
    for x, y in zip(a[4][1:], b[4][1:]):
        for u, v in zip(x, y):
            assert np.array_equal(u, v)
    assert a[1]['metricas'] == b[1]['metricas'] if 'metricas' in a[1] else True
    c = _correr(EN.CfgEpisodio(estrato='mezcla'), S0 + 12, max_ticks=300)
    assert not np.array_equal(c[4][0], a[4][0])


def test_semilla_fuera_de_rango():
    for s in (81_000_000, 140_000_000, 129_999_999, (85_000_000, 1)):
        with pytest.raises(ValueError):
            EN.Episodio(EN.CfgEpisodio(), s)


def test_observacion_forma_y_rango():
    for s in range(4):
        ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla'), S0 + 20 + s)
        o, _ = ep.reset()
        for k in range(120):
            assert o.shape == (ep.N, EN.OBS_DIM) and o.dtype == np.float32 and np.all(np.isfinite(o))
            assert np.all((o[:, :72] >= 0) & (o[:, :72] <= 1.0 + 1e-6))
            m = o[:, 72:96].reshape(ep.N, 3, 8)[:, :, 7]
            assert np.all((m == 0) | (m == 1))
            assert np.all(o[:, 96] >= 0) and np.all(o[:, 96] <= 1)
            assert np.allclose(o[:, 97] ** 2 + o[:, 98] ** 2, 1.0, atol=1e-5)
            assert np.all((o[:, 99] >= 0) & (o[:, 99] <= 1))
            assert np.all(np.abs(o[:, 100:108]) <= 1.6)
            assert np.allclose(o[:, 108:111].sum(1), 1.0)
            assert np.all(o[:, 111] >= 0)
            assert np.allclose(o[:, 112], ep.sig)
            pr = ep.privilegiado_todo()
            assert pr.shape == (ep.N, EN.PRIV_DIM) and np.all(np.isfinite(pr))
            o, r, term, trunc, info = ep.step()
            if term or trunc:
                break


def test_recompensa_suma_de_componentes():
    ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', sigmas=None), S0 + 31)
    ep.reset()
    for k in range(200):
        o, r, term, trunc, info = ep.step()
        tot = sum(info['r'].values())
        assert np.allclose(r, tot, atol=1e-12)
        if term or trunc:
            break


def test_truncamiento_no_es_terminal():
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', T_max=2.0), S0 + 40)
    ep.reset()
    while True:
        o, r, term, trunc, info = ep.step()
        if term or trunc:
            break
    assert trunc and not term and abs(ep.t - 2.0) < 1e-9
    assert 'metricas' in info


def test_contacto_es_terminal():
    """un robot 'ciego' (sin percepción ni escudo) contra un robot quieto en su camino: contacto terminal con −100."""
    esc = MU.Escena(MU._paredes((-2, 2, -2, 2)), [], np.array([[-1.0, 0.0, 0.0], [0.0, 0.0, 0.0]]), np.array([[1.2, 0.0], [0.0, 0.0]]),
                    np.zeros((0, 3)), 'prueba')
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', escena=esc, guiones=('ciego', 'quieto')), S0 + 41)
    ep.reset()
    while True:
        o, r, term, trunc, info = ep.step()
        if term or trunc:
            break
    assert term and not trunc and ep.contacto == 'robot'
    assert info['r']['contacto'][0] == -100.0
