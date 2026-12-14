"""V13: percepción egocéntrica (ESPEC §4). El MISMO módulo sirve con barridos simulados y reales.

Todo ocurre en el marco del robot o en el de ODOMETRÍA; nunca en el del mapa ni con la pose global.

Por barrido (`barrido`):
1. Desrotación: cada rayo se lleva al marco de odometría con la pose de odometría de SU instante (`poses_rayos`: una pose común en la
   simulación, por S1; una por rayo con los registros reales).
2. Cúmulos de rayos consecutivos válidos con salto de rango < SALTO (como detector_lidar.clusters), que además cruzan hasta K_HUECO
   rayos sin retorno (las pérdidas en racha parten paredes y cabezas en trozos de 1–3 rayos; findings §37.2).
3. Clasificación de cada cúmulo:
   (a) extensión > EXT_ESTR -> estructura;
   candidato a objeto pequeño: extensión <= ANCHO_MAX, a lo sumo n_bins_max rayos, rango medio en [R_MIN_OBJ, R_MAX_OBJ] y AISLADO
   del fondo como en detector_lidar.detect, pero buscando el primer rayo con retorno saltando hasta K_AISLA pérdidas (el fondo debe
   quedar >= FONDO más lejos);
   (c) el candidato cae sobre ESTRUCTURA RECORDADA: rejilla en el marco de odometría (celdas CELDA) con el instante y el giro
       acumulado de odometría con que se marcó cada celda; vale si se marcó hace <= T_MEM s y desde entonces el robot giró
       <= ROT_MEM rad (el error de escala de giro de la odometría, 4–9 %, desplazaría la memoria sobre una cabeza real);
   (b) sus puntos quedan a <= TOL_LINEA de una recta que pasa por él y que apoyan OTROS retornos (de este barrido y de los N_PREV
       anteriores, sin sus objetos pequeños) formando una cadena con huecos <= GAP que se extiende >= L_MIN a lo largo de la recta
       (hipótesis de recta: por el centroide y cada punto vecino);
   objeto pequeño = candidato que no es (b) ni (c); el resto (cúmulos medianos o no aislados) queda SIN CLASIFICAR y cuenta como
   estructura para el escudo. Sólo los puntos de (a) y (b) se marcan en la rejilla (una cabeza mal clasificada no se perpetúa).
4. Rastreador de Kalman de velocidad constante (por eje, covarianza isótropa) en el marco de odometría: puerta GATE (euclídea), asignación
   voraz por distancia, CONFIRMADA (enclavada) con N_CONF detecciones en W_CONF barridos, MÓVIL si su posición filtrada se apartó
   > D_MOV + K_GIRO·r·|Δθ| del ancla o su rapidez superó V_MOV + K_GIRO_V·r·|ω| durante T_VMOV seguidos (umbrales compensados por
   el giro propio, fase 2b), durante T_MOV_HOLD s desde la última evidencia; se
   borra tras T_KEEP s sin detección.

Por tick (`salida`): sectores ρ_k (36 de 10°, centrados en k·10°, mínimo de los rangos válidos recortado a R_SECT) del último barrido y
del anterior, puntos de estructura y pistas en el marco del robot AHORA (con la odometría de ahora).

En simulación `fuente` lleva la procedencia de cada rayo (−1 nada, 0..M−1 estructura, 1000 + j cabeza del robot j, 2000 + k
transitorio); las pistas la arrastran OCULTA (`_src`: j o −1 fantasma). Nunca se usa para asociar ni para decidir.

V13b:
- `salida` añade a cada pista `dt_ext` (el dt de extrapolación usado: 0 si no es móvil) y `t_med` = t − p.t (antigüedad del estado
  del filtro, es decir, del último barrido procesado).
- R2 (variable de entorno V13B_ESTR leída AL IMPORTAR, módulo `ESTR`; 'orig' | 'r2', por defecto 'r2'). Diagnóstico
  (diag_v13/cabeza_estructura.py): a corta distancia la cabeza del otro robot pasa a estructura por la regla (b) «apoyo de recta» (un
  arco de cabeza de 5–7 cm cabe a <= TOL_LINEA de CUALQUIER recta por su centroide, así que basta con >= 3 retornos —de una pared o
  cubo a 0.19–0.35 m de la cabeza, o de un fantasma móvil / transitorio cercano— que formen cadena >= L_MIN) y luego se perpetúa por
  (c) (la regla (b) marca la rejilla). Con 'r2' (`_mantener_con_estructura`): una pista CONFIRMADA que no recibió detección en este
  barrido pero tiene >= N_APOYO_PISTA retornos no-objeto-pequeño de ESTE barrido a <= D_APOYO_PISTA de su posición (predicha o
  última medida), de cúmulos que no sean de clase (a) (extensión > EXT_ESTR: paredes largas), sigue saliendo: no móvil, velocidad
  0, posición = centroide de esos puntos desplazado R_H hacia fuera a lo largo del rayo; y no se borra por T_KEEP mientras siga
  ese apoyo (se borra T_KEEP s después del último barrido con apoyo o detección). La clasificación de los cúmulos NO cambia.
"""
import math
import os
from dataclasses import dataclass

