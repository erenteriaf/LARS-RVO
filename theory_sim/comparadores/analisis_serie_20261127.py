#!/usr/bin/env python3
"""[2026-11-29, findings §AAAAAA-128 (prerregistro)] Comparación DESCRIPTIVA de la serie corta `ser_*` del 2026-11-27 (§127) y datos para
la auditoría de justicia. NO es `analisis_fisico.py` (congelado, formato cmp_B<b>_<k>_<brazo>): reusa sus piezas sin modificarlo.

Uso (desde theory_sim):
  SWAN_SESION=sesion_20261127 .venv-rl/bin/python -m comparadores.analisis_serie_20261127
Escribe comparadores/resultados/fisico_20261127/metricas.json (+ caché del OptiTrack recortado, ot_ser.npz).

Definiciones (§128): llegada = OptiTrack ≤ 0.15 m de la meta (primer instante); también la del protocolo (≤ 0.25 m al final).
Tiempos desde (a) primer tick ARMADO a bordo (reloj alineado), (b) primer movimiento propio > 0.05 m (PRIMARIO), (c) t0 común.
Alineación robot ↔ laptop: desfase que minimiza la mediana |pose a bordo − OptiTrack| del mismo robot.
Huella: v15.huella.distancia; contacto ≤ −0.03, dudoso |h| ≤ 0.03. Rumbo de OT si su diferencia mediana con el ICP ≤ 10°, si no ICP.
Fantasma: pista (marco mundo) a > 0.40 m de todo robot real (OptiTrack, mismo instante).
"""
import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault('SWAN_SESION', 'sesion_20261127')
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
os.environ.setdefault('NUMBA_CACHE_DIR', str(Path(os.environ.get('TMPDIR', '/tmp')) / 'numba_analisis_fisico'))

import numpy as np  # noqa: E402

SES = RAIZ / 'despliegue_v14' / 'registros' / os.environ['SWAN_SESION']
OUT = RAIZ / 'comparadores' / 'resultados' / 'fisico_20261127'
TAGS = ['ser_AVOCADOL_1', 'ser_BBPSOL_1', 'ser_ORCAL_1', 'ser_AVOCADOL_2', 'ser_BBPSOL_2']   # orden de ejecución
BRAZO = {t: t.split('_')[1] for t in TAGS}
LLEGA, LLEGA_PROT, MOV = 0.15, 0.25, 0.05
V_PAR, W_GIRO = 0.02, 0.2
D_FANT = 0.40
DUDA = 0.03
TOL_RUMBO = 10.0


def leer_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def qconj_mul(q, r):
    """q ⊗ conj(r), vectorizado (q: (n, 4) xyzw; r: 4)."""
    ax, ay, az, aw = q.T
    bx, by, bz, bw = -r[0], -r[1], -r[2], r[3]
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], 1)


def cargar_ot(ventanas):
    """{tag: {robot: (n, 5) [mono, x, y, rumbo, incl]}} con la calibración de la sesión (misma fórmula que lanzar_abordo.pose_ot)."""
    cache = OUT / 'ot_ser.npz'
    from analisis_arena.corrida_20261119 import CAL
    if cache.exists():
        Z = np.load(cache)
        R = {}
        for k in Z.files:
            tag, r = k.rsplit('__r', 1)
            R.setdefault(tag, {})[int(r)] = Z[k]
        if set(R) == set(ventanas):
            return R
    import pandas as pd
    lo = min(a for a, _ in ventanas.values()) - 5
    hi = max(b for _, b in ventanas.values()) + 5
    it = pd.read_csv(SES / 'ot.csv', usecols=['id', 'x', 'y', 'qx', 'qy', 'qz', 'qw', 'valido', 'mono'], chunksize=2_000_000)
    D = pd.concat([c[(c.valido == 1) & (c.mono >= lo) & (c.mono <= hi)] for c in it])
    R = {}
    cuerpo = {CAL[r][0]: r for r in CAL}
    for tag, (a, b) in ventanas.items():
        W = D[(D.mono >= a - 2) & (D.mono <= b + 2)]
        R[tag] = {}
        for c, r in cuerpo.items():
            S = W[W.id == c].sort_values('mono')
            if not len(S):
                continue
            q = S[['qx', 'qy', 'qz', 'qw']].to_numpy(float)
            ref = np.array([float(v) for v in CAL[r][1].split(',')])
            x, y, z, w = qconj_mul(q, ref).T
            th = np.arctan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z)) + math.radians(CAL[r][2])
            th = np.arctan2(np.sin(th), np.cos(th))
            incl = np.degrees(np.arccos(np.clip(1 - 2 * (x * x + y * y), -1, 1)))
            R[tag][r] = np.column_stack([S.mono.to_numpy(float), S.x.to_numpy(float), S.y.to_numpy(float), th, incl])
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **{'%s__r%d' % (t, r): v for t, d in R.items() for r, v in d.items()})
    return R


