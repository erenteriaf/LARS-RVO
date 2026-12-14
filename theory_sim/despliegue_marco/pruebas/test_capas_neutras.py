"""[§AAAAAA-129, compuertas G2 (escudo neutro EN) y G3 (C5 neutra)]. Uso: .venv-rl/bin/python -m pytest -q despliegue_marco/pruebas"""
import inspect
import math

import numpy as np
import pytest

from despliegue_marco import capas_neutras as CN
from despliegue_marco import marco as MA  # noqa: F401  (fija el perfil v15)
from v15 import capas as CA
from v15 import escudo as ES
from v15 import params as PR

VM, WM = 0.20, PR.W_MAX
MG = dict(CN.MARGENES_N, eps_quieta=0.05)      # ε de prueba (la calibrada se fija aparte)


def en(E, P, vm, u, mg=MG):
    return CN.escudo_neutro(E, P, [], vm, u, VM, mg)


def pista(x, y, vx=0.0, vy=0.0, movil=False, i=1):
    return dict(id=i, x=x, y=y, vx=vx, vy=vy, movil=movil, dt_ext=0.05 if movil else 0.0, edad=1.0, frac=1.0, conf=True, t_med=0.0)


def per_vacia(sect=3.0):
    return dict(estructura=np.zeros((0, 2)), pistas=[], tentativas=[], sectores=np.full(36, sect), sectores_prev=np.full(36, sect))


def escena(rng):
    E = rng.uniform(-1.2, 1.2, (rng.integers(0, 25), 2))
    E = E[np.hypot(E[:, 0], E[:, 1]) > 0.30]
    P = []
    for k in range(int(rng.integers(0, 4))):
        r, a = rng.uniform(0.5, 1.5), rng.uniform(-math.pi, math.pi)
        mov = bool(rng.random() < 0.5)
        P.append(pista(r * math.cos(a), r * math.sin(a), *(rng.uniform(-0.2, 0.2, 2) if mov else (0.0, 0.0)), movil=mov, i=k + 1))
    return E, P


def espejo(E, P):
    E2 = E * np.array([1.0, -1.0]) if len(E) else E
    P2 = [dict(p, y=-p['y'], vy=-p['vy']) for p in P]
    return E2, P2


# ---------------------------------------------------------------- G2
def test_g2a_admisible_sin_cambios():
    for u in [(0.2, 0.0), (0.15, 0.6), (0.0, -1.2), (0.05, 0.3)]:
        v, w, i = en(np.zeros((0, 2)), [], 0.1, u)
        assert (v, w) == u and not i['intervino']


def test_g2b_simetria_especular():
    rng = np.random.default_rng(129)
    n_int = 0
    for _ in range(300):
        E, P = escena(rng)
        u = (float(rng.choice([0.2, 0.15, 0.1, 0.05])), float(rng.uniform(-1.0, 1.0)))
        vm = float(rng.uniform(0.0, 0.2))
        a = en(E, P, vm, u)
        E2, P2 = espejo(E, P)
        b = en(E2, P2, vm, (u[0], -u[1]))
        n_int += a[2]['intervino']
        assert a[0] == pytest.approx(b[0], abs=1e-12) and a[1] == pytest.approx(-b[1], abs=1e-12), (u, a, b)
    assert n_int > 20          # la prueba ejercita intervenciones, no sólo el caso admisible


def test_g2c_firma_sin_sigma_ni_planificador():
    ps = set(inspect.signature(CN.escudo_neutro).parameters)
    assert ps == {'estructura', 'pistas', 'tentativas', 'v_med', 'u_prop', 'v_max', 'margenes'}
    assert list(inspect.signature(CN.CapasNeutras.salida).parameters) == list(inspect.signature(CA.Capas.salida).parameters)
    # EN y la C5 neutra no leen nada del planificador (la envoltura N13 es una bandera fija de construcción, declarada)
    for f in (CN.escudo_neutro, CN._obstaculos_m, CN.direccion_libre, CN.CapasNeutras._atascado, CN.CapasNeutras._mando_maniobra,
              CN.CapasNeutras._registrar):
        src = inspect.getsource(f)
        for prohibido in ('sigma', 'alpha', 'lado_cercano', 'n13', '.pol', 't_b'):
            assert prohibido not in src, (f.__name__, prohibido)


def test_g2d_salida_admisible_o_parada():
    rng = np.random.default_rng(7)
    for _ in range(300):
        E, P = escena(rng)
        u = (0.2, float(rng.uniform(-1.2, 1.2)))
        v, w, i = en(E, P, 0.2, u)
        if i['admisible']:
            v2, w2, i2 = en(E, P, 0.2, (v, w))
            assert (v2, w2) == (v, w) and not i2['intervino']
        else:
            assert (v, w) == (0.0, 0.0)


