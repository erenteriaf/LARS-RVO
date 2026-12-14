"""Corrección D5′ de BB-PSO tras la auditoría (findings §AAAAAA-110, prerregistrado antes de correr).
D5 original metía en O (costo ec. 13) TODAS las pistas del LIDAR (cajas, fantasmas, robots quietos); el artículo no tiene obstáculos
estáticos (§3.2) y O son los otros agentes. D5′: O = sólo vecinos móviles; lo quieto y las paredes sólo en el RAV (CfgBBPSO.O_moviles).
Pasos (4 procesos: la máquina entrena V15 en paralelo):
  1. comparación 200 ep. (banco 130 980 000, el de comparar_sim) de BB-PSO + D8 literal con D5′ (α 2, β 3: cuerpo del artículo, §4.1);
  2. ídem con α 4, β 2 (los pesos que dice el RESUMEN del artículo; contingencia hasta que el profesor aclare);
  3. rejilla por etapas del artículo con D5′ (mismo procedimiento y banco de ajuste que §93; resultado en ajuste.json['bbpso_dd_Omov']);
  4. comparación 200 ep. del ganador (reajustado D5′).
Escribe resultados/correccion_d5.json. Uso (desde theory_sim): .venv-rl/bin/python -u -m comparadores.correccion_d5 [procesos]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from comparadores import ajuste as AJ, sim_swan as SW  # noqa: E402

BANCO = 130_980_000
N = 200
SALIDA = RAIZ / 'comparadores' / 'resultados' / 'correccion_d5.json'
LIT = dict(d_safe=2.1, T_nh=0.35, eps_max=0.10, O_moviles=True)


def comparar(ex, kw):
    M = list(ex.map(SW._episodio, [('bbpso_dd', BANCO + k, k % 2 == 1, kw) for k in range(N)], chunksize=1))
    r = dict(SW.resumen(M), kw=kw)
    r['robots_llegan'] = float(sum(t is not None for m in M for t in m['T_llegada']) / sum(len(m['T_llegada']) for m in M))
    return r, M


def main(procesos=4):
    R = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    with ProcessPoolExecutor(procesos, initializer=SW._ini, initargs=(True,)) as ex:
        for nombre, kw in (('literal_D5p', LIT), ('literal_D5p_a4b2', dict(LIT, alfa=4.0, beta=2.0))):
            if nombre not in R:
                R[nombre], _ = comparar(ex, kw)
                SALIDA.write_text(json.dumps(R, indent=1, default=float))
            print(nombre, json.dumps({k: v for k, v in R[nombre].items()}, default=float), flush=True)
        A = AJ.cargar()
        o = A['orca']['mejor']['kw']
        mejor = AJ.rejilla_bbpso(ex, A, o['T'], o['eps_max'], clave='bbpso_dd_Omov', extra={'O_moviles': True})
        print('rejilla D5′ mejor', json.dumps(mejor, default=float), flush=True)
        if 'reajustado_D5p' not in R:
            R['reajustado_D5p'], _ = comparar(ex, dict(mejor['kw']))
            SALIDA.write_text(json.dumps(R, indent=1, default=float))
        print('reajustado_D5p', json.dumps(R['reajustado_D5p'], default=float), flush=True)
    print('FIN', flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
