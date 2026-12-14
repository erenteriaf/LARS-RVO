#!/usr/bin/env python3
"""Driver ROS 2 del RPLIDAR A1 (fw 1.29) con arranque robusto. Sustituye a sllidar_node en el contenedor slam.

Por qué existe: en el robot 3 (medido el 16 nov; los robots 2 y 4 tienen el mismo síntoma, no medido) el canal
anfitrión->LIDAR pierde/corrompe comandos cuando el motor gira o el láser está activo (ver README.md de lidar_arranque). sllidar_node envía 6 comandos con el motor girando, una sola vez y sin
reintentos, y se queda vivo sin publicar. Este nodo:
  - envía los comandos con el motor PARADO y comprueba cada respuesta (lidar_lib.arranque_robusto);
  - arranca el motor sólo cuando el LIDAR confirmó el SCAN; después ya no necesita enviar nada;
  - si el flujo se corta > 3 s, reinicia la secuencia; si no logra arrancar, termina con código 1 (no se queda mudo);
  - al terminar (SIGINT/SIGTERM, también a mitad del arranque) para el motor e intenta dejar el LIDAR en reposo.
Sólo usa HEALTH, INFO, SCAN y STOP. Nunca EXPRESS_SCAN ni GET_LIDAR_CONF.

Publica sensor_msgs/LaserScan en "scan" con las MISMAS convenciones que sllidar_node con angle_compensate:=true:
360 rayos, angle_min=-pi, angle_max=+pi, índice = 359 - int(ángulo en grados), 0 -> inf, intensidad = calidad.

  python3 lidar_nodo.py --ros-args -r __ns:=/robot3 -p serial_port:=/dev/rplidar -p frame_id:=laser
"""
import math
import os
import select
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rclpy  # noqa: E402
from rclpy.node import Node  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from lidar_lib import Puerto, Registro  # noqa: E402

INF = float('inf')
salir = False


def _fin(*_):
    global salir
    salir = True


class Nodo(Node):
    def __init__(self):
        super().__init__('sllidar_node')
        self.declare_parameter('serial_port', '/dev/rplidar')
        self.declare_parameter('frame_id', 'laser')
        self.declare_parameter('range_max', 16.0)
        self.declare_parameter('registro', '')
        self.dev = self.get_parameter('serial_port').value
        self.frame = self.get_parameter('frame_id').value
        self.rmax = float(self.get_parameter('range_max').value)
        self.ruta_reg = self.get_parameter('registro').value or None
        self.pub = self.create_publisher(LaserScan, 'scan', 10)
        self.inc = 2.0 * math.pi / 359.0

    def publicar(self, rangos, intens, t_ini, dur):
        m = LaserScan()
        m.header.stamp = t_ini
        m.header.frame_id = self.frame
        m.angle_min = -math.pi
        m.angle_max = math.pi
        m.angle_increment = self.inc
        m.scan_time = dur
        m.time_increment = dur / 359.0
        m.range_min = 0.05
        m.range_max = self.rmax
        m.ranges = rangos
        m.intensities = intens
        self.pub.publish(m)

    def fluir(self, p):
        """Lee nodos y publica una vuelta por mensaje. Regresa 'corte' si no hay vueltas en 3 s, o 'salir'."""
        buf = bytearray()
        rangos = intens = None
        t_ini = None
        m_ini = 0.0
        ultimo = time.monotonic()
        vueltas = mal = 0
        t_inf = time.monotonic()
        while rclpy.ok() and not salir:
            rclpy.spin_once(self, timeout_sec=0)
            r, _, _ = select.select([p.fd], [], [], 0.2)
            ahora_m = time.monotonic()
            if r:
                try:
                    buf += os.read(p.fd, 8192)
                except BlockingIOError:
                    pass
                sello = self.get_clock().now().to_msg()
                i, n = 0, len(buf)
                while i + 5 <= n:
                    q, a1 = buf[i], buf[i + 1]
                    if ((q ^ (q >> 1)) & 1) and (a1 & 1):
                        if q & 1:                                   # bit S: empieza una vuelta
                            if rangos is not None:
                                self.publicar(rangos, intens, t_ini, ahora_m - m_ini)
                                vueltas += 1
                                ultimo = ahora_m
                            rangos, intens = [INF] * 360, [0.0] * 360
                            t_ini, m_ini = sello, ahora_m
                        if rangos is not None:
                            d = buf[i + 3] | (buf[i + 4] << 8)
                            if d:
                                k = ((a1 >> 1) | (buf[i + 2] << 7)) >> 6        # grados enteros
                                if k > 359:
                                    k = 359
                                rangos[359 - k] = d / 4000.0
                                intens[359 - k] = float(q >> 2)
                        i += 5
                    else:
                        i += 1
                        mal += 1
                del buf[:i]
            if ahora_m - ultimo > 3.0:
                self.get_logger().warn('flujo cortado: sin vueltas completas en 3 s (%d bytes desalineados)' % mal)
                return 'corte'
            if ahora_m - t_inf > 60.0:
                self.get_logger().info('barriendo: %.2f Hz en el último minuto, %d bytes desalineados' % (vueltas / (ahora_m - t_inf), mal))
                t_inf, vueltas, mal = ahora_m, 0, 0
        return 'salir'


