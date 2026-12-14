"""E13: pared de frente desde V_MAX en lazo cerrado (planta nominal + LIDAR + percepción), robot quieto de frente, «alejarse»
permitido, firma sin pose / mapa / σ."""
import inspect
import math

import numpy as np
import pytest

from v14r import entorno as EN
from v14r import escudo as ES
from v14r import mundo as MU
from v14r import params as PR
from v14r import percepcion as PE
from v14r import planta as PL


def _lazo(esc, pose0, v_max, n_ticks=200, otros=(), planta=None):
    """un robot que propone (V_MAX, 0) todo el tiempo; pendiente + Q + E13 + planta (nominal o la dada); barridos con la latencia
    nominal."""
    rng = np.random.default_rng(130_000_500)
    robots = [PR.RobotP() if planta is None else PR.RobotP(planta=planta)] + [PR.RobotP() for _ in otros]
    P = PL.Planta(robots, [pose0] + list(otros))
    L = MU.Lidar(PR.SensorP(p_w_rango=(1.0, 1.0)), esc.segs, rng, esc.lim)
    per = PE.Percepcion()
    pend = []
    u = (0.0, 0.0)
    holg = []
    paradas = []
    out = per.salida(0.0, P.pose(0))
    for k in range(n_ticks):
        t = k * PR.DC
        tw = P.odom_twist(0)
        v = u[0] + min(PR.PEND_V * PR.DC, max(-PR.PEND_V * PR.DC, v_max - u[0]))
        vq, wq = EN.cuantizar(v, 0.0)
        ve, we, info = ES.escudo(out['estructura'], out['pistas'], out['tentativas'], tw[0], (vq, wq), v_max)
        u = (ve, we)
        P.enviar(0, ve, we)
        for j in range(1, P.n):
            P.enviar(j, 0.0, 0.0)
        P.avanzar(10)
        t1 = (k + 1) * PR.DC
        while L.next_t <= t1 + 1e-9:
            ts = round(L.next_t / PR.DT_PHYS) * PR.DT_PHYS
            L.next_t += 1.0 / L.s.fs
            cab = [(P.pose_en(j, ts)[0], P.pose_en(j, ts)[1], PR.R_H) for j in range(1, P.n)]
            rr, src = L.barrido(P.pose_en(0, ts), 0.0, cab, list(range(1, P.n)))
            pend.append((ts + L.s.lat, ts, rr, src, P.odom_en(0, ts)[:3]))
        while pend and pend[0][0] <= t1 + 1e-9:
            _, ts, rr, src, op = pend.pop(0)
            per.barrido(ts, rr, -math.pi, 2 * math.pi / PR.N_RAYOS, op, src)
        out = per.salida(t1, P.odom_en(0, t1)[:3])
        q = P.pose(0)
        h = esc.holgura_estructura(q[0], q[1]) - PR.R_B
        for j in range(1, P.n):
            h = min(h, math.hypot(q[0] - P.q[j, 0], q[1] - P.q[j, 1]) - 2 * PR.R_B)
        holg.append(h)
        paradas.append(abs(P.twist(0)[0]) < 0.005)
    return np.array(holg), np.array(paradas)


