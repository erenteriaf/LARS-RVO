"""V13: aceptación con los datos grabados de par_ot_213317 (ESPEC §7), sin robots. Escribe v13/resultados/aceptacion/{P1,P2,P3}.json y
resumen.txt. Lee los registros con diag_v13 (load.py ya ejecutado: diag_v13/cache/par_ot_213317.pkl y d012.pkl).

Uso (desde theory_sim):  .venv-rl/bin/python -m v14s.aceptacion [P1] [P2] [P3]

Convenciones de los registros (findings §AAAAAA-37): tiempos `t`, `t_adq` en el monotónico de la laptop, época = mono + epoch0;
OptiTrack en época; rumbo cuerpo->robot por diag_v13/d012.py (robot1 +121.8°, robot2 −118.4°); láser T_BL = (0, 0, −π).
SUPUESTO declarado: el sello del barrido es el instante del PRIMER rayo y el rayo i se tomó en t_adq + i·ti (convención de LaserScan).
La pose de odometría de cada rayo es T_odom_base (al sello) avanzada en arco con el twist del tick más cercano al sello.
"""
import json
import math
import pickle
import sys
import time
from pathlib import Path

import numpy as np

from v14s import params as PR
from v14s import percepcion as PE

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'diag_v13'))
sys.path.insert(0, str(ROOT))
import common as CM  # noqa: E402
from despliegue_v12d import detector_lidar as DL  # noqa: E402

OUT = Path(__file__).resolve().parent / 'resultados' / 'aceptacion'
RUN = 'par_ot_213317'
T_BL = (0.0, 0.0, -math.pi)
TOL_DET = 0.20          # detección cruda = robot real si cae a <= 0.20 m (como diag_v13/d3.py)
TOL_PISTA = 0.35        # pista = robot real si cae a <= 0.35 m (como d3.py)
TOL_CONSERVA = 0.15     # el objeto pequeño de V13 «conserva» la detección cruda si está a <= 0.15 m de ella
D_P1 = 1.3


def arc(p, v, w, dt):
    x, y, th = p
    if abs(w) < 1e-6:
        return (x + v * dt * math.cos(th), y + v * dt * math.sin(th), th)
    th2 = th + w * dt
    return (x + v / w * (math.sin(th2) - math.sin(th)), y - v / w * (math.cos(th2) - math.cos(th)), th2)


def arc_vec(p, v, w, dts):
    x, y, th = p
    if abs(w) < 1e-6:
        return np.stack([x + v * dts * math.cos(th), y + v * dts * math.sin(th), np.full_like(dts, th)], 1)
    th2 = th + w * dts
    return np.stack([x + v / w * (np.sin(th2) - math.sin(th)), y - v / w * (np.cos(th2) - math.cos(th)), th2], 1)


def cargar():
    D = CM.load(RUN)
    C = pickle.load(open(CM.HERE / 'cache' / 'd012.pkl', 'rb'))
    TR = {r: CM.Truth(D['ot'][r], C[r]['delta'] if r in C else 0.0) for r in ('robot1', 'robot2', 'robot4')}
    return D, C, TR


class Reproductor:
    """alimenta percepcion.Percepcion con los barridos y la odometría registrados de un robot, tick a tick."""

    def __init__(self, R, cfg=PE.CFG):
        self.R = R
        self.tk = [t for t in R['ticks'] if 'vw' in t]
        self.tt = np.array([t['t'] for t in self.tk])
        self.vw = np.array([t['vw'] for t in self.tk], float)
        self.sc = R['scans']
        self.P = PE.Percepcion(cfg, T_BL)
        self.j = 0
        self.last = None            # (t_adq, T_odom_base, v, w)

    def twist_en(self, t):
        i = int(np.clip(np.searchsorted(self.tt, t), 0, len(self.tt) - 1))
        if i > 0 and abs(self.tt[i - 1] - t) < abs(self.tt[i] - t):
            i -= 1
        return float(self.vw[i, 0]), float(self.vw[i, 1])

    def poses_rayos(self, s):
        n = len(s['ranges'])
        v, w = self.twist_en(s['t_adq'])
        return arc_vec(tuple(s['T_odom_base']), v, w, np.arange(n) * float(s['ti'])), (v, w)

    def hasta(self, T, on_scan=None):
        """procesa los barridos usados hasta T (mono)."""
        while self.j < len(self.sc) and self.sc[self.j]['t'] <= T + 1e-9:
            s = self.sc[self.j]
            rng = np.array([np.inf if x is None else x for x in s['ranges']], float)
            P, tw = self.poses_rayos(s)
            self.P.barrido(s['t_adq'], rng, s['a0'], s['da'], P)
            self.last = (s['t_adq'], tuple(s['T_odom_base']), tw)
            if on_scan is not None:
                on_scan(s, rng)
            self.j += 1

    def odom_ahora(self, T, vw):
        if self.last is None:
            return None
        t_s, T_ob, _ = self.last
        return arc(T_ob, vw[0], vw[1], max(0.0, T - t_s))


