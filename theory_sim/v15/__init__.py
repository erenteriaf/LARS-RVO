"""V15 (2026-11-20): política FINAL de la tesis. Copia de v14s (v14r con R_ROBOT configurable) con los cambios del documento
v15/doc/requisitos_v15.tex (v2, tras la auditoría del consejo de 4 agentes: REC, S2R, MET, IMP; findings §AAAAAA-108).

Resumen de cambios frente a v14s (cada uno marcado [v15] en el código):
  perfil 'v15' (por omisión): R_ROBOT 0.18 dentro del perfil; T_INV del nominal 0 (el bloqueo lo hace C2, como a bordo).
  capas.py      capas de DESPLIEGUE en el lazo (C1 v_min, C2 bloqueo de inversiones con pista < 1.6 m, C3 meta ocupada, C5 desbloqueo/
                escape con giro verificado por huella, desconocidos, parar en llegada; llegada por pose CREÍDA). C4 se quita.
  huella.py     contacto robot-robot con la huella real orientada (polígono del CAD + 1 cm), no el disco 2·R_B.
  conflictos.py ventanas de conflicto (una por par y episodio), «prevalece» por avance, derecho de paso Ψ <= 0 (sólo 'aprendida').
  params.py     variantes 'mano' (regla α(σ) de V14) / 'aprendida' (sin regla); pesos 10:1 en ventanas disputadas; σ_ef con 6 s de gracia;
                v_max fija 0.20; aleatorización medida (ganancia de giro, zona muerta del cuerpo, retardo, localización mapa+ICP).
  entorno.py    obs 127 (113 de V14 + rasgos por pista + estado de acción), priv 42; acción 2-D en los dos modelos (α: α y factor de ceder
                s; M: corrección con pendiente limitada); recompensa nueva; métricas MET (P_ok, titubeo de decisión, recorrido, giro).
  red.py / mappo.py  rama B con σ y compuerta ('aprendida') o residual sin σ ('mano'); etapa A común; log_std_B −1.0; entropía 0.01 en el
                primer 30 % de B; λ_GAE 0.97 en B; σ de B con P(0.5) = 0.1 y 20 % de episodios con σ iguales.
  mundo.py      familia 'gui' (formaciones de terminal_GUI/js/experimento.js en la arena de 3.94 m), 50 % de las escenas.
  evaluar.py / orquestador.py  brazos B1, B1h, V15, abl, V14a, V14m; selección MET-10; bancos 140–149 M.
Resultados en rl/results/v15/. Caché de numba en v15/.numba_cache.
"""
import os

os.environ.setdefault('NUMBA_CACHE_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.numba_cache'))
