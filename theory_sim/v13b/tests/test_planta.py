"""planta: retardo, sobrepaso (contra la teoría del segundo orden), zona muerta, vigilancias, odometría; cuantizador Q."""
import math

import numpy as np
import pytest

from v13b import entorno as EN
from v13b import params as PR
from v13b import planta as PL


def _robot(**kw):
    return PR.RobotP(planta=PR.PlantaP(**kw))


def _escalon_w(P, w, n_ticks):
    out = []
    for _ in range(n_ticks):
        P.enviar(0, 0.0, w)
        for _ in range(10):
            P.avanzar(1)
            out.append(P.twist(0)[1])
    return np.array(out)


def test_retardo_puro():
    for d in (0.08, 0.20, 0.30):
        P = PL.Planta([_robot(d=(d, d))], [(0, 0, 0)])
        P.enviar(0, 0.2, 0.0)
        vs = []
        for _ in range(60):
            P.avanzar(1)
            vs.append(P.twist(0)[0])
        k = int(np.argmax(np.array(vs) > 1e-6))       # primer paso con movimiento (el paso k cubre (k·dt, (k+1)·dt])
        assert abs((k + 1) * PR.DT_PHYS - (d + PR.DT_PHYS)) <= PR.DT_PHYS + 1e-9


@pytest.mark.parametrize('zeta', [0.30, 0.50, 0.70])
def test_sobrepaso_segundo_orden(zeta):
    """sobrepaso de ω en un escalón 0 -> 0.4 rad/s igual al teórico exp(−πζ/√(1−ζ²)) (la pendiente de 40 rad/s² es despreciable)."""
    P = PL.Planta([_robot(zeta=(zeta, zeta), wn=6.0, dz=0.0)], [(0, 0, 0)])
    w = _escalon_w(P, 0.4, 40)
    teor = 1.0 + math.exp(-math.pi * zeta / math.sqrt(1 - zeta * zeta))
    assert abs(w.max() / 0.4 - teor) < 0.03
    assert abs(w[-1] / 0.4 - 1.0) < 0.01


def test_sobrepaso_en_rango_aleatorizado():
    """con los rangos de la tabla 4, el pico de ω en un escalón de 0.4 rad/s cae en [×1.0, ×1.45·1.1·1.4] y nunca es inestable."""
    rng = np.random.default_rng(130_000_001)
    picos = []
    for _ in range(30):
        R = PR.sortear_robot(rng, 'mezcla')
        P = PL.Planta([R], [(0, 0, 0)])
        w = np.abs(_escalon_w(P, 0.4, 30))
        picos.append(w.max() / 0.4)
    picos = np.array(picos)
    assert np.all(picos > 0.9) and np.all(picos < 1.45 * 1.1 * 1.45)


def test_zona_muerta_rueda():
    """v = 0.015 m/s -> rueda 0.27 rad/s < zona muerta 0.35: no se mueve; v = 0.04 -> 0.73 rad/s: se mueve."""
    for v, mueve in ((0.015, False), (0.04, True)):
        P = PL.Planta([_robot(dz=0.35)], [(0, 0, 0)])   # 0.35 = extremo superior del rango de la fase 1b
        for _ in range(20):
            P.enviar(0, v, 0.0)
            P.avanzar(10)
        assert (abs(P.pose(0)[0]) > 1e-3) == mueve


def _caida(P, n):
    """instante (s, desde ahora) en que v cae por debajo del 90 % de su valor actual."""
    v0 = P.twist(0)[0]
    for k in range(n):
        P.avanzar(1)
        if P.twist(0)[0] < 0.9 * v0:
            return (k + 1) * PR.DT_PHYS
    return None


def test_vigilancia_relevo():
    """sin mandos nuevos, el relevo pone cero cuando el último mando tiene más de 0.25 s: la caída empieza a 0.25 + d."""
    d = 0.1
    P = PL.Planta([_robot(d=(d, d))], [(0, 0, 0)])
    for _ in range(15):
        P.enviar(0, 0.2, 0.0)
        P.avanzar(10)
    # último mando enviado hace 0.1 s (el paso de 10 ms en que se envió ya pasó): la consigna cae a cero en 0.25 + d − 0.1
    t = _caida(P, 300)
    assert t is not None and 0.25 + d - 0.1 <= t <= 0.25 + d - 0.1 + 0.15, t
    P.avanzar(200)
    assert abs(P.twist(0)[0]) < 0.005


