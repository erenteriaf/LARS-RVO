#!/usr/bin/env python3
"""Instalación con inventario, respaldo y reversión. Ejecutar --check antes de sudo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shlex
import shutil
import stat
import sys
import time

from controller import (VERSION, CONFIG, STATE, SERVICE, CONTAINER, LABEL, BASE,
                        validate, devices, select_pair, image_info, conflicts, run, atomic)

DEST = Path('/opt/swan-lidar')
UNIT = Path('/etc/systemd/system') / SERVICE
RULE = Path('/etc/udev/rules.d/99-swan-lidar.rules')
WRAPPER = Path('/usr/local/bin/swan-lidar')
LEGACY = ('lidar-arranque.service', 'lidar-continuo.service')
GPS = ('gpsd.service', 'gpsd.socket')


def verify_manifest(base=BASE):
    entries = (base / 'SHA256SUMS').read_text().splitlines()
    if not entries: raise ValueError('Manifiesto vacío')
    for line in entries:
        digest, name = line.split('  ', 1)
        path = base / name
        if path.is_symlink():
            raise ValueError('Ruta insegura en manifiesto')
        # Python3.6: comprobar contención sin Path.is_relative_to.
        if base.resolve() not in path.resolve().parents:
            raise ValueError('Ruta fuera del paquete')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Checksum incorrecto: ' + name)


def unit_state(name):
    return dict(enabled=run(['systemctl', 'is-enabled', name], check=False).stdout.strip(),
                active=run(['systemctl', 'is-active', name], check=False).stdout.strip())


def legacy_values(home):
    path = home / 'slam_setup/slam.env'
    vals = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if '=' not in line or line.lstrip().startswith('#'): continue
            k,v = line.split('=',1)
            if k in ('ROBOT','LASER_YAW','ODOM_TOPIC'):
                words = shlex.split(v, comments=True)
                if len(words)==1: vals[k] = words[0]
    return vals


def udev_rule(serial):
    if not re.fullmatch('[A-Za-z0-9_.-]+', serial): raise ValueError('Serie inválida')
    return ('SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", '
            'ATTRS{serial}=="%s", SYMLINK+="swan_lidar", '
            'ENV{ID_MM_DEVICE_IGNORE}="1", ENV{SYSTEMD_WANTS}=""\n' % serial)


def unit(user):
    if not re.fullmatch('[a-z_][a-z0-9_-]*', user): raise ValueError('Usuario inválido')
    return '''[Unit]
Description=SWAN RPLIDAR A1 robusto
Requires=docker.service
After=docker.service network-online.target systemd-udev-settle.service
Wants=network-online.target
StartLimitIntervalSec=3600
StartLimitBurst=3

[Service]
Type=simple
User=%s
SupplementaryGroups=docker dialout
ExecStart=/usr/bin/python3 /opt/swan-lidar/controller.py run
ExecStop=-/bin/kill -TERM $MAINPID
ExecStopPost=-/usr/bin/python3 /opt/swan-lidar/controller.py stop
Restart=on-failure
RestartSec=15
TimeoutStopSec=45

[Install]
WantedBy=multi-user.target
''' % user


def preflight(args):
    verify_manifest()
    if platform.machine() not in ('aarch64','arm64'):
        raise ValueError('Este release es para Jetson Nano arm64; no instalar en laptop x86')
    owner = pwd.getpwnam(args.user)
    home = Path(owner.pw_dir)
    robot = args.robot
    old = legacy_values(home)
    if old.get('ROBOT') and old['ROBOT'] != robot:
        raise ValueError('slam.env pertenece a otro robot; revisar identidad')
    all_devices = devices()
    mcu_path = Path(args.mcu).resolve()
    m = [d for d in all_devices if Path(d['dev']).resolve()==mcu_path]
    if len(m)!=1: raise ValueError('No se identifica la placa de motores: indique --mcu con su ruta estable')
    serial = args.lidar_serial
    if serial is None:
        other = [d for d in all_devices if d['vendor']=='10c4' and d['product']=='ea60' and d['serial'] != m[0]['serial']]
        if len(other)!=1: raise ValueError('LIDAR ausente o ambiguo: indicar --lidar-serial')
        serial = other[0]['serial']
    lidar, mcu = select_pair(all_devices, serial, m[0]['serial'])
    yaw = args.laser_yaw if args.laser_yaw is not None else old.get('LASER_YAW')
    if args.mode=='slam' and yaw is None:
        raise ValueError('SLAM requiere --laser-yaw medido o LASER_YAW existente en slam.env')
    c = validate(dict(robot=robot, owner=args.user, mode=args.mode, lidar_serial=serial,
                      mcu_serial=mcu['serial'], image=args.image, allow_shared_containers=args.allow_shared_container, laser_yaw=float(yaw or 0),
                      laser_z=args.laser_z, domain_id=args.domain_id,
                      odom_topic=args.odom_topic or old.get('ODOM_TOPIC') or '/'+robot+'/odom', version=VERSION))
    image = image_info(c['image'])
    if image['Architecture'] != 'arm64': raise ValueError('La imagen no es arm64')
    c['image_id'] = image['Id']
    # Humo de dependencias sin red ni dispositivos: nunca conecta a ROS de otros robots.
    snippet = 'source /opt/ros/humble/install/setup.bash; python3 -c "import rclpy; from sensor_msgs.msg import LaserScan"'
    if args.mode=='slam': snippet += '; test -f /opt/slam_ws/install/setup.bash'
    run(['docker','run','--rm','--runtime','runc','--network','none','--entrypoint','bash',
         c['image'],'-ec',snippet], timeout=90)
    services = {name: unit_state(name) for name in LEGACY+GPS}
    if not args.replace_legacy and any(services[x]['active']=='active' or services[x]['enabled']=='enabled' for x in LEGACY):
        raise ValueError('Servicios antiguos presentes: revisar y usar --replace-legacy para migrarlos')
    owners = conflicts(lidar['dev'], allow_shared=c.get('allow_shared_containers', []))
    if any(n != 'slam' for n in owners) or (owners and not args.replace_legacy):
        raise ValueError('Contenedores que podrían abrir el LIDAR: '+str(owners))
    old_container = run(['docker','inspect','slam'],check=False)
    old_container = json.loads(old_container.stdout)[0] if old_container.returncode==0 else None
    if old_container and old_container['State']['Running'] and not args.replace_legacy:
        raise ValueError('El contenedor slam está activo; usar --replace-legacy para migrar')
    if any(services[x]['active']=='active' or services[x]['enabled']=='enabled' for x in GPS) and not args.disable_gpsd:
        raise ValueError('gpsd activo/habilitado: use --disable-gpsd si este robot no usa GPS')
    return c, owner, services, old_container


def restore(backup):
    state = json.loads((backup/'installation.json').read_text())
    run(['systemctl','disable','--now',SERVICE],check=False)
    own=run(['docker','inspect',CONTAINER],check=False)
    if own.returncode==0:
        c=json.loads(own.stdout)[0]
        if (c['Config'].get('Labels') or {}).get(LABEL)==VERSION:
            run(['docker','rm','-f',CONTAINER],check=False)
    for path in (UNIT,RULE,WRAPPER,CONFIG,CONFIG.parent/'slam_toolbox_params.yaml'):
        if path.exists() or path.is_symlink(): path.unlink()
    if DEST.exists(): shutil.rmtree(str(DEST))
    run(['systemctl','daemon-reload'])
    run(['udevadm','control','--reload-rules'])
    # Sólo los servicios que la instalación cambió, con su estado previo exacto.
    for name, previous in state['changed_services'].items():
        if previous['enabled'] not in ('masked','masked-runtime'):
            run(['systemctl','unmask',name],check=False)
        if previous['enabled']=='enabled': run(['systemctl','enable',name],check=False)
        if previous['active']=='active': run(['systemctl','start',name],check=False)
    old=state.get('old_container')
    if old:
        run(['docker','update','--restart='+old['restart'],'slam'],check=False)
        if old['running']: run(['docker','start','slam'],check=False)
    state['restored']=True
    atomic(backup/'installation.json',state)


def install(args):
    c, owner, services, old = preflight(args)
    print(json.dumps(c,indent=2))
    if args.check: return
    if os.geteuid()!=0: raise ValueError('Para instalar, ejecutar sudo python3 install.py ...')
    if any(p.exists() or p.is_symlink() for p in (DEST, CONFIG, UNIT, RULE, WRAPPER, CONFIG.parent/'slam_toolbox_params.yaml')):
        raise ValueError('Ya existe una instalación/ruta reservada: no se sobrescribe. Desinstalar primero.')
    own=run(['docker','inspect',CONTAINER],check=False)
    if own.returncode==0: raise ValueError('Ya existe contenedor swan-lidar; revisar antes de instalar')
    STATE.mkdir(parents=True,exist_ok=True)
    backup=STATE/('backup-'+time.strftime('%Y%m%d-%H%M%S'))
    backup.mkdir()
    changed={}
    if args.replace_legacy: changed.update({x:services[x] for x in LEGACY})
    if args.disable_gpsd: changed.update({x:services[x] for x in GPS})
    previous=None
    if args.replace_legacy and old:
        policy=old['HostConfig']['RestartPolicy']
        restart=policy['Name']
        if restart=='on-failure' and policy.get('MaximumRetryCount'):
            restart += ':'+str(policy['MaximumRetryCount'])
        previous={'running':old['State']['Running'],'restart':restart}
    atomic(backup/'installation.json',dict(config=c,changed_services=changed,old_container=previous))
    for f in (Path(owner.pw_dir)/'slam_setup/slam.env',):
        if f.exists(): shutil.copy2(str(f),str(backup/f.name))
    try:
        for name in changed:
            run(['systemctl','disable','--now',name],check=False)
            if name in GPS: run(['systemctl','mask',name],check=False)
        if previous:
            run(['docker','stop','-t','15','slam'])
            run(['docker','update','--restart=no','slam'])
        shutil.copytree(str(BASE),str(DEST),ignore=shutil.ignore_patterns('dist','__pycache__'))
        for root, dirs, files in os.walk(str(DEST)):
            os.chmod(root,0o755)
            for f in files: os.chmod(str(Path(root)/f),0o644)
        CONFIG.parent.mkdir(parents=True,exist_ok=True)
        atomic(CONFIG,c); os.chmod(str(CONFIG),0o644)
        previous_params=Path(owner.pw_dir)/'slam_setup/slam_toolbox_params.yaml'
        if c['mode']=='slam' and previous_params.exists():
            shutil.copy2(str(previous_params),str(CONFIG.parent/'slam_toolbox_params.yaml'))
            shutil.copy2(str(previous_params),str(backup/'slam_toolbox_params.yaml'))
        else:
            shutil.copy2(str(BASE/'config/slam_toolbox_params.yaml'),str(CONFIG.parent/'slam_toolbox_params.yaml'))
        RULE.write_text(udev_rule(c['lidar_serial']))
        UNIT.write_text(unit(args.user))
        WRAPPER.write_text('#!/bin/sh\nexec /usr/bin/python3 /opt/swan-lidar/controller.py "$@"\n');WRAPPER.chmod(0o755)
        # El backup permanece root; sólo el directorio de resultados es escribible por el usuario.
        os.chown(str(STATE),owner.pw_uid,owner.pw_gid)
        os.chmod(str(STATE),0o755)
        run(['udevadm','control','--reload-rules'])
        lidar,_ = select_pair(devices(), c['lidar_serial'], c['mcu_serial'])
        run(['udevadm','trigger','--action=change','/sys/class/tty/'+Path(lidar['dev']).name])
        run(['systemctl','daemon-reload'])
        run(['systemctl','enable',SERVICE])
        if not args.no_start: run(['systemctl','start',SERVICE])
    except BaseException:
        restore(backup)
        raise
    print('Instalado. Respaldo: %s\nVerificar: swan-lidar verify --seconds 120 --output ~/lidar-verificacion.json' % backup)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--robot',required=True)
    p.add_argument('--user',required=True)
    p.add_argument('--mode',choices=('lidar','slam'),default='lidar')
    p.add_argument('--mcu',default='/dev/diff_robot_mcu')
    p.add_argument('--lidar-serial')
    p.add_argument('--image',default='swan/slam:2.6.10')
    p.add_argument('--laser-yaw',type=float)
    p.add_argument('--laser-z',type=float,default=0.1125)
    p.add_argument('--odom-topic')
    p.add_argument('--domain-id',type=int,default=0)
    p.add_argument('--allow-shared-container',action='append',default=[],help='Contenedor antiguo con /dev global; sólo se admite si no tiene abierto el LIDAR')
    p.add_argument('--replace-legacy',action='store_true')
    p.add_argument('--disable-gpsd',action='store_true')
    p.add_argument('--no-start',action='store_true')
    p.add_argument('--check',action='store_true')
    install(p.parse_args())

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('ERROR: '+str(e),file=sys.stderr);sys.exit(1)
