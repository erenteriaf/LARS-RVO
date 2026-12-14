#!/usr/bin/env python3
"""Acceso serie mínimo al RPLIDAR A1 (fw 1.29) con registro JSONL de cada acción.

Sin dependencias (termios/fcntl): corre con el python3.6 de la Jetson, sin pyserial y sin root
(el usuario debe estar en dialout).

SÓLO usa los comandos permitidos en esta unidad: GET_INFO (A5 50), GET_HEALTH (A5 52),
GET_SAMPLERATE (A5 59), SCAN (A5 20), STOP (A5 25) y RESET (A5 40). NUNCA EXPRESS_SCAN ni
GET_LIDAR_CONF: dejan mudo al A1 fw 1.29.

Líneas de módem (convención de Linux, TIOCM_*): "DTR=1" significa DTR *activo* (pin en bajo).
En la placa adaptadora del A1, DTR activo = MOTOCTL en bajo = MOTOR PARADO; DTR=0 = motor girando.
El kernel activa DTR y RTS al abrir el puerto (el motor se para) y, si HUPCL está puesto, los
suelta al cerrar (el motor vuelve a girar). Al encender (puerto nunca abierto) el motor gira.
Sin HUPCL, el estado de DTR tras cerrar el puerto depende del driver cp210x (que deshabilita la UART al cerrar):
NO está medido en los registros del 16 nov si el motor queda parado o girando con el puerto cerrado.
"""
import fcntl
import json
import os
import select
import struct
import termios
import time

BITS = [('DTR', termios.TIOCM_DTR), ('RTS', termios.TIOCM_RTS), ('CTS', termios.TIOCM_CTS),
        ('DSR', termios.TIOCM_DSR), ('CD', termios.TIOCM_CD), ('RI', termios.TIOCM_RI)]
CMD = {'INFO': b'\xa5\x50', 'HEALTH': b'\xa5\x52', 'SAMPLERATE': b'\xa5\x59', 'SCAN': b'\xa5\x20',
       'STOP': b'\xa5\x25', 'RESET': b'\xa5\x40'}
DESC_INFO = b'\xa5\x5a\x14\x00\x00\x00\x04'
DESC_HEALTH = b'\xa5\x5a\x03\x00\x00\x00\x06'
DESC_SCAN = b'\xa5\x5a\x05\x00\x00\x40\x81'
DESC_RATE = b'\xa5\x5a\x04\x00\x00\x00\x15'
# Tras DTR=1 la cabeza se detiene en < 1 s (exp_frenado), pero el A1 queda sordo ~3-5 s después de un cambio de giro
# (13/13 STOP perdidos a +3.1 s en el benchmark del 16 nov; a +6 s responde). Por eso se esperan 6 s.
T_ASENTAR = 6.0     # s de espera tras DTR=1 antes de hablarle al LIDAR
T_PARADA = 6.0      # s de espera tras DTR=1 antes del STOP comprobado


def analizar_nodos(d):
    """Cuenta nodos de 5 bytes bien formados (S != !S, bit C = 1), resincronizando byte a byte."""
    i = nodos = mal = vueltas = validos = 0
    while i + 5 <= len(d):
        q, a1 = d[i], d[i + 1]
        if ((q & 1) != ((q >> 1) & 1)) and (a1 & 1):
            nodos += 1
            vueltas += q & 1
            validos += 1 if (d[i + 3] | (d[i + 4] << 8)) else 0
            i += 5
        else:
            mal += 1
            i += 1
    return {'nodos': nodos, 'mal': mal, 'vueltas': vueltas, 'validos': validos}


class Registro:
    """Escribe una línea JSON por evento (y la guarda en memoria)."""

    def __init__(self, ruta=None, eco=False):
        self.ruta, self.eco, self.eventos = ruta, eco, []
        if ruta:
            os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)

    def __call__(self, ev, **kw):
        d = {'t': time.strftime('%Y-%m-%dT%H:%M:%S') + ('%.3f' % (time.time() % 1))[1:],
             'mono': round(time.monotonic(), 4), 'ev': ev}
        d.update(kw)
        self.eventos.append(d)
        s = json.dumps(d, ensure_ascii=False)
        if self.ruta:
            with open(self.ruta, 'a') as f:
                f.write(s + '\n')
        if self.eco:
            print(s, flush=True)
        return d


