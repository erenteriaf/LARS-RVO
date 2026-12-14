"""[Copia 2026-11-19 de corrida_astra.py] Lanzador supervisado con la calibración de la sesión del 19-nov (4 robots, ids 1–4,
q_ref y desfases de registros/sesion_20261119/CALIBRACION.md, todos con --rayos-invertidos, --paquete v14r por omisión).
No modifica el controlador ni las políticas.

Lee el CSV ya abierto de OptiTrack, sin competir por los puertos UDP. Crea ALTO
ante separación, geocerca, datos inválidos/caducados o fallo de un controlador.
--recuperar-separacion sólo permite alejar UN robot de la proximidad inicial:
no permite perder más de 5 mm y restablece 0.50 m al superar 0.55 m.
"""
import argparse
import concurrent.futures
import csv
import io
import itertools
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
DEP = ROOT / 'despliegue_v14'
REG = DEP / 'registros'
sys.path.insert(0, str(ROOT))
from despliegue_v14.alto import alto
from despliegue_v14.enlace import leer_qref, rumbo_ot

SES = REG / 'sesion_20261119'
CSV_OT = SES / 'ot_20261119.csv'
# [2026-11-26] Otra sesión SIN tocar los datos del 19-nov (ot_difusor.py abre su CSV con 'w'): `export SWAN_SESION=sesion_AAAAMMDD`
# -> registros en despliegue_v14/registros/$SWAN_SESION y OptiTrack en $SWAN_SESION/ot.csv. Sin la variable, todo queda como antes.
if os.environ.get('SWAN_SESION'):
    SES = REG / os.environ['SWAN_SESION']
    CSV_OT = SES / 'ot.csv'
CAL = {   # robot: (cuerpo OT, q_ref, desfase de rumbo [°], rayos invertidos)
    1: (1, '0.698545,-0.032425,0.714830,0.001626', -3.3, True),
    2: (2, '0.567417,-0.024503,0.822979,0.011990', -1.04, True),
    3: (3, '-0.995773,0.072779,0.055558,-0.007270', -1.84, True),
    4: (4, '0.865072,-0.028218,0.500852,0.001112', -2.9, True),
}
# [2026-11-27] calibración de OptiTrack POR SESIÓN (findings §AAAAAA-123): si existe $SWAN_SESION/cal_ot.json
# ({"robot": [cuerpo, "q_ref", desfase_grados, rayos_invertidos]}), sustituye a CAL sólo en esa sesión; el 19-nov queda igual.
if os.environ.get('SWAN_SESION') and (SES / 'cal_ot.json').exists():
    CAL = {int(k): (int(v[0]), str(v[1]), float(v[2]), bool(v[3])) for k, v in json.loads((SES / 'cal_ot.json').read_text()).items()
           if not k.startswith('_')}
HEADER = 't_recepcion,cuadro,cuerpo,id,x,y,z,qx,qy,qz,qw,error,valido,mono'.split(',')


class FlujoCSV:
    def __init__(self, path):
        self.f = open(path, 'rb')
        self.f.seek(0, 2)
        self.offset = self.f.tell()
        self.f.seek(max(0, self.offset - 32768))
        if self.f.tell():
            self.f.readline()
        else:
            self.f.readline()
        self.buffer = b''
        self.frame = None
        self.rows = {}
        self.ultimo = None

    def leer(self):
        data = self.buffer + self.f.read()
        lines = data.split(b'\n')
        self.buffer = lines.pop()
        frames = []
        for line in lines:
            if not line:
                continue
            row = dict(zip(HEADER, next(csv.reader([line.decode()]))))
            frame = int(row['cuadro'])
            if self.frame is not None and frame != self.frame:
                self.ultimo = self.rows
                frames.append(self.rows)
                self.rows = {}
            self.frame = frame
            self.rows[int(row['id'])] = row
        return frames


