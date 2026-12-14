#!/usr/bin/env python3
"""Benchmark pasivo dentro de Humble; nunca publica órdenes."""
import json
import math
import sys
import time
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry, OccupancyGrid

robot, duration, mode = sys.argv[1], float(sys.argv[2]), sys.argv[3]
odom_topic = sys.argv[4] if len(sys.argv) > 4 else '/' + robot + '/odom'
rclpy.init(); node = rclpy.create_node('swan_lidar_verification')
data = {'scan': [], 'odom': []}
counts = {'maps': 0, 'min_finite_rays': None, 'invalid_messages': 0}
def scan(m):
    data['scan'].append(time.monotonic())
    n = sum(math.isfinite(x) and m.range_min <= x <= m.range_max for x in m.ranges)
    counts['min_finite_rays'] = min(n, counts['min_finite_rays']) if counts['min_finite_rays'] is not None else n
    if len(m.ranges) != 360 or m.header.frame_id != 'laser': counts['invalid_messages'] += 1
    counts['rays'] = len(m.ranges)
def odom(m): data['odom'].append(time.monotonic())
def map_cb(m): counts['maps'] += 1
node.create_subscription(LaserScan, '/'+robot+'/scan', scan, qos_profile_sensor_data)
node.create_subscription(Odometry, odom_topic, odom, qos_profile_sensor_data)
node.create_subscription(OccupancyGrid, '/'+robot+'/map', map_cb, 10)
t0 = time.monotonic()
while time.monotonic() - t0 < duration: rclpy.spin_once(node, timeout_sec=0.2)
result = {'robot': robot, 'duration_s': duration, 'mode': mode, 'counts': counts}
for topic, a in data.items():
    result[topic] = dict(messages=len(a), hz=(len(a)-1)/(a[-1]-a[0]) if len(a)>1 else 0,
                        max_gap_s=max([y-x for x,y in zip(a,a[1:])] or [duration]),
                        first_s=a[0]-t0 if a else duration, last_age_s=time.monotonic()-a[-1] if a else duration)
s = result['scan']; o = result['odom']
result['scan_ok'] = (s['hz'] >= 4 and s['messages'] >= duration*4 and s['max_gap_s'] < 1
                     and s['last_age_s'] < 1 and not counts['invalid_messages']
                     and (counts['min_finite_rays'] or 0) > 0)
result['slam_ok'] = o['hz'] > 10 and counts['maps'] > 0
result['ok'] = result['scan_ok'] and (mode != 'slam' or result['slam_ok'])
print(json.dumps(result), flush=True)
node.destroy_node(); rclpy.shutdown()
sys.exit(0 if result['ok'] else 1)
