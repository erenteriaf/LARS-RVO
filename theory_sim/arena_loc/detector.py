"""arena_loc: detector GLOBAL de la arena en un barrido (sin pose previa).

Idea: el recuadro grande de puntos lejanos que ve el LIDAR es la arena.
  1. Orientación dominante mod 90°: el giro φ que hace más «picudos» los histogramas de las proyecciones x e y.
  2. En el marco alineado, cada pared es un pico del histograma; la arena es la ENVOLVENTE: el par de picos separados W (o H) que
     deja menos puntos fuera. Sin dimensiones conocidas se toman los picos más externos con soporte y se estiman W y H.
  3. Pose del robot respecto al centro del rectángulo y refinamiento por mínimos cuadrados robustos (ajuste.py).
Un rectángulo no distingue sus giros de 180° (ni de 90° si es cuadrado): se devuelven TODAS las hipótesis simétricas; el desempate
(pista de arranque, continuidad con la odometría o firma de los cubos) es del localizador.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .ajuste import CfgAjuste, ajustar
from .geometria import Arena, simetricas, wrap


@dataclass
class CfgDetector:
    paso_deg: float = 0.5         # rejilla de orientación
    bin_ori: float = 0.03         # m; bin de los histogramas de orientación
    bin_pico: float = 0.02        # m; bin del histograma de paredes
    banda: float = 0.06           # m; semiancho para contar el soporte de una pared
    n_min: int = 6                # soporte mínimo de un pico
    n_fuerte: int = 10            # soporte para aceptar una pared sin dimensiones conocidas
    fuera_margen: float = 0.12    # m; un punto más allá de la pared + esto cuenta como «fuera»
    lam_fuera: float = 2.0        # penalización por punto fuera de la envolvente
    margen_robot: float = 0.10    # m; el robot está dentro de la arena con este margen
    dim_min: float = 1.5          # m; lado mínimo admitido al estimar dimensiones
    n_min_total: int = 25         # puntos sobre las paredes para aceptar la detección
    ajuste: CfgAjuste = field(default_factory=lambda: CfgAjuste(compuerta=0.10, n_min=20))


def orientacion(pts, cfg):
    """φ ∈ [0, π/2): dirección de las paredes en el marco base (mod 90°)."""
    rmax = float(np.max(np.abs(pts))) * 1.5 + 0.1

    def score(phi, b):
        c, s = math.cos(phi), math.sin(phi)
        qx, qy = c * pts[:, 0] + s * pts[:, 1], -s * pts[:, 0] + c * pts[:, 1]
        nb = int(2 * rmax / b) + 2
        hx = np.bincount(((qx + rmax) / b).astype(int), minlength=nb)
        hy = np.bincount(((qy + rmax) / b).astype(int), minlength=nb)
        # suavizado [1, 2, 1] para no depender de la fase del bin
        hx = np.convolve(hx, [1, 2, 1], 'same')
        hy = np.convolve(hy, [1, 2, 1], 'same')
        return float(np.sum(hx.astype(float) ** 2) + np.sum(hy.astype(float) ** 2))

    grid = np.radians(np.arange(0.0, 90.0, cfg.paso_deg))
    sc = np.array([score(p, cfg.bin_ori) for p in grid])
    p0 = grid[int(np.argmax(sc))]
    fino = p0 + np.radians(np.arange(-cfg.paso_deg, cfg.paso_deg + 1e-9, 0.05))
    sf = np.array([score(p, cfg.bin_ori) for p in fino])
    return float(fino[int(np.argmax(sf))] % (math.pi / 2)), float(np.max(sc) / (np.median(sc) + 1e-9))


def picos(q, cfg):
    """posiciones de pared candidatas a lo largo de un eje: [(posición, soporte)]."""
    lo = float(q.min()) - 0.1
    nb = int((float(q.max()) + 0.1 - lo) / cfg.bin_pico) + 2
    h = np.bincount(((q - lo) / cfg.bin_pico).astype(int), minlength=nb).astype(float)
    hs = np.convolve(h, [1, 1, 1, 1, 1], 'same')
    out = []
    for i in range(1, nb - 1):
        if hs[i] >= cfg.n_min and hs[i] >= hs[i - 1] and hs[i] > hs[i + 1]:
            c = lo + (i + 0.5) * cfg.bin_pico
            m = np.abs(q - c) < cfg.banda
            if m.sum() >= cfg.n_min:
                c = float(np.median(q[m]))
                out.append((c, int((np.abs(q - c) < cfg.banda).sum())))
    return out


def envolvente(q, L, cfg):
    """(lo, hi, puntuación, soporte_lo, soporte_hi) del par de paredes paralelas a lo largo de un eje. L = separación conocida o None."""
    pk = picos(q, cfg)
    if not pk:
        return None

    def sop(c):
        return int((np.abs(q - c) < cfg.banda).sum())

    def fuera(lo, hi):
        return int(((q < lo - cfg.fuera_margen) | (q > hi + cfg.fuera_margen)).sum())

    best = None
    if L is not None:
        cands = set()
        for c, _ in pk:
            cands.add(round(c, 4))
            cands.add(round(c - L, 4))
        for lo in cands:
            hi = lo + L
            if not (lo < -cfg.margen_robot and hi > cfg.margen_robot):
                continue
            s_lo, s_hi = sop(lo), sop(hi)
            sc = s_lo + s_hi - cfg.lam_fuera * fuera(lo, hi)
            if max(s_lo, s_hi) >= cfg.n_min and (best is None or sc > best[2]):
                best = (lo, hi, sc, s_lo, s_hi)
    else:
        neg = [(c, n) for c, n in pk if c < -cfg.margen_robot and n >= cfg.n_fuerte]
        pos = [(c, n) for c, n in pk if c > cfg.margen_robot and n >= cfg.n_fuerte]
        if neg and pos:
            lo, s_lo = min(neg)
            hi, s_hi = max(pos)
            if hi - lo >= cfg.dim_min:
                best = (lo, hi, s_lo + s_hi - cfg.lam_fuera * fuera(lo, hi), s_lo, s_hi)
    return best


def detectar(pts, arena=None, cfg=None):
    """Detección global. pts: (N, 2) en el marco base. arena: Arena con dimensiones conocidas, o None para estimarlas.

    Devuelve dict(ok, motivo, hipotesis=[pose...] (todas las simétricas; la primera es la «base»), arena, dims=(W, H), n, rms, P,
    nitidez, soportes).
    """
    cfg = cfg or CfgDetector()
    pts = np.asarray(pts, float).reshape(-1, 2)
    if len(pts) < cfg.n_min_total:
        return dict(ok=False, motivo='pocos puntos (%d)' % len(pts), hipotesis=[])
    phi, nitidez = orientacion(pts, cfg)
    c, s = math.cos(phi), math.sin(phi)
    qx, qy = c * pts[:, 0] + s * pts[:, 1], -s * pts[:, 0] + c * pts[:, 1]
    if arena is None:
        opciones = [(None, None, 0.0)]
    elif arena.cuadrada:
        opciones = [(arena.W, arena.H, 0.0)]
    else:
        opciones = [(arena.W, arena.H, 0.0), (arena.H, arena.W, math.pi / 2)]   # ψ: giro del marco arena respecto al alineado
    best = None
    for Lx, Ly, psi in opciones:
        ex, ey = envolvente(qx, Lx, cfg), envolvente(qy, Ly, cfg)
        if ex is None or ey is None:
            continue
        sc = ex[2] + ey[2]
        if best is None or sc > best[0]:
            best = (sc, ex, ey, psi)
    if best is None:
        return dict(ok=False, motivo='sin envolvente rectangular', hipotesis=[], nitidez=nitidez)
    _, ex, ey, psi = best
    if arena is None:
        ar = Arena(W=ex[1] - ex[0], H=ey[1] - ey[0])
    else:
        ar = arena
    cx, cy = (ex[0] + ex[1]) / 2, (ey[0] + ey[1]) / 2
    # robot en el marco alineado: posición 0, rumbo −φ. Marco arena = alineado girado ψ y centrado en (cx, cy).
    cp, sp = math.cos(-psi), math.sin(-psi)
    base = np.array([cp * (-cx) - sp * (-cy), sp * (-cx) + cp * (-cy), float(wrap(-phi - psi))])
    P0 = np.diag([0.15 ** 2, 0.15 ** 2, math.radians(4.0) ** 2])
    fit = ajustar(pts, base, P0, ar, cfg.ajuste)
    soportes = dict(x=(ex[3], ex[4]), y=(ey[3], ey[4]))
    if not fit['ok'] or fit['n'] < cfg.n_min_total:
        return dict(ok=False, motivo='ajuste: %s (n=%d)' % (fit['motivo'], fit['n']), hipotesis=[], nitidez=nitidez, soportes=soportes,
                    dims=(ar.W, ar.H))
    # dos paredes perpendiculares como mínimo para fijar (x, y)
    vistas = fit['paredes_vistas']
    if not (any(k in vistas for k in (0, 1)) and any(k in vistas for k in (2, 3))):
        return dict(ok=False, motivo='paredes vistas %s: falta un eje' % vistas, hipotesis=[], nitidez=nitidez, soportes=soportes,
                    dims=(ar.W, ar.H))
    return dict(ok=True, motivo='ok', hipotesis=simetricas(fit['pose'], ar), arena=ar, dims=(ar.W, ar.H), n=fit['n'], rms=fit['rms'],
                P=fit['P'], nitidez=nitidez, soportes=soportes, n_pared=fit['n_pared'])


def estimar_dimensiones(nubes, cfg=None):
    """(W, H, n_usados) = mediana de las dimensiones detectadas en varios barridos (el robot no conoce la arena de antemano).
    Los ejes se ordenan W >= H para que no dependan del rumbo del robot."""
    dims = []
    for pts in nubes:
        d = detectar(pts, None, cfg)
        if d['ok']:
            dims.append(sorted(d['dims'], reverse=True))
    if not dims:
        return None
    dims = np.array(dims)
    # un barrido que no ve una pared toma la cara de un cubo y SUBESTIMA el lado; casi nunca lo sobreestima -> grupo alto
    out = []
    for j in (0, 1):
        q = np.percentile(dims[:, j], 85)
        out.append(float(np.median(dims[np.abs(dims[:, j] - q) < 0.08, j])))
    return out[0], out[1], len(dims)
