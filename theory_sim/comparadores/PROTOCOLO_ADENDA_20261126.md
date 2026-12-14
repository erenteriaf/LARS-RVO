# Adenda al protocolo físico congelado (2026-11-26, antes de la primera corrida)

El protocolo `PROTOCOLO_FISICO.md` (findings §AAAAAA-113) NO cambia: mismos brazos, configuraciones, tabla de bloques y análisis.
Esta adenda sólo AÑADE declaraciones a su §10, tras la auditoría matemática pedida por el usuario (findings §AAAAAA-116/117).

**Fecha:** la sesión no fue el martes 24 (máquina apagada del 23 al 25, §114/§115); se corre con la misma tabla `default_rng(20261124)`.

**Verificado contra las fuentes (coincide):** NH-ORCA (control ecs. 8–9, error ecs. 10–12 con T², radio r + ε, referencia = v_H actual);
AVOCADO (código público src/Agent.cpp, idéntico a precisión de máquina); BB-PSO (ecs. 13–14, Δt 0.1 s, RVO/VO, tiempo a colisión).
DD-AVOCADO (artículo releído el 2026-11-27, Robotics 15(4):72, §4 y §5.4): P_AHV = rectángulo sobre una malla 80×80 de S_AHV, girado
con el rumbo (ec. 14); radio r_r + r_i + 2ε_max (ec. 15); control y error de NH-ORCA (ecs. 9–11); hardware ε_max 0.1 m y T 0.35 s.
Todo coincide con nuestro código.

**Declaraciones añadidas a §10:**
1. **P_AHV rectangular.** ORCA, AVOCADO y la envoltura D8 de BB-PSO usan el rectángulo máximo dentro de S_AHV. Es lo de DD-AVOCADO;
   para NH-ORCA es la opción «más restrictiva» de su Observación 2 (su implementación principal es un polígono convexo). Cubre el
   64–68 % del polígono. Sensibilidad (200 ep.): con polígono ORCA/AVOCADO empeoran (éxito −0.5 a −6.5 puntos, contacto ×2–3) y
   BBPSOL mejora 4.5 puntos (51.5 → 56 %, contacto 16.5 → 18 %), por debajo del umbral prerregistrado de 5: se queda el rectángulo.
2. **ORCAL usa los valores de DD-AVOCADO** (ε 0.10, T 0.35 s, τ 2.5 s), no los del artículo NH-ORCA (E 0.01 m, τ 7 s, e-puck de
   r 0.05 m), para que ORCA–AVOCADO aísle la opinión; con E = 0.01 un SWAN casi sólo giraría en el sitio.
3. **Obstáculos estáticos** (paredes y cajas, punto más cercano por sector de 10°): semiplano fijo v·n ≤ (‖q‖ − R)/τ_obst, seguro y
   más conservador que la línea ORCA c = 1 del artículo; con la línea ORCA, ORCAL empeora en simulación (34 % / 13.5 %).
4. **AVOCADO:** las pistas quietas entran con cuota 1 sin dinámica de opinión; el observador de un vecino se olvida tras 5 s; las
   velocidades de los vecinos vienen del rastreador LIDAR; ruido σ = 1e-4 (tabla I).
5. **Percepción común (LIDAR + rastreador de v13b, sin comunicación) en lugar del estado exacto que suponen los artículos**
   (findings §118–§119). En simulación, con los mismos 200 episodios y la mejor de dos definiciones de «móvil»:
   - con estado exacto, ORCAL pasa de 39 % a 48.5 % de éxito y AVOCADOL de 39.5 % a 48.5 %, y el contacto de los dos baja de 3–3.5 % a 0;
   - BBPSOL queda en 50 % de éxito (antes 51.5 %), y su contacto baja de 16.5 % a 0;
   - V14 nominal baja de 75 % a 64.5 % (está ajustado con su rastreador).
   Por la regla prerregistrada se declara **desventaja de percepción para los tres comparadores**. Sus contactos físicos deben leerse
   sabiendo que, con estado exacto, en simulación serían ~0. Con estado exacto ninguno pasa de 50 % de éxito; su timeout no se debe a
   la percepción.
6. **Lo que el artículo de DD-AVOCADO hace distinto de nosotros** (releído el 2026-11-27):
   - **Referencia de la línea OCA.** El texto (ecs. 3/15–17) la escribe respecto a la velocidad preferida; el código público de los
     mismos autores usa la velocidad actual. Seguimos el código: con la referencia del texto, incluso α = ½ choca en el círculo (§AAAAAA-90).
   - **Periodo de control.** Su hardware corre a 0.05 s; nosotros a 10 Hz, igual para TODOS los brazos (§2 del protocolo).
   - **Vecinos.** Ellos los miden con captura de movimiento + EKF de velocidad constante (casi exacto); nosotros sólo con LIDAR a bordo (punto 5).
   - **Obstáculos estáticos.** Su evaluación no tiene obstáculos estáticos; el tratamiento de cajas y paredes es nuestro (punto 3).
   - **Robot y parámetros.** Su robot es un TurtleBot 2 (v_max 0.65 m/s, ω_max π rad/s, l_w 0.23 m); el SWAN usa sus propios límites
     (v_max 0.20 m/s, ω_max 1.2 rad/s) con el mismo ε_max y T.
7. **[2026-11-27, en la arena] Tres robots y V15-α** (findings §AAAAAA-122):
   - **r2 deshabilitado, se corre con r1, r3 y r4.** Mismas esquinas, metas y σ: `plan_comparacion_{ida,regreso}_3r.json`
     (`export SWAN_ROBOTS=1,3,4`). Se reporta como escenario de 3 robots, sin mezclarlo con 4.
   - **V15-α (variante aprendida) entra por §8:** pasó su confirmatorio, §121. Sorteo `default_rng(20261126)`: B1 k1, B2 k9, B3 k2,
     B4 k1. Quedan bloques de 9 (36 corridas) y las repeticiones de §9 son k ≥ 10.
