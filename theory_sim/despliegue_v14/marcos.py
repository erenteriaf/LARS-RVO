"""[V14] COPIA de despliegue_v12d/marcos.py (2026-11-14), sin cambios de código.
Marcos y tiempos del controlador v12d (findings §AAAAAA-28; auditoría 0126 B3/B4/I4). Sin ROS.

- Transformaciones planas (x, y, yaw) desde cuaterniones VALIDADOS: norma ~1 e inclinación <= TILT_MAX (si no, ValueError).
- Árbol estático: la cadena frame_del_scan -> ... -> base se compone por el ancestro común, sin sustituciones silenciosas.
- Historial de odometría (odom -> base) indexado por SELLO del robot; interpolación entre muestras que rodean el instante pedido,
  sin extrapolar, con yaw envuelto.
"""
import bisect
import math

TILT_MAX = math.radians(3.0)     # inclinación máxima admitida al reducir una transformación 3D a SE(2)
QNORM_TOL = 0.05                 # |‖q‖ − 1| admitido antes de normalizar
INTERP_GAP = 0.15                # s: hueco máximo entre las dos muestras que rodean el instante pedido


def strip(f):
    return (f or '').lstrip('/')


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def compose(a, b):
    """pose a ∘ b."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], wrap(a[2] + b[2]))


def inverse(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-c * a[0] - s * a[1], s * a[0] - c * a[1], wrap(-a[2]))


def apply(a, p):
    """punto p (x, y) expresado en el marco hijo de a -> marco padre."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * p[0] - s * p[1], a[1] + s * p[0] + c * p[1])


def arc(pose, v, w, dt):
    """pose tras avanzar dt con (v, ω) constantes (arco exacto)."""
    x, y, th = pose
    if abs(w) < 1e-6:
        return (x + v * dt * math.cos(th), y + v * dt * math.sin(th), th)
    th2 = th + w * dt
    return (x + v / w * (math.sin(th2) - math.sin(th)), y - v / w * (math.cos(th2) - math.cos(th)), wrap(th2))


def planar(p, q):
    """traslación p[3] y cuaternión q[4] (x, y, z, w) -> (x, y, yaw). ValueError si no es finito, no normalizado o inclinado."""
    if p is None or q is None or len(p) < 2 or len(q) != 4:
        raise ValueError('transformación incompleta')
    vals = list(p) + list(q)
    if any(v is None or not math.isfinite(v) for v in vals):
        raise ValueError('transformación no finita')
    qx, qy, qz, qw = q
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if abs(n - 1.0) > QNORM_TOL:
        raise ValueError('cuaternión no normalizado (‖q‖=%.4f)' % n)
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    cz = 1.0 - 2.0 * (qx * qx + qy * qy)            # componente z del eje z rotado
    tilt = math.acos(max(-1.0, min(1.0, cz)))
    if tilt > TILT_MAX:
        raise ValueError('transformación inclinada %.1f° (> %.1f°)' % (math.degrees(tilt), math.degrees(TILT_MAX)))
    yaw = math.atan2(2.0 * (qw * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz))
    return (float(p[0]), float(p[1]), yaw)


def quat_yaw(yaw):
    return [0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)]


class StaticTree:
    """aristas estáticas hijo -> (padre, T_padre←hijo). Una arista que CAMBIA se registra en `changed` (el controlador decide)."""

    def __init__(self):
        self.edges = {}
        self.changed = set()

    def add(self, parent, child, T, tol=1e-6):
        parent, child = strip(parent), strip(child)
        if not parent or not child or parent == child:
            raise ValueError('arista estática inválida %r -> %r' % (parent, child))
        old = self.edges.get(child)
        if old is not None and (old[0] != parent or any(abs(wrap(x - y)) > tol if i == 2 else abs(x - y) > tol
                                                            for i, (x, y) in enumerate(zip(old[1], T)))):
            self.changed.add(child)
        self.edges[child] = (parent, tuple(T))

    def _up(self, frame, max_depth=10):
        """[(ancestro, T_ancestro←frame)] empezando por el propio frame (identidad)."""
        out = [(frame, (0.0, 0.0, 0.0))]
        T = (0.0, 0.0, 0.0)
        f = frame
        for _ in range(max_depth):
            e = self.edges.get(f)
            if e is None:
                return out
            T = compose(e[1], T)
            f = e[0]
            if any(f == a for a, _ in out):          # ciclo
                return out
            out.append((f, T))
        return out

    def chain(self, frm, to):
        """(T_to←frm, [hijos cuyas aristas se usaron]) por el ancestro común; None si no hay cadena."""
        frm, to = strip(frm), strip(to)
        up_f, up_t = self._up(frm), self._up(to)
        names_t = [a for a, _ in up_t]
        for i, (a, T_af) in enumerate(up_f):
            if a in names_t:
                j = names_t.index(a)
                used = [x for x, _ in up_f[:i]] + [x for x, _ in up_t[:j]]
                return compose(inverse(up_t[j][1]), T_af), used
        return None


class History:
    """muestras (sello, (x, y, yaw), extra) estrictamente crecientes en sello."""

    def __init__(self, maxlen=600):
        self.ts, self.poses, self.extra = [], [], []
        self.maxlen = maxlen

    def __len__(self):
        return len(self.ts)

    def last(self):
        if not self.ts:
            return None
        return self.ts[-1], self.poses[-1], self.extra[-1]

    def add(self, s, pose, extra=None):
        """'ok' | 'repetido' (mismo sello: no refresca) | 'atras' (sello hacia atrás)."""
        if self.ts and s == self.ts[-1]:
            return 'repetido'
        if self.ts and s < self.ts[-1]:
            return 'atras'
        self.ts.append(s)
        self.poses.append(tuple(pose))
        self.extra.append(extra)
        if len(self.ts) > self.maxlen:
            k = len(self.ts) - self.maxlen
            del self.ts[:k], self.poses[:k], self.extra[:k]
        return 'ok'

    def at(self, s, max_gap=INTERP_GAP):
        """(pose, motivo): pose interpolada al sello s, o (None, motivo) si s cae fuera del historial o en un hueco."""
        if not self.ts:
            return None, 'sin historial'
        if s > self.ts[-1]:
            return None, 'futuro'
        if s < self.ts[0]:
            return None, 'fuera de historial'
        i = bisect.bisect_left(self.ts, s)
        if self.ts[i] == s:
            return self.poses[i], 'ok'
        t0, t1 = self.ts[i - 1], self.ts[i]
        if t1 - t0 > max_gap:
            return None, 'hueco %.3f s' % (t1 - t0)
        f = (s - t0) / (t1 - t0)
        a, b = self.poses[i - 1], self.poses[i]
        return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]), wrap(a[2] + f * wrap(b[2] - a[2]))), 'ok'
