#!/usr/bin/env python3
"""La misma verificación previa del robot3; sin diagnóstico con motor girando ni resets USB."""
import json
import os
import signal
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent / 'driver'))
from lidar_lib import Puerto, Registro

def main():
    state = Path('/state')
    state.mkdir(parents=True, exist_ok=True)
    result = {'ok': False, 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    def save():
        with (state / 'preflight.tmp').open('w') as f:
            json.dump(result, f, indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(str(state / 'preflight.tmp'), str(state / 'preflight.json'))
    save()
    def stop(*_): raise InterruptedError('parada solicitada')
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    p = None
    try:
        p = Puerto('/dev/rplidar', Registro())
        result['startup'] = p.arranque_robusto(presupuesto=60)
        result['rest'] = p.parada_robusta()
        result['ok'] = result['startup']['ok'] and result['rest']['ok']
    except Exception as e:
        result['error'] = repr(e)
    finally:
        if p is not None:
            try: p.motor(False)
            except OSError as e: result['stop_error'] = repr(e); result['ok'] = False
            try: p.cerrar()
            except OSError as e: result['close_error'] = repr(e); result['ok'] = False
        save()
        with (state / 'preflight_boots.jsonl').open('a') as f:
            f.write(json.dumps(result) + '\n'); f.flush(); os.fsync(f.fileno())
    print(json.dumps(result), flush=True)
    return 0 if result['ok'] else 1

if __name__ == '__main__': sys.exit(main())
