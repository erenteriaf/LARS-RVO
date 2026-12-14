"""V13: escudo E13 (ESPEC §5; modelo_v13.tex §6, ec. 6). Entradas: puntos de estructura, pistas, twist medido y mando propuesto.
SIN pose, SIN mapa, SIN σ (la firma de `escudo` lo hace explícito; hay una prueba que lo comprueba).

Para cada candidato, en orden: el propuesto; v·{0.75, 0.5, 0.25} con el mismo ω; (0, ω); (0, 0) (este último se devuelve siempre si
ninguno es admisible). Trayectoria propia predicha en el marco del robot de AHORA (perfil: ver `_trayectoria`; desde la fase 1b la
rapidez pasa de v_medida a v_cand con rampa y T_B = 0.55 s); muestras cada 0.05 s (integración exacta en arcos de 0.0125 s).
Admisible si, para cada obstáculo z (estructura: r_z = 0, ε = 0; pista confirmada:
r_z = R_B, su velocidad si es móvil y cero si no; ε = EPS_MOVIL·s si es móvil (0.15) y EPS_ESTATICA·s si no (0.05, fase 1b);
la especificación daba 0.05 para móviles y 0 para no móviles; objeto pequeño sin confirmar: r_z = R_B, velocidad 0 y
ε = V_MAX·s, es decir, se le supone acercándose a V_MAX por la línea que nos une) y cada muestra s:
    ‖z + v̂ s − p(s)‖ >= R_B + r_z + C0 + ε(s)     o bien     ‖z + v̂ s − p(s)‖ >= ‖z‖ (la distancia no disminuye respecto de s = 0).

V13b, R1 (pistas retrasadas; diag_v13/contactos_*): variante elegida con la variable de entorno V13B_PISTA leída AL IMPORTAR
(módulo `PISTA`; por defecto 'segmento'):
  'orig'     exactamente E13 de v13.
  'radial'   pistas MÓVILES: la componente de v̂ a lo largo de û = z/‖z‖ (del robot hacia la pista) se recorta a <= 0 (se quita el
             alejamiento; se conservan la tangencial y el acercamiento).
  'segmento' pistas MÓVILES: en cada muestra s la pista ocupa el segmento entre z0 = z − v̂·dt_ext (su posición en la última medida;
             dt_ext lo da percepcion.salida) y z + v̂·s; la distancia a p(s) es la mínima al segmento; margen exigido el de siempre,
             R_B + r_z + C0 + ε(s); exención «no disminuye» con la misma distancia (en s = 0, al segmento [z0, z]).
Estructura, pistas no móviles y tentativas: igual que en v13 en las tres variantes.
"""
import math
import os

import numba as nb
import numpy as np

from v14s import params as PR
from v14s import perfil as PF

DS = 0.05
SUB = 4
T_HOLD = PR.T_P + PR.DC
T_RAMPA = 2.0 * PR.T_B
N_MUESTRAS = int(round((T_HOLD + T_RAMPA) / DS)) + 1
ESCALAS = (0.75, 0.5, 0.25)
PISTAS_VALIDAS = ('orig', 'radial', 'segmento')
PISTA = PF.valor('V13B_PISTA')       # V14: por defecto 'segmento' (perfil orig) o 'radial' (perfil v14)
if PISTA not in PISTAS_VALIDAS:
    raise ValueError('V13B_PISTA=%r no es una de %s' % (PISTA, PISTAS_VALIDAS))


@nb.njit(cache=True)
def _trayectoria(v_med, vc, wc, t_hold, t_rampa, out):
    """muestras (x, y) de la trayectoria propia en s = k·DS.

    Perfil (fase 1b; en la fase 1 era max(vc, v_med) constante hasta t_hold): si vc >= v_med, vc desde ya; si 0 < vc < v_med,
    de v_med a vc con una rampa lineal de duración t_rampa (= 2·T_B: el exceso de recorrido sobre vc es (v_med − vc)·T_B, el mismo
    contrato de frenado que para parar; DECISIÓN: la
    indicación decía duración T_B, que sólo cubre la mitad de ese exceso); se mantiene hasta t_hold y luego frena como siempre.
    Con vc = 0, rampa de v_med a 0 desde s = 0 que recorre v_med·T_B. El ω se mantiene hasta t_hold y luego baja con la rampa."""
    x = 0.0
    y = 0.0
    th = 0.0
    h = DS / SUB
    out[0, 0] = 0.0
    out[0, 1] = 0.0
    vh = vc if vc >= v_med else v_med + (vc - v_med) * min(t_hold / t_rampa, 1.0)
    for k in range(1, out.shape[0]):
        for j in range(SUB):
            s = (k - 1) * DS + (j + 0.5) * h
            f = 1.0 if s <= t_hold else max(0.0, 1.0 - (s - t_hold) / t_rampa)
            if vc <= 0.0:
                v = v_med * max(0.0, 1.0 - s / t_rampa)
            elif s <= t_hold:
                v = vc if vc >= v_med else v_med + (vc - v_med) * min(s / t_rampa, 1.0)
            else:
                v = vh * f
            w = wc * f
            dth = w * h
            if abs(dth) < 1e-9:
                x += v * h * math.cos(th)
                y += v * h * math.sin(th)
            else:
                r = v / w
                x += r * (math.sin(th + dth) - math.sin(th))
                y -= r * (math.cos(th + dth) - math.cos(th))
            th += dth
        out[k, 0] = x
        out[k, 1] = y


