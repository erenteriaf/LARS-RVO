"""[v15, 2026-11-27] Serie física de V15 en la arena (pedido del usuario: «al igual que el otro día con V14 … varía geometría y
posiciones iniciales»). Escenas generadas con LOS MISMOS generadores del entrenamiento (v15.mundo.generar_escena: formaciones de la GUI
y familias de V14), N = 3 robots (r1, r3, r4; r2 deshabilitado) o N = 2 + el tercero como robot QUIETO (fuera del mapa: «desconocido»).
Filtro físico: inicios, metas y quieto a ≥ 0.40 m de los puntos del mapa real (paredes + tablas de las esquinas), inicios separados
≥ 0.70 m, metas ≥ 0.60 m. Sorteo fijo default_rng(20261127). σ: N = 3 → permutación de (1, 0.5, 0) (salvo la escena de σ iguales);
N = 2 → (1, 0). El convoy de la GUI (3.2 m) no cabe en la arena real: S05 = intercambio de la GUI con N = 2 + quieto. Brazos pareados por escena: V15-α aprendida y B1h (nominal + regla a mano), orden sorteado.

Uso (desde theory_sim):  .venv-rl/bin/python despliegue_v15/serie_20261127.py   → escribe despliegue_v15/planes/serie27/*.json + tabla
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from v15 import mundo as MU  # noqa: E402

SEMILLA = 20261127
ROBOTS = (1, 3, 4)
MAPA = AQUI.parent / 'arena_loc' / 'mapa_arena_20261119b.npz'
D_MAPA, D_INI, D_MET, D_QUIETO = 0.40, 0.70, 0.60, 0.70
# (nombre, familia, N, σ iguales)
ESCENAS = [('S01', 'gui_intercambio', 3, False), ('S02', 'gui_frontal', 3, False), ('S03', 'gui_cruce', 3, False),
           ('S04', 'gui_rotacion', 3, False), ('S05', 'gui_intercambio', 2, False), ('S06', 'circulo', 3, False),
           ('S07', 'circulo', 3, True), ('S08', 'frontal', 2, False), ('S09', 'cruce', 2, False), ('S10', 'angulo', 2, False),
           ('S11', 'intercambio', 2, False)]
SALIDA = AQUI / 'planes' / 'serie27'
# [2026-11-27 ~19:15] r2 vuelve a estar disponible (pedido del usuario tras la primera corrida): serie «b» con 4 robots, N = 4 o N = 3 + el
# cuarto QUIETO; σ N = 4 → permutación de (1, 0.67, 0.33, 0). S01 (3 robots, V15) queda como corrida piloto.
SERIES = {
    'a': dict(semilla=SEMILLA, robots=ROBOTS, escenas=ESCENAS, salida=SALIDA),
    'b': dict(semilla=202611272, robots=(1, 2, 3, 4), salida=AQUI / 'planes' / 'serie27b',
              escenas=[('T01', 'gui_intercambio', 4, False), ('T02', 'gui_frontal', 4, False), ('T03', 'gui_cruce', 4, False),
                       ('T04', 'gui_rotacion', 4, False), ('T05', 'circulo', 4, False), ('T06', 'circulo', 4, True),
                       ('T07', 'gui_intercambio', 3, False), ('T08', 'gui_frontal', 3, False), ('T09', 'gui_rotacion', 3, False),
                       ('T10', 'circulo', 3, False)]),
    # [2026-11-27 ~19:45] el usuario: «utiliza experimentos que obliguen la intersección … tenían tanto espacio que sólo fueron recto».
    # Series «c» (4 robots) y «c3» (3 robots, por si r2 no queda): sólo familias que cruzan el centro y FILTRO DE CONFLICTO forzado:
    # con trayectorias rectas a 0.185 m/s desde el arranque común, CADA robot móvil pasa a < 0.35 m (centros) de otro en el mismo instante.
    'c': dict(semilla=202611273, robots=(1, 2, 3, 4), salida=AQUI / 'planes' / 'serie27c', forzar=True,
              escenas=[('U01', 'gui_intercambio', 4, False), ('U02', 'gui_cruce', 4, False), ('U03', 'circulo', 4, False),
                       ('U04', 'gui_intercambio', 4, False), ('U05', 'gui_cruce', 4, False), ('U06', 'circulo', 4, True),
                       ('U07', 'gui_intercambio', 3, False), ('U08', 'gui_cruce', 3, False), ('U09', 'circulo', 3, False),
                       ('U10', 'gui_intercambio', 3, False)]),
    'c3': dict(semilla=202611274, robots=(1, 3, 4), salida=AQUI / 'planes' / 'serie27c3', forzar=True,
               escenas=[('V01', 'gui_intercambio', 3, False), ('V02', 'gui_cruce', 3, False), ('V03', 'circulo', 3, False),
                        ('V04', 'gui_intercambio', 3, False), ('V05', 'gui_cruce', 3, False), ('V06', 'circulo', 3, True),
                        ('V07', 'frontal', 2, False), ('V08', 'intercambio', 2, False), ('V09', 'gui_intercambio', 2, False),
                        ('V10', 'cruce', 2, False)]),
    # [2026-11-27 ~20:40] el usuario: «solo usamos v15». Serie «c2»: 11 escenas MÁS de cruce forzado (sólo V15; con U02–U10 suman 20 + U01)
    'c2': dict(semilla=202611275, robots=(1, 2, 3, 4), salida=AQUI / 'planes' / 'serie27c2', forzar=True, solo=('V15',),
               escenas=[('W01', 'gui_cruce', 4, False), ('W02', 'circulo', 4, False), ('W03', 'gui_intercambio', 4, False),
                        ('W04', 'gui_cruce', 4, False), ('W05', 'circulo', 4, False), ('W06', 'gui_intercambio', 4, False),
                        ('W07', 'circulo', 4, True), ('W08', 'gui_cruce', 3, False), ('W09', 'gui_intercambio', 3, False),
                        ('W10', 'circulo', 3, False), ('W11', 'gui_cruce', 4, False)]),
}
D_CONFLICTO, V_REF = 0.35, 0.185


def forzado(ini, met):
    """cada robot móvil tiene al menos un vecino a < D_CONFLICTO en el mismo instante con trayectorias rectas a V_REF."""
    N = len(ini)
    ts = np.arange(0.0, 25.0, 0.1)
    X = []
    for p, g in zip(ini, met):
        d = math.dist(p[:2], g)
        u = (np.asarray(g) - np.asarray(p[:2])) / max(d, 1e-9)
        s = np.minimum(ts * V_REF, d)[:, None]
        X.append(np.asarray(p[:2])[None, :] + s * u[None, :])
    tiene = [False] * N
    for i in range(N):
        for j in range(i):
            if np.min(np.hypot(*(X[i] - X[j]).T)) < D_CONFLICTO:
                tiene[i] = tiene[j] = True
    return all(tiene)


def generar(serie='a'):
    cfg = SERIES[serie]
    ROBOTS, ESCENAS = cfg['robots'], cfg['escenas']
    P = np.load(MAPA)['puntos']
    dm = lambda p: float(np.min(np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])))   # noqa: E731
    rng = np.random.default_rng(cfg['semilla'])
    out = []
    for nombre, fam, N, iguales in ESCENAS:
        for intento in range(5000):
            e = MU.generar_escena(rng, N=N, familia=fam, n_cubos=0, p_quieto=(1.0 if len(ROBOTS) - N == 1 else 0.0))
            ini, met, q = e.inicios, e.metas, e.quietos
            ini, met, q = np.asarray(ini, float), np.asarray(met, float), np.asarray(q, float).reshape(-1, 3)
            if len(q) != len(ROBOTS) - N:
                continue
            pts = [p[:2] for p in ini] + [g for g in met] + [p[:2] for p in q]
            if min(dm(p) for p in pts) < D_MAPA:
                continue
            if any(math.dist(ini[i][:2], ini[j][:2]) < D_INI for i in range(N) for j in range(i)):
                continue
            if any(math.dist(met[i], met[j]) < D_MET for i in range(N) for j in range(i)):
                continue
            if len(q) and min(math.dist(q[0][:2], p) for p in pts[:-1]) < D_QUIETO:
                continue
            if cfg.get('forzar') and not forzado(ini, met):
                continue
            break
        else:
            raise RuntimeError('sin escena factible para %s' % nombre)
        asign = [int(r) for r in rng.permutation(ROBOTS)]
        niveles = {2: [1.0, 0.0], 3: [1.0, 0.5, 0.0], 4: [1.0, 0.67, 0.33, 0.0]}[N]   # noqa: E501
        sig = [0.5] * N if iguales else [float(s) for s in rng.permutation(niveles)]
        mov = [dict(robot=asign[i], inicio=[round(float(ini[i][0]), 3), round(float(ini[i][1]), 3),
                                           round(math.degrees(float(ini[i][2])), 1)],
                    meta=[round(float(met[i][0]), 3), round(float(met[i][1]), 3)], sigma=sig[i]) for i in range(N)]
        quieto = None
        if len(q):
            quieto = dict(robot=asign[N], inicio=[round(float(q[0][0]), 3), round(float(q[0][1]), 3), round(math.degrees(float(q[0][2])), 1)])
        brazos = [str(b) for b in rng.permutation(['V15', 'B1h'])]
        out.append(dict(escena=nombre, familia=fam, N=N, sigma_iguales=iguales, moviles=mov, quieto=quieto, orden_brazos=brazos,
                        intentos=intento + 1))
    # orden de brazos EQUILIBRADO (alternado desde el sorteo de la primera escena; el sorteo por escena se conserva para no cambiar la
    # secuencia del generador) y rumbos en (−180°, 180°]
    base = out[0]['orden_brazos']
    for k, s in enumerate(out):
        s['orden_sorteado'] = s['orden_brazos']
        s['orden_brazos'] = list(base) if k % 2 == 0 else list(reversed(base))
        if cfg.get('solo'):
            s['orden_brazos'] = [x for x in s['orden_brazos'] if x in cfg['solo']]
        for m in s['moviles'] + ([s['quieto']] if s['quieto'] else []):
            m['inicio'][2] = round((m['inicio'][2] + 180.0) % 360.0 - 180.0, 1)
    return out


def escribir(serie, SALIDA=SALIDA):
    SALIDA.mkdir(parents=True, exist_ok=True)
    for s in serie:
        (SALIDA / ('%s.json' % s['escena'])).write_text(json.dumps([dict(robot=m['robot'], meta=m['meta'], sigma=m['sigma'])
                                                                    for m in s['moviles']]))
    (SALIDA / 'serie.json').write_text(json.dumps(serie, indent=1))


def tabla(serie):
    for s in serie:
        mv = '  '.join('r%d (%+.2f,%+.2f,%+4.0f°)→(%+.2f,%+.2f) σ%.1f' % ((m['robot'],) + tuple(m['inicio']) + tuple(m['meta']) + (m['sigma'],))
                       for m in s['moviles'])
        qt = '  quieto r%d (%+.2f,%+.2f)' % (s['quieto']['robot'], *s['quieto']['inicio'][:2]) if s['quieto'] else ''
        print('%s %-16s %s%s | %s' % (s['escena'], s['familia'], mv, qt, ' → '.join(s['orden_brazos'])))


if __name__ == '__main__':
    sv = sys.argv[1] if len(sys.argv) > 1 else 'a'
    S = generar(sv)
    escribir(S, SERIES[sv]['salida'])
    tabla(S)
