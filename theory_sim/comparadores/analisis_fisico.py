"""Análisis prerregistrado de la comparación física (comparadores/PROTOCOLO_FISICO.md §6–7). MISMO código para todos los brazos.

Entradas: directorio de la sesión (registros del lanzador `<tag>_lanzador.jsonl` y de cada robot `<tag>_rN.jsonl`), CSV de OptiTrack
(ot_difusor, columnas t_recepcion,cuadro,cuerpo,id,x,y,z,qx,qy,qz,qw,error,valido,mono) y el mapa usado (npz 'puntos', marco OptiTrack).
Calibración de los cuerpos (q_ref, desfase de rumbo): la de `analisis_arena.corrida_20261119.CAL` vía `lanzar_abordo.pose_ot` (la misma
que usa el lanzador para dar la pose inicial); si se recalibra Motive, se cambia ahí ANTES de la sesión.

Definiciones (§6): ventana de la corrida = [evento `arranque`, evento `fin`] del lanzador (reloj monótono de la laptop = columna mono).
Inicio común t0 = primer cuadro en que CUALQUIER robot se alejó > 0.05 m de su pose inicial (los métodos arman con retardos distintos
de precalentamiento; se declara). Llegada real: distancia OptiTrack a la meta ≤ 0.25 m en el último cuadro de la ventana; tiempo de
llegada = primer instante desde el cual queda ≤ 0.25 m hasta el final, menos t0. Contacto robot-robot: `v15.huella.distancia` ≤ 0
(pose OptiTrack; el centro del cuerpo de Motive se toma como el eje de la huella, declarado). Contacto con estructura: algún punto del
mapa dentro de la huella del robot. Recorrido, recta y giro: OptiTrack. Inversiones/min, parado, cómputo, periodo y rescates: registro a
bordo (`enviado` = mando realmente enviado, igual en V14 y comparadores).

Uso (desde theory_sim):
  .venv-rl/bin/python -m comparadores.analisis_fisico SESION_DIR CSV_OT MAPA_NPZ [--prefijo cmp_] [--salida archivo.json]
Las etiquetas deben seguir `cmp_B<b>_<k>_<brazo>` (bloque b, posición k); el brazo es el último campo.
"""
import argparse
import csv
import itertools
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
os.environ.setdefault('NUMBA_CACHE_DIR', str(Path(os.environ.get('TMPDIR', '/tmp')) / 'numba_analisis_fisico'))

R_LLEGADA = 0.25
MOV_INICIO = 0.05
W_INV, T_INV = 0.2, 3.0
V_PARADO = 0.02
BRAZOS = ('V14alfa', 'V14M', 'ORCAL', 'ORCAR', 'AVOCADOL', 'AVOCADOR', 'BBPSOL', 'BBPSOR', 'V15alfa', 'V15M', 'BBPSOVL')   # §5 (sin «-» ni «_»)
REFERENCIAS = ('V14alfa', 'V14M')
DUDA_HUELLA = 0.03          # |huella_min| ≤ 3 cm: el centro de Motive no está calibrado al eje -> «dudoso», se decide con el video
PEN_ESTR, N_ESTR = 0.01, 2  # contacto con estructura: penetración > 1 cm en ≥ 2 cuadros seguidos (~30 Hz)
T_ULTIMO = 1.0              # el último cuadro OptiTrack debe estar a ≤ 1 s del fin; si no, «no medible»


def leer_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


_CSV = {}


def _filas(csv_path):
    """filas válidas del CSV de OptiTrack, leídas UNA vez por archivo, ordenadas por mono."""
    if csv_path not in _CSV:
        F = []
        with open(csv_path) as f:
            for row in csv.DictReader(f):
                try:
                    if row.get('valido') == '1':
                        F.append((float(row['mono']), int(row['id']), row))
                except (KeyError, ValueError, TypeError):
                    continue
        F.sort(key=lambda z: z[0])
        _CSV[csv_path] = (np.array([z[0] for z in F]), F)
    return _CSV[csv_path]


