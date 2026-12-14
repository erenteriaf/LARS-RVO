"""Comparadores NO-RL para la tesis RVO(α)/V14: tres métodos de la literatura, fieles a sus artículos, desplegables en los SWAN con la
MISMA infraestructura que V14 (relevo, LIDAR -> pistas, OptiTrack para la meta, registro, ALTO).

Métodos PUROS: el mando lo decide sólo el algoritmo del artículo; de V14 se reusa sólo la infraestructura (sin N13, sin
escudo E13, sin mejoras C1–C4). Métodos (ver README.md, sección «Fidelidad»):
  orca    NH-ORCA: Alonso-Mora et al., DARS 2010 (Springer 2013), sobre ORCA (van den Berg et al., ISRR 2009). Base de DD-AVOCADO.
  bbpso   Sanchez-Vaca, Sanchez-Ante, Abaunza. «Enhanced Multi-Robot Collision Avoidance with Prioritized BB-PSO and Reciprocal
          Velocity Obstacles», Tec de Monterrey 2026 (artículo del profesor; obligatorio). Variante 'bbpso_voraz' = su línea base voraz.
  avocado Martinez-Baselga et al. «AVOCADO», IEEE T-RO 41 (2025) + «DD-AVOCADO» (robots diferenciales), Robotics 15(4):72 (2026).

Estructura:
  metodos/geometria.py   tiempo a colisión vectorizado y muestreo uniforme determinista
  metodos/bbpso.py, avocado_dd.py (AVOCADO y NH-ORCA)   núcleos (marco cualquiera), sin E/S
  adaptador.py           interfaz de N13 (preparar / alfa_siguiente / resolver / comprometer) -> sirve al entorno V14 y al despliegue
  sim_holo.py            simulador holónomo ideal para reproducir los escenarios de los artículos (validación de fidelidad)
  validacion_papers.py   reproducción de los artículos
  sim_swan.py            evaluación en el entorno V14 (v14r) con la misma percepción/escudo que V14
  nucleo_comparador.py, controlador_comparador.py, lanzar_par_comparador.sh   despliegue físico (reusa despliegue_v14 sin tocarlo)

Nada aquí modifica v13b/, v14r/, v12/ ni despliegue_v14/ (sólo los importa).
"""