# ---------------------------------------------------------------- P1
def p1(cfg=PE.CFG, verbose=True, datos=None):
    D, C, TR = datos or cargar()
    res = {}
    for rob in ('robot1', 'robot2'):
        R = D[rob]
        e0 = R['epoch0']
        t0 = C[rob]['t0']
        others = [r for r in ('robot1', 'robot2', 'robot4') if r != rob]
        rep = Reproductor(R, cfg)
        conserv = []            # (d, conservada) por detección cruda real a <= 1.3 m
        stats_scan = dict(n=0, n_peq=0, n_peq_real=0, n_raw=0)

        def on_scan(s, rng):
            te = s['t_adq'] + e0
            if te < t0:
                return
            x, y, h = TR[rob].at(te)
            Tl = CM.compose((float(x), float(y), float(h)), T_BL)
            T_ol = CM.compose(tuple(s['T_odom_base']), T_BL)
            raw = DL.detect(list(rng), s['a0'], s['da'], 0.15, 12.0)
            mine = rep.P.dets
            stats_scan['n'] += 1
            stats_scan['n_raw'] += len(raw)
            stats_scan['n_peq'] += len(mine)
            pos = {o: TR[o].at(te)[:2] for o in others}
            for m in mine:
                # posición de la detección de V13 en el marco de arena: odometría -> láser al sello -> verdad
                lx, ly = CM.apply(CM.inverse(T_ol), (m[0], m[1]))
                z = CM.apply(Tl, (lx, ly))
                if any(math.hypot(z[0] - pos[o][0], z[1] - pos[o][1]) <= TOL_DET for o in others):
                    stats_scan['n_peq_real'] += 1
            for d in raw:
                z = CM.apply(Tl, (d[0], d[1]))
                for o in others:
                    if math.hypot(z[0] - pos[o][0], z[1] - pos[o][1]) <= TOL_DET:
                        dist = math.hypot(pos[o][0] - x, pos[o][1] - y)
                        if dist <= D_P1:
                            zo = CM.apply(T_ol, (d[0], d[1]))
                            ok = any(math.hypot(zo[0] - m[0], zo[1] - m[1]) <= TOL_CONSERVA for m in mine)
                            conserv.append((float(dist), bool(ok), o))
                        break
        mob_g, sta_g, mob_r, sta_r, n_tent = [], [], [], [], []
        real_near_tracked = []
        for k, tick in enumerate(rep.tk):
            T = tick['t']
            rep.hasta(T, on_scan)
            te = T + e0
            if tick.get('estado') != 'ARMADO' or te < t0:
                continue
            od = rep.odom_ahora(T, tick['vw'])
            if od is None:
                continue
            out = rep.P.salida(T, od)
            x, y, h = TR[rob].at(te)
            pos = {o: TR[o].at(te)[:2] for o in others}
            mg = sg = mr = sr = 0
            seen = set()
            for p in out['pistas']:
                z = CM.apply((float(x), float(y), float(h)), (p['x'], p['y']))
                who = [o for o in others if math.hypot(z[0] - pos[o][0], z[1] - pos[o][1]) <= TOL_PISTA]
                if who:
                    seen.update(who)
                    if p['movil']:
                        mr += 1
                    else:
                        sr += 1
                elif p['movil']:
                    mg += 1
                else:
                    sg += 1
            mob_g.append(mg)
            sta_g.append(sg)
            mob_r.append(mr)
            sta_r.append(sr)
            n_tent.append(len(out['tentativas']))
            for o in others:
                dd = math.hypot(pos[o][0] - x, pos[o][1] - y)
                if dd <= D_P1:
                    real_near_tracked.append((dd, o in seen, o))
        cv = np.array([c[1] for c in conserv], float)
        dv = np.array([c[0] for c in conserv], float)
        bins = {}
        for lo, hi in ((0.4, 0.7), (0.7, 1.0), (1.0, 1.3)):
            m = (dv >= lo) & (dv < hi)
            bins['%.1f-%.1f' % (lo, hi)] = dict(n=int(m.sum()), conservada=float(cv[m].mean()) if m.any() else None)
        rn = np.array([r[1] for r in real_near_tracked], float)
        res[rob] = dict(
            ticks=len(mob_g), fantasmas_moviles_por_tick=float(np.mean(mob_g)), fantasmas_estaticos_por_tick=float(np.mean(sta_g)),
            fantasmas_moviles_max=int(np.max(mob_g)), ticks_con_fantasma_movil=float(np.mean(np.array(mob_g) > 0)),
            reales_moviles_por_tick=float(np.mean(mob_r)), reales_estaticas_por_tick=float(np.mean(sta_r)),
            tentativas_por_tick=float(np.mean(n_tent)),
            detecciones_reales_crudas_le_1_3=int(len(cv)), fraccion_conservada=float(cv.mean()) if len(cv) else None,
            conservada_por_distancia=bins,
            por_blanco={o: dict(n=int(sum(1 for c in conserv if c[2] == o)),
                                conservada=(float(np.mean([c[1] for c in conserv if c[2] == o]))
                                            if any(c[2] == o for c in conserv) else None))
                        for o in others},
            barridos=stats_scan['n'], crudas_por_barrido=stats_scan['n_raw'] / max(1, stats_scan['n']),
            pequenos_v13_por_barrido=stats_scan['n_peq'] / max(1, stats_scan['n']),
            pequenos_v13_reales_por_barrido=stats_scan['n_peq_real'] / max(1, stats_scan['n']),
            robot_real_a_le_1_3_con_pista_confirmada=float(rn.mean()) if len(rn) else None)
        if verbose:
            r = res[rob]
            print('%s: fantasmas móviles/tick %.3f (máx %d, ticks con alguno %.1f %%), estáticos confirmados/tick %.2f; '
                  'conservadas %.1f %% de %d; pequeños/barrido %.2f (reales %.2f); crudas/barrido %.1f' % (
                      rob, r['fantasmas_moviles_por_tick'], r['fantasmas_moviles_max'], 100 * r['ticks_con_fantasma_movil'],
                      r['fantasmas_estaticos_por_tick'], 100 * (r['fraccion_conservada'] or 0), r['detecciones_reales_crudas_le_1_3'],
                      r['pequenos_v13_por_barrido'], r['pequenos_v13_reales_por_barrido'], r['crudas_por_barrido']))
    allc = sum(res[r]['detecciones_reales_crudas_le_1_3'] for r in res)
    cons = sum(res[r]['fraccion_conservada'] * res[r]['detecciones_reales_crudas_le_1_3'] for r in res) / max(1, allc)
    res['criterios'] = dict(
        fantasmas_moviles_por_tick=dict(umbral='<= 0.5 (cada robot)', valores={r: res[r]['fantasmas_moviles_por_tick'] for r in
                                                                               ('robot1', 'robot2')},
                                        pasa=all(res[r]['fantasmas_moviles_por_tick'] <= 0.5 for r in ('robot1', 'robot2'))),
        conservadas=dict(umbral='>= 0.90 (conjunto de los dos robots; también por robot)', valor_conjunto=cons,
                         por_robot={r: res[r]['fraccion_conservada'] for r in ('robot1', 'robot2')}, pasa_conjunto=cons >= 0.90,
                         pasa_por_robot=all(res[r]['fraccion_conservada'] >= 0.90 for r in ('robot1', 'robot2'))))
    res['parametros'] = {k: getattr(cfg, k) for k in cfg.__dataclass_fields__}
    return res


