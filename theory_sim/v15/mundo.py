"""V13: arena, escenas y LIDAR simulado (ESPEC §3).

Arena 4×4 m centrada, paredes como segmentos; 0–8 cubos de 0.6 × 0.4 m apoyados en las paredes (0.6 a lo largo de la pared, 0.4 hacia
dentro, como en el mapa reconstruido del 11-nov), sin solaparse; sus tres caras expuestas son segmentos.

LIDAR (numba, sin trabajo de Python por rayo): 360 rayos contra segmentos y discos (cabezas de radio R_H y transitorios).
- Retorno de estructura con probabilidad p_w por segmento y episodio; las pérdidas van en RACHAS angulares: una variable latente
  gaussiana AR(1) a lo largo del índice de rayo, z_i = ρ z_{i−1} + √(1−ρ²) ε, ρ = exp(−1/ℓ), y el rayo se pierde si Φ(z_i) > p_w. La
  marginal por rayo es exactamente 1 − p_w y la longitud de correlación es ℓ rayos (ℓ ∈ U[3, 8] por robot y episodio; la media de
  las rachas de pérdida resultante depende de p_w y queda entre ~2 y ~8 rayos: se mide en las pruebas).
- Cabezas: visibles en el barrido con probabilidad p_det(d; clase) (la decide quien llama, por barrido); una cabeza no visible no
  intercepta el rayo. Una pérdida de estructura no deja pasar el rayo (no hay retorno).
- Ruido de rango N(0, 2 mm). Sin retorno -> inf.
SIMPLIFICACIÓN S1 [esp]: el barrido es instantáneo en su sello; el error residual de la desrotación se modela con un ruido angular por
barrido N(0, (0.02·|ω|)²) rad, que aplica quien llama (`barrido`).
"""
import math
from dataclasses import dataclass, field

import numba as nb
import numpy as np

from v15 import params as PR

FAMILIAS = ('frontal', 'cruce', 'angulo', 'intercambio', 'circulo')


# ---------------------------------------------------------------- trazado de rayos
@nb.njit(cache=True)
def _phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


@nb.njit(cache=True)
def trazar(ox, oy, oth, a0, da, nr, segs, discos, rmax, out_r, out_id):
    """rango e id del primer impacto de cada rayo. id: índice de segmento [0, M) o M + índice de disco; −1 sin impacto."""
    M = segs.shape[0]
    K = discos.shape[0]
    for i in range(nr):
        a = oth + a0 + i * da
        dx, dy = math.cos(a), math.sin(a)
        best = rmax
        bid = -1
        for m in range(M):
            x1, y1, x2, y2 = segs[m, 0], segs[m, 1], segs[m, 2], segs[m, 3]
            ex, ey = x2 - x1, y2 - y1
            den = dx * ey - dy * ex
            if abs(den) < 1e-12:
                continue
            wx, wy = x1 - ox, y1 - oy
            t = (wx * ey - wy * ex) / den
            if t <= 1e-6 or t >= best:
                continue
            u = (wx * dy - wy * dx) / den
            if u < 0.0 or u > 1.0:
                continue
            best = t
            bid = m
        for k in range(K):
            cx, cy, r = discos[k, 0] - ox, discos[k, 1] - oy, discos[k, 2]
            b = cx * dx + cy * dy
            if b <= 0.0:
                continue
            c2 = cx * cx + cy * cy - r * r
            disc = b * b - c2
            if disc < 0.0:
                continue
            t = b - math.sqrt(disc)
            if t <= 1e-6 or t >= best:
                continue
            best = t
            bid = M + k
        out_r[i] = best
        out_id[i] = bid


