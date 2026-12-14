"""[2026-11-19] Localización A BORDO contra un MAPA de la arena (paredes, cajas, tablas de esquina) por ICP 2D, en el marco de OptiTrack.

Motivo (findings §AAAAAA-96/97): la arena real no es un rectángulo (cajas pegadas a las paredes, tablas diagonales en las esquinas); el
localizador de rectángulo (fuente_v14.FuenteArena) rechaza o desliza la pose en la mitad izquierda. Aquí el robot compara cada barrido con
un mapa de puntos fijo (construido una vez con barridos quietos + pose de OptiTrack) y corrige su pose propagada por odometría.

OptiTrack sólo AYUDA (decisión del usuario 2026-11-19): da la pose inicial (--pose-inicial) y una pose de rescate cuando el robot pierde la
localización (archivo escrito por la laptop; el robot SÓLO lo lee si lleva > T_RESCATE s sin corrección). Cada uso queda contado.

Interfaz igual a FuenteArena (la usa controlador_v14 con --fuente-pose mapa): barrido(d, poses, tf), pose(ahora, odom), ultima_correccion.
"""
import math
import os
import time

import numpy as np
from scipy.spatial import cKDTree

from .geometria import aplicar, componer, inversa, wrap

T_RESCATE = 1.0          # s sin corrección -> se acepta la pose de rescate de OptiTrack (si es fresca)
EDAD_RESCATE = 1.5       # s: antigüedad máxima del archivo de rescate (mtime del robot)


