#!/usr/bin/env python3
"""Controlador portable SWAN A1: host Python3.6 + ROS Humble en Docker."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time

VERSION = '1.0.2'
BASE = Path(__file__).resolve().parent
CONFIG = Path('/etc/swan-lidar/config.json')
STATE = Path('/var/lib/swan-lidar')
CONTAINER = 'swan-lidar'
SERVICE = 'swan-lidar.service'
LABEL = 'org.swan.lidar-controller'


def run(args, check=True, **kw):
    return subprocess.run(args, check=check, universal_newlines=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


def validate(c):
    if not re.fullmatch(r'robot[1-9][0-9]*', c['robot']):
        raise ValueError('namespace inválido: use robot1, robot2, ...')
    if c['mode'] not in ('lidar', 'slam'):
        raise ValueError('mode debe ser lidar o slam')
    for key in ('lidar_serial', 'mcu_serial'):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', c[key]):
            raise ValueError('serie USB inválida: ' + key)
    if c['lidar_serial'] == c['mcu_serial']:
        raise ValueError('LIDAR y placa de motores no pueden tener la misma serie')
    if not re.fullmatch(r'[A-Za-z0-9_./:@+-]+', c['image']) or c['image'].startswith('-'):
        raise ValueError('referencia de imagen inválida')
    for key in ('laser_yaw', 'laser_z'):
        if not math.isfinite(float(c[key])):
            raise ValueError('geometría no finita')
    if not re.fullmatch(r'/[A-Za-z][A-Za-z0-9_/]*', c['odom_topic']):
        raise ValueError('tópico odom inválido')
    if not isinstance(c['domain_id'], int) or not 0 <= c['domain_id'] <= 232:
        raise ValueError('ROS_DOMAIN_ID fuera de 0..232')
    allowed = c.get('allow_shared_containers', [])
    if not isinstance(allowed, list) or any(not isinstance(x, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', x) for x in allowed):
        raise ValueError('Lista de contenedores compartidos inválida')
    return c


def devices(sys_tty=Path('/sys/class/tty'), dev_root=Path('/dev')):
    out = []
    for tty in sorted(sys_tty.glob('ttyUSB*')):
        target = (tty / 'device').resolve()
        for parent in (target,) + tuple(target.parents):
            if (parent / 'idVendor').is_file():
                def read(key):
                    try: return (parent / key).read_text().strip()
                    except OSError: return ''
                out.append(dict(dev=str(dev_root / tty.name), serial=read('serial'),
                                vendor=read('idVendor'), product=read('idProduct'), usb=str(parent)))
                break
    return out


def select_pair(found, lidar_serial, mcu_serial):
    def unique(serial):
        candidates = [d for d in found if d['serial'] == serial and
                      d['vendor'] == '10c4' and d['product'] == 'ea60']
        if len(candidates) != 1:
            raise ValueError('Se necesita exactamente un CP210x serie %s (hay %d)' % (serial, len(candidates)))
        return candidates[0]
    lidar, mcu = unique(lidar_serial), unique(mcu_serial)
    if lidar['dev'] == mcu['dev'] or lidar['usb'] == mcu['usb']:
        raise ValueError('ABORTO: puerto del LIDAR coincide con la placa de motores')
    return lidar, mcu


def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(value, f, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(str(tmp), str(path))


def image_info(image):
    return json.loads(run(['docker', 'image', 'inspect', image], timeout=20).stdout)[0]


def shared_container_openers(name, device):
    # Consultar sólo descriptores abiertos dentro del contenedor; nunca abrir el LIDAR.
    code = """import glob,json,os,stat,sys
used=[]
for f in glob.glob('/proc/[0-9]*/fd/*'):
 try: s=os.stat(f)
 except FileNotFoundError: continue
 if stat.S_ISCHR(s.st_mode) and s.st_rdev==int(sys.argv[1]): used.append(f)