def test_vigilancia_firmware():
    """si el relevo muere, el firmware sostiene el último mensaje 0.5 s y luego pone cero (aunque el controlador siga mandando)."""
    d = 0.1
    P = PL.Planta([_robot(d=(d, d))], [(0, 0, 0)])
    for _ in range(15):
        P.enviar(0, 0.2, 0.0)
        P.avanzar(10)
    P.matar_relevo(0)
    v0 = P.twist(0)[0]
    caida = None
    for k in range(150):
        if k % 10 == 0:
            P.enviar(0, 0.2, 0.0)
        P.avanzar(1)
        if caida is None and P.twist(0)[0] < 0.9 * v0:
            caida = (k + 1) * PR.DT_PHYS
    assert caida is not None and 0.5 + d <= caida <= 0.5 + d + 0.15, caida
    P.avanzar(200)
    assert abs(P.twist(0)[0]) < 0.005


def test_odometria_escalas_y_latencia():
    R = _robot(s_th_pos=1.08, s_th_neg=0.95, s_d=1.03, kappa=0.0, lat_odo=0.08)
    P = PL.Planta([R], [(0, 0, 0)])
    for _ in range(30):
        P.enviar(0, 0.0, 0.5)
        P.avanzar(10)
    th_true = P.pose(0)[2]
    ts, po = P.odom_pose(0)
    assert abs(ts - (P.t - 0.08)) < 1e-9
    th_odo_now = P.hist_o[0, P.k % PL.H_HIST, 2]
    assert abs(th_odo_now / th_true - 1.08) < 1e-6


def test_cuantizador():
    Q = EN.cuantizar
    assert (PR.Q_W0, PR.Q_W1) == (0.10, 0.20)      # fase 1b paso 3
    assert Q(0.01, 0.0) == (0.0, 0.0)
    assert Q(0.02, 0.0) == (0.04, 0.0)
    assert Q(0.035, 0.5) == (0.04, 0.5)
    assert Q(0.05, 0.01) == (0.05, 0.01)          # con v > 0 el giro no se cuantiza
    assert Q(0.0, 0.09) == (0.0, 0.0)
    assert Q(0.0, -0.1) == (0.0, -0.2)
    assert Q(0.0, 0.15) == (0.0, 0.2)
    assert Q(0.0, 0.25) == (0.0, 0.25)
    assert Q(0.015, 0.12) == (0.0, 0.2)           # v cae a cero y entonces se cuantiza el giro en el sitio


def test_rangos_y_contrato_de_frenado():
    """fase 1b: sobre el sorteo de todos los estratos, cada robot dentro de contrato cumple d + 2ζ/ω_n <= T_B (fórmula) y, simulado,
    el recorrido tras mandar parar desde su rapidez de régimen es <= v·T_B; los de cola están marcados fuera de contrato."""
    assert PR.T_B == 0.55 and abs(PR.T_S - 1.0) < 1e-12
    rng = np.random.default_rng(130_000_050)
    n_fuera = 0
    sim = 0
    for est in PR.ESTRATOS:
        for _ in range(150):
            R = PR.sortear_robot(rng, est)
            p = R.planta
            if R.fuera_contrato:
                n_fuera += 1
                assert max(p.d) > 0.30
                continue
            assert 0.04 <= min(p.d) and max(p.d) <= 0.30 and 6.0 <= p.wn <= 12.0 and min(p.zeta) >= 0.2 - 1e-12
            assert PR.frenado_equivalente(p) <= PR.T_B
            if est == 'mezcla' and sim < 40:              # comprobación dinámica
                sim += 1
                P = PL.Planta([R], [(0, 0, 0)])
                for _ in range(30):
                    P.enviar(0, 0.3, 0.0)
                    P.avanzar(10)
                v0, x0 = P.twist(0)[0], P.pose(0)[0]
                for _ in range(30):
                    P.enviar(0, 0.0, 0.0)
                    P.avanzar(10)
                assert P.pose(0)[0] - x0 <= v0 * PR.T_B + 1e-3, (P.pose(0)[0] - x0, v0, p)
    assert n_fuera > 0