# ---------------------------------------------------------------------------------------------------------- construcción del mapa
def construir_mapa(nubes_mundo, voxel=0.025, min_hits=3, interior=1.25, mascaras=()):
    """nubes_mundo: lista de (N, 2) en el marco de OptiTrack. Quita el interior (|x|,|y| < interior: zona libre donde van los robots) y
    discos (x, y, r) de robots estacionados. Devuelve (M, 2) = centro de cada vóxel con >= min_hits puntos."""
    P = np.vstack(nubes_mundo)
    keep = ~((np.abs(P[:, 0]) < interior) & (np.abs(P[:, 1]) < interior))
    for (mx, my, mr) in mascaras:
        keep &= np.hypot(P[:, 0] - mx, P[:, 1] - my) > mr
    P = P[keep]
    k = np.floor(P / voxel).astype(np.int64)
    uniq, inv, cnt = np.unique(k, axis=0, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    sx = np.bincount(inv, P[:, 0]); sy = np.bincount(inv, P[:, 1])
    C = np.column_stack([sx / cnt, sy / cnt])
    return C[cnt >= min_hits]


# ---------------------------------------------------------------------------------------------------------- ICP
def normales_mapa(mapa, arbol, k=8):
    """normal local de cada punto del mapa (PCA de sus k vecinos)."""
    _, idx = arbol.query(mapa, k=min(k, len(mapa)))
    N = np.zeros_like(mapa)
    for i, nb in enumerate(idx):
        Q = mapa[nb] - mapa[nb].mean(0)
        w, V = np.linalg.eigh(Q.T @ Q)
        N[i] = V[:, 0]
    return N


def icp(pts, pose0, arbol, mapa, iters=15, gates=(0.30, 0.20, 0.12, 0.08), recorte=0.85, normales=None):
    """pts (N, 2) en el marco base; pose0 = (x, y, th) inicial. Punto a punto con recorte. Devuelve dict(ok-agnóstico, pose, rms, n, frac)."""
    x = np.array(pose0, float)
    n_g = len(gates)
    for it in range(iters):
        g = gates[min(it * n_g // iters, n_g - 1)]
        W = aplicar(x, pts)
        d, j = arbol.query(W, distance_upper_bound=g)
        m = np.isfinite(d)
        if m.sum() < 20:
            return dict(pose=x, rms=math.inf, n=int(m.sum()), frac=float(m.mean()) if len(m) else 0.0, cond=math.nan)
        dm = d[m]
        if recorte < 1.0 and m.sum() > 40:
            lim = np.quantile(dm, recorte)
            mm = np.zeros_like(m); idx = np.flatnonzero(m)[dm <= lim]; mm[idx] = True; m = mm
        A, B = W[m], mapa[j[m]]
        ca, cb = A.mean(0), B.mean(0)
        H = (A - ca).T @ (B - cb)
        dth = math.atan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1])
        c, s = math.cos(dth), math.sin(dth)
        R = np.array([[c, -s], [s, c]])
        t = cb - R @ ca
        # pose nueva = (R, t) ∘ pose
        px, py = R @ x[:2] + t
        paso = math.hypot(px - x[0], py - x[1])
        x = np.array([px, py, float(wrap(x[2] + dth))])
        if abs(dth) < 1e-4 and paso < 1e-4:
            break
    W = aplicar(x, pts)
    d, j = arbol.query(W, distance_upper_bound=0.08)
    m = np.isfinite(d)
    # [2026-11-19] condicionamiento: fracción de la restricción en la dirección peor fijada (0 = una sola pared: el ajuste puede deslizarse
    # a lo largo de ella sin subir el error; ~0.5 = restricciones repartidas). Con las normales del mapa en los puntos emparejados.
    cond = math.nan
    if normales is not None and m.sum() >= 3:
        Nn = normales[j[m]]
        lam = np.linalg.eigvalsh(Nn.T @ Nn)
        cond = float(lam[0] / max(1e-9, lam.sum()))
    return dict(pose=x, rms=float(np.sqrt(np.mean(d[m] ** 2))) if m.any() else math.inf, n=int(m.sum()), frac=float(m.mean()), cond=cond)


# ---------------------------------------------------------------------------------------------------------- fuente para controlador_v14
class FuenteMapa:
    def __init__(self, mapa, pose_inicial, invertidos, archivo_rescate=None, n_min=60, frac_min=0.35, rms_max=0.045,
                 salto_max=0.30, giro_max=math.radians(15.0), cond_min=0.25, rmin=0.22, desfase_laser=(0.0, 0.0)):
        M = np.load(mapa)['puntos'] if isinstance(mapa, str) else np.asarray(mapa, float)
        self.mapa = M
        self.arbol = cKDTree(M)
        self.normales = normales_mapa(M, self.arbol)
        self.cond_min, self.rmin = cond_min, rmin
        self.desfase_laser = np.asarray(desfase_laser, float)    # [2026-11-19] (dx, dy) del láser en el marco del robot (calibración por robot)
        self.invertidos = invertidos
        self.archivo_rescate = archivo_rescate
        self.n_min, self.frac_min, self.rms_max, self.salto_max, self.giro_max = n_min, frac_min, rms_max, salto_max, giro_max
        self.x = None if pose_inicial is None else np.array(pose_inicial, float)
        self.odom_ref = None
        self.ultima_correccion = -math.inf
        self.ultimo_intento = -math.inf
        self.stats = dict(barridos=0, corregidos=0, rechazados=0, rescates=0, inicial=0)
        self.ultimo = None
        self.edad_max = 0.5            # s sin corrección antes de declarar la pose no disponible (--sin-bloqueos: 2 s)

    # pose de rescate escrita por la laptop: "x y th_rad" (marco OptiTrack); sólo si es fresca
    def _leer_rescate(self):
        f = self.archivo_rescate
        if not f:
            return None
        try:
            if time.time() - os.path.getmtime(f) > EDAD_RESCATE:
                return None
            with open(f) as fh:
                v = [float(t) for t in fh.read().split()[:3]]
            return np.array(v, float) if len(v) == 3 and np.isfinite(v).all() else None
        except (OSError, ValueError):
            return None

    def barrido(self, d, poses, tf):
        """Mismos puntos que FuenteArena: desrotados con la odometría por rayo al instante de referencia `od`."""
        self.stats['barridos'] += 1
        od = poses[-1 if self.invertidos else 0]
        r = np.asarray(d['ranges'], dtype=float)
        ok = np.isfinite(r) & (r >= self.rmin) & (r <= 8.)
        ang = d['a0'] + np.flatnonzero(ok) * d['da'] + tf[2]
        px, py = tf[0] + r[ok] * np.cos(ang), tf[1] + r[ok] * np.sin(ang)
        ray = poses[ok]
        c, s = np.cos(ray[:, 2]), np.sin(ray[:, 2])
        dx = ray[:, 0] - od[0] + c * px - s * py
        dy = ray[:, 1] - od[1] + s * px + c * py
        c, s = math.cos(od[2]), math.sin(od[2])
        pts = np.column_stack((c * dx + s * dy, -s * dx + c * dy)) + self.desfase_laser
        t = d['t_acq']
        fuente = 'seguimiento'
        if self.odom_ref is None:                                  # arranque: pose inicial dada (OptiTrack al inicio)
            if self.x is None:
                resc = self._leer_rescate()
                if resc is None:
                    self.ultimo = dict(ok=False, motivo='sin pose inicial')
                    return self.ultimo
                self.x = resc
                self.stats['rescates'] += 1
            pred = self.x.copy()
            fuente = 'inicial'
        else:
            pred = componer(self.x, componer(inversa(self.odom_ref), od))
            if t - self.ultima_correccion > T_RESCATE:
                resc = self._leer_rescate()
                if resc is not None:
                    pred = resc
                    fuente = 'rescate'
        if len(pts) > 180:                                         # menos CPU en el Nano: submuestreo uniforme de rayos
            pts = pts[np.linspace(0, len(pts) - 1, 180).astype(int)]
        res = icp(pts, pred, self.arbol, self.mapa, iters=10, normales=self.normales)
        dp = math.hypot(res['pose'][0] - pred[0], res['pose'][1] - pred[1])
        dth = abs(float(wrap(res['pose'][2] - pred[2])))
        aceptar = (res["n"] >= self.n_min and res['frac'] >= self.frac_min and res['rms'] <= self.rms_max
                   and dp <= self.salto_max and dth <= self.giro_max and not (res['cond'] < self.cond_min))
        info = dict(ok=aceptar, motivo='ok' if aceptar else 'n %d frac %.2f rms %.3f dp %.2f dth %.1f cond %.3f' % (
            res['n'], res['frac'], res['rms'], dp, math.degrees(dth), res['cond']), fuente=fuente, rms=res['rms'], n=res['n'],
            frac=res['frac'], cond=res['cond'])
        if not aceptar and fuente in ('inicial', 'rescate'):
            # [2026-11-20] arranque/rescate robusto: si la pose dada (de OptiTrack) no cuadra, el robot prueba 12 rumbos cada 30° desde esa
            # POSICIÓN y se queda con el mejor ajuste (el cuerpo de Motive puede voltearse y dar un rumbo falso; findings §AAAAAA-103)
            mejor = None
            for k in range(1, 12):
                p2 = np.array([pred[0], pred[1], float(wrap(pred[2] + k * math.pi / 6))])
                r2 = icp(pts, p2, self.arbol, self.mapa, iters=12, normales=self.normales)
                dp2 = math.hypot(r2['pose'][0] - pred[0], r2['pose'][1] - pred[1])
                ok2 = (r2['n'] >= self.n_min and r2['frac'] >= self.frac_min and r2['rms'] <= self.rms_max and dp2 <= self.salto_max
                       and not (r2['cond'] < self.cond_min))
                if ok2 and (mejor is None or r2['frac'] > mejor[0]['frac']):
                    mejor = (r2, k)
            if mejor is not None:
                res, aceptar = mejor[0], True
                self.stats['rumbo_buscado'] = self.stats.get('rumbo_buscado', 0) + 1
                info.update(ok=True, motivo='rumbo buscado (+%d°): %s' % (30 * mejor[1], info['motivo']), rms=res['rms'], n=res['n'],
                            frac=res['frac'], cond=res['cond'])
        if not aceptar and fuente == 'rescate':
            # perdido y el ICP tampoco fija la pose desde la de rescate: se toma la de OptiTrack tal cual (decisión del usuario: OptiTrack
            # ayuda cuando el robot no se encuentra)
            res = dict(res, pose=pred)
            aceptar = True
            info.update(ok=True, motivo='rescate directo (ICP: %s)' % info['motivo'])
        if aceptar:
            self.x, self.odom_ref = res['pose'], np.array(od, float)
            self.ultima_correccion = t
            self.stats['corregidos'] += 1
            if fuente == 'inicial':
                self.stats['inicial'] += 1
            elif fuente == 'rescate':
                self.stats['rescates'] += 1
        else:
            self.stats['rechazados'] += 1
            if self.odom_ref is not None and fuente == 'seguimiento':
                self.x, self.odom_ref = pred, np.array(od, float)    # sigue con la odometría hasta la siguiente corrección
        self.ultimo = info
        return info

    def pose(self, ahora, odom):
        if self.odom_ref is None or not 0 <= ahora - self.ultima_correccion <= self.edad_max:
            return None
        if not 0 <= ahora - odom[0] <= .30:
            return None
        p = componer(self.x, componer(inversa(self.odom_ref), odom[1]))
        return (odom[0], tuple(map(float, p))) if np.isfinite(p).all() else None
