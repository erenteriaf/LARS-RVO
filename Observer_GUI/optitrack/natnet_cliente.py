#!/usr/bin/env python3
"""Cliente NatNet mínimo (OptiTrack Motive), escrito desde el protocolo público. No usa el SDK.

Probado el 4 nov 2026 con Motive 3.3.3.1 y NatNet 4.2 en 192.168.50.141 (red WiFi "DroneOps"),
transmisión UNICAST a ~124 Hz y eje Z hacia arriba. Cuerpos rígidos: swan01 (id 14) y swan02 (id 15).

Uso:
    /usr/bin/python3 natnet_cliente.py                       # descubre el servidor e imprime 1 línea/s
    /usr/bin/python3 natnet_cliente.py --csv salida.csv      # además guarda cada cuadro
    /usr/bin/python3 natnet_cliente.py --servidor 192.168.50.141 --local 192.168.50.7

Sólo lectura: manda el saludo de conexión, pide la lista de cuerpos y envía keepalives, como
cualquier cliente NatNet. No cambia nada en Motive.

Formato (NatNet 4.1+): cada sección del cuadro trae cuenta y tamaño en bytes. Cuerpo rígido =
id int32, pos 3×float, quat 4×float (qx, qy, qz, qw), error medio float, params int16
(bit 0 = rastreo válido).
"""
import argparse
import math
import select
import socket
import struct
import threading
import time

NAT_CONNECT, NAT_SERVERINFO, NAT_REQUEST_MODELDEF, NAT_MODELDEF = 0, 1, 4, 5
NAT_FRAMEOFDATA, NAT_KEEPALIVE = 7, 10
PUERTO_COMANDOS = 1510


def _pkt(mid, body=b''):
    return struct.pack('<HH', mid, len(body)) + body


def _saludo(ver=(4, 2, 0, 0)):
    body = bytearray(270)
    body[0:5] = b'Ping\0'
    body[265:269] = bytes(ver)
    return struct.pack('<HH', NAT_CONNECT, len(body) + 1) + bytes(body) + b'\0'


def _cstr(d, o):
    e = d.index(b'\0', o)
    return d[o:e].decode(errors='replace'), e + 1


