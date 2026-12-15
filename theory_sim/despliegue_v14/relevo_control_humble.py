#!/usr/bin/env python3
"""[V14] COPIA de despliegue_v12d/relevo_control_humble.py (2026-11-14): sólo cambian el paquete importado y el nombre del nodo.
Relevo ROS 2 Humble <-> TCP local para el controlador v12d de UN robot (versión v12d-despliegue-2; findings §AAAAAA-28).
Corre en un contenedor ros:humble-ros-base (nunca Jazzy contra los robots). Este archivo sólo ADAPTA ROS; la lógica de sesiones,
validación, ALTO y perro guardián está en nucleo_relevo.py (la misma que usa el relevo falso del ensayo en seco).

- Reenvía scan, odom, TF dinámico y estático CON sus sellos y frames originales, más el instante de recepción (monotónico y reloj
  ROS del mismo momento) para que el controlador alinee tiempos (auditoría 0126 B3/B4). Los callbacks sólo encolan: el envío TCP es
  de otro hilo y no puede bloquear el ejecutor (B7).
- Publica /cmd_vel (QoS profundidad 1) desde un único timer de 20 Hz: no-cero SÓLO con sesión ARMADA y un mando vigente
  (edad desde su creación <= 0.25 s); ceros en cualquier otro caso (B1/B6/B7).
- Señales: SignalHandlerOptions.NO + manejadores propios que sólo marcan un evento; el bucle spin_once cierra en orden: bloquea
  mandos, publica ceros con el contexto aún válido, avisa al controlador y DESPUÉS destruye nodo y contexto (B6).
"""
import argparse
import math
import os
import signal
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rclpy  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data  # noqa: E402
from rclpy.signals import SignalHandlerOptions  # noqa: E402
from sensor_msgs.msg import LaserScan  # noqa: E402
from tf2_msgs.msg import TFMessage  # noqa: E402

from despliegue_v14 import nucleo_relevo as NR, protocolo as P  # noqa: E402

fin = P.fin


def stamp_s(st):
    return st.sec + st.nanosec * 1e-9


def tf_dict(t):
    tr, q = t.transform.translation, t.transform.rotation
    return {'parent': t.header.frame_id, 'child': t.child_frame_id, 'sec': stamp_s(t.header.stamp),
            'p': [fin(tr.x), fin(tr.y), fin(tr.z)], 'q': [fin(q.x), fin(q.y), fin(q.z), fin(q.w)]}


