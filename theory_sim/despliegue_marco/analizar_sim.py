#!/usr/bin/env python3
"""[paquete 2, findings §AAAAAA-129 + enmienda 2 (H8)] Análisis PRERREGISTRADO de la simulación del marco común.

Primarias (6 = V15a − {ORCA, AVOCADO, BBPSO} en M15 y en MN), episodios pareados por (celda, semilla):
  éxito  = exito_real (todos llegan de verdad, sin contacto). Δ = media de la diferencia pareada. p unilateral (H1: Δ > 0) por
           remuestreo pareado ESTRATIFICADO por celda (4000 réplicas); Holm a α = 0.025 sobre las 6.
  contactos: Δ = p_A − p_B (episodios con contacto). No inferioridad: límite superior de Newcombe (puntaje híbrido, pareado) ≤ margen.
           Implementación: Bonferroni a α = 0.025/6 unilateral (más conservador que Holm; declarado).
  «V15a supera a X en F» ⇔ éxito rechaza H0 tras Holm Y contactos no inferior (intersección-unión, sin corrección entre ambas).
Secundarias (descriptivas, IC 97.5 % bilateral por remuestreo estratificado): V15a − B1 (aporte del RL), B1 − comparador, brazo|M15 −
brazo|MN, brazos _R y M0; exito, P_ok (|Δσ| ≥ 0.5), media restringida del tiempo de llegada (censura en T_max), titubeo, giro en el
sitio, recorrido/recta, intervenciones de capas, LLEGO_PROXIMIDAD, cómputo.
Uso: .venv-rl/bin/python -m despliegue_marco.analizar_sim RUTA_JSON [--margen 0.005] [--salida RUTA.md]
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

NB = 4000
ALFA = 0.025
COMPARADORES = ('ORCA', 'AVOCADO', 'BBPSO')
Z = None


def _z(a):
    from statistics import NormalDist
    return NormalDist().inv_cdf(1 - a)


def wilson(x, n, z):
    if n == 0:
        return 0.0, 1.0
    p = x / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def newcombe_pareado(xa, xb, z):
    """IC de p_A − p_B para proporciones pareadas (Newcombe 1998, método 10). xa, xb: arrays 0/1 pareados."""
    xa, xb = np.asarray(xa, int), np.asarray(xb, int)
    n = len(xa)
    a = int(np.sum((xa == 1) & (xb == 1)))
    b = int(np.sum((xa == 1) & (xb == 0)))
    c = int(np.sum((xa == 0) & (xb == 1)))
    d = n - a - b - c
    pA, pB = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n, z)
    l2, u2 = wilson(a + c, n, z)
    den = (a + b) * (c + d) * (a + c) * (b + d)
    if den == 0:
        phi = 0.0
    else:
        num = a * d - b * c
        num = max(num - n / 2.0, 0.0) if num > 0 else num
        phi = num / math.sqrt(den)
    D = pA - pB
    L = D - math.sqrt(max(0.0, (pA - l1) ** 2 - 2 * phi * (pA - l1) * (u2 - pB) + (u2 - pB) ** 2))
    U = D + math.sqrt(max(0.0, (u1 - pA) ** 2 - 2 * phi * (u1 - pA) * (pB - l2) + (pB - l2) ** 2))
    return D, L, U, dict(a=a, b=b, c=c, d=d, n=n)


def holm(ps, alfa):
    orden = np.argsort(ps)
    m = len(ps)
    rech = [False] * m
    padj = [None] * m
    run = 0.0
    for k, i in enumerate(orden):
        run = max(run, min(1.0, (m - k) * ps[i]))
        padj[i] = run
    for k, i in enumerate(orden):
        if ps[i] <= alfa / (m - k):
            rech[i] = True
        else:
            break
    return rech, padj


def cargar(ruta):
    R = json.loads(Path(ruta).read_text())
    B = {}
    for brazo, M in R['brazos'].items():
        ok = [m for m in M if 'error' not in m]
        B[brazo] = {(m['tipo'], m.get('familia_celda', 'mezcla'), m['semilla']): m for m in ok}
    return R, B


def pares(B, a, b):
    ks = sorted(set(B[a]) & set(B[b]))
    return ks, [B[a][k] for k in ks], [B[b][k] for k in ks]


def estratos(ks):
    s = defaultdict(list)
    for i, k in enumerate(ks):
        s[(k[0], k[1])].append(i)
    return [np.array(v) for v in s.values()]


def boot_estrat(d, est, nb=NB, semilla=129):
    rng = np.random.default_rng(semilla)
    d = np.asarray(d, float)
    out = np.empty(nb)
    for r in range(nb):
        idx = np.concatenate([e[rng.integers(0, len(e), len(e))] for e in est])
        out[r] = d[idx].mean()
    return out


# ---------------------------------------------------------------------------------------------- medidas por episodio
def exito_real(m):
    return float(m['exito_real'])


def contacto(m):
    return float(m['contacto'] is not None)


def contacto_robot(m):
    return float(m['contacto'] == 'robot')


def t_restringido(m):
    T = m['T_max']
    return float(np.mean([min(t, T) if t is not None else T for t in m['T_llegada']]))


def frac_robots(m):
    return float(np.mean([t is not None for t in m['T_llegada']]))


def media(f, M):
    return float(np.mean([f(m) for m in M])) if M else float('nan')


def p_ok(M):
    ok = sum(m['p_ok'][0] for m in M)
    tot = sum(m['p_ok'][1] for m in M)
    return ok / tot if tot else float('nan'), tot


def capas_suma(M, clave):
    return int(sum(c.get(clave, 0) for m in M for c in m.get('capas_n', [])))


def resumen_brazo(M):
    po, nconf = p_ok(M)
    return dict(n=len(M), exito=media(lambda m: float(m['exito']), M), exito_real=media(exito_real, M),
                robots_llegan=media(frac_robots, M), contactos=media(contacto, M), contactos_robot=media(contacto_robot, M),
                T_restringido=media(t_restringido, M), P_ok=po, conflictos=nconf,
                titubeo_dec_min=float(np.mean([x for m in M for x in m['inv_dec_por_min']])),
                giro_sitio=float(np.median([x for m in M for x in m['frac_giro_sitio']])),
                recorrido_recta=float(np.nanmedian([x for m in M for x in m['recorrido_recta'] if x is not None] or [np.nan])),
                llegada_proximidad=capas_suma(M, 'llegada_proximidad'), escudo_frac=float(np.mean([x for m in M for x in m['frac_escudo']])),
                c5=capas_suma(M, 'desbloqueo') + capas_suma(M, 'escape'), c5n=capas_suma(M, 'c5n_disparo'),
                inv_final=capas_suma(M, 'inv_final'), v_min=capas_suma(M, 'v_min_sube') + capas_suma(M, 'v_min_cero'),
                seg_cpu_ep=float(np.mean([m['seg_cpu'] for m in M])))


def diferencia(B, a, b, f, nivel=0.975):
    ks, MA, MB = pares(B, a, b)
    d = np.array([f(x) - f(y) for x, y in zip(MA, MB)])
    bs = boot_estrat(d, estratos(ks))
    al = (1 - nivel) / 2
    return float(d.mean()), float(np.quantile(bs, al)), float(np.quantile(bs, 1 - al)), len(ks), bs


def primarias(B, margen):
    filas = []
    for F in ('M15', 'MN'):
        for X in COMPARADORES:
            a, b = 'V15a|' + F, '%s|%s' % (X, F)
            if a not in B or b not in B:
                continue
            D, lo, hi, n, bs = diferencia(B, a, b, exito_real)
            p = float((np.sum(bs <= 0.0) + 1) / (len(bs) + 1))
            ks, MA, MB = pares(B, a, b)
            zc = _z(ALFA / 6)
            Dc, Lc, Uc, tab = newcombe_pareado([contacto(m) for m in MA], [contacto(m) for m in MB], zc)
            filas.append(dict(marco=F, comparador=X, n=n, d_exito=D, ic_exito=[lo, hi], p_exito=p, d_contacto=Dc, ic_contacto=[Lc, Uc],
                              tabla_contacto=tab, no_inferior=Uc <= margen))
    rech, padj = holm([r['p_exito'] for r in filas], ALFA)
    for r, h, pa in zip(filas, rech, padj):
        r['holm_rechaza'] = bool(h)
        r['p_holm'] = pa
        r['supera'] = bool(h and r['no_inferior'])
    return filas


def secundarias(B):
    out = []
    planes = []
    for F in ('M15', 'MN'):
        planes.append(('aporte RL', 'V15a|' + F, 'B1|' + F))
        planes.append(('regla a mano', 'B1h|' + F, 'B1|' + F))
        for X in COMPARADORES:
            planes.append(('N13 sin RL − comparador', 'B1|' + F, '%s|%s' % (X, F)))
            planes.append(('V15a − reajustado', 'V15a|' + F, '%s_R|%s' % (X, F)))
    for P in ('V15a', 'B1', 'B1h') + COMPARADORES:
        planes.append(('sensibilidad al marco', P + '|M15', P + '|MN'))
    for P in ('B1',) + COMPARADORES:
        planes.append(('MN − puro', P + '|MN', P + '|M0'))
    for nombre, a, b in planes:
        if a not in B or b not in B:
            continue
        r = dict(tipo=nombre, a=a, b=b)
        for etq, f in (('exito_real', exito_real), ('contacto', contacto), ('T_restringido', t_restringido), ('robots_llegan', frac_robots)):
            D, lo, hi, n, _ = diferencia(B, a, b, f)
            r[etq] = [D, lo, hi]
            r['n'] = n
        out.append(r)
    return out


def potencia(B, margen):
    """con las tasas del piloto: ancho del IC de Δéxito y límite superior de Newcombe esperados para varios n por brazo."""
    res = []
    for F in ('M15', 'MN'):
        for X in COMPARADORES:
            a, b = 'V15a|' + F, '%s|%s' % (X, F)
            if a not in B or b not in B:
                continue
            ks, MA, MB = pares(B, a, b)
            d = np.array([exito_real(x) - exito_real(y) for x, y in zip(MA, MB)])
            ca = np.array([contacto(m) for m in MA])
            cb = np.array([contacto(m) for m in MB])
            fila = dict(marco=F, comparador=X, n_piloto=len(ks), d_exito=float(d.mean()), sd=float(d.std(ddof=1)),
                        p_cont_a=float(ca.mean()), p_cont_b=float(cb.mean()), por_n={})
            for n in (400, 800, 1200, 1600, 2400):
                semi = _z(ALFA) * fila['sd'] / math.sqrt(n)
                rep = int(math.ceil(n / len(ks)))
                Dc, Lc, Uc, _ = newcombe_pareado(np.tile(ca, rep)[:n], np.tile(cb, rep)[:n], _z(ALFA / 6))
                fila['por_n'][n] = dict(semiancho_exito=semi, LS_contactos=Uc)
            res.append(fila)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('ruta')
    ap.add_argument('--margen', type=float, default=0.005)
    ap.add_argument('--potencia', action='store_true')
    ap.add_argument('--salida', default=None)
    a = ap.parse_args(argv)
    R, B = cargar(a.ruta)
    out = dict(fuente=a.ruta, banco=R['banco'], margen=a.margen, brazos={b: resumen_brazo(list(M.values())) for b, M in B.items()})
    if a.potencia:
        out['potencia'] = potencia(B, a.margen)
    else:
        out['primarias'] = primarias(B, a.margen)
        out['secundarias'] = secundarias(B)
    print('%-14s %5s %7s %7s %7s %7s %6s %6s %7s %6s %6s %5s %5s' % ('brazo', 'n', 'éx_real', 'robots', 'contac', 'T_rest', 'P_ok',
                                                                   'giro', 'escudo', 'C5', 'C5n', 'LLprox', 'cpu'))
    for b, s in out['brazos'].items():
        print('%-14s %5d %7.3f %7.3f %7.3f %7.1f %6.3f %6.3f %7.3f %6d %6d %5d %5.1f' % (
            b, s['n'], s['exito_real'], s['robots_llegan'], s['contactos'], s['T_restringido'], s['P_ok'], s['giro_sitio'], s['escudo_frac'],
            s['c5'], s['c5n'], s['llegada_proximidad'], s['seg_cpu_ep']))
    if a.potencia:
        for f in out['potencia']:
            print('POTENCIA %s V15a−%s: Δéxito %.3f sd %.3f contactos %.3f vs %.3f | %s' % (
                f['marco'], f['comparador'], f['d_exito'], f['sd'], f['p_cont_a'], f['p_cont_b'],
                ' '.join('n=%d: ±%.3f, LS %.4f' % (n, v['semiancho_exito'], v['LS_contactos']) for n, v in f['por_n'].items())))
    else:
        for r in out['primarias']:
            print('PRIMARIA %s V15a−%-8s n=%d Δéxito_real %+.3f [%.3f, %.3f] p=%.4f Holm %s | Δcontacto %+.4f [%.4f, %.4f] NI(≤%.3f) %s => %s' % (
                r['marco'], r['comparador'], r['n'], r['d_exito'], r['ic_exito'][0], r['ic_exito'][1], r['p_exito'],
                'rechaza' if r['holm_rechaza'] else 'no', r['d_contacto'], r['ic_contacto'][0], r['ic_contacto'][1], a.margen,
                'sí' if r['no_inferior'] else 'no', 'SUPERA' if r['supera'] else 'no se demuestra'))
        for r in out['secundarias']:
            print('SEC %-26s %-14s − %-14s éxito_real %+.3f [%+.3f, %+.3f]  contacto %+.4f [%+.4f, %+.4f]  T %+.1f [%+.1f, %+.1f]' % (
                r['tipo'], r['a'], r['b'], *r['exito_real'], *r['contacto'], *r['T_restringido']))
    sal = Path(a.salida) if a.salida else Path(a.ruta).with_suffix('.analisis.json')
    sal.write_text(json.dumps(out, default=float, indent=1))
    print('guardado', sal)


if __name__ == '__main__':
    main()
