"""mundo (trazado de rayos, pérdidas en racha, escenas) y percepción (cúmulos, estructura frente a cabeza, sectores, rastreador)."""
import math
import sys
from pathlib import Path

import numpy as np

from v14r import mundo as MU
from v14r import params as PR
from v14r import percepcion as PE

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from despliegue_v12d import detector_lidar as DL  # noqa: E402

DA = 2 * math.pi / 360


def test_trazado_contra_pared_y_disco():
    segs = np.array([[2.0, -5.0, 2.0, 5.0]])
    discos = np.array([[1.0, 0.0, 0.1]])
    r = np.empty(360)
    idx = np.empty(360, np.int64)
    MU.trazar(0.0, 0.0, 0.0, -math.pi, DA, 360, segs, discos, 12.0, r, idx)
    assert abs(r[180] - 0.9) < 1e-9 and idx[180] == 1             # rayo a 0 rad: el disco
    a = -math.pi + 190 * DA                                          # 10°: pasa junto al disco y llega a la pared
    assert abs(r[190] - 2.0 / math.cos(a)) < 1e-9 and idx[190] == 0
    assert idx[0] == -1 and r[0] == 12.0                             # hacia atrás: nada


def test_perdidas_en_racha():
    rng = np.random.default_rng(130_000_200)
    esc = MU.Escena(MU._paredes((-2, 2, -2, 2)), [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba')
    for pw in (0.5, 0.8):
        L = MU.Lidar(PR.SensorP(p_w_rango=(pw, pw), racha=(5.0, 5.0)), esc.segs, rng, esc.lim)
        perd, rachas = [], []
        for _ in range(300):
            rr, _ = L.barrido((0.0, 0.0, 0.0), 0.0, [], [])
            inf = ~np.isfinite(rr)
            perd.append(inf.mean())
            i = 0
            while i < 360:
                if inf[i]:
                    j = i
                    while j + 1 < 360 and inf[j + 1]:
                        j += 1
                    rachas.append(j - i + 1)
                    i = j + 1
                else:
                    i += 1
        assert abs(np.mean(perd) - (1 - pw)) < 0.03
        assert 2.0 <= np.mean(rachas) <= 8.0                         # en racha, no independientes (independientes: ~1/pw)
        assert np.mean(rachas) > 1.0 / pw + 0.5


def test_escenas_cumplen_separaciones():
    rng = np.random.default_rng(130_000_300)
    for _ in range(60):
        e = MU.generar_escena(rng)
        pts = list(e.inicios[:, :2]) + list(e.metas) + list(e.quietos[:, :2])
        for p in pts:
            assert e.holgura_estructura(p[0], p[1]) >= PR.MARGEN_ESTRUCTURA - 1e-9
        for grupo in (e.inicios[:, :2], e.metas):
            for a in range(len(grupo)):
                for b in range(a + 1, len(grupo)):
                    assert np.hypot(*(grupo[a] - grupo[b])) >= PR.SEP_INICIOS - 1e-9
        for i, c in enumerate(e.cubos):
            for d in e.cubos[i + 1:]:
                assert c[2] <= d[0] or d[2] <= c[0] or c[3] <= d[1] or d[3] <= c[1]
    e = MU.escena_11nov()
    assert len(e.inicios) == 2 and len(e.quietos) == 1 and len(e.cubos) == 7


def test_cumulos_sin_huecos_igual_que_detector():
    rng = np.random.default_rng(130_000_400)
    for _ in range(50):
        r = rng.uniform(0.5, 3.0, 360)
        r[rng.random(360) < 0.3] = np.inf
        r = np.where(rng.random(360) < 0.5, np.round(r, 1), r)        # tramos con rango igual
        ref, _, full = DL.clusters(list(r), -math.pi, DA)
        valid = np.isfinite(r)
        lab, orden, nc = PE._cumulos(r, valid, DL.SALTO, True, 0, 0.0)
        mine = {}
        for k in range(360):
            i = orden[k]
            if lab[i] >= 0:
                mine.setdefault(lab[i], []).append(i)
        assert sorted(sorted(c) for c in mine.values()) == sorted(sorted(c) for c in ref)


def _pared_con_cabeza(rng, pw):
    """pared a 1.5 m (y = 1.5) con pérdidas en racha y una cabeza de robot a 0.9 m delante."""
    esc = MU.Escena([(-3, 1.5, 3, 1.5)], [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba', lim=(-3, 3, -3, 3))
    L = MU.Lidar(PR.SensorP(p_w_rango=(pw, pw)), esc.segs, rng, esc.lim)
    return L


def test_pared_fragmentada_es_estructura_y_cabeza_es_objeto():
    rng = np.random.default_rng(130_000_600)
    L = _pared_con_cabeza(rng, 0.5)
    P = PE.Percepcion()
    n_fant, n_cab = 0, 0
    for k in range(60):
        rr, src = L.barrido((0.0, 0.0, 0.0), 0.0, [(0.9, 0.3, PR.R_H)], [1])
        P.barrido(k * 0.14, rr, -math.pi, DA, np.zeros(3), src)
        n_fant += sum(1 for d in P.dets if d[4] < 0)
        n_cab += sum(1 for d in P.dets if d[4] == 1)
    assert n_cab >= 58                                               # la cabeza se conserva casi siempre
    assert n_fant <= 6, n_fant                                       # fragmentos de pared tomados por objetos: casi nunca
    out = P.salida(60 * 0.14, np.zeros(3))
    reales = [p for p in out['pistas'] if p['_src'] == 1]
    assert len(reales) == 1 and not reales[0]['movil']
    assert abs(reales[0]['x'] - 0.9) < 0.05 and abs(reales[0]['y'] - 0.3) < 0.05


def test_sectores():
    xs = np.array([1.0, 0.0, -2.0, 0.5])
    ys = np.array([0.0, 1.0, 0.0, 0.5 * math.tan(math.radians(4.9))])
    s = PE.sectores(xs, ys, 3.0)
    assert s[0] == 0.5 / math.cos(math.radians(4.9)) or abs(s[0] - math.hypot(0.5, ys[3])) < 1e-12
    assert s[9] == 1.0 and s[18] == 2.0 and s[27] == 3.0


def test_rastreador_confirma_y_detecta_movil():
    rng = np.random.default_rng(130_000_700)
    esc = MU.Escena([(-3, 2.5, 3, 2.5)], [], np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'prueba', lim=(-3, 3, -3, 3))
    L = MU.Lidar(PR.SensorP(p_w_rango=(1.0, 1.0)), esc.segs, rng, esc.lim)
    P = PE.Percepcion()
    conf_t = None
    for k in range(30):
        t = k * 0.14
        x = 1.5 - 0.25 * t                                            # se acerca a 0.25 m/s
        rr, src = L.barrido((0.0, 0.0, 0.0), 0.0, [(x, 0.0, PR.R_H)], [1])
        P.barrido(t, rr, -math.pi, DA, np.zeros(3), src)
        out = P.salida(t, np.zeros(3))
        if out['pistas'] and conf_t is None:
            conf_t = t
    assert conf_t is not None and conf_t <= 0.14 + 1e-9                # confirmada en el 2.º barrido
    p = out['pistas'][0]
    assert p['movil'] and abs(p['vx'] + 0.25) < 0.08 and abs(p['vy']) < 0.08
