"""pytest de arena_loc (desde theory_sim/: .venv-rl/bin/python -m pytest arena_loc/pruebas -q)."""
import math

import numpy as np
import pytest

from arena_loc import simulacion as Sm
from arena_loc.ajuste import ajustar
from arena_loc.calibracion import refinar_dimensiones
from arena_loc.detector import detectar, estimar_dimensiones
from arena_loc.firma import Firma
from arena_loc.geometria import Arena, componer, inversa, puntos_de_barrido, simetricas, wrap
from arena_loc.localizador import LocalizadorArena
from arena_loc.navegador import Navegador

T_BL = (0.0, 0.0, math.pi)
REAL = Arena(3.94, 3.94)


def barrido(pose, rng, segs=None, p_hueco=0.45):
    rr, a0, da = Sm.lanzar(np.array(pose, float), Sm.segmentos_escena() if segs is None else segs, rng, p_hueco=p_hueco)
    return puntos_de_barrido(rr, a0, da, T_BL)[0]


def cerca_mod_simetria(h, verdad, arena, tol_p=0.03, tol_t=math.radians(1.5)):
    return any(math.hypot(q[0] - verdad[0], q[1] - verdad[1]) < tol_p and abs(float(wrap(q[2] - verdad[2]))) < tol_t
               for q in simetricas(h, arena))


def test_componer_inversa():
    a = np.array([0.3, -1.2, 2.0])
    assert np.allclose(componer(a, inversa(a)), 0, atol=1e-12)


@pytest.mark.parametrize('semilla', range(20))
def test_detector_global(semilla):
    rng = np.random.default_rng(semilla)
    v = np.array([rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-math.pi, math.pi)])
    if math.hypot(v[0], v[1]) < 0.5:
        v[:2] += 0.6
    d = detectar(barrido(v, rng), REAL)
    assert d['ok'], d['motivo']
    assert len(d['hipotesis']) == 4                      # arena cuadrada: 4 simetrías
    assert cerca_mod_simetria(d['hipotesis'][0], v, REAL)


def test_detector_rectangular_dos_hipotesis():
    rng = np.random.default_rng(3)
    ar = Arena(4.0, 3.0)
    segs = np.array([((-2, -1.5), (2, -1.5)), ((2, -1.5), (2, 1.5)), ((2, 1.5), (-2, 1.5)), ((-2, 1.5), (-2, -1.5))], float)
    v = (0.7, -0.4, 1.0)
    d = detectar(barrido(v, rng, segs), ar)
    assert d['ok'] and len(d['hipotesis']) == 2
    assert cerca_mod_simetria(d['hipotesis'][0], v, ar)


def test_dimensiones_ciegas_y_refinadas():
    rng = np.random.default_rng(5)
    poses = [(rng.uniform(-1.4, 1.4), rng.uniform(-1.4, 1.4), rng.uniform(-3, 3)) for _ in range(40)]
    poses = [p for p in poses if math.hypot(p[0], p[1]) > 0.5]
    nubes = [barrido(p, rng) for p in poses]
    W, H, n = estimar_dimensiones(nubes)
    assert abs(W - 3.94) < 0.06 and abs(H - 3.94) < 0.06
    ar, _ = refinar_dimensiones(list(zip([np.array(p) for p in poses], nubes)) * 3, Arena(4.0, 4.0))
    assert abs(ar.W - 3.94) < 0.01 and abs(ar.H - 3.94) < 0.01


def test_ajuste_una_sola_pared_conserva_la_previa():
    """con una sola pared vista, la coordenada paralela a ella y el rumbo... la paralela queda con la previa."""
    pts = np.stack([np.full(40, 0.5), np.linspace(-0.5, 0.5, 40)], 1)      # pared a 0.5 m delante
    previa = np.array([1.40, 0.30, 0.0])                                  # la pared +x está en 1.97 -> x real 1.47
    f = ajustar(pts, previa, np.diag([0.1 ** 2, 0.1 ** 2, 0.02 ** 2]), REAL)
    assert f['ok'] and f['paredes_vistas'] == [0]
    assert abs(f['pose'][0] - 1.47) < 0.005 and abs(f['pose'][1] - 0.30) < 1e-6