@nb.njit(cache=True)
def _margen(traj, Z, V, RZ, RATE):
    """margen mínimo (>= 0 admisible) sobre obstáculos y muestras; las muestras en que la distancia no disminuye no restan."""
    best = 1e9
    for j in range(Z.shape[0]):
        zx, zy = Z[j, 0], Z[j, 1]
        d0 = math.hypot(zx, zy)
        for k in range(traj.shape[0]):
            s = k * DS
            dx = zx + V[j, 0] * s - traj[k, 0]
            dy = zy + V[j, 1] * s - traj[k, 1]
            d = math.hypot(dx, dy)
            if d >= d0 - 1e-9:
                continue
            m = d - (PR.R_B + RZ[j] + PR.C0 + RATE[j] * s)
            if m < best:
                best = m
    return best


@nb.njit(cache=True)
def _dist_seg(px, py, ax, ay, bx, by):
    """distancia del punto (px, py) al segmento [(ax, ay), (bx, by)]."""
    ux = bx - ax
    uy = by - ay
    L2 = ux * ux + uy * uy
    if L2 <= 1e-18:
        return math.hypot(px - ax, py - ay)
    u = ((px - ax) * ux + (py - ay) * uy) / L2
    if u < 0.0:
        u = 0.0
    elif u > 1.0:
        u = 1.0
    return math.hypot(px - ax - u * ux, py - ay - u * uy)


@nb.njit(cache=True)
def _margen_seg(traj, Z, Z0, V, RZ, RATE):
    """como `_margen`, pero cada obstáculo ocupa en la muestra s el segmento [z0, z + v̂ s] (R1 'segmento'); con z0 = z y v̂ = 0 es
    el punto z. La exención compara con la distancia de s = 0 al segmento [z0, z]."""
    best = 1e9
    for j in range(Z.shape[0]):
        zx, zy = Z[j, 0], Z[j, 1]
        ax, ay = Z0[j, 0], Z0[j, 1]
        d0 = _dist_seg(0.0, 0.0, ax, ay, zx, zy)
        for k in range(traj.shape[0]):
            s = k * DS
            d = _dist_seg(traj[k, 0], traj[k, 1], ax, ay, zx + V[j, 0] * s, zy + V[j, 1] * s)
            if d >= d0 - 1e-9:
                continue
            m = d - (PR.R_B + RZ[j] + PR.C0 + RATE[j] * s)
            if m < best:
                best = m
    return best


# DESVIACIÓN de la especificación (ε(s) = 0.05·s para móviles): 0.15·s. La hipótesis H4 del documento supone que el otro no se acerca
# más rápido que su velocidad estimada + 0.05 m/s, pero el error de la velocidad de las pistas en simulación (planta nominal, robots a
# < 1.5 m) es p50 0.056, p90 0.19, p99 0.31 m/s. Con 0.05 el frontal nominal tuvo contacto en 1 de 40 semillas (la 130 000 015, dentro
# de la prueba de §8); con 0.15, 0 de 40 y por la derecha 40 de 40. En el estrato «mezcla» los contactos no cambian (7–8 de 100) porque
# los dominan otras hipótesis (robots poco visibles, frenado más lento que T_B, robots parados que arrancan a la vez).
EPS_MOVIL = 0.15


# tasa de ε para pistas confirmadas NO móviles (paso 1c). DESVIACIÓN de la indicación (0.15): con 0.15 el estrato nominal baja a 53 %
# de éxito (0 contactos); con 0.05, 84.5 % y 1 contacto en 200; sin ε, 94 % y 7 contactos (los 7 por dos robots parados que arrancan a
# la vez, cada uno con el otro como pista no móvil). Medido con todos los demás cambios de la fase 1b; ver resultados/pasos/.
EPS_ESTATICA = 0.025   # v14r: 0.05 -> 0.025 (mitad)


