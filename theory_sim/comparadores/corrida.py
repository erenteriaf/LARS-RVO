#!/usr/bin/env python3
"""[2026-11-26] Ayudante del operador para el día de pruebas (protocolo físico §3–§5, congelado en findings §AAAAAA-113).

NO cambia nada del protocolo ni de los métodos: arma el comando EXACTO de `despliegue_abordo/lanzar_abordo.py` para la casilla (bloque, k)
de la tabla aleatorizada, revisa con OptiTrack que los 4 robots estén en sus esquinas de salida (|Δ| ≤ 0.10 m, rumbo al centro ± 20°),
corre el lanzador y, al terminar, BAJA los registros a bordo `<tag>_rN.jsonl` al directorio de la sesión (el lanzador no lo hace y
`analisis_fisico.py` los necesita).

Uso (desde theory_sim, con la sesión del día exportada; sin ella se niega para no escribir en la sesión del 19-nov):
  export SWAN_SESION=sesion_AAAAMMDD
  .venv-rl/bin/python -m comparadores.corrida B K            # corrida k (1–8) del bloque B (1–4)
  .venv-rl/bin/python -m comparadores.corrida B K --seco     # sólo muestra el chequeo y el comando
  .venv-rl/bin/python -m comparadores.corrida B 10 --brazo ORCAL     # repetición por §9 (k ≥ 10 con V15, brazo explícito)
  [2026-11-27] export SWAN_ROBOTS=1,3,4 → planes _3r (sin r2); bloques de 9 con V15alfa (findings §AAAAAA-122)
  .venv-rl/bin/python -m comparadores.corrida --pasivo ORCAL [--sentido ida]   # pasivo de §4.3 (20 s, --solo-observar)
  .venv-rl/bin/python -m comparadores.corrida --tabla        # la tabla de bloques y qué casillas ya tienen registro
  .venv-rl/bin/python -m comparadores.corrida --bajar TAG    # vuelve a bajar los registros a bordo de una corrida
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'despliegue_abordo'))

BRAZOS8 = ['V14alfa', 'V14M', 'ORCAL', 'ORCAR', 'AVOCADOL', 'AVOCADOR', 'BBPSOL', 'BBPSOR']
# Tabla de §3 del protocolo; se comprueba contra default_rng(20261124) al importar (si no coincide, el script se niega a correr).
BLOQUES = {
    1: ['AVOCADOL', 'V14alfa', 'BBPSOR', 'AVOCADOR', 'BBPSOL', 'ORCAL', 'ORCAR', 'V14M'],
    2: ['ORCAR', 'V14M', 'ORCAL', 'BBPSOL', 'AVOCADOR', 'BBPSOR', 'V14alfa', 'AVOCADOL'],
    3: ['BBPSOL', 'ORCAL', 'V14alfa', 'BBPSOR', 'V14M', 'ORCAR', 'AVOCADOL', 'AVOCADOR'],
    4: ['AVOCADOL', 'AVOCADOR', 'BBPSOR', 'V14alfa', 'BBPSOL', 'ORCAR', 'V14M', 'ORCAL'],
}
SENTIDO = {1: 'ida', 2: 'regreso', 3: 'ida', 4: 'regreso'}
# Argumentos EXACTOS del lanzador por brazo (§5). BBPSOVL = voraz literal, opcional.
ARGS = {
    'V14alfa': ['--modo', 'alfa', '--paquete', 'v14s', '--r-robot', '0.18'],
    'V14M': ['--modo', 'mov', '--paquete', 'v14s', '--r-robot', '0.18'],
    'ORCAL': ['--metodo', 'orca', '--config', 'literal'],
    'ORCAR': ['--metodo', 'orca', '--config', 'reajustado'],
    'AVOCADOL': ['--metodo', 'avocado', '--config', 'literal'],
    'AVOCADOR': ['--metodo', 'avocado', '--config', 'reajustado'],
    'BBPSOL': ['--metodo', 'bbpso', '--config', 'literal'],
    'BBPSOR': ['--metodo', 'bbpso', '--config', 'reajustado'],
    'BBPSOVL': ['--metodo', 'bbpso_voraz', '--config', 'literal'],
    'V15alfa': ['--modo', 'alfa', '--variante', 'aprendida'],          # [2026-11-27] §8 del protocolo + findings §AAAAAA-121/122
}
LANZADOR = {b: 'despliegue_abordo/lanzar_abordo.py' for b in ARGS}
LANZADOR['V15alfa'] = 'despliegue_v15/lanzar_abordo_v15.py'
# [2026-11-27] robots del día (findings §AAAAAA-122): `export SWAN_ROBOTS=1,3,4` usa plan_comparacion_<sentido>_3r.json (sin r2)
ROBOTS = tuple(int(x) for x in os.environ.get('SWAN_ROBOTS', '1,2,3,4').split(','))
if ROBOTS not in ((1, 2, 3, 4), (1, 3, 4)):
    raise SystemExit('SWAN_ROBOTS debe ser 1,2,3,4 o 1,3,4 (findings §AAAAAA-122)')
SUFIJO = '' if ROBOTS == (1, 2, 3, 4) else '_3r'
TOL_POS = 0.10
TOL_RUMBO = 20.0
DURACION = 90


def _verificar_tabla():
    r = np.random.default_rng(20261124)
    for b in range(1, 5):
        if [BRAZOS8[i] for i in r.permutation(8)] != BLOQUES[b]:
            raise SystemExit('la tabla de bloques no coincide con default_rng(20261124): NO correr')


_verificar_tabla()

V15_POS = [1, 9, 2, 1]          # sorteo de §8 con default_rng(20261126), regla de findings §AAAAAA-122


def _bloques_dia():
    r = np.random.default_rng(20261126)
    pos = [int(r.integers(1, 10)) for _ in range(4)]
    if pos != V15_POS:
        raise SystemExit('el sorteo de V15 no coincide con default_rng(20261126): NO correr')
    return {b: BLOQUES[b][:pos[b - 1] - 1] + ['V15alfa'] + BLOQUES[b][pos[b - 1] - 1:] for b in range(1, 5)}


BLOQUES_DIA = _bloques_dia()


def plan_de(sentido):
    return AQUI / ('plan_comparacion_%s%s.json' % (sentido, SUFIJO))


def salidas(sentido):
    """esquina de salida de cada robot = la meta del sentido contrario."""
    otro = 'regreso' if sentido == 'ida' else 'ida'
    return {p['robot']: tuple(p['meta']) for p in json.loads(plan_de(otro).read_text())}


def sesion():
    if not os.environ.get('SWAN_SESION'):
        raise SystemExit('falta `export SWAN_SESION=sesion_AAAAMMDD` (si no, todo iría a la sesión del 19-nov)')
    from analisis_arena import corrida_20261119 as SUP
    return SUP


def chequeo_salida(SUP, sentido):
    import lanzar_abordo as LA
    import time
    if not SUP.CSV_OT.exists():
        return False, ['no existe %s: ¿corre ot_difusor.py con --csv %s?' % (SUP.CSV_OT, SUP.CSV_OT)]
    fr = LA.ultimo_cuadro(SUP.FlujoCSV(SUP.CSV_OT))
    ok, lineas = True, []
    for r, (sx, sy) in sorted(salidas(sentido).items()):
        b = SUP.CAL[r][0]
        if b not in fr or int(fr[b]['valido']) != 1:
            ok = False
            lineas.append('robot%d: OptiTrack no lo ve' % r)
            continue
        if time.monotonic() - float(fr[b]['mono']) > 0.5:
            ok = False
            lineas.append('robot%d: OptiTrack congelado' % r)
            continue
        x, y, th, incl = LA.pose_ot(fr[b], r)
        d = math.hypot(x - sx, y - sy)
        al_centro = math.atan2(-sy, -sx)
        drum = math.degrees(math.atan2(math.sin(th - al_centro), math.cos(th - al_centro)))
        bien = d <= TOL_POS and abs(drum) <= TOL_RUMBO
        ok &= bien
        lineas.append('robot%d: %s  pos (%.2f, %.2f) Δ %.3f m (≤ %.2f) | rumbo vs centro %+.0f° (± %.0f) | incl %.0f°'
                      % (r, 'OK  ' if bien else 'MAL ', x, y, d, TOL_POS, drum, TOL_RUMBO, incl))
    return ok, lineas


def bajar(SUP, tag, robots=ROBOTS):
    falt = []
    for r in robots:
        p = SUP.SES / ('%s_r%d.jsonl' % (tag, r))
        out = subprocess.run([str(ROOT / 'despliegue_abordo' / 'rssh.sh'), 'r%d' % r, 'cat ~/v14a/registros/%s_r%d.jsonl' % (tag, r)],
                             capture_output=True, text=True, timeout=180)
        if out.returncode != 0 or not out.stdout.strip():
            falt.append(r)
            print('  AVISO: no se pudo bajar %s_r%d.jsonl (%s)' % (tag, r, out.stderr.strip()[:120]), flush=True)
            continue
        p.write_text(out.stdout)
        print('  bajado %s (%d líneas)' % (p.name, out.stdout.count('\n')), flush=True)
    return falt


def resumen(SUP, tag, robots=ROBOTS):
    """por robot, del registro a bordo: ICP corregido (%), cómputo del núcleo por tick (p50/p95 ms), periodo real del ciclo y LLEGO/ALTO.
    Sólo informativo para el operador (§4.3); las métricas del estudio son las de analisis_fisico.py."""
    for r in robots:
        p = SUP.SES / ('%s_r%d.jsonl' % (tag, r))
        if not p.exists():
            continue
        tk, ev = [], []
        for ln in p.read_text().splitlines():
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if e.get('k') == 'tick':
                tk.append(e)
            elif e.get('k') == 'evento':
                ev.append(e)
        icp = [t['icp'].get('ok') for t in tk if isinstance(t.get('icp'), dict)]
        tot = sorted(t['tiempos']['total'] for t in tk if isinstance(t.get('tiempos'), dict) and 'total' in t['tiempos'])
        dts = sorted(t['dt_tick'] for t in tk if isinstance(t.get('dt_tick'), (int, float)))
        ts = [t['t'] for t in tk if isinstance(t.get('t'), (int, float))]
        per = sorted(b - a for a, b in zip(ts, ts[1:]))
        q = lambda v, f: v[min(len(v) - 1, int(f * len(v)))] if v else float('nan')   # noqa: E731
        fin = [e.get('que') for e in ev if e.get('que') in ('LLEGO', 'ALTO', 'FALLO')]
        print('  robot%d: ticks %d | ICP ok %s | núcleo p50 %.1f / p95 %.1f ms | tick completo p95 %.0f ms | periodo p50 %.0f / p95 %.0f ms | %s'
              % (r, len(tk), ('%.0f %%' % (100.0 * sum(map(bool, icp)) / len(icp))) if icp else '—', q(tot, .5), q(tot, .95),
                 1e3 * q(dts, .95), 1e3 * q(per, .5), 1e3 * q(per, .95), ','.join(fin) or 'sin LLEGO/ALTO'), flush=True)


def tabla(SUP):
    for b in range(1, 5):
        fila = []
        for k, br in enumerate(BLOQUES_DIA[b], 1):
            tag = 'cmp_B%d_%d_%s' % (b, k, br)
            hecho = (SUP.SES / ('%s_lanzador.jsonl' % tag)).exists()
            fila.append('%d:%s%s' % (k, br, ' ✓' if hecho else ''))
        print('B%d %-7s %s' % (b, SENTIDO[b], ' | '.join(fila)))
    rep = sorted(p.name[:-len('_lanzador.jsonl')] for p in SUP.SES.glob('cmp_B*_lanzador.jsonl')
                 if int(p.name.split('_')[2]) > len(BLOQUES_DIA[int(p.name.split('_')[1][1:])]))
    if rep:
        print('repeticiones §9:', ', '.join(rep))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bloque', nargs='?', type=int)
    ap.add_argument('k', nargs='?', type=int)
    ap.add_argument('--brazo', help='sólo para repeticiones (k ≥ 9) o para confirmar el de la tabla')
    ap.add_argument('--pasivo', metavar='BRAZO', help='pasivo de §4.3: --solo-observar, 20 s')
    ap.add_argument('--sentido', choices=('ida', 'regreso'), default='ida', help='con --pasivo o --serie')
    ap.add_argument('--serie', metavar='BRAZO', help='[2026-11-27 §AAAAAA-127] serie corta: ser_<BRAZO>_<n>, 90 s, fuera de la tabla')
    ap.add_argument('--posicionar', action='store_true', help='[§AAAAAA-127] antes del chequeo, lleva los robots a sus salidas (posicionar_cmp)')
    ap.add_argument('--seco', action='store_true', help='chequeo y comando, sin correr')
    ap.add_argument('--forzar', action='store_true', help='corre aunque el chequeo de salida falle (queda anotado en el registro)')
    ap.add_argument('--mapa', default='mapa_arena_20261119b.npz', help='el MISMO para todos los brazos (§4.1)')
    ap.add_argument('--tabla', action='store_true')
    ap.add_argument('--bajar', metavar='TAG')
    a = ap.parse_args(argv)
    SUP = sesion()
    SUP.SES.mkdir(parents=True, exist_ok=True)
    if a.tabla:
        tabla(SUP)
        return 0
    if a.bajar:
        falt = bajar(SUP, a.bajar)
        resumen(SUP, a.bajar)
        return 1 if falt else 0

    extra = []
    if a.pasivo:
        brazo, sentido = a.pasivo, a.sentido
        if brazo not in ARGS:
            ap.error('brazo %r no está en %s' % (brazo, list(ARGS)))
        n = 1
        while (SUP.SES / ('pas_%s_%d_lanzador.jsonl' % (brazo, n))).exists():
            n += 1
        tag, dur = 'pas_%s_%d' % (brazo, n), 20
        extra = ['--solo-observar']
    elif a.serie:
        brazo, sentido, dur = a.serie, a.sentido, DURACION
        if brazo not in ARGS:
            ap.error('brazo %r no está en %s' % (brazo, list(ARGS)))
        n = 1
        while (SUP.SES / ('ser_%s_%d_lanzador.jsonl' % (brazo, n))).exists():
            n += 1
        tag = 'ser_%s_%d' % (brazo, n)
    else:
        if a.bloque not in BLOQUES_DIA or a.k is None or a.k < 1:
            ap.error('uso: corrida B K  (B 1–4, K 1–9; K ≥ 10 = repetición con --brazo)')
        sentido, dur = SENTIDO[a.bloque], DURACION
        n = len(BLOQUES_DIA[a.bloque])
        if a.k <= n:
            brazo = BLOQUES_DIA[a.bloque][a.k - 1]
            if a.brazo and a.brazo != brazo:
                ap.error('la casilla B%d k=%d es %s, no %s' % (a.bloque, a.k, brazo, a.brazo))
            previas = [k for k in range(1, a.k) if not (SUP.SES / ('cmp_B%d_%d_%s_lanzador.jsonl' % (a.bloque, k, BLOQUES_DIA[a.bloque][k - 1]))).exists()]
            if previas:
                print('AVISO: faltan casillas previas de este bloque: k = %s (el orden es parte del diseño)' % previas, flush=True)
        else:
            if a.brazo not in ARGS:
                ap.error('una repetición (k ≥ %d) exige --brazo de %s' % (n + 1, list(ARGS)))
            brazo = a.brazo
        tag = 'cmp_B%d_%d_%s' % (a.bloque, a.k, brazo)
        if (SUP.SES / ('%s_lanzador.jsonl' % tag)).exists():
            ap.error('%s ya se corrió (el lanzador no sobreescribe; una repetición va con k ≥ 9)' % tag)

    print('=== %s | %s | %s | %d s | robots %s ===' % (tag, brazo, sentido, dur, ','.join(map(str, ROBOTS))), flush=True)
    if a.posicionar and not a.seco:
        from comparadores import posicionar_cmp
        posicionar_cmp.posicionar(salidas(sentido))
    ok, lineas = chequeo_salida(SUP, sentido)
    print('\n'.join(lineas), flush=True)
    cmd = [str(ROOT / '.venv-rl' / 'bin' / 'python'), str(ROOT / LANZADOR[brazo]), '--tag', tag] + ARGS[brazo] + \
          ['--plan', str(plan_de(sentido).relative_to(ROOT)), '--duracion', str(dur), '--mapa', a.mapa] + extra
    print('comando:', ' '.join(cmd[1:]), flush=True)
    if not ok and not a.forzar:
        print('NO SE CORRE: reposicionar (o --forzar, que se anota).', flush=True)
        return 2
    if a.seco:
        return 0
    with open(SUP.SES / 'corridas_operador.jsonl', 'a') as fh:
        import time
        fh.write(json.dumps(dict(utc=time.time(), tag=tag, brazo=brazo, sentido=sentido, chequeo_ok=ok, forzado=bool(a.forzar and not ok),
                                 chequeo=lineas, comando=cmd[1:]), ensure_ascii=False) + '\n')
    p = subprocess.Popen(cmd, cwd=ROOT)
    while True:
        try:
            rc = p.wait()
            break
        except KeyboardInterrupt:                 # Ctrl-C llega también al lanzador (mismo grupo): él manda ALTO a todos; aquí sólo esperamos
            print('(Ctrl-C: esperando a que el lanzador termine y mande ALTO)', flush=True)
    print('lanzador terminó con código %d; bajando registros a bordo…' % rc, flush=True)
    falt = bajar(SUP, tag)
    try:
        resumen(SUP, tag)
    except Exception as e:                        # noqa: BLE001  (el resumen nunca debe tumbar la corrida ya hecha)
        print('  (resumen no disponible: %s)' % e, flush=True)
    print('LISTO %s%s' % (tag, '' if not falt else ' — FALTAN registros de %s: `--bajar %s`' % (falt, tag)), flush=True)
    return rc


if __name__ == '__main__':
    sys.exit(main())