def descubrir(local='', espera=2.0):
    """Broadcast del saludo; devuelve una lista de dicts de servidores que responden."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind((local, 0))
    s.settimeout(0.3)
    for dst in ('255.255.255.255',):
        s.sendto(_saludo(), (dst, PUERTO_COMANDOS))
    out, t0 = {}, time.time()
    while time.time() - t0 < espera:
        try:
            d, a = s.recvfrom(65535)
        except socket.timeout:
            continue
        mid, _ = struct.unpack_from('<HH', d, 0)
        if mid == NAT_SERVERINFO and a[0] not in out:
            out[a[0]] = _info_servidor(d[4:], a[0])
    s.close()
    return list(out.values())


def _info_servidor(p, ip):
    app = p[:256].split(b'\0')[0].decode(errors='replace')
    info = {'ip': ip, 'app': app, 'app_ver': tuple(p[256:260]), 'natnet': tuple(p[260:264])}
    if info['natnet'][0] >= 3 and len(p) >= 279:
        info['reloj_hz'], = struct.unpack_from('<Q', p, 264)
        info['puerto_datos'], = struct.unpack_from('<H', p, 272)
        info['multicast'] = bool(p[274])
        info['grupo'] = '.'.join(map(str, p[275:279]))
    return info


class ClienteNatNet:
    """Conexión unicast (la que usa este Motive). on_cuadro(t_recepción, n_cuadro, {nombre: cuerpo})
    con cuerpo = dict(id, pos=(x, y, z), quat=(qx, qy, qz, qw), error, valido)."""

    def __init__(self, servidor, local='', on_cuadro=None):
        self.srv = (servidor, PUERTO_COMANDOS)
        self.on_cuadro = on_cuadro
        self.nombres = {}
        self.ultimo = {}
        self.cuadros = 0
        self.lock = threading.Lock()
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.bind((local, 0))
        self.s.settimeout(0.3)
        self.local = local
        self.m = None            # [2026-12-10] socket de datos multicast, si el servidor lo anuncia (ese día Motive pasó a multicast)
        self._vivo = True

    def _abrir_multicast(self, info):
        """El servidor anunció multicast (SERVERINFO): los cuadros van a grupo:puerto_datos, no al socket de comandos."""
        if self.m is not None or not info.get('multicast'):
            return
        m = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        m.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        m.bind(('', info.get('puerto_datos') or 1511))
        m.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                     struct.pack('4s4s', socket.inet_aton(info['grupo']), socket.inet_aton(self.local or '0.0.0.0')))
        self.m = m
        print('NatNet: servidor en MULTICAST %s:%d; escuchando el grupo' % (info['grupo'], info.get('puerto_datos') or 1511), flush=True)

    def correr(self, duracion=None):
        self.s.sendto(_saludo(), self.srv)
        time.sleep(0.1)
        self.s.sendto(_pkt(NAT_REQUEST_MODELDEF), self.srv)
        t0 = ka = time.time()
        while self._vivo and (duracion is None or time.time() - t0 < duracion):
            if time.time() - ka > 1.0:
                self.s.sendto(_pkt(NAT_KEEPALIVE), self.srv)
                if not self.nombres:
                    self.s.sendto(_pkt(NAT_REQUEST_MODELDEF), self.srv)
                ka = time.time()
            socks = [self.s] + ([self.m] if self.m is not None else [])
            listos, _, _ = select.select(socks, [], [], 0.3)
            for sk in listos:
                try:
                    d, a = sk.recvfrom(65535)
                except OSError:
                    continue
                mid, _ = struct.unpack_from('<HH', d, 0)
                if mid == NAT_SERVERINFO and sk is self.s:
                    self._abrir_multicast(_info_servidor(d[4:], a[0]))
                elif mid == NAT_MODELDEF:
                    self._modelos(d[4:])
                elif mid == NAT_FRAMEOFDATA:
                    self._cuadro(time.time(), d[4:])

    def parar(self):
        self._vivo = False

    def _modelos(self, p):
        o = 0
        n, = struct.unpack_from('<i', p, o)
        o += 4
        nombres = {}
        for _ in range(n):
            typ, size = struct.unpack_from('<ii', p, o)
            o += 8
            if typ == 1:     # descripción de cuerpo rígido: nombre, id, ...
                nombre, o2 = _cstr(p, o)
                rid, = struct.unpack_from('<i', p, o2)
                nombres[rid] = nombre
            o += size
        with self.lock:
            self.nombres = nombres

    def _cuadro(self, t, p):
        o = 0
        n_cuadro, = struct.unpack_from('<i', p, o)
        o += 4
        for _ in range(2):   # marker sets y marcadores sin etiqueta (legado): se saltan por tamaño
            _, size = struct.unpack_from('<ii', p, o)
            o += 8 + size
        nrb, _ = struct.unpack_from('<ii', p, o)
        o += 8
        cuerpos = {}
        for _ in range(nrb):
            rid, x, y, z, qx, qy, qz, qw, err = struct.unpack_from('<i8f', p, o)
            o += 36
            par, = struct.unpack_from('<h', p, o)
            o += 2
            nombre = self.nombres.get(rid, str(rid))
            cuerpos[nombre] = {'id': rid, 'pos': (x, y, z), 'quat': (qx, qy, qz, qw), 'error': err,
                               'valido': bool(par & 1)}
        with self.lock:
            self.ultimo = cuerpos
            self.cuadros += 1
        if self.on_cuadro:
            self.on_cuadro(t, n_cuadro, cuerpos)


def rumbo_plano(quat):
    """Rumbo (rad) del eje x del cuerpo proyectado al plano XY (Motive con Z hacia arriba)."""
    qx, qy, qz, qw = quat
    fx = 1 - 2 * (qy * qy + qz * qz)
    fy = 2 * (qx * qy + qw * qz)
    return math.atan2(fy, fx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--servidor', default=None, help='IP de Motive (si no, se descubre por broadcast)')
    ap.add_argument('--local', default='', help='IP local de la interfaz de la red de OptiTrack')
    ap.add_argument('--csv', default=None)
    ap.add_argument('--duracion', type=float, default=None)
    args = ap.parse_args()
    srv = args.servidor
    if srv is None:
        encontrados = descubrir(args.local)
        if not encontrados:
            raise SystemExit('ningún servidor NatNet respondió')
        i = encontrados[0]
        print('servidor %s: %s %s, NatNet %s, %s' % (i['ip'], i['app'], '.'.join(map(str, i['app_ver'])),
                                                    '.'.join(map(str, i['natnet'])),
                                                    'multicast ' + i['grupo'] if i.get('multicast') else 'unicast'))
        srv = i['ip']
    f = open(args.csv, 'w') if args.csv else None
    if f:
        f.write('t_recepcion,cuadro,cuerpo,id,x,y,z,qx,qy,qz,qw,error,valido\n')
    ultimo_print = [0.0]

    def on_cuadro(t, n, cuerpos):
        if f:
            for nombre, c in cuerpos.items():
                f.write('%.6f,%d,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d\n' % (
                    (t, n, nombre, c['id']) + c['pos'] + c['quat'] + (c['error'], c['valido'])))
        if t - ultimo_print[0] >= 1.0:
            ultimo_print[0] = t
            print('  '.join('%s (%.3f, %.3f) z %.3f rumbo %.1f°%s' % (
                nombre, c['pos'][0], c['pos'][1], c['pos'][2], math.degrees(rumbo_plano(c['quat'])),
                '' if c['valido'] else ' [NO VÁLIDO]') for nombre, c in sorted(cuerpos.items())), flush=True)

    cli = ClienteNatNet(srv, args.local, on_cuadro)
    try:
        cli.correr(args.duracion)
    except KeyboardInterrupt:
        pass
    finally:
        if f:
            f.close()
    print('cuadros recibidos: %d' % cli.cuadros)


if __name__ == '__main__':
    main()