@pytest.mark.parametrize('v_max', [0.20, 0.30])
def test_pared_de_frente(v_max):
    esc = MU.Escena(MU._paredes((-2, 2, -2, 2)), [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba')
    holg, par = _lazo(esc, (0.0, 0.0, 0.0), v_max)                 # pared a 2.0 m del centro, de frente
    assert holg.min() >= 0.0, 'contacto con la pared (holgura mínima %.3f)' % holg.min()
    assert par[-10:].all(), 'no se detuvo'


def _plantas_contrato():
    """extremos y sorteos del rango de contrato de la fase 1b (frenado equivalente hasta 0.533 s)."""
    out = [PR.PlantaP(d=(0.30, 0.30), zeta=(0.70, 0.70), wn=6.0, dz=0.35, d_w_extra=0.15),
           PR.PlantaP(d=(0.30, 0.30), zeta=(0.20, 0.20), wn=6.0, dz=0.15, d_w_extra=0.0, g=(1.1, 1.1)),
           PR.PlantaP(d=(0.04, 0.04), zeta=(0.20, 0.20), wn=12.0, dz=0.15)]
    rng = np.random.default_rng(130_000_510)
    while len(out) < 9:
        R = PR.sortear_robot(rng, 'mezcla')
        if not R.fuera_contrato:
            out.append(R.planta)
    return out


@pytest.mark.parametrize('k', range(9))
def test_pared_de_frente_plantas_en_contrato(k):
    """fase 1b: sin contacto contra la pared desde V_MAX = 0.30 con plantas de todo el rango de contrato."""
    pp = _plantas_contrato()[k]
    esc = MU.Escena(MU._paredes((-2, 2, -2, 2)), [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba')
    holg, par = _lazo(esc, (0.0, 0.0, 0.0), 0.30, planta=pp)
    assert holg.min() >= 0.0, 'contacto con la pared (holgura mínima %.3f, planta %s)' % (holg.min(), pp)
    assert par[-10:].all()


@pytest.mark.parametrize('v_max', [0.20, 0.30])
def test_robot_quieto_de_frente(v_max):
    esc = MU.Escena(MU._paredes((-3, 3, -3, 3)), [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba')
    holg, par = _lazo(esc, (-1.2, 0.0, 0.0), v_max, otros=[(1.0, 0.0, math.pi)])
    assert holg.min() >= 0.0, 'contacto con el robot (holgura mínima %.3f)' % holg.min()
    assert par[-10:].all()


def test_alejarse_permitido():
    """con estructura DETRÁS y dentro de R_B + C0, avanzar (alejarse) es admisible; acercarse no."""
    detras = np.array([[-0.25, 0.0], [-0.25, 0.05]])
    v, w, info = ES.escudo(detras, [], [], 0.0, (0.2, 0.0), 0.3)
    assert info['idx'] == 0 and v == 0.2
    delante = np.array([[0.25, 0.0]])
    v, w, info = ES.escudo(delante, [], [], 0.0, (0.2, 0.0), 0.3)
    assert v == 0.0 and info['intervino']                            # sólo parar / girar en el sitio


def test_giro_en_el_sitio_siempre_admisible_parado():
    cerca = np.array([[0.20, 0.0], [0.0, 0.21], [-0.2, -0.1]])
    v, w, info = ES.escudo(cerca, [], [], 0.0, (0.0, 0.8), 0.3)
    assert info['idx'] == 0 and (v, w) == (0.0, 0.8)


def test_pista_movil_que_se_acerca_frena():
    p = dict(x=1.0, y=0.0, vx=-0.3, vy=0.0, movil=True)
    v, w, info = ES.escudo(np.zeros((0, 2)), [p], [], 0.3, (0.3, 0.0), 0.3)
    assert info['intervino']
    lejos = dict(x=3.5, y=0.0, vx=-0.3, vy=0.0, movil=True)
    v, w, info = ES.escudo(np.zeros((0, 2)), [lejos], [], 0.3, (0.3, 0.0), 0.3)
    assert not info['intervino']


def test_escalar_v_sirve_en_marcha():
    """fase 1b paso 1d: en marcha, un obstáculo que sólo admite ir más despacio produce un candidato de v escalada (no parar)."""
    idxs = set()
    for x in np.arange(0.5, 1.2, 0.02):
        v, w, info = ES.escudo(np.array([[x, 0.0]]), [], [], 0.3, (0.3, 0.0), 0.3)
        idxs.add(info['idx'])
    assert idxs & {1, 2, 3}, idxs


def test_firma_sin_pose_mapa_ni_sigma():
    params = list(inspect.signature(ES.escudo).parameters)
    assert params == ['estructura', 'pistas', 'tentativas', 'v_med', 'u_prop', 'v_max', 'eps_movil']
    prohibidos = ('pose', 'mapa', 'sigma', 'meta', 'escena', 'paredes')
    for f in (ES.escudo, ES.obstaculos, ES._filtrar):
        for name in inspect.signature(f).parameters:
            assert not any(p in name for p in prohibidos)
    src = inspect.getsource(ES)
    assert 'sigma' not in src and 'alpha' not in src