def test_g2e_solo_frena():
    """EN sólo reduce v (con el mismo ω) o para: nunca genera un giro ni una v que el planificador no propuso (N2/N4)."""
    rng = np.random.default_rng(11)
    for _ in range(300):
        E, P = escena(rng)
        u = (float(rng.choice([0.2, 0.1])), float(rng.uniform(-1.2, 1.2)))
        v, w, i = en(E, P, 0.15, u)
        assert 0.0 <= v <= u[0] and (w == u[1] or (v, w) == (0.0, 0.0))


def test_g2g_con_margenes_e13_es_e13():
    """implementación: EN con los márgenes de E13 da EXACTAMENTE lo mismo que v15.escudo.escudo (auditoría H6)."""
    rng = np.random.default_rng(3)
    for _ in range(400):
        E, P = escena(rng)
        T = [pista(*rng.uniform(-1.0, 1.0, 2), i=99)] if rng.random() < 0.3 else []
        u = (float(rng.uniform(0.0, 0.2)), float(rng.uniform(-1.2, 1.2)))
        vm = float(rng.uniform(0.0, 0.2))
        a = CN.escudo_neutro(E, P, T, vm, u, VM, CN.MARGENES_E13)
        b = ES.escudo(E, P, T, vm, u, VM)
        assert a[:2] == b[:2] and a[2]['idx'] == b[2]['idx'] and a[2]['margen'] == b[2]['margen']


def test_g2f_margenes_neutros():
    """robot quieto a 0.48 m de frente: E13 (2·R_ROBOT + C0 = 0.385) deja avanzar despacio; EN (2·R_B + C0_N = 0.51) no."""
    P = [pista(0.48, 0.0)]
    v, w, i = en(np.zeros((0, 2)), P, 0.0, (0.2, 0.0))
    assert v == 0.0


# ---------------------------------------------------------------- G3
def correr(c, n, v_med, dg0, ddg, per, b=0.5):
    ev = []
    for k in range(n):
        t = 0.1 * k
        ve, we, info = c.salida(t, (0.0, 0.0), (0.0, 0.0), per, v_med, dg0 - ddg * k, b, VM)
        c.enviado(t, ve, we)
        ev.append((t, info['c5n'], ve, we))
    return ev


def test_g3_dispara_atascado_y_termina():
    c = CN.CapasNeutras(margenes=MG)
    per = per_vacia()
    ev = correr(c, 160, 0.0, 2.0, 0.0, per)
    disp = [t for t, f, _, _ in ev if f == 'disparo']
    assert disp and 4.9 <= disp[0] <= 5.1
    fases = [f for _, f, _, _ in ev]
    assert 'girar' in fases or 'avanzar' in fases
    assert 'avanzar' in fases
    assert c.n['c5n_disparo'] >= 1


def test_g3_no_dispara_si_progresa():
    c = CN.CapasNeutras(margenes=MG)
    ev = correr(c, 120, 0.15, 3.0, 0.015, per_vacia())
    assert c.n['c5n_disparo'] == 0


def test_g3_no_dispara_cediendo_a_movil():
    c = CN.CapasNeutras(margenes=MG)
    per = per_vacia()
    per['pistas'] = [pista(1.0, 0.3, 0.0, -0.15, movil=True)]
    correr(c, 120, 0.0, 2.0, 0.0, per)
    assert c.n['c5n_disparo'] == 0


def test_g3_direccion_libre():
    s = np.full(36, 1.0)
    s[3] = 2.5          # 30°
    s[33] = 2.5         # −30°
    assert CN.direccion_libre(s, math.radians(20)) == pytest.approx(math.radians(30))
    assert CN.direccion_libre(s, math.radians(-20)) == pytest.approx(math.radians(-30))
    s[9] = 3.0          # 90°, fuera de ±90° de una meta a −20°
    assert CN.direccion_libre(s, math.radians(-20)) == pytest.approx(math.radians(-30))


def test_g3_envoltura_n13_aplica_c2_solo_a_n13():
    """C2 (anti-inversiones) sólo con envoltura_n13: un ω que cambia de signo en un encuentro se anula en N13 y no en un comparador."""
    per = per_vacia()
    per['pistas'] = [pista(1.0, 0.0)]
    out = {}
    for env in (True, False):
        c = CN.CapasNeutras(envoltura_n13=env, margenes=MG)
        c.enviado(0.0, 0.0, 0.6)
        ve, we, _ = c.salida(0.1, (0.0, -0.6), (0.0, 0.0), per, 0.0, 2.0, 0.0, VM)
        out[env] = we
    assert out[True] == 0.0 and out[False] != 0.0


def test_m0_pasa_el_mando():
    c = CN.CapasPuras()
    assert c.salida(0.0, (0.19, -0.7), (0.0, 0.0), per_vacia(), 0.0, 2.0, 0.0, VM)[:2] == (0.19, -0.7)
