"""[v15, REC-3 / MET D1–D2] Conflictos entre pares: UNA sola definición, sobre poses VERDADERAS (simulación) u OptiTrack (arena).

Ventana de conflicto del par (i, j) — como mucho UNA por par y episodio (corta el farmeo):
  apertura (primer tick que cumple todo): ninguno ha llegado; ambos a > D_META_MIN de su meta; distancia < D_ABRE; y las trayectorias de
    INTENCIÓN (recta hacia la meta a V_REF, independiente de lo que el robot haga: frenar no manipula la apertura) tienen máximo
    acercamiento futuro 0 < t_cpa <= T_CPA_MAX con distancia de paso d_cpa <= D_CPA_MAX.
  cierre: distancia > D_CIERRA; o llega cualquiera de los dos; o la distancia supera d_min + MARGEN_CIERRE creciendo N_CIERRE ticks
    seguidos.
«Prevalece»: avance verdadero hacia la meta dentro de la ventana A_k = d_meta,k(t0) − d_meta,k(t). Vale igual para frente, cruce,
  ángulo, alcance y círculo. Al cerrar: prevalece el de mayor A si |A_i − A_j| >= M_EMPATE; si no, empate (cuenta como NO correcto
  en la métrica RF1, MET D2).
Derecho de paso (sólo variante aprendida; λ_c = LAMBDA_C): Ψ_ij(t) = −λ_c·|σ_i − σ_j|·clip((A_baja − A_alta)/M_PREV, 0, 1) mientras la
  ventana está abierta; cada tick se paga ΔΨ a i y a j (cooperativo); al cerrar Ψ se congela. La suma por conflicto es Ψ(t_cierre) <= 0:
  nunca hay premio neto por crear conflictos, ceder bien es «no perder», y el crédito llega denso.
Pesos 10:1 (REC-4): un agente está «en disputa» en los ticks en que tiene una ventana abierta con un compañero de σ distinta.
"""
import math

D_ABRE = 1.5
D_CIERRA = 2.0
V_REF = 0.185            # v_max 0.20 · h(α = 0.5) de la cautela (0.925)
T_CPA_MAX = 8.0
D_CPA_MAX = 0.8
D_META_MIN = 0.5
MARGEN_CIERRE = 0.2
N_CIERRE = 5
M_PREV = 0.3
M_EMPATE = 0.1
LAMBDA_C = 45.0         # [v15] calibrado con el oráculo (oraculo.py, §AAAAAA-109): con 3 ninguna cesión gana al nominal; aprobado por el usuario 2026-11-23
N_PRIV = 5


def cpa_intencion(pi, gi, pj, gj, v_ref=V_REF):
    """(t_cpa, d_cpa) de las trayectorias rectas p_k + v_ref·û_k·t (û_k hacia la meta)."""
    def u(p, g):
        dx, dy = g[0] - p[0], g[1] - p[1]
        n = math.hypot(dx, dy)
        return (dx / n, dy / n) if n > 1e-9 else (0.0, 0.0)
    ui, uj = u(pi, gi), u(pj, gj)
    rx, ry = pj[0] - pi[0], pj[1] - pi[1]
    vx, vy = v_ref * (uj[0] - ui[0]), v_ref * (uj[1] - ui[1])
    v2 = vx * vx + vy * vy
    if v2 < 1e-12:
        return math.inf, math.hypot(rx, ry)
    t = -(rx * vx + ry * vy) / v2
    return t, math.hypot(rx + vx * t, ry + vy * t)


