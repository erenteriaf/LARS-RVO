"""V14: enlaces del controlador con el exterior (sin ROS en este proceso): relevo Humble por TCP local, OptiTrack por UDP local
(ot_difusor.py) y registro JSONL. Lo usan controlador_v14.py y prueba_frenado.py.

- ClienteRelevo: el MISMO protocolo que v12d (protocolo.py, copia con VERSION 'v14-despliegue-1' y VMAX_MAX 0.30). Saludo con robot,
  versión, límites iguales y reloj monotónico común; telemetría odom / scan / tf / tfs; mandos `cmd` con `t_env` (creación) y `obs`
  (recepción EN EL RELEVO del dato más viejo que entró al cálculo), `armar` y `stop`. Fallos de protocolo o desconexión -> `fallo`.
- Tiempos: cada mensaje trae `sec` (sello del robot), `rel` (monotónico del relevo al recibirlo) y `ros` (reloj ROS del relevo en el
  mismo instante; el contenedor usa el reloj del anfitrión). Adquisición en el monotónico de la laptop: t_adq = rel − (ros − (sec −
  desfase)), con desfase = reloj del robot − reloj de la laptop (--desfase-reloj; en la red de la Orin no hay NTP: medirlo cada día).
- ReceptorOT: datagramas JSON de ot_difusor.py (un cuadro de Motive con el monotónico de la laptop al recibirlo); se queda con el cuerpo
  pedido (id numérico o nombre).
"""
import collections
import hashlib
import json
import math
import socket
import threading
import time

from despliegue_v14 import marcos as M
from despliegue_v14 import protocolo as P

LAT_NEG_TOL = 0.05


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''):
            h.update(b)
    return h.hexdigest()


class Registro:
    def __init__(self, path):
        self.f = open(path, 'a') if path else None
        self.lock = threading.Lock()

    def write(self, kind, **kw):
        if self.f is None:
            return
        kw['k'] = kind
        line = json.dumps(kw, default=lambda o: o.tolist() if hasattr(o, 'tolist') else (float(o) if hasattr(o, '__float__') else str(o)))
        with self.lock:
            self.f.write(line + '\n')
            self.f.flush()

    def close(self):
        if self.f is not None:
            with self.lock:
                self.f.close()
                self.f = None


