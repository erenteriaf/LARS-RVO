"""Humo de extremo a extremo del controlador comparador SIN robots (sólo 127.0.0.1): el mundo falso y el núcleo de relevo de
despliegue_v14/pruebas/humo_tcp.py (arena 4 m, un poste, uniciclo con retardo, OptiTrack por UDP), y el controlador REAL
`comparadores.controlador_comparador.main` con el método pedido. Debe ARMAR, llegar (LLEGO) o, con --alto, parar por el archivo ALTO.

Uso (desde theory_sim): .venv-rl/bin/python -m comparadores.pruebas.humo_tcp --metodo orca|avocado|bbpso|bbpso_voraz [--config literal|reajustado] [--alto] [--abordo]
  --abordo: como a bordo (--fuente-pose mapa con un mapa de las PAREDES del mundo falso; el poste queda fuera del mapa ->
  «desconocido»), --sin-bloqueos y --desconocidos.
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


def main(argv):
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d   # noqa: E731
    metodo = opt('--metodo', 'orca')
    config = opt('--config', 'literal')
    alto = '--alto' in argv
    tmp = tempfile.mkdtemp(prefix='humo_comp_')
    reg = os.path.join(tmp, 'robot1.jsonl')
    archivo_alto = os.path.join(tmp, 'ALTO')
    mundo = [None]
    nuc = NR.Nucleo('robot1', H.PUERTO, 0.20, 1.2, lambda v, w: mundo[0] and mundo[0].publicar(v, w), info={'topicos': 'falsos'},
                    log=lambda s: None)
    mundo[0] = H.Mundo(nuc, (-0.8, 0.0, 0.3), 'adelante')
    nuc.start()

    def temporizador():
        while True:
            nuc.emit()
            time.sleep(NR.PERIOD)
    threading.Thread(target=temporizador, daemon=True).start()
    threading.Thread(target=mundo[0].correr, daemon=True).start()
    if alto:
        threading.Timer(8.0, lambda: open(archivo_alto, 'w').close()).start()
    from comparadores import controlador_comparador as CC
    extra = []
    if '--abordo' in argv:
        import numpy as np
        s_ = np.arange(-2.0, 2.0, 0.01)
        P = np.concatenate([np.column_stack([s_, np.full_like(s_, v)]) for v in (-2.0, 2.0)] +
                           [np.column_stack([np.full_like(s_, v), s_]) for v in (-2.0, 2.0)])
        mapa = os.path.join(tmp, 'mapa_falso.npz')
        np.savez(mapa, puntos=P)
        extra = ['--fuente-pose', 'mapa', '--mapa', mapa, '--pose-inicial=-0.8,0.0,%.2f' % math.degrees(0.3), '--sin-bloqueos',
                 '--desconocidos']
    try:
        CC.main(['--metodo', metodo, '--config', config, '--robot', 'robot1', '--puerto', str(H.PUERTO), '--puerto-ot', str(H.PUERTO_OT), '--meta', '0.9,0.0',
                 '--v_max', '0.20', '--duracion', '40', '--registro', reg, '--archivo-alto', archivo_alto] + extra)
    finally:
        mundo[0].vivo = False
        nuc.begin_shutdown('fin de la prueba')
        nuc.close()
    recs = [json.loads(l) for l in open(reg)]
    ev = [r['que'] for r in recs if r['k'] == 'evento']
    ticks = [r for r in recs if r['k'] == 'tick']
    comp = [r for r in recs if r['k'] == 'comparador']
    env = [r for r in ticks if r.get('enviado')]
    fin = [r for r in recs if r['k'] == 'fin'][0]
    x, y, th = mundo[0].q
    escudo = sum(1 for r in ticks if r.get('cat') == 'ESCUDO')
    res = dict(metodo=metodo, config=config, abordo='--abordo' in argv,
               fuente_pose=sorted({r.get('fuente_pose') for r in ticks}, key=str), desconocidos_max=max((r.get('n_desc', 0) for r in comp), default=0),
               icp_ok=sum(1 for r in ticks if (r.get('icp') or {}).get('ok')), eventos=ev, ticks=len(ticks), ticks_enviados=len(env), registros_comparador=len(comp),
               v_max_real=round(mundo[0].max_v, 3), pose_final=[round(x, 3), round(y, 3)], d_meta_final=round(math.hypot(0.9 - x, y), 3),
               fin_motivo=fin['motivo'], alto_confirmado=fin['alto_confirmado'], ticks_escudo=escudo, paradas=fin['paradas'],
               t_tick_ms_max=max(r['dt_tick'] for r in ticks) * 1e3,
               t_nucleo_ms_p95=sorted(r['tiempos']['total'] for r in ticks if r.get('tiempos'))[int(0.95 * len(ticks)) - 1]
               if ticks else None, registro=reg)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    ok = ('ARMADO' in ev and 'comparador' in ev and len(env) >= (1 if alto else 10) and fin['alto_confirmado'] and escudo == 0
          and (('ALTO' in ev) if alto else ('LLEGO' in ev)))
    print('HUMO', metodo, config, 'OK' if ok else 'FALLA')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