def leer_ot(csv_path, t_ini, t_fin, cuerpos):
    """{robot: arrays (mono, x, y, rumbo)} de los cuadros válidos en [t_ini, t_fin]."""
    from despliegue_abordo.lanzar_abordo import pose_ot
    from analisis_arena.corrida_20261119 import CAL
    cuerpo_a_robot = {CAL[r][0]: r for r in cuerpos}
    S = {r: [] for r in cuerpos}
    M, F = _filas(csv_path)
    for m, i, row in F[int(np.searchsorted(M, t_ini)):int(np.searchsorted(M, t_fin, side='right'))]:
        r = cuerpo_a_robot.get(i)
        if r is not None:
            x, y, th, _ = pose_ot(row, r)
            S[r].append((m, x, y, th))
    return {r: np.array(v, float).reshape(-1, 4) for r, v in S.items()}


def a_10hz(O):
    """un cuadro cada >= 0.1 s (recorrido y giro sin acumular el ruido de 124 Hz)."""
    if not len(O):
        return O
    keep, t = [0], O[0, 0]
    for k in range(1, len(O)):
        if O[k, 0] - t >= 0.1:
            keep.append(k)
            t = O[k, 0]
    return O[keep]


def inversiones(ticks, ventana=T_INV):
    """§AAAAAA-106: |ω enviado| ≥ 0.2 con signo contrario al último giro ≥ 0.2 de hace < 3 s. ventana=inf reproduce
    metricas_corrida.py (cualquier cambio de signo entre giros ≥ 0.2)."""
    last, n, t_last = 0, 0, -math.inf
    for d in ticks:
        w = (d.get('enviado') or [0.0, 0.0])[1]
        if abs(w) >= W_INV:
            s = 1 if w > 0 else -1
            if last and s != last and d['t'] - t_last < ventana:
                n += 1
            last, t_last = s, d['t']
    return n


def contacto_estructura(Ot, mapa_kd, POLI):
    """(contacto, profundidad máxima): puntos del mapa dentro de la huella con penetración > PEN_ESTR en ≥ N_ESTR cuadros seguidos."""
    seguidos, hay, pmax = 0, False, 0.0
    n = len(POLI)
    for m, x, y, th in Ot[::4]:                        # ~30 Hz basta para un robot a ≤ 0.2 m/s
        idx = mapa_kd.query_ball_point([x, y], 0.30)
        pen = 0.0
        if idx:
            P = mapa_kd.data[idx] - (x, y)
            c, s = math.cos(th), math.sin(th)
            L = np.column_stack([c * P[:, 0] + s * P[:, 1], -s * P[:, 0] + c * P[:, 1]])
            D = np.full(len(L), np.inf)
            for i in range(n):
                a, b = POLI[i], POLI[(i + 1) % n]
                e = np.hypot(b[0] - a[0], b[1] - a[1])
                D = np.minimum(D, ((b[0] - a[0]) * (L[:, 1] - a[1]) - (b[1] - a[1]) * (L[:, 0] - a[0])) / e)   # >0 dentro (antihorario)
            if (D > 0).any():
                pen = float(D.max())
        pmax = max(pmax, pen)
        seguidos = seguidos + 1 if pen > PEN_ESTR else 0
        hay = hay or seguidos >= N_ESTR
    return hay, pmax