# ---------------------------------------------------------------- P1 fuera de muestra (sin verdad)
def p1_fuera_muestra(verbose=True, cfg=PE.CFG):
    """fase 1b 5b: la percepción (sin reajustar) sobre par_212737 (dos robots) y r1solo_212107 (sólo se mueve robot1). Sin verdad:
    objetos pequeños por barrido, pistas confirmadas y móviles por tick; en r1solo, toda pista móvil sostenida (> 1 s seguido) es
    sospechosa (los demás robots estaban quietos o ausentes)."""
    import load as LD                               # diag_v13/load.py
    REG = ROOT / 'despliegue_v12d' / 'registros'
    casos = [('par_212737', 'robot1'), ('par_212737', 'robot2'), ('r1solo_212107', 'robot1')]
    res = {}
    for run, rob in casos:
        R = LD.load_robot(REG / run / (rob + '.jsonl'))
        rep = Reproductor(R, cfg)
        npeq = []

        def on_scan(sc, rng):
            npeq.append(len(rep.P.dets))
        conf, mov, mov_sost = [], [], []
        t_mov = {}
        for tick in rep.tk:
            T = tick['t']
            rep.hasta(T, on_scan)
            if tick.get('estado') != 'ARMADO':
                continue
            od = rep.odom_ahora(T, tick['vw'])
            if od is None:
                continue
            out = rep.P.salida(T, od)
            m = [p for p in out['pistas'] if p['movil']]
            conf.append(len(out['pistas']))
            mov.append(len(m))
            vivos = set()
            for p in m:
                t_mov.setdefault(p['id'], T)
                vivos.add(p['id'])
            for k in list(t_mov):
                if k not in vivos:
                    del t_mov[k]
            mov_sost.append(sum(1 for k in vivos if T - t_mov[k] > 1.0))
        res['%s/%s' % (run, rob)] = dict(barridos=len(npeq), ticks_armados=len(conf),
                                          pequenos_por_barrido=float(np.mean(npeq)) if npeq else None,
                                          pistas_confirmadas_por_tick=float(np.mean(conf)) if conf else None,
                                          pistas_moviles_por_tick=float(np.mean(mov)) if mov else None,
                                          pistas_moviles_sostenidas_por_tick=float(np.mean(mov_sost)) if mov_sost else None,
                                          ticks_con_movil=float(np.mean(np.array(mov) > 0)) if mov else None)
        if verbose:
            print('P1 fuera de muestra %s/%s: %s' % (run, rob, res['%s/%s' % (run, rob)]))
    res['nota'] = 'sin verdad (sin OptiTrack): sólo conteos; parámetros de la percepción sin reajustar'
    return res


