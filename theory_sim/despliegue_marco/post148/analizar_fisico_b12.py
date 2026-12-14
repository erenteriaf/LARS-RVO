#!/usr/bin/env python3
"""[findings §AAAAAA-131, parte 2] Análisis PRERREGISTRADO de las corridas físicas del paquete 2 con el comparador ajustado
(etiquetas mrc_<PLANIFICADOR>_<MARCO>_<n>, p. ej. mrc_V15a_MN_1, mrc_BBPSO_A_MN_1). Descriptivo: no hay inferencia.

Reusa SIN modificarlo `comparadores/analisis_serie_20261127.analizar` (alineación de relojes con OptiTrack, llegada, huella exacta entre
pares, contacto con estructura, fracción de giro en el sitio desde `enviado`). Añade lo prerregistrado en §131:
  M1  robots a ≤ 0.25 m de su meta según OptiTrack al final (llega_prot_025)
  M2  fracción de ticks ARMADO antes de LLEGO con |v| < 0.02 y |ω| ≥ 0.2 (`enviado`); por corrida, mediana sobre robots
  M3  contacto entre huellas (≤ −0.03 contacto, |h| ≤ 0.03 dudoso), contacto con estructura, holgura mínima
  M4  tiempo de llegada (OT ≤ 0.15 m) desde el primer movimiento propio
  M5  del evento marco_fin: cero_por_edad / ticks_enviados, ciclos_lentos / ticks_enviados; dt_tick p95 de marco_tick
Validez: armado a < 2 s entre robots; sin «NO ARRANCA» en los .out; cero_por_edad ≤ 2 %; chequeo de salida desde las poses iniciales
del lanzador (≤ 0.10 m, ± 20°); evento `marco` con el planificador de la etiqueta en cada robot.
Calificación: «consistente» si M1 y M2 caen en las bandas B5 (resultados/b5_escena_149.json) de su brazo y sentido; si no, «discrepante».

Uso (desde theory_sim):
  SWAN_SESION=sesion_AAAAMMDD .venv-rl/bin/python -m despliegue_marco.post148.analizar_fisico_b12 [--tags t1,t2,...] [--b5 ruta]
Sin --tags: todas las mrc_* de la sesión con lanzador, en orden de ejecución. Salida: resultados/fisico_b12/<sesion>/metricas.json.
"""
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

B5 = AQUI.parent / 'resultados' / 'b5_escena_149.json'
TOL_POS, TOL_RUMBO = 0.10, 20.0
ARMADO_MAX, CERO_MAX = 2.0, 0.02
HASHES_B12 = json.loads((AQUI / 'manifiesto_b12.json').read_text())     # sha256 congelados en findings §130/§131


def brazo_de(tag):
    if tag.startswith('mrc_'):
        pl, mc, _ = tag[4:].rsplit('_', 2)
        return '%s|%s' % (pl, mc)
    return tag.split('_')[1]                              # otros formatos (sólo para probar el script con sesiones anteriores)


def sentido_de(arr):
    p = str((arr.get('args') or {}).get('plan', ''))
    return 'ida' if 'ida' in p else ('regreso' if 'regreso' in p else None)


def chequeo_salida(arr, sentido):
    otro = 'regreso' if sentido == 'ida' else 'ida'
    sal = {p['robot']: tuple(p['meta']) for p in json.loads((RAIZ / 'comparadores' / ('plan_comparacion_%s.json' % otro)).read_text())}
    out = {}
    for r, (x, y, th, *_) in (arr.get('inicio') or {}).items():
        sx, sy = sal[int(r)]
        d = math.hypot(x - sx, y - sy)
        c = math.atan2(-sy, -sx)
        dr = math.degrees(math.atan2(math.sin(th - c), math.cos(th - c)))
        out[int(r)] = dict(d=d, rumbo=dr, ok=bool(d <= TOL_POS and abs(dr) <= TOL_RUMBO))
    return out


def m5(T):
    fin = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'marco_fin'), None)
    dts = [d['dt_tick'] for d in T if d.get('k') == 'marco_tick' and d.get('dt_tick') is not None]
    mar = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'marco'), None)
    b12 = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'b12'), None)
    n = (fin or {}).get('ticks_enviados') or 0
    return dict(frac_cero_por_edad=(fin['cero_por_edad'] / n) if fin and n else None,
                frac_ciclos_lentos=(fin['ciclos_lentos'] / n) if fin and n else None,
                dt_tick_p95_ms=1e3 * float(np.percentile(dts, 95)) if dts else None, dt_max_ms=1e3 * fin['dt_max'] if fin else None,
                planificador_registrado=(mar or {}).get('planificador'), marco_registrado=(mar or {}).get('marco'),
                conf_b12=(b12 or {}).get('conf'), hashes_b12=(b12 or {}).get('hashes_b12'))


