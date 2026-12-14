"""V13b: evaluación de DESARROLLO de las variantes R1 (escudo, V13B_PISTA) y R2 (percepción, V13B_ESTR) con episodios pareados.

Brazos: 'B1' (N13 + E13, sin política) y 'V13-M' (política V13-M de v13, LEÍDA de rl/results/v13/mov/B/seed2/chk.pt: la red no
cambia). Cada variante es un par (PISTA, ESTR); como los módulos leen la variante de las variables de entorno AL IMPORTAR, cada
variante corre en su PROPIO ProcessPoolExecutor (contexto spawn) creado después de fijar os.environ (los hijos lo heredan), y el
trabajador comprueba que cargó la variante pedida (si no, aborta).

Salida (JSON): episodios[variante][brazo] = métricas por episodio; resumen[variante][brazo][estrato | 'todos'] = evaluar.resumen;
pareado[variante][brazo][estrato | 'todos'] = razón pareada de J_σ y diferencia pareada de contactos frente a (orig/orig, B1).
Nunca escribe en rl/results/v13/ (por defecto, rl/results/v14r/).

Uso (desde theory_sim; la rejilla de desarrollo por defecto es 130 600 000 + 10 000·e + k, k < 1000):
  .venv-rl/bin/python -m v14s.dev [--variantes orig/orig,orig/r2,radial/r2,segmento/r2] [--base 130600000] [--paso 10000] [--n 1000]
                                 [--semillas_json lista.json] [--salida rl/results/v14r/dev.json] [--procesos 16]
"""
import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from v14s import entorno as EN
from v14s import escudo as ES
from v14s import evaluar as EV
from v14s import mappo as MP
from v14s import percepcion as PE
from v14s import red as RD

RAIZ = Path(__file__).resolve().parent.parent
CHK_V13M = RAIZ / 'rl' / 'results' / 'v13' / 'mov' / 'B' / 'seed2' / 'chk.pt'
PROHIBIDO = RAIZ / 'rl' / 'results' / 'v13'
SALIDA = RAIZ / 'rl' / 'results' / 'v14r' / 'dev.json'
ESTRATOS = ('nominal', 'medido', 'mezcla')
BRAZOS = ('B1', 'V13-M')
REF = (('orig', 'orig'), 'B1')
VARIANTES = (('orig', 'orig'), ('orig', 'r2'), ('radial', 'r2'), ('segmento', 'r2'))


def nombre(var):
    return '%s/%s' % var