def analizar_corrida(ses, tag, csv_ot, mapa_kd, altos_ext=(), cuerpos_extra=()):
    from v15 import huella as HU
    L = leer_jsonl(ses / ('%s_lanzador.jsonl' % tag))
    arr = next(d for d in L if d['k'] == 'arranque')
    fin = [d for d in L if d['k'] == 'fin'][-1]
    altos = [d for d in L if d['k'] == 'alto']
    metas = {p['robot']: tuple(p['meta']) for p in arr['plan']}
    robots = sorted(metas)
    OT = leer_ot(csv_ot, arr['t'], fin['t'], robots + [r for r in cuerpos_extra if r not in metas])
    ini = {r: OT[r][0, 1:3] for r in robots if len(OT[r])}
    t0, t_mov = math.inf, {}
    for r in robots:
        if len(OT[r]):
            d = np.hypot(OT[r][:, 1] - ini[r][0], OT[r][:, 2] - ini[r][1])
            k = np.flatnonzero(d > MOV_INICIO)
            if len(k):
                t_mov[r] = OT[r][k[0], 0]
                t0 = min(t0, t_mov[r])
    altos_r = {int(a['robot']): a.get('motivo') for a in altos_ext if a.get('tag') == tag}
    res = dict(tag=tag, t0=t0, retardo_arranque={r: t_mov[r] - arr['t'] for r in t_mov}, alto_lanzador=[a.get('motivo') for a in altos],
               comandos=arr.get('comandos'), robots={})
    for r in robots:
        O = OT[r]
        T = leer_jsonl(ses / ('%s_r%d.jsonl' % (tag, r)))
        tk = [d for d in T if d.get('k') == 'tick' and d.get('estado') == 'ARMADO']
        ev = [d for d in T if d.get('k') == 'evento']
        # ALTO que NO es el fin normal («fin: duración cumplida»): manual/emergencia; FALLO: infraestructura (§9)
        alto_ev = [e.get('motivo') for e in ev if e.get('que') == 'ALTO' and not str(e.get('motivo', '')).startswith('fin:')]
        fallo_ev = [e.get('motivo') for e in ev if e.get('que') == 'FALLO']
        llego_antes = any(e.get('que') == 'LLEGO' for e in ev)       # un ALTO global del lanzador no anula una llegada previa
        alto = r in altos_r or bool(alto_ev) or (bool(altos) and not llego_antes)
        rr = dict(n_ot=int(len(O)), alto=alto, alto_motivo=altos_r.get(r) or (alto_ev[0] if alto_ev else None), fallo=fallo_ev or None)
        if len(O):
            dm = np.hypot(O[:, 1] - metas[r][0], O[:, 2] - metas[r][1])
            medible = fin['t'] - O[-1, 0] <= T_ULTIMO
            llega = bool(dm[-1] <= R_LLEGADA) and medible and not alto
            fuera = np.flatnonzero(dm > R_LLEGADA)
            t_ent = O[fuera[-1] + 1, 0] if len(fuera) else O[0, 0]
            O10 = a_10hz(O)
            largo = float(np.sum(np.hypot(np.diff(O10[:, 1]), np.diff(O10[:, 2]))))
            recta = float(math.dist(O[0, 1:3], metas[r]))
            giro = float(np.sum(np.abs(np.remainder(np.diff(O10[:, 3]) + math.pi, 2 * math.pi) - math.pi)))
            ce, pen = contacto_estructura(O, mapa_kd, HU.POLI)
            rr.update(medible=medible, llegada_real=llega, d_final=float(dm[-1]),
                      t_llegada=(t_ent - t0) if llega else None,
                      t_llegada_propio=(t_ent - t_mov[r]) if llega and r in t_mov else None,
                      recorrido_sobre_recta=largo / max(recta, 1e-6), giro_grados=math.degrees(giro),
                      contacto_estructura=ce, penetracion_estructura_max=pen)
        else:
            rr.update(medible=False, llegada_real=False)
        dur = (tk[-1]['t'] - tk[0]['t']) if len(tk) > 1 else float('nan')
        vw = np.array([abs((d.get('vw') or [0.0])[0]) for d in tk]) if tk else np.zeros(0)
        tot = [d['tiempos']['total'] for d in tk if d.get('tiempos')]
        per = [d['dt_tick'] for d in tk if d.get('dt_tick') is not None]
        ls = [d['loc_stats'] for d in T if d.get('loc_stats')]
        rr.update(llegada_declarada=any(e.get('que') == 'LLEGO' for e in ev), inversiones=inversiones(tk),
                  inversiones_por_min=60.0 * inversiones(tk) / dur if dur and dur > 0 else None,
                  inversiones_sin_ventana_por_min=60.0 * inversiones(tk, math.inf) / dur if dur and dur > 0 else None,
                  frac_parado=float(np.mean(vw < V_PARADO)) if len(vw) else None,
                  computo_ms_p50=float(np.percentile(tot, 50)) if tot else None, computo_ms_p95=float(np.percentile(tot, 95)) if tot else None,
                  dt_tick_p95=float(np.percentile(per, 95)) if per else None, rescates=(ls[-1].get('rescates') if ls else None))
        res['robots'][r] = rr
    # contacto por huella: pares de robots del plan y robot del plan contra cuerpos extra (escenario B: robots apagados)
    hmin = {}
    otros = [r for r in cuerpos_extra if r not in metas]
    pares = list(itertools.combinations(robots, 2)) + [(i, j) for i in robots for j in otros]
    for i, j in pares:
        A, B = OT[i], OT[j]
        if not len(A) or not len(B):
            continue
        k = np.clip(np.searchsorted(B[:, 0], A[:, 0]), 0, len(B) - 1)
        ok = np.abs(B[k, 0] - A[:, 0]) < 0.02
        dmin, cmin = math.inf, math.inf
        for a, b in zip(A[ok][::2], B[k[ok]][::2]):
            c = math.hypot(a[1] - b[1], a[2] - b[2])
            cmin = min(cmin, c)
            if c < 2 * HU.RADIO_MAX + 0.05:
                dmin = min(dmin, HU.distancia(a[1], a[2], a[3], b[1], b[2], b[3]))
        hmin['%d-%d' % (i, j)] = dict(huella_min=dmin, centros_min=cmin, extra=j in otros,
                                      clase='contacto' if dmin <= -DUDA_HUELLA else ('dudoso' if dmin <= DUDA_HUELLA else 'libre'))
    res['pares'] = hmin
    res['contacto_robot'] = any(v['clase'] == 'contacto' for v in hmin.values())
    res['contacto_robot_dudoso'] = any(v['clase'] == 'dudoso' for v in hmin.values())
    res['contacto_estructura'] = any(v.get('contacto_estructura') for v in res['robots'].values())
    res['medible'] = all(v.get('medible') for v in res['robots'].values())
    res['exito'] = all(v.get('llegada_real') for v in res['robots'].values())
    lls = [v['t_llegada'] for v in res['robots'].values() if v.get('t_llegada') is not None]
    res['makespan'] = max(lls) if res['exito'] and lls else None
    return res


