"""[V14] COPIA de despliegue_v12d/nucleo_relevo.py (2026-11-14): cambia el paquete importado (despliegue_v14) y, desde el
2026-11-15 (revisión, menor del punto 6), `armar` debe declarar `version` == protocolo.VERSION (si no: FALLO enclavado).
Núcleo del relevo v12d, SIN ROS (findings §AAAAAA-28; auditoría 0126 B1, B6, B7). Lo usan relevo_control_humble.py (ROS 2 Humble)
y relevo_falso.py (ensayo en seco), así el ensayo en seco ejercita el mismo transporte, validación y ALTO. Python 3.10, sólo
biblioteca estándar.

Contrato de seguridad:
  - publish_fn(v, w) se llama SÓLO desde emit() (timer del ejecutor: un único dueño de la publicación) o desde
    publish_final_zeros(), y SIEMPRE con self.lock tomado: la selección del mando y su publicación son atómicas respecto a
    stop/desconexión/fallo (no hay «tick capturado» que se emita después de un ALTO).
  - Estados: LIBRE (sin cliente) -> DESARMADO (saludo enviado) -> ARMADO (armar válido) -> ALTO | FALLO (enclavados en la sesión).
    Sólo ARMADO con un mando vigente publica no-cero. Volver a mover exige una sesión NUEVA (otra conexión) y otro 'armar'.
  - Vigencia del mando: now − t_env <= STALE, con t_env = monotónico del controlador al CREAR el mando (reloj común verificado
    al armar). Parsear un mando viejo no lo rejuvenece. Además cada mando trae 'obs' (recepción EN EL RELEVO del dato más viejo
    que entró al plan): si now − obs > OBS_MAX se descarta al aceptarlo Y deja de publicarse al vencer (v3, auditoría 0128 I6).
  - Un propietario por sesión: un segundo cliente se rechaza; cada mensaje y desconexión comprueban su generación.
  - Validación ANTES de saturar; mando inválido -> FALLO enclavado y cero.
  - ACK de ALTO (al controlador o al puerto de ALTO) sólo DESPUÉS de publicar un cero con el estado ya enclavado.
  - Telemetría en colas acotadas (barridos: sólo el último) enviada por un hilo propio con plazo; cliente que no lee -> FALLO.
"""
import collections
import os
import socket
import threading
import time

try:
    from despliegue_v14 import protocolo as P
except ImportError:                                     # pragma: no cover (ejecución directa desde el directorio)
    import protocolo as P

STALE = 0.25          # s: vigencia de un mando desde su creación en el controlador
RX_MAX_AGE = 0.20     # s: un mando que llega con más edad se descarta (no renueva nada)
OBS_MAX = 0.60        # s: cada mando declara 'obs' = recepción EN EL RELEVO del dato más viejo que entró al plan; se exige
                      #    now − obs <= OBS_MAX al aceptar el mando y al publicarlo
PERIOD = 0.05         # s: periodo del timer de publicación
CLOCK_TOL = 0.05      # s: tolerancia del reloj monotónico común al armar
SEND_TIMEOUT = 0.25   # s: plazo de envío de telemetría; vencido -> FALLO y cierre
BURST_N, BURST_T = 100, 0.5     # más de BURST_N líneas en BURST_T s -> FALLO
Q_GEN = 512           # líneas pendientes de telemetría general (odom, tf, acks, eco)
DIAG_T = 1.0          # s entre mensajes de diagnóstico
V_NEG_TOL = 1e-6      # v < −V_NEG_TOL es inválida (sin reversa en esta prueba)

LATCHED = ('ALTO', 'FALLO', 'CERRANDO')


class _Owner:
    def __init__(self, gen, conn, ses):
        self.gen, self.conn, self.ses = gen, conn, ses
        self.q = collections.deque()
        self.scan = None
        self.cv = threading.Condition()
        self.alive = True
        self.drops_q = 0
        self.drops_scan = 0
        self.rx_times = collections.deque(maxlen=BURST_N)