# ---------------------------------------------------------------- P2
DT_G = 0.02


def _savgol(x, dt):
    """el mismo suavizado que diag_v13/common.Truth (ventana 0.30 s, orden 2), para comparar simulación y OptiTrack igual."""
    from scipy.signal import savgol_filter
    w = int(round(0.30 / dt)) | 1
    return savgol_filter(x, w, 2)


def _escalones(tu, sv, sw, tv, tw):
    """eventos como diag_v13/d456.py: ω 0 -> ±0.4 sostenido 0.8 s con el robot sin girar; v 0 -> >= 0.06 sostenido 0.8 s parado."""
    ev = []
    for i in range(1, len(tu) - 100):
        if abs(sw[i - 1]) < 0.05 and abs(sw[i]) >= 0.35 and np.all(np.abs(sw[i:i + 40] - sw[i]) < 0.02) and abs(tw[i]) < 0.08:
            ev.append(('w', i, float(sw[i])))
        if sv[i - 1] < 0.01 and sv[i] >= 0.06 and np.all(sv[i:i + 40] >= 0.05) and tv[i] < 0.01:
            ev.append(('v', i, float(np.mean(sv[i:i + 40]))))
    return ev


def _metricas_evento(kind, i, u, real):
    """(inicio, pico relativo) como en d456: ω inicio > 0.04 rad/s y pico en 1.2 s / |mando|; v inicio > 0.02 m/s y pico en 1.5 s."""
    if kind == 'w':
        seg = real[i:i + 100] * np.sign(u)
        if seg.max() <= 0.2:
            return None
        return float(np.argmax(seg > 0.04) * DT_G), float(seg[:60].max() / abs(u))
    seg = real[i:i + 100]
    if seg.max() <= 0.02:
        return None
    return float(np.argmax(seg > 0.02) * DT_G), float(seg[:75].max() / u)