def permutacion_bloques(dif):
    """p bilateral exacta de signo por bloque (2^n asignaciones)."""
    dif = np.asarray(dif, float)
    obs = abs(dif.sum())
    tot = [abs(np.dot(s, dif)) >= obs - 1e-12 for s in itertools.product((1, -1), repeat=len(dif))]
    return float(np.mean(tot))


def resumir(C):
    brazos = sorted({c['brazo'] for c in C})
    out = {}
    for b in brazos:
        R = [c for c in C if c['brazo'] == b]
        rec = [v for c in R for v in c['robots'].values()]
        med = lambda k: float(np.median([v[k] for v in rec if v.get(k) is not None])) if any(v.get(k) is not None for v in rec) else None  # noqa: E731
        out[b] = dict(corridas=len(R), llegadas_reales='%d/%d' % (sum(bool(v.get('llegada_real')) for v in rec), len(rec)),
                      llegadas_declaradas='%d/%d' % (sum(bool(v.get('llegada_declarada')) for v in rec), len(rec)),
                      recorridos_con_alto='%d/%d' % (sum(bool(v.get('alto')) for v in rec), len(rec)),
                      corridas_contacto_robot='%d/%d' % (sum(c['contacto_robot'] for c in R), len(R)),
                      corridas_contacto_robot_dudoso='%d/%d' % (sum(c['contacto_robot_dudoso'] for c in R), len(R)),
                      corridas_contacto_estructura='%d/%d' % (sum(c['contacto_estructura'] for c in R), len(R)),
                      corridas_exito='%d/%d' % (sum(c['exito'] for c in R), len(R)),
                      t_llegada_mediana=med('t_llegada'), t_llegada_propio_mediana=med('t_llegada_propio'),
                      recorrido_sobre_recta_mediana=med('recorrido_sobre_recta'), giro_mediano=med('giro_grados'),
                      inversiones_por_min_mediana=med('inversiones_por_min'),
                      inversiones_sin_ventana_por_min_mediana=med('inversiones_sin_ventana_por_min'),
                      parado_mediano=med('frac_parado'), computo_ms_p95_mediano=med('computo_ms_p95'),
                      retardo_arranque_mediano=float(np.median([x for c in R for x in c['retardo_arranque'].values()]))
                      if any(c['retardo_arranque'] for c in R) else None)
    comp = {}
    bloques = sorted({c['bloque'] for c in C})
    for ref in REFERENCIAS:
        if ref not in brazos:
            continue
        for b in brazos:
            if b in REFERENCIAS:
                continue
            dl, dc = [], []
            for blq in bloques:
                a = [c for c in C if c['brazo'] == b and c['bloque'] == blq]
                v = [c for c in C if c['brazo'] == ref and c['bloque'] == blq]
                if len(a) == 1 and len(v) == 1:
                    dl.append(np.mean([bool(x.get('llegada_real')) for x in a[0]['robots'].values()]) -
                              np.mean([bool(x.get('llegada_real')) for x in v[0]['robots'].values()]))
                    dc.append(int(a[0]['contacto_robot']) - int(v[0]['contacto_robot']))
            if dl:
                comp['%s vs %s' % (b, ref)] = dict(dif_llegada_por_bloque=dl, media_llegada=float(np.mean(dl)), p_perm_llegada=permutacion_bloques(dl),
                                                   dif_contacto_robot_por_bloque=dc, p_min_alcanzable=2.0 / 2 ** len(dl),
                                                   nota='DESCRIPTIVO (§7): no se declara significancia')
    return out, comp


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('sesion')
    ap.add_argument('csv_ot')
    ap.add_argument('mapa')
    ap.add_argument('--prefijo', default='cmp_')
    ap.add_argument('--tags', nargs='*', default=None, help='etiquetas explícitas (por omisión: todas las del prefijo)')
    ap.add_argument('--invalidas', nargs='*', default=[], help='etiquetas inválidas por §9 (tabla aparte; su repetición va con k ≥ 9)')
    ap.add_argument('--altos', default=str(Path(__file__).resolve().parent / 'registros' / 'altos.jsonl'))
    ap.add_argument('--cuerpos-extra', nargs='*', type=int, default=[], help='robots/cuerpos apagados (escenario B) para la huella')
    ap.add_argument('--salida', default=None)
    a = ap.parse_args(argv)
    from scipy.spatial import cKDTree
    ses = Path(a.sesion)
    mapa_kd = cKDTree(np.load(a.mapa)['puntos'])
    altos_ext = leer_jsonl(a.altos) if os.path.exists(a.altos) else []
    tags = a.tags or sorted(p.name[:-len('_lanzador.jsonl')] for p in ses.glob(a.prefijo + '*_lanzador.jsonl'))
    C, INV = [], []
    for tag in tags:
        partes = tag.split('_')
        if len(partes) != 4 or partes[3] not in BRAZOS or not partes[1].startswith('B'):
            print('AVISO: etiqueta %s fuera del formato cmp_B<b>_<k>_<brazo> con brazo en %s; se analiza aparte' % (tag, BRAZOS), flush=True)
        c = analizar_corrida(ses, tag, a.csv_ot, mapa_kd, altos_ext, a.cuerpos_extra)
        c['brazo'] = partes[-1] if len(partes) == 4 else tag
        c['bloque'] = partes[1] if len(partes) == 4 else '?'
        (INV if tag in a.invalidas else C).append(c)
        print(tag, '(INVÁLIDA §9)' if tag in a.invalidas else '',
              json.dumps(dict(exito=c['exito'], medible=c['medible'], contacto_robot=c['contacto_robot'], dudoso=c['contacto_robot_dudoso'],
                              contacto_estructura=c['contacto_estructura'],
                              llegadas={r: v.get('llegada_real') for r, v in c['robots'].items()},
                              alto={r: v.get('alto') for r, v in c['robots'].items() if v.get('alto')},
                              d_final={r: round(v.get('d_final', float('nan')), 3) for r, v in c['robots'].items()},
                              inv_min={r: (None if v.get('inversiones_por_min') is None else round(v['inversiones_por_min'], 1))
                                       for r, v in c['robots'].items()},
                              huella_min={k: round(v['huella_min'], 3) for k, v in c['pares'].items()})), flush=True)
    res, comp = resumir(C)
    print(json.dumps(dict(resumen=res, comparaciones=comp, invalidas=[c['tag'] for c in INV]), indent=1, ensure_ascii=False, default=float))
    if a.salida:
        Path(a.salida).write_text(json.dumps(dict(corridas=C, invalidas=INV, resumen=res, comparaciones=comp), indent=1, ensure_ascii=False,
                                             default=float))


if __name__ == '__main__':
    main()
