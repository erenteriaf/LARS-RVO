"""Comparación en simulación SWAN, banco NUEVO 130 980 000 + k (no usado en el ajuste), 200 episodios pareados: cada método LITERAL y
REAJUSTADO (mejor de comparadores/resultados/ajuste.json) + V14 nominal. Prerregistro findings §AAAAAA-93 (descriptivo; elige qué
configuración va al físico junto con la literal). Escribe comparadores/resultados/comparar_sim.json.
Uso (desde theory_sim): .venv-rl/bin/python -u -m comparadores.comparar_sim [n] [procesos]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from comparadores import sim_swan as SW  # noqa: E402

BANCO = 130_980_000
LITERAL = {'orca': {}, 'avocado': {}, 'bbpso_dd': dict(d_safe=2.1, T_nh=0.35, eps_max=0.10)}


def main(n=200, procesos=18):
    aj = json.loads((RAIZ / 'comparadores' / 'resultados' / 'ajuste.json').read_text())
    brazos = []
    for m in ('orca', 'avocado', 'bbpso_dd'):
        brazos.append((m + '|literal', m, LITERAL[m]))
        brazos.append((m + '|reajustado', m, aj[m]['mejor']['kw']))
    sem = [BANCO + k for k in range(n)]
    res, EP = {}, {}
    for nombre, m, kw in brazos:
        with ProcessPoolExecutor(procesos, initializer=SW._ini, initargs=(True,)) as ex:
            M = list(ex.map(SW._episodio, [(m, s, k % 2 == 1, kw) for k, s in enumerate(sem)], chunksize=1))
        EP[nombre], res[nombre] = M, dict(SW.resumen(M), kw=kw)
        print(nombre, json.dumps(res[nombre]), flush=True)
    with ProcessPoolExecutor(procesos, initializer=SW._ini, initargs=(False,)) as ex:
        M = list(ex.map(SW._episodio, [('v14_nominal', s, k % 2 == 1) for k, s in enumerate(sem)], chunksize=1))
    EP['v14_nominal'], res['v14_nominal'] = M, SW.resumen(M)
    print('v14_nominal', json.dumps(res['v14_nominal']), flush=True)
    out = RAIZ / 'comparadores' / 'resultados' / 'comparar_sim.json'
    out.write_text(json.dumps(dict(banco=BANCO, n=n, resumen=res, episodios=EP), default=float))
    print('guardado', out)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200, int(sys.argv[2]) if len(sys.argv) > 2 else 18)