class Puerto:
    def __init__(self, dev, reg, hupcl=False, baud=termios.B115200):
        self.reg, self.dev = reg, dev
        t0 = time.monotonic()
        self.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self.fd, termios.TIOCEXCL)
        except OSError:
            pass
        a = termios.tcgetattr(self.fd)
        a[0] = 0
        a[1] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL | (termios.HUPCL if hupcl else 0)
        a[3] = 0
        a[4] = a[5] = baud
        a[6][termios.VMIN] = 0
        a[6][termios.VTIME] = 0
        termios.tcsetattr(self.fd, termios.TCSANOW, a)
        reg('abrir', dev=dev, real=os.path.realpath(dev), hupcl=hupcl,
            ms=round((time.monotonic() - t0) * 1e3, 1), lineas=self.lineas())

    def lineas(self):
        v = struct.unpack('I', fcntl.ioctl(self.fd, termios.TIOCMGET, b'\0\0\0\0'))[0]
        return {n: int(bool(v & b)) for n, b in BITS}

    def linea(self, nombre, activo):
        """nombre: 'DTR' o 'RTS'. activo=True -> TIOCM bit puesto (pin en bajo)."""
        bit = struct.pack('I', dict(BITS)[nombre])
        fcntl.ioctl(self.fd, termios.TIOCMBIS if activo else termios.TIOCMBIC, bit)
        self.reg('linea', linea=nombre, activo=int(bool(activo)), lineas=self.lineas())

    def motor(self, girar):
        self.linea('DTR', not girar)

    def leer(self, seg, maxb=None, hasta=None):
        """Lee durante `seg` segundos (o hasta `maxb` bytes, o hasta que `hasta(buf)` sea cierto)."""
        fin, buf = time.monotonic() + seg, b''
        while True:
            falta = fin - time.monotonic()
            if falta <= 0:
                break
            r, _, _ = select.select([self.fd], [], [], min(falta, 0.05))
            if r:
                try:
                    buf += os.read(self.fd, 4096)
                except BlockingIOError:
                    pass
                if (maxb and len(buf) >= maxb) or (hasta and hasta(buf)):
                    break
        return buf

    def vaciar(self):
        termios.tcflush(self.fd, termios.TCIFLUSH)

    def escuchar(self, seg, nota=''):
        b = self.leer(seg)
        self.reg('escuchar', seg=seg, n=len(b), hex=b[:64].hex(), nota=nota, lineas=self.lineas())
        return b

    def cmd(self, nombre, espera=1.0, maxb=None):
        self.vaciar()
        t0 = time.monotonic()
        os.write(self.fd, CMD[nombre])
        termios.tcdrain(self.fd)
        b = self.leer(espera, maxb=maxb)
        self.reg('cmd', cmd=nombre, tx=CMD[nombre].hex(), n=len(b), hex=b[:64].hex(),
                 ms=round((time.monotonic() - t0) * 1e3, 1), lineas=self.lineas())
        return b

    # ---- comprobaciones de alto nivel -------------------------------------------------
    def info(self, espera=1.0):
        b = self.cmd('INFO', espera, maxb=27)
        ok = len(b) >= 27 and b[:7] == DESC_INFO
        d = {'ok': ok}
        if ok:
            d.update(modelo=b[7], fw='%d.%02d' % (b[9], b[8]), hw=b[10], serie=b[11:27].hex().upper())
        self.reg('info', **d)
        return d

    def salud(self, espera=1.0):
        b = self.cmd('HEALTH', espera, maxb=10)
        ok = len(b) >= 10 and b[:7] == DESC_HEALTH
        d = {'ok': ok}
        if ok:
            d.update(estado=b[7], error=b[8] | (b[9] << 8))
            d['ok'] = b[7] == 0
        self.reg('salud', **d)
        return d

    def reset(self, espera=2.5):
        b = self.cmd('RESET', espera)
        txt = b.decode('ascii', 'replace')
        d = {'ok': 'RP LIDAR' in txt, 'n': len(b), 'texto': txt[:120]}
        self.reg('reset', **d)
        return d

    def muestreo(self, espera=1.0):
        b = self.cmd('SAMPLERATE', espera, maxb=11)
        ok = len(b) >= 11 and b[:7] == DESC_RATE
        d = {'ok': ok}
        if ok:
            d.update(std_us=b[7] | (b[8] << 8), express_us=b[9] | (b[10] << 8))
        self.reg('muestreo', **d)
        return d

    def parar_barrido(self):
        """STOP y vaciado. Sin respuesta por protocolo."""
        os.write(self.fd, CMD['STOP'])
        termios.tcdrain(self.fd)
        time.sleep(0.1)
        self.vaciar()
        self.reg('stop', lineas=self.lineas())

    def barrido(self, seg=3.0, arrancar_motor=False, parar=True):
        """SCAN estándar durante `seg` s.
        arrancar_motor=True: el SCAN se envía con el motor PARADO, se exige el descriptor (7 bytes) y sólo
        entonces se suelta DTR (motor en marcha). Es la secuencia robusta: ningún comando viaja con el motor girando.
        ok = descriptor correcto, >=200 nodos bien formados, >=2 vueltas y <5 % de bytes desalineados."""
        self.vaciar()
        os.write(self.fd, CMD['SCAN'])
        termios.tcdrain(self.fd)
        if arrancar_motor:
            b = self.leer(0.5, maxb=7)
            if b[:7] == DESC_SCAN:
                self.motor(True)
            b += self.leer(seg)
        else:
            b = self.leer(seg)
        d = {'ok': False, 'n': len(b), 'desc': b[:7].hex()}
        if b[:7] == DESC_SCAN:
            d.update(analizar_nodos(b[7:]))
            d['hz'] = round(d['vueltas'] / seg, 2)
            d['ok'] = d['nodos'] >= 200 and d['vueltas'] >= 2 and d['mal'] * 20 <= d['nodos']
        if parar:
            self.parar_barrido()
        self.reg('barrido', seg=seg, arrancar_motor=arrancar_motor, **d)
        return d

    # ---- secuencias robustas (canal anfitrión->LIDAR poco fiable con motor o láser activos) -------------
    def _dormir(self, seg, cancelar):
        """time.sleep interrumpible: devuelve True si cancelar() se volvió cierto (p. ej. llegó SIGTERM)."""
        fin = time.monotonic() + seg
        while True:
            if cancelar is not None and cancelar():
                return True
            falta = fin - time.monotonic()
            if falta <= 0:
                return False
            time.sleep(min(falta, 0.1))

    def arranque_robusto(self, presupuesto=90.0, flujo_seg=2.5, asentar=T_ASENTAR, cancelar=None, stop_inicial=False):
        """Deja el LIDAR barriendo con el motor en marcha, tolerando comandos perdidos o corrompidos.

        Mediciones del 16 nov 2026 (robot 3): con el motor parado y el LIDAR en reposo los comandos llegan ~100 %;
        con el motor girando (o el LIDAR ya barriendo) se pierde/corrompe ~45 % y hay episodios de sordera de 5 s;
        el sentido LIDAR->anfitrión es limpio siempre. Por eso:
          1. motor parado y espera a que la cabeza se detenga;
          2. un HEALTH de sondeo (si contesta, también INFO); si no contesta NO se insiste;
          3. SCAN y se exige su descriptor (a55a0500004081);
          4. sólo entonces motor en marcha, y se exige flujo de nodos bien formados;
          5. si no hubo descriptor, se prueba igualmente el flujo (el A1 puede estar ya barriendo);
          6. si falla: motor parado, espera (cubre la sordera de 5 s) y otra ronda.
        En las rondas 2 y siguientes (y en la 1 si stop_inicial=True, p. ej. tras un corte de flujo) se envía un STOP
        con el motor parado antes del HEALTH, por si el A1 quedó en modo barrido. La ronda 1 por omisión NO lo envía:
        es exactamente la secuencia medida 20/20 el 16 nov.
        cancelar: función sin argumentos; si devuelve True (SIGTERM/SIGINT) se aborta, se para el motor y se devuelve
        r['cancelado']=True. Sin esto, un docker stop durante el arranque esperaba hasta 90 s y acababa en SIGKILL con el
        motor posiblemente girando.
        Devuelve dict(ok, rondas, seg, info, salud, barrido, ...). Con ok el motor queda girando y el flujo activo."""
        cancelar = cancelar or (lambda: False)
        t0 = time.monotonic()
        r = {'ok': False, 'rondas': 0, 'descriptores': 0, 'sin_descriptor': 0, 'info': None, 'salud': None,
             'cancelado': False}
        while time.monotonic() - t0 < presupuesto:
            if cancelar is not None and cancelar():
                r['cancelado'] = True
                break
            r['rondas'] += 1
            self.motor(False)
            if self._dormir(asentar, cancelar):
                r['cancelado'] = True
                break
            if r['rondas'] > 1 or stop_inicial:
                self.parar_barrido()
            self.vaciar()
            s = self.salud(0.3)
            if s.get('estado') == 2:
                r['salud'] = s
                r['error'] = 'salud_error'
                break
            if s['ok'] or 'estado' in s:
                r['salud'] = s
                for _ in range(2):
                    i = self.info(0.5)
                    if i['ok']:
                        r['info'] = i
                        break
            self.vaciar()
            os.write(self.fd, CMD['SCAN'])
            termios.tcdrain(self.fd)
            b = self.leer(0.4, maxb=7)
            desc = b[:7] == DESC_SCAN
            r['descriptores' if desc else 'sin_descriptor'] += 1
            self.reg('scan_enviado', ronda=r['rondas'], descriptor=desc, hex=b[:16].hex(), lineas=self.lineas())
            if cancelar():
                r['cancelado'] = True
                break
            self.motor(True)
            d = b[7:] if desc else b''
            d += self.leer(flujo_seg)
            if not desc and DESC_SCAN in d:
                d = d[d.index(DESC_SCAN) + 7:]
            a = analizar_nodos(d)
            a['hz'] = round(a['vueltas'] / flujo_seg, 2)
            ok = a['nodos'] >= 200 and a['vueltas'] >= 2 and a['mal'] * 20 <= a['nodos']
            self.reg('flujo', ronda=r['rondas'], ok=ok, n=len(d), **a)
            r['barrido'] = a
            if ok:
                r['ok'] = True
                break
        r['seg'] = round(time.monotonic() - t0, 2)
        if not r['ok']:
            self.motor(False)
        self.reg('arranque_robusto', **r)
        return r

    def parada_robusta(self, presupuesto=30.0, asentar=T_PARADA):
        """Motor parado y LIDAR en reposo comprobado: STOP repetido hasta 4 HEALTH seguidos correctos y sin bytes
        espontáneos. Devuelve dict(ok, stops, seg)."""
        t0 = time.monotonic()
        self.motor(False)
        time.sleep(asentar)
        r = {'ok': False, 'stops': 0}
        while time.monotonic() - t0 < presupuesto:
            os.write(self.fd, CMD['STOP'])
            termios.tcdrain(self.fd)
            r['stops'] += 1
            time.sleep(0.15)
            self.vaciar()
            if self.leer(0.3):
                continue                      # sigue emitiendo: el STOP no se oyó
            seguidas = 0
            for _ in range(4):
                os.write(self.fd, CMD['HEALTH'])
                b = self.leer(0.3, maxb=10)
                if b[:7] != DESC_HEALTH or len(b) != 10:
                    break
                seguidas += 1
                time.sleep(0.1)
            if seguidas == 4:
                r['ok'] = True
                break
            time.sleep(0.5)
        r['seg'] = round(time.monotonic() - t0, 2)
        self.reg('parada_robusta', lineas=self.lineas(), **r)
        return r

    def cerrar(self):
        l = self.lineas()
        os.close(self.fd)
        self.reg('cerrar', lineas_antes=l)


def slam_corriendo():
    """True si el contenedor slam está usando el LIDAR (no hay que abrir el puerto)."""
    import subprocess
    try:
        o = subprocess.run(['docker', 'ps', '-q', '--filter', 'name=^slam$'], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=10).stdout.strip()
        return bool(o)
    except Exception:
        return False
