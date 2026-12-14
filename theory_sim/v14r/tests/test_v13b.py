"""V13b: (i) paridad orig/orig con v13; (ii) R1 (escudo con pistas retrasadas); (iii) R2 (pista mantenida por apoyo de estructura).
Semillas sólo de 130 9xx xxx."""
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from v14r import dev as DV
from v14r import escudo as ES
from v14r import params as PR
from v14r import percepcion as PE

RAIZ = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- (i) paridad con v13
@pytest.mark.skip(reason='v14r: C0, TAU_S y EPS_ESTATICA a la mitad -> ya no hay paridad con v13 (adrede)')
def test_paridad_orig_orig_con_v13():
    """con V13B_PISTA=orig y V13B_ESTR=orig, 6 episodios (130 900 100–105, 'mezcla') de B1 y V13-M dan las mismas métricas que v13."""
    pesos = DV._pesos_v13m()
    jobs = []
    for s in range(130_900_100, 130_900_106):
        tipo = 'simetrico' if s < 130_900_103 else 'heterogeneo'
        for brazo, w in (('B1', None), ('V13', pesos)):
            for version in ('v13', 'v14r'):
                jobs.append((version, brazo, w, 'mezcla', s, tipo))
    ex = DV.pool(('orig', 'orig'), 12)
    try:
        res = list(ex.map(DV._paridad_uno, jobs, chunksize=1))
    finally:
        ex.shutdown()
    R = {(j[0], j[1], j[4]): r for j, r in zip(jobs, res)}
    for (version, brazo, s), r in R.items():
        if version != 'v13':
            continue
        b = R[('v14r', brazo, s)]
        assert r['contacto'] == b['contacto'] and r['t_fin'] == b['t_fin'], (brazo, s, r, b)
        assert r['holgura_min'] == b['holgura_min'] and r['J_sigma'] == b['J_sigma'], (brazo, s, r, b)
        assert r['T_llegada'] == b['T_llegada'], (brazo, s)


def test_variante_se_lee_del_entorno():
    cod = 'from v14r import escudo as E, percepcion as P; print(E.PISTA, P.ESTR)'
    for pista, estr in (('radial', 'orig'), ('orig', 'r2')):
        env = dict(os.environ, V13B_PISTA=pista, V13B_ESTR=estr, PYTHONDONTWRITEBYTECODE='1')
        out = subprocess.run([sys.executable, '-c', cod], cwd=str(RAIZ), env=env, capture_output=True, text=True, check=True)
        assert out.stdout.split() == [pista, estr]
    env = dict(os.environ, V13B_PISTA='nada')
    assert subprocess.run([sys.executable, '-c', cod], cwd=str(RAIZ), env=env, capture_output=True).returncode != 0


# ---------------------------------------------------------------- (ii) R1
def _pista(x, y, vx, vy, movil=True, dt_ext=0.5):
    return dict(x=x, y=y, vx=vx, vy=vy, movil=movil, dt_ext=dt_ext if movil else 0.0, conf=True)


def _esc(pistas, v_med, u):
    return ES.escudo(np.zeros((0, 2)), pistas, [], v_med, u, 0.30)


def test_r1_pista_que_se_aleja_retrasada(monkeypatch):
    """robot a 0.30 m/s; pista 0.75 m delante que «se aleja» a 0.30 m/s con dt_ext = 0.5 s (el otro pudo frenar hace 0.5 s):
    orig admite el mando; radial y segmento lo reducen o paran."""
    P = [_pista(0.75, 0.0, 0.30, 0.0)]
    monkeypatch.setattr(ES, 'PISTA', 'orig')
    v, w, inf = _esc(P, 0.30, (0.30, 0.0))
    assert inf['idx'] == 0 and v == 0.30
    for modo in ('radial', 'segmento'):
        monkeypatch.setattr(ES, 'PISTA', modo)
        v, w, inf = _esc(P, 0.30, (0.30, 0.0))
        assert inf['idx'] > 0 and v < 0.30, (modo, v, inf)


def test_r1_cruce_lejano_no_bloquea(monkeypatch):
    P = [_pista(1.5, -1.0, 0.0, 0.30), _pista(1.8, 0.9, -0.1, -0.25)]
    for modo in ES.PISTAS_VALIDAS:
        monkeypatch.setattr(ES, 'PISTA', modo)
        v, w, inf = _esc(P, 0.30, (0.30, 0.2))
        assert inf['idx'] == 0 and (v, w) == (0.30, 0.2), modo


def test_r1_separarse_dentro_del_margen(monkeypatch):
    """dos robots parados dentro del margen (centros a 0.40 m < 2 R_B + C0): el que tiene al otro detrás puede arrancar (la exención
    «la distancia no disminuye» sigue valiendo, también con el segmento de una pista móvil que se aleja)."""
    casos = ([_pista(-0.40, 0.0, 0.0, 0.0, movil=False)], [_pista(-0.40, 0.0, -0.20, 0.0)], [_pista(-0.35, 0.15, -0.1, 0.2)])
    for P in casos:
        for modo in ES.PISTAS_VALIDAS:
            monkeypatch.setattr(ES, 'PISTA', modo)
            v, w, inf = _esc(P, 0.0, (0.20, 0.0))
            assert inf['idx'] == 0 and v == 0.20, (modo, P, inf)
    # y de frente sigue parado en todas las variantes
    for modo in ES.PISTAS_VALIDAS:
        monkeypatch.setattr(ES, 'PISTA', modo)
        v, w, inf = _esc([_pista(0.40, 0.0, 0.0, 0.0, movil=False)], 0.0, (0.20, 0.0))
        assert v == 0.0, modo