import numba as nb
import numpy as np

from v13b import params as PR
from v13b import perfil as PF

K_SECT = 36
G_MEM = 256
ESTR_VALIDAS = ('orig', 'r2')
ESTR = PF.valor('V13B_ESTR')         # V14: vía v13b.perfil
if ESTR not in ESTR_VALIDAS:
    raise ValueError('V13B_ESTR=%r no es una de %s' % (ESTR, ESTR_VALIDAS))
N_APOYO_PISTA = 3          # [R2] retornos de estructura que mantienen una pista confirmada sin detección
D_APOYO_PISTA = 0.12       # [R2] radio (m) alrededor de la posición de la pista


@dataclass(frozen=True)
class PercepCfg:
    """parámetros de la percepción. Los marcados [P1] se eligieron con los barridos de par_ot_213317 (aceptación P1; ajuste EN LA
    MISMA MUESTRA, una corrida: no es una validación independiente). Valores candidatos de la especificación entre corchetes."""
    SALTO: float = 0.06           # [esp]
    ANCHO_MAX: float = 0.24       # [P1; esp 0.12] la cabeza de robot4 se ve de 0.10–0.13 m (99 % <= 0.22 m a 0.4–1.0 m)
    N_BINS_TOL: int = 2
    EXT_ESTR: float = 0.25        # [esp]
    FONDO: float = 0.15           # [detector_lidar]
    K_AISLA: int = 4              # [P1] el fondo se busca saltando hasta 4 rayos sin retorno (0 = detector_lidar)
    K_HUECO: int = 4              # [P1] un cúmulo cruza hasta 4 rayos sin retorno si el rango sigue (0 = detector_lidar.clusters)
    SALTO_HUECO: float = 0.0
    R_EXCL: float = 0.15          # [sim] radio alrededor del candidato sin apoyo de barridos anteriores
    N_PREV: int = 4               # [P1] la recta de (b) se apoya también en los 4 barridos anteriores (sin sus objetos pequeños)
    R_MIN_OBJ: float = 0.42       # [detector_lidar] una cabeza más cerca implicaría contacto
    R_MAX_OBJ: float = 2.5        # [detector_lidar]
    TOL_LINEA: float = 0.05       # [esp]
    L_MIN: float = 0.30           # [P1; esp 0.6] las caras laterales de los cubos miden 0.34–0.40 m
    GAP: float = 0.30             # [P1]
    NH_MAX: int = 32
    N_APOYO: int = 3
    CELDA: float = 0.05
    T_MEM: float = 4.0
    ROT_MEM: float = 0.35
    MEM_VEC: int = 1
    GATE: float = 0.30            # [esp]
    N_CONF: int = 2               # [esp]
    W_CONF: int = 3               # [esp]
    D_MOV: float = 0.10           # [esp]
    V_MOV: float = 0.04           # [esp]
    T_VMOV: float = 1.0           # [esp]
    T_MOV_HOLD: float = 3.0       # [P1; desviación] «móvil» dura 3 s tras la última evidencia (la especificación no dice; enclavado
                                  # para siempre, un solo fantasma estático que saltó una vez daba 0.5 pistas móviles por tick)
    K_GIRO: float = 0.10          # [fase 2b] umbrales de «móvil» compensados por el giro propio: desplazamiento > D_MOV + K_GIRO·r·|Δθ|
                                  # (|Δθ| = giro propio de odometría desde el ancla, r = rango medio de la pista); un objeto quieto a
                                  # rango r parece moverse r·e·|Δθ| si la escala de giro de la odometría tiene error e (r1solo_212107)
    K_GIRO_V: float = 0.03        # [fase 2b; 0.03 por decisión de Claude] V_MOV + K_GIRO_V·r·|ω_propia|
    T_KEEP: float = 1.5
    Q_ACC: float = 1.0            # [sim + P1] ruido de proceso (m/s²): con 0.1 la velocidad estimada se retrasa y en el frontal
                                  # nominal hubo contacto en 10 de 20 semillas (0 de 20 con 1.0); P1 sigue pasando
    V0_SIG: float = 0.30
    FUSION: float = 0.12
    R_SECT: float = 3.0
    R_ESTR_MAX: float = 1.6
    T_TENT: float = 0.5
    PEGADO: float = 0.12           # [fase 1b 5a] objeto pequeño a <= 0.12 m de estructura -> estructura
    T_EXTRAP: float = 0.5         # [sim] extrapolación máxima de una pista móvil sin detecciones


CFG = PercepCfg()


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


