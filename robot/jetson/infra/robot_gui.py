#!/usr/bin/env python3
"""Servidor de la GUI de diagnostico. Corre DENTRO del contenedor rosdev.

Puente HTTP <-> ROS 2. Sirve gui.html y expone:
  GET  /api/telemetry  -> JSON con ruedas, odom y /status
  POST /api/cmd        -> {"left": rad/s, "right": rad/s}  (por rueda)
  POST /api/twist      -> {"v": m/s, "w": rad/s}
  POST /api/stop       -> ceros inmediatos

SEGURIDAD: el ultimo comando se re-publica a 20 Hz pero se ANULA solo si la
GUI no lo refresca en 1.0 s. Un navegador cerrado o una wifi caida paran el
robot sin depender del watchdog del firmware.
Python 3.6: sin f-strings anidadas, ThreadingMixIn en vez de ThreadingHTTPServer.
"""
import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from std_msgs.msg import String

R = 0.0505          # radio de rueda [m]
L = 0.183           # track [m]
CMD_TTL = 1.0       # s sin refresco -> ceros
FLUSH   = 1.0       # s mandando ceros antes de callar y dejar el watchdog
# El tiempo REAL hasta parada garantizada no es CMD_TTL solo: hay que sumar
# FLUSH (otro tramo de ceros explicitos) y, despues, el watchdog del firmware
# (500 ms) que recien ahi deshabilita motores. Con los valores de arriba eso
# es CMD_TTL+FLUSH (~2 s) + 0.5 s de firmware = ~2.5 s totales, no 1.5 s.
HERE = os.path.dirname(os.path.abspath(__file__))


def _load_token():
    """Token compartido para /api/cmd|twist|stop (S7). Nunca hardcodeado:
    variable de entorno GUI_TOKEN o, si no esta, un archivo local .gui_token
    junto a este script (permisos del operador). Si no hay ninguno de los
    dos, do_POST rechaza todo con 401: preferible a un puente HTTP de motores
    abierto en la red del laboratorio sin que nadie lo haya configurado."""
    tok = os.environ.get('GUI_TOKEN')
    if tok:
        return tok.strip()
    try:
        with open(os.path.join(HERE, '.gui_token'), 'r') as f:
            return f.read().strip()
    except IOError:
        return None


TOKEN = _load_token()


def wheels_to_twist(wl, wr):
    """rad/s por rueda -> (v, w) del cuerpo."""
    return (R * (wl + wr) / 2.0, R * (wr - wl) / L)


class Bridge(Node):
    def __init__(self):
        super().__init__('gui_bridge')
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(JointState, '/wheel_states', self._js, 20)
        self.create_subscription(Odometry, '/odom', self._od, 20)
        self.create_subscription(String, '/status', self._st, 10)
        self.lock = threading.Lock()
        self.vl = self.vr = 0.0
        self.pl = self.pr = 0.0
        self.pose = {'x': 0.0, 'y': 0.0, 'yaw': 0.0}
        self.twist = {'v': 0.0, 'w': 0.0}
        self.status = {}
        self.cmd = (0.0, 0.0)          # (v, w) vigente
        self.cmd_stamp = 0.0
        self.js_count = self.od_count = 0
        self.last_js = 0.0

    def _js(self, m):
        with self.lock:
            self.js_count += 1
            self.last_js = time.time()
            if m.velocity and len(m.velocity) >= 2:
                self.vl, self.vr = float(m.velocity[0]), float(m.velocity[1])
            if m.position and len(m.position) >= 2:
                self.pl, self.pr = float(m.position[0]), float(m.position[1])

    def _od(self, m):
        import math
        q = m.pose.pose.orientation
        with self.lock:
            self.od_count += 1
            self.pose = {
                'x': m.pose.pose.position.x,
                'y': m.pose.pose.position.y,
                'yaw': math.atan2(2.0 * (q.w * q.z), 1.0 - 2.0 * (q.z * q.z)),
            }
            self.twist = {'v': m.twist.twist.linear.x, 'w': m.twist.twist.angular.z}

    def _st(self, m):
        try:
            d = json.loads(m.data)
        except Exception:
            return
        with self.lock:
            self.status = d

    def set_cmd(self, v, w):
        with self.lock:
            self.cmd = (float(v), float(w))
            self.cmd_stamp = time.time()

    def stop(self):
        with self.lock:
            self.cmd = (0.0, 0.0)
            # cmd_stamp=0.0 hacia que age fuera gigante y tick() cayera derecho
            # al 'else: return' sin publicar ni un Twist de cero: ni /api/stop
            # ni el finally de main() frenaban de verdad. Con age=CMD_TTL,
            # tick() entra a la ventana FLUSH y SI publica ceros explicitos.
            self.cmd_stamp = time.time() - CMD_TTL

    def tick(self):
        """Llamado a 20 Hz.

        Vigente -> republica el comando.
        Recien vencido -> manda ceros durante FLUSH s (frenado explicito).
        Vencido hace rato -> NO publica nada, para que el watchdog del firmware
        deshabilite. Publicar cero indefinidamente mantiene enabled=1 y deja el
        residuo del integrador alimentando la banda muerta: es justo el ciclo
        limite de +-0.4 rad/s que medimos en banco.
        """
        now = time.time()
        with self.lock:
            v, w = self.cmd
            age = now - self.cmd_stamp
        if age < CMD_TTL:
            pass                                # comando vigente
        elif age < CMD_TTL + FLUSH:
            v = w = 0.0                         # frenado explicito
            with self.lock:
                self.cmd = (0.0, 0.0)
        else:
            return                              # silencio: que actue el watchdog
        t = Twist()
        t.linear.x = v
        t.angular.z = w
        self.pub.publish(t)

    def snapshot(self):
        with self.lock:
            link = (time.time() - self.last_js) < 1.0 if self.last_js else False
            return {
                'link': link,
                'wheels': {'left': self.vl, 'right': self.vr},
                'positions': {'left': self.pl, 'right': self.pr},
                'pose': dict(self.pose),
                'twist': dict(self.twist),
                'status': dict(self.status),
                'counts': {'js': self.js_count, 'od': self.od_count},
                'cmd': {'v': self.cmd[0], 'w': self.cmd[1]},
            }