def cola_M1(M1, banda):
    """P_B5(M1 ≤ m_obs) (enmienda 2: sustituye a la banda discreta, inestable por Monte Carlo)."""
    return float(sum(p for k, p in banda['M1']['pmf'].items() if int(k) <= M1))


def calificar(M1, M2, banda):
    if banda is None or M2 is None:
        return 'sin banda B5' if banda is None else 'sin M2 (faltan registros a bordo)'
    lo, hi = banda['M2']['banda']
    fuera = [x for x, ok in (('M1', cola_M1(M1, banda) >= 0.025), ('M2', lo <= M2 <= hi)) if not ok]
    return 'consistente' if not fuera else 'discrepante (%s)' % ', '.join(fuera)


def g4(ses, tag, limite=0.05):
    """precondición G4 (§131, enmienda 2): en la pasada --precalentar (mrcpre_*), ciclos_lentos / registros tick < 5 % en cada robot."""
    ok, filas = True, {}
    for f in sorted(ses.glob('%s_r*.jsonl' % tag)):
        T = [json.loads(ln) for ln in f.read_text().splitlines() if ln.strip()]
        fin = next((e for e in T if e.get('k') == 'evento' and e.get('que') == 'marco_fin'), None)
        n_tick = sum(1 for d in T if d.get('k') == 'tick')        # §131 enmienda 2: ticks_enviados = 0 con --solo-observar
        frac = fin['ciclos_lentos'] / n_tick if fin and n_tick else None
        x = dict(m5(T), frac_ciclos_lentos=frac)
        bien = frac is not None and frac < limite
        ok &= bien
        filas[f.stem] = dict(frac_ciclos_lentos=x['frac_ciclos_lentos'], dt_tick_p95_ms=x['dt_tick_p95_ms'], dt_max_ms=x['dt_max_ms'], ok=bien)
        print('G4 %-34s ciclos > 100 ms %s  dt p95 %s ms  %s' % (f.stem, x['frac_ciclos_lentos'], x['dt_tick_p95_ms'], 'OK' if bien else 'FALLA'))
    ok &= bool(filas)
    print('G4', 'OK' if ok else 'FALLA (o no hay registros: ¿se bajaron con --bajar?)')
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tags')
    ap.add_argument('--b5', default=str(B5))
    ap.add_argument('--g4', metavar='TAG_PRECALENTAR', help='sólo la precondición G4 sobre una pasada --precalentar')
    a = ap.parse_args(argv)
    if not os.environ.get('SWAN_SESION'):
        raise SystemExit('falta SWAN_SESION=sesion_AAAAMMDD')
    sesion = os.environ['SWAN_SESION']
    if a.g4:
        return 0 if g4(RAIZ / 'despliegue_v14' / 'registros' / sesion, a.g4) else 1
    from comparadores import analisis_serie_20261127 as AS        # lee SWAN_SESION al importarse
    from scipy.spatial import cKDTree
    AS.SES = RAIZ / 'despliegue_v14' / 'registros' / sesion
    AS.OUT = AQUI.parent / 'resultados' / 'fisico_b12' / sesion
    if a.tags:
        tags = a.tags.split(',')
    else:
        tags = sorted((p.name[:-len('_lanzador.jsonl')] for p in AS.SES.glob('mrc_*_lanzador.jsonl')),
                      key=lambda t: next(d['t'] for d in AS.leer_jsonl(AS.SES / ('%s_lanzador.jsonl' % t)) if d['k'] == 'arranque'))
    if not tags:
        raise SystemExit('no hay corridas mrc_* en %s' % AS.SES)
    AS.BRAZO = {t: brazo_de(t) for t in tags}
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
        res, _, REG = AS.analizar(t, OT[t], mapa_kd)
        sentido = sentido_de(ARR[t])
        brazo = brazo_de(t)
        robots = sorted(res['robots'])
        R = {}
        for r in robots:
            rr = res['robots'][r]
            x = dict(M1_llega_025=rr['llega_prot_025'], M2_frac_giro_sitio=rr.get('frac_giro_sitio'),
                     M3_contacto_estructura=rr['contacto_estructura'], M4_t_llegada=rr['t_llegada_desde_mov'], d_final=rr['d_final'],
                     t_armado=rr.get('t_armado'), llego_declarado=rr.get('llego_declarado'), alto=rr.get('alto'), fallo=rr.get('fallo'))
            x.update(m5(REG[r]['T']) if r in REG else {})
            out = AS.SES / ('%s_r%d.out' % (t, r))
            x['no_arranca'] = out.exists() and 'NO ARRANCA' in out.read_text(errors='replace')
            R[r] = x
        g = [R[r]['M2_frac_giro_sitio'] for r in robots if R[r]['M2_frac_giro_sitio'] is not None]
        M1 = int(sum(R[r]['M1_llega_025'] for r in robots))
        M2 = float(np.median(g)) if len(g) == len(robots) else None
        arm = [R[r]['t_armado'] for r in robots if R[r]['t_armado'] is not None]
        ch = chequeo_salida(ARR[t], sentido) if sentido else {}
        val = dict(armado_a_menos_de_2s=len(arm) == len(robots) and (max(arm) - min(arm)) < ARMADO_MAX,
                   sin_no_arranca=not any(R[r]['no_arranca'] for r in robots),
                   cero_por_edad_ok=all(R[r].get('frac_cero_por_edad') is not None and R[r]['frac_cero_por_edad'] <= CERO_MAX for r in robots),
                   chequeo_salida_ok=bool(ch) and all(v['ok'] for v in ch.values()),
                   planificador_ok=all(R[r].get('planificador_registrado') == brazo.split('|')[0] for r in robots),
                   registros_a_bordo_todos=all(r in REG for r in robots),
                   hashes_b12_ok=all(R[r].get('hashes_b12') == HASHES_B12 for r in robots))
        f = dict(tag=t, brazo=brazo, sentido=sentido, valida=all(val.values()), validez=val, chequeo_salida=ch,
                 M1=M1, M2=M2, M3=dict(contacto_robot=res['contacto_robot'], contacto_dudoso=res['contacto_dudoso'],
                                       huella_min=res['huella_min'], centros_min=res['centros_min'],
                                       contacto_estructura=any(R[r]['M3_contacto_estructura'] for r in robots)),
                 calificacion=calificar(M1, M2, bandas.get('%s|%s' % (brazo, sentido))), robots=R, pares=res['pares'])
        bd = bandas.get('%s|%s' % (brazo, sentido))
        f['P_B5_M1_menor_igual'] = cola_M1(M1, bd) if bd else None
        lentos = [R[r].get('frac_ciclos_lentos') for r in robots]
        f['g4_en_marcha'] = (None if any(x is None for x in lentos) else
                             ('se sostiene' if max(lentos) < 0.05 else 'G4 no se sostiene en marcha (descriptivo, no invalida)'))
        filas.append(f)
        print('%-22s %-12s %-8s válida %-5s  M1 %d/4  M2 %s  huella_min %+.3f  contacto %s  ⇒ %s' % (
            t, brazo, sentido, f['valida'], M1, 'n/d' if M2 is None else '%.3f' % M2, res['huella_min'],
            'sí' if res['contacto_robot'] else ('dudoso' if res['contacto_dudoso'] else 'no'), f['calificacion']), flush=True)
        if not f['valida']:
            print('    validez:', {k: v for k, v in val.items() if not v}, flush=True)
    orden = {}                                        # enmienda 2: ¿M2(V15a) < M2(BBPSO_A) en cada sentido? (descriptivo)
    for s in ('ida', 'regreso'):
        v = [f['M2'] for f in filas if f['valida'] and f['sentido'] == s and f['brazo'] == 'V15a|MN' and f['M2'] is not None]
        b = [f['M2'] for f in filas if f['valida'] and f['sentido'] == s and f['brazo'] == 'BBPSO_A|MN' and f['M2'] is not None]
        orden[s] = None if not (v and b) else bool(v[0] < b[0])
    print('orden M2 (V15a < BBPSO_A, primera corrida válida de cada brazo por sentido; descriptivo, P_B5 = 0.83 en ambos):', orden)
    AS.OUT.mkdir(parents=True, exist_ok=True)
    sal = AS.OUT / 'metricas.json'
    sal.write_text(json.dumps(dict(prerregistro='findings §AAAAAA-131', sesion=sesion, b5=str(a.b5),
                                   script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), orden_M2=orden, corridas=filas),
                              indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    print('guardado', sal)


if __name__ == '__main__':
    main()
