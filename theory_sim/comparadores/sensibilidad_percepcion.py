"""Sensibilidad «percepción perfecta de los robots» (findings §AAAAAA-118, prerregistrada antes de correr). MISMOS 200 episodios del banco
130 980 000 + k que comparar_sim / correccion_d5, mismo código; cambia SÓLO, dentro de cada proceso de simulación, la lista de pistas
que recibe cada controlador (comparador o N13 de V14 nominal):
  oráculo  pistas = los OTROS robots del episodio con su pose y velocidad VERDADERAS (planta.q, planta.twist) en el marco del cuerpo
           del observador; recíproca (`movil`) = robot activo que no ha llegado; pasiva (v verdadera ≈ 0) = robot que llegó o robot
           quieto del escenario; sin fantasmas ni pistas de objetos (las cajas y paredes siguen llegando como `estructura` del LIDAR).
Es lo que suponen los artículos (estado exacto de los demás agentes). En el físico NO es posible (sólo LIDAR; sin comunicación entre
robots): es una medida de cuánto pierde cada método por la percepción común, no una alternativa.
Escribe comparadores/resultados/sensibilidad_percepcion.json. Uso (desde theory_sim):
  .venv-rl/bin/python -u -m comparadores.sensibilidad_percepcion [procesos]
"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from comparadores import sim_swan as SW  # noqa: E402

BANCO = 130_980_000
N = 200
SALIDA = RAIZ / 'comparadores' / 'resultados' / 'sensibilidad_percepcion_v2.json'   # v1 (defecto, §119): ..._v1.json
_EP = [None]
MOVIL = ['activo']          # 'activo' (prerregistrado §118: recíproco = activo y no llegó) | 'real' (§119)
V_MOV, T_MOV_HOLD = 0.04, 3.0  # v13b/percepcion.py


def pistas_oraculo(ep, i):
    qi = ep.planta.q[i]
    ci, si = math.cos(qi[2]), math.sin(qi[2])
    out = []
    for j in range(ep.n_rob):
        if j == i:
            continue
        qj = ep.planta.q[j]
        v, _ = ep.planta.twist(j)
        vwx, vwy = v * math.cos(qj[2]), v * math.sin(qj[2])
        dx, dy = qj[0] - qi[0], qj[1] - qi[1]
        rx, ry = ci * dx + si * dy, -si * dx + ci * dy
        rvx, rvy = ci * vwx + si * vwy, -si * vwx + ci * vwy
        llego = getattr(ep, 'llego', None)
        activo = j < ep.N and ep.guion[j] not in ('quieto', 'ciego') and not (llego is not None and bool(llego[j]))
        if MOVIL[0] == 'real':
            # [§119, exploratorio] contraparte VERDADERA de la bandera del rastreador: se movió (|v| > V_MOV) en los últimos T_MOV_HOLD s
            tm = ep.__dict__.setdefault('_t_mov_oraculo', {})
            if abs(v) > V_MOV:
                tm[j] = ep.t
            activo = j in tm and ep.t - tm[j] <= T_MOV_HOLD
        out.append(dict(id=10_000 + j, x=rx, y=ry, vx=rvx, vy=rvy, vxs=rvx, vys=rvy, edad=10.0, frac=1.0, movil=activo, conf=True,
                        _src=j, dt_ext=0.0, t_med=0.0))
    return out


def _parchear():
    """v2 (§AAAAAA-119): el oráculo entra en la FUENTE, `Percepcion.salida` de cada robot, para que TODOS los consumidores de
    `ep.per[i]` (controlador, escudo de V14, métricas) vean las mismas pistas; ordenadas por distancia como el rastreador."""
    from v14r import entorno as EN
    from v14r import percepcion as PE

    reset0 = EN.Episodio.reset

    def reset(self, *a, **k):
        _EP[0] = self
        return reset0(self, *a, **k)
    EN.Episodio.reset = reset

    pe_init0 = PE.Percepcion.__init__
    cuenta = {'k': 0, 'ep': None}

    def pe_init(self, *a, **k):
        pe_init0(self, *a, **k)
        ep = _EP[0]
        if cuenta['ep'] is not ep:
            cuenta['ep'], cuenta['k'] = ep, 0
        self._i_oraculo = cuenta['k']
        cuenta['k'] += 1
    PE.Percepcion.__init__ = pe_init
    salida0 = PE.Percepcion.salida

    def salida(self, t, odom):
        out = salida0(self, t, odom)
        ps = pistas_oraculo(_EP[0], self._i_oraculo)
        ps.sort(key=lambda d: d['x'] * d['x'] + d['y'] * d['y'])
        out['pistas'], out['tentativas'] = ps, []
        return out
    PE.Percepcion.salida = salida


def _ini(puro, movil='activo'):
    MOVIL[0] = movil
    SW._ini(puro)
    _parchear()


def correr(metodo, kw, procesos, movil='activo'):
    puro = metodo != 'v14_nominal'
    with ProcessPoolExecutor(procesos, initializer=_ini, initargs=(puro, movil)) as ex:
        args = [(metodo, BANCO + k, k % 2 == 1, kw) if puro else (metodo, BANCO + k, k % 2 == 1) for k in range(N)]
        M = list(ex.map(SW._episodio, args, chunksize=1))
    r = dict(SW.resumen(M), kw=kw, variante='oraculo_v2_fuente', movil=movil)
    r['robots_llegan'] = float(sum(t is not None for m in M for t in m['T_llegada']) / sum(len(m['T_llegada']) for m in M))
    return r


def main(procesos=4):
    from comparadores import configs as CF
    R = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    base = [('ORCAL', 'orca', {}), ('AVOCADOL', 'avocado', {}), ('V14nominal', 'v14_nominal', {}),
            ('BBPSOL', 'bbpso_dd', dict(CF.CONFIGS['literal']['bbpso']))]
    brazos = [(f'{n}_oraculo_{mv}', m, kw, mv) for mv in ('real', 'activo') for n, m, kw in base]
    for nombre, metodo, kw, mv in brazos:
        if nombre in R:
            continue
        R[nombre] = correr(metodo, kw, procesos, mv)
        SALIDA.write_text(json.dumps(R, indent=1, default=float))
        print(nombre, json.dumps({k: v for k, v in R[nombre].items() if k in ('exito', 'contacto', 'contacto_robot', 'contacto_estructura',
                                                                              'timeout', 'inversiones_por_min', 'robots_llegan', 'ms_por_tick')}),
              flush=True)
    print('FIN', flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