def _sim_respuesta(tk_t, tk_cmd, t_ini, t_fin, pp):
    """replay de los mandos enviados (retención) en una planta de un robot con PlantaP pp; devuelve (t, v, ω) a 100 Hz suavizados."""
    from v14s import planta as PL
    R = PR.RobotP(planta=pp)
    P = PL.Planta([R], [(0.0, 0.0, 0.0)])
    m = (tk_t >= t_ini - 3.0) & (tk_t <= t_fin)
    ts, cs = tk_t[m] - (t_ini - 3.0), tk_cmd[m]
    T = t_fin - t_ini + 3.0
    n = int(round(T / PR.DT_PHYS))
    out_v, out_w = np.zeros(n), np.zeros(n)
    j = 0
    for k in range(n):
        t = k * PR.DT_PHYS
        while j < len(ts) and ts[j] <= t + 1e-9:
            if np.isfinite(cs[j, 0]):
                P.enviar(0, float(cs[j, 0]), float(cs[j, 1]), t=t)
            j += 1
        P.avanzar(1)
        out_v[k], out_w[k] = P.twist(0)
    tt = np.arange(n) * PR.DT_PHYS + (t_ini - 3.0)
    return tt, _savgol(out_v, PR.DT_PHYS), _savgol(out_w, PR.DT_PHYS)


_P2 = {}


def _ini_p2(cache, te, sent):
    _P2.update(cache=cache, te=te, sent=sent)


def _coste_combo(combo):
    d, z, wn, dw = combo
    pp = PR.PlantaP(d=(d, d), zeta=(z, z), wn=wn, dz=0.25, g=(1.0, 1.0), d_w_extra=dw)
    return _coste_p2(_P2['cache'], _P2['te'], _P2['sent'], pp, False)


def _coste_p2(cache, te, sent, pp, detalle):
    errs = []
    for kind, i, u, mm, tev in cache:
        tt, vv, ww = _sim_respuesta(te, sent, tev, tev + 2.5, pp)
        tg = np.arange(tev, tev + 2.5 - 1e-9, DT_G)
        sig = np.interp(tg, tt, ww if kind == 'w' else vv)
        if (kind == 'w' and abs(sig[0]) >= 0.08) or (kind == 'v' and sig[0] >= 0.01):
            errs.append((kind, mm, 'no_reposo'))      # la planta simulada no parte del reposo: no comparable
            continue
        ms = _metricas_evento(kind, 0, u, sig)
        errs.append((kind, mm, ms))
    if detalle:
        return errs
    c = 0.0
    n_ok = 0
    for kind, mm, ms in errs:
        if ms == 'no_reposo':
            continue
        n_ok += 1
        if ms is None:
            c += 10.0
        else:
            c += abs(ms[0] - mm[0]) / 0.05 + (abs(ms[1] - mm[1]) / 0.15 if kind == 'w' else 0.0)
    # se exige comparar al menos la mitad de los escalones (si no, el ajuste «elegiría» no compararlos)
    return c / max(1, n_ok) + (100.0 if n_ok < 0.5 * len(errs) else 0.0)


