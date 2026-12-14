"""Humo de extremo a extremo de arena_loc.ir_a SIN robots (sólo 127.0.0.1): el mundo falso de despliegue_v14/pruebas/humo_tcp.py
(arena 4 × 4, poste, robot uniciclo con retardo, láser girado 180°, odometría 25 Hz, barridos 7 Hz) alimenta el MISMO núcleo de relevo;
ir_a se conecta, arranca con una pista de rumbo errada 25°, arma, navega y debe terminar LLEGO a ≤ 5 cm REALES de la meta.
Con --alto: crea el archivo de ALTO a los 6 s y debe terminar en ALTO confirmado.
Uso (desde theory_sim/):  .venv-rl/bin/python -m arena_loc.pruebas.humo_ir_a [--alto] [--meta 1.0,-1.0]
"""
import json
import math
import os
import sys
import tempfile
import threading
import time

from despliegue_v14 import nucleo_relevo as NR
from despliegue_v14.pruebas import humo_tcp as H

from arena_loc import ir_a


def main(argv):
    alto = '--alto' in argv
    meta = [float(x) for x in (argv[argv.index('--meta') + 1] if '--meta' in argv else '1.0,-1.0').split(',')]
    tmp = tempfile.mkdtemp(prefix='humo_ir_a_')
    reg, archivo_alto = os.path.join(tmp, 'ir_a.jsonl'), os.path.join(tmp, 'ALTO')
    mundo = [None]
    nuc = NR.Nucleo('robot1', H.PUERTO, 0.20, 1.2, lambda v, w: mundo[0] and mundo[0].publicar(v, w), info={'topicos': 'falsos'},
                    log=lambda s: None)
    mundo[0] = H.Mundo(nuc, (-0.8, 0.0, 0.3))
    nuc.start()

    def temporizador():
        while True:
            nuc.emit()
            time.sleep(NR.PERIOD)
    threading.Thread(target=temporizador, daemon=True).start()
    threading.Thread(target=mundo[0].correr, daemon=True).start()
    if alto:
        threading.Timer(6.0, lambda: open(archivo_alto, 'w').close()).start()
    try:
        rc = ir_a.main(['--robot', 'robot1', '--puerto', str(H.PUERTO), '--meta=%g,%g' % tuple(meta), '--rumbo-inicial',
                        '%g' % (math.degrees(0.3) + 25), '--arena', '4,4', '--duracion', '60', '--registro', reg,
                        '--archivo-alto', archivo_alto, '--sin-teclado'])
    finally:
        mundo[0].vivo = False
        nuc.begin_shutdown('fin de la prueba')
        nuc.close()
    recs = [json.loads(l) for l in open(reg)]
    ev = [r['que'] for r in recs if r['k'] == 'evento']
    fin = [r for r in recs if r['k'] == 'fin'][0]
    ticks = [r for r in recs if r['k'] == 'tick']
    x, y, th = mundo[0].q
    e_real = math.hypot(meta[0] - x, meta[1] - y)
    est = [r['pose'] for r in ticks if r['pose']]
    res = dict(eventos=ev, rc=rc, ticks=len(ticks), enviados=sum(1 for r in ticks if r['enviado']), pose_real=[round(x, 3), round(y, 3)],
               pose_estimada=est[-1] if est else None, e_real=round(e_real, 3), alto_confirmado=fin['alto_confirmado'],
               v_max_real=round(mundo[0].max_v, 3), stats=fin['stats'], malos=fin['malos'], registro=reg)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if alto:
        ok = 'ARMADO' in ev and 'ALTO' in ev and fin['alto_confirmado']
    else:
        ok = 'arranque' in ev and 'ARMADO' in ev and 'LLEGO' in ev and e_real <= 0.05 and fin['alto_confirmado']
    print('HUMO ir_a', 'OK' if ok else 'FALLA')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
