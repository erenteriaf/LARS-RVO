"""V14: variables de entorno V13B_CAUTELA, V13B_T_INV y V13B_ALFA (leídas al importar). Cada caso corre en un SUBPROCESO con el entorno
fijado (las variables se leen al importar, así que no se puede cambiar dentro de este proceso). Semillas sólo de 130 9xx xxx."""
import json
import os
import pytest
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
VARS_V14 = ('V13B_CAUTELA', 'V13B_T_INV', 'V13B_ALFA', 'V13B_TIPO', 'V13B_DIR', 'V13B_PERFIL', 'V13B_T_NH')


def _env(**kw):
    env = {k: v for k, v in os.environ.items() if k not in VARS_V14 and not k.startswith('V13B_')}   # todas las V13B_* fuera
    env.update(PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1')
    env.update(kw)
    return env


def _py(cod, env):
    out = subprocess.run([sys.executable, '-c', cod], cwd=str(RAIZ), env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- (i) paridad sin variables V14
_PARIDAD = r'''
import json, sys
from v13 import evaluar as E13
from v14r import evaluar as E13b, escudo as ES, percepcion as PE, nominal as NO, params as PR
assert (ES.PISTA, PE.ESTR, NO.CAUTELA, NO.T_INV, PR.ALFA_CFG, NO.TIPO, NO.DIR) == ('orig', 'orig', 'orig', 1.0, 'orig', 'orig', 'orig')
s, tipo = int(sys.argv[1]), sys.argv[2]
K = ('contacto', 't_fin', 'holgura_min', 'J_sigma', 'exito', 'T_llegada')
out = {}
for nom, E in (('v13', E13), ('v14r', E13b)):
    m = E._uno((None, 'mov', 'B1', 'mezcla', s, tipo))
    out[nom] = {k: m[k] for k in K}
print(json.dumps(out))
'''


@pytest.mark.skip(reason='v14r: márgenes a la mitad -> ya no hay paridad con v13 (adrede)')
def test_paridad_sin_variables_con_v13():
    env = _env(V13B_PISTA='orig', V13B_ESTR='orig')
    procs = []
    for s in range(130_900_300, 130_900_304):
        tipo = 'simetrico' if s < 130_900_302 else 'heterogeneo'
        procs.append((s, subprocess.Popen([sys.executable, '-c', _PARIDAD, str(s), tipo], cwd=str(RAIZ), env=env,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)))
    for s, p in procs:
        so, se = p.communicate(timeout=600)
        assert p.returncode == 0, se[-3000:]
        r = json.loads(so.strip().splitlines()[-1])
        a, b = r['v13'], r['v14r']
        for k in ('contacto', 't_fin', 'holgura_min', 'J_sigma'):
            assert a[k] == b[k], (s, k, a, b)
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), (s, a, b)


# ---------------------------------------------------------------- (ii) V13B_CAUTELA
_CAUTELA = r'''
import json, math
import numpy as np
from v14r import nominal as NO, params as PR, entorno as EN
c = NO.CAUTELA
r0, r1 = NO.cautela_efectiva(0.0), NO.cautela_efectiva(1.0)
rm, rx = NO.cautela_efectiva(-0.5), NO.cautela_efectiva(1.5)
# resolver usa cautela_efectiva: una pista NO móvil a 1.0 m delante con v_max alto -> la cota b = (d − 2R_B − C0)/divisor
bs = {}
for a in (0.0, 1.0):
    n = NO.N13(5.0, alpha_fija=a)
    per = dict(pistas=[dict(id=1, x=1.0, y=0.0, vx=0.0, vy=0.0, vxs=0.0, vys=0.0, movil=False)], sectores=np.full(36, 10.0))
    n.preparar(0.0, per, 3.0, 0.0, 0.0)
    n.resolver(a)
    bs[a] = float(n.P[0, 0])
# un episodio con α fija 0 y otro con 1 (los dos agentes de guion de N13 con esa α)
eps = {}
for a in (0.0, 1.0):
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', modo='nominal'), 130_900_400)
    ep.reset()
    for n in ep.n13:
        n.alpha_fija = a
        n.alpha = a
    while True:
        o, r, term, trunc, info = ep.step()
        if term or trunc:
            break
    eps[a] = dict(t_fin=info['metricas']['t_fin'], contacto=info['metricas']['contacto'])
print(json.dumps(dict(c=c, r0=r0, r1=r1, rm=rm, rx=rx, bs=bs, eps=eps, R_B=PR.R_B, C0=PR.C0, TAU_D=PR.TAU_D, TAU_S=PR.TAU_S)))
'''


def test_cautela_lo_hi_y_episodios():
    r = _py(_CAUTELA, _env(V13B_CAUTELA='0.05,0.25,0.5,1.5,0.5,1.5'))
    assert r['c'] == [0.05, 0.25, 0.5, 1.5, 0.5, 1.5]
    RB, TD, TS = r['R_B'], r['TAU_D'], r['TAU_S']
    assert abs(r['r0'][0] - (2 * RB + 0.05)) < 1e-12 and abs(r['r0'][1] - 0.5 * TD) < 1e-12 and abs(r['r0'][2] - 0.5 * TS) < 1e-12
    assert abs(r['r1'][0] - (2 * RB + 0.25)) < 1e-12 and abs(r['r1'][1] - 1.5 * TD) < 1e-12 and abs(r['r1'][2] - 1.5 * TS) < 1e-12
    assert r['rm'] == r['r0'] and r['rx'] == r['r1']               # α recortado a [0, 1]
    d = 1.0 - 2 * r['R_B'] - r['C0']
    assert abs(r['bs']['0.0'] - d / (0.5 * TS)) < 1e-12 and abs(r['bs']['1.0'] - d / (1.5 * TS)) < 1e-12
    assert set(r['eps']) == {'0.0', '1.0'}
    assert r['r0'][3] == 1.0 and r['r1'][3] == 1.0                 # con seis números h = 1


_RAPIDEZ = r'''
import json
from v14r import nominal as NO, entorno as EN
h = [NO.cautela_efectiva(a)[3] for a in (0.0, 1.0, -1.0, 2.0)]
vmx = {}
for a in (0.0, 1.0):
    ep = EN.Episodio(EN.CfgEpisodio(estrato='nominal', modo='nominal'), 130_900_410)
    ep.reset()
    for n in ep.n13:
        n.alpha_fija = a
        n.alpha = a
    m = 0.0
    while True:
        o, r, term, trunc, info = ep.step()
        m = max(m, float(ep.uN[:, 0].max()))
        if term or trunc:
            break
    vmx[a] = m
print(json.dumps(dict(h=h, vmx=vmx, v_max=float(ep.v_max))))
'''


def test_cautela_8_rapidez_de_crucero():
    r = _py(_RAPIDEZ, _env(V13B_CAUTELA='0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.5'))
    assert r['h'] == [1.0, 0.5, 1.0, 0.5]
    vm = r['v_max']
    assert r['vmx']['1.0'] <= 0.5 * vm + 1e-9, r
    assert r['vmx']['0.0'] >= 0.9 * vm, r
    for mal in ('0.1,0.2,1,1,1,1,0,1', '0.1,0.2,1,1,1,1,1,1.2', '0.1,0.2,1,1,1,1,1'):
        p = subprocess.run([sys.executable, '-c', 'import v14r.nominal'], cwd=str(RAIZ), env=_env(V13B_CAUTELA=mal),
                           capture_output=True, text=True)
        assert p.returncode != 0 and 'V13B_CAUTELA' in p.stderr


def test_cautela_orig_y_valor_invalido():
    r = _py('import json; from v14r import nominal as NO, params as PR; '
            'print(json.dumps([NO.CAUTELA, NO.cautela_efectiva(0.3), 2*PR.R_B+PR.M_ORCA, PR.TAU_D, PR.TAU_S, 1.0]))', _env())
    assert r[0] == 'orig' and r[1] == r[2:]
    for mal in ('1,2,3', 'a,b,c,d,e,f', '0.1,0.2,0,1,1,1'):
        p = subprocess.run([sys.executable, '-c', 'import v14r.nominal'], cwd=str(RAIZ), env=_env(V13B_CAUTELA=mal),
                           capture_output=True, text=True)
        assert p.returncode != 0 and 'V13B_CAUTELA' in p.stderr


# ---------------------------------------------------------------- (iii) V13B_T_INV
def test_t_inv():
    assert _py('import json; from v14r import nominal as NO; print(json.dumps(NO.T_INV))', _env(V13B_T_INV='3')) == 3.0
    assert _py('import json; from v14r import nominal as NO; print(json.dumps(NO.T_INV))', _env()) == 1.0
    p = subprocess.run([sys.executable, '-c', 'import v14r.nominal'], cwd=str(RAIZ), env=_env(V13B_T_INV='-1'),
                       capture_output=True, text=True)
    assert p.returncode != 0 and 'V13B_T_INV' in p.stderr


# ---------------------------------------------------------------- (iv) V13B_ALFA
_ALFA = r'''
import json
import numpy as np
from v14r import nominal as NO, params as PR
out = dict(cfg=PR.ALFA_CFG, lim=[PR.ALFA_MIN, PR.ALFA_MAX, PR.ALFA_AMP],
           a=[PR.alpha_de_sigma(0.5), PR.alpha_de_sigma(1.0), PR.alpha_de_sigma(0.0)],
           guion=[PR.alfa_guion('asertivo'), PR.alfa_guion('timido'), PR.alfa_guion('quieto')])
# alfa_siguiente: objetivo recortado; partiendo de α = 1 (resp. 0) con a = +1 (resp. −1) se llega a 1 (resp. 0) y no se pasa
per = dict(pistas=[], sectores=np.full(36, 3.0))
fin = []
for a_acc, a0 in ((1.0, 0.5), (-1.0, 0.5)):
    n = NO.N13(0.3, sigma=0.5)
    n.alpha = a0
    for k in range(30):
        n.preparar(k * 0.1, per, 2.0, 0.0, 0.2)
        n.alpha = n.alfa_siguiente(a_acc)
    fin.append(n.alpha)
out['fin'] = fin
out['ini'] = [NO.N13(0.3, sigma=s).alpha for s in (0.0, 1.0)]
print(json.dumps(out))
'''


def test_alfa():
    r = _py(_ALFA, _env(V13B_ALFA='0.5,0.5,0.5'))
    assert r['cfg'] == [0.5, 0.5, 0.5] and r['lim'] == [0.0, 1.0, 0.5]
    assert r['a'] == [0.5, 0.25, 0.75]
    assert abs(r['fin'][0] - 1.0) < 1e-12 and abs(r['fin'][1] - 0.0) < 1e-12
    assert r['ini'] == [0.75, 0.25]
    assert abs(r['guion'][0] - 0.1) < 1e-12 and r['guion'][1] == 1.0 and r['guion'][2] is None
    # recorte del α inicial con valores fuera de [0, 1]
    r = _py(_ALFA, _env(V13B_ALFA='0.9,2.0,1.0'))
    assert r['ini'] == [1.0, 0.0]
    # orig
    r = _py(_ALFA, _env())
    assert r['cfg'] == 'orig' and r['lim'] == [0.5, 1.5, 0.5] and r['a'] == [1.0, 0.5, 1.5] and r['guion'] == [0.5, 1.5, None]
    assert abs(r['fin'][0] - 1.5) < 1e-12 and abs(r['fin'][1] - 0.5) < 1e-12
    p = subprocess.run([sys.executable, '-c', 'import v14r.params'], cwd=str(RAIZ), env=_env(V13B_ALFA='0.5,0.5'),
                       capture_output=True, text=True)
    assert p.returncode != 0 and 'V13B_ALFA' in p.stderr


# ---------------------------------------------------------------- F1 (V13B_TIPO) y F3 (V13B_DIR)
_F1 = r'''
import json
import numpy as np
from v14r import nominal as NO
def pista(x, movil, vx=-0.2):
    return dict(id=7, x=x, y=0.0, vx=vx if movil else 0.0, vy=0.0, vxs=vx if movil else 0.0, vys=0.0, movil=movil, conf=True)
sec = np.full(36, 10.0)
n = NO.N13(0.3)
out = []
seq = [([pista(0.9, True)], 0.0), ([pista(0.6, False)], 0.1), ([pista(0.6, False)], 0.2), ([], 0.3), ([pista(0.6, False)], 0.4)]
for pis, t in seq:
    n.preparar(t, dict(pistas=pis, sectores=sec), 3.0, 0.0, 0.1)
    v, w, inf = n.resolver(1.0)
    n.comprometer(1.0, inf['vH'], w)
    out.append([inf['n_duras'], inf['n_blandas'], sorted(n.enc)])
print(json.dumps(dict(tipo=NO.TIPO, out=out)))
'''


def test_f1_pista_que_pierde_la_marca_sigue_blanda():
    r = _py(_F1, _env(V13B_TIPO='enc'))
    assert r['tipo'] == 'enc'
    o = r['out']
    assert o[0][:2] == [0, 1] and o[0][2] == [7]                    # móvil: blanda, encuentro abierto
    assert o[1][:2] == [0, 1] and o[2][:2] == [0, 1]                # pierde la marca: sigue blanda, no dura
    assert o[3][2] == []                                            # desaparece: fin del encuentro
    assert o[4][:2] == [1, 0]                                       # reaparece no móvil sin encuentro: disco duro
    r = _py(_F1, _env())
    assert r['tipo'] == 'orig' and r['out'][1][:2] == [1, 0]        # orig: disco duro en cuanto pierde la marca


_F3 = r'''
import json, math
import numpy as np
from v14r import nominal as NO
per = dict(pistas=[dict(id=1, x=1.0, y=0.5, vx=0.0, vy=0.0, vxs=0.0, vys=0.0, movil=False, conf=True)], sectores=np.full(36, 10.0))
n = NO.N13(0.3)
def tick(t, vh, dth=0.0):
    n.preparar(t, per, 3.0, 0.0, 0.1, dth)
    info = {}
    vx, vy = n._dir_salida(vh[0], vh[1], 0, info)
    n.comprometer(1.0, vh, 0.0)
    return [math.degrees(math.atan2(vy, vx)), math.hypot(vx, vy), n.phi_c is not None and math.degrees(n.phi_c)]
r = [tick(0.0, (0.2, 0.0))]
for k in range(1, 13):
    r.append(tick(round(0.1 * k, 10), (0.0, 0.2)))                  # salto de 90°
g = math.radians(30.0)
r.append(tick(1.3, (0.2 * math.cos(math.pi / 2 + g), 0.2 * math.sin(math.pi / 2 + g))))   # salto de 30° (< θ0)
# giro propio: φ_c se compensa con dth
r.append(tick(1.4, (0.2 * math.cos(math.pi / 2 + g), 0.2 * math.sin(math.pi / 2 + g)), dth=math.radians(10.0)))
# proyección sobre una restricción dura: semiplano v_x <= 0.05 (normal +x, b = 0.05)
n.P[0] = (0.05, 0.0); n.D[0] = (0.0, 1.0)
n.phi_c, n.cand = 0.0, None
n.preparar(1.5, per, 3.0, 0.0, 0.1)
vx, vy = n._dir_salida(0.0, 0.2, 1, {})
print(json.dumps(dict(dir=[math.degrees(NO.DIR[0]), NO.DIR[1]], r=r, proy=[vx, vy])))
'''


def test_f3_compromiso_de_direccion():
    r = _py(_F3, _env(V13B_DIR='45,1.0'))
    assert abs(r['dir'][0] - 45) < 1e-9 and r['dir'][1] == 1.0
    o = r['r']
    assert abs(o[0][0]) < 1e-9 and abs(o[0][2]) < 1e-9
    for k in range(1, 11):                                          # t = 0.1 … 1.0: candidato de 90° retenido (< T_c)
        assert abs(o[k][0]) < 1e-9 and abs(o[k][1] - 0.2) < 1e-12 and abs(o[k][2]) < 1e-9, (k, o[k])
    assert abs(o[11][0] - 90) < 1e-9 and abs(o[11][2] - 90) < 1e-9   # t = 1.1: lleva T_c = 1 s -> se adopta
    assert abs(o[13][0] - 120) < 1e-9 and abs(o[13][2] - 120) < 1e-9  # salto de 30°: al instante
    assert abs(o[14][0] - 120) < 1e-9 and abs(o[14][2] - 120) < 1e-9  # mismo v_H con giro propio de 10°: |φ − φ_c| = 10° -> sigue
    assert abs(r['proy'][0] - 0.05) < 1e-12 and abs(r['proy'][1]) < 1e-12     # módulo reducido hasta v_x = 0.05


_EP = r'''
import json
from v14r import entorno as EN, nominal as NO
ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='nominal'), 130_900_510)
ep.reset()
k = 0
while k < 1500:
    o, r, term, trunc, info = ep.step()
    k += 1
    if term or trunc:
        break
print(json.dumps(dict(tipo=NO.TIPO, dir=NO.DIR, k=k)))
'''


def test_episodios_f1_f3():
    for kw in (dict(V13B_TIPO='enc'), dict(V13B_DIR='45,1.0'), dict(V13B_TIPO='enc', V13B_DIR='45,1.0')):
        r = _py(_EP, _env(**kw))
        assert r['k'] > 0 and r['tipo'] == kw.get('V13B_TIPO', 'orig')
    for k, mal in (('V13B_TIPO', 'x'), ('V13B_DIR', '45'), ('V13B_DIR', '200,1')):
        p = subprocess.run([sys.executable, '-c', 'import v14r.nominal'], cwd=str(RAIZ), env=_env(**{k: mal}),
                           capture_output=True, text=True)
        assert p.returncode != 0 and k in p.stderr


# ---------------------------------------------------------------- V14: perfil, protocolo, métricas α, respuesta_socio, B1 en 'alfa'
_PERFIL = r'''
import json
from v14r import perfil as PF, escudo as ES, percepcion as PE, nominal as NO, params as PR
print(json.dumps(dict(R=PF.RESUMEN, ef=[ES.PISTA, PE.ESTR, NO.CAUTELA, PR.ALFA_CFG, NO.T_INV, PR.T_NH, NO.TIPO, NO.DIR])))
'''


def test_perfil_v14_y_explicitas():
    r = _py(_PERFIL, _env(V13B_PERFIL='v14'))
    assert r['R']['V13B_PERFIL'] == 'v14'
    assert r['ef'] == ['radial', 'r2', [0.01, 0.175, 0.35, 2.0, 0.35, 2.0, 1.0, 0.85], [0.5, 0.5, 0.5], 3.0, 1.4, 'orig', 'orig']
    r = _py(_PERFIL, _env(V13B_PERFIL='v14', V13B_T_NH='0.7', V13B_PISTA='segmento', V13B_ALFA='orig'))
    assert r['ef'][:2] == ['segmento', 'r2'] and r['ef'][3] == 'orig' and r['ef'][4] == 3.0 and r['ef'][5] == 0.7
    assert r['R']['V13B_T_NH'] == '0.7'
    r = _py(_PERFIL, _env())
    assert r['R']['V13B_PERFIL'] == 'orig' and r['ef'] == ['segmento', 'r2', 'orig', 'orig', 1.0, 0.7, 'orig', 'orig']
    p = subprocess.run([sys.executable, '-c', 'import v14r.params'], cwd=str(RAIZ), env=_env(V13B_PERFIL='v15'),
                       capture_output=True, text=True)
    assert p.returncode != 0 and 'V13B_PERFIL' in p.stderr


def test_protocolo_v14_perfil(tmp_path):
    ruta = tmp_path / 'protocol.json'
    cod = ('import json, sys; from v14r import protocolo as PT; d = PT.congelar(dict(pasos_A=1), sys.argv[1]); PT.verificar(sys.argv[1]); '
           'print(json.dumps(d["perfil"]))')
    out = subprocess.run([sys.executable, '-c', cod, str(ruta)], cwd=str(RAIZ), env=_env(V13B_PERFIL='v14'), capture_output=True,
                         text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout.splitlines()[-1])['V13B_PERFIL'] == 'v14'
    ver = 'import sys; from v14r import protocolo as PT; PT.verificar(sys.argv[1])'
    for env in (_env(V13B_PERFIL='v14'),):
        assert subprocess.run([sys.executable, '-c', ver, str(ruta)], cwd=str(RAIZ), env=env).returncode == 0
    for env in (_env(), _env(V13B_PERFIL='v14', V13B_T_INV='1.0')):
        p = subprocess.run([sys.executable, '-c', ver, str(ruta)], cwd=str(RAIZ), env=env, capture_output=True, text=True)
        assert p.returncode != 0 and 'perfil' in p.stderr


def test_trabajador_aborta_si_el_perfil_difiere():
    import pytest
    from v14r import mappo as MP
    from v14r import perfil as PF
    MP._ini_trabajador(PF.RESUMEN)
    with pytest.raises(RuntimeError):
        MP._ini_trabajador(dict(PF.RESUMEN, V13B_T_INV='9'))


_METR = r'''
import json
from v14r import entorno as EN
ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='nominal', guiones=None), 130_900_600)
ep.reset()
N = ep.N
ep = EN.Episodio(EN.CfgEpisodio(estrato='mezcla', modo='nominal', guiones=tuple(['timido'] + [None] * (N - 1))), 130_900_600)
ep.reset()
for _ in range(300):
    o, r, te, tr, info = ep.step()
    if te or tr:
        break
m = ep.metricas()
print(json.dumps(dict(N=N, a=m['alfa_media'], s=m['alfa_std'], g=m['guiones'])))
'''


def test_metricas_alfa():
    r = _py(_METR, _env(V13B_PERFIL='v14'))
    N = r['N']
    assert len(r['a']) == N and len(r['s']) == N and r['g'] == ['timido'] + [None] * (N - 1)
    assert r['a'][0] == 1.0 and r['s'][0] == 0.0                   # tímido: α fija 1 en el perfil v14
    assert all(0.0 <= a <= 1.0 for a in r['a']) and all(s >= 0.0 for s in r['s'])


_SOCIO = r'''
import json
from v14r import evaluar as EV
r = EV.respuesta_socio(None, 'alfa', [130_900_700, 130_900_701], 'mezcla', procesos=4, n_boot=200)
print(json.dumps(r, default=float))
'''


def test_respuesta_socio():
    r = _py(_SOCIO, _env(V13B_PERFIL='v14'))
    assert r['n'] == 2 and len(r['por_episodio']) == 2
    assert 0.0 <= r['alfa_con_asertivo'] <= 1.0 and 0.0 <= r['alfa_con_timido'] <= 1.0
    assert 'ic' in r['diferencia_asertivo_menos_timido']


_B1_ALFA = r'''
import json
from v14r import evaluar as EV, mappo as MP, red as RD, entorno as EN
out = []
for s, tipo in ((130_900_800, 'simetrico'), (130_900_801, 'heterogeneo')):
    b1 = EV._uno((None, 'alfa', 'B1', 'mezcla', s, tipo))
    N = b1['N']
    sig = EV.sigmas_de(s, N, tipo)
    cfg = MP.CfgEntreno(modelo='alfa', estrato='mezcla', p_guion=0.0)
    for etapa in ('A', 'B'):
        _, m = MP.episodio(RD.Actor(1), cfg, s, determinista=True, guiones=[None] * N, sigmas=sig, modo='alfa', etapa=etapa)
        K = [k for k in b1 if k not in ('sigmas', 'semilla', 'retorno_medio', 'pasos_agente')]
        out.append([json.dumps({k: b1[k] for k in K}, sort_keys=True, default=str) ==
                    json.dumps({k: m[k] for k in K}, sort_keys=True, default=str), b1['t_fin'], m['t_fin']])
print(json.dumps(out))
'''


def test_v14_politica_inicial_igual_a_B1_en_modo_alfa():
    r = _py(_B1_ALFA, _env(V13B_PERFIL='v14'))
    assert all(x[0] for x in r), r
