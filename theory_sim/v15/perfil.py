"""[v15] V14: perfil de variables de entorno (único sitio que resuelve los valores por defecto). Se lee AL IMPORTAR.

V13B_PERFIL = 'orig' (por defecto) | 'v14'. Cada variable V13B_* definida explícitamente en el entorno manda sobre el perfil; si no está
definida toma el valor por defecto del perfil. Los módulos (escudo, percepcion, params, nominal) leen sus variables con `valor(nombre)`,
nunca directamente de os.environ, y validan el valor.

`RESUMEN` (dict de cadenas: perfil + valor efectivo de cada variable) se registra en el protocolo y se comprueba en cada trabajador.
"""
import os

PERFILES = {
    'orig': {
        'V13B_PISTA': 'segmento', 'V13B_ESTR': 'r2', 'V13B_CAUTELA': 'orig', 'V13B_ALFA': 'orig', 'V13B_T_INV': '1.0',
        'V13B_T_NH': '0.70', 'V13B_TIPO': 'orig', 'V13B_DIR': 'orig', 'V15_R_ROBOT': '0.10',
    },
    'v14': {
        'V13B_PISTA': 'radial', 'V13B_ESTR': 'r2', 'V13B_CAUTELA': '0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85',   # v14r: margen ORCA y 2.º término a la mitad
        'V13B_ALFA': '0.5,0.5,0.5', 'V13B_T_INV': '3', 'V13B_T_NH': '1.4', 'V13B_TIPO': 'orig', 'V13B_DIR': 'orig',
        'V15_R_ROBOT': '0.10',
    },
    # [v15] perfil de V15: el de v14 (v14r/v14s) con el radio entre robots DESPLEGADO (0.18 m) dentro del perfil (congelado y
    # comprobado en cada trabajador). La regla α(σ) NO va aquí: es la VARIANTE (campo de configuración, ver params.VARIANTES).
    'v15': {
        'V13B_PISTA': 'radial', 'V13B_ESTR': 'r2', 'V13B_CAUTELA': '0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85',
        'V13B_ALFA': '0.5,0.5,0.5', 'V13B_T_INV': '0', 'V13B_T_NH': '1.4', 'V13B_TIPO': 'orig', 'V13B_DIR': 'orig',
        'V15_R_ROBOT': '0.18',   # T_INV del nominal = 0 (a bordo: --t-inv-nominal 0; el bloqueo lo hace C2 en capas.py)
    },
}

PERFIL = os.environ.get('V13B_PERFIL', 'v15').strip()   # [v15] por omisión el perfil de V15
if PERFIL not in PERFILES:
    raise ValueError('V13B_PERFIL=%r no es uno de %s' % (PERFIL, tuple(PERFILES)))

VALORES = {k: os.environ.get(k, v).strip() for k, v in PERFILES[PERFIL].items()}
EXPLICITAS = sorted(k for k in PERFILES[PERFIL] if k in os.environ)
RESUMEN = dict(V13B_PERFIL=PERFIL, **VALORES)


def valor(nombre):
    """valor efectivo (cadena) de una variable V13B_*."""
    return VALORES[nombre]


def comprobar(esperado):
    """aborta si el perfil efectivo de este proceso no es `esperado` (dict como RESUMEN)."""
    if dict(esperado) != RESUMEN:
        raise RuntimeError('perfil efectivo distinto del esperado: este proceso %s, esperado %s' % (RESUMEN, dict(esperado)))
