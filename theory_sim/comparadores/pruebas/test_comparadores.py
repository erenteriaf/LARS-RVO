"""Pruebas unitarias de los núcleos (desde theory_sim: .venv-rl/bin/python -m pytest -q comparadores/pruebas/test_comparadores.py)."""
import math

import numpy as np

from comparadores.metodos import Situacion, Vecino
from comparadores.metodos import geometria as G
from comparadores.metodos.avocado_dd import AVOCADO, CfgAVOCADO, CfgORCA
from comparadores.metodos.bbpso import BBPSO, CfgBBPSO


def test_ttc_frontal():
    # otro a 2 m delante, radio combinado 0.5, me acerco a 1 m/s -> choca en 1.5 s
    t = G.ttc(np.array([2.0, 0.0]), np.array([[1.0, 0.0], [-1.0, 0.0], [0.0, 1.0]]), 0.5)
    assert abs(t[0] - 1.5) < 1e-12 and math.isinf(t[1]) and math.isinf(t[2])


def test_ttc_solape():
    assert np.all(G.ttc(np.array([0.1, 0.0]), np.array([[1.0, 0.0]]), 0.5) == 0.0)


def _sit(**kw):
    base = dict(p=np.zeros(2), v=np.zeros(2), r=0.3, v_pref=np.array([0.7, 0.0]), meta=np.array([5.0, 0.0]), v_max=0.7, a_max=2.0,
                dt=0.1, vecinos=[], prioridad=0.5)
    base.update(kw)
    return Situacion(**base)


def test_costo_ec13_ec14():
    m = BBPSO(CfgBBPSO())
    nb = Vecino(p=np.array([1.0, 1.0]), v=np.zeros(2), r=0.3)
    for P in (0.0, 0.5, 1.0):
        s = _sit(vecinos=[nb], prioridad=P)
        C = np.array([[0.5, 0.2]])
        x = s.p + C[0] * s.dt
        d = math.hypot(1.0 - x[0], 1.0 - x[1])
        a_i, b_i = 2.0 * (0.5 + 0.5 * P), 3.0 * (0.5 + 0.5 * (1 - P))
        J = a_i * math.hypot(5.0 - x[0], -x[1]) + b_i / d * (0.5 * math.tanh(-(d - 2.1)) + 0.5)
        assert abs(float(m.costo(s, C)[0]) - J) < 1e-12


def test_rav_excluye_rvo():
    m = BBPSO(CfgBBPSO())
    nb = Vecino(p=np.array([1.0, 0.0]), v=np.array([-0.5, 0.0]), r=0.3, reciproco=True)
    s = _sit(v=np.array([0.5, 0.0]), vecinos=[nb])
    conos = m._conos(s)
    # seguir de frente: 2v' − v_i − v_j = (0.5+0.5, 0) -> choca en (1 − 0.6)/1.0 = 0.4 s < T_h -> fuera de RAV
    assert not m.admisible(s, np.array([[0.5, 0.0]]), conos)[0]
    # apartarse fuerte hacia +y dentro de a_max·Δt = 0.2: (0.5, 0.2) sigue en RVO con T_h 1.5 (prueba sólo de coherencia con ttc)
    C = np.array([[0.5, 0.2], [0.3, 0.0]])
    ok = m.admisible(s, C, conos)
    t = G.ttc(nb.p - s.p, 2.0 * C - s.v - nb.v, 0.6)
    assert list(ok) == list(t > 1.5)


def test_orca_sin_vecinos_va_a_vpref():
    m = AVOCADO(CfgORCA(dd=False), semilla=0)
    v, _ = m.elegir(_sit(v_pref=np.array([0.3, 0.1]), a_max=math.inf))
    assert np.allclose(v, [0.3, 0.1])


def test_avocado_omite_linea_con_cuota_cero():
    m = AVOCADO(CfgAVOCADO(dd=False, alpha_fijo=0.0), semilla=0)
    nb = Vecino(p=np.array([1.0, 0.0]), v=np.array([-0.5, 0.0]), r=0.3)
    v, d = m.elegir(_sit(v=np.array([0.5, 0.0]), v_pref=np.array([0.5, 0.0]), vecinos=[nb], a_max=math.inf))
    assert d['n_blandas'] == 0 and np.allclose(v, [0.5, 0.0])


def test_configs_igual_a_ajuste():
    """configs.py (físico) == mejor de resultados/ajuste.json == brazos de comparar_sim."""
    import json
    from pathlib import Path
    from comparadores import configs as CF, comparar_sim as CS
    aj = json.loads((Path(__file__).resolve().parents[1] / 'resultados' / 'ajuste.json').read_text())
    from comparadores import correccion_d5 as CD
    for m, b in (('orca', 'orca'), ('avocado', 'avocado')):
        assert CF.CONFIGS['reajustado'][b] == aj[m]['mejor']['kw']
        assert CF.CONFIGS['literal'][b] == CS.LITERAL[m]
    assert CF.CONFIGS['literal']['bbpso'] == CD.LIT                                   # D5′ (§AAAAAA-110)
    if 'mejor' in aj.get('bbpso_dd_Omov', {}):
        assert CF.CONFIGS['reajustado']['bbpso'] == aj['bbpso_dd_Omov']['mejor']['kw']
    kw = CF.kw_de('reajustado', 'bbpso_voraz')
    assert kw['bbpso_dd'] and kw['cota'] == 'caja'


def test_corrida_tabla_y_comandos():
    """[2026-11-26] el ayudante del operador reproduce la tabla de §3 (default_rng(20261124)) y los comandos exactos de §5."""
    import re
    from pathlib import Path
    from comparadores import corrida as C          # al importar ya verifica la tabla contra la semilla
    txt = (Path(__file__).resolve().parents[1] / 'PROTOCOLO_FISICO.md').read_text()
    for b, fila in C.BLOQUES.items():
        m = re.search(r'^\| %d \| (ida|regreso) \| (.+) \|$' % b, txt, re.M)
        assert m and m.group(1) == C.SENTIDO[b] and [x.strip() for x in m.group(2).split(',')] == fila
    assert C.ARGS['V14alfa'] == ['--modo', 'alfa', '--paquete', 'v14s', '--r-robot', '0.18']
    assert C.ARGS['V14M'] == ['--modo', 'mov', '--paquete', 'v14s', '--r-robot', '0.18']
    for br, (met, cfg) in dict(ORCAL=('orca', 'literal'), ORCAR=('orca', 'reajustado'), AVOCADOL=('avocado', 'literal'),
                               AVOCADOR=('avocado', 'reajustado'), BBPSOL=('bbpso', 'literal'), BBPSOR=('bbpso', 'reajustado')).items():
        assert C.ARGS[br] == ['--metodo', met, '--config', cfg]
    s_ida, s_reg = C.salidas('ida'), C.salidas('regreso')
    assert s_ida == {1: (1.1, -1.1), 2: (-1.1, -1.1), 3: (1.1, 1.1), 4: (-1.1, 1.1)}
    assert s_reg == {1: (-1.1, 1.1), 2: (1.1, 1.1), 3: (-1.1, -1.1), 4: (1.1, -1.1)}