def main():
    rclpy.init()
    # Después de rclpy.init (que instala sus propios manejadores): SIGTERM/SIGINT sólo levantan la bandera `salir`;
    # el bucle de lectura y arranque_robusto(cancelar=...) la consultan cada <= 0.2 s (o al terminar una lectura de
    # flujo, <= 2.9 s), y el finally para el motor. Presupuesto total tras SIGTERM <= ~10 s < docker stop -t 12.
    signal.signal(signal.SIGTERM, _fin)
    signal.signal(signal.SIGINT, _fin)
    nodo = Nodo()
    log = nodo.get_logger()
    reg = Registro(nodo.ruta_reg)
    rc, fallos, tras_corte = 0, 0, False
    try:
        p = Puerto(nodo.dev, reg, hupcl=False)
    except OSError as e:
        log.error('FALLO: no puedo abrir %s: %r' % (nodo.dev, e))
        return 1
    log.info('puerto %s abierto; motor parado; arranque robusto (comandos con el motor detenido)' % nodo.dev)
    try:
        while rclpy.ok() and not salir:
            r = p.arranque_robusto(presupuesto=90.0, cancelar=lambda: salir, stop_inicial=tras_corte)
            if r.get('cancelado'):
                log.info('arranque interrumpido por señal de salida')
                break
            if not r['ok']:
                fallos += 1
                log.error('FALLO de arranque del LIDAR (%d/3): %d rondas en %.0f s sin flujo de nodos' % (fallos, r['rondas'], r['seg']))
                if fallos >= 3:
                    rc = 1
                    break
                tras_corte = True
                continue
            fallos = 0
            i = r.get('info') or {}
            log.info('barrido en marcha: rondas=%d (%.1f s) descriptores=%d %.1f Hz serie=%s fw=%s salud=%s' % (
                r['rondas'], r['seg'], r['descriptores'], r['barrido']['hz'], i.get('serie'), i.get('fw'),
                (r.get('salud') or {}).get('estado')))
            if nodo.fluir(p) == 'salir':
                break
            tras_corte = True               # flujo cortado: el A1 puede seguir en modo barrido -> STOP en la ronda 1
    finally:
        # Lo primero: parar el motor. Cada paso protegido: si el USB desapareció, igual se intenta cerrar todo.
        try:
            p.motor(False)
        except OSError as e:
            log.error('no pude parar el motor (DTR): %r' % (e,))
        try:
            d = p.parada_robusta(presupuesto=6.0, asentar=3.0)
            log.info('motor parado; LIDAR en reposo=%s' % d['ok'])
        except OSError as e:
            log.error('parada comprobada fallida: %r' % (e,))
        try:
            p.cerrar()
        except OSError:
            pass
        try:
            nodo.destroy_node()
            rclpy.shutdown()
        except Exception:
            pass
    return rc


if __name__ == '__main__':
    sys.exit(main())