@nb.njit(cache=True)
def perdidas(out_r, out_id, M, p_w, rho, z0, eps, ruido, sig_r, r_min):
    """aplica las pérdidas en racha a los impactos de estructura y el ruido de rango; inf donde no hay retorno."""
    nr = out_r.shape[0]
    z = z0
    s = math.sqrt(1.0 - rho * rho)
    for i in range(nr):
        z = rho * z + s * eps[i]
        k = out_id[i]
        if k < 0:
            out_r[i] = np.inf
            continue
        if k < M and _phi(z) > p_w[k]:
            out_r[i] = np.inf
            out_id[i] = -1
            continue
        r = out_r[i] + sig_r * ruido[i]
        if r < r_min:
            out_r[i] = np.inf
            out_id[i] = -1
        else:
            out_r[i] = r


# ---------------------------------------------------------------- geometría de la escena
@nb.njit(cache=True)
def dist_segs(px, py, segs):
    """distancia mínima del punto a los segmentos."""
    best = 1e9
    for m in range(segs.shape[0]):
        x1, y1, x2, y2 = segs[m, 0], segs[m, 1], segs[m, 2], segs[m, 3]
        ex, ey = x2 - x1, y2 - y1
        L2 = ex * ex + ey * ey
        t = 0.0 if L2 < 1e-12 else ((px - x1) * ex + (py - y1) * ey) / L2
        t = min(1.0, max(0.0, t))
        d = math.hypot(px - x1 - t * ex, py - y1 - t * ey)
        if d < best:
            best = d
    return best


def dist_segs_vec(W, segs):
    """[v15] distancia mínima de cada punto W (K, 2) a los segmentos (vectorizado)."""
    W = np.asarray(W, float).reshape(-1, 2)
    if not len(W) or not len(segs):
        return np.full(len(W), np.inf)
    x1, y1, x2, y2 = (segs[:, k][None, :] for k in range(4))
    ex, ey = x2 - x1, y2 - y1
    L2 = np.maximum(ex * ex + ey * ey, 1e-12)
    px, py = W[:, 0:1], W[:, 1:2]
    t = np.clip(((px - x1) * ex + (py - y1) * ey) / L2, 0.0, 1.0)
    return np.min(np.hypot(px - x1 - t * ex, py - y1 - t * ey), axis=1)


@dataclass
class Escena:
    paredes: list                     # [(x1, y1, x2, y2)]
    cubos: list                       # [(xmin, ymin, xmax, ymax)]
    inicios: np.ndarray               # (N, 3) poses verdaderas iniciales de los agentes
    metas: np.ndarray                 # (N, 2)
    quietos: np.ndarray               # (Q, 3) robots quietos (meta = inicio)
    familia: str
    lim: tuple = (-2.0, 2.0, -2.0, 2.0)
    segs: np.ndarray = field(default=None)

    def __post_init__(self):
        S = list(self.paredes)
        for (x0, y0, x1, y1) in self.cubos:
            S += _caras_cubo(x0, y0, x1, y1, self.lim)
        self.segs = np.array(S, float).reshape(-1, 4)

    def dentro_de_cubo(self, x, y, m=0.0):
        return any(x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m for (x0, y0, x1, y1) in self.cubos)

    def holgura_estructura(self, x, y):
        """distancia del centro a la estructura (negativa si cae dentro de un cubo o fuera de la arena)."""
        d = dist_segs(x, y, self.segs)
        xa, xb, ya, yb = self.lim
        if self.dentro_de_cubo(x, y) or not (xa < x < xb and ya < y < yb):
            return -d
        return d


def _caras_cubo(x0, y0, x1, y1, lim):
    """caras del rectángulo que no están sobre una pared."""
    xa, xb, ya, yb = lim
    e = 1e-6
    caras = []
    if abs(y0 - ya) > e:
        caras.append((x0, y0, x1, y0))
    if abs(y1 - yb) > e:
        caras.append((x0, y1, x1, y1))
    if abs(x0 - xa) > e:
        caras.append((x0, y0, x0, y1))
    if abs(x1 - xb) > e:
        caras.append((x1, y0, x1, y1))
    return caras