BRIDGE = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass                                    # silencio: no ensuciar la consola

    def _send(self, code, body, ctype='application/json'):
        raw = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            try:
                with open(os.path.join(HERE, 'gui.html'), 'r') as f:
                    self._send(200, f.read(), 'text/html; charset=utf-8')
            except IOError:
                self._send(500, '{"error":"falta gui.html"}')
        elif self.path == '/api/telemetry':
            self._send(200, json.dumps(BRIDGE.snapshot()))
        else:
            self._send(404, '{"error":"no encontrado"}')

    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0) or 0)
        raw = self.rfile.read(n) if n else b''   # drenar SIEMPRE el body: con
        # HTTP/1.1 keep-alive, si no se lee el Content-Length aqui, esos bytes
        # quedan pegados al frente del siguiente request en la misma conexion.
        if TOKEN is None or not hmac.compare_digest(
                self.headers.get('X-Gui-Token', ''), TOKEN):
            self._send(401, '{"error":"no autorizado"}')
            return
        try:
            payload = json.loads(raw.decode('utf-8')) if raw else {}
        except Exception:
            self._send(400, '{"error":"json invalido"}')
            return
        if self.path == '/api/stop':
            BRIDGE.stop()
            self._send(200, '{"ok":true,"stopped":true}')
        elif self.path == '/api/cmd':
            wl = float(payload.get('left', 0.0))
            wr = float(payload.get('right', 0.0))
            v, w = wheels_to_twist(wl, wr)
            BRIDGE.set_cmd(v, w)
            self._send(200, json.dumps({'ok': True, 'v': v, 'w': w}))
        elif self.path == '/api/twist':
            BRIDGE.set_cmd(payload.get('v', 0.0), payload.get('w', 0.0))
            self._send(200, '{"ok":true}')
        else:
            self._send(404, '{"error":"no encontrado"}')


class Threaded(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    global BRIDGE
    rclpy.init()
    BRIDGE = Bridge()

    def ros_loop():
        while rclpy.ok():
            rclpy.spin_once(BRIDGE, timeout_sec=0.01)

    def cmd_loop():
        while rclpy.ok():
            BRIDGE.tick()
            time.sleep(0.05)                    # 20 Hz

    threading.Thread(target=ros_loop, daemon=True).start()
    threading.Thread(target=cmd_loop, daemon=True).start()

    srv = Threaded(('0.0.0.0', 8080), Handler)
    print('GUI en http://0.0.0.0:8080  (abre http://192.168.100.240:8080)')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        BRIDGE.stop()
        for _ in range(10):
            BRIDGE.tick()
            time.sleep(0.02)
        rclpy.shutdown()


if __name__ == '__main__':
    main()
