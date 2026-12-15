"""Detección del otro SWAN en un barrido LIDAR 2D (despliegue v12d; findings §AAAAAA-25/26/28; auditoría 0126 B8).

El LIDAR de un SWAN ve la CABEZA del otro (RPLIDAR, Ø72 mm) con pocos retornos (MEASUREMENT_LOG M12: 1–3 a ~0.9 m), pero puede ver
más cuando está cerca o con otra rejilla. Criterio: un CÚMULO de retornos consecutivos (salto de rango < SALTO entre vecinos) que es
  - pequeño FÍSICAMENTE: extensión máxima entre sus puntos <= ANCHO_MAX. No hay un tope fijo de bins: sólo la cota GEOMÉTRICA
    n_bins_max(d, Δθ) = bins que puede abarcar un objeto de ANCHO_MAX a esa distancia con esa rejilla (+ tolerancia), que además
    acota el cómputo;
  - aislado por delante del fondo: los rayos válidos a ambos lados están al menos FONDO más lejos, no tienen retorno, o caen a
    < R_MIN (el propio chasis: así una cabeza contigua al sector del chasis no se pierde). Una pared continua, una pared rasante o
    una esquina no cuentan. LÍMITE declarado (relevante con 4 robots): una cabeza contigua angularmente a otro objeto MÁS CERCANO
    (oclusión parcial) se rechaza hasta que asoma;
  - dentro de [R_MIN, R_MAX].
El centro de la cabeza se estima desplazando el centroide RADIO_CABEZA a lo largo del rayo. Cualquier objeto pequeño y aislado
(patas, piernas, un retorno suelto) también pasa: son falsos positivos CONSERVADORES (el robot se cuida de más); la arena debe
estar despejada. Devuelve detecciones en el marco del LÁSER.

FONDO = 0.15 m: un SWAN pegado a una pared tiene su cabeza a >= R_BODY − RADIO_CABEZA ≈ 0.19 m de ella a lo largo del rayo
perpendicular (más en rayos oblicuos), así que una pared detrás no lo oculta. Un fondo a < 0.15 m detrás de la cabeza sí la oculta
(p. ej. un objeto ajeno pegado a ella): límite declarado.
"""
import math

import numpy as np

R_MIN = 0.42          # m: descarta el propio chasis (la cabeza del otro queda a >= ~0.43 m sin contacto)
R_MAX = 2.50          # m
SALTO = 0.06          # m: dos rayos vecinos pertenecen al mismo cúmulo si su rango difiere menos que esto
ANCHO_MAX = 0.12      # m: extensión física máxima del cúmulo
N_BINS_TOL = 2        # bins de tolerancia por discretización en la cota geométrica
FONDO = 0.15          # m: el fondo a ambos lados debe estar al menos así de lejos detrás del cúmulo
RADIO_CABEZA = 0.036  # m
FUSION = 0.12         # m: detecciones más cercanas que esto son la misma cabeza (un rayo perdido parte el cúmulo)


def n_bins_max(dist, da):
    """bins que puede ocupar un objeto de ancho ANCHO_MAX a distancia `dist` con paso angular `da` (cota geométrica)."""
    half = math.asin(min(1.0, (ANCHO_MAX / 2.0) / max(dist, 1e-6)))
    return int(math.ceil(2.0 * half / abs(da))) + 1 + N_BINS_TOL


def is_full(n, da):
    """¿el barrido cubre la vuelta completa? (con paso positivo o negativo)."""
    return abs(abs(n * da) - 2.0 * math.pi) < 2.0 * abs(da) + 1e-6


def clusters(ranges, a0, da, rmin=0.0, rmax=math.inf):
    """índices de cúmulos de rayos válidos y consecutivos (con vuelta sólo si el barrido cubre 360°)."""
    r = np.asarray(ranges, float)
    valid = np.isfinite(r) & (r >= max(rmin, 1e-3)) & (r <= rmax)
    n = len(r)
    out, cur = [], []
    for i in range(n):
        if not valid[i]:
            if cur:
                out.append(cur)
                cur = []
            continue
        if cur and abs(r[i] - r[cur[-1]]) >= SALTO:
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    full = is_full(n, da)
    if full and len(out) > 1 and out[0][0] == 0 and out[-1][-1] == n - 1 and abs(r[0] - r[n - 1]) < SALTO:
        out[0] = out[-1] + out[0]
        out.pop()
    return out, valid, full


def extent(xs, ys):
    """máxima distancia entre dos puntos del cúmulo."""
    best = 0.0
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            best = max(best, math.hypot(xs[i] - xs[j], ys[i] - ys[j]))
    return best


def detect(ranges, a0, da, rmin=0.0, rmax=math.inf):
    """[(x, y, rango, n_rayos)] en el marco del láser."""
    if not (math.isfinite(a0) and math.isfinite(da)) or da == 0.0:
        return []
    r = np.asarray(ranges, float)
    n = len(r)
    cl, valid, full = clusters(r, a0, da, rmin, rmax)
    dets = []
    for c in cl:
        rr = r[c]
        rc = float(np.mean(rr))
        if not (R_MIN <= rc <= R_MAX):
            continue
        if len(c) > n_bins_max(float(np.min(rr)), da):
            continue
        ang = [a0 + i * da for i in c]
        xs = [ri * math.cos(a) for ri, a in zip(rr, ang)]
        ys = [ri * math.sin(a) for ri, a in zip(rr, ang)]
        if extent(xs, ys) > ANCHO_MAX:
            continue
        ok = True
        for side in (c[0] - 1, c[-1] + 1):
            if full:
                j = side % n
            elif 0 <= side < n:
                j = side
            else:
                continue                                  # borde de un barrido parcial: sin información de fondo
            if valid[j] and R_MIN <= r[j] < rc + FONDO:   # fondo cercano (o superficie que sigue): no está aislado. Un
                ok = False                                 # retorno < R_MIN (el propio chasis) no informa del fondo: no veta
                break
        if not ok:
            continue
        am = math.atan2(sum(math.sin(a) for a in ang), sum(math.cos(a) for a in ang))
        rcen = rc + RADIO_CABEZA
        dets.append((rcen * math.cos(am), rcen * math.sin(am), rcen, len(c)))
    return merge(dets)


def merge(dets):
    """une detecciones a menos de FUSION m (promedio ponderado por rayos): una cabeza partida por un rayo perdido es UNA detección."""
    out = []
    for d in sorted(dets, key=lambda x: -x[3]):
        for i, o in enumerate(out):
            if math.hypot(d[0] - o[0], d[1] - o[1]) < FUSION:
                n = o[3] + d[3]
                x, y = (o[0] * o[3] + d[0] * d[3]) / n, (o[1] * o[3] + d[1] * d[3]) / n
                out[i] = (x, y, math.hypot(x, y), n)
                break
        else:
            out.append(d)
    return out


def meas_sigma(dist, sig_rad=0.01, sig_lat_k=0.01, floor=0.02):
    """desviación de la medición como en la simulación (v12.percep): máx(σ_lateral, σ_radial, piso)."""
    return max(max(0.01, sig_lat_k * dist), sig_rad, floor)