def _obstaculos(estructura, pistas, tentativas, v_max, eps_movil, modo):
    """(Z, Z0, V, RZ, RATE). Z0 = z − v̂·dt_ext para las pistas móviles en modo 'segmento'; Z0 = Z en lo demás."""
    n = len(estructura) + len(pistas) + len(tentativas)
    Z = np.zeros((n, 2))
    V = np.zeros((n, 2))
    RZ = np.zeros(n)
    RATE = np.zeros(n)
    k = len(estructura)
    if k:
        Z[:k] = estructura
    Z0 = None
    if modo == 'segmento':
        Z0 = np.zeros((n, 2))
        if k:
            Z0[:k] = estructura
    for p in pistas:
        Z[k] = (p['x'], p['y'])
        if Z0 is not None:
            Z0[k] = Z[k]
        if p['movil']:
            vx, vy = p['vx'], p['vy']
            if modo == 'radial':
                nz = math.hypot(p['x'], p['y'])
                if nz > 1e-9:
                    ux, uy = p['x'] / nz, p['y'] / nz
                    vr = vx * ux + vy * uy
                    if vr > 0.0:                       # se aleja: se quita la componente radial
                        vx, vy = vx - vr * ux, vy - vr * uy
            elif modo == 'segmento':
                dte = float(p.get('dt_ext', 0.0))
                Z0[k] = (p['x'] - vx * dte, p['y'] - vy * dte)
            V[k] = (vx, vy)
            RATE[k] = eps_movil
        else:
            RATE[k] = EPS_ESTATICA
        RZ[k] = 2.0 * PR.R_ROBOT - PR.R_B          # [v14s] R_B + RZ = 2·R_ROBOT frente a otro robot
        k += 1
    for p in tentativas:
        Z[k] = (p['x'], p['y'])
        if Z0 is not None:
            Z0[k] = Z[k]
        RZ[k] = 2.0 * PR.R_ROBOT - PR.R_B          # [v14s] R_B + RZ = 2·R_ROBOT frente a otro robot
        RATE[k] = v_max
        k += 1
    if Z0 is None:
        Z0 = Z
    return Z, Z0, V, RZ, RATE


def obstaculos(estructura, pistas, tentativas, v_max, eps_movil=EPS_MOVIL):
    """(Z, V, RZ, RATE) a partir de la salida de la percepción (todo en el marco del robot). Con PISTA = 'radial', V ya va recortada;
    el extremo z0 del modo 'segmento' no sale de aquí (ver `_obstaculos`)."""
    Z, _, V, RZ, RATE = _obstaculos(estructura, pistas, tentativas, v_max, eps_movil, PISTA)
    return Z, V, RZ, RATE


def _filtrar(Z, V, RZ, RATE, vmax_tray, Z0=None):
    """descarta lo que no puede entrar en juego en el horizonte (cota conservadora). Con Z0 (modo 'segmento') la distancia al robot
    es la del segmento [z0, z] (<= ‖z‖), y el término |v̂|·H cubre la parte z -> z + v̂·H; devuelve también Z0 filtrado."""
    if Z.shape[0] == 0:
        return (Z, V, RZ, RATE) if Z0 is None else (Z, V, RZ, RATE, Z0)
    H = T_HOLD + T_RAMPA
    alcance = vmax_tray * H + PR.R_B + RZ + PR.C0 + RATE * H + np.hypot(V[:, 0], V[:, 1]) * H + 0.05
    if Z0 is None:
        m = np.hypot(Z[:, 0], Z[:, 1]) <= alcance
        return Z[m], V[m], RZ[m], RATE[m]
    U = Z - Z0
    L2 = np.einsum('ij,ij->i', U, U)
    u = np.clip(np.where(L2 > 1e-18, -np.einsum('ij,ij->i', Z0, U) / np.maximum(L2, 1e-18), 0.0), 0.0, 1.0)
    dseg = np.hypot(Z0[:, 0] + u * U[:, 0], Z0[:, 1] + u * U[:, 1])
    m = dseg <= alcance
    return Z[m], V[m], RZ[m], RATE[m], Z0[m]


def escudo(estructura, pistas, tentativas, v_med, u_prop, v_max, eps_movil=EPS_MOVIL):
    """E13. estructura: (k, 2) puntos; pistas: confirmadas (dict con x, y, vx, vy, movil); tentativas: objetos pequeños sin confirmar;
    v_med: rapidez medida; u_prop: (v, ω) propuesto (ya con pendiente y Q); v_max: límite del episodio (para ε de los sin confirmar).
    Devuelve (v, ω, info) con info = dict(idx, intervino, margen)."""
    v, w = float(u_prop[0]), float(u_prop[1])
    cands = [(v, w)] + [(v * e, w) for e in ESCALAS] + [(0.0, w), (0.0, 0.0)]
    seg = PISTA == 'segmento'
    Z, Z0, V, RZ, RATE = _obstaculos(estructura, pistas, tentativas, v_max, eps_movil, PISTA)
    if seg:
        Z, V, RZ, RATE, Z0 = _filtrar(Z, V, RZ, RATE, max(v, abs(v_med)), Z0)
    else:
        Z, V, RZ, RATE = _filtrar(Z, V, RZ, RATE, max(v, abs(v_med)))
    traj = np.empty((N_MUESTRAS, 2))
    margen = 1e9
    for i, (vc, wc) in enumerate(cands):
        _trayectoria(float(v_med), vc, wc, T_HOLD, T_RAMPA, traj)
        if Z.shape[0] == 0:
            margen = 1e9
        elif seg:
            margen = _margen_seg(traj, Z, Z0, V, RZ, RATE)
        else:
            margen = _margen(traj, Z, V, RZ, RATE)
        if margen >= 0.0 or i == len(cands) - 1:
            return vc, wc, dict(idx=i, intervino=i > 0, margen=float(margen), admisible=margen >= 0.0)
