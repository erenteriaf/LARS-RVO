#!/usr/bin/env python3
"""[findings §AAAAAA-133] Lanzador de la LAPTOP del paquete 3 = despliegue_marco/lanzar_abordo_marco.py (importado, no copiado) con:
  - cada robot corre despliegue_marco3/abordo_m3.sh (X_A y X_0 registrados; I1–I3; espera GO);
  - I6 barrera de arranque: un hilo mira los .out de la corrida; cuando TODOS los robots imprimieron «LISTO_GO», crea el archivo GO en
    todos a la vez (ssh en paralelo, `abordo_m3.sh go`) y lo registra en <tag>_go.json. Si en 120 s no están todos, NO manda GO y lo
    avisa (el operador detiene con Ctrl-C).
Uso (desde theory_sim): .venv-rl/bin/python despliegue_marco3/lanzar_m3.py --tag X --planificador ORCA_0 --marco M0 --plan ...
"""
import concurrent.futures
import json
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from despliegue_marco import lanzar_abordo_marco as L  # noqa: E402
from despliegue_marco.post148 import abordo_b12 as AB  # noqa: E402
from despliegue_marco3 import abordo_m3 as A3  # noqa: E402

ABORDO_M3 = '~/v14a/theory_sim/despliegue_marco3/abordo_m3.sh'
L.PLANIFICADORES = tuple(L.PLANIFICADORES) + tuple(AB.BRAZOS) + tuple(A3.BRAZOS_0)
L.ABORDO_MARCO = ABORDO_M3
ESPERA_GO = 120.0


def _arg(argv, k):
    return argv[argv.index(k) + 1] if k in argv else None


def barrera(tag, robots, ses, salida=print, ssh=None, espera=ESPERA_GO, paso=0.2):
    """espera LISTO_GO de todos en <ses>/<tag>_rN.out y crea GO en todos a la vez; devuelve el registro."""
    ssh = ssh or L.ssh
    t0 = time.monotonic()
    listos = {}
    while time.monotonic() - t0 < espera:
        for r in robots:
            if r in listos:
                continue
            f = ses / ('%s_r%d.out' % (tag, r))
            if f.exists() and 'LISTO_GO' in f.read_text(errors='replace'):
                listos[r] = round(time.monotonic() - t0, 2)
        if len(listos) == len(robots):
            break
        time.sleep(paso)
    reg = dict(tag=tag, robots=robots, listos_s=listos)
    if len(listos) < len(robots):
        faltan = [r for r in robots if r not in listos]
        reg.update(go=False, faltan=faltan)
        salida('BARRERA: sin LISTO_GO de %s en %.0f s -> NO se manda GO (Ctrl-C para detener)' % (faltan, espera))
    else:
        g = 'GO_%s' % tag
        t_go = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(robots)) as ex:
            acks = dict(ex.map(lambda r: (r, ssh(r, '%s go %s' % (ABORDO_M3, g), timeout=20).stdout.strip()), robots))
        reg.update(go=True, t_go_s=round(t_go - t0, 2), duracion_go_s=round(time.monotonic() - t_go, 2), acks=acks)
        salida('BARRERA: GO a %s (listos en %s s; ssh %.2f s)' % (robots, listos, reg['duracion_go_s']))
    (ses / ('%s_go.json' % tag)).write_text(json.dumps(reg, indent=1))
    return reg


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    tag, plan = _arg(argv, '--tag'), _arg(argv, '--plan')
    if tag and plan and '--solo-observar' not in argv:
        P = json.loads(Path(plan).read_text() if plan.endswith('.json') else plan)
        robots = [p['robot'] for p in P]
        threading.Thread(target=barrera, args=(tag, robots, L.SES), kwargs=dict(salida=lambda s: print(s, flush=True)),
                         daemon=True, name='barrera').start()
    sys.argv = [sys.argv[0]] + argv
    return L.main()


if __name__ == '__main__':
    sys.exit(main())