def _paredes(lim):
    xa, xb, ya, yb = lim
    return [(xa, ya, xb, ya), (xb, ya, xb, yb), (xb, yb, xa, yb), (xa, yb, xa, ya)]


def _cubos(rng, n, lim):
    """n cubos sobre paredes al azar, sin solaparse (rechazo)."""
    xa, xb, ya, yb = lim
    out = []
    L, F = PR.CUBO_LARGO, PR.CUBO_FONDO
    for _ in range(200 * max(n, 1)):
        if len(out) >= n:
            break
        w = int(rng.integers(4))
        if w in (0, 1):                                   # sur / norte: a lo largo de x
            c = float(rng.uniform(xa + L / 2, xb - L / 2))
            r = (c - L / 2, ya, c + L / 2, ya + F) if w == 0 else (c - L / 2, yb - F, c + L / 2, yb)
        else:                                             # oeste / este: a lo largo de y
            c = float(rng.uniform(ya + L / 2, yb - L / 2))
            r = (xa, c - L / 2, xa + F, c + L / 2) if w == 2 else (xb - F, c - L / 2, xb, c + L / 2)
        if any(not (r[2] <= o[0] or o[2] <= r[0] or r[3] <= o[1] or o[3] <= r[1]) for o in out):
            continue
        out.append(r)
    return out


def _ok_punto(esc_tmp, p, otros):
    if esc_tmp.holgura_estructura(p[0], p[1]) < PR.MARGEN_ESTRUCTURA:
        return False
    return all(math.hypot(p[0] - o[0], p[1] - o[1]) >= PR.SEP_INICIOS for o in otros)


FORMACIONES_GUI = ('intercambio', 'frontal', 'cruce', 'rotacion', 'convoy')
LIM_ARENA = (-1.97, 1.97, -1.97, 1.97)          # arena real (3.94 × 3.94 m entre paredes)
P_GUI = 0.5