def p2(datos=None, verbose=True):
    """la planta, con los mandos enviados, debe reproducir los escalones: inicio ±0.05 s y sobrepaso de ω ±0.15 (ESPEC §7)."""
    D, C, TR = datos or cargar()
    res = {}
    for rob in ('robot1', 'robot2'):
        R = D[rob]
        tk = [t for t in R['ticks'] if 'vw' in t]
        te = np.array([t['t'] for t in tk]) + R['epoch0']
        sent = np.array([t['enviado'] if t['enviado'] is not None else [np.nan, np.nan] for t in tk], float)
        ok = np.isfinite(sent[:, 0])
        t0 = C[rob]['t0']
        tu = np.arange(te[ok][0], te[ok][-1], DT_G)
        ih = np.clip(np.searchsorted(te[ok], tu, side='right') - 1, 0, ok.sum() - 1)
        sv, sw = sent[ok, 0][ih], sent[ok, 1][ih]
        tv = TR[rob].v_long(tu)
        _, _, tw = TR[rob].vel(tu)
        evs = _escalones(tu, sv, sw, tv, tw)
        med = []
        for kind, i, u in evs:
            mm = _metricas_evento(kind, i, u, tw if kind == 'w' else tv)
            if mm is not None:
                med.append((kind, i, u, mm))
        # simulación de cada evento: ventana [t_ev − 1, t_ev + 2.5]
        cache = []
        for kind, i, u, mm in med:
            cache.append((kind, i, u, mm, tu[i]))

        def coste(pp, detalle=False):
            return _coste_p2(cache, te[ok], sent[ok], pp, detalle)
        # fase 1b: además del retardo común d, un retardo adicional del giro d_w (la planta lo tiene); zona muerta 0.25 (en rango)
        grid = [(d, z, wn, dw) for d in np.arange(0.02, 0.41, 0.02) for z in np.arange(0.15, 0.81, 0.05)
                for wn in np.arange(4.0, 14.01, 1.0)
                for dw in (0.0, 0.05, 0.10, 0.15, 0.20)]
        from multiprocessing import Pool
        with Pool(19, initializer=_ini_p2, initargs=(cache, te[ok], sent[ok])) as pool:
            costes = pool.map(_coste_combo, grid, chunksize=20)
        k = int(np.argmin(costes))
        c, (d, z, wn, dw) = costes[k], grid[k]
        pp = PR.PlantaP(d=(d, d), zeta=(z, z), wn=wn, dz=0.25, g=(1.0, 1.0), d_w_extra=dw)
        det = coste(pp, detalle=True)
        rows = []
        for (kind, i, u, mm, tev), (_, _, ms) in zip(cache, det):
            comp = isinstance(ms, tuple)
            rows.append(dict(tipo=kind, t=float(tev - t0), mando=u, inicio_medido=mm[0], pico_medido=mm[1], comparable=comp,
                             inicio_sim=ms[0] if comp else None, pico_sim=ms[1] if comp else None))
        wr = [r for r in rows if r['tipo'] == 'w' and r['inicio_sim'] is not None]
        vr = [r for r in rows if r['tipo'] == 'v' and r['inicio_sim'] is not None]

        def mediana(rr, k):
            return float(np.median([r[k] for r in rr])) if rr else None
        resumen = dict(
            n_escalones_w=len([r for r in rows if r['tipo'] == 'w']), n_escalones_v=len([r for r in rows if r['tipo'] == 'v']),
            w_inicio_medido_mediana=mediana(wr, 'inicio_medido'), w_inicio_sim_mediana=mediana(wr, 'inicio_sim'),
            w_pico_medido_mediana=mediana(wr, 'pico_medido'), w_pico_sim_mediana=mediana(wr, 'pico_sim'),
            v_inicio_medido_mediana=mediana(vr, 'inicio_medido'), v_inicio_sim_mediana=mediana(vr, 'inicio_sim'),
            v_pico_medido_mediana=mediana(vr, 'pico_medido'), v_pico_sim_mediana=mediana(vr, 'pico_sim'))
        dl = [abs(r['inicio_sim'] - r['inicio_medido']) for r in wr + vr]
        dp = [abs(r['pico_sim'] - r['pico_medido']) for r in wr]
        crit = dict(
            inicio_mediana_dentro_005=(abs(resumen['w_inicio_sim_mediana'] - resumen['w_inicio_medido_mediana']) <= 0.05 and
                                       (not vr or abs(resumen['v_inicio_sim_mediana'] - resumen['v_inicio_medido_mediana']) <= 0.05)),
            sobrepaso_w_mediana_dentro_015=abs(resumen['w_pico_sim_mediana'] - resumen['w_pico_medido_mediana']) <= 0.15,
            frac_eventos_inicio_dentro_005=float(np.mean(np.array(dl) <= 0.05 + 1e-9)) if dl else None,
            frac_eventos_pico_w_dentro_015=float(np.mean(np.array(dp) <= 0.15 + 1e-9)) if dp else None)
        en_rango = dict(d=bool(0.04 - 1e-9 <= d <= 0.30 + 1e-9), zeta=bool(0.20 - 1e-9 <= z <= 0.70 + 1e-9),
                        wn=bool(6.0 <= wn <= 12.0), d_w=bool(dw <= 0.15 + 1e-9))
        res[rob] = dict(mejor=dict(d=float(d), zeta=float(z), wn=float(wn), d_w=float(dw), coste=float(c)), en_rangos=en_rango,
                        resumen=resumen,
                        criterios=crit, eventos=rows)
        if verbose:
            print('P2 %s: mejor d=%.2f ζ=%.2f ω_n=%.1f d_w=%.2f (en rangos %s); %s; %s' % (rob, d, z, wn, dw, en_rango, resumen, crit))
    res['pasa'] = all(res[r]['criterios']['inicio_mediana_dentro_005'] and res[r]['criterios']['sobrepaso_w_mediana_dentro_015']
                      for r in ('robot1', 'robot2'))
    res['nota'] = ('ajuste por rejilla d ∈ [0.04, 0.40], ζ ∈ [0.20, 0.80], ω_n ∈ [3, 10], comunes a las dos ruedas; criterio sobre la '
                   'MEDIANA de los escalones de cada robot; también se da la fracción de escalones individuales dentro de tolerancia')
    return res