def evaluar(rows, now, umbral=0.50, robots=(1, 2, 3, 4), plano=None):
    poses = {}
    edades = []
    for robot, (body, q, delta, _) in CAL.items():
        if robot not in robots:
            continue
        if body not in rows:
            raise RuntimeError('OptiTrack sin robot%d' % robot)
        r = rows[body]
        age = now - float(r['mono'])
        if not -0.05 <= age <= 0.40:
            raise RuntimeError('OptiTrack caducado r%d: %.3fs' % (robot, age))
        pos = [float(r[k]) for k in ('x', 'y', 'z')]
        quat = [float(r[k]) for k in ('qx', 'qy', 'qz', 'qw')]
        referencia = leer_qref(q)
        relativo = plano is not None and robot == plano['robot']
        if relativo:
            if plano['cuerpo'] != body or abs(pos[2]-plano['z']) > .03:
                raise RuntimeError('altura o cuerpo distinto de la referencia plana')
            referencia = leer_qref(','.join(map(str, plano['quat'])))
        yaw, why = rumbo_ot(pos, quat, referencia)
        if int(r['valido']) != 1:
            raise RuntimeError('OptiTrack sin seguimiento válido r%d' % robot)
        if yaw is None:
            raise RuntimeError('OptiTrack inválido r%d: %s' % (robot, why))
        if max(abs(pos[0]), abs(pos[1])) > 1.70:
            raise RuntimeError('geocerca de supervisión r%d: %s' % (robot, pos[:2]))
        poses[robot] = [*pos[:2], None if relativo else math.degrees(yaw) + delta]
        edades.append(age)
    distancias = {'%d-%d' % (a, b): math.dist(poses[a][:2], poses[b][:2])
                  for a, b in itertools.combinations(poses, 2)}
    if distancias and min(distancias.values()) < umbral:
        raise RuntimeError('separación menor de %.3fm: %s' % (umbral, distancias))
    return poses, distancias, max(edades)


def detener(motivo):
    (DEP / 'ALTO').touch()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        res = list(pool.map(lambda r: (r, alto(47810 + r, motivo=motivo)), CAL))
    return res


def comando(robot, meta, sigma, modo, duracion, tag, inicio_arena=None, dimensiones="3.94,3.94", paquete='v14r'):
    body, q, delta, invert = CAL[robot]
    cmd = [str(DEP / 'controlador.sh'), 'robot%d' % robot, str(47810 + robot),
           '--paquete', paquete, '--modo', modo, '--sigma', str(sigma),
           '--v_max', '0.20', '--meta=' + ','.join(map(str, meta)), '--duracion', str(duracion),
           '--registro', str(SES / ('%s_r%d.jsonl' % (tag, robot)))]
    if inicio_arena is None:
        cmd.extend(['--cuerpo-ot', str(body), '--ot-qref=' + q, '--desfase-rumbo=' + str(delta),
                    '--puerto-ot', str(47910 + robot)])
    else:
        cmd.extend(['--fuente-pose', 'arena', '--inicio-arena=' + ','.join(map(str, inicio_arena)),
                    '--dimensiones-arena=' + dimensiones])
    if invert:
        cmd.append('--rayos-invertidos')
    return cmd