class ClienteRelevo:
    """conexión con el relevo de UN robot. Los callbacks (on_odom, on_scan, on_tfs, on_fallo) corren en el hilo lector."""

    def __init__(self, robot, puerto, vmax, wmax, desfase_reloj, log=None, out=print):
        self.robot, self.puerto, self.vmax, self.wmax = robot, int(puerto), float(vmax), float(wmax)
        self.desfase = float(desfase_reloj)
        self.log, self.out = log, out
        self.sock = None
        self.conectado = False
        self.hola = None
        self.ses = None
        self.armado_ev = threading.Event()
        self.alto_ev = threading.Event()
        self.alto_info = None
        self.relevo = dict(estado=None, motivo=None, pub=None, n_pub=0, diag=None)
        self.fallo = None
        self.send_lock = threading.Lock()
        self.on_odom = self.on_scan = self.on_tfs = self.on_fallo = None
        self.n_msg = collections.Counter()

    # -- transporte
    def conectar(self, timeout=5.0):
        self.sock = socket.create_connection(('127.0.0.1', self.puerto), timeout=timeout)
        self.sock.settimeout(0.2)
        self.conectado = True
        threading.Thread(target=self._lector, daemon=True, name='lector_relevo').start()

    def _falla(self, motivo):
        if self.fallo is None:
            self.fallo = str(motivo)[:300]
            if self.on_fallo:
                self.on_fallo(self.fallo)

    def _lector(self):
        lb = P.LineBuffer(P.MAX_LINE_TEL)
        why = 'el relevo cerró la conexión'
        try:
            while True:
                try:
                    chunk = self.sock.recv(1 << 16)
                except socket.timeout:
                    continue
                except OSError:
                    why = 'error de lectura'
                    break
                if not chunk:
                    break
                try:
                    lines = lb.feed(chunk)
                except P.ProtocolError as ex:
                    why = 'protocolo: %s' % ex
                    break
                for line in lines:
                    t_rx = time.monotonic()
                    try:
                        self._msg(P.decode(line), t_rx)
                    except Exception as ex:                        # noqa: BLE001 — un error al procesar es un fallo
                        self._falla('error al procesar un mensaje del relevo: %r' % (ex,))
        except Exception as ex:                                    # noqa: BLE001
            why = 'excepción en el lector: %r' % (ex,)
        finally:
            self.conectado = False
            self._falla('relevo desconectado (%s)' % why)

    def enviar(self, obj):
        if self.sock is None or not self.conectado:
            return False
        try:
            line = P.encode(obj)
        except ValueError:
            return False
        with self.send_lock:
            try:
                self.sock.sendall(line)
                return True
            except OSError:
                return False

    # -- mensajes
    def reloj(self, m):
        """(t_adq en el monotónico de la laptop, latencia, sello del robot)."""
        sec, rel, ros = P.num(m, 'sec'), P.num(m, 'rel'), P.num(m, 'ros')
        if sec <= 0.0:
            raise ValueError('sello nulo')
        lat = ros - (sec - self.desfase)
        return rel - lat, lat, sec

    def _msg(self, m, t_rx):
        t = m['t']
        self.n_msg[t] += 1
        if t in ('odom', 'scan', 'tfs', 'tf'):
            if self.hola is None:
                return
            cb = {'odom': self.on_odom, 'scan': self.on_scan, 'tfs': self.on_tfs, 'tf': None}[t]
            if cb is not None:
                cb(m, t_rx)
        elif t == 'hola':
            self._hola(m, t_rx)
        elif t == 'rechazo':
            self._falla('el relevo rechazó la sesión: %s' % m.get('motivo'))
        elif t == 'armado':
            if self.ses is not None and m.get('ses') == self.ses:
                self.armado_ev.set()
        elif t == 'estado':
            self.relevo['estado'], self.relevo['motivo'] = m.get('estado'), m.get('motivo')
            if m.get('estado') in ('ALTO', 'FALLO', 'CERRANDO'):
                self._falla('relevo en %s: %s' % (m.get('estado'), m.get('motivo')))
        elif t == 'alto_ok':
            self.alto_info = dict(m, t_rx=t_rx)
            self.alto_ev.set()
        elif t == 'pub':
            self.relevo['pub'] = m
            self.relevo['n_pub'] += 1
        elif t == 'diag':
            self.relevo['diag'] = m
            if self.log:
                self.log.write('diag_relevo', t=round(t_rx, 4), **{k: v for k, v in m.items() if k != 't'})
        elif t == 'cerrado':
            self._falla('relevo cerrado: %s' % m.get('motivo'))
        else:
            self._falla('tipo desconocido del relevo: %s' % t[:20])

    def _hola(self, m, t_rx):
        errs = []
        try:
            vmax, wmax, mono = P.num(m, 'vmax'), P.num(m, 'wmax'), P.num(m, 'mono')
        except P.ProtocolError as ex:
            self._falla('saludo inválido: %s' % ex)
            return
        if m.get('robot') != self.robot:
            errs.append('el relevo es de %r, no de %r' % (m.get('robot'), self.robot))
        if m.get('version') != P.VERSION:
            errs.append('versión del relevo %r ≠ %r (¿relevo de v12d?)' % (m.get('version'), P.VERSION))
        if abs(vmax - self.vmax) > 1e-9 or abs(wmax - self.wmax) > 1e-9:
            errs.append('límites del relevo (%.3f, %.3f) ≠ controlador (%.3f, %.3f)' % (vmax, wmax, self.vmax, self.wmax))
        if not (-0.005 <= t_rx - mono <= 0.5):
            errs.append('reloj monotónico no común con el relevo (%.3f s)' % (t_rx - mono))
        if not isinstance(m.get('ses'), str) or not m.get('ses'):
            errs.append('sesión vacía')
        if errs:
            self._falla('saludo: ' + '; '.join(errs))
            return
        self.ses, self.hola = m['ses'], m
        self.out('relevo %s %s, sesión %s, tópicos %s, dominio %r' % (m.get('robot'), m.get('version'), self.ses, m.get('topicos'),
                                                                     m.get('dominio')))
        if self.log:
            self.log.write('evento', t=round(t_rx, 4), que='hola', **{k: v for k, v in m.items() if k != 't'})

    # -- órdenes
    def armar(self, timeout=0.5):
        self.armado_ev.clear()
        if not self.enviar({'t': 'armar', 'ses': self.ses, 'mono': time.monotonic(), 'vmax': self.vmax, 'wmax': self.wmax,
                            'version': P.VERSION}):
            return False
        return self.armado_ev.wait(timeout)

    def mando(self, seq, t_env, obs, v, w):
        return self.enviar({'t': 'cmd', 'ses': self.ses, 'seq': int(seq), 't_env': float(t_env), 'obs': float(obs), 'v': float(v),
                            'w': float(w)})

    def parar(self, motivo, esperar=1.0):
        """stop y espera de su ACK (cero publicado DESPUÉS del stop). Devuelve el ACK o None."""
        if self.ses is None:
            return None
        t_s = time.monotonic()
        self.alto_ev.clear()
        if not self.enviar({'t': 'stop', 'ses': self.ses, 'motivo': str(motivo)[:120]}):
            return None
        t_end = time.monotonic() + esperar
        while time.monotonic() < t_end:
            if self.alto_ev.wait(0.05):
                info = self.alto_info or {}
                tp = info.get('t_pub')
                if isinstance(tp, (int, float)) and tp >= t_s - 1e-3:
                    return info
                self.alto_ev.clear()
        return None

    def cerrar(self):
        try:
            if self.sock is not None:
                self.sock.close()
        except OSError:
            pass