# ---------------------------------------------------------------- P3
def p3(datos=None, verbose=True, v_max=0.30):
    """E13 con los barridos de robot2 entre t = 170 y 190 s tras armar y los mandos enviados: debe ordenar reducir o parar antes de
    t = 186 s. La intervención se atribuye al obstáculo que fija el margen mínimo del mando propuesto."""
    from v14s import escudo as ES
    D, C, TR = datos or cargar()
    rob = 'robot2'
    R = D[rob]
    rep = Reproductor(R)
    t0 = C[rob]['t0']
    filas = []
    for tick in rep.tk:
        T = tick['t']
        rep.hasta(T)
        rel = T + R['epoch0'] - t0
        if rel < 170.0 or rel > 190.0 or tick.get('enviado') is None:
            continue
        od = rep.odom_ahora(T, tick['vw'])
        out = rep.P.salida(T, od)
        prop = tuple(tick['enviado'])
        v, w, info = ES.escudo(out['estructura'], out['pistas'], out['tentativas'], float(tick['vw'][0]), prop, v_max)
        # obstáculo determinante del propuesto
        Z, V, RZ, RATE = ES.obstaculos(out['estructura'], out['pistas'], out['tentativas'], v_max)
        traj = np.empty((ES.N_MUESTRAS, 2))
        ES._trayectoria(float(tick['vw'][0]), prop[0], prop[1], ES.T_HOLD, ES.T_RAMPA, traj)
        peor, causa = 1e9, None
        ne = len(out['estructura'])
        for j in range(Z.shape[0]):
            m = ES._margen(traj, Z[j:j + 1], V[j:j + 1], RZ[j:j + 1], RATE[j:j + 1])
            if m < peor:
                peor = m
                causa = ('estructura' if j < ne else ('pista' if j < ne + len(out['pistas']) else 'tentativa'),
                         [round(float(Z[j, 0]), 3), round(float(Z[j, 1]), 3)])
        x, y, h = TR[rob].at(T + R['epoch0'])
        dmin = float(np.min(np.hypot(out['estructura'][:, 0], out['estructura'][:, 1]))) if ne else None
        filas.append(dict(t=round(rel, 2), propuesto=[round(prop[0], 3), round(prop[1], 3)], salida=[round(v, 3), round(w, 3)],
                          idx=info['idx'], reduce_o_para=bool(v < prop[0] - 1e-9), margen_propuesto=round(peor, 3), causa=causa,
                          estructura_min=None if dmin is None else round(dmin, 3), v_medida=round(float(tick['vw'][0]), 3),
                          rapidez_real=round(float(np.interp(T + R['epoch0'], TR[rob].tu, TR[rob].speed)), 3),
                          pose_real=[round(float(x), 3), round(float(y), 3)]))
    # instante del paro real (OptiTrack): primer t >= 184 (tras el último arranque) con rapidez < 0.01 sostenida 1 s
    t_paro = None
    tg = np.arange(184.0, 190.0, 0.02)
    sp = np.interp(tg + t0, TR[rob].tu, TR[rob].speed)
    for k in range(len(tg) - 50):
        if np.all(sp[k:k + 50] < 0.01):
            t_paro = float(tg[k])
            break
    # primera orden de reducir/parar con causa en la estructura de delante (x > 0) a < 0.6 m, en el acercamiento final
    cerca = [f for f in filas if f['reduce_o_para'] and f['causa'] and f['causa'][0] == 'estructura' and f['causa'][1][0] > 0
             and math.hypot(*f['causa'][1]) < 0.6]
    primera = cerca[0]['t'] if cerca else None
    interv = [f for f in filas if f['reduce_o_para']]
    res = dict(t_paro_real_optitrack=t_paro, primera_orden_por_estructura_delante=primera,
               pasa=primera is not None and primera < 186.0,
               intervenciones_en_ventana=len(interv), ticks=len(filas),
               primera_intervencion_cualquiera=interv[0]['t'] if interv else None, filas=filas, v_max_escudo=v_max)
    if verbose:
        print('P3: paro real %.2f s; primera orden por la estructura de delante %s s; intervenciones %d de %d ticks; pasa %s' % (
            t_paro or -1, primera, len(interv), len(filas), res['pasa']))
    return res


def _guardar(nombre, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / (nombre + '.json'), 'w') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False, default=float)