def resumen(tag):
    resultado = {}
    for path in sorted(SES.glob(tag + '_r[1234].jsonl')):
        records = [json.loads(line) for line in path.read_text().splitlines()]
        ticks = [x for x in records if x.get('k') == 'tick']
        activos = [x for x in ticks if x.get('estado') == 'ARMADO' and x.get('llegada') == 'NAVEGAR']
        armado = next((x['t'] for x in records if x.get('que') == 'ARMADO'), None)
        llegada = next((x['t'] for x in records if x.get('que') == 'LLEGO'), None)
        fin = next((x for x in reversed(records) if x.get('k') == 'fin'), {})
        inv, last = 0, 0
        for x in activos:
            w = (x.get('cmd') or [0, 0])[1]
            if abs(w) >= 0.2:
                sign = 1 if w > 0 else -1
                inv += bool(last and sign != last)
                last = sign
        n = len(activos)
        resultado[path.stem.rsplit('_', 1)[1]] = dict(
            armado=armado is not None, llego=llegada is not None,
            tiempo_llegada=None if llegada is None or armado is None else round(llegada-armado, 2),
            d_final=ticks[-1].get('d_meta') if ticks else None,
            pose_final=ticks[-1].get('pose') if ticks else None,
            escudo_pct=round(100*sum(x.get('cat') == 'ESCUDO' for x in activos)/n, 1) if n else None,
            parado_pct=round(100*sum(abs((x.get('vw') or [0])[0]) < 0.02 for x in activos)/n, 1) if n else None,
            pausa_pct=round(100*sum(x.get('cat') == 'PARADA' for x in activos)/n, 1) if n else None,
            inversiones_mando=inv, estado=fin.get('estado'), alto_confirmado=fin.get('alto_confirmado'))
    return resultado


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--modo', choices=['nominal', 'alfa', 'mov'], default='nominal')
    ap.add_argument('--plan', required=True, help='JSON [{"robot":4,"meta":[1.5,1.2],"sigma":0.5}]')
    ap.add_argument('--referencia-plana', type=str, help='JSON de postura plana verificada para el supervisor (sólo fuente arena)')
    ap.add_argument('--fuente-pose', choices=('arena','optitrack'), default='optitrack')
    ap.add_argument('--dimensiones-arena', default='3.94,3.94')
    ap.add_argument('--duracion', type=float, default=60)
    ap.add_argument('--rodeo', action='store_true')
    ap.add_argument('--hasta-llegar', action='store_true')
    ap.add_argument('--recuperar-separacion', action='store_true')
    ap.add_argument('--retirar-alto', action='store_true')
    ap.add_argument('--vigilar', type=int, nargs='+', choices=[1, 2, 3, 4], default=[1, 2, 3, 4])
    ap.add_argument('--paquete', choices=('v13b', 'v14r'), default='v14r')
    a = ap.parse_args()
    plano = None
    if a.referencia_plana:
        if a.fuente_pose != 'arena':
            ap.error('la referencia plana sólo es para supervisar un ensayo con localización interna')
        plano = json.loads(Path(a.referencia_plana).read_text())
    if not a.tag.replace('_', '').isalnum():
        ap.error('tag sólo letras/números/_')
    plan = json.loads(a.plan)
    if not plan or len({p['robot'] for p in plan}) != len(plan):
        ap.error('plan vacío o robots duplicados')
    if a.recuperar_separacion and len(plan) != 1:
        ap.error('recuperación sólo con un robot')
    if any(p['robot'] not in a.vigilar for p in plan):
        ap.error('vigilar todos los robots que se mueven')
    if a.recuperar_separacion and len(set(a.vigilar)) < 2:
        ap.error('recuperar separación requiere vigilar al menos dos robots')
    commands = []
    from despliegue_v14.controlador_v14 import parse_args
    for p in plan:
        inicio = p.get('inicio')
        if (a.fuente_pose == 'arena') != (inicio is not None):
            ap.error('cada robot en modo arena requiere inicio explícito [x,y] de la formación')
        cmd = comando(p['robot'], p['meta'], p.get('sigma', 0.5), a.modo, a.duracion, a.tag,
                      inicio, a.dimensiones_arena, a.paquete)
        if a.rodeo:
            cmd.append('--rodeo')
        if a.hasta_llegar:
            cmd.append('--hasta-llegar')
        parse_args(['--robot', cmd[1], '--puerto', cmd[2], *cmd[3:]])
        if (SES / ('%s_r%d.jsonl' % (a.tag, p['robot']))).exists():
            ap.error('registro ya existente')
        commands.append(cmd)
    monitor = SES / (a.tag + '_supervision.jsonl')
    procs, outs = [], []
    reason = 'terminación normal'
    mins = {}
    started = time.monotonic()
    def signal_stop(s, _f):
        raise RuntimeError('señal %d' % s)
    signal.signal(signal.SIGTERM, signal_stop)
    signal.signal(signal.SIGINT, signal_stop)
    with open(monitor, 'x') as log:
        def event(k, **kw):
            log.write(json.dumps(dict(k=k, t=time.monotonic(), **kw), ensure_ascii=False) + '\n')
            log.flush()
        try:
            flow = FlujoCSV(CSV_OT)
            flow.leer()
            poses, ds, age = evaluar(flow.ultimo or {}, time.monotonic(), 0.46, a.vigilar, plano)
            threshold = 0.50
            if a.recuperar_separacion:
                threshold = max(0.48, min(ds.values()) - 0.005)
            evaluar(flow.ultimo, time.monotonic(), threshold, a.vigilar, plano)
            event('inicio', args=vars(a), poses=poses, distancias=ds, umbral=threshold,
                  csv_offset=flow.offset, comandos=commands)
            print(json.dumps(dict(inicio=poses, distancias=ds, umbral=threshold)), flush=True)
            if (DEP / 'ALTO').exists():
                if not a.retirar_alto:
                    raise RuntimeError('ALTO presente; falta --retirar-alto')
                (DEP / 'ALTO').unlink()
            for cmd in commands:
                out = open(Path(cmd[cmd.index('--registro') + 1]).with_suffix('.out'), 'x')
                outs.append(out)
                procs.append(subprocess.Popen(cmd, cwd=DEP, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT))
            last_print = 0
            while any(p.poll() is None for p in procs):
                if (DEP / 'ALTO').exists():
                    raise RuntimeError('ALTO externo')
                frames = flow.leer()
                # El CSV llega por lotes: la frescura corresponde al cuadro más
                # reciente; un cuadro histórico del mismo lote no es una pérdida.
                evaluar(flow.ultimo, time.monotonic(), threshold, a.vigilar, plano)
                for frame in frames or [flow.ultimo]:
                    sample_t = max(float(row['mono']) for row in frame.values())
                    poses, ds, _ = evaluar(frame, sample_t, threshold, a.vigilar, plano)
                    age = time.monotonic() - sample_t
                    if threshold < 0.50 and min(ds.values()) > 0.55:
                        threshold = 0.50
                        event('umbral_restaurado', umbral=threshold)
                    for pair, distance in ds.items():
                        mins[pair] = min(mins.get(pair, math.inf), distance)
                    event('pose', poses=poses, distancias=ds, edad_csv=age)
                if time.monotonic() - last_print >= 5:
                    print(json.dumps(dict(t=round(time.monotonic()-started, 1), poses=poses, minimas=mins)), flush=True)
                    last_print = time.monotonic()
                for i, p in enumerate(procs):
                    if p.poll() is not None:
                        text = Path(outs[i].name).read_text()
                        if p.returncode or 'FALLO:' in text or ('LLEGO:' not in text and 'duración cumplida' not in text):
                            raise RuntimeError('controlador terminado con fallo: ' + outs[i].name)
                if not a.hasta_llegar and time.monotonic() - started > a.duracion + 30:
                    raise RuntimeError('plazo total excedido')
                time.sleep(0.04)
        except Exception as exc:
            reason = str(exc)
            print('ALTO SUPERVISOR: ' + reason, flush=True)
            event('fallo', motivo=reason)
        finally:
            acks = detener('supervisor 19nov: ' + reason[:90])
            for p in procs:
                try:
                    p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    p.terminate()
                    p.wait(timeout=4)
            for out in outs:
                out.close()
            event('fin', motivo=reason, minimas=mins, alto=acks)
            print(json.dumps(dict(fin=reason, minimas=mins, alto=acks), ensure_ascii=False), flush=True)
            metrics = resumen(a.tag)
            (SES / (a.tag + '_resumen.json')).write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + '\n')
            print(json.dumps(dict(resultados=metrics), ensure_ascii=False), flush=True)
            with open(ROOT / 'project_findings.md', 'a') as findings:
                findings.write('\n**Corrida `%s`**: modo %s; plan `%s`; límite temporal %s; fin: %s. '
                               'Separaciones mínimas observadas (m): `%s`. ALTO confirmado r1/r2/r3/r4: `%s`. '
                               'Registro de supervisión `%s`.\n' %
                               (a.tag, a.modo, a.plan, 'ninguno (hasta llegar)' if a.hasta_llegar else '%.0f s' % a.duracion, reason, json.dumps(mins),
                                str([bool(r[1][0]) for r in acks]), monitor.relative_to(ROOT)))
                findings.write('Resultados por robot: `%s`.\n' % json.dumps(metrics, ensure_ascii=False))
    return 0 if reason == 'terminación normal' else 1


if __name__ == '__main__':
    sys.exit(main())