# ---------------------------------------------------------------- núcleo numba
@nb.njit(cache=True)
def _cumulos(r, valid, salto, full, k_hueco, salto_hueco):
    """etiqueta de cúmulo por rayo (−1 inválido) y orden de recorrido. Dos rayos válidos sucesivos (en el orden angular) son del mismo
    cúmulo si entre ellos hay <= k_hueco rayos sin retorno y su salto de rango es < salto + salto_hueco·(rayos perdidos entre ellos):
    así una cabeza partida por un rayo perdido es UN cúmulo y un fragmento de pared se une a sus vecinos (findings §37.2: las pérdidas
    van en rachas y parten las paredes bajas en trozos de 1–3 rayos). Con k_hueco = 0 es exactamente detector_lidar.clusters. Si el
    barrido es completo, el recorrido empieza en un corte para que ningún cúmulo quede partido por la vuelta."""
    n = r.shape[0]
    lab = np.full(n, -1, np.int64)
    orden = np.empty(n, np.int64)
    s0 = 0
    if full:
        # primer rayo válido cuyo predecesor válido (circular) no lo une: ahí empieza un cúmulo
        s0 = -1
        nv = 0
        for i in range(n):
            if valid[i]:
                nv += 1
        if nv == 0:
            for k in range(n):
                orden[k] = k
            return lab, orden, 0
        for i in range(n):
            if not valid[i]:
                continue
            gap = 0
            j = (i - 1) % n
            while not valid[j]:
                gap += 1
                j = (j - 1) % n
            if gap > k_hueco or abs(r[i] - r[j]) >= salto + salto_hueco * gap:
                s0 = i
                break
        if s0 < 0:                                       # anillo continuo: un solo cúmulo
            for i in range(n):
                orden[i] = i
                if valid[i]:
                    lab[i] = 0
            return lab, orden, 1
    for k in range(n):
        orden[k] = (s0 + k) % n if full else k
    nc = -1
    prev = -1
    gap = 0
    for k in range(n):
        i = orden[k]
        if not valid[i]:
            gap += 1
            continue
        if prev < 0 or gap > k_hueco or abs(r[i] - r[prev]) >= salto + salto_hueco * gap:
            nc += 1
        lab[i] = nc
        prev = i
        gap = 0
    return lab, orden, nc + 1


