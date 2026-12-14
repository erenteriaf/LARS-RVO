"""Sensibilidad P_AHV (findings §AAAAAA-116, prerregistrada antes de correr). MISMOS 200 episodios del banco 130 980 000 + k y el mismo
código que comparar_sim / correccion_d5, cambiando SÓLO, dentro de cada proceso de simulación (ningún archivo se modifica):
  poligono   P_AHV = polígono convexo inscrito en S_AHV (comparadores/pahv_poligono.py) en lugar del rectángulo máximo, para
             ORCA/AVOCADO (líneas duras del LP) y para la envoltura D8 de BB-PSO (filtro del RAV);
  obst_orca  (sólo con poligono) cada punto de estructura como línea ORCA con c = 1 linealizada en la velocidad actual
             (v12.orca_dd.u_vector con v_j = 0), en lugar del semiplano fijo v·n <= (‖q‖ − R)/τ_obst.
Escribe comparadores/resultados/sensibilidad_pahv.json. Uso (desde theory_sim): .venv-rl/bin/python -u -m comparadores.sensibilidad_pahv [procesos]
"""
import dataclasses
import inspect
import json
import sys
import textwrap
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from comparadores import sim_swan as SW  # noqa: E402

BANCO = 130_980_000
N = 200
SALIDA = RAIZ / 'comparadores' / 'resultados' / 'sensibilidad_pahv.json'


def _parchear(obst_orca):
    import numpy as np
    from comparadores import pahv_poligono as PP
    from comparadores.metodos import avocado_dd as AD, bbpso as BB
    from v12 import orca_dd as OD

    rect_lines_orig = OD.rect_lines

    def rect_lines(theta, rect, P, D, k0=0):
        if isinstance(rect, np.ndarray):
            return PP.lineas(theta, rect, P, D, k0)
        return rect_lines_orig(theta, rect, P, D, k0)
    OD.rect_lines = rect_lines

    def rect(self, v_max):
        k = round(v_max, 4)
        if k not in self._rect:
            wm = min(self.w_max, 0.999 * 2.0 * v_max / self.b_via)
            self._rect[k] = (PP.poligono(self.cfg.T, v_max, wm, self.b_via, self.cfg.eps_max), wm)
        return self._rect[k]
    AD.AVOCADO.rect = rect

    src = textwrap.dedent(inspect.getsource(AD.AVOCADO.elegir))
    a = 'm = 4 + len(ob) + len(vs)'
    assert a in src
    src = src.replace(a, 'm = 80 + len(ob) + len(vs)')
    if obst_orca:
        b = '''        P[k] = b * n
        D[k] = (-n[1], n[0])'''
        assert b in src
        src = src.replace(b, '''        ux_, uy_, dx_, dy_ = OD.u_vector(rel[0], rel[1], vr[0], vr[1], R_o, c.tau_obst, sit.dt)
        P[k] = (vr[0] + ux_, vr[1] + uy_)
        D[k] = (dx_, dy_)''')
    ns = dict(vars(AD))
    exec(src, ns)                                     # noqa: S102  (misma función, sólo el tamaño de P/D y, si se pide, los obstáculos)
    AD.AVOCADO.elegir = ns['elegir']

    pahv_orig = OD.pahv

    def pahv(T, v_max, w_max, b, eps_max, n=80):
        return (('poli', T, v_max, w_max, b, eps_max),)
    OD.pahv = pahv                                    # sólo lo usa ya la envoltura D8 del adaptador (AVOCADO.rect está parcheado)
    adm_orig = BB.BBPSO.admisible

    def admisible(self, sit, C, conos):
        pg = sit.poligono
        if pg is None or not (isinstance(pg[0], tuple) and pg[0][0] == 'poli'):
            return adm_orig(self, sit, C, conos)
        ok = adm_orig(self, dataclasses.replace(sit, poligono=None), C, conos)
        _, T, v_max, w_max, b, eps = pg[0]
        th = pg[1]
        V = PP.poligono(T, v_max, w_max, b, eps)
        cr, sr = np.cos(th), np.sin(th)
        X = cr * C[:, 0] + sr * C[:, 1]
        Y = -sr * C[:, 0] + cr * C[:, 1]
        return ok & PP.dentro(V, X, Y)
    BB.BBPSO.admisible = admisible
    _ = pahv_orig


def _ini(obst_orca):
    SW._ini(True)
    _parchear(obst_orca)


def correr(nombre, metodo, kw, obst_orca, procesos):
    with ProcessPoolExecutor(procesos, initializer=_ini, initargs=(obst_orca,)) as ex:
        M = list(ex.map(SW._episodio, [(metodo, BANCO + k, k % 2 == 1, kw) for k in range(N)], chunksize=1))
    r = dict(SW.resumen(M), kw=kw, variante='poligono' + ('+obst_orca' if obst_orca else ''))
    r['robots_llegan'] = float(sum(t is not None for m in M for t in m['T_llegada']) / sum(len(m['T_llegada']) for m in M))
    return r


def main(procesos=4):
    from comparadores import configs as CF
    R = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    lit_bb = dict(CF.CONFIGS['literal']['bbpso'])
    lit_bb['T_nh'] = lit_bb.get('T_nh', 0.35)
    brazos = [('ORCAL_poli', 'orca', {}, False), ('AVOCADOL_poli', 'avocado', {}, False),
              ('ORCAR_poli', 'orca', dict(CF.CONFIGS['reajustado']['orca']), False),
              ('AVOCADOR_poli', 'avocado', dict(CF.CONFIGS['reajustado']['avocado']), False),
              ('ORCAL_poli_obst', 'orca', {}, True),
              ('BBPSOL_poli', 'bbpso_dd', lit_bb, False)]
    for nombre, metodo, kw, oo in brazos:
        if nombre in R:
            continue
        R[nombre] = correr(nombre, metodo, kw, oo, procesos)
        SALIDA.write_text(json.dumps(R, indent=1, default=float))
        print(nombre, json.dumps({k: v for k, v in R[nombre].items() if k in ('exito', 'contacto', 'contacto_robot', 'contacto_estructura',
                                                                              'timeout', 'inversiones_por_min', 'robots_llegan', 'ms_por_tick')}),
              flush=True)
    print('FIN', flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
