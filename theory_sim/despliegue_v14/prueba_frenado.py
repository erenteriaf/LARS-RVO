#!/usr/bin/env python3
"""V14: mandos de prueba ABIERTOS (sin política ni N13) para medir frenado y respuesta del lazo de giro de UN robot (PF-1).

  --tipo recta : (v, 0) durante --t-mando s, luego (0, 0) durante --t-despues s.  Mide retardo de arranque, rapidez alcanzada,
                 retardo de frenado y distancia de frenado (odometría, LIDAR al frente y OptiTrack si hay).
  --tipo giro  : (0, ω) durante --t-mando s, luego (0, 0).  Escalón de giro en el sitio: retardo, sobrepaso de ω y giro tras el corte
                 (sirve para contrastar T_NH = 1.4 s y el retardo/zona muerta supuestos en la simulación).
Seguridad: mismo relevo (perro guardián 0.25 s, ALTO por ./alto.sh), mando a 10 Hz; en `recta` se corta (enclavado) si el rango
mediano al FRENTE (±10°) baja de --d-parada; ALTO con Enter, Ctrl-C o el --archivo-alto. Con --sin-ot no hace falta OptiTrack
(robot 3 en casa: frente a una pared, el LIDAR mide el avance).
Registro JSONL: inicio, odom (cada mensaje), barrido (cada uno, con `frente`), mando (cada tick), pub (eco del relevo), ot, fin.
Analizar con:  .venv-rl/bin/python despliegue_v14/analizar_frenado.py <registro.jsonl> [--ot optitrack.csv --cuerpo 15]
"""
import argparse
import math
import os
import signal
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from despliegue_v14 import enlace as EL, marcos as M, protocolo as P  # noqa: E402


