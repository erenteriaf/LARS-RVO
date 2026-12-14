#!/usr/bin/env python3
"""odom (del firmware, micro-ROS) -> TF odom->base_link, para slam_toolbox.

El firmware publica /<robot>/odom (nav_msgs/Odometry) pero no la TF. Este nodo
la reemite. Corre con namespace del robot y /tf remapeado a /<robot>/tf, asi
el arbol TF de cada robot queda aislado (ningun robot ve la TF de otro).

Python 3.6 (contenedor Humble sobre bionic).

Sello de tiempo: se usa el del mensaje (reloj del firmware, sincronizado). Si se
aleja mas de max_skew s del reloj de la Jetson, se re-sella con now() y se
avisa, para que slam_toolbox no descarte los scans por extrapolacion
(parametro ROS max_skew, 0.5 s por defecto).
"""
import sys

import rclpy
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from tf2_ros import TransformBroadcaster


class OdomTfBridge(Node):
    def __init__(self):
        super().__init__('odom_tf_bridge')
        self.max_skew = float(self.declare_parameter('max_skew', 0.5).value)
        self.tfb = TransformBroadcaster(self)
        self.n = 0
        self.restamped = 0
        self.create_subscription(Odometry, 'odom', self._on_odom, qos_profile_sensor_data)
        self.create_timer(10.0, self._report)

    def _on_odom(self, msg):
        now = self.get_clock().now()
        stamp = msg.header.stamp
        skew = abs((now - Time.from_msg(stamp)).nanoseconds) * 1e-9
        if skew > self.max_skew:
            stamp = now.to_msg()
            self.restamped += 1
        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = msg.header.frame_id or 'odom'
        t.child_frame_id = msg.child_frame_id or 'base_link'
        p = msg.pose.pose
        t.transform.translation.x = p.position.x
        t.transform.translation.y = p.position.y
        t.transform.translation.z = p.position.z
        t.transform.rotation = p.orientation
        self.tfb.sendTransform(t)
        self.n += 1

    def _report(self):
        self.get_logger().info('odom->TF: %d mensajes en 10 s, re-sellados %d' % (self.n, self.restamped))
        self.n = 0
        self.restamped = 0


def main():
    rclpy.init(args=sys.argv)
    node = OdomTfBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