def resumen():
    """resumen en texto de los JSON que existan."""
    L = ['Aceptación V13 con par_ot_213317 (sin robots). Generado por v13/aceptacion.py.', '']
    f = OUT / 'P1.json'
    if f.exists():
        r = json.load(open(f))
        c = r['criterios']
        L.append('P1 percepción: fantasmas MÓVILES por tick (<= 0.5): robot1 %.3f, robot2 %.3f -> %s' % (
            c['fantasmas_moviles_por_tick']['valores']['robot1'], c['fantasmas_moviles_por_tick']['valores']['robot2'],
            'PASA' if c['fantasmas_moviles_por_tick']['pasa'] else 'FALLA'))
        L.append('   detecciones reales crudas a <= 1.3 m conservadas (>= 0.90): conjunto %.3f (robot1 %.3f de %d, robot2 %.3f '
                 'de %d) -> %s' % (
            c['conservadas']['valor_conjunto'], r['robot1']['fraccion_conservada'], r['robot1']['detecciones_reales_crudas_le_1_3'],
            r['robot2']['fraccion_conservada'], r['robot2']['detecciones_reales_crudas_le_1_3'],
            'PASA' if c['conservadas']['pasa_conjunto'] and c['conservadas']['pasa_por_robot'] else 'FALLA'))
        L.append('   (se reporta) fantasmas estáticos confirmados por tick: robot1 %.2f, robot2 %.2f; robot real a <= 1.3 m con pista '
                 'confirmada: robot1 %.2f, robot2 %.2f' % (
                     r['robot1']['fantasmas_estaticos_por_tick'], r['robot2']['fantasmas_estaticos_por_tick'],
                     r['robot1']['robot_real_a_le_1_3_con_pista_confirmada'], r['robot2']['robot_real_a_le_1_3_con_pista_confirmada']))
        L.append('   AVISO: los parámetros de la percepción se ajustaron con ESTOS barridos (en la muestra; una corrida).')
    f = OUT / 'P2.json'
    if f.exists():
        r = json.load(open(f))
        for rob in ('robot1', 'robot2'):
            x = r[rob]
            L.append('P2 planta %s: mejor ajuste d=%.2f s, ζ=%.2f, ω_n=%.1f (en rangos: %s); medianas medido/sim: inicio ω %.2f/%.2f s, '
                     'pico ω ×%.2f/×%.2f, inicio v %.2f/%.2f s; criterios: inicio %s, sobrepaso %s' % (
                         rob, x['mejor']['d'], x['mejor']['zeta'], x['mejor']['wn'], x['en_rangos'],
                         x['resumen']['w_inicio_medido_mediana'], x['resumen']['w_inicio_sim_mediana'],
                         x['resumen']['w_pico_medido_mediana'], x['resumen']['w_pico_sim_mediana'],
                         x['resumen']['v_inicio_medido_mediana'] or -1, x['resumen']['v_inicio_sim_mediana'] or -1,
                         x['criterios']['inicio_mediana_dentro_005'], x['criterios']['sobrepaso_w_mediana_dentro_015']))
        L.append('   P2 -> %s' % ('PASA' if r['pasa'] else 'FALLA'))
    f = OUT / 'P3.json'
    if f.exists():
        r = json.load(open(f))
        L.append('P3 escudo (robot2, 170–190 s): paro real (OptiTrack) %.2f s; primera orden de reducir/parar por la estructura de '
                 'delante %s s -> %s; intervenciones en la ventana %d de %d ticks' % (
                     r['t_paro_real_optitrack'] or -1, r['primera_orden_por_estructura_delante'], 'PASA' if r['pasa'] else 'FALLA',
                     r['intervenciones_en_ventana'], r['ticks']))
    open(OUT / 'resumen.txt', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    que = sys.argv[1:] or ['P1', 'P2', 'P3']
    datos = cargar()
    if 'P1' in que:
        t = time.time()
        r = p1(datos=datos)
        print('P1 criterios', json.dumps(r['criterios'], ensure_ascii=False), '%.0f s' % (time.time() - t))
        _guardar('P1', r)
    if 'P1b' in que:
        _guardar('P1_fuera_muestra', p1_fuera_muestra())
    if 'P2' in que:
        t = time.time()
        r = p2(datos=datos)
        print('P2 pasa', r['pasa'], '%.0f s' % (time.time() - t))
        _guardar('P2', r)
    if 'P3' in que:
        r = p3(datos=datos)
        _guardar('P3', r)
    resumen()
