"""Salida de atascos (C4): submeta lateral cuando el robot no avanza hacia su meta. Sin E/S ni ROS: puro y probable con casos sintéticos.

Versión de astra (rodeo.submeta, conservada abajo): submeta única tras INMOVILIDAD de 4 s. Versión 2026-11-18 (`Rodeo`):
  * no-progreso = la distancia a la meta no baja >= MEJORA (5 cm) en VENTANA (4 s) sin haber llegado (no sólo inmovilidad: también
    oscilar, dar vueltas o gatear sin acercarse);
  * primera acción: submeta lateral (a 0.4–0.6 m, 60° o 90° a cada lado del rumbo a la meta) hacia el lado MÁS LIBRE del último barrido
    (holgura mínima de los puntos del barrido a la trayectoria robot->submeta; el escudo sigue activo durante todo el trayecto);
  * DECISIÓN no cubierta por el pedido: un rodeo legítimo de un obstáculo aleja al robot de la meta durante varios segundos (en la humo
    TCP con poste el robot «no progresaba» a los 6 s mientras rodeaba). Por eso el atasco exige además que el robot NO se haya desplazado
    mucho en la ventana: extensión (diagonal de la caja que contiene sus posiciones en la ventana) < EXTENSION_MAX (0.35 m). Captura
    inmovilidad, gateo y titubeo en el sitio; un rodeo normal (decenas de cm) no. `extension_max=None` -> sólo la distancia (el pedido literal);
  * si a los VENTANA_INTENTO (6 s) no progresa hacia la submeta (no baja >= 5 cm su distancia) o no la alcanza, se prueba el OTRO lado;
  * máximo MAX_INTENTOS (3) por corrida; agotados, se vuelve a la meta original y no se vuelve a intervenir;
  * NO hay reversa (el escudo no la cubre): la submeta se alcanza con el mismo lazo que la meta (giro + avance).
Uso desde el controlador: cada tick armado con datos frescos, `submeta, evento = rodeo.paso(t, pose, scan, tf)`; si `submeta` no es None
es la meta que se le da al núcleo (la meta original sigue siendo la de la llegada). `evento` ∈ {None, 'rodeo', 'retomar_meta',
'sin_opcion', 'agotado'} para el registro.
"""
import math

VENTANA = 4.0            # s sin mejorar MEJORA hacia la meta -> atasco
MEJORA = 0.05            # m
VENTANA_INTENTO = 6.0    # s sin mejorar MEJORA hacia la submeta -> probar el otro lado
MAX_INTENTOS = 3
D_LLEGADA_SUB = 0.22     # m: submeta alcanzada
D_MIN_META = 0.18        # m: no se interviene con el robot a menos de esto de la meta
DISTANCIAS = (0.5, 0.4, 0.6)
ANGULOS = (60.0, 90.0)   # grados respecto del rumbo a la meta (lateral con algo de avance)
EXTENSION_MAX = 0.35     # m: extensión máxima de las posiciones en la ventana para declarar atasco (None = sin condición)
HOLGURA_MIN = 0.32       # m: holgura mínima de la trayectoria a los puntos del barrido (R_B = 0.23 + margen)
HOLGURA_TOPE = 0.7       # m


def puntos_barrido(scan, tf):
    """puntos (x, y) del barrido en el marco de la base del robot (tf = T_base←láser (x, y, yaw))."""
    out = []
    for i, d in enumerate(scan['ranges']):
        if d is None or not math.isfinite(d) or d <= 0.0:
            continue
        ang = tf[2] + scan['a0'] + i * scan['da']
        out.append((tf[0] + d * math.cos(ang), tf[1] + d * math.sin(ang)))
    return out


def _holgura(puntos, dx, dy, largo):
    """distancia mínima de los puntos al segmento (0,0) -> largo·(dx, dy) (marco del robot)."""
    libre = math.inf
    for px, py in puntos:
        a = min(largo, max(0.0, px * dx + py * dy))
        libre = min(libre, math.hypot(px - a * dx, py - a * dy))
    return libre


def opciones_lado(pose, meta, puntos, limites=(-1.7, 1.7, -1.7, 1.7)):
    """{+1: (puntaje, submeta) | None, −1: ...}: la mejor submeta de cada lado (+1 = izquierda del rumbo a la meta). puntaje = holgura
    (con tope) menos una pequeña penalización del ángulo, más la preferencia por 0.5 m (primera de DISTANCIAS)."""
    x, y, yaw = pose
    objetivo = math.atan2(meta[1] - y, meta[0] - x)
    res = {1: None, -1: None}
    for lado in (1, -1):
        mejor = None
        for ia, grados in enumerate(ANGULOS):
            rumbo = objetivo + lado * math.radians(grados)
            dx, dy = math.cos(rumbo - yaw), math.sin(rumbo - yaw)       # dirección en el marco del robot
            for idist, dist in enumerate(DISTANCIAS):
                destino = (x + dist * math.cos(rumbo), y + dist * math.sin(rumbo))
                if not (limites[0] <= destino[0] <= limites[1] and limites[2] <= destino[1] <= limites[3]):
                    continue
                libre = _holgura(puntos, dx, dy, dist + 0.15)
                if libre <= HOLGURA_MIN:
                    continue
                puntaje = min(libre, HOLGURA_TOPE) - 0.0015 * grados - 0.01 * idist
                if mejor is None or puntaje > mejor[0]:
                    mejor = (puntaje, destino)
        res[lado] = mejor
    return res


