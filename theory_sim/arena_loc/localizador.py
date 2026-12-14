"""arena_loc: localizador global = odometría + paredes de la arena (EKF iterado en forma de información).

  loc = LocalizadorArena(Arena(4, 4))
  loc.iniciar_global(pts, odom, rumbo_pista=...)        # o firma=..., o iniciar(pose, odom)
  por cada barrido:   loc.barrido(pts, odom_en_el_sello)  → predice con la odometría y corrige con las paredes
  para controlar:     loc.pose(odom_actual)               → pose global extrapolada con la odometría más reciente

La odometría sólo se usa como incremento entre barridos (su deriva acumulada no importa). T_arena_odom() da la corrección
arena←odom, equivalente a map→odom.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .ajuste import CfgAjuste, ajustar
from .detector import CfgDetector, detectar
from .geometria import componer, inversa, wrap


@dataclass
class CfgLocalizador:
    # ruido de la odometría por incremento
    k_d: float = 0.05             # m de σ por m recorrido
    k_th: float = 0.10            # rad de σ por rad girado (robot1 derivó mucho al girar en el sitio)
    k_th_d: float = 0.05          # rad de σ por m recorrido
    q_pos: float = 0.003          # m por barrido (suelo)
    q_th: float = math.radians(0.3)
    # compuerta punto-pared: crece con la incertidumbre, sin llegar a la distancia de los cubos a la pared (~0.35 m)
    compuerta_min: float = 0.12
    compuerta_max: float = 0.25
    # integridad
    fallos_redeteccion: int = 8   # barridos seguidos sin corrección -> detección global
    salto_max: float = 0.30       # m; una re-detección más lejos que esto de la pose actual exige confirmación
    confirmaciones: int = 6       # detecciones globales coherentes seguidas para aceptar un salto
    n_salto: int = 60             # puntos en pared que debe tener una detección para contar a favor de un salto
    paredes_salto: int = 3        # paredes vistas (con soporte) que debe tener esa detección (barridos ocluidos no cuentan)
    comprobar_cada: int = 10      # cada N barridos se compara con la detección global (vigilancia)
    ajuste: CfgAjuste = field(default_factory=CfgAjuste)
    detector: CfgDetector = field(default_factory=CfgDetector)


class LocalizadorArena:
    def __init__(self, arena, cfg=None):
        self.arena, self.cfg = arena, cfg or CfgLocalizador()
        self.x = None                 # pose del robot en la arena en el instante de odom_ref
        self.P = None
        self.odom_ref = None
        self.fallos = 0
        self.k = 0
        self._cola_salto = []
        self.stats = dict(barridos=0, corregidos=0, redetecciones=0, saltos=0, discrepancias=0)

    # ------------------------------------------------------------------ arranque
    @property
    def listo(self):
        return self.x is not None

    def iniciar(self, pose, odom, sigma=(0.10, 0.10, math.radians(5.0))):
        self.x = np.array(pose, float)
        self.P = np.diag(np.square(sigma))
        self.odom_ref = np.array(odom, float)
        self.fallos = 0
        self._cola_salto = []

    def iniciar_global(self, pts, odom, rumbo_pista=None, pose_pista=None, firma=None, posicion_pista=None):
        """Arranque sin pose: detecta la arena y desempata la simetría con (en este orden) la pose aproximada, el rumbo aproximado
        (basta ±40° si la arena es cuadrada) o la firma del interior. Devuelve dict(ok, motivo, ...)."""
        d = detectar(pts, self.arena, self.cfg.detector)
        if not d['ok']:
            return dict(ok=False, motivo='detector: ' + d['motivo'])
        hip = d['hipotesis']
        if pose_pista is not None:
            i = int(np.argmin([math.hypot(h[0] - pose_pista[0], h[1] - pose_pista[1]) + abs(float(wrap(h[2] - pose_pista[2]))) for h in hip]))
            como = 'pose aproximada'
        elif posicion_pista is not None:
            distancias = sorted((math.dist(h[:2], posicion_pista), i) for i, h in enumerate(hip))
            distancia, i = distancias[0]
            if distancia > .5 or distancias[1][0] - distancia < .30:
                return dict(ok=False, motivo='posición inicial ambigua o fuera de la marca')
            como = 'posición inicial asignada'
        elif rumbo_pista is not None:
            i = int(np.argmin([abs(float(wrap(h[2] - rumbo_pista))) for h in hip]))
            como = 'rumbo aproximado'
        elif firma is not None:
            i, sc = firma.elegir(hip, pts)
            if i is None:
                return dict(ok=False, motivo='firma sin ventaja clara: %s' % [round(s[0], 2) for s in sc], hipotesis=hip)
            como = 'firma del interior'
        else:
            return dict(ok=False, motivo='la arena es simétrica: falta una pista (rumbo, pose o firma)', hipotesis=hip)
        self.iniciar(hip[i], odom, sigma=(0.05, 0.05, math.radians(2.0)))
        return dict(ok=True, motivo='ok', pose=self.x.copy(), desempate=como, hipotesis=hip, n=d['n'], rms=d['rms'])

    # ------------------------------------------------------------------ ciclo
    def predecir(self, odom):
        c = self.cfg
        d = componer(inversa(self.odom_ref), odom)
        dist, dth = math.hypot(d[0], d[1]), abs(d[2])
        th = self.x[2]
        F = np.array([[1, 0, -math.sin(th) * d[0] - math.cos(th) * d[1]], [0, 1, math.cos(th) * d[0] - math.sin(th) * d[1]], [0, 0, 1]])
        s_p = c.k_d * dist + c.q_pos
        s_t = c.k_th * dth + c.k_th_d * dist + c.q_th
        self.P = F @ self.P @ F.T + np.diag([s_p ** 2, s_p ** 2, s_t ** 2])
        self.x = componer(self.x, d)
        self.odom_ref = np.array(odom, float)

    def barrido(self, pts, odom):
        """Un barrido (puntos en el marco base en su sello) con la odometría interpolada a ese sello. Devuelve info del paso."""
        c = self.cfg
        if not self.listo:
            raise RuntimeError('localizador sin iniciar')
        self.predecir(odom)
        self.k += 1
        self.stats['barridos'] += 1
        s_pos = math.sqrt(max(self.P[0, 0], self.P[1, 1]))
        gate = float(np.clip(c.compuerta_min + 2.0 * s_pos, c.compuerta_min, c.compuerta_max))
        fit = ajustar(pts, self.x, self.P, self.arena, c.ajuste, compuerta=gate)
        info = dict(ok=fit['ok'], motivo=fit['motivo'], n=fit['n'], rms=fit['rms'], paredes=fit['paredes_vistas'], compuerta=gate,
                    redeteccion=None)
        if fit['ok']:
            self.x, self.P = fit['pose'], fit['P']
            self.fallos = 0
            self.stats['corregidos'] += 1
        else:
            self.fallos += 1
        if self.fallos >= c.fallos_redeteccion or self.k % c.comprobar_cada == 0:
            info['redeteccion'] = self._vigilar(pts)
        info['pose'] = self.x.copy()
        info['sigma'] = (math.sqrt(self.P[0, 0]), math.sqrt(self.P[1, 1]), math.sqrt(self.P[2, 2]))
        return info

    def _vigilar(self, pts):
        """Detección global independiente. Se queda con la hipótesis simétrica más cercana a la pose actual (la continuidad desempata).
        Si coincide, nada; si discrepa > salto_max de forma repetida y coherente, se acepta el salto (la pose se había perdido)."""
        c = self.cfg
        d = detectar(pts, self.arena, c.detector)
        if not d['ok']:
            return dict(ok=False, motivo=d['motivo'])
        h = min(d['hipotesis'], key=lambda q: math.hypot(q[0] - self.x[0], q[1] - self.x[1]) + 0.5 * abs(float(wrap(q[2] - self.x[2]))))
        dp, dth = math.hypot(h[0] - self.x[0], h[1] - self.x[1]), abs(float(wrap(h[2] - self.x[2])))
        self.stats['redetecciones'] += 1
        if dp <= c.salto_max and dth <= math.radians(20.0):
            self._cola_salto = []
            if self.fallos >= c.fallos_redeteccion:          # el seguimiento estaba sin corrección: se re-engancha
                self.iniciar(h, self.odom_ref, sigma=(0.05, 0.05, math.radians(2.0)))
                return dict(ok=True, accion='reenganche', dp=dp, dth=dth)
            return dict(ok=True, accion='coincide', dp=dp, dth=dth)
        self.stats['discrepancias'] += 1
        vistas = sum(1 for n in d.get('n_pared', []) if n >= c.ajuste.n_min_pared)
        if d['n'] < c.n_salto or vistas < c.paredes_salto:
            return dict(ok=True, accion='discrepa_debil', dp=dp, dth=dth, n_puntos=d['n'], paredes=vistas)
        # discrepancia grande: guardar la corrección arena←odom que implica y exigir coherencia entre detecciones
        T = componer(h, inversa(self.odom_ref))
        self._cola_salto = [q for q in self._cola_salto if math.hypot(q[0] - T[0], q[1] - T[1]) < 0.10
                            and abs(float(wrap(q[2] - T[2]))) < math.radians(5.0)] + [T]
        if len(self._cola_salto) >= c.confirmaciones and self.fallos >= c.fallos_redeteccion:
            self.iniciar(h, self.odom_ref, sigma=(0.05, 0.05, math.radians(2.0)))
            self.stats['saltos'] += 1
            return dict(ok=True, accion='salto', dp=dp, dth=dth)
        return dict(ok=True, accion='discrepa', dp=dp, dth=dth, n=len(self._cola_salto))

    # ------------------------------------------------------------------ salidas
    def pose(self, odom=None):
        """pose global; con `odom` (la más reciente) se extrapola desde el último barrido."""
        if odom is None:
            return self.x.copy()
        return componer(self.x, componer(inversa(self.odom_ref), odom))

    def T_arena_odom(self):
        return componer(self.x, inversa(self.odom_ref))

    def confiable(self, sigma_pos=0.10, sigma_th=math.radians(8.0)):
        return (self.listo and self.fallos < self.cfg.fallos_redeteccion and
                math.sqrt(max(self.P[0, 0], self.P[1, 1])) <= sigma_pos and math.sqrt(self.P[2, 2]) <= sigma_th)