def formacion_gui(nombre, n, R=1.5, sep=0.8):
    """[v15, S2R-6] geometría de terminal_GUI/js/experimento.js: [(x, y, θ) inicio], [(x, y) meta] (arena centrada)."""
    def circulo(n):
        return [(R * math.cos(math.pi + 2 * math.pi * i / n), R * math.sin(math.pi + 2 * math.pi * i / n), math.pi + 2 * math.pi * i / n)
                for i in range(n)]
    if nombre == 'intercambio':
        c = circulo(n)
        return [(x, y, a + math.pi) for x, y, a in c], [(-x, -y) for x, y, _ in c]
    if nombre == 'frontal':
        ini, met = [], []
        for i in range(n):
            izq = i % 2 == 0
            k = (n + 1) // 2 if izq else n // 2
            y = (i // 2 - (k - 1) / 2) * sep
            ini.append((-R, y, 0.0) if izq else (R, y, math.pi))
            met.append((R, y) if izq else (-R, y))
        return ini, met
    if nombre == 'cruce':
        L = [(-R, 0.0), (0.0, -R), (R, 0.0), (0.0, R)][:n]
        return [(x, y, math.atan2(-y, -x)) for x, y in L], [(-x, -y) for x, y in L]
    if nombre == 'rotacion':
        c = circulo(n)
        ini, met = [], []
        for i in range(n):
            q = c[(i + 1) % n]
            ini.append((c[i][0], c[i][1], math.atan2(q[1] - c[i][1], q[0] - c[i][0])))
            met.append((q[0], q[1]))
        return ini, met
    if nombre == 'convoy':
        xs = [-1.6 + 0.5 * (n - 1 - i) for i in range(n)]
        return [(x, 0.0, 0.0) for x in xs], [(x + 3.2 - 0.5 * (n - 1), 0.0) for x in xs]
    raise ValueError(nombre)


def escena_gui(rng, N=None, nombre=None, n_cubos=None, p_quieto=0.3):
    """[v15, S2R-6] formación de la GUI con rotación global U(−π, π), escala R/1.5 con R ~ U[1.1, 1.55], ruido ±0.08 m y ±15°; 0–3 cubos
    sobre las paredes de la arena real; robot muerto (no está en el mapa) con p = p_quieto en el centro ±0.6 m."""
    if N is None:
        u = rng.random()
        N = 2 if u < 0.4 else (3 if u < 0.75 else 4)
    nombre = nombre or FORMACIONES_GUI[int(rng.integers(len(FORMACIONES_GUI)))]
    lim = LIM_ARENA
    for _ in range(500):
        nc = int(rng.integers(0, 4)) if n_cubos is None else n_cubos
        cubos = _cubos(rng, nc, lim)
        tmp = Escena(_paredes(lim), cubos, np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), 'gui_' + nombre, lim)
        f = float(rng.uniform(1.1, 1.55)) / 1.5
        phi = float(rng.uniform(-math.pi, math.pi))
        c, sn = math.cos(phi), math.sin(phi)
        ini0, met0 = formacion_gui(nombre, N)
        ini, met = [], []
        for (x, y, th), (gx, gy) in zip(ini0, met0):
            e = rng.uniform(-0.08, 0.08, size=4)
            x, y, gx, gy = f * x + e[0], f * y + e[1], f * gx + e[2], f * gy + e[3]
            ini.append((c * x - sn * y, sn * x + c * y, th + phi + math.radians(float(rng.uniform(-15, 15)))))
            met.append((c * gx - sn * gy, sn * gx + c * gy))
        quietos = [tuple(rng.uniform(-0.6, 0.6, size=2))] if rng.random() < p_quieto else []
        ok = all(tmp.holgura_estructura(p[0], p[1]) >= PR.R_B + 0.05 for p in list(ini) + list(met) + quietos)
        pts = [p[:2] for p in ini]
        ok &= all(math.hypot(a[0] - b[0], a[1] - b[1]) >= 0.45 for k, a in enumerate(pts) for b in pts[:k])
        ok &= all(math.hypot(a[0] - b[0], a[1] - b[1]) >= 0.45 for k, a in enumerate(met) for b in met[:k])
        ok &= all(math.hypot(q[0] - p[0], q[1] - p[1]) >= 0.6 for q in quietos for p in pts + met)
        if not ok:
            continue
        qs = np.array([[q[0], q[1], float(rng.uniform(-math.pi, math.pi))] for q in quietos]).reshape(-1, 3)
        return Escena(_paredes(lim), cubos, np.array(ini, float), np.array(met, float), qs, 'gui_' + nombre, lim)
    raise RuntimeError('no se pudo generar la escena gui %s ×%d' % (nombre, N))


