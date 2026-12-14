"""[v15, MET-8] Calibración de los umbrales ANTES de congelar: brazos de referencia en el entorno V15 (banco 140 0xx xxx, desarrollo):
B1 (sin regla), B1h (regla a mano), V14a y V14m (desplegados). Estratos: 'mezcla' con σ 'heterogeneo', 'extremos' e 'iguales'; y la
formación de la arena (intercambio ×4 de la GUI) con σ 'extremos'. Escribe rl/results/v15/calibracion.json.
Uso: PYTHONPATH=. .venv-rl/bin/python -m v15.calibrar [--n 200] [--procesos 16]
"""
import argparse
import json

from v15 import evaluar as EV
from v15.protocolo import RESULTADOS

BASE = 140_000_000
BRAZOS = ['B1', 'B1h', 'V14a', 'V14m']


def main(n=200, procesos=16):
    celdas = [('heterogeneo', 'mezcla', None, None, BASE), ('extremos', 'mezcla', None, None, BASE + 10_000),
              ('iguales', 'mezcla', None, None, BASE + 20_000), ('extremos', 'mezcla', 'gui_intercambio', 4, BASE + 30_000)]
    out = {}
    for tipo, est, fam, N, b in celdas:
        sem = list(range(b, b + (n // 2 if tipo == 'iguales' else n)))
        r = EV.correr(None, 'alfa', 'aprendida', BRAZOS, est, sem, tipo, procesos, fam, N)
        clave = '%s|%s|%s' % (tipo, fam or 'mezcla', N or 'N')
        out[clave] = {br: dict(EV.resumen(M), p_ok_ic=EV.p_ok_ic(M), inv_dec_ic=EV.inv_ic(M)) for br, M in r.items()}
        out[clave]['B1h_menos_B1_p_ok'] = EV.dif_p_ok(r['B1h'], r['B1'])
        out[clave]['V14m_menos_B1_p_ok'] = EV.dif_p_ok(r['V14m'], r['B1'])
        print(clave, {br: (round(v['p_ok'], 3), round(v['J_sigma'], 2), round(v['inv_dec_por_min'], 1), round(v['inv_sis_por_min'], 2),
                           v['contactos'], round(v['exito_real'], 3)) for br, v in out[clave].items() if br in BRAZOS}, flush=True)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    (RESULTADOS / 'calibracion.json').write_text(json.dumps(out, indent=1, default=float))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=200)
    ap.add_argument('--procesos', type=int, default=16)
    a = ap.parse_args()
    main(a.n, a.procesos)
