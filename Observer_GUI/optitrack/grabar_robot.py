#!/usr/bin/env python3
"""Graba odometría y pose de SLAM de un robot y las saca por stdout (CSV). Corre DENTRO del contenedor
`slam` del robot (Humble, python3.6), así que no depende de DDS entre redes. Sólo escucha.

    ssh swarm02 'docker exec -i slam bash -c "source /opt/ros/humble/install/setup.bash && \
        python3 - robot2 /robot2/odom 60"' < grabar_robot.py > robot2.csv

Columnas: t_pared (s, reloj del robot), tipo (odom|m2o), x, y, yaw, v, w
  odom: pose odom->base_link de la placa de motores; m2o: map->odom de slam_toolbox.
  pose de SLAM en su mapa = m2o ⊕ odom.
"""
import math
import sys
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from tf2_msgs.msg import TFMessage


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def main():
    robot = sys.argv[1] if len(sys.argv) > 1 else 'robot2'
    odom_topic = sys.argv[2] if len(sys.argv) > 2 else '/%s/odom' % robot
    dur = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    rclpy.init()
    n = Node('grabar_%s' % robot)
    out = sys.stdout
    out.write('t_pared,tipo,x,y,yaw,v,w\n')

    def od(m):
        p = m.pose.pose
        out.write('%.6f,odom,%.5f,%.5f,%.5f,%.4f,%.4f\n' % (time.time(), p.position.x, p.position.y,
                                                           yaw_of(p.orientation), m.twist.twist.linear.x,
                                                           m.twist.twist.angular.z))

    def tf(m):
        for t in m.transforms:
            if t.header.frame_id.lstrip('/') == 'map' and t.child_frame_id.lstrip('/') == 'odom':
                tr = t.transform
                out.write('%.6f,m2o,%.5f,%.5f,%.5f,0,0\n' % (time.time(), tr.translation.x, tr.translation.y,
                                                             yaw_of(tr.rotation)))

    n.create_subscription(Odometry, odom_topic, od, qos_profile_sensor_data)
    n.create_subscription(TFMessage, '/%s/tf' % robot, tf, QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT))
    t0 = time.time()
    while time.time() - t0 < dur:
        rclpy.spin_once(n, timeout_sec=0.1)
    out.flush()


if __name__ == '__main__':
    main()
