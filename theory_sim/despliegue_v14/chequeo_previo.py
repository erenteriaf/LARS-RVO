#!/usr/bin/env python3
"""Chequeo previo a cada bloque de corridas (V14). NO mueve robots: sólo escucha. Sale con código != 0 si algún robot queda en ROJO.

Por robot del plan comprueba:
  1. red: la laptop tiene la ruta 10.42.0.0/24 (una sola comprobación global) y el robot responde a ping;
  2. relevo (127.0.0.1:puerto, contenedor de relevo.sh): saluda y entrega en <= --espera s (4) odometría, un barrido y la TF estática del láser
     base_link->láser coherente con --laser-yaw (como el controlador). Se conecta como cliente SIN armar y se desconecta (el relevo queda en
     ALTO hasta la siguiente sesión, que la reinicia). Si ya hay un controlador conectado el relevo contesta «ocupado»: ROJO;
  3. OptiTrack fresco (< --ot-edad s, 0.3) e inclinación del cuerpo (ya corregida con q_ref) < --ot-inclinacion grados (10), leyendo el CSV
     de ot_difusor.py (--csv; el monotónico de la laptop va en la última columna) o, sin CSV, escuchando el puerto UDP del robot (--puerto-ot
     del plan; si el controlador ya lo tiene ocupado, usa el CSV);
  4. que ninguna meta tenga otro cuerpo de OptiTrack (robot) a < --meta-libre m (0.6), con todos los cuerpos que el difusor ve ahora.
Plan (--plan JSON o archivo): lista de {"robot": 3, "puerto": 47813, "cuerpo_ot": "17", "q_ref": "qx,qy,qz,qw", "meta": [x, y]
[, "ip": "10.42.0.13", "puerto_ot": 47913, "v_max": 0.20]}. ip por omisión 10.42.0.1<N>; puerto por omisión 4781<N>.
--reponer-red SÓLO imprime los comandos sudo de ruta/iptables (no los ejecuta).

Ejemplo (desde theory_sim):
  PYTHONDONTWRITEBYTECODE=1 .venv-rl/bin/python -m despliegue_v14.chequeo_previo --csv despliegue_v14/registros/ot_20261117b.csv \
    --plan '[{"robot":3,"puerto":47813,"cuerpo_ot":"17","q_ref":"0.942758,-0.068114,0.326447,-0.000015","meta":[-1.2,0.5]}]'
"""
import argparse
import collections
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from despliegue_v14 import enlace as EL  # noqa: E402  (ligero: sin numba)
from despliegue_v14 import marcos as M  # noqa: E402

RED = '10.42.0.0/24'
RUTA_VIA = '192.168.55.1'                 # Orin por USB
IF_USB, IF_WIFI = 'l4tbr0', 'wlP1p1s0'    # interfaces de la Orin (findings §AAAAAA-76/80)


def comandos_red():
    return [
        '# --- en la LAPTOP (ruta hacia la red de robots por la Orin; se pierde si la laptop cambia de WiFi o se reinicia)',
        'sudo ip route replace %s via %s' % (RED, RUTA_VIA),
        '# --- en la ORIN (se pierden al reiniciarla; entre el USB %s y la red de robots %s). Reconstruidas de findings §AAAAAA-76: verifica' % (IF_USB, IF_WIFI),
        'sudo sysctl -w net.ipv4.ip_forward=1',
        'sudo iptables -C FORWARD -i %s -o %s -j ACCEPT 2>/dev/null || sudo iptables -I FORWARD -i %s -o %s -j ACCEPT' % (IF_USB, IF_WIFI, IF_USB, IF_WIFI),
        'sudo iptables -C FORWARD -i %s -o %s -j ACCEPT 2>/dev/null || sudo iptables -I FORWARD -i %s -o %s -j ACCEPT' % (IF_WIFI, IF_USB, IF_WIFI, IF_USB),
        '# --- verificar: ip route show %s ; ping -c 2 10.42.0.1 ; ping -c 2 <IP del robot>' % RED,
    ]


# ---------------------------------------------------------------- red
def hay_ruta():
    ip = shutil.which('ip')
    if ip is None:
        return False, '«ip» no está disponible'
    r = subprocess.run([ip, '-4', 'route', 'show'], capture_output=True, text=True, timeout=5)
    lineas = [l for l in r.stdout.splitlines() if l.startswith(RED)]
    return bool(lineas), (lineas[0].strip() if lineas else 'sin ruta %s' % RED)