def interp_ot(O, t):
    """posición (x, y) y rumbo de OT interpolados en los instantes t (laptop)."""
    x = np.interp(t, O[:, 0], O[:, 1])
    y = np.interp(t, O[:, 0], O[:, 2])
    c = np.interp(t, O[:, 0], np.cos(O[:, 3]))
    s = np.interp(t, O[:, 0], np.sin(O[:, 3]))
    return x, y, np.arctan2(s, c)


def alinear(T, O, t_lo, t_hi):
    """desfase δ (t_laptop = t_robot + δ) que minimiza la mediana |pose a bordo − OT|; búsqueda gruesa (0.5 s) y fina (0.02 s)."""
    P = np.array([(d['t'], d['pose'][0], d['pose'][1], d['pose'][2]) for d in T if d.get('k') == 'tick' and d.get('pose')], float)
    if not len(P):
        return None, None, None
    def costo(dl):
        tt = P[:, 0] + dl
        m = (tt >= O[0, 0]) & (tt <= O[-1, 0])
        if m.sum() < 0.6 * len(P):
            return math.inf
        x, y, _ = interp_ot(O, tt[m])
        return float(np.median(np.hypot(x - P[m, 1], y - P[m, 2])))
    base = t_lo - P[0, 0]
    gr = np.arange(base - 40, base + (t_hi - t_lo) + 40, 0.5)
    c = [costo(d) for d in gr]
    d0 = gr[int(np.argmin(c))]
    fi = np.arange(d0 - 1.0, d0 + 1.0, 0.02)
    c2 = [costo(d) for d in fi]
    dl = float(fi[int(np.argmin(c2))])
    tt = P[:, 0] + dl
    m = (tt >= O[0, 0]) & (tt <= O[-1, 0])
    x, y, th = interp_ot(O, tt[m])
    e_pos = np.hypot(x - P[m, 1], y - P[m, 2])
    e_th = np.degrees(np.abs(np.remainder(th - P[m, 3] + math.pi, 2 * math.pi) - math.pi))
    # movimiento del robot durante la ventana (si casi no se movió, el desfase es poco informativo)
    rango = float(np.hypot(np.ptp(P[:, 1]), np.ptp(P[:, 2])))
    return dl, dict(pos_med=float(np.median(e_pos)), pos_p95=float(np.percentile(e_pos, 95)), rumbo_med=float(np.median(e_th)),
                    rumbo_p95=float(np.percentile(e_th, 95)), rango_mov=rango, costo_min=float(min(c2))), P


def a10(O):
    keep, t = [0], O[0, 0]
    for k in range(1, len(O)):
        if O[k, 0] - t >= 0.1:
            keep.append(k)
            t = O[k, 0]
    return O[keep]


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else None