class Conflictos:
    """estado de las ventanas de un episodio. `paso` se llama una vez por tick, DESPUÉS de mover la planta, con las poses verdaderas."""

    def __init__(self, sigmas, metas, mueven, aprenden=None, lam=0.0):
        self.sig = [float(s) for s in sigmas]
        self.metas = [tuple(map(float, g[:2])) for g in metas]
        self.N = len(self.sig)
        self.mueven = list(mueven)                  # agentes que navegan (los «quieto» de guion no cuentan)
        self.aprenden = list(aprenden) if aprenden is not None else [True] * self.N
        self.lam = float(lam)
        self.abiertas = {}                          # (i, j) -> estado
        self.hechos = set()                         # pares que ya tuvieron su ventana
        self.registro = []                          # conflictos cerrados (para métricas)
        self.t = 0.0

    def _dm(self, k, p):
        g = self.metas[k]
        return math.hypot(g[0] - p[0], g[1] - p[1])

    def _psi(self, e, i, j):
        si, sj = self.sig[i], self.sig[j]
        if si == sj:
            return 0.0
        hi, lo = (i, j) if si > sj else (j, i)
        A = e['A']
        return -self.lam * abs(si - sj) * min(1.0, max(0.0, (A[lo] - A[hi]) / M_PREV))

    def paso(self, t, P, llego):
        """P: lista de (x, y) verdaderas de los N agentes; llego: llegada de cada agente. Devuelve (dpsi por agente, en_disputa)."""
        N = self.N
        self.t = t
        dpsi = [0.0] * N
        for i in range(N):
            for j in range(i + 1, N):
                if not (self.mueven[i] and self.mueven[j]):
                    continue
                key = (i, j)
                d = math.hypot(P[j][0] - P[i][0], P[j][1] - P[i][1])
                e = self.abiertas.get(key)
                if e is None:
                    if key in self.hechos or llego[i] or llego[j]:
                        continue
                    if d >= D_ABRE or self._dm(i, P[i]) <= D_META_MIN or self._dm(j, P[j]) <= D_META_MIN:
                        continue
                    tc, dc = cpa_intencion(P[i], self.metas[i], P[j], self.metas[j])
                    if 0.0 < tc <= T_CPA_MAX and dc <= D_CPA_MAX:
                        self.abiertas[key] = dict(t0=t, dm0={i: self._dm(i, P[i]), j: self._dm(j, P[j])}, A={i: 0.0, j: 0.0},
                                                  dmin=d, d_ant=d, n_crec=0, psi=0.0)
                        self.hechos.add(key)
                    continue
                e['A'] = {i: e['dm0'][i] - self._dm(i, P[i]), j: e['dm0'][j] - self._dm(j, P[j])}
                e['dmin'] = min(e['dmin'], d)
                e['n_crec'] = e['n_crec'] + 1 if (d > e['d_ant'] and d > e['dmin'] + MARGEN_CIERRE) else 0
                e['d_ant'] = d
                psi = self._psi(e, i, j)
                if self.aprenden[i] and self.aprenden[j]:
                    dpsi[i] += psi - e['psi']
                    dpsi[j] += psi - e['psi']
                e['psi'] = psi
                if d > D_CIERRA or llego[i] or llego[j] or e['n_crec'] >= N_CIERRE:
                    self._cerrar(key, e, t)
        disputa = [False] * N
        for (i, j) in self.abiertas:
            if self.sig[i] != self.sig[j]:
                disputa[i] = disputa[j] = True
        return dpsi, disputa

    def _cerrar(self, key, e, t):
        i, j = key
        Ai, Aj = e['A'][i], e['A'][j]
        prev = i if Ai - Aj >= M_EMPATE else (j if Aj - Ai >= M_EMPATE else None)
        self.registro.append(dict(i=i, j=j, sig_i=self.sig[i], sig_j=self.sig[j], t0=e['t0'], t1=t, A_i=Ai, A_j=Aj, d_min=e['dmin'],
                                  prevalece=prev, psi=e['psi']))
        del self.abiertas[key]

    def cerrar_todo(self, t):
        for key in list(self.abiertas):
            self._cerrar(key, self.abiertas[key], t)

    def privilegiado(self, i):
        """[REC-6] estado de la ventana abierta más reciente del agente i: (abierta, σ_otro − σ_i, (A_i − A_otro)/M_PREV recortado a
        [−1, 1], Ψ acumulado / λ_c (0 sin λ), tiempo desde la apertura / 10)."""
        mejor = None
        for (a, b), e in self.abiertas.items():
            if i in (a, b) and (mejor is None or e['t0'] > mejor[1]['t0']):
                mejor = ((a, b), e)
        if mejor is None:
            return (0.0, 0.0, 0.0, 0.0, 0.0)
        (a, b), e = mejor
        o = b if a == i else a
        adv = max(-1.0, min(1.0, (e['A'][i] - e['A'][o]) / M_PREV))
        return (1.0, self.sig[o] - self.sig[i], adv, e['psi'] / self.lam if self.lam > 0 else 0.0, min((self.t - e['t0']) / 10.0, 1.0))


def p_ok(registro, d_sigma_min=0.5):
    """MET/RF1: (aciertos, total, empates) sobre los conflictos con |Δσ| >= d_sigma_min: acierto = prevalece el de mayor σ."""
    ok = tot = emp = 0
    for r in registro:
        if abs(r['sig_i'] - r['sig_j']) < d_sigma_min - 1e-9:
            continue
        tot += 1
        alta = r['i'] if r['sig_i'] > r['sig_j'] else r['j']
        if r['prevalece'] is None:
            emp += 1
        elif r['prevalece'] == alta:
            ok += 1
    return ok, tot, emp