def semillas_rejilla(base=130_600_000, paso=10_000, n=1000):
    """[(estrato, semilla, tipo)]: base + paso·e + k (e = nominal, medido, mezcla), k < n; primera mitad 'simetrico', segunda
    'heterogeneo' (como evaluar.semillas_confirmatorio)."""
    if n > paso:
        raise ValueError('n > paso: las rejillas de estratos se solaparían')
    out = []
    for e, est in enumerate(ESTRATOS):
        b = base + paso * e
        out += [(est, b + k, 'simetrico' if k < n // 2 else 'heterogeneo') for k in range(n)]
    return out


def _pesos_v13m():
    ck = torch.load(str(CHK_V13M), map_location='cpu', weights_only=False)
    a = RD.Actor(2)
    a.load_state_dict(ck['actor'])
    return MP._pesos_a_bytes(a)


def _comprobar_variante(var):
    if (ES.PISTA, PE.ESTR) != tuple(var):
        raise RuntimeError('el trabajador cargó la variante %s/%s y se pidió %s' % (ES.PISTA, PE.ESTR, nombre(var)))


def _trabajo(args):
    """un episodio de un brazo con la variante `var` (que debe ser la que cargó este proceso)."""
    var, brazo, pesos, estrato, semilla, tipo = args
    _comprobar_variante(var)
    if brazo == 'B1':
        m = EV._uno((None, 'mov', 'B1', estrato, semilla, tipo))
    else:
        m = EV._uno((pesos, 'mov', 'V13', estrato, semilla, tipo))
    m['tipo'] = tipo
    m['variante'] = nombre(var)
    m['brazo'] = brazo
    return m


def _paridad_uno(args):
    """[prueba de paridad] métricas de un episodio con v13 o con v14r (este proceso debe tener V13B_PISTA=orig, V13B_ESTR=orig)."""
    version, brazo, pesos, estrato, semilla, tipo = args
    _comprobar_variante(('orig', 'orig'))
    if version == 'v13':
        from v13 import evaluar as EVx
    else:
        EVx = EV
    m = EVx._uno((pesos, 'mov', brazo, estrato, semilla, tipo))
    return {k: m[k] for k in ('contacto', 't_fin', 'holgura_min', 'J_sigma', 'exito', 'T_llegada')}


def pool(var, procesos):
    """ProcessPoolExecutor (spawn) con V13B_PISTA / V13B_ESTR = var en el entorno heredado. Se restaura os.environ al crear."""
    viejo = {k: os.environ.get(k) for k in ('V13B_PISTA', 'V13B_ESTR')}
    os.environ['V13B_PISTA'], os.environ['V13B_ESTR'] = var
    try:
        ex = ProcessPoolExecutor(procesos, initializer=MP._ini_trabajador, mp_context=MP.mp.get_context('spawn'))
        # se arrancan TODOS los procesos ahora (con el entorno fijado), no al primer envío
        list(ex.map(_vacio, range(procesos), chunksize=1))
    finally:
        for k, v in viejo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return ex


def _vacio(_):
    time.sleep(0.2)
    return (ES.PISTA, PE.ESTR)


def _agrupar(semillas):
    """lista [(estrato, semilla, tipo)] -> {estrato: [...]} conservando el orden."""
    out = {}
    for est, s, tipo in semillas:
        out.setdefault(est, []).append((est, int(s), tipo))
    return out


def correr(variantes, semillas_por_estrato, salida, procesos=16, brazos=BRAZOS):
    """variantes: [(PISTA, ESTR)]; semillas_por_estrato: {estrato: [semilla o (estrato, semilla, tipo)]} o lista [(estrato, semilla,
    tipo)] (con semillas sueltas, el tipo sale de la posición: primera mitad 'simetrico'); salida: ruta del JSON."""
    salida = Path(salida).resolve()
    if salida == PROHIBIDO or PROHIBIDO in salida.parents:
        raise ValueError('v14r no escribe en rl/results/v13/: %s' % salida)
    if isinstance(semillas_por_estrato, dict):
        lista = []
        for est, L in semillas_por_estrato.items():
            h = len(L) // 2
            for k, x in enumerate(L):
                lista.append(tuple(x) if isinstance(x, (tuple, list)) else (est, int(x), 'simetrico' if k < h else 'heterogeneo'))
    else:
        lista = [tuple(x) for x in semillas_por_estrato]
    for est, s, tipo in lista:
        if not EN.semilla_valida(s) or tipo not in ('simetrico', 'heterogeneo'):
            raise ValueError('semilla / tipo no válidos: %r' % ((est, s, tipo),))
    variantes = [tuple(v) for v in variantes]
    for v in variantes:
        if v[0] not in ES.PISTAS_VALIDAS or v[1] not in PE.ESTR_VALIDAS:
            raise ValueError('variante %r' % (v,))
    if REF[0] not in variantes:
        variantes = [REF[0]] + variantes                  # la referencia de los pareados siempre se corre
    pesos = _pesos_v13m() if 'V13-M' in brazos else None
    EP = {}
    t0 = time.time()
    for var in variantes:
        ex = pool(var, procesos)
        try:
            jobs = [(var, b, pesos if b == 'V13-M' else None, est, s, tipo) for b in brazos for (est, s, tipo) in lista]
            res = list(ex.map(_trabajo, jobs, chunksize=2))
        finally:
            ex.shutdown()
        EP[nombre(var)] = {b: [m for (_, bb, _, _, _, _), m in zip(jobs, res) if bb == b] for b in brazos}
        print('%s: %d episodios en %.0f s' % (nombre(var), len(jobs), time.time() - t0), flush=True)
    contacto = lambda m: m['contacto'] is not None      # noqa: E731
    ref = EP[nombre(REF[0])][REF[1]]
    estratos = list(dict.fromkeys(est for est, _, _ in lista))
    res = dict(variantes=[nombre(v) for v in variantes], brazos=list(brazos), referencia='%s|%s' % (nombre(REF[0]), REF[1]),
               n_episodios=len(lista), chk_v13m=str(CHK_V13M), resumen={}, pareado={}, episodios=EP)
    for vn, porb in EP.items():
        res['resumen'][vn], res['pareado'][vn] = {}, {}
        for b, M in porb.items():
            R, P = {}, {}
            for est in estratos + ['todos']:
                sel = [k for k, m in enumerate(M) if est == 'todos' or m['estrato'] == est]
                if not sel:
                    continue
                A = [M[k] for k in sel]
                B = [ref[k] for k in sel]
                R[est] = EV.resumen(A)
                P[est] = dict(razon_J=EV.razon_pareada(A, B), dif_contactos=EV.diferencia_pareada(A, B, contacto))
            res['resumen'][vn][b], res['pareado'][vn][b] = R, P
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(res, indent=1, default=float))
    return res


def imprimir(res):
    for vn in res['variantes']:
        for b in res['brazos']:
            for est, r in res['resumen'][vn][b].items():
                p = res['pareado'][vn][b][est]
                print('%-14s %-6s %-8s n=%4d éxito=%.3f contactos=%3d J=%.2f  r_J=%.4f [%.4f, %.4f]  Δcont=%+.4f [%+.4f, %+.4f]' % (
                    vn, b, est, r['n'], r['exito'], r['contactos'], r['J_sigma'], p['razon_J']['r'], *p['razon_J']['ic'],
                    p['dif_contactos']['diferencia'], *p['dif_contactos']['ic']))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--variantes', default=','.join(nombre(v) for v in VARIANTES), help='PISTA/ESTR separadas por comas')
    ap.add_argument('--base', type=int, default=130_600_000)
    ap.add_argument('--paso', type=int, default=10_000)
    ap.add_argument('--n', type=int, default=1000)
    ap.add_argument('--semillas_json', default=None, help='lista [[estrato, semilla, tipo], ...] en vez de la rejilla')
    ap.add_argument('--brazos', default=','.join(BRAZOS))
    ap.add_argument('--salida', default=str(SALIDA))
    ap.add_argument('--procesos', type=int, default=16)
    a = ap.parse_args(argv)
    variantes = [tuple(x.split('/')) for x in a.variantes.split(',') if x]
    if a.semillas_json:
        sem = [tuple(x) for x in json.loads(Path(a.semillas_json).read_text())]
    else:
        sem = semillas_rejilla(a.base, a.paso, a.n)
    res = correr(variantes, sem, a.salida, a.procesos, tuple(a.brazos.split(',')))
    imprimir(res)
    print('escrito', a.salida)


if __name__ == '__main__':
    main()