def analizar(tag, OTt, mapa_kd):
    from v15 import huella as HU
    from comparadores.analisis_fisico import inversiones, contacto_estructura
    L = leer_jsonl(SES / ('%s_lanzador.jsonl' % tag))
    arr = next(d for d in L if d['k'] == 'arranque')
    fin = [d for d in L if d['k'] == 'fin'][-1]
    metas = {p['robot']: tuple(p['meta']) for p in arr['plan']}
    sig = {p['robot']: p['sigma'] for p in arr['plan']}
    robots = sorted(metas)
    OT = {r: OTt[r][(OTt[r][:, 0] >= arr['t']) & (OTt[r][:, 0] <= fin['t'])] for r in robots}
    t_mov, ini = {}, {}
    for r in robots:
        O = OT[r]
        ini[r] = O[0, 1:3]
        d = np.hypot(O[:, 1] - ini[r][0], O[:, 2] - ini[r][1])
        k = np.flatnonzero(d > MOV)
        t_mov[r] = float(O[k[0], 0]) if len(k) else None
    t0c = min(v for v in t_mov.values() if v is not None)
    res = dict(tag=tag, brazo=BRAZO[tag], t_arranque=arr['t'], t_fin=fin['t'], duracion_ventana=fin['t'] - arr['t'], t0_comun=t0c,
               comandos=arr['comandos'], inicio_lanzador=arr.get('inicio'), minimas_lanzador=fin.get('minimas'), robots={}, pares={})
    REG, DL = {}, {}
    for r in robots:
        O = OT[r]
        rr = dict(meta=metas[r], sigma=sig[r], n_ot=int(len(O)), cobertura_ot=None)
        f = SES / ('%s_r%d.jsonl' % (tag, r))
        T = leer_jsonl(f) if f.exists() else None
        rr['registro_a_bordo'] = T is not None
        # cobertura OT (fracción de la ventana con cuadros a < 0.1 s)
        gaps = np.diff(O[:, 0])
        rr['cobertura_ot'] = float(1 - gaps[gaps > 0.1].sum() / max(O[-1, 0] - O[0, 0], 1e-9))
        rr['incl_ot_mediana'] = float(np.median(O[:, 4]))
        dm = np.hypot(O[:, 1] - metas[r][0], O[:, 2] - metas[r][1])
        k = np.flatnonzero(dm <= LLEGA)
        t_lleg = float(O[k[0], 0]) if len(k) else None
        recta = float(math.dist(O[0, 1:3], metas[r]))
        O10 = a10(O)
        largo = float(np.sum(np.hypot(np.diff(O10[:, 1]), np.diff(O10[:, 2]))))
        giro = float(np.degrees(np.sum(np.abs(np.remainder(np.diff(O10[:, 3]) + math.pi, 2 * math.pi) - math.pi))))
        ce, pen = contacto_estructura(O[:, :4], mapa_kd, HU.POLI)
        rr.update(d_inicial=float(dm[0]), d_final=float(dm[-1]), d_min_meta=float(dm.min()), llega_015=t_lleg is not None,
                  llega_prot_025=bool(dm[-1] <= LLEGA_PROT and fin['t'] - O[-1, 0] <= 1.0), t_mov_propio=t_mov[r],
                  t_llegada_desde_mov=(t_lleg - t_mov[r]) if t_lleg is not None and t_mov[r] is not None else None,
                  t_llegada_desde_t0comun=(t_lleg - t0c) if t_lleg is not None else None, recta=recta, recorrido=largo,
                  recorrido_sobre_recta=largo / max(recta, 1e-6),
                  recorrido_hasta_llegar_sobre_recta=None, giro_grados=giro, contacto_estructura=bool(ce), penetracion_estructura=pen)
        if t_lleg is not None:
            Oh = a10(O[O[:, 0] <= t_lleg])
            rr['recorrido_hasta_llegar_sobre_recta'] = float(np.sum(np.hypot(np.diff(Oh[:, 1]), np.diff(Oh[:, 2])))) / max(recta, 1e-6)
        # rapidez OT (10 Hz) y fracción quieta entre su primer movimiento-arranque y la llegada/fin
        sp = np.hypot(np.diff(O10[:, 1]), np.diff(O10[:, 2])) / np.maximum(np.diff(O10[:, 0]), 1e-6)
        rr['_sp'] = (O10[1:, 0], sp)
        if T is not None:
            ev = [d for d in T if d.get('k') == 'evento']
            tk = [d for d in T if d.get('k') == 'tick']
            arm = [d for d in tk if d.get('estado') == 'ARMADO']
            cmpv = [d for d in T if d.get('k') == 'comparador']
            dl, err, P = alinear(T, O, arr['t'], fin['t'])
            DL[r] = dl
            REG[r] = dict(T=T, tk=tk, arm=arm, cmp=cmpv, dl=dl, P=P)
            ev_c = next((e for e in ev if e.get('que') == 'comparador'), None)
            lleg_ev = next((e for e in ev if e.get('que') == 'LLEGO'), None)
            alto_ev = [e.get('motivo') for e in ev if e.get('que') == 'ALTO']
            fallo_ev = [e.get('motivo') for e in ev if e.get('que') == 'FALLO']
            t_arm = (arm[0]['t'] + dl) if arm else None
            t_fin_nav = (lleg_ev['t'] + dl) if lleg_ev else ((arm[-1]['t'] + dl) if arm else None)
            nav = [d for d in arm if lleg_ev is None or d['t'] < lleg_ev['t']]
            env = np.array([d.get('enviado') or [0.0, 0.0] for d in nav], float).reshape(-1, 2)
            parado = np.abs(env[:, 0]) < V_PAR
            girando = parado & (np.abs(env[:, 1]) >= W_GIRO)
            tot = np.array([d['tiempos']['total'] for d in arm if d.get('tiempos')], float)
            nom = np.array([d['tiempos']['nominal'] for d in arm if d.get('tiempos')], float)
            tt = np.array([d['t'] for d in arm], float)
            per = np.diff(tt) if len(tt) > 1 else np.zeros(0)
            reg = [c['diag'].get('region_nh') for c in cmpv if c['diag'].get('region_nh')]
            lpf = [bool(c['diag'].get('lp_falla')) for c in cmpv if 'lp_falla' in c['diag']]
            rav = [bool(c['diag'].get('rav_vacio')) for c in cmpv if 'rav_vacio' in c['diag']]
            icp = [d.get('icp', {}) or {} for d in arm]
            ls = [d['loc_stats'] for d in T if d.get('loc_stats')]
            # OT quieto entre arranque propio y llegada/fin
            ts, spv = rr['_sp']
            msk = (ts >= (t_arm or -1e18)) & (ts <= (t_lleg if t_lleg is not None else fin['t']))
            # [exploratorio] alternancia de ω: ticks consecutivos con |ω| ≥ 0.9 y signo contrario
            wv = env[:, 1]
            par_w = (np.abs(wv[1:]) >= 0.9) & (np.abs(wv[:-1]) >= 0.9)
            alt_w = float(np.mean(np.sign(wv[1:][par_w]) != np.sign(wv[:-1][par_w]))) if par_w.any() else None
            # [exploratorio] validación del rumbo: avanzando recto (OT ≥ 0.08 m/s, |ω enviado| < 0.3), la dirección del movimiento
            # medida por OT debe coincidir con el rumbo del robot (diferencial, sin deslizamiento lateral)
            O10 = a10(O)
            vx, vy = np.diff(O10[:, 1]), np.diff(O10[:, 2])
            dtt = np.diff(O10[:, 0])
            tm = O10[1:, 0] - dtt / 2
            spd = np.hypot(vx, vy) / np.maximum(dtt, 1e-6)
            tk_t = np.array([d['t'] + dl for d in arm])
            w_t = np.interp(tm, tk_t, np.abs(np.array([(d.get('enviado') or [0, 0])[1] for d in arm], float))) if len(arm) else np.ones_like(tm)
            sel = (spd >= 0.08) & (w_t < 0.3) & (tm >= tk_t[0]) & (tm <= tk_t[-1]) if len(arm) else np.zeros_like(tm, bool)
            val_r = None
            if sel.sum() >= 10:
                mov = np.arctan2(vy[sel], vx[sel])
                th_ot = np.arctan2(np.interp(tm[sel], O[:, 0], np.sin(O[:, 3])), np.interp(tm[sel], O[:, 0], np.cos(O[:, 3])))
                th_icp = np.arctan2(np.interp(tm[sel], P[:, 0] + dl, np.sin(P[:, 3])), np.interp(tm[sel], P[:, 0] + dl, np.cos(P[:, 3])))
                ang = lambda a: np.degrees(np.abs(np.remainder(a + math.pi, 2 * math.pi) - math.pi))  # noqa: E731
                val_r = dict(n=int(sel.sum()), err_ot_mediana=float(np.median(ang(th_ot - mov))), err_icp_mediana=float(np.median(ang(th_icp - mov))))
            # relevo a bordo: publicaciones en CERO por mando vencido (now − t_env > STALE 0.25 s; timer de 50 ms, nucleo_relevo.emit)
            drl = [e for e in T if e.get('k') == 'diag_relevo']
            venc = (drl[-1]['cont'].get('vencido', 0) - drl[0]['cont'].get('vencido', 0)) if len(drl) > 1 else None
            dur_arm = (arm[-1]['t'] - arm[0]['t']) if len(arm) > 1 else None
            rr.update(frac_alternancia_w=alt_w, validacion_rumbo=val_r, relevo_vencidos=venc,
                      relevo_s_en_cero_por_vencido=None if venc is None else 0.05 * venc,
                      relevo_frac_en_cero_por_vencido=None if (venc is None or not dur_arm) else 0.05 * venc / dur_arm)
            # mando «esquina» de P_AHV (v ≈ 0.09, |ω| ≥ 1) y si el robot lo ejecuta (odometría ~0.2 s después)
            esq = [i for i, d in enumerate(nav) if 0.08 <= (d.get('enviado') or [0, 0])[0] <= 0.105 and abs(d['enviado'][1]) >= 1.0]
            def _quieto(i):
                nx = nav[min(i + 2, len(nav) - 1)]
                return abs(nx['vw'][0]) < 0.01 and abs(nx['vw'][1]) < 0.1
            movs = [i for i, d in enumerate(nav) if (d.get('enviado') or [0, 0])[0] >= 0.02]
            rr.update(frac_mando_esquina=len(esq) / max(len(nav), 1),
                      frac_esquina_sin_moverse=(sum(_quieto(i) for i in esq) / len(esq)) if esq else None,
                      frac_avance_sin_moverse=(sum(_quieto(i) for i in movs) / len(movs)) if movs else None)
            rr.update(desfase_reloj_s=dl, loc_error=err, t_armado=t_arm, retardo_armado=(t_arm - arr['t']) if t_arm else None,
                      t_llegada_desde_armado=(t_lleg - t_arm) if (t_lleg is not None and t_arm) else None,
                      llego_declarado=lleg_ev is not None, alto=alto_ev, fallo=fallo_ev or None,
                      n_ticks_armado=len(arm), n_ticks_nav=int(len(nav)),
                      frac_detenido=float(parado.mean()) if len(nav) else None,
                      frac_giro_sitio=float(girando.mean()) if len(nav) else None,
                      frac_quieto_ot=float(np.mean(spv[msk] < V_PAR)) if msk.any() else None,
                      inversiones_por_min=60 * inversiones(nav) / max(tt[-1] - tt[0], 1e-9) if len(tt) > 1 else None,
                      computo_ms_p50=pct(tot, 50), computo_ms_p95=pct(tot, 95), computo_ms_max=float(tot.max()) if len(tot) else None,
                      nucleo_ms_p50=pct(nom, 50), nucleo_ms_p95=pct(nom, 95),
                      periodo_ms_p50=1e3 * pct(per, 50) if len(per) else None, periodo_ms_p95=1e3 * pct(per, 95) if len(per) else None,
                      frac_ciclos_mayor_150ms=float(np.mean(per > 0.15)) if len(per) else None,
                      region_nh={k: reg.count(k) / max(len(reg), 1) for k in ('A1', 'A2', 'B')}, frac_lp_falla=float(np.mean(lpf)) if lpf else None,
                      frac_rav_vacio=float(np.mean(rav)) if rav else None,
                      icp_ok=float(np.mean([bool(i.get('ok')) for i in icp])) if icp else None,
                      loc_stats=ls[-1] if ls else None,
                      evento_comparador=dict(metodo=ev_c.get('metodo'), config=ev_c.get('config'), kw=ev_c.get('kw'), T_nh=ev_c.get('T_nh'),
                                             semilla=ev_c.get('semilla'), puro=ev_c.get('puro'), sin_bloqueos=ev_c.get('sin_bloqueos'),
                                             desconocidos=ev_c.get('desconocidos'), fuente_pose=ev_c.get('fuente_pose'),
                                             hashes=ev_c.get('hashes_comparadores')) if ev_c else None,
                      args=next((d['args'] for d in T if d.get('k') == 'inicio'), None))
        rr.pop('_sp')
        res['robots'][r] = rr
    # rumbo para la huella
    rumbo_fuente = {}
    for r in robots:
        e = res['robots'][r].get('loc_error')
        rumbo_fuente[r] = 'ot' if (e is None or e['rumbo_med'] <= TOL_RUMBO) else 'icp'
    res['rumbo_huella'] = rumbo_fuente
    def rumbo_en(r, tl):
        if rumbo_fuente[r] == 'ot' or r not in REG:
            return interp_ot(OT[r], tl)[2]
        P, dl = REG[r]['P'], REG[r]['dl']
        c = np.interp(tl, P[:, 0] + dl, np.cos(P[:, 3]))
        s = np.interp(tl, P[:, 0] + dl, np.sin(P[:, 3]))
        return np.arctan2(s, c)
    import itertools
    for i, j in itertools.combinations(robots, 2):
        A = OT[i]
        tl = A[:, 0][::2]
        xi, yi, _ = interp_ot(A, tl)
        xj, yj, _ = interp_ot(OT[j], tl)
        ok = (tl >= OT[j][0, 0]) & (tl <= OT[j][-1, 0])
        tl, xi, yi, xj, yj = tl[ok], xi[ok], yi[ok], xj[ok], yj[ok]
        dc = np.hypot(xi - xj, yi - yj)
        ti, tj = rumbo_en(i, tl), rumbo_en(j, tl)
        cerca = dc < 1.0                      # exacta en todo cuadro con centros a < 1 m (si no, la huella es > 0.5 m)
        hm = math.inf
        # distancia EXACTA entre huellas (SAT / punto-segmento): `HU.distancia` devuelve, con centros a > 2·RADIO_MAX, sólo la cota
        # inferior d_centros − 2·RADIO_MAX (≈ 0 a 0.47 m), que no es la distancia real (en analisis_fisico eso da «dudosos» de más)
        Ai, Bj = np.empty_like(HU.POLI), np.empty_like(HU.POLI)
        for k in np.flatnonzero(cerca):
            HU._trans(HU.POLI, xi[k], yi[k], ti[k], Ai)
            HU._trans(HU.POLI, xj[k], yj[k], tj[k], Bj)
            hm = min(hm, HU._distancia(Ai, Bj))
        kmin = int(np.argmin(dc))
        res['pares']['%d-%d' % (i, j)] = dict(centros_min=float(dc[kmin]), t_centros_min=float(tl[kmin] - t0c), huella_min=float(hm),
                                              clase='contacto' if hm <= -DUDA else ('dudoso' if hm <= DUDA else 'libre'))
    res['contacto_robot'] = any(v['clase'] == 'contacto' for v in res['pares'].values())
    res['contacto_dudoso'] = any(v['clase'] == 'dudoso' for v in res['pares'].values())
    res['centros_min'] = min(v['centros_min'] for v in res['pares'].values())
    res['huella_min'] = min(v['huella_min'] for v in res['pares'].values())
    # fantasmas por tick (pistas en el marco mundo contra OT de los OTROS robots)
    for r, G in REG.items():
        dl = G['dl']
        nt = nf = nq = nm = 0
        n_f_cerca = n_cerca_es_f = n_ticks = 0
        n_fant_066 = 0
        visto_real = []
        porfuente = dict(movil_fant=0, quieta_fant=0, movil_real=0, quieta_real=0)
        lleg = next((e['t'] for e in G['T'] if e.get('k') == 'evento' and e.get('que') == 'LLEGO'), math.inf)
        for d in G['arm']:
            if d['t'] >= lleg:
                break
            tl = d['t'] + dl
            otros = [(o, interp_ot(OT[o], np.array([tl]))) for o in robots if o != r and OT[o][0, 0] <= tl <= OT[o][-1, 0]]
            pos = [(o, float(p[0][0]), float(p[1][0])) for o, p in otros]
            ps = d.get('pistas') or []
            pose = d.get('pose')
            n_ticks += 1
            mejor = None
            for p in ps:
                dd = min((math.hypot(p['p'][0] - x, p['p'][1] - y) for _, x, y in pos), default=math.inf)
                fant = dd > D_FANT
                nt += 1
                nf += fant
                nm += bool(p['movil'])
                nq += not p['movil']
                porfuente[('movil_' if p['movil'] else 'quieta_') + ('fant' if fant else 'real')] += 1
                if mejor is None or p['d'] < mejor[0]:
                    mejor = (p['d'], fant)
                if fant and p['d'] <= 0.66 + 0.3:
                    n_fant_066 += 1
            if mejor is not None and mejor[0] <= 1.5:
                n_f_cerca += 1
                n_cerca_es_f += mejor[1]
            # ¿se ve cada robot real a < 1.5 m?
            if pose:
                for o, x, y in pos:
                    if math.hypot(x - pose[0], y - pose[1]) <= 1.5:
                        visto_real.append(any(math.hypot(p['p'][0] - x, p['p'][1] - y) <= D_FANT for p in ps))
        res['robots'][r]['fantasmas'] = dict(
            ticks=n_ticks, pistas_por_tick=nt / max(n_ticks, 1), frac_pistas_fantasma=nf / max(nt, 1), frac_pistas_quietas=nq / max(nt, 1),
            por_clase=porfuente, frac_ticks_pista_mas_cercana_fantasma=(n_cerca_es_f / n_f_cerca) if n_f_cerca else None,
            pistas_fantasma_a_menos_096m_por_tick=n_fant_066 / max(n_ticks, 1),
            frac_robot_real_cercano_rastreado=float(np.mean(visto_real)) if visto_real else None)
    return res, OT, REG