def frente(ranges, a0, da, laser_yaw, semiancho=math.radians(10.0)):
    """mediana de los rangos válidos cuyo rayo, en el marco de la base, cae a <= semiancho del frente."""
    xs = []
    for i, r in enumerate(ranges):
        if math.isfinite(r):
            a = M.wrap(laser_yaw + a0 + i * da)
            if abs(a) <= semiancho:
                xs.append(r)
    xs.sort()
    return xs[len(xs) // 2] if xs else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--robot', required=True)
    ap.add_argument('--puerto', type=int, required=True)
    ap.add_argument('--tipo', choices=('recta', 'giro'), required=True)
    ap.add_argument('--v', type=float, default=0.10)
    ap.add_argument('--w', type=float, default=0.6)
    ap.add_argument('--t-mando', type=float, default=3.0)
    ap.add_argument('--t-despues', type=float, default=3.0)
    ap.add_argument('--vmax', type=float, required=True, help='igual al del relevo')
    ap.add_argument('--wmax', type=float, default=1.2, help='igual al del relevo')
    ap.add_argument('--d-parada', type=float, default=0.60, help='m al frente (recta): por debajo, corte enclavado')
    ap.add_argument('--desfase-reloj', type=float, default=0.0)
    ap.add_argument('--laser-yaw', type=float, default=180.0)
    ap.add_argument('--sin-ot', action='store_true')
    ap.add_argument('--cuerpo-ot', default=None)
    ap.add_argument('--ot-qref', default=None)
    ap.add_argument('--puerto-ot', type=int, default=None)
    ap.add_argument('--registro', default=None)
    ap.add_argument('--archivo-alto', default=str(AQUI / 'ALTO'))
    a = ap.parse_args(argv)
    P.check_limits(a.vmax, a.wmax)
    if a.tipo == 'recta' and not (0.0 < a.v <= a.vmax):
        ap.error('--v debe estar en (0, vmax]')
    if a.tipo == 'giro' and not (0.0 < abs(a.w) <= a.wmax):
        ap.error('|--w| debe estar en (0, wmax]')
    if os.path.exists(a.archivo_alto):
        raise SystemExit('existe %s: bórralo antes' % a.archivo_alto)
    if a.registro is None:
        (AQUI / 'registros').mkdir(exist_ok=True)
        a.registro = str(AQUI / 'registros' / ('frenado_%s_%s_%s.jsonl' % (a.robot, a.tipo, datetime.now().strftime('%Y%m%d_%H%M%S'))))
    out = lambda s: print('[%s] %s' % (a.robot, s), flush=True)   # noqa: E731
    log = EL.Registro(a.registro)
    log.write('inicio', run=uuid.uuid4().hex, utc=datetime.now(timezone.utc).isoformat(), mono=time.monotonic(), version=P.VERSION,
              args=vars(a), prueba='frenado')
    rel = EL.ClienteRelevo(a.robot, a.puerto, a.vmax, a.wmax, a.desfase_reloj, log, out)
    st = dict(odom=None, scan=None, frente=None, fallo=None)
    ly = math.radians(a.laser_yaw)

    def on_odom(m, t_rx):
        try:
            pose = M.planar(m.get('p'), m.get('q'))
            v, w = P.num(m, 'v'), P.num(m, 'w')
            t_acq, lat, sec = rel.reloj(m)
        except (ValueError, P.ProtocolError):
            return
        st['odom'] = (t_acq, pose, v, w, P.num(m, 'rel'))
        log.write('odom', t=round(t_rx, 4), sec=sec, t_adq=round(t_acq, 4), lat=round(lat, 4), p=[round(x, 5) for x in pose],
                  v=round(v, 4), w=round(w, 4))

    def on_scan(m, t_rx):
        try:
            d = EL.decodificar_scan(m)
            t_acq, lat, sec = rel.reloj(m)
        except (ValueError, P.ProtocolError):
            return
        fr = frente(d['ranges'], d['a0'], d['da'], ly)
        st['scan'], st['frente'] = (t_acq, P.num(m, 'rel')), fr
        log.write('barrido', t=round(t_rx, 4), sec=sec, t_adq=round(t_acq, 4), lat=round(lat, 4), a0=d['a0'], da=d['da'], ti=d['ti'],
                  st=d['st'], frente=fr, ranges=[None if not math.isfinite(x) else x for x in d['ranges']])

    rel.on_odom, rel.on_scan = on_odom, on_scan
    rel.on_fallo = lambda mot: st.__setitem__('fallo', st['fallo'] or mot)
    ot = None
    if not a.sin_ot:
        from despliegue_v14.controlador_v14 import CUERPO_OT, PUERTO_OT
        ot = EL.ReceptorOT(a.puerto_ot or PUERTO_OT.get(a.robot), a.cuerpo_ot or CUERPO_OT.get(a.robot), q_ref=EL.leer_qref(a.ot_qref))
    alto = threading.Event()
    if sys.stdin is not None and sys.stdin.isatty():
        threading.Thread(target=lambda: (sys.stdin.readline(), alto.set()), daemon=True).start()

    def on_term(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)       # F7: en segundo plano SIGINT llega ignorado
    motivo = 'fin'
    try:
        rel.conectar()
        t_lim = time.monotonic() + 10.0
        while time.monotonic() < t_lim:
            now = time.monotonic()
            ok = (rel.hola is not None and st['odom'] and now - st['odom'][0] < 0.3 and st['scan'] and now - st['scan'][0] < 0.6
                  and (ot is None or (ot.ultimo() and now - ot.ultimo()[0] < 0.3)))
            if ok:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('datos no listos en 10 s: odom %s scan %s ot %s' % (st['odom'] is not None, st['scan'] is not None,
                                                                                    None if ot is None else ot.ultimo() is not None))
        if a.tipo == 'recta' and (st['frente'] is None or st['frente'] < a.d_parada + a.v * a.t_mando + 0.3):
            raise RuntimeError('espacio al frente %s m insuficiente para %.2f m/s × %.1f s + %.2f m' % (st['frente'], a.v, a.t_mando,
                                                                                                      a.d_parada))
        out('frente %.2f m; ARMANDO' % (st['frente'] or -1))
        if not rel.armar():
            raise RuntimeError('el relevo no confirmó el armado')
        log.write('evento', t=round(time.monotonic(), 4), que='ARMADO')
        t0 = time.monotonic()
        nxt = t0
        seq = 0
        while True:
            now = time.monotonic()
            fase = 'mando' if now - t0 < a.t_mando else ('despues' if now - t0 < a.t_mando + a.t_despues else None)
            if fase is None:
                break
            if st['fallo']:
                raise RuntimeError(st['fallo'])
            if alto.is_set() or os.path.exists(a.archivo_alto):
                motivo = 'ALTO del operador'
                break
            if a.tipo == 'recta' and fase == 'mando' and st['frente'] is not None and st['frente'] < a.d_parada:
                motivo = 'corte: frente %.2f m < %.2f' % (st['frente'], a.d_parada)
                fase = 'corte'
            v, w = (0.0, 0.0)
            if fase == 'mando':
                v, w = (a.v, 0.0) if a.tipo == 'recta' else (0.0, a.w)
            seq += 1
            obs = min(st['odom'][4], st['scan'][1])
            rel.mando(seq, now, obs, v, w)
            o = ot.ultimo() if ot is not None else None
            log.write('mando', t=round(now, 4), fase=fase, v=v, w=w, seq=seq, frente=st['frente'],
                      ot=None if o is None else [round(o[0], 4), round(o[1], 4), round(o[2], 4), round(o[3], 5)],
                      pub=rel.relevo.get('pub'))
            if fase == 'corte':
                break
            nxt += 0.1
            time.sleep(max(0.0, nxt - time.monotonic()))
    except KeyboardInterrupt:
        motivo = 'Ctrl-C/SIGTERM'
    except Exception as ex:                          # noqa: BLE001
        motivo = 'error: %s' % ex
        out(motivo)
    finally:
        ack = rel.parar(motivo)
        t_end = time.monotonic() + 1.0                # sigue registrando odometría/barridos 1 s tras el stop
        while time.monotonic() < t_end:
            time.sleep(0.05)
        out('fin (%s); ALTO %s; registro %s' % (motivo, 'confirmado' if ack else 'SIN CONFIRMAR: mira el robot', a.registro))
        log.write('fin', t=round(time.monotonic(), 4), motivo=motivo, alto_confirmado=bool(ack), relevo=rel.relevo)
        rel.cerrar()
        if ot is not None:
            ot.parar()
        log.close()


if __name__ == '__main__':
    main()
