"""[v14s, 2026-11-19] COPIA de v14r con R_ROBOT = 0.10 m: radio de protección de cada robot frente a OTROS robots (escudo: RZ de pistas
y tentativas; nominal: radio ORCA y discos de pistas no móviles). Paredes y estructura siguen con R_B = 0.2301. Sin reentrenar: mismas políticas.
Texto original de v14r:
V14r: copia de v13b con los MARGENES de seguridad a la mitad (decisión del usuario, 2026-11-18, tras la arena del 17).

Diferencias respecto de v13b (y NADA MÁS del comportamiento; R_B = 0.2301 m NO cambia):
  params.C0            0.05  -> 0.025   margen sobre el cuerpo en el escudo y en las restricciones duras del nominal
  params.TAU_S         1.5   -> 0.75    horizonte de las cotas duras por sector/pista estática del nominal: v·n <= (ρ − R_B − C0)/TAU_S
  escudo.EPS_ESTATICA  0.05  -> 0.025   margen creciente con s para pistas NO móviles (EPS_MOVIL = 0.15 se queda)
  perfil 'v14'  V13B_CAUTELA 0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.85 -> 0.01,0.175,0.35,2.0,0.35,2.0,1.0,0.85
                (M_lo 0.02->0.01 y M_hi 0.35->0.175: margen ORCA a la mitad; el resto igual)
Las políticas (rl/results/v14/{alfa,mov}) NO se reentrenaron: se usan tal cual.
Resultados por defecto en rl/results/v14r/ (nunca en rl/results/v14*). La caché de numba va a v14r/.numba_cache.
Pruebas heredadas ajustadas: test_v13b.test_paridad_orig_orig_con_v13 (paridad con v13 ya no vale: los márgenes cambiaron).
"""
import os

os.environ.setdefault('NUMBA_CACHE_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.numba_cache'))