def main():
    from scipy.spatial import cKDTree
    mapa = np.load(RAIZ / 'arena_loc' / 'mapa_arena_20261119b.npz')['puntos']
    mapa_kd = cKDTree(mapa)
    vent = {}
    for t in TAGS:
        L = leer_jsonl(SES / ('%s_lanzador.jsonl' % t))
        vent[t] = (next(d for d in L if d['k'] == 'arranque')['t'], [d for d in L if d['k'] == 'fin'][-1]['t'])
    OTall = cargar_ot(vent)
    R = []
    for t in TAGS:
        res, _, _ = analizar(t, OTall[t], mapa_kd)
        R.append(res)
        print('==', t)
        for r, v in res['robots'].items():
            print('  r%d llega015 %s t_mov %s d_fin %.2f rec/recta %.2f det %s giro %s cmp p50/p95 %s/%s per p50/p95 %s/%s δ %s loc %s' % (
                r, v['llega_015'], None if v['t_llegada_desde_mov'] is None else round(v['t_llegada_desde_mov'], 1), v['d_final'],
                v['recorrido_sobre_recta'], None if v.get('frac_detenido') is None else round(v['frac_detenido'], 2),
                None if v.get('frac_giro_sitio') is None else round(v['frac_giro_sitio'], 2),
                None if v.get('computo_ms_p50') is None else round(v['computo_ms_p50'], 1),
                None if v.get('computo_ms_p95') is None else round(v['computo_ms_p95'], 1),
                None if v.get('periodo_ms_p50') is None else round(v['periodo_ms_p50']),
                None if v.get('periodo_ms_p95') is None else round(v['periodo_ms_p95']),
                None if v.get('desfase_reloj_s') is None else round(v['desfase_reloj_s'], 2),
                None if v.get('loc_error') is None else {k: round(x, 3) for k, x in v['loc_error'].items()}))
        print('  pares', {k: (round(v['centros_min'], 3), round(v['huella_min'], 3), v['clase']) for k, v in res['pares'].items()},
              'rumbo', res['rumbo_huella'])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'metricas.json').write_text(json.dumps(R, indent=1, ensure_ascii=False, default=float))
    print('guardado', OUT / 'metricas.json')


if __name__ == '__main__':
    main()
