#!/usr/bin/env python3
"""[findings §AAAAAA-133, I4] Análisis físico ADAPTADO (sirve para la serie §132 del paquete 2 y para las corridas del paquete 3).

Usa SIN modificarlos `comparadores/analisis_serie_20261127` (alineación OT, llegada, huellas, estructura) y las funciones de
`despliegue_marco/post148/analizar_fisico_b12` (M1–M5, bandas B5, calificación). Cambios declarados en §133 I4:
  - `tiempos['nominal']` ausente en V15a -> se rellena con `total` sólo para que el script no se caiga (enmienda 3 de §131);
  - salida ≤ 0.25 m con rumbo LIBRE (≤ 0.15 m en mrc_V15a_MN_1 y mrc_AVOCADO_A_MN_1, como se declaró en §132);
  - G-arm: dispersión de armado ≤ 3 s (antes 2 s);
  - estrato = conjunto de robots de la corrida; M1 al final y M1_90 (a ≤ 0.25 m de la meta a los 90 s del primer armado, o al final
    si terminó antes);
  - guardia OptiTrack por robot: inclinación mediana del cuerpo ≤ 20° y |OT − ICP| mediana ≤ 0.15 m; si falla, los contactos OT con
    ese robot no cuentan (se reporta además la pista LIDAR más cercana como respaldo descriptivo);
  - vigía de actuación (la regla I3 aplicada fuera de línea): robot con mando sin movimiento ≥ 8 s seguidos = fallo de hardware;
    M1 se da también sin esos robots;
  - periodo real del lazo (p50/p95) y la cadena de mando del escudo (intervención idx > 0, freno total idx ≥ 4) por robot.
Uso (desde theory_sim):
  SWAN_SESION=sesion_AAAAMMDD .venv-rl/bin/python -m despliegue_marco3.analisis.analizar_fisico_m3 [--tags t1,...] [--prefijo mrc_]
  SWAN_SESION=sesion_AAAAMMDD .venv-rl/bin/python -m despliegue_marco3.analisis.analizar_fisico_m3 --g4p mrcpre_BBPSO_0_M0_HHMMSS
Salida: despliegue_marco3/resultados/fisico_m3/<sesion>/metricas.json
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from despliegue_marco.post148 import analizar_fisico_b12 as AF  # noqa: E402
from despliegue_marco3 import abordo_m3 as A3  # noqa: E402

TOL_SAL = 0.25
TOL_SAL_TAG = {'mrc_V15a_MN_1': 0.15, 'mrc_AVOCADO_A_MN_1': 0.15}
ARMADO_MAX = 3.0
INCL_MAX, OT_ICP_MAX = 20.0, 0.15
H90 = 90.0
LLEGA_PROT = 0.25


def chequeo_salida(arr, sentido, tol):
    otro = 'regreso' if sentido == 'ida' else 'ida'
    sal = {p['robot']: tuple(p['meta']) for p in json.loads((RAIZ / 'comparadores' / ('plan_comparacion_%s.json' % otro)).read_text())}
    out = {}
    for r, (x, y, th, *_) in (arr.get('inicio') or {}).items():
        sx, sy = sal[int(r)]
        d = math.hypot(x - sx, y - sy)
        out[int(r)] = dict(d=d, ok=bool(d <= tol))
    return out


def vigia_offline(T):
    """aplica A3.Vigia a los ticks ARMADO del registro; devuelve (t_aviso, t_alto) relativos al primer armado o None."""
    v = A3.Vigia()
    arm = [d for d in T if d.get('k') == 'tick' and d.get('estado') == 'ARMADO']
    if not arm:
        return None, None
    t0 = arm[0]['t']
    aviso = alto = None
    for d in arm:
        od = d.get('odom') if isinstance(d.get('odom'), dict) else None
        e = v.paso(d['t'], True, d.get('enviado'), None if od is None else od.get('vw'))
        if e == 'aviso' and aviso is None:
            aviso = d['t'] - t0
        if e == 'alto' and alto is None:
            alto = d['t'] - t0
    return aviso, alto


def hashes_ok(T):
    """paquete 3: hashes_m3 del evento «m3» = manifiesto_m3; paquete 2: hashes_b12 = manifiesto_b12 (como analizar_fisico_b12)."""
    m3 = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'm3'), None)
    b12 = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'b12'), None)
    ok_b12 = b12 is not None and b12.get('hashes_b12') == AF.HASHES_B12
    if m3 is None:
        return ok_b12
    ref = json.loads(A3.MANIFIESTO.read_text()) if A3.MANIFIESTO.exists() else None
    return ok_b12 and ref is not None and m3.get('hashes_m3') == ref


def lazo_y_escudo(T):
    arm = [d for d in T if d.get('k') == 'tick' and d.get('estado') == 'ARMADO']
    lleg = next((e['t'] for e in T if e.get('k') == 'evento' and e.get('que') == 'LLEGO'), math.inf)
    nav = [d for d in arm if d['t'] < lleg]
    tt = np.array([d['t'] for d in arm], float)
    per = np.diff(tt) * 1e3 if len(tt) > 1 else np.zeros(0)
    idx = np.array([(d.get('escudo') or {}).get('idx', 0) or 0 for d in nav], float)
    pista = [min((p['d'] for p in (d.get('pistas') or []) if p.get('d') is not None), default=math.inf) for d in nav]
    return dict(periodo_p50_ms=float(np.percentile(per, 50)) if len(per) else None,
                periodo_p95_ms=float(np.percentile(per, 95)) if len(per) else None,
                frac_periodo_gt_150=float(np.mean(per > 150)) if len(per) else None,
                escudo_interviene=float(np.mean(idx > 0)) if len(idx) else None,
                escudo_frena=float(np.mean(idx >= 4)) if len(idx) else None,
                pista_lidar_min=float(min(pista)) if pista and math.isfinite(min(pista)) else None)


def g4p(ses, tag):
    """G4′ (§133 I5): en la pasada --precalentar del brazo, por robot: periodo p95 ≤ 130 ms y periodos > 150 ms ≤ 5 %."""
    from comparadores import analisis_serie_20261127 as AS
    ok = True
    fs = sorted(ses.glob('%s_r[0-9].jsonl' % tag))
    if not fs:
        print('G4′: no hay registros %s_r*.jsonl en %s (¿bajaste la pasada?)' % (tag, ses))
        return False
    for f in fs:
        per = np.array([d['periodo'] for d in AS.leer_jsonl(f) if d.get('k') == 'm3_tick' and d.get('periodo') is not None]) * 1e3
        if len(per) < 50:
            print('G4′ %s: sólo %d periodos (¿corrió con abordo_m3?)' % (f.name, len(per)))
            ok = False
            continue
        p95, f150 = float(np.percentile(per, 95)), float(np.mean(per > 150))
        bien = p95 <= 130 and f150 <= 0.05
        ok &= bien
        print('G4′ %-28s periodo p50 %.0f ms  p95 %.0f ms  > 150 ms %.3f  %s' % (f.name, np.median(per), p95, f150, 'PASA' if bien else 'FALLA'))
    print('G4′', 'PASA' if ok else 'FALLA')
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--g4p', metavar='TAG_PRECALENTAR', help='sólo la precondición G4′ sobre una pasada --precalentar')
    ap.add_argument('--tags')
    ap.add_argument('--prefijo', default='mrc_')
    ap.add_argument('--b5', default=str(AF.B5))
    a = ap.parse_args(argv)
    if not os.environ.get('SWAN_SESION'):
        raise SystemExit('falta SWAN_SESION=sesion_AAAAMMDD')
    sesion = os.environ['SWAN_SESION']
    if a.g4p:
        return 0 if g4p(RAIZ / 'despliegue_v14' / 'registros' / sesion, a.g4p) else 1
    from comparadores import analisis_serie_20261127 as AS
    from scipy.spatial import cKDTree
    leer = AS.leer_jsonl

    def leer_jsonl(p):                                     # enmienda 3 de §131
        L = leer(p)
        for d in L:
            ti = d.get('tiempos')
            if isinstance(ti, dict) and 'nominal' not in ti and 'total' in ti:
                ti['nominal'] = ti['total']
                d['_nominal_relleno'] = True
        return L
    AS.leer_jsonl = leer_jsonl
    AS.SES = RAIZ / 'despliegue_v14' / 'registros' / sesion
    AS.OUT = AQUI.parent / 'resultados' / 'fisico_m3' / sesion
    AS.OUT.mkdir(parents=True, exist_ok=True)
    cache_b12 = RAIZ / 'despliegue_marco' / 'resultados' / 'fisico_b12' / sesion / 'ot_ser.npz'
    if not (AS.OUT / 'ot_ser.npz').exists() and cache_b12.exists():
        shutil.copy(cache_b12, AS.OUT / 'ot_ser.npz')       # mismas ventanas -> mismo recorte de OptiTrack
    if a.tags:
        tags = a.tags.split(',')
    else:
        tags = sorted((p.name[:-len('_lanzador.jsonl')] for p in AS.SES.glob('%s*_lanzador.jsonl' % a.prefijo)),
                      key=lambda t: next(d['t'] for d in AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % t)) if d['k'] == 'arranque'))
    tags = [t for t in tags if not t.startswith('mrcpre')]
    AS.BRAZO = {t: AF.brazo_de(t) for t in tags}
    AS.TAGS = tags
    bandas = json.loads(Path(a.b5).read_text())['resumen'] if Path(a.b5).exists() else {}
    mapa_kd = cKDTree(np.load(RAIZ / 'arena_loc' / 'mapa_arena_20261119b.npz')['puntos'])
    vent, ARR = {}, {}
    for t in tags:
        L = AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % t))
        ARR[t] = next(d for d in L if d['k'] == 'arranque')
        vent[t] = (ARR[t]['t'], [d for d in L if d['k'] == 'fin'][-1]['t'])
    OT = AS.cargar_ot(vent)
    filas = []
    for t in tags:
        res, OTr, REG = AS.analizar(t, OT[t], mapa_kd)
        sentido = AF.sentido_de(ARR[t])
        brazo = AF.brazo_de(t)
        robots = sorted(res['robots'])
        R = {}
        for r in robots:
            rr = res['robots'][r]
            x = dict(M1_llega_025=rr['llega_prot_025'], M2_frac_giro_sitio=rr.get('frac_giro_sitio'),
                     M3_contacto_estructura=rr['contacto_estructura'], M4_t_llegada=rr['t_llegada_desde_mov'], d_final=rr['d_final'],
                     t_armado=rr.get('t_armado'), llego_declarado=rr.get('llego_declarado'), alto=rr.get('alto'), fallo=rr.get('fallo'),
                     incl_ot_mediana=rr.get('incl_ot_mediana'), ot_icp_mediana=(rr.get('loc_error') or {}).get('pos_med'))
            x.update(AF.m5(REG[r]['T']) if r in REG else {})
            out = AS.SES / ('%s_r%d.out' % (t, r))
            x['no_arranca'] = out.exists() and 'NO ARRANCA' in out.read_text(errors='replace')
            x['ot_confiable'] = bool(x['incl_ot_mediana'] is not None and x['incl_ot_mediana'] <= INCL_MAX and
                                     x['ot_icp_mediana'] is not None and x['ot_icp_mediana'] <= OT_ICP_MAX)
            if r in REG:
                x['vigia_aviso_s'], x['vigia_alto_s'] = vigia_offline(REG[r]['T'])
                x.update(lazo_y_escudo(REG[r]['T']))
            else:
                x['vigia_aviso_s'] = x['vigia_alto_s'] = None
            x['fallo_hardware'] = bool(x['vigia_alto_s'] is not None and not x['M1_llega_025'])
            R[r] = x
        arm = [R[r]['t_armado'] for r in robots if R[r]['t_armado'] is not None]
        t90 = (min(arm) + H90) if arm else None
        for r in robots:                                  # M1_90
            O = OTr[r]
            if t90 is None or not len(O):
                R[r]['M1_90'] = None
                continue
            k = min(int(np.searchsorted(O[:, 0], t90)), len(O) - 1)
            R[r]['M1_90'] = bool(math.dist(O[k, 1:3], res['robots'][r]['meta']) <= LLEGA_PROT)
        g = [R[r]['M2_frac_giro_sitio'] for r in robots if R[r]['M2_frac_giro_sitio'] is not None]
        M1 = int(sum(R[r]['M1_llega_025'] for r in robots))
        M1_90 = int(sum(bool(R[r]['M1_90']) for r in robots))
        hw = [r for r in robots if R[r]['fallo_hardware']]
        M2 = float(np.median(g)) if len(g) == len(robots) else None
        tol = TOL_SAL_TAG.get(t, TOL_SAL)
        ch = chequeo_salida(ARR[t], sentido, tol) if sentido else {}
        val = dict(armado_a_menos_de_3s=len(arm) == len(robots) and (max(arm) - min(arm)) <= ARMADO_MAX,
                   sin_no_arranca=not any(R[r]['no_arranca'] for r in robots),
                   cero_por_edad_ok=all(R[r].get('frac_cero_por_edad') is not None and R[r]['frac_cero_por_edad'] <= AF.CERO_MAX for r in robots),
                   chequeo_salida_ok=bool(ch) and all(v['ok'] for v in ch.values()),
                   planificador_ok=all(R[r].get('planificador_registrado') == brazo.split('|')[0] for r in robots),
                   registros_a_bordo_todos=all(r in REG for r in robots),
                   hashes_ok=all(r in REG and hashes_ok(REG[r]['T']) for r in robots))
        conf = {r for r in robots if R[r]['ot_confiable']}
        pares_ok = {k: v for k, v in res['pares'].items() if all(int(z) in conf for z in str(k).replace('-', ' ').split())}
        contacto_ok = any(v.get('contacto') for v in pares_ok.values()) if pares_ok else None
        f = dict(tag=t, brazo=brazo, sentido=sentido, estrato='r' + ''.join(str(r) for r in robots), n_robots=len(robots),
                 tol_salida=tol, valida=all(val.values()), validez=val, chequeo_salida=ch,
                 dispersion_armado_s=(max(arm) - min(arm)) if arm else None,
                 M1=M1, M1_90=M1_90, M1_sin_fallo_hw=int(sum(R[r]['M1_llega_025'] for r in robots if r not in hw)),
                 n_sin_fallo_hw=len(robots) - len(hw), fallo_hw=hw, M2=M2,
                 M3=dict(contacto_robot=res['contacto_robot'], contacto_dudoso=res['contacto_dudoso'], huella_min=res['huella_min'],
                         centros_min=res['centros_min'], contacto_robot_ot_confiable=contacto_ok,
                         robots_ot_no_confiable=sorted(set(robots) - conf),
                         contacto_estructura=any(R[r]['M3_contacto_estructura'] for r in robots)),
                 robots=R, pares=res['pares'])
        bd = bandas.get('%s|%s' % (brazo, sentido))
        f['calificacion_B5'] = AF.calificar(M1, M2, bd) if len(robots) == 4 else 'sin banda B5 (estrato de %d robots)' % len(robots)
        filas.append(f)
        print('%-20s %-13s %-7s %-6s válida %-5s M1 %d/%d M1_90 %d  hw %s  Δarm %4.1f s  huella %+.3f  contacto %s%s' % (
            t, brazo, sentido, f['estrato'], f['valida'], M1, len(robots), M1_90, hw or '-',
            f['dispersion_armado_s'] if f['dispersion_armado_s'] is not None else float('nan'), res['huella_min'],
            'sí' if res['contacto_robot'] else ('dudoso' if res['contacto_dudoso'] else 'no'),
            '' if not f['M3']['robots_ot_no_confiable'] else '  (OT no confiable: r%s)' % f['M3']['robots_ot_no_confiable']), flush=True)
        if not f['valida']:
            print('    validez:', {k: v for k, v in val.items() if not v}, flush=True)
    # resumen por brazo y estrato (sólo corridas válidas)
    tabla = defaultdict(lambda: dict(corridas=0, robots=0, M1=0, M1_90=0, M1_sin_hw=0, n_sin_hw=0, contactos_ot_confiable=0,
                                     t_llegada=[], escudo=[], periodo_p95=[]))
    for f in filas:
        if not f['valida']:
            continue
        k = '%s|%s' % (f['brazo'], f['estrato'])
        s = tabla[k]
        s['corridas'] += 1
        s['robots'] += f['n_robots']
        s['M1'] += f['M1']
        s['M1_90'] += f['M1_90']
        s['M1_sin_hw'] += f['M1_sin_fallo_hw']
        s['n_sin_hw'] += f['n_sin_fallo_hw']
        s['contactos_ot_confiable'] += int(bool(f['M3']['contacto_robot_ot_confiable']))
        for r in f['robots'].values():
            if r['M4_t_llegada'] is not None:
                s['t_llegada'].append(r['M4_t_llegada'])
            if r.get('escudo_interviene') is not None:
                s['escudo'].append(r['escudo_interviene'])
            if r.get('periodo_p95_ms') is not None:
                s['periodo_p95'].append(r['periodo_p95_ms'])
    resumen = {}
    print('\nRESUMEN (corridas válidas)  brazo|estrato: corridas, M1/robots, M1_90, M1 sin fallo hw, contactos (OT confiable), '
          'T llegada mediana, escudo, periodo p95')
    for k in sorted(tabla):
        s = tabla[k]
        resumen[k] = dict(corridas=s['corridas'], robots=s['robots'], M1=s['M1'], M1_90=s['M1_90'], M1_sin_hw=s['M1_sin_hw'],
                          n_sin_hw=s['n_sin_hw'], contactos_ot_confiable=s['contactos_ot_confiable'],
                          t_llegada_mediana=float(np.median(s['t_llegada'])) if s['t_llegada'] else None,
                          escudo_interviene_media=float(np.mean(s['escudo'])) if s['escudo'] else None,
                          periodo_p95_mediana=float(np.median(s['periodo_p95'])) if s['periodo_p95'] else None)
        z = resumen[k]
        print('  %-26s %d  %2d/%-2d  %2d  %2d/%-2d  %d  %s  %s  %s' % (
            k, z['corridas'], z['M1'], z['robots'], z['M1_90'], z['M1_sin_hw'], z['n_sin_hw'], z['contactos_ot_confiable'],
            '%.1f s' % z['t_llegada_mediana'] if z['t_llegada_mediana'] is not None else 'n/d',
            '%.2f' % z['escudo_interviene_media'] if z['escudo_interviene_media'] is not None else 'n/d',
            '%.0f ms' % z['periodo_p95_mediana'] if z['periodo_p95_mediana'] is not None else 'n/d'))
    sal = AS.OUT / 'metricas.json'
    sal.write_text(json.dumps(dict(prerregistro='findings §AAAAAA-133 I4', sesion=sesion,
                                   script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), resumen=resumen, corridas=filas),
                              indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    print('guardado', sal)


if __name__ == '__main__':
    sys.exit(main())
