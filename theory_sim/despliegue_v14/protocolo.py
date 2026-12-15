"""[V14] COPIA de despliegue_v12d/protocolo.py (2026-11-14): cambian VERSION, VMAX_MAX (0.20 -> 0.30) y `armar` lleva `version` (2026-11-15).
Protocolo TCP común del despliegue v12d (relevo <-> controlador <-> alto). Sólo biblioteca estándar: corre en el contenedor
Humble (Python 3.10) y en theory_sim/.venv-rl.

Líneas JSON ESTRICTAS (sin NaN/Infinity; un número que desborda a infinito, p. ej. 1e309, se rechaza). Los campos numéricos se
validan como finitos ANTES de cualquier saturación (auditoría 0126 B1).

Relevo -> controlador:
  hola{robot, version, ses, gen, vmax, wmax, stale, periodo, mono, topicos}   rechazo{motivo}   armado{ses}
  estado{estado, motivo}   alto_ok{ses, t_pub}   pub{v, w, mono, seq}   diag{...}   cerrado{motivo}
  odom{sec, frame, child, p[3], q[4], v, w, rel, ros}      (rel: monotónico del relevo y ros: reloj ROS, del MISMO instante)
  scan{sec, frame, a0, da, ti, st, rmin, rmax, ranges[], nnan, npinf, nninf, rel, ros}   (no finitos -> null; se cuentan por tipo)
  tf{tfs:[{parent, child, sec, p, q}], rel, ros}     tfs{parent, child, sec, p, q, rel, ros}   (estáticas)
Controlador -> relevo:
  armar{ses, mono, vmax, wmax, version}   cmd{ses, seq, t_env, obs, v, w}   stop{ses, motivo}
  (obs = recepción EN EL RELEVO, monotónica, del dato más viejo que entró al plan; se comprueba al aceptar y al publicar)
Cualquiera -> puerto de ALTO (control + ALTO_OFFSET):  alto{motivo}  ->  alto_ok{robot, t_pub, estado} | alto_sin_confirmar{...}
"""
import json
import math

VERSION = 'v14-despliegue-1'
MAX_LINE_CTL = 4096          # bytes por línea hacia el relevo (armar, cmd, stop, alto)
MAX_LINE_TEL = 1 << 17       # bytes por línea hacia el controlador (un barrido de hasta ~4096 elementos)
ALTO_OFFSET = 1000           # puerto de ALTO = puerto de control + 1000
VMAX_MAX = 0.30              # m/s: V14 admite hasta 0.30 (el autor quiere llegar a 0.30); (0, VMAX_MAX]
WMAX_MAX = 1.5               # rad/s: (0, WMAX_MAX]


class ProtocolError(ValueError):
    pass


def _reject_constant(name):
    raise ProtocolError('constante JSON no estándar: %s' % name)


def _parse_float(s):
    x = float(s)
    if not math.isfinite(x):
        raise ProtocolError('número no finito: %s' % s[:24])
    return x


def decode(line):
    """bytes de UNA línea -> dict con campo 't' (str). ProtocolError ante cualquier desviación."""
    try:
        s = bytes(line).decode('utf-8')
    except UnicodeDecodeError as ex:
        raise ProtocolError('utf-8 inválido') from ex
    try:
        obj = json.loads(s, parse_constant=_reject_constant, parse_float=_parse_float)
    except ProtocolError:
        raise
    except (ValueError, RecursionError) as ex:
        raise ProtocolError('JSON inválido: %s' % str(ex)[:80]) from ex
    if not isinstance(obj, dict) or not isinstance(obj.get('t'), str):
        raise ProtocolError('mensaje sin tipo')
    return obj


def encode(obj):
    """dict -> bytes de una línea. ValueError si contiene un número no finito (allow_nan=False)."""
    return (json.dumps(obj, separators=(',', ':'), allow_nan=False) + '\n').encode()


def num(m, key, lo=None, hi=None):
    """campo numérico finito (int/float, no bool) dentro de [lo, hi]; ProtocolError si falta o no cumple."""
    if not isinstance(m, dict) or key not in m:
        raise ProtocolError('falta %s' % key)
    x = m[key]
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ProtocolError('%s no numérico' % key)
    try:
        x = float(x)
    except (OverflowError, ValueError) as ex:
        raise ProtocolError('%s fuera de rango' % key) from ex
    if not math.isfinite(x):
        raise ProtocolError('%s no finito' % key)
    if lo is not None and x < lo:
        raise ProtocolError('%s < %g' % (key, lo))
    if hi is not None and x > hi:
        raise ProtocolError('%s > %g' % (key, hi))
    return x


def integer(m, key, lo=0):
    if not isinstance(m, dict) or key not in m:
        raise ProtocolError('falta %s' % key)
    x = m[key]
    if isinstance(x, bool) or not isinstance(x, int) or x < lo:
        raise ProtocolError('%s no es entero >= %d' % (key, lo))
    return x


def vec(m, key, n):
    """lista de n números finitos."""
    if not isinstance(m, dict) or not isinstance(m.get(key), list) or len(m[key]) != n:
        raise ProtocolError('%s no es lista de %d' % (key, n))
    return [num({'x': x}, 'x') for x in m[key]]


def fin(x):
    """número finito o None (para serializar mediciones ROS que pueden traer NaN/Inf)."""
    try:
        x = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def check_limits(vmax, wmax):
    """límites del relevo/controlador: finitos, positivos y dentro del dominio de la prueba. ValueError si no."""
    for name, x, hi in (('vmax', vmax, VMAX_MAX), ('wmax', wmax, WMAX_MAX)):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not (0.0 < x <= hi):
            raise ValueError('%s=%r fuera de (0, %g]' % (name, x, hi))


class LineBuffer:
    """separa líneas de un flujo TCP con tamaño máximo; ProtocolError si una línea (o el resto sin '\\n') lo excede."""

    def __init__(self, max_line):
        self.buf = bytearray()
        self.max = int(max_line)

    def feed(self, chunk):
        self.buf += chunk
        out = []
        while True:
            i = self.buf.find(b'\n')
            if i < 0:
                break
            if i > self.max:
                raise ProtocolError('línea de %d B > %d B' % (i, self.max))
            out.append(bytes(self.buf[:i]))
            del self.buf[:i + 1]
        if len(self.buf) > self.max:
            raise ProtocolError('línea sin fin > %d B' % self.max)
        return out
