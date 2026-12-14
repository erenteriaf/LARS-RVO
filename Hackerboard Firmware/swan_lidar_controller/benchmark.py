#!/usr/bin/env python3
"""Reinicios de SOFTWARE (no encendidos físicos) y resumen del registro de arranques."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from controller import run, SERVICE, CONTAINER, CONFIG, STATE, BASE, atomic


def summary(path):
    rows=[];bad=[]
    if path.exists():
        for i,line in enumerate(path.read_text().splitlines(),1):
            try: rows.append(json.loads(line))
            except ValueError: bad.append(i)
    boots={}
    for r in rows: boots.setdefault(r['boot_id'],[]).append(r)
    return dict(records=len(rows),invalid_lines=bad,distinct_boots=len(boots),
                boots=[dict(boot_id=k,attempts=len(v),successes=sum(bool(x.get('ok')) for x in v)) for k,v in sorted(boots.items())],
                note='boot_id distinto no distingue reinicio caliente de apagado físico; registrar protocolo manual')


def benchmark(n, seconds, output):
    if os.geteuid()!=0: raise ValueError('Se necesita sudo para reiniciar sólo swan-lidar.service')
    if not 1 <= n <= 20: raise ValueError('n debe estar entre1 y20')
    if seconds < 10: raise ValueError('Medir al menos10s por intento')
    previous=run(['systemctl','is-active',SERVICE],check=False).stdout.strip()
    result=dict(kind='software_restarts',trials=[],boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    try:
        for i in range(n):
            trial={'trial':i+1,'ok':False}
            result['trials'].append(trial)
            # Pausa y arranque sólo del controlador LIDAR; no toca MCU, WiFi ni USB global.
            run(['systemctl','stop',SERVICE])
            old=run(['docker','inspect','-f','{{.Id}}',CONTAINER],check=False).stdout.strip()
            run(['systemctl','reset-failed',SERVICE],check=False)
            run(['systemctl','start',SERVICE])
            t0=time.monotonic()
            ready=False
            while time.monotonic()-t0 < 180:
                new=run(['docker','inspect','-f','{{.Id}}',CONTAINER],check=False).stdout.strip()
                logs=run(['docker','logs','--tail','30',CONTAINER],check=False)
                if new and new!=old and 'barrido en marcha' in logs.stdout+logs.stderr:
                    ready=True; break
                time.sleep(2)
            trial['ready_s']=round(time.monotonic()-t0,2)
            if ready:
                p=run([sys.executable,str(BASE/'controller.py'),'verify','--seconds',str(seconds)],check=False,timeout=seconds+40)
                try: trial['measurement']=json.loads(p.stdout)
                except ValueError: trial['error']=p.stdout+p.stderr
                trial['ok']=p.returncode==0
            else: trial['error']='Sin confirmación de barrido dentro de180s'
            atomic(output,result)
            print('intento%d: %s' % (i+1,'PASS' if trial['ok'] else 'FAIL'),flush=True)
    finally:
        if previous!='active': run(['systemctl','stop',SERVICE],check=False)
        else:
            run(['systemctl','reset-failed',SERVICE],check=False)
            run(['systemctl','start',SERVICE],check=False)
        atomic(output,result)
    return 0 if all(x['ok'] for x in result['trials']) else 1

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action')
    s=sub.add_parser('summary');s.add_argument('--file',default=str(STATE/'preflight_boots.jsonl'))
    b=sub.add_parser('run');b.add_argument('--trials',type=int,default=5);b.add_argument('--seconds',type=int,default=30);b.add_argument('--output',required=True)
    a=p.parse_args()
    if a.action=='summary':print(json.dumps(summary(Path(a.file)),indent=2))
    elif a.action=='run':sys.exit(benchmark(a.trials,a.seconds,Path(a.output)))
    else:p.print_help();sys.exit(2)