@nb.njit(cache=True)
def _clasificar(r, valid, px, py, ox, oy, a0, da, full, lab, orden, nc, mem_t, mem_rot, t_s, rot, cfg_f, cfg_i, clase, det, sx, sy):
    """clase por cúmulo: 0 estructura (a), 1 estructura (b), 2 estructura (c), 3 objeto pequeño, 4 sin clasificar.
    det[c] = (x, y, rango, n) de los objetos pequeños en el marco de odometría."""
    (SALTO, ANCHO_MAX, EXT_ESTR, FONDO, R_MIN_OBJ, R_MAX_OBJ, TOL, L_MIN, GAP, CELDA, T_MEM, ROT_MEM, RH) = (
        cfg_f[0], cfg_f[1], cfg_f[2], cfg_f[3], cfg_f[4], cfg_f[5], cfg_f[6], cfg_f[7], cfg_f[8], cfg_f[9], cfg_f[10], cfg_f[11],
        cfg_f[12])
    R_EXCL = cfg_f[13]
    N_BINS_TOL, NH_MAX, N_APOYO, MEM_VEC, K_AISLA = cfg_i[0], cfg_i[1], cfg_i[2], cfg_i[3], cfg_i[4]
    n = r.shape[0]
    G = mem_t.shape[0]
    # miembros por cúmulo en orden de recorrido
    cnt = np.zeros(nc, np.int64)
    for i in range(n):
        if lab[i] >= 0:
            cnt[lab[i]] += 1
    start = np.zeros(nc + 1, np.int64)
    for c in range(nc):
        start[c + 1] = start[c] + cnt[c]
    mem = np.empty(start[nc], np.int64)
    fill = start[:nc].copy()
    for k in range(n):
        i = orden[k]
        c = lab[i]
        if c >= 0:
            mem[fill[c]] = i
            fill[c] += 1
    # puntos válidos (para el apoyo de rectas)
    vidx = np.empty(n, np.int64)
    nv = 0
    for i in range(n):
        if valid[i]:
            vidx[nv] = i
            nv += 1
    tbuf = np.empty(nv + sx.shape[0] + 1)
    wx = np.empty(nv + sx.shape[0])
    wy = np.empty(nv + sx.shape[0])
    for c in range(nc):
        a, b = start[c], start[c + 1]
        m = b - a
        # extensión (exacta hasta 24 puntos; caja envolvente si no)
        ext = 0.0
        if m <= 24:
            for u in range(a, b):
                for v in range(u + 1, b):
                    d = math.hypot(px[mem[u]] - px[mem[v]], py[mem[u]] - py[mem[v]])
                    if d > ext:
                        ext = d
        else:
            xmn, xmx, ymn, ymx = 1e9, -1e9, 1e9, -1e9
            for u in range(a, b):
                xmn = min(xmn, px[mem[u]])
                xmx = max(xmx, px[mem[u]])
                ymn = min(ymn, py[mem[u]])
                ymx = max(ymx, py[mem[u]])
            ext = math.hypot(xmx - xmn, ymx - ymn)
        if ext > EXT_ESTR:
            clase[c] = 0
            continue
        clase[c] = 4
        if ext > ANCHO_MAX:
            continue
        rc = 0.0
        rmn = 1e9
        for u in range(a, b):
            rc += r[mem[u]]
            rmn = min(rmn, r[mem[u]])
        rc /= m
        if rc < R_MIN_OBJ or rc > R_MAX_OBJ:
            continue
        half = math.asin(min(1.0, (ANCHO_MAX / 2.0) / max(rmn, 1e-6)))
        if m > int(math.ceil(2.0 * half / abs(da))) + 1 + N_BINS_TOL:
            continue
        aislado = True
        for side in range(2):
            paso = -1 if side == 0 else 1
            i0 = mem[a] if side == 0 else mem[b - 1]
            for kk in range(1, K_AISLA + 2):           # primer rayo válido a cada lado, saltando hasta K_AISLA pérdidas
                i1 = i0 + paso * kk
                if full:
                    j = i1 % n
                elif 0 <= i1 < n:
                    j = i1
                else:
                    break
                if valid[j]:
                    if R_MIN_OBJ <= r[j] < rc + FONDO:
                        aislado = False
                    break
        if not aislado:
            continue
        cx = 0.0
        cy = 0.0
        for u in range(a, b):
            cx += px[mem[u]]
            cy += py[mem[u]]
        cx /= m
        cy /= m
        # (c) estructura recordada
        hit = 0
        for u in range(a, b):
            ix = int(math.floor(px[mem[u]] / CELDA))
            iy = int(math.floor(py[mem[u]] / CELDA))
            ok = False
            for ddx in range(-MEM_VEC, MEM_VEC + 1):
                for ddy in range(-MEM_VEC, MEM_VEC + 1):
                    gx = (ix + ddx) % G
                    gy = (iy + ddy) % G
                    if t_s - mem_t[gx, gy] <= T_MEM and rot - mem_rot[gx, gy] <= ROT_MEM:
                        ok = True
            if ok:
                hit += 1
        if 2 * hit >= m:
            clase[c] = 2
            continue
        # (b) apoyo de recta: otros retornos de este barrido y de los N_PREV anteriores (marco de odometría)
        nw = 0
        R2 = (L_MIN + TOL) * (L_MIN + TOL)
        for q in range(nv):
            i = vidx[q]
            if lab[i] == c:
                continue
            dx = px[i] - cx
            dy = py[i] - cy
            if dx * dx + dy * dy <= R2:
                wx[nw] = px[i]
                wy[nw] = py[i]
                nw += 1
        R2x = R_EXCL * R_EXCL
        for q in range(sx.shape[0]):
            dx = sx[q] - cx
            dy = sy[q] - cy
            # los retornos de barridos anteriores a <= R_EXCL del candidato no lo apoyan: si no, un objeto que una vez se tomó por
            # estructura (sus puntos pasan al apoyo) se apoyaría en sí mismo para siempre (se vio con una cabeza a 0.5 m en simulación)
            if R2x < dx * dx + dy * dy <= R2 and nw < wx.shape[0]:
                wx[nw] = sx[q]
                wy[nw] = sy[q]
                nw += 1
        es_linea = False
        if nw >= N_APOYO:
            stride = max(1, nw // NH_MAX)
            for h in range(0, nw, stride):
                hx = wx[h] - cx
                hy = wy[h] - cy
                L = math.hypot(hx, hy)
                if L < 0.03:
                    continue
                hx /= L
                hy /= L
                propio = True
                for u in range(a, b):
                    if abs(hx * (py[mem[u]] - cy) - hy * (px[mem[u]] - cx)) > TOL:
                        propio = False
                        break
                if not propio:
                    continue
                k = 0
                for q in range(nw):
                    dx = wx[q] - cx
                    dy = wy[q] - cy
                    if abs(hx * dy - hy * dx) <= TOL:
                        tbuf[k] = hx * dx + hy * dy
                        k += 1
                if k < N_APOYO:
                    continue
                ts = np.sort(tbuf[:k])
                hi = 0.0
                for q in range(k):
                    if ts[q] > 0.0:
                        if ts[q] - hi <= GAP:
                            hi = ts[q]
                        else:
                            break
                lo = 0.0
                for q in range(k - 1, -1, -1):
                    if ts[q] < 0.0:
                        if lo - ts[q] <= GAP:
                            lo = ts[q]
                        else:
                            break
                if hi - lo >= L_MIN:
                    es_linea = True
                    break
        if es_linea:
            clase[c] = 1
            continue
        clase[c] = 3
        ux = cx - ox
        uy = cy - oy
        un = math.hypot(ux, uy)
        det[c, 0] = cx + RH * ux / max(un, 1e-9)
        det[c, 1] = cy + RH * uy / max(un, 1e-9)
        det[c, 2] = rc + RH
        det[c, 3] = m
    # marcar estructura (a) y (b) en la rejilla
    for c in range(nc):
        if clase[c] == 0 or clase[c] == 1:
            for u in range(start[c], start[c + 1]):
                i = mem[u]
                gx = int(math.floor(px[i] / CELDA)) % G
                gy = int(math.floor(py[i] / CELDA)) % G
                mem_t[gx, gy] = t_s
                mem_rot[gx, gy] = rot


@nb.njit(cache=True)
def sectores(xs, ys, rsect):
    """ρ_k: mínimo de los rangos en 36 sectores de 10° centrados en k·10° (marco del robot)."""
    out = np.full(K_SECT, rsect)
    w = 2.0 * math.pi / K_SECT
    for i in range(xs.shape[0]):
        d = math.hypot(xs[i], ys[i])
        if d >= rsect:
            continue
        k = int(math.floor(math.atan2(ys[i], xs[i]) / w + 0.5)) % K_SECT
        if d < out[k]:
            out[k] = d
    return out


# ---------------------------------------------------------------- rastreador
class Pista:
    __slots__ = ('id', 'x', 'y', 'vx', 'vy', 'pp', 'pv', 'vv', 't', 't_det', 'hits', 'n_barr', 'conf', 'movil', 'ax', 'ay',
                 't_vel', 'src', 't0', 'n_det', 't_mov', 'hist', 'rot_a', 'r_sum', 'r_n', 't_apoyo', 'xm', 'ym')

    def __init__(self, pid, x, y, t, sig2, v0sig):
        self.id = pid
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0
        self.pp, self.pv, self.vv = sig2, 0.0, v0sig * v0sig
        self.t = t
        self.t_det = t
        self.t0 = t
        self.hits = 1                 # bits de los últimos barridos (bit 0 = el más reciente)
        self.n_barr = 1
        self.n_det = 1
        self.conf = False
        self.movil = False
        self.ax, self.ay = x, y
        self.t_vel = None
        self.t_mov = None
        self.hist = [(t, x, y)]       # posiciones filtradas tras cada detección (para la velocidad suavizada)
        self.src = {}
        self.rot_a = 0.0              # giro propio acumulado (odometría) al fijar el ancla
        self.r_sum, self.r_n = 0.0, 0 # rango acumulado desde el ancla (para el umbral compensado por el giro propio)
        self.t_apoyo = -1e9           # [R2] último barrido en que la mantuvo el apoyo de estructura
        self.xm, self.ym = x, y       # [R2] posición filtrada tras la última detección o apoyo

    def vel_suave(self, ventana=1.0):
        """velocidad media en la última ventana (desplazamiento filtrado / tiempo); la del filtro si aún no hay ventana."""
        t1, x1, y1 = self.hist[-1]
        for (t0, x0, y0) in self.hist:
            if t1 - t0 <= ventana + 1e-9:
                break
        if t1 - t0 < 0.5 * ventana:
            return self.vx, self.vy
        return (x1 - x0) / (t1 - t0), (y1 - y0) / (t1 - t0)

    def predecir(self, t, q):
        dt = t - self.t
        if dt <= 0.0:
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        q2 = q * q
        pp = self.pp + 2.0 * dt * self.pv + dt * dt * self.vv + q2 * dt ** 4 / 4.0
        pv = self.pv + dt * self.vv + q2 * dt ** 3 / 2.0
        vv = self.vv + q2 * dt * dt
        self.pp, self.pv, self.vv = pp, pv, vv
        self.t = t

    def actualizar(self, zx, zy, sig2):
        S = self.pp + sig2
        kp, kv = self.pp / S, self.pv / S
        ex, ey = zx - self.x, zy - self.y
        self.x += kp * ex
        self.y += kp * ey
        self.vx += kv * ex
        self.vy += kv * ey
        pp, pv, vv = self.pp, self.pv, self.vv
        self.pp = (1.0 - kp) * pp
        self.pv = (1.0 - kp) * pv
        self.vv = vv - kv * pv

    def fuente(self):
        if not self.src:
            return None
        return max(self.src.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def sig_med(d):
    """desviación de la medición de un centro de cabeza (como detector_lidar.meas_sigma)."""
    return max(0.02, 0.01 * d)


class Percepcion:
    """percepción de UN robot. T_BL: láser -> base (x, y, yaw)."""

    def __init__(self, cfg=CFG, T_BL=(0.0, 0.0, 0.0)):
        self.c = cfg
        self.estr = ESTR             # [R2] fijado al crear (las pruebas pueden cambiarlo en la instancia)
        self.T_BL = tuple(float(v) for v in T_BL)
        self.mem_t = np.full((G_MEM, G_MEM), -1e9)
        self.mem_rot = np.zeros((G_MEM, G_MEM))
        self.rot = 0.0
        self.th_prev = None
        self.pistas = []
        self.next_id = 0
        self.n_barridos = 0
        self.ult = None              # último barrido: dict(t, px, py, estructura(bool), fuente)
        self.prev = None
        self._t_scan, self._rot_scan, self._w_prop, self._o_scan = None, 0.0, 0.0, (0.0, 0.0)
        self.apoyo = []              # retornos (no objeto pequeño) de los N_PREV barridos anteriores, marco de odometría
        self.dets = []             # detecciones del último barrido: (x, y, rango, n, fuente) en odometría
        self._cf = np.array([cfg.SALTO, cfg.ANCHO_MAX, cfg.EXT_ESTR, cfg.FONDO, cfg.R_MIN_OBJ, cfg.R_MAX_OBJ, cfg.TOL_LINEA, cfg.L_MIN,
                             cfg.GAP, cfg.CELDA, cfg.T_MEM, cfg.ROT_MEM, PR.R_H, cfg.R_EXCL])
        self._ci = np.array([cfg.N_BINS_TOL, cfg.NH_MAX, cfg.N_APOYO, cfg.MEM_VEC, cfg.K_AISLA], np.int64)

    def _giro(self, th):
        if self.th_prev is not None:
            self.rot += abs(wrap(th - self.th_prev))
        self.th_prev = th

    # -- un barrido --------------------------------------------------------------------------------------------
    def barrido(self, t_s, ranges, a0, da, poses_rayos, fuente=None):
        """procesa un barrido con sello t_s. poses_rayos: (3,) pose de odometría común o (n, 3) una por rayo."""
        c = self.c
        r = np.asarray(ranges, float)
        n = r.shape[0]
        P = np.asarray(poses_rayos, float)
        if P.ndim == 1:
            P = np.broadcast_to(P, (n, 3))
        self._giro(float(P[n // 2, 2]))
        valid = np.isfinite(r) & (r >= PR.R_MIN_LIDAR) & (r <= PR.R_MAX_LIDAR)
        rr = np.where(valid, r, 0.0)
        a = a0 + np.arange(n) * da + self.T_BL[2]
        lx = self.T_BL[0] + rr * np.cos(a)
        ly = self.T_BL[1] + rr * np.sin(a)
        cth, sth = np.cos(P[:, 2]), np.sin(P[:, 2])
        px = P[:, 0] + cth * lx - sth * ly
        py = P[:, 1] + sth * lx + cth * ly
        full = abs(abs(n * da) - 2.0 * math.pi) < 2.0 * abs(da) + 1e-6
        lab, orden, nc = _cumulos(r, valid, c.SALTO, full, c.K_HUECO, c.SALTO_HUECO)
        clase = np.zeros(nc, np.int64)
        det = np.zeros((nc, 4))
        o = P[n // 2]
        ox = o[0] + math.cos(o[2]) * self.T_BL[0] - math.sin(o[2]) * self.T_BL[1]
        oy = o[1] + math.sin(o[2]) * self.T_BL[0] + math.cos(o[2]) * self.T_BL[1]
        if self.apoyo:
            sx = np.concatenate([q[0] for q in self.apoyo])
            sy = np.concatenate([q[1] for q in self.apoyo])
        else:
            sx = sy = np.zeros(0)
        _clasificar(r, valid, px, py, ox, oy, a0, da, full, lab, orden, nc, self.mem_t, self.mem_rot, float(t_s), self.rot, self._cf,
                    self._ci, clase, det, sx, sy)
        pequeno = np.zeros(n, bool)
        dets = []
        if c.PEGADO > 0:
            ex = valid.copy()
            for k in np.nonzero(clase == 3)[0]:
                ex &= lab != k
            sxe, sye = px[ex], py[ex]
        for k in np.nonzero(clase == 3)[0]:
            if c.PEGADO > 0 and self._pegado(det[k, 0], det[k, 1], sxe, sye, float(t_s)):
                clase[k] = 1                        # fase 1b 5a: pegado a estructura -> estructura
                continue
            src = -1
            if fuente is not None:
                f = np.asarray(fuente)[lab == k]
                f = f[(f >= 1000) & (f < 2000)]
                if f.size * 2 > (lab == k).sum():
                    src = int(np.bincount(f - 1000).argmax())
            dets.append([det[k, 0], det[k, 1], det[k, 2], det[k, 3], src])
            pequeno |= lab == k
        dets = self._fusionar(dets)
        self.dets = dets
        self.prev = self.ult
        self.ult = dict(t=float(t_s), px=px[valid], py=py[valid], estr=~pequeno[valid], lab=lab, clase=clase, valid=valid,
                        pxa=px, pya=py)
        if c.N_PREV > 0:                                  # apoyo para los siguientes: sólo retornos que NO son objeto pequeño
            e = valid & ~pequeno
            self.apoyo.append((px[e].copy(), py[e].copy()))
            if len(self.apoyo) > c.N_PREV:
                self.apoyo.pop(0)
        dt_s = float(t_s) - self._t_scan if self._t_scan is not None else 0.0
        self._w_prop = (self.rot - self._rot_scan) / dt_s if dt_s > 1e-6 else 0.0
        self._t_scan, self._rot_scan = float(t_s), self.rot
        self._o_scan = (ox, oy)
        self._rastrear(float(t_s), dets)
        if self.estr == 'r2':
            ok = valid & ~pequeno & (lab >= 0)
            ok[ok] = clase[lab[ok]] != 0
            self._mantener_con_estructura(float(t_s), px[ok], py[ok], ox, oy)
        self.n_barridos += 1

    def _mantener_con_estructura(self, t, ex, ey, ox, oy):
        """[R2] pistas confirmadas sin detección en este barrido (t) con apoyo de retornos de estructura (ex, ey: no objeto pequeño,
        de cúmulos que no son de clase (a), marco de odometría): ver el docstring del módulo."""
        if ex.size < N_APOYO_PISTA:
            return
        d2 = D_APOYO_PISTA * D_APOYO_PISTA
        for p in self.pistas:
            if not p.conf or p.t_det == t:
                continue
            mejor = None
            for (x0, y0) in ((p.x, p.y), (p.xm, p.ym)):
                m = (ex - x0) ** 2 + (ey - y0) ** 2 <= d2
                n = int(m.sum())
                if n >= N_APOYO_PISTA and (mejor is None or n > mejor[0]):
                    mejor = (n, m)
            if mejor is None:
                continue
            m = mejor[1]
            cx, cy = float(ex[m].mean()), float(ey[m].mean())
            ux, uy = cx - ox, cy - oy
            un = max(math.hypot(ux, uy), 1e-9)
            p.x, p.y = cx + PR.R_H * ux / un, cy + PR.R_H * uy / un
            p.xm, p.ym = p.x, p.y
            p.vx, p.vy = 0.0, 0.0
            p.movil, p.t_mov, p.t_vel = False, None, None
            p.ax, p.ay = p.x, p.y
            p.rot_a, p.r_sum, p.r_n = self.rot, 0.0, 0
            p.t_apoyo = t

    def _pegado(self, x, y, sxe, sye, t_s):
        """¿el centro (x, y) queda a <= PEGADO de estructura actual o recordada, sin ser una pista móvil? (fase 1b, paso 5a: la
        cabeza de un robot real no puede estar a menos de R_B − R_H ≈ 0.19 m de una pared o de la cara de un cubo)."""
        c = self.c
        for p in self.pistas:
            if p.movil and math.hypot(p.x + p.vx * (t_s - p.t) - x, p.y + p.vy * (t_s - p.t) - y) <= c.GATE:
                return False
        if sxe.size and np.min((sxe - x) ** 2 + (sye - y) ** 2) <= c.PEGADO ** 2:
            return True
        r = int(math.ceil(c.PEGADO / c.CELDA))
        ix, iy = int(math.floor(x / c.CELDA)), int(math.floor(y / c.CELDA))
        G = self.mem_t.shape[0]
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if math.hypot(a * c.CELDA, b * c.CELDA) > c.PEGADO + c.CELDA:
                    continue
                gx, gy = (ix + a) % G, (iy + b) % G
                if t_s - self.mem_t[gx, gy] <= c.T_MEM and self.rot - self.mem_rot[gx, gy] <= c.ROT_MEM:
                    return True
        return False

    def _fusionar(self, dets):
        out = []
        for d in sorted(dets, key=lambda x: -x[3]):
            for o in out:
                if math.hypot(d[0] - o[0], d[1] - o[1]) < self.c.FUSION:
                    nn = o[3] + d[3]
                    o[0] = (o[0] * o[3] + d[0] * d[3]) / nn
                    o[1] = (o[1] * o[3] + d[1] * d[3]) / nn
                    o[3] = nn
                    break
            else:
                out.append(list(d))
        return out

    def _rastrear(self, t, dets):
        c = self.c
        for p in self.pistas:
            p.predecir(t, c.Q_ACC)
            p.hits = (p.hits << 1) & 0xFFFF
            p.n_barr += 1
        pares = []
        for di, d in enumerate(dets):
            for pi, p in enumerate(self.pistas):
                e = math.hypot(d[0] - p.x, d[1] - p.y)
                if e <= c.GATE:
                    pares.append((e, di, pi))
        pares.sort()
        ud, up = set(), set()
        for e, di, pi in pares:
            if di in ud or pi in up:
                continue
            ud.add(di)
            up.add(pi)
            p, d = self.pistas[pi], dets[di]
            p.actualizar(d[0], d[1], sig_med(d[2]) ** 2)
            p.t_det = t
            p.hist.append((t, p.x, p.y))
            if len(p.hist) > 16:
                p.hist.pop(0)
            p.hits |= 1
            p.n_det += 1
            p.xm, p.ym = p.x, p.y
            p.src[d[4]] = p.src.get(d[4], 0) + 1
        for di, d in enumerate(dets):
            if di in ud:
                continue
            p = Pista(self.next_id, d[0], d[1], t, sig_med(d[2]) ** 2, c.V0_SIG)
            p.src[d[4]] = 1
            self.next_id += 1
            self.pistas.append(p)
        mask = (1 << c.W_CONF) - 1
        for p in self.pistas:
            if not p.conf and bin(p.hits & mask).count('1') >= c.N_CONF:
                p.conf = True
                p.ax, p.ay = p.x, p.y
                p.rot_a, p.r_sum, p.r_n = self.rot, 0.0, 0
            if p.conf and p.t_det == t:
                rng_p = math.hypot(p.x - self._o_scan[0], p.y - self._o_scan[1])
                p.r_sum += rng_p
                p.r_n += 1
                r_med = p.r_sum / p.r_n
                # evidencia de movimiento: desplazamiento > D_MOV desde el ancla (el ancla avanza con cada evidencia) o rapidez
                # estimada > V_MOV sostenida T_VMOV. La bandera dura T_MOV_HOLD tras la última evidencia (no se enclava para siempre:
                # un fantasma estático que saltó una vez vuelve a estático; un robot que se detiene pasa a disco estático).
                if math.hypot(p.x - p.ax, p.y - p.ay) > c.D_MOV + c.K_GIRO * r_med * (self.rot - p.rot_a):
                    p.t_mov = t
                    p.ax, p.ay = p.x, p.y
                    p.rot_a, p.r_sum, p.r_n = self.rot, 0.0, 0
                sp = math.hypot(p.vx, p.vy)
                if sp > c.V_MOV + c.K_GIRO_V * rng_p * abs(self._w_prop):
                    if p.t_vel is None:
                        p.t_vel = t
                    elif t - p.t_vel >= c.T_VMOV:
                        p.t_mov = t
                else:
                    p.t_vel = None
            p.movil = p.t_mov is not None and t - p.t_mov <= c.T_MOV_HOLD
        if self.estr == 'r2':
            self.pistas = [p for p in self.pistas if t - max(p.t_det, p.t_apoyo) <= c.T_KEEP]
        else:
            self.pistas = [p for p in self.pistas if t - p.t_det <= c.T_KEEP]

    # -- salida por tick ---------------------------------------------------------------------------------------
    def salida(self, t, odom):
        """estado egocéntrico en t con la pose de odometría de ahora (x, y, θ)."""
        c = self.c
        self._giro(float(odom[2]))
        ct, st = math.cos(odom[2]), math.sin(odom[2])

        def a_robot(x, y):
            dx, dy = x - odom[0], y - odom[1]
            return ct * dx + st * dy, -st * dx + ct * dy
        out = dict(sectores=np.full(K_SECT, c.R_SECT), sectores_prev=np.full(K_SECT, c.R_SECT), estructura=np.zeros((0, 2)),
                   pistas=[], tentativas=[], t_barrido=None)
        for key, sc in (('sectores', self.ult), ('sectores_prev', self.prev)):
            if sc is None:
                continue
            xs, ys = a_robot(sc['px'], sc['py'])
            out[key] = sectores(xs, ys, c.R_SECT)
            if key == 'sectores':
                e = sc['estr']
                ex, ey = xs[e], ys[e]
                k = (ex * ex + ey * ey) <= c.R_ESTR_MAX ** 2
                out['estructura'] = np.stack([ex[k], ey[k]], 1)
                out['t_barrido'] = sc['t']
        for p in self.pistas:
            dt = min(max(0.0, t - p.t), c.T_EXTRAP)        # DECISIÓN: no extrapolar más de T_EXTRAP con una velocidad vieja
            if p.movil:
                x, y, vx, vy = p.x + p.vx * dt, p.y + p.vy * dt, p.vx, p.vy
            else:
                x, y, vx, vy = p.x, p.y, 0.0, 0.0
            rx, ry = a_robot(x, y)
            rvx, rvy = ct * vx + st * vy, -st * vx + ct * vy
            sx, sy = p.vel_suave() if p.movil else (0.0, 0.0)
            nb_ = min(p.n_barr, 10)
            frac = bin(p.hits & ((1 << nb_) - 1)).count('1') / nb_
            d = dict(id=p.id, x=rx, y=ry, vx=rvx, vy=rvy, vxs=ct * sx + st * sy, vys=-st * sx + ct * sy, edad=t - p.t_det, frac=frac,
                     movil=p.movil, conf=p.conf, _src=p.fuente(), dt_ext=dt if p.movil else 0.0, t_med=t - p.t)
            if p.conf:
                out['pistas'].append(d)
            elif t - p.t_det <= c.T_TENT:
                out['tentativas'].append(d)
        out['pistas'].sort(key=lambda d: d['x'] * d['x'] + d['y'] * d['y'])
        return out