def decodificar_scan(m, frame_esperado=None):
    """dict del barrido validado (rangos None -> inf) o ValueError."""
    frame = M.strip(m.get('frame'))
    if not frame:
        raise ValueError('barrido sin frame')
    a0, da = P.num(m, 'a0'), P.num(m, 'da')
    rmin, rmax = P.num(m, 'rmin', lo=0.0), P.num(m, 'rmax')
    rr = m.get('ranges')
    if not isinstance(rr, list) or not (16 <= len(rr) <= 8192):
        raise ValueError('ranges inválido')
    if da == 0.0 or abs(len(rr) * da) > 2 * math.pi + abs(da) + 1e-6 or rmax <= rmin:
        raise ValueError('geometría de barrido no admitida (n=%d, da=%g)' % (len(rr), da))
    ranges = []
    for x in rr:
        if x is None:
            ranges.append(math.inf)
        elif isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
            raise ValueError('rango inválido')
        else:
            ranges.append(float(x) if rmin <= x <= rmax else math.inf)
    st = P.num(m, 'st')
    ti = P.num(m, 'ti', lo=0.0)
    if not (0.0 < st <= 0.5):
        raise ValueError('scan_time %.4f fuera de (0, 0.5]' % st)
    if ti * len(rr) > 0.5:
        raise ValueError('time_increment %.6f incoherente' % ti)
    if frame_esperado is not None and frame != frame_esperado:
        raise ValueError('el frame del barrido cambió: %s -> %s' % (frame_esperado, frame))
    return dict(frame=frame, a0=a0, da=da, rmin=rmin, rmax=rmax, ranges=ranges, st=st, ti=ti)


OT_QNORM_TOL = 0.05                     # |‖q‖ − 1| admitido
OT_TILT_MAX = math.radians(10.0)        # inclinación máxima del cuerpo (Motive en Y-up daría ~90°)


