"""[v15] V14 (sobre V13 fase 2): congelación del protocolo. `congelar(cfg)` escribe rl/results/v15/protocol.json con el sha256 de TODOS los
v14r/*.py, el perfil efectivo (`perfil.RESUMEN`), los hiperparámetros, las semillas y el presupuesto; `verificar()` aborta si algún
archivo cambió, si apareció/desapareció un .py o si el perfil efectivo de este proceso no es el congelado. rl/results/v15/ es sólo para
datos (se comprueba que no contenga .py)."""
import hashlib
import json
import time
from pathlib import Path

from v15 import perfil as PF

V13 = Path(__file__).resolve().parent
RAIZ = V13.parent
RESULTADOS = RAIZ / 'rl' / 'results' / 'v15'

SEMILLAS = {          # [v15, MET-7] bancos NUEVOS 140–149 M (los paquetes anteriores rechazan >= 140 M)
    'alfa_A': [141_000_000 + 10_000 * k for k in range(3)],
    'alfa_B': [141_100_000 + 10_000 * k for k in range(3)],     # la MISMA para las dos variantes (B pareada)
    'mov_A': [141_200_000 + 10_000 * k for k in range(3)],
    'mov_B': [141_300_000 + 10_000 * k for k in range(3)],
    'validacion': [142_000_000, 142_009_999],
    'confirmatorio_no_tocar': [143_000_000, 144_999_999],
    'reserva_no_tocar': [145_000_000, 145_999_999],
    'figuras': [146_000_000, 146_999_999],
    'desarrollo_calibracion_oraculo_humo': [140_000_000, 140_999_999],
}


def hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(V13.glob('*.py'))}


def _sin_py(dirr):
    malos = [str(p) for p in Path(dirr).rglob('*.py')] if Path(dirr).exists() else []
    if malos:
        raise RuntimeError('%s no debe contener .py: %s' % (dirr, malos))


def congelar(cfg, ruta=None, sobrescribir=False):
    ruta = Path(ruta) if ruta else RESULTADOS / 'protocol.json'
    if ruta.exists() and not sobrescribir:
        raise RuntimeError('el protocolo ya está congelado en %s' % ruta)
    _sin_py(ruta.parent)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = dict(congelado_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), sha256=hashes(), perfil=PF.RESUMEN, cfg=cfg,
               semillas=SEMILLAS)
    ruta.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return doc


def verificar(ruta=None):
    ruta = Path(ruta) if ruta else RESULTADOS / 'protocol.json'
    doc = json.loads(ruta.read_text())
    act = hashes()
    if act != doc['sha256']:
        dif = sorted(set(act) ^ set(doc['sha256']) | {k for k in act if k in doc['sha256'] and act[k] != doc['sha256'][k]})
        raise RuntimeError('protocolo NO verificado: cambiaron %s' % dif)
    if doc.get('perfil') != PF.RESUMEN:
        raise RuntimeError('protocolo NO verificado: perfil efectivo %s, congelado %s' % (PF.RESUMEN, doc.get('perfil')))
    _sin_py(ruta.parent)
    return doc
