#!/usr/bin/env python3
"""[2026-12-11, §133 operación] Puente de mando A BORDO para el posicionador por OptiTrack (despliegue_marco3/posicionar_ot.py).

Corre dentro del contenedor v14a del robot (cd /ts; /opt/v14/bin/python -u -m despliegue_marco3.puente_mando ...). Abre una sesión
con el relevo del robot (mismo protocolo y límites que los controladores: despliegue_v14.enlace), arma, y reenvía al relevo cada línea
«v w» que llega por stdin (la manda la laptop por ssh a ~10 Hz). Seguridad:
  - vigilante: si no llega una línea en 0.35 s manda (0, 0); si no llega en 1.5 s, o stdin se cierra, o llega «fin», para y sale;
  - recorte |v| ≤ vmax, |ω| ≤ wmax; sólo v ≥ 0 (no retrocede: atrás no hay LIDAR);
  - corte por LIDAR: si el sector frontal (±25°) tiene algo a < 0.25 m, v = 0 (el giro en el sitio sigue permitido);
  - siempre termina con stop + ACK del relevo.
Imprime por stdout una línea por evento («LISTO», «ARMADO», «FIN motivo»). No toca planificador, marco ni nada hasheado.
"""
import argparse
import math
import os
import select
import time

from despliegue_v14 import enlace as EL
from despliegue_v14 import protocolo as P

D_FRENTE = 0.25
SECTOR = math.radians(25.0)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--robot', required=True)
    ap.add_argument('--puerto', type=int, required=True)
    ap.add_argument('--vmax', type=float, default=0.20)
    ap.add_argument('--wmax', type=float, default=1.2)
    ap.add_argument('--laser-yaw', type=float, default=180.0)
    a = ap.parse_args(argv)
    out = lambda s: print(s, flush=True)   # noqa: E731
    rel = EL.ClienteRelevo(a.robot, a.puerto, a.vmax, a.wmax, 0.0, None, lambda s: None)
    st = dict(odom=None, scan=None, frente=math.inf, fallo=None)
    ly = math.radians(a.laser_yaw)

    def on_odom(m, t_rx):
        try:
            st['odom'] = (t_rx, P.num(m, 'rel'))
        except P.ProtocolError:
            pass

    def on_scan(m, t_rx):
        try:
            d = EL.decodificar_scan(m)
        except (ValueError, P.ProtocolError):
            return
        fr = math.inf
        for i, r in enumerate(d['ranges']):
            ang = math.atan2(math.sin(d['a0'] + i * d['da'] + ly), math.cos(d['a0'] + i * d['da'] + ly))
            if abs(ang) <= SECTOR and math.isfinite(r) and r > 0.05:
                fr = min(fr, r)
        try:
            st['scan'] = (t_rx, P.num(m, 'rel'))
        except P.ProtocolError:
            return
        st['frente'] = fr

    rel.on_odom, rel.on_scan = on_odom, on_scan
    rel.on_fallo = lambda mot: st.__setitem__('fallo', st['fallo'] or mot)
    motivo = 'fin'
    try:
        rel.conectar()
        t_lim = time.monotonic() + 10.0
        while time.monotonic() < t_lim:
            now = time.monotonic()
            if rel.hola is not None and st['odom'] and now - st['odom'][0] < 0.3 and st['scan'] and now - st['scan'][0] < 0.6:
                break
            if st['fallo']:
                raise RuntimeError(st['fallo'])
            time.sleep(0.05)
        else:
            raise RuntimeError('datos no listos en 10 s (odom %s, scan %s)' % (st['odom'] is not None, st['scan'] is not None))
        out('LISTO frente %.2f' % st['frente'])
        if not rel.armar():
            raise RuntimeError('el relevo no confirmó el armado')
        out('ARMADO')
        seq, v, w = 0, 0.0, 0.0
        t_linea = time.monotonic()
        nxt = time.monotonic()
        buf = ''
        while True:
            now = time.monotonic()
            if st['fallo']:
                raise RuntimeError(st['fallo'])
            r, _, _ = select.select([0], [], [], 0.0)
            if r:
                chunk = os.read(0, 4096).decode(errors='replace')
                if chunk == '':
                    motivo = 'stdin cerrado'
                    break
                buf += chunk
                *lineas, buf = buf.split('\n')
                lineas = [x.strip() for x in lineas if x.strip()]
                if 'fin' in lineas:
                    motivo = 'fin pedido'
                    break
                if lineas:
                    try:
                        v, w = (float(x) for x in lineas[-1].split()[:2])
                        if not (math.isfinite(v) and math.isfinite(w)):
                            raise ValueError
                    except ValueError:
                        v, w = 0.0, 0.0
                    t_linea = now
            if now - t_linea > 1.5:
                motivo = 'sin mando 1.5 s'
                break
            vv, ww = (v, w) if now - t_linea <= 0.35 else (0.0, 0.0)
            vv = min(max(vv, 0.0), a.vmax)
            ww = min(max(ww, -a.wmax), a.wmax)
            if vv > 0 and st['frente'] < D_FRENTE:
                vv = 0.0
            seq += 1
            obs = min(st['odom'][1], st['scan'][1])
            rel.mando(seq, now, obs, vv, ww)
            nxt += 0.1
            time.sleep(max(0.0, min(nxt - time.monotonic(), 0.1)))
            if nxt < time.monotonic() - 0.5:
                nxt = time.monotonic()
    except KeyboardInterrupt:
        motivo = 'interrumpido'
    except Exception as ex:                          # noqa: BLE001
        motivo = 'error: %s' % ex
    finally:
        try:
            rel.parar(motivo)
        finally:
            rel.cerrar()
        out('FIN %s' % motivo)


if __name__ == '__main__':
    main()
