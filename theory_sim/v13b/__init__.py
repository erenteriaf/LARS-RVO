"""V13: simulador, percepción egocéntrica, nominal N13 y escudo E13 (v13/ESPEC_IMPLEMENTACION.md).

La caché de numba se dirige a v13b/.numba_cache para no escribir en los __pycache__ de otras versiones (v12 usa cache=True) [regla §0].
"""
import os

os.environ.setdefault('NUMBA_CACHE_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.numba_cache'))