def generar_escena(rng, N=None, familia=None, n_cubos=None, p_quieto=0.3, lim=(-2.0, 2.0, -2.0, 2.0)):
    """escena aleatoria (ESPEC §3). N ∈ {2, 3, 4} con p = 0.5/0.25/0.25; N = 2: frontal, cruce, ángulo o intercambio; N ≥ 3: círculo.
    [v15] con familia None: p = P_GUI de formación de la GUI (escena_gui), si no, lo de V14; familia 'gui' o 'gui_<nombre>' fuerza la GUI."""
    if familia is None and N is None:
        if rng.random() < P_GUI:
            return escena_gui(rng, None, None, n_cubos, p_quieto)
    if familia is not None and familia.startswith('gui'):
        return escena_gui(rng, N, familia[4:] or None, n_cubos, p_quieto)
    if N is None:
        u = rng.random()
        N = 2 if u < 0.5 else (3 if u < 0.75 else 4)
    if familia is None:
        familia = 'circulo' if N >= 3 else ('frontal', 'cruce', 'angulo', 'intercambio')[int(rng.integers(4))]
    if familia == 'circulo' and N < 3:
        raise ValueError('círculo exige N >= 3')
    if familia != 'circulo' and N != 2:
        raise ValueError('%s es una escena de 2 robots' % familia)
    for _ in range(500):
        nc = int(rng.integers(0, 9)) if n_cubos is None else n_cubos
        cubos = _cubos(rng, nc, lim)
        tmp = Escena(_paredes(lim), cubos, np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), familia, lim)
        c = rng.uniform(-0.3, 0.3, size=2)
        quietos = []
        if familia in ('frontal', 'intercambio', 'cruce', 'angulo'):
            L = float(rng.uniform(2.0, 3.0))
            phi = float(rng.uniform(-math.pi, math.pi))
            u = np.array([math.cos(phi), math.sin(phi)])
            n = np.array([-u[1], u[0]])
            if familia in ('frontal', 'intercambio'):
                off = float(rng.uniform(-0.1, 0.1))
                A, Bp = c - L / 2 * u, c + L / 2 * u
                ini = [A, Bp + off * n]
                met = [Bp, A + off * n]
                if familia == 'intercambio':
                    quietos.append(c + float(rng.uniform(-0.15, 0.15)) * n)
            else:
                ang = math.pi / 2 if familia == 'cruce' else float(rng.uniform(math.radians(45), math.radians(135)))
                u2 = np.array([math.cos(phi + ang), math.sin(phi + ang)])
                ini = [c - L / 2 * u, c - L / 2 * u2]
                met = [c + L / 2 * u, c + L / 2 * u2]
        else:
            Rc = float(rng.uniform(0.9, 1.3))
            phi = float(rng.uniform(-math.pi, math.pi))
            ini, met = [], []
            for k in range(N):
                a = phi + 2 * math.pi * k / N
                p = c + Rc * np.array([math.cos(a), math.sin(a)])
                ini.append(p)
                met.append(2 * c - p)
        if familia != 'intercambio' and rng.random() < p_quieto:
            quietos.append(rng.uniform(-1.4, 1.4, size=2))
        pts_ok = True
        for k, p in enumerate(ini):
            pts_ok &= _ok_punto(tmp, p, ini[:k])
        for k, p in enumerate(met):
            pts_ok &= _ok_punto(tmp, p, met[:k])
        for qp in quietos:
            pts_ok &= _ok_punto(tmp, qp, list(ini) + list(met))
        if not pts_ok:
            continue
        inis = np.array([[p[0], p[1], math.atan2(g[1] - p[1], g[0] - p[0])] for p, g in zip(ini, met)])
        qs = np.array([[q[0], q[1], float(rng.uniform(-math.pi, math.pi))] for q in quietos]).reshape(-1, 3)
        return Escena(_paredes(lim), cubos, inis, np.array(met, float), qs, familia, lim)
    raise RuntimeError('no se pudo generar la escena')


# escena del 2026-11-11 (par_ot_213317): paredes y cubos medidos con el mapa LIDAR + OptiTrack (diag_v13/mapa.py; findings §37.2)
LIM_11NOV = (-2.04, 1.98, -1.92, 2.06)
CUBOS_11NOV = [(-0.46, 1.70, -0.02, 2.06), (0.62, 1.70, 1.18, 2.06),        # norte
               (-1.42, -1.92, -0.82, -1.58), (0.34, -1.92, 0.94, -1.58),     # sur
               (1.60, -1.58, 1.98, -0.98), (1.60, -0.10, 1.98, 0.42),        # este
               (-2.04, -0.10, -1.64, 0.42)]                                 # oeste
S1_11NOV, S2_11NOV, S4_11NOV = (-1.377, 0.101), (1.214, -0.011), (0.014, -0.002)