def ping(ip, n=2):
    p = subprocess.run(['ping', '-c', str(n), '-W', '1', ip], capture_output=True, text=True, timeout=10 + 2 * n)
    return p.returncode == 0, (p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr.strip()[:80])


# ---------------------------------------------------------------- relevo
def chequear_relevo(robot, puerto, v_max, w_max, espera, laser_yaw):
    """(ok, detalle, info) escuchando al relevo `espera` s sin armar."""
    cnt = collections.Counter()
    st = M.StaticTree()
    marco = [None]
    fallo = []
    cli = EL.ClienteRelevo('robot%d' % robot, puerto, v_max, w_max, 0.0, None, lambda s: None)

    def on_odom(m, t):
        cnt['odom'] += 1

    def on_scan(m, t):
        cnt['scan'] += 1
        try:
            marco[0] = EL.decodificar_scan(m)['frame']
        except ValueError:
            cnt['scan_mal'] += 1

    def on_tfs(m, t):
        try:
            st.add(m.get('parent'), m.get('child'), M.planar(m.get('p'), m.get('q')))
            cnt['tfs'] += 1
        except ValueError:
            cnt['tfs_mal'] += 1
    cli.on_odom, cli.on_scan, cli.on_tfs, cli.on_fallo = on_odom, on_scan, on_tfs, fallo.append
    try:
        cli.conectar(timeout=2.0)
    except OSError as ex:
        return False, 'no conecta al relevo 127.0.0.1:%d (%s): ¿relevo.sh corriendo?' % (puerto, ex), {}
    try:
        t_end = time.monotonic() + espera
        while time.monotonic() < t_end:
            if fallo:
                break
            if cnt['odom'] and cnt['scan'] and marco[0] and st.chain(marco[0], 'base_link') is not None:
                break
            time.sleep(0.05)
    finally:
        cli.cerrar()
    info = dict(cnt)
    if fallo:
        return False, fallo[0], info
    if cli.hola is None:
        return False, 'sin saludo del relevo en %.0f s' % espera, info
    faltan = [k for k in ('odom', 'scan') if not cnt[k]]
    tf = st.chain(marco[0], 'base_link') if marco[0] else None
    if tf is None:
        faltan.append('TF estática %s→base_link' % (marco[0] or 'láser'))
    if faltan:
        return False, 'en %.0f s no llegó: %s (conteos %s)' % (espera, ', '.join(faltan), dict(cnt)), info
    T = tf[0]
    if abs(M.wrap(T[2] - math.radians(laser_yaw))) > math.radians(5.0) or math.hypot(T[0], T[1]) > 0.10:
        return False, 'TF del láser (%.3f, %.3f, %.1f°) ≠ esperada (0, 0, %.0f°)' % (T[0], T[1], math.degrees(T[2]), laser_yaw), info
    return True, 'odom %d, scan %d, TF láser yaw %.0f° en <= %.0f s' % (cnt['odom'], cnt['scan'], math.degrees(T[2]), espera), info


# ---------------------------------------------------------------- OptiTrack
def inclinacion(quat, q_ref=None):
    """inclinación (grados) del eje z del robot tras corregir con q_ref (misma corrección que enlace.rumbo_ot) o None si no es válido."""
    try:
        qx, qy, qz, qw = [float(x) for x in quat]
    except (TypeError, ValueError):
        return None
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if not math.isfinite(n) or n < 1e-9:
        return None
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    if q_ref is not None:
        qx, qy, qz, qw = EL.q_mul((qx, qy, qz, qw), (-q_ref[0], -q_ref[1], -q_ref[2], q_ref[3]))
    cz = 1.0 - 2.0 * (qx * qx + qy * qy)
    return math.degrees(math.acos(max(-1.0, min(1.0, cz))))


def cuerpos_csv(ruta, t_actual, ventana=2.0, bytes_cola=400_000):
    """{nombre|id: dict(x, y, quat, edad, id, nombre)} con el último cuadro de cada cuerpo visto en los últimos `ventana` s (columna mono)."""
    out = {}
    with open(ruta, 'rb') as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - bytes_cola))
        lineas = f.read().decode(errors='replace').splitlines()[1:]
    for l in lineas:
        p = l.split(',')
        if len(p) < 14:
            continue
        try:
            mono = float(p[13])
            c = dict(nombre=p[2], id=int(p[3]), x=float(p[4]), y=float(p[5]), z=float(p[6]), quat=(float(p[7]), float(p[8]), float(p[9]),
                                                                                                float(p[10])), valido=int(p[12]), mono=mono)
        except ValueError:
            continue
        if t_actual - mono <= ventana:
            c['edad'] = t_actual - mono
            out[c['id']] = c
    return list(out.values())