def q_mul(a, b):
    """producto de cuaterniones (x, y, z, w): a ⊗ b."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def leer_qref(txt):
    """'qx,qy,qz,qw' -> tupla normalizada, o None si txt es None/vacío. ValueError si no es finito o no está normalizado (±0.05)."""
    if txt is None or str(txt).strip() == '':
        return None
    v = [float(x) for x in str(txt).split(',')]
    if len(v) != 4 or not all(math.isfinite(x) for x in v):
        raise ValueError('--ot-qref necesita 4 números finitos qx,qy,qz,qw')
    n = math.sqrt(sum(x * x for x in v))
    if abs(n - 1.0) > OT_QNORM_TOL:
        raise ValueError('--ot-qref no está normalizado (‖q‖=%.3f)' % n)
    return tuple(x / n for x in v)


def rumbo_ot(pos, quat, q_ref=None):
    """(rumbo del cuerpo, motivo): rumbo en el plano XY (Motive Z-up) o (None, motivo) si la posición o el cuaternión no son finitos,
    el cuaternión no está normalizado (tolerancia OT_QNORM_TOL) o el eje z del cuerpo está inclinado > OT_TILT_MAX (F1, revisión
    2026-11-15). Misma fórmula de rumbo que natnet_cliente.rumbo_plano y diag_v13/load.yaw_q."""
    try:
        vals = [float(v) for v in list(pos)[:3]] + [float(v) for v in quat]
    except (TypeError, ValueError):
        return None, 'no numérico'
    if len(vals) != 7 or not all(math.isfinite(v) for v in vals):
        return None, 'no finito'
    qx, qy, qz, qw = vals[3:]
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if abs(n - 1.0) > OT_QNORM_TOL:
        return None, 'cuaternión no normalizado (‖q‖=%.3f)' % n
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    if q_ref is not None:
        # [2026-11-17] cuerpo rígido de Motive con un giro FIJO respecto del robot (marco del cuerpo inclinado o volteado aunque el
        # robot esté plano): q_ref = orientación del cuerpo capturada con el robot quieto, plano y mirando a +X (ot_qref.py).
        # Rotación del robot = q ⊗ q_ref⁻¹. La comprobación de inclinación (protección contra Y-up) se hace DESPUÉS de la corrección.
        qx, qy, qz, qw = q_mul((qx, qy, qz, qw), (-q_ref[0], -q_ref[1], -q_ref[2], q_ref[3]))
    cz = 1.0 - 2.0 * (qx * qx + qy * qy)            # componente z del eje z del cuerpo
    if math.acos(max(-1.0, min(1.0, cz))) > OT_TILT_MAX:
        return None, 'cuerpo inclinado %.0f° (¿Motive en Y-up?)' % math.degrees(math.acos(max(-1.0, min(1.0, cz))))
    return math.atan2(2 * (qx * qy + qw * qz), 1 - 2 * (qy * qy + qz * qz)), 'ok'


class ReceptorOT:
    """último cuadro del cuerpo pedido desde ot_difusor.py (UDP en 127.0.0.1:puerto)."""

    def __init__(self, puerto, cuerpo, log=None, q_ref=None):
        self.cuerpo = str(cuerpo)
        self.q_ref = q_ref
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.bind(('127.0.0.1', int(puerto)))
        self.s.settimeout(0.2)
        self.ult = None                  # (t_mono, x, y, rumbo_cuerpo, valido, error, n_cuadro)
        self.n = self.n_invalidos = 0
        self.motivo_invalido = collections.Counter()
        self.cuerpos_vistos = set()
        self.lock = threading.Lock()
        self._vivo = True
        self.log = log
        threading.Thread(target=self._bucle, daemon=True, name='receptor_ot').start()

    def _bucle(self):
        while self._vivo:
            try:
                d, _ = self.s.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                m = json.loads(d.decode())
                cuerpos = m['cuerpos']
                for nombre, c in cuerpos.items():
                    self.cuerpos_vistos.add('%s(id %s)' % (nombre, c.get('id')))
                    if nombre == self.cuerpo or str(c.get('id')) == self.cuerpo:
                        rumbo, mot = rumbo_ot(c['pos'], c['quat'], self.q_ref)
                        val = bool(c.get('valido', True)) and rumbo is not None
                        with self.lock:
                            self.n += 1
                            if not val:
                                self.n_invalidos += 1
                                self.motivo_invalido[mot if rumbo is None else 'valido=False en Motive'] += 1
                            else:
                                self.ult = (float(m['mono']), float(c['pos'][0]), float(c['pos'][1]), rumbo, val,
                                            float(c.get('error', 0.0)), int(m.get('n', -1)))
            except (ValueError, KeyError, TypeError):
                continue

    def ultimo(self):
        with self.lock:
            return self.ult

    def parar(self):
        self._vivo = False
        try:
            self.s.close()
        except OSError:
            pass