def escena_11nov(con_quieto=True):
    """escena aproximada del 11-nov: robot1 y robot2 se intercambian; robot4 quieto en medio. Las esquinas achaflanadas del mapa no se
    modelan. Nota: el inicio de robot1 queda a 0.26 m de la cara del cubo oeste (dentro de R_B + C0)."""
    h = math.atan2(S2_11NOV[1] - S1_11NOV[1], S2_11NOV[0] - S1_11NOV[0])
    ini = np.array([[S1_11NOV[0], S1_11NOV[1], h], [S2_11NOV[0], S2_11NOV[1], h + math.pi]])
    met = np.array([S2_11NOV, S1_11NOV])
    qs = np.array([[S4_11NOV[0], S4_11NOV[1], math.radians(-58)]]) if con_quieto else np.zeros((0, 3))
    return Escena(_paredes(LIM_11NOV), list(CUBOS_11NOV), ini, met, qs, 'intercambio', LIM_11NOV)


# ---------------------------------------------------------------- LIDAR de un robot
class Lidar:
    """barridos simulados de un robot: reloj propio, pérdidas de barrido, p_w por segmento, rachas, transitorios."""

    def __init__(self, sensor, segs, rng, lim):
        self.s = sensor
        self.rng = rng
        self.segs = segs
        self.lim = lim
        self.M = segs.shape[0]
        self.p_w = rng.uniform(*sensor.p_w_rango, size=self.M)
        ell = float(rng.uniform(*sensor.racha))
        self.rho = math.exp(-1.0 / ell)
        self.z = float(rng.normal())
        self.next_t = float(rng.uniform(0.0, 1.0 / sensor.fs))
        self.trans = []                                   # [x, y, barridos restantes]
        self.a0 = -math.pi
        self.da = 2.0 * math.pi / PR.N_RAYOS
        self._r = np.empty(PR.N_RAYOS)
        self._id = np.empty(PR.N_RAYOS, np.int64)

    def barrido(self, pose, w_true, cabezas, ids_cab):
        """un barrido en la pose verdadera. cabezas: (K, 3) discos visibles en este barrido; ids_cab: id del robot de cada uno.
        Devuelve (ranges, fuente) con fuente: −1 nada, 0..M−1 estructura, 1000 + j cabeza del robot j, 2000 + k transitorio."""
        rng = self.rng
        # transitorios en el interior (0–2 activos, 1–3 barridos)
        self.trans = [t for t in self.trans if t[2] > 0]
        if len(self.trans) < 2 and rng.random() < self.s.tasa_trans:
            xa, xb, ya, yb = self.lim
            self.trans.append([float(rng.uniform(xa + 0.5, xb - 0.5)), float(rng.uniform(ya + 0.5, yb - 0.5)),
                               int(rng.integers(1, 4))])
        disc = list(cabezas)
        ids = list(ids_cab)
        for k, t in enumerate(self.trans):
            disc.append((t[0], t[1], 0.03))
            ids.append(2000 + k)
            t[2] -= 1
        D = np.array(disc, float).reshape(-1, 3)
        th = pose[2] + float(rng.normal(0.0, 0.02 * abs(w_true)))      # S1: error residual de desrotación
        trazar(pose[0], pose[1], th, self.a0, self.da, PR.N_RAYOS, self.segs, D, PR.R_MAX_LIDAR, self._r, self._id)
        eps = rng.normal(size=PR.N_RAYOS)
        ruido = rng.normal(size=PR.N_RAYOS)
        perdidas(self._r, self._id, self.M, self.p_w, self.rho, self.z, eps, ruido, PR.SIG_RANGO, PR.R_MIN_LIDAR)
        self.z = float(rng.normal())
        fuente = self._id.copy()
        m = fuente >= self.M
        if m.any():
            idx = fuente[m] - self.M
            ids_arr = np.array(ids, np.int64)
            ids_arr = np.where(ids_arr >= 2000, ids_arr, 1000 + ids_arr)
            fuente[m] = ids_arr[idx]
        return self._r.copy(), fuente