def cuerpos_udp(puerto, escucha=1.5):
    """cuerpos del último datagrama de ot_difusor.py en 127.0.0.1:puerto (None si el puerto está ocupado)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(('127.0.0.1', int(puerto)))
    except OSError:
        s.close()
        return None
    s.settimeout(0.3)
    t_end = time.monotonic() + escucha
    ult = None
    while time.monotonic() < t_end:
        try:
            d, _ = s.recvfrom(65535)
        except socket.timeout:
            continue
        try:
            m = json.loads(d.decode())
            ult = (float(m['mono']), m['cuerpos'])
        except (ValueError, KeyError, TypeError):
            continue
    s.close()
    if ult is None:
        return []
    ahora = time.monotonic()
    out = []
    for nombre, c in ult[1].items():
        out.append(dict(nombre=nombre, id=int(c.get('id', -1)), x=float(c['pos'][0]), y=float(c['pos'][1]), z=float(c['pos'][2]),
                        quat=tuple(c['quat']), valido=int(bool(c.get('valido', True))), mono=ult[0], edad=ahora - ult[0]))
    return out


def es_cuerpo(c, ident):
    return str(c['id']) == str(ident) or str(c['nombre']) == str(ident)


# ---------------------------------------------------------------- plan
def cargar_plan(txt):
    p = Path(txt)
    d = json.loads(p.read_text() if p.exists() else txt)
    if isinstance(d, dict):
        d = [d]
    plan = []
    for e in d:
        n = int(e['robot'])
        q = EL.leer_qref(e.get('q_ref'))
        meta = tuple(float(x) for x in e['meta'])
        if len(meta) != 2 or not all(math.isfinite(x) for x in meta):
            raise ValueError('meta inválida para robot %d' % n)
        plan.append(dict(robot=n, puerto=int(e.get('puerto', 47810 + n)), cuerpo_ot=str(e['cuerpo_ot']), q_ref=q, meta=meta,
                         ip=e.get('ip', '10.42.0.%d' % (10 + n)), puerto_ot=e.get('puerto_ot'), v_max=float(e.get('v_max', 0.20))))
    if len({e['robot'] for e in plan}) != len(plan) or len({e['cuerpo_ot'] for e in plan}) != len(plan):
        raise ValueError('robots o cuerpos OT repetidos en el plan')
    return plan


def evaluar_ot(plan, cuerpos, a):
    """{robot: [(ok, texto)...]} a partir de la lista de cuerpos de OptiTrack (función pura, probable sin red)."""
    res = {}
    for e in plan:
        r = res.setdefault(e['robot'], [])
        mios = [c for c in cuerpos if es_cuerpo(c, e['cuerpo_ot'])]
        if not mios:
            r.append((False, 'OptiTrack: no se ve el cuerpo %s (vistos: %s)' % (e['cuerpo_ot'], sorted('%s/%s' % (c['nombre'], c['id']) for c in cuerpos)[:8])))
            continue
        c = mios[0]
        r.append((c['edad'] < a.ot_edad and c['valido'], 'OptiTrack cuerpo %s: edad %.3f s (máx %.2f)%s' % (
            e['cuerpo_ot'], c['edad'], a.ot_edad, '' if c['valido'] else ' [valido=0 en Motive]')))
        inc = inclinacion(c['quat'], e['q_ref'])
        r.append((inc is not None and inc < a.ot_inclinacion, 'inclinación corregida %s° (máx %.0f°)' % ('?' if inc is None else '%.1f' % inc, a.ot_inclinacion)))
        for o in cuerpos:
            if es_cuerpo(o, e['cuerpo_ot']):
                continue
            d = math.hypot(o['x'] - e['meta'][0], o['y'] - e['meta'][1])
            if d < a.meta_libre:
                r.append((False, 'meta (%.2f, %.2f) ocupada: cuerpo %s/%s a %.2f m (mín %.2f)' % (e['meta'][0], e['meta'][1], o['nombre'], o['id'], d, a.meta_libre)))
        if all(ok for ok, t in r if t.startswith('meta')):
            r.append((True, 'meta (%.2f, %.2f) libre de otros cuerpos a < %.2f m' % (e['meta'][0], e['meta'][1], a.meta_libre)))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description='Chequeo previo (sin mover robots).')
    ap.add_argument('--plan', help='JSON (o archivo) con la lista de robots; ver el docstring')
    ap.add_argument('--csv', help='CSV de ot_difusor.py (el más reciente de la sesión)')
    ap.add_argument('--espera', type=float, default=4.0, help='s para que cada relevo entregue odom, scan y TF')
    ap.add_argument('--ot-edad', type=float, default=0.3)
    ap.add_argument('--ot-inclinacion', type=float, default=10.0)
    ap.add_argument('--meta-libre', type=float, default=0.6)
    ap.add_argument('--laser-yaw', type=float, default=180.0)
    ap.add_argument('--wmax', type=float, default=1.2)
    ap.add_argument('--reponer-red', action='store_true', help='SÓLO imprime los comandos sudo de ruta/iptables (no los ejecuta) y sale')
    a = ap.parse_args(argv)
    if a.reponer_red:
        print('\n'.join(comandos_red()))
        return 0
    if not a.plan:
        ap.error('--plan es obligatorio (o --reponer-red)')
    plan = cargar_plan(a.plan)
    fallos = {e['robot']: [] for e in plan}
    lineas = {e['robot']: [] for e in plan}

    def anotar(n, ok, txt):
        lineas[n].append(('  OK   ' if ok else '  FALLA') + ' ' + txt)
        if not ok:
            fallos[n].append(txt)
    ok_ruta, txt_ruta = hay_ruta()
    for e in plan:
        anotar(e['robot'], ok_ruta, 'ruta %s en la laptop: %s' % (RED, txt_ruta))
        ok_p, txt_p = ping(e['ip'])
        anotar(e['robot'], ok_p, 'ping %s: %s' % (e['ip'], txt_p))
    hilos = {}
    res_rel = {}

    def tarea(e):
        res_rel[e['robot']] = chequear_relevo(e['robot'], e['puerto'], e['v_max'], a.wmax, a.espera, a.laser_yaw)
    for e in plan:
        h = threading.Thread(target=tarea, args=(e,))
        h.start()
        hilos[e['robot']] = h
    cuerpos = None
    if a.csv:
        try:
            cuerpos = cuerpos_csv(a.csv, time.monotonic())
        except OSError as ex:
            for e in plan:
                anotar(e['robot'], False, 'no se pudo leer el CSV de OptiTrack %s (%s)' % (a.csv, ex))
    else:
        for e in plan:
            if e['puerto_ot']:
                cuerpos = cuerpos_udp(e['puerto_ot'])
                if cuerpos is not None:
                    break
        if cuerpos is None:
            for e in plan:
                anotar(e['robot'], False, 'OptiTrack: sin --csv y sin puerto UDP libre (puerto_ot en el plan); da --csv')
    for h in hilos.values():
        h.join()
    for e in plan:
        ok, txt, _ = res_rel[e['robot']]
        anotar(e['robot'], ok, 'relevo %d: %s' % (e['puerto'], txt))
    if cuerpos is not None:
        for n, items in evaluar_ot(plan, cuerpos, a).items():
            for ok, txt in items:
                anotar(n, ok, txt)
    print('=' * 78)
    for e in plan:
        n = e['robot']
        print('robot %d  [%s]  meta (%.2f, %.2f)  cuerpo OT %s' % (n, 'VERDE' if not fallos[n] else 'ROJO', e['meta'][0], e['meta'][1], e['cuerpo_ot']))
        for l in lineas[n]:
            print(l)
    mal = [n for n, f in fallos.items() if f]
    print('=' * 78)
    print('RESULTADO: %s' % ('TODO VERDE' if not mal else 'ROJO en robot(s) %s: NO lanzar' % mal))
    if mal and any('ruta' in f or 'ping' in f for n in mal for f in fallos[n]):
        print('Para reponer la red (sólo se imprimen; ejecútalos tú):  python -m despliegue_v14.chequeo_previo --reponer-red')
    return 0 if not mal else 2


if __name__ == '__main__':
    sys.exit(main())