print(json.dumps(used))
"""
    return json.loads(run(['docker','exec',name,'python3','-c',code,str(os.stat(device).st_rdev)], timeout=15).stdout)


def conflicts(device, own=CONTAINER, allow_shared=()):
    ids = run(['docker', 'ps', '-q'], timeout=15).stdout.split()
    if not ids: return []
    found = []
    for c in json.loads(run(['docker', 'inspect'] + ids, timeout=20).stdout):
        name = c['Name'].lstrip('/')
        if name == own: continue
        host = c['HostConfig']
        raw = host.get('Devices') or []
        matches = any(os.path.realpath(d['PathOnHost']) == os.path.realpath(device) for d in raw)
        mounts_dev = any(m.get('Source') == '/dev' for m in c.get('Mounts', []))
        if matches or host.get('Privileged') or mounts_dev:
            if not matches and name in allow_shared and not shared_container_openers(name, device):
                continue
            found.append(name)
    return found


def assert_owned():
    p = run(['docker', 'inspect', CONTAINER], check=False, timeout=10)
    if p.returncode: return False
    c = json.loads(p.stdout)[0]
    if (c['Config'].get('Labels') or {}).get(LABEL) != VERSION:
        raise RuntimeError('El contenedor swan-lidar existe y no pertenece a este paquete')
    return True


def command(c, device):
    args = ['docker', 'run', '-d', '--name', CONTAINER, '--label', LABEL + '=' + VERSION,
            '--restart', 'no', '--runtime', 'runc', '--network', 'host',
            '--log-opt', 'max-size=5m', '--log-opt', 'max-file=3',
            '--device', device + ':/dev/rplidar:rwm',
            '-v', str(BASE) + ':/controller:ro', '-v', str(STATE) + ':/state',
            '-e', 'RMW_IMPLEMENTATION=rmw_fastrtps_cpp',
            '-e', 'FASTRTPS_DEFAULT_PROFILES_FILE=/controller/config/fastdds_udp.xml']
    for k, v in [('ROBOT', c['robot']), ('MODE', c['mode']), ('LASER_YAW', c['laser_yaw']),
                 ('LASER_Z', c['laser_z']), ('ODOM_TOPIC', c['odom_topic']), ('ROS_DOMAIN_ID', c['domain_id'])]:
        args += ['-e', '%s=%s' % (k, v)]
    if c['mode'] == 'slam':
        args += ['-v', str(CONFIG.parent / 'slam_toolbox_params.yaml') + ':/controller/config/slam_toolbox_params.yaml:ro']
    return args + [c['image'], 'bash', '/controller/entrypoint.sh']


def boot_record(c, event, **kw):
    d = dict(event=event, utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
             boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
             uptime_s=float(Path('/proc/uptime').read_text().split()[0]), robot=c['robot'], version=VERSION)
    d.update(kw)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'boots.jsonl').open('a') as f:
        f.write(json.dumps(d) + '\n'); f.flush(); os.fsync(f.fileno())
    atomic(STATE / 'status.json', d)


def serve(c):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'controller.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        boot_record(c, 'starting')
        stopped = [False]
        def stop(*_):
            stopped[0] = True
            if assert_owned():
                run(['docker', 'stop', '-t', '15', CONTAINER], check=False, timeout=22)
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        pair = None
        for _ in range(30):
            if stopped[0]: return 0
            try:
                pair = select_pair(devices(), c['lidar_serial'], c['mcu_serial']); break
            except ValueError: time.sleep(1)
        if pair is None: raise RuntimeError('LIDAR/placa de motores ausentes o ambiguos tras 30s')
        lidar, _ = pair
        for service in ('gpsd.service', 'gpsd.socket'):
            if run(['systemctl', 'is-active', service], check=False).stdout.strip() == 'active':
                raise RuntimeError('gpsd activo: no abrir el LIDAR')
        owners = conflicts(lidar['dev'], allow_shared=c.get('allow_shared_containers', []))
        if owners: raise RuntimeError('Otro contenedor puede abrir el puerto: ' + ', '.join(owners))
        if assert_owned(): run(['docker', 'rm', '-f', CONTAINER], timeout=25)
        info = image_info(c['image'])
        if info['Id'] != c['image_id']:
            raise RuntimeError('La imagen cambió desde instalación; reinstale validando dependencias')
        if stopped[0]: return 0
        run(command(c, lidar['dev']), timeout=45)
        if stopped[0]: stop()
        p = subprocess.Popen(['docker', 'wait', CONTAINER], stdout=subprocess.PIPE, universal_newlines=True)
        value, _ = p.communicate()
        rc = int(value.strip()) if value.strip().isdigit() else 1
        boot_record(c, 'stopped' if stopped[0] else 'failed', container_exit=rc)
        return 0 if stopped[0] else 1


def verify(c, seconds, output):
    if seconds < 10 or seconds > 3600: raise ValueError('duración: 10..3600 segundos')
    if not assert_owned(): raise RuntimeError('El controlador no está arrancado')
    args = ['docker', 'exec', CONTAINER, 'bash', '-c',
            'source /opt/ros/humble/install/setup.bash; exec python3 /controller/verify_scan.py "$@"',
            'verify', c['robot'], str(seconds), c['mode'], c['odom_topic']]
    p = run(args, check=False, timeout=seconds + 30)
    if p.stderr: print(p.stderr, file=sys.stderr)
    d = json.loads(p.stdout)
    d['boot_id'] = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    d['image_id'] = c['image_id']; d['version'] = VERSION
    if output: atomic(Path(output), d)
    print(json.dumps(d, indent=2))
    return 0 if d['ok'] else 1


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--config', default=str(CONFIG))
    sub = a.add_subparsers(dest='action')
    sub.add_parser('devices')
    sub.add_parser('run')
    sub.add_parser('status')
    sub.add_parser('stop')
    v = sub.add_parser('verify'); v.add_argument('--seconds', type=int, default=120); v.add_argument('--output')
    args = a.parse_args()
    if args.action == 'devices': print(json.dumps(devices(), indent=2)); return 0
    c = validate(json.loads(Path(args.config).read_text()))
    if args.action == 'stop':
        if assert_owned(): run(['docker','stop','-t','15',CONTAINER],check=False,timeout=22)
        return 0
    if args.action == 'run': return serve(c)
    if args.action == 'verify': return verify(c, args.seconds, args.output)
    if args.action == 'status':
        print(run(['systemctl', 'status', SERVICE, '--no-pager'], check=False).stdout)
        if (STATE / 'status.json').exists(): print((STATE / 'status.json').read_text())
        print('El estado del proceso no prueba barridos: use swan-lidar verify.')
        return 0
    a.print_help(); return 2

if __name__ == '__main__':
    try: sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        print('ERROR: %s' % e, file=sys.stderr); sys.exit(1)