def test_desrotacion_coherente():
    """un barrido tomado girando a 1.2 rad/s y desrotado coincide con uno quieto (el sintético es instantáneo)."""
    rng = np.random.default_rng(1)
    pose = np.array([0.4, -0.6, 0.3])
    rr, a0, da = Sm.lanzar(pose, Sm.segmentos_escena(), rng, p_hueco=0.0, ruido=0.0)
    p0, _ = puntos_de_barrido(rr, a0, da, T_BL)
    p1, _ = puntos_de_barrido(rr, a0, da, T_BL, twist=(0.0, 1.2), ti=1e-9)
    assert np.allclose(p0, p1, atol=1e-6)


def test_localizador_sigue_con_odometria_mala():
    rng = np.random.default_rng(11)
    x = np.array([-1.0, 0.8, 0.4])
    odom = np.zeros(3)
    loc = LocalizadorArena(REAL)
    assert loc.iniciar_global(barrido(x, rng), odom, rumbo_pista=x[2] + 0.5)['ok']
    for k in range(300):
        u = np.array([0.02, 0.0, 0.08]) if k % 60 < 40 else np.array([0.0, 0.0, 0.25])
        x = componer(x, u)
        if not REAL.dentro(x, 0.35) or math.hypot(x[0], x[1]) < 0.5:
            x = componer(x, np.array([0.0, 0.0, math.pi / 2]))
            odom = componer(odom, np.array([0.0, 0.0, math.pi / 2 * 1.08]))
        odom = componer(odom, u * np.array([1.04, 1.0, 1.08]))            # escala 4 %, giro 8 %
        loc.barrido(barrido(x, rng), odom)
        e = loc.pose()
        assert math.hypot(e[0] - x[0], e[1] - x[1]) < 0.05, k
        assert abs(float(wrap(e[2] - x[2]))) < math.radians(2.0), k


def test_arranque_sin_pista_es_ambiguo_y_la_firma_desempata():
    rng = np.random.default_rng(2)
    ar = REAL
    segs = Sm.segmentos_escena(centro=False)
    segs = np.concatenate([segs, [((0.8, -0.9), (1.1, -0.9)), ((1.1, -0.9), (1.1, -0.6))]])   # objeto asimétrico
    f = Firma(ar)
    for _ in range(30):
        p = np.array([rng.uniform(-1.4, 1.4), rng.uniform(-1.4, 1.4), rng.uniform(-3, 3)])
        f.agregar(p, barrido(p, rng, segs))
    v = np.array([-0.9, 0.7, -2.2])
    pts = barrido(v, rng, segs, p_hueco=0.2)
    loc = LocalizadorArena(ar)
    assert not loc.iniciar_global(pts, np.zeros(3))['ok']
    r = loc.iniciar_global(pts, np.zeros(3), firma=f)
    assert r['ok'], r['motivo']
    assert math.hypot(r['pose'][0] - v[0], r['pose'][1] - v[1]) < 0.05


def test_navegador_llega_y_corrige_rumbo():
    nav = Navegador(REAL, v_max=0.2, w_max=1.2)
    nav.fijar_meta((1.0, -0.5), rumbo_final=math.pi / 2)
    x = np.array([-1.0, 0.5, math.pi])
    for _ in range(4000):
        v, w, est = nav.mando(x)
        if est == 'LLEGO':
            break
        x = componer(x, Sm._arco(v * 0.05, w * 0.05))
    assert est == 'LLEGO'
    assert math.hypot(x[0] - 1.0, x[1] + 0.5) <= 0.04 + 1e-3
    assert abs(float(wrap(x[2] - math.pi / 2))) <= math.radians(4.5)


def test_navegador_recorta_meta_fuera_de_arena():
    nav = Navegador(REAL)
    m = nav.fijar_meta((5.0, 0.0))
    assert nav.meta_recortada and abs(m[0] - (1.97 - 0.30)) < 1e-9


def test_navegador_sin_pose_confiable_se_detiene():
    nav = Navegador(REAL)
    nav.fijar_meta((1.0, 1.0))
    v, w, est = nav.mando(np.zeros(3), confiable=False)
    assert (v, w, est) == (0.0, 0.0, 'ESPERA')