def test_r1_sin_retraso_segmento_igual_a_orig(monkeypatch):
    """con dt_ext = 0 y una pista que se ACERCA de frente, el segmento [z, z + v̂ s] tiene su punto más cercano en z + v̂ s: mismo
    resultado que orig. (Con una pista que se aleja NO es igual aunque dt_ext = 0: el segmento conserva z, es decir, supone que el
    otro puede frenar ya; es lo pedido.)"""
    for P in ([_pista(1.2, 0.1, -0.25, 0.0, dt_ext=0.0)], [_pista(1.5, -0.05, -0.3, 0.02, dt_ext=0.0)]):
        for u in ((0.30, 0.0), (0.2, 0.5), (0.1, -0.3)):
            out = {}
            for modo in ('orig', 'segmento'):
                monkeypatch.setattr(ES, 'PISTA', modo)
                v, w, inf = _esc(P, 0.25, u)
                out[modo] = (v, w, inf['idx'], round(inf['margen'], 9))
            assert out['orig'] == out['segmento'], (P, u, out)


def test_r1_filtro_conservador():
    """el filtro con Z0 no descarta un obstáculo cuyo extremo z0 está cerca aunque z esté lejos."""
    Z = np.array([[3.0, 0.0]])
    Z0 = np.array([[0.5, 0.0]])
    V = np.zeros((1, 2))
    out = ES._filtrar(Z, V, np.array([PR.R_B]), np.array([0.15]), 0.3, Z0)
    assert out[0].shape[0] == 1
    assert ES._filtrar(Z, V, np.array([PR.R_B]), np.array([0.15]), 0.3)[0].shape[0] == 0


# ---------------------------------------------------------------- (iii) R2
N, A0, DA = PR.N_RAYOS, -math.pi, 2.0 * math.pi / PR.N_RAYOS


def _rangos(cabeza=True, estorbo=False, cx=0.6):
    """anillo de pared a 2.0 m; cabeza de radio R_H centrada en (cx, 0); con `estorbo`, un retorno junto a la cabeza a +0.08 m
    de rango (la cabeza deja de estar aislada -> cúmulo sin clasificar = estructura, como en el diagnóstico)."""
    r = np.full(N, 2.0)
    a = A0 + np.arange(N) * DA
    idx = []
    if cabeza:
        for i in range(N):
            b = cx * math.sin(a[i])
            if abs(a[i]) < math.pi / 2 and abs(b) < PR.R_H:
                r[i] = cx * math.cos(a[i]) - math.sqrt(PR.R_H ** 2 - b * b)
                idx.append(i)
    if estorbo and idx:
        j = max(idx) + 1
        r[j] = r[idx].mean() + 0.08
    return r


def _correr(per, t0, t1, **kw):
    t = t0
    while t < t1 - 1e-9:
        per.barrido(t, _rangos(**kw), A0, DA, np.zeros(3))
        t = round(t + 0.1, 6)
    return t, per.salida(t, np.zeros(3))


@pytest.mark.parametrize('estr', ['orig', 'r2'])
def test_r2_pista_mantenida_por_estructura(estr):
    per = PE.Percepcion()
    per.estr = estr
    t, out = _correr(per, 0.0, 1.0)
    assert len(out['pistas']) == 1 and not out['pistas'][0]['movil']
    assert abs(out['pistas'][0]['x'] - 0.6) < 0.02
    # la cabeza deja de salir como objeto pequeño (pasa a estructura) durante 3 s > T_KEEP
    t, out = _correr(per, t, t + 3.0, estorbo=True)
    E = out['estructura']
    assert int((np.hypot(E[:, 0] - 0.6, E[:, 1]) < 0.12).sum()) >= 3
    if estr == 'orig':
        assert out['pistas'] == []
    else:
        assert len(out['pistas']) == 1
        p = out['pistas'][0]
        assert not p['movil'] and p['vx'] == 0.0 and p['dt_ext'] == 0.0
        assert math.hypot(p['x'] - 0.6, p['y']) < 0.02
    # sin cabeza ni apoyo: se borra tras T_KEEP
    t, out = _correr(per, t, t + PE.CFG.T_KEEP + 0.3, cabeza=False)
    assert out['pistas'] == []


def test_r2_pocos_puntos_no_mantienen():
    """con menos de 3 retornos a <= 0.12 m no hay apoyo: la pista se borra a T_KEEP aunque haya estructura cerca."""
    per = PE.Percepcion()
    per.estr = 'r2'
    t, _ = _correr(per, 0.0, 1.0)
    p = per.pistas[0]
    ex = np.array([p.x + 0.05, p.x + 0.3])
    ey = np.array([p.y, p.y])
    per._mantener_con_estructura(t, ex, ey, 0.0, 0.0)
    assert p.t_apoyo < 0.0
    ex = np.array([p.x - 0.03, p.x - 0.035, p.x - 0.03])
    ey = np.array([0.01, 0.0, -0.01])
    esperado = (float(ex.mean()) + PR.R_H, 0.0)
    per._mantener_con_estructura(t, ex, ey, 0.0, 0.0)
    assert p.t_apoyo == t and abs(p.x - esperado[0]) < 1e-3 and abs(p.y) < 1e-3 and (p.vx, p.vy, p.movil) == (0.0, 0.0, False)


def test_r2_salida_dt_ext_y_t_med():
    per = PE.Percepcion()
    t, _ = _correr(per, 0.0, 1.0)
    out = per.salida(t + 0.25, np.zeros(3))
    p = out['pistas'][0]
    assert p['dt_ext'] == 0.0 and abs(p['t_med'] - (t + 0.25 - per.pistas[0].t)) < 1e-12