class Nucleo:
    def __init__(self, robot, port, vmax, wmax, publish_fn, info=None, now=time.monotonic, log=None, host='127.0.0.1',
                 alto_port=None):
        P.check_limits(vmax, wmax)
        self.robot, self.port, self.vmax, self.wmax = str(robot), int(port), float(vmax), float(wmax)
        self.alto_port = int(alto_port) if alto_port is not None else self.port + P.ALTO_OFFSET
        self.host = host
        self.publish_fn = publish_fn
        self.info = dict(info or {})
        self.now = now
        self.log = log or (lambda s: print('[relevo %s] %s' % (robot, s), flush=True))
        self.lock = threading.Lock()
        self.gen = 0
        self.owner = None
        self.estado, self.motivo = 'LIBRE', 'sin cliente'
        self.cmd = None                                  # (v, w, t_env, seq) validado y saturado
        self.last_seq = -1
        self.alto_waiters = []                           # eventos de clientes de ALTO esperando un cero publicado
        self.ack_owner = False                           # el propietario pidió stop: mandar alto_ok tras un cero
        self.static_lines = {}
        self.cont = collections.Counter()
        self.last_pub = None                             # (v, w, t)
        self.n_pub = self.n_pub_nz = 0
        self.gap_max = 0.0
        self.t_diag = 0.0
        self.closing = False
        self.srv = self.srv_alto = None

    # ------------------------------------------------------------------ arranque / cierre
    def start(self):
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((self.host, self.port))
        self.srv.listen(4)
        self.srv_alto = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv_alto.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv_alto.bind((self.host, self.alto_port))
        self.srv_alto.listen(8)
        threading.Thread(target=self._accept_loop, daemon=True, name='aceptar').start()
        threading.Thread(target=self._alto_accept_loop, daemon=True, name='alto').start()
        self.log('escuchando control %d y ALTO %d; vmax=%.3f wmax=%.3f' % (self.port, self.alto_port, self.vmax, self.wmax))

    def begin_shutdown(self, motivo):
        """a partir de aquí emit() sólo publica ceros; ningún mensaje puede volver a armar."""
        with self.lock:
            self.closing = True
            self._latch_locked('CERRANDO', 'cierre del relevo: %s' % motivo)

    def publish_final_zeros(self, n=5, dt=0.02):
        sent = 0
        for _ in range(n):
            with self.lock:
                if self._publish_locked(0.0, 0.0, self.now()):
                    sent += 1
            time.sleep(dt)
        return sent

    def close(self, wait=0.3):
        with self.lock:
            ow = self.owner
        if ow is not None:
            self._enqueue(ow, {'t': 'cerrado', 'motivo': self.motivo})
            t_end = time.monotonic() + wait
            while time.monotonic() < t_end:
                with ow.cv:
                    if not ow.q:
                        break
                time.sleep(0.01)
            self._kill(ow)
        for s in (self.srv, self.srv_alto):
            if s is None:
                continue
            try:
                s.shutdown(socket.SHUT_RDWR)             # despierta el accept() bloqueado y libera el puerto (Linux)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass

    # ------------------------------------------------------------------ publicación (único dueño)
    def emit(self):
        """timer del ejecutor: selecciona Y publica bajo el mismo candado. Devuelve (v, w) publicado (o None si falló)."""
        now = self.now()
        with self.lock:
            if self.last_pub is not None:
                self.gap_max = max(self.gap_max, now - self.last_pub[2])
            if (self.estado == 'ARMADO' and self.cmd is not None and now - self.cmd[2] <= STALE
                    and now - self.cmd[4] <= OBS_MAX):
                v, w = self.cmd[0], self.cmd[1]
            else:
                v, w = 0.0, 0.0
                if self.estado == 'ARMADO' and self.cmd is not None:
                    self.cont['vencido' if now - self.cmd[2] > STALE else 'obs_vencida'] += 1
            ok = self._publish_locked(v, w, now)
            t_done = self.now()                          # el ACK lleva el instante en que la publicación del cero TERMINÓ
            ow = self.owner
            if ok and v == 0.0 and w == 0.0:
                for ev in self.alto_waiters:
                    ev.t_pub = t_done
                    ev.estado = self.estado
                    ev.set()
                self.alto_waiters = []
                if self.ack_owner and ow is not None:
                    self._enqueue(ow, {'t': 'alto_ok', 'ses': ow.ses, 't_pub': t_done, 'estado': self.estado, 'motivo': self.motivo})
                    self.ack_owner = False
            if ow is not None and ok:
                self._enqueue(ow, {'t': 'pub', 'v': v, 'w': w, 'mono': now, 'seq': self.cmd[3] if (self.cmd and (v or w)) else None})
            if ow is not None and now - self.t_diag >= DIAG_T:
                self.t_diag = now
                self._enqueue(ow, self._diag_locked(ow))
        return (v, w) if ok else None

    def _publish_locked(self, v, w, now):
        try:
            self.publish_fn(float(v), float(w))
        except Exception as ex:                          # contexto ROS inválido, etc.: se cuenta y se informa
            self.cont['error_publicar'] += 1
            if self.cont['error_publicar'] <= 3:
                self.log('error al publicar: %r' % (ex,))
            return False
        self.last_pub = (v, w, now)
        self.n_pub += 1
        if v != 0.0 or w != 0.0:
            self.n_pub_nz += 1
        return True

    def _diag_locked(self, ow):
        return {'t': 'diag', 'estado': self.estado, 'motivo': self.motivo, 'cont': dict(self.cont), 'drops_q': ow.drops_q,
                'drops_scan': ow.drops_scan, 'n_pub': self.n_pub, 'n_pub_nz': self.n_pub_nz, 'gap_max': round(self.gap_max, 4)}

    # ------------------------------------------------------------------ estados
    def _latch_locked(self, estado, motivo, ack_owner=False):
        """ALTO/FALLO/CERRANDO enclavados: el primer motivo se conserva (CERRANDO prevalece); el mando se invalida (cero en el
        siguiente emit)."""
        if self.estado == 'CERRANDO':
            pass
        elif estado == 'CERRANDO' or self.estado not in LATCHED:
            if self.estado != estado or self.motivo != motivo:
                self.log('%s: %s' % (estado, motivo))
            self.estado, self.motivo = estado, motivo
        self.cmd = None
        self.cont['enclavado_' + estado] += 1
        if ack_owner:
            self.ack_owner = True
        if self.owner is not None:
            self._enqueue(self.owner, {'t': 'estado', 'estado': self.estado, 'motivo': self.motivo})

    def latch(self, estado, motivo):
        with self.lock:
            self._latch_locked(estado, motivo)

    def snapshot(self):
        with self.lock:
            return dict(estado=self.estado, motivo=self.motivo, cmd=self.cmd, gen=self.gen, n_pub=self.n_pub,
                        n_pub_nz=self.n_pub_nz, cont=dict(self.cont), owner=None if self.owner is None else self.owner.gen)

    # ------------------------------------------------------------------ telemetría (callbacks de ROS / simulador)
    def push(self, obj, kind='gen', keep_as=None):
        """no bloquea: serializa y deja la línea en la cola del propietario actual (barridos: sólo el último)."""
        try:
            line = P.encode(obj)
        except (TypeError, ValueError):
            with self.lock:
                self.cont['telemetria_invalida'] += 1
            return
        with self.lock:
            if keep_as is not None:
                self.static_lines[keep_as] = line
            ow = self.owner
        if ow is not None:
            self._enqueue_line(ow, line, kind)

    def _enqueue(self, ow, obj, kind='gen'):
        try:
            line = P.encode(obj)
        except (TypeError, ValueError):
            self.cont['telemetria_invalida'] += 1
            return
        self._enqueue_line(ow, line, kind)

    def _enqueue_line(self, ow, line, kind):
        with ow.cv:
            if not ow.alive:
                return
            if kind == 'scan':
                if ow.scan is not None:
                    ow.drops_scan += 1
                ow.scan = line
            else:
                if len(ow.q) >= Q_GEN:
                    ow.q.popleft()
                    ow.drops_q += 1
                ow.q.append(line)
            ow.cv.notify()

    # ------------------------------------------------------------------ sesiones TCP
    def _accept_loop(self):
        while not self.closing:
            try:
                c, _ = self.srv.accept()
            except OSError:
                if self.closing:
                    break
                time.sleep(0.05)
                continue
            with self.lock:
                busy = self.owner is not None or self.closing
                if not busy:
                    self.gen += 1
                    ow = _Owner(self.gen, c, '%s-%d-%s' % (self.robot, self.gen, os.urandom(4).hex()))
                    self.owner = ow
                    self.estado, self.motivo = 'DESARMADO', 'sesión nueva %d' % self.gen
                    self.cmd, self.last_seq, self.ack_owner = None, -1, False
                    statics = list(self.static_lines.values())
                else:
                    self.cont['rechazado'] += 1
            if busy:
                try:
                    c.settimeout(0.2)
                    c.sendall(P.encode({'t': 'rechazo', 'motivo': 'relevo ocupado por otra sesión' if not self.closing else 'cerrando'}))
                except OSError:
                    pass
                try:
                    c.close()
                except OSError:
                    pass
                continue
            try:
                c.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 16)
            except OSError:
                pass
            c.settimeout(SEND_TIMEOUT)
            hello = {'t': 'hola', 'robot': self.robot, 'version': P.VERSION, 'ses': ow.ses, 'gen': ow.gen, 'vmax': self.vmax,
                     'wmax': self.wmax, 'stale': STALE, 'periodo': PERIOD, 'mono': self.now()}
            hello.update(self.info)
            self._enqueue(ow, hello)
            for line in statics:
                self._enqueue_line(ow, line, 'gen')
            threading.Thread(target=self._reader, args=(ow,), daemon=True, name='lector%d' % ow.gen).start()
            threading.Thread(target=self._sender, args=(ow,), daemon=True, name='emisor%d' % ow.gen).start()
            self.log('sesión %d abierta (%s)' % (ow.gen, ow.ses))

    def _reader(self, ow):
        lb = P.LineBuffer(P.MAX_LINE_CTL)
        why = 'cliente cerró'
        while ow.alive:
            try:
                chunk = ow.conn.recv(4096)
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
                self._fault(ow, 'protocolo: %s' % ex)
                why = 'línea excesiva'
                break
            bad = False
            for line in lines:
                t = self.now()
                ow.rx_times.append(t)
                if len(ow.rx_times) == BURST_N and t - ow.rx_times[0] < BURST_T:
                    self._fault(ow, 'ráfaga: %d líneas en %.2f s' % (BURST_N, t - ow.rx_times[0]))
                    bad = True
                    break
                try:
                    m = P.decode(line)
                except P.ProtocolError as ex:
                    self._fault(ow, 'mensaje inválido: %s' % ex)
                    bad = True
                    break
                self._on_msg(ow, m)
            if bad:
                why = 'protocolo'
                break
        self._drop(ow, why)

    def _fault(self, ow, motivo):
        with self.lock:
            if self.owner is ow:
                self._latch_locked('FALLO', motivo)
            else:
                self.cont['generacion_ajena'] += 1

    def _on_msg(self, ow, m):
        typ = m['t']
        with self.lock:
            if self.owner is not ow:                     # lector de una generación anterior
                self.cont['generacion_ajena'] += 1
                return
            if typ == 'stop':
                self._latch_locked('ALTO', 'stop del controlador: %s' % str(m.get('motivo', ''))[:120], ack_owner=True)
                return
            if typ == 'armar':
                self._arm_locked(ow, m)
                return
            if typ == 'cmd':
                self._cmd_locked(ow, m)
                return
            self._latch_locked('FALLO', 'tipo de mensaje desconocido: %s' % typ[:20])

    def _arm_locked(self, ow, m):
        try:
            if m.get('ses') != ow.ses:
                raise P.ProtocolError('sesión ajena')
            mono = P.num(m, 'mono')
            vmax = P.num(m, 'vmax')
            wmax = P.num(m, 'wmax')
        except P.ProtocolError as ex:
            self._latch_locked('FALLO', 'armar inválido: %s' % ex)
            return
        if m.get('version') != P.VERSION:              # [V14] el cliente debe declarar la MISMA versión del protocolo
            self._latch_locked('FALLO', 'armar con versión %r ≠ %r' % (m.get('version'), P.VERSION))
            return
        if self.estado != 'DESARMADO' or self.closing:
            self._latch_locked('FALLO', 'armar en estado %s' % self.estado)
            return
        if abs(vmax - self.vmax) > 1e-9 or abs(wmax - self.wmax) > 1e-9:
            self._latch_locked('FALLO', 'límites distintos: controlador (%.3f, %.3f) relevo (%.3f, %.3f)' % (vmax, wmax, self.vmax, self.wmax))
            return
        age = self.now() - mono
        if not (-CLOCK_TOL <= age <= CLOCK_TOL + RX_MAX_AGE):
            self._latch_locked('FALLO', 'reloj monotónico no común (edad de armar %.3f s)' % age)
            return
        self.estado, self.motivo = 'ARMADO', 'armado'
        self.cmd, self.last_seq = None, -1
        self._enqueue(ow, {'t': 'armado', 'ses': ow.ses, 'mono': self.now()})
        self.log('sesión %d ARMADA' % ow.gen)

    def _cmd_locked(self, ow, m):
        if self.estado != 'ARMADO':
            self.cont['cmd_sin_armar'] += 1                # en DESARMADO/ALTO/FALLO no renueva nada
            return
        try:
            if m.get('ses') != ow.ses:
                raise P.ProtocolError('sesión ajena')
            seq = P.integer(m, 'seq')
            t_env = P.num(m, 't_env')
            obs = P.num(m, 'obs')
            v = P.num(m, 'v')
            w = P.num(m, 'w')
        except P.ProtocolError as ex:
            self._latch_locked('FALLO', 'mando inválido: %s' % ex)
            return
        if seq <= self.last_seq:
            self.cont['seq_repetida'] += 1
            return
        now = self.now()
        age = now - t_env
        if age > RX_MAX_AGE or age < -CLOCK_TOL:
            self.cont['mando_viejo'] += 1
            return
        if now - obs > OBS_MAX or obs > now + CLOCK_TOL:  # el controlador no ha leído datos frescos: el mando no vale
            self.cont['observacion_vieja'] += 1
            return
        if v < -V_NEG_TOL:
            self._latch_locked('FALLO', 'v negativa %.4f (sin reversa en esta prueba)' % v)
            return
        v = min(max(v, 0.0), self.vmax)                  # saturación DESPUÉS de validar
        w = max(-self.wmax, min(self.wmax, w))
        self.last_seq = seq
        self.cmd = (v, w, t_env, seq, obs)

    def _sender(self, ow):
        while True:
            with ow.cv:
                while ow.alive and not ow.q and ow.scan is None:
                    ow.cv.wait(0.1)
                if not ow.alive:
                    return
                items = list(ow.q)
                ow.q.clear()
                if ow.scan is not None:
                    items.append(ow.scan)
                    ow.scan = None
            try:
                for it in items:
                    ow.conn.sendall(it)
            except (socket.timeout, OSError) as ex:
                self._fault(ow, 'telemetría: envío vencido o fallido (%s)' % type(ex).__name__)
                self._drop(ow, 'envío', flush=False)
                return

    def _drop(self, ow, why, flush=True):
        with self.lock:
            if self.owner is ow:
                self._latch_locked('ALTO', 'desconexión del controlador (%s)' % why)
                self.owner = None
                self.log('sesión %d cerrada: %s' % (ow.gen, why))
        if flush:                                        # deja salir el último 'estado' antes de cerrar (plazo corto)
            t_end = time.monotonic() + 0.2
            while time.monotonic() < t_end:
                with ow.cv:
                    if not ow.alive or (not ow.q and ow.scan is None):
                        break
                time.sleep(0.01)
        self._kill(ow)

    def _kill(self, ow):
        with ow.cv:
            ow.alive = False
            ow.cv.notify_all()
        try:
            ow.conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            ow.conn.close()
        except OSError:
            pass

    # ------------------------------------------------------------------ puerto de ALTO
    def _alto_accept_loop(self):
        while not self.closing:
            try:
                c, _ = self.srv_alto.accept()
            except OSError:
                if self.closing:
                    break
                time.sleep(0.05)
                continue
            threading.Thread(target=self._alto_client, args=(c,), daemon=True, name='alto_cliente').start()

    def _alto_client(self, c):
        try:
            c.settimeout(1.0)
            lb = P.LineBuffer(P.MAX_LINE_CTL)
            lines = []
            t_end = time.monotonic() + 1.0
            while not lines and time.monotonic() < t_end:
                chunk = c.recv(1024)
                if not chunk:
                    break
                lines = lb.feed(chunk)
            if not lines:
                return
            m = P.decode(lines[0])
            if m['t'] != 'alto':
                c.sendall(P.encode({'t': 'error', 'motivo': 'sólo se acepta alto'}))
                return
            ev = threading.Event()
            with self.lock:
                self._latch_locked('ALTO', 'ALTO externo: %s' % str(m.get('motivo', ''))[:120])
                self.alto_waiters.append(ev)
            ok = ev.wait(1.0)
            with self.lock:
                estado = self.estado
            c.sendall(P.encode({'t': 'alto_ok' if ok else 'alto_sin_confirmar', 'robot': self.robot,
                                't_pub': getattr(ev, 't_pub', None), 'estado': estado}))
        except (OSError, P.ProtocolError, socket.timeout) as ex:
            with self.lock:
                self.cont['alto_cliente_error'] += 1
            self.log('cliente de ALTO: %r' % (ex,))
        finally:
            try:
                c.close()
            except OSError:
                pass