class Rodeo:
    def __init__(self, meta, limites=(-1.7, 1.7, -1.7, 1.7), ventana=VENTANA, ventana_intento=VENTANA_INTENTO, max_intentos=MAX_INTENTOS,
                 mejora=MEJORA, extension_max=EXTENSION_MAX):
        self.meta = tuple(meta)
        self.limites = tuple(limites)
        self.ventana, self.ventana_intento, self.max_intentos, self.mejora = ventana, ventana_intento, max_intentos, mejora
        self.extension_max = extension_max
        self.trayecto = []                 # (x, y) desde la referencia
        self.intentos = 0
        self.sub = None
        self.lado = 0                      # lado del intento en curso (+1 izquierda / −1 derecha del rumbo a la meta)
        self.lado_previo = 0
        self.ref = None                    # (t, distancia) de referencia del no-progreso
        self.agotado = False

    def _dist(self, pose, q):
        return math.hypot(q[0] - pose[0], q[1] - pose[1])

    def _referencia(self, t, pose):
        self.ref = (t, self._dist(pose, self.sub if self.sub is not None else self.meta))
        self.trayecto = [(pose[0], pose[1])]

    def _extension(self):
        xs, ys = [p[0] for p in self.trayecto], [p[1] for p in self.trayecto]
        return math.hypot(max(xs) - min(xs), max(ys) - min(ys)) if xs else 0.0

    def paso(self, t, pose, scan, tf):
        """pose = (x, y, yaw) en el marco de la arena; scan: dict(ranges, a0, da) del último barrido (o None). -> (submeta | None, evento)."""
        if self.agotado:
            return None, None
        self.trayecto.append((pose[0], pose[1]))
        if self.sub is not None:                       # intento en curso
            d = self._dist(pose, self.sub)
            if d <= D_LLEGADA_SUB:
                self.sub = None
                self._referencia(t, pose)
                return None, 'retomar_meta'
            if d <= self.ref[1] - self.mejora:
                self.ref = (t, d)
                self.trayecto = [(pose[0], pose[1])]
                return self.sub, None
            if t - self.ref[0] >= self.ventana_intento:
                self.sub = None                        # no progresa hacia la submeta: se cierra el intento y se prueba el otro lado
                return self._intentar(t, pose, scan, tf, fallo=True)
            return self.sub, None
        d = self._dist(pose, self.meta)
        if self.ref is None or d <= self.ref[1] - self.mejora or d <= D_MIN_META:
            self._referencia(t, pose)
            return None, None
        if t - self.ref[0] >= self.ventana:
            if self.extension_max is not None and self._extension() >= self.extension_max:
                self._referencia(t, pose)              # se movió bastante (¿rodeando algo?): nueva ventana, no es atasco
                return None, None
            return self._intentar(t, pose, scan, tf, fallo=False)
        return None, None

    def _intentar(self, t, pose, scan, tf, fallo):
        if self.intentos >= self.max_intentos:
            self.agotado, self.sub = True, None
            return None, 'agotado'
        self.intentos += 1
        if scan is None:
            self._referencia(t, pose)
            return None, 'sin_opcion'
        op = opciones_lado(pose, self.meta, puntos_barrido(scan, tf), self.limites)
        if self.lado_previo == 0:                      # primer intento: el lado más libre
            orden = sorted((1, -1), key=lambda l: -(op[l][0] if op[l] else -math.inf))
        elif self.intentos == 3:                       # tercero: de nuevo el más libre con el barrido de ahora
            orden = sorted((1, -1), key=lambda l: -(op[l][0] if op[l] else -math.inf))
        else:                                          # segundo: el otro lado del anterior (y, si no hay, el mismo)
            orden = [-self.lado_previo, self.lado_previo]
        for l in orden:
            if op[l] is not None:
                self.lado = self.lado_previo = l
                self.sub = op[l][1]
                self._referencia(t, pose)
                return self.sub, 'rodeo'
        self.sub = None
        self._referencia(t, pose)
        return None, 'sin_opcion'

    def estado(self):
        return dict(intentos=self.intentos, agotado=self.agotado, submeta=self.sub, lado=self.lado)


# ---------------------------------------------------------------- versión de astra (2026-11-17), conservada sin cambios
def submeta(pose, meta, scan, tf):
    x, y, yaw = pose
    objetivo = math.atan2(meta[1] - y, meta[0] - x)
    puntos = []
    for i, distancia in enumerate(scan['ranges']):
        if distancia is None or not math.isfinite(distancia):
            continue
        ang = tf[2] + scan['a0'] + i * scan['da']
        puntos.append((tf[0] + distancia * math.cos(ang), tf[1] + distancia * math.sin(ang), ang))
    opciones = []
    for grados in (65, -65, 90, -90, 115, -115):
        rumbo = objetivo + math.radians(grados)
        dx, dy = math.cos(rumbo - yaw), math.sin(rumbo - yaw)
        destino = (x + .65 * math.cos(rumbo), y + .65 * math.sin(rumbo))
        if max(map(abs, destino)) > 1.60:
            continue
        vistos = set()
        libre = math.inf
        for px, py, ang in puntos:
            beta = math.atan2(math.sin(ang - rumbo + yaw), math.cos(ang - rumbo + yaw))
            if -0.4 <= beta < 0.4:
                vistos.add(int((beta + .4) / .1))
            avance = min(.65, max(0., px*dx + py*dy))
            libre = min(libre, math.hypot(px-avance*dx, py-avance*dy))
        if len(vistos) >= 7 and libre > .32:
            opciones.append((min(libre, .7) - .0015*abs(grados), destino))
    return max(opciones)[1] if opciones else None
