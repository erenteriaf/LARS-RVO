"""[v15c] Confirmatorio de V15 según el PRERREGISTRO de findings §AAAAAA-109 (escrito después de congelar v15/, fuera del paquete para no
tocar su hash; sólo importa v15 y lo verifica contra rl/results/v15/protocol.json antes de correr).

Por modelo (alfa, mov) y banco (143 M y 144 M; las dos réplicas deben pasar), episodios PAREADOS en los brazos B1, B1h, V15 y abl de cada
variante (aprendida, mano) y V14 desplegado (V14a para α, V14m para M):
  celdas: mezcla × σ 'heterogeneo' (n_h), 'extremos' {1,1,0,0} (n_e), 'iguales' (n_i); intercambio ×4 de la GUI × 'extremos' (n_g).
  base + 0…: heterogéneo; +100 000: extremos; +200 000: iguales; +300 000: GUI.
Hipótesis (IC 97.5 % por remuestreo pareado de episodios, 4000 réplicas; σ 'iguales' sólo para RF5/costo/desempate descriptivo):
  H-S  (compuerta) contactos ≤ 1.5 % y diferencia con B1h: límite superior ≤ +0.5 pp.
  H-P1 (aprendida) P_ok − P_ok(abl): límite inferior ≥ +0.10 y P_ok − P_ok(B1h): límite inferior > 0      [conflictos |Δσ| ≥ 0.5]
  H-P2 (mano)      P_ok − P_ok(B1h): límite inferior ≥ −0.05
  RF5  titubeo enviado ≤ B1h + 0.3/min (límite superior); titubeo de decisión − B1h: límite superior ≤ +0.5/min
  Costo  T medio / B1h: límite superior ≤ 1.10 (aprendida), ≤ 1.03 (mano)
  RF6  medianas: recorrido/recta ≤ B1h + 0.05 y giro excedente ≤ B1h (descriptivo de medianas, sin IC)
  Holm sobre {H-P1, H-P2} por modelo (se informan los p unilaterales por remuestreo y la decisión ajustada).
Uso (desde theory_sim): .venv-rl/bin/python -m v15c.confirmatorio --modelo alfa [--bancos 143,144] [--procesos 16]
Salida: rl/results/v15/confirmatorio_<modelo>.json (por episodio incluido). No relaja nada: informa PASA/FALLA por hipótesis y banco.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from v15 import evaluar as EV
from v15 import exportar as EX  # noqa: F401
from v15 import mappo as MP
from v15 import protocolo as PT
from v15 import red as RD

NIVEL, NB = 0.975, 4000
CELDAS = (('heterogeneo', None, None, 0), ('extremos', None, None, 100_000), ('iguales', None, None, 200_000),
          ('extremos', 'gui_intercambio', 4, 300_000))


def _pesos(modelo, variante):
    import torch
    ruta = PT.RESULTADOS / modelo / ('politica_seleccionada_%s.npz' % variante)
    P = dict(np.load(ruta, allow_pickle=False))
    a = RD.Actor(RD.D_ACC, variante)
    sd = {k[3:].replace('__', '.'): torch.tensor(v, dtype=torch.float32) for k, v in P.items() if k.startswith('p__')}
    a.load_state_dict(sd)
    return MP._pesos_a_bytes(a)


def _boot(f, M_list, nb=NB, semilla=0):
    """estadístico f(lista de brazos de episodios) y su distribución por remuestreo pareado de episodios."""
    n = len(M_list[0])
    rng = np.random.default_rng(semilla)
    est = f(*[np.arange(n)])
    bs = np.array([f(rng.integers(0, n, n)) for _ in range(nb)])
    return est, bs


def _ic(bs):
    al = (1 - NIVEL) / 2
    return [float(np.quantile(bs, al)), float(np.quantile(bs, 1 - al))]


def correr_banco(modelo, banco, n, procesos):
    base = banco * 1_000_000
    v14 = 'V14a' if modelo == 'alfa' else 'V14m'
    pesos = {v: _pesos(modelo, v) for v in ('aprendida', 'mano')}
    EP = {}
    for tipo, fam, N, d in CELDAS:
        k = (tipo, fam or 'mezcla')
        nn = n[tipo if fam is None else 'gui']
        sem = list(range(base + d, base + d + nn))
        r = EV.correr(None, modelo, 'aprendida', ['B1', 'B1h', v14], 'mezcla', sem, tipo, procesos, fam, N)
        for b, M in r.items():
            EP[(b,) + k] = M
        for v in ('aprendida', 'mano'):
            r = EV.correr(pesos[v], modelo, v, ['V15', 'abl'], 'mezcla', sem, tipo, procesos, fam, N)
            EP[('V15_' + v,) + k] = r['V15']
            EP[('abl_' + v,) + k] = r['abl']
    return EP


def junta(EP, brazo, tipos=('heterogeneo', 'extremos', 'iguales'), fams=('mezcla', 'gui_intercambio')):
    return [m for (b, t, f), M in EP.items() if b == brazo and t in tipos and f in fams for m in M]


def hipotesis(EP):
    HET = ('heterogeneo', 'extremos')
    out = {}
    cont = lambda M: np.array([m['contacto'] is not None for m in M], float)   # noqa: E731
    B1h_all = junta(EP, 'B1h')
    for v in ('aprendida', 'mano'):
        V, A = junta(EP, 'V15_' + v), junta(EP, 'abl_' + v)
        Vh, Ah, Bh = junta(EP, 'V15_' + v, HET), junta(EP, 'abl_' + v, HET), junta(EP, 'B1h', HET)
        h = {}
        cV, cB = cont(V), cont(B1h_all)
        e, bs = _boot(lambda i: cV[i].mean(), [V])
        e2, bs2 = _boot(lambda i: (cV[i] - cB[i]).mean(), [V])
        h['H-S'] = dict(tasa=float(e), ic=_ic(bs), dif_B1h=float(e2), ic_dif=_ic(bs2), pasa=bool(_ic(bs)[1] <= 0.015 and _ic(bs2)[1] <= 0.005))
        ok = lambda M: (np.array([m['p_ok'][0] for m in M], float), np.array([m['p_ok'][1] for m in M], float))   # noqa: E731
        (oV, tV), (oA, tA), (oB, tB) = ok(Vh), ok(Ah), ok(Bh)
        pk = lambda o, t, i: o[i].sum() / max(t[i].sum(), 1)   # noqa: E731
        dA, bA = _boot(lambda i: pk(oV, tV, i) - pk(oA, tA, i), [Vh])
        dB, bB = _boot(lambda i: pk(oV, tV, i) - pk(oB, tB, i), [Vh])
        res = dict(P_ok=float(pk(oV, tV, np.arange(len(Vh)))), P_ok_abl=float(pk(oA, tA, np.arange(len(Vh)))),
                   P_ok_B1h=float(pk(oB, tB, np.arange(len(Vh)))), conflictos=int(tV.sum()),
                   dif_abl=float(dA), ic_abl=_ic(bA), p_abl=float((bA <= 0.10).mean()),
                   dif_B1h=float(dB), ic_B1h=_ic(bB), p_B1h=float((bB <= (0.0 if v == 'aprendida' else -0.05)).mean()))
        if v == 'aprendida':
            res['pasa'] = bool(res['ic_abl'][0] >= 0.10 and res['ic_B1h'][0] > 0.0)
            h['H-P1'] = res
        else:
            res['pasa'] = bool(res['ic_B1h'][0] >= -0.05)
            h['H-P2'] = res

        def tasa(M, k):
            return np.array([sum(m[k]) for m in M], float), np.array([sum(m['t_nav']) / 60.0 for m in M], float)
        (eS, mS), (eSB, mSB) = tasa(V, 'inv_sis'), tasa(B1h_all, 'inv_sis')
        (eD, mD), (eDB, mDB) = tasa(V, 'inv_dec'), tasa(B1h_all, 'inv_dec')
        r = lambda e_, m_, i: e_[i].sum() / max(m_[i].sum(), 1e-9)   # noqa: E731
        s1, b1 = _boot(lambda i: r(eS, mS, i) - r(eSB, mSB, i), [V])
        s2, b2 = _boot(lambda i: r(eD, mD, i) - r(eDB, mDB, i), [V])
        h['RF5'] = dict(enviado_dif_B1h=float(s1), ic_enviado=_ic(b1), decision_dif_B1h=float(s2), ic_decision=_ic(b2),
                        pasa=bool(_ic(b1)[1] <= 0.3 and _ic(b2)[1] <= 0.5))
        TV, TB = np.array([m['T_medio'] for m in V]), np.array([m['T_medio'] for m in B1h_all])
        c, bc = _boot(lambda i: TV[i].mean() / TB[i].mean(), [V])
        lim = 1.10 if v == 'aprendida' else 1.03
        h['costo'] = dict(razon_T=float(c), ic=_ic(bc), limite=lim, pasa=bool(_ic(bc)[1] <= lim))
        rv, rb = EV.resumen(V), EV.resumen(B1h_all)
        h['RF6'] = dict(recorrido_V15=rv['recorrido_recta_mediana'], recorrido_B1h=rb['recorrido_recta_mediana'],
                        giro_exc_V15=rv['giro_excedente_mediana'], giro_exc_B1h=rb['giro_excedente_mediana'],
                        pasa=bool(rv['recorrido_recta_mediana'] <= rb['recorrido_recta_mediana'] + 0.05
                                  and rv['giro_excedente_mediana'] <= rb['giro_excedente_mediana']))
        h['resumen'] = rv
        out[v] = h
    # Holm sobre H-P1 (aprendida) y H-P2 (mano), p unilaterales por remuestreo (componente decisiva de cada una)
    ps = {'H-P1': max(out['aprendida']['H-P1']['p_abl'], out['aprendida']['H-P1']['p_B1h']), 'H-P2': out['mano']['H-P2']['p_B1h']}
    orden = sorted(ps, key=ps.get)
    holm, seguir = {}, True
    for k, nombre in enumerate(orden):
        rech = seguir and ps[nombre] <= (1 - NIVEL) * 2 / (len(orden) - k)
        holm[nombre] = dict(p=ps[nombre], rechaza_nula=bool(rech))
        seguir = seguir and rech
    out['holm'] = holm
    out['contraste_aprendida_vs_mano'] = dict(
        P_ok_aprendida=out['aprendida']['H-P1']['P_ok'], P_ok_mano=out['mano']['H-P2']['P_ok'],
        T_aprendida=out['aprendida']['resumen']['T_medio'], T_mano=out['mano']['resumen']['T_medio'])
    return out


def main(modelo, bancos=(143, 144), procesos=16, n=None):
    PT.verificar()
    n = n or dict(heterogeneo=480, extremos=480, iguales=240, gui=240)
    res = dict(modelo=modelo, bancos=list(bancos), n=n, nivel=NIVEL, por_banco={})
    for b in bancos:
        EP = correr_banco(modelo, b, n, procesos)
        res['por_banco'][str(b)] = dict(hipotesis=hipotesis(EP), episodios={'|'.join(k): v for k, v in EP.items()})
    for v, Hs in (('aprendida', ('H-S', 'H-P1', 'RF5', 'costo', 'RF6')), ('mano', ('H-S', 'H-P2', 'RF5', 'costo', 'RF6'))):
        res.setdefault('veredicto', {})[v] = {h: all(res['por_banco'][str(b)]['hipotesis'][v][h]['pasa'] for b in bancos) for h in Hs}
    sal = PT.RESULTADOS / ('confirmatorio_%s.json' % modelo)
    Path(sal).write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res['veredicto'], indent=1))
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--modelo', choices=('alfa', 'mov'), required=True)
    ap.add_argument('--bancos', default='143,144')
    ap.add_argument('--procesos', type=int, default=16)
    a = ap.parse_args()
    main(a.modelo, tuple(int(x) for x in a.bancos.split(',')), a.procesos)