class Relay(Node):
    def __init__(self, a):
        super().__init__('relevo_v14_' + a.robot)
        self.a = a
        cmd_qos = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.RELIABLE)
        self.pub = self.create_publisher(Twist, a.cmd_topic, cmd_qos)
        topics = dict(scan=a.scan_topic, odom=a.odom_topic, tf=a.tf_topic, tf_static=a.tf_static_topic, cmd=a.cmd_topic)
        self.nucleo = NR.Nucleo(a.robot, a.port, a.vmax, a.wmax, self._publish,
                                info={'topicos': topics, 'dominio': os.environ.get('ROS_DOMAIN_ID', ''),
                                      'solo_local': os.environ.get('ROS_LOCALHOST_ONLY', '')},
                                log=lambda s: self.get_logger().info(s))
        tf_qos = QoSProfile(depth=100, reliability=ReliabilityPolicy.BEST_EFFORT)
        tfs_qos = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(Odometry, a.odom_topic, self._odom, qos_profile_sensor_data)
        self.create_subscription(LaserScan, a.scan_topic, self._scan, qos_profile_sensor_data)
        self.create_subscription(TFMessage, a.tf_topic, self._tf, tf_qos)
        self.create_subscription(TFMessage, a.tf_static_topic, self._tfs, tfs_qos)
        self.create_timer(NR.PERIOD, self.nucleo.emit)
        self.get_logger().info('relevo %s %s: scan=%s odom=%s tf=%s tf_static=%s cmd=%s puerto=%d alto=%d vmax=%.3f wmax=%.3f' % (
            a.robot, P.VERSION, a.scan_topic, a.odom_topic, a.tf_topic, a.tf_static_topic, a.cmd_topic, a.port,
            self.nucleo.alto_port, a.vmax, a.wmax))

    def _publish(self, v, w):
        t = Twist()
        t.linear.x = float(v)
        t.angular.z = float(w)
        self.pub.publish(t)

    def _rx(self):
        return time.monotonic(), self.get_clock().now().nanoseconds * 1e-9

    # -- robot -> controlador (sólo encolan)
    def _odom(self, m):
        rel, ros = self._rx()
        p, q, tw = m.pose.pose.position, m.pose.pose.orientation, m.twist.twist
        self.nucleo.push({'t': 'odom', 'sec': stamp_s(m.header.stamp), 'frame': m.header.frame_id, 'child': m.child_frame_id,
                          'p': [fin(p.x), fin(p.y), fin(p.z)], 'q': [fin(q.x), fin(q.y), fin(q.z), fin(q.w)],
                          'v': fin(tw.linear.x), 'w': fin(tw.angular.z), 'rel': rel, 'ros': ros})

    def _scan(self, m):
        rel, ros = self._rx()
        rng = [round(v, 4) if math.isfinite(v) else None for v in m.ranges]
        nnan = sum(1 for v in m.ranges if math.isnan(v))               # REP-117: NaN = lectura errónea, ±Inf = fuera de alcance
        npinf = sum(1 for v in m.ranges if v == math.inf)
        nninf = sum(1 for v in m.ranges if v == -math.inf)
        self.nucleo.push({'t': 'scan', 'sec': stamp_s(m.header.stamp), 'frame': m.header.frame_id, 'a0': fin(m.angle_min),
                          'da': fin(m.angle_increment), 'ti': fin(m.time_increment), 'st': fin(m.scan_time),
                          'rmin': fin(m.range_min), 'rmax': fin(m.range_max), 'ranges': rng, 'nnan': nnan, 'npinf': npinf,
                          'nninf': nninf, 'rel': rel, 'ros': ros}, kind='scan')

    def _tf(self, m):
        rel, ros = self._rx()
        self.nucleo.push({'t': 'tf', 'tfs': [tf_dict(t) for t in m.transforms], 'rel': rel, 'ros': ros})

    def _tfs(self, m):
        rel, ros = self._rx()
        for t in m.transforms:
            d = tf_dict(t)
            d.update({'t': 'tfs', 'rel': rel, 'ros': ros})
            self.nucleo.push(d, keep_as=d['parent'] + '>' + d['child'])


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--robot', required=True)
    ap.add_argument('--port', type=int, required=True)
    ap.add_argument('--scan-topic')
    ap.add_argument('--odom-topic')
    ap.add_argument('--tf-topic')
    ap.add_argument('--tf-static-topic')
    ap.add_argument('--cmd-topic')
    ap.add_argument('--vmax', type=float, required=True)
    ap.add_argument('--wmax', type=float, default=1.2)
    a = ap.parse_args(argv)
    P.check_limits(a.vmax, a.wmax)                      # finitos, positivos y dentro del dominio de la prueba (B1)
    r = a.robot
    a.scan_topic = a.scan_topic or '/%s/scan' % r
    a.odom_topic = a.odom_topic or '/%s/odom' % r
    a.tf_topic = a.tf_topic or '/%s/tf' % r
    a.tf_static_topic = a.tf_static_topic or '/%s/tf_static' % r
    a.cmd_topic = a.cmd_topic or '/%s/cmd_vel' % r
    return a


def main(argv=None):
    a = parse_args(argv)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    stop_ev = threading.Event()
    why = ['']

    def on_signal(signum, _frame):
        why[0] = why[0] or signal.Signals(signum).name
        stop_ev.set()

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    node = Relay(a)
    ex = SingleThreadedExecutor()
    ex.add_node(node)
    node.nucleo.start()
    try:
        while not stop_ev.is_set() and rclpy.ok():
            ex.spin_once(timeout_sec=0.05)
    except BaseException as e:                          # noqa: BLE001 — cualquier fallo cierra en orden
        why[0] = why[0] or 'excepción: %r' % (e,)
    finally:
        node.nucleo.begin_shutdown(why[0] or 'fin')
        n = node.nucleo.publish_final_zeros(5, 0.02)
        node.get_logger().info('cierre (%s): %d/5 ceros publicados con el contexto válido; %s' % (why[0], n, node.nucleo.snapshot()))
        node.nucleo.close()
        ex.remove_node(node)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
