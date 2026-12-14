# Lab notebook: V14 to the final physical series

Chronological record of every study from V14 onward: pre-registration, execution and result, in the order they happened.
Entries §62–§133 are cited by number in the READMEs and reports (each has an anchor, e.g. `LAB_NOTEBOOK.md#s133`).
Earlier entries, covering development before V14, are not included. The notebook was kept in Spanish during the project;
code comments refer to the same entries with the internal tag `§AAAAAA-NNN`.

<a id="s62"></a>

## §62 — Efecto de la prioridad σ en el nominal de V14; PRERREGISTRO de V14 (Claude, 2026-11-14 01:30; antes de entrenar)

**A. Prioridad en el nominal (`diag_v13/barrido_sigma.py`; 300 escenas por estrato, σ heterogéneas de {0, 0.25, 0.5, 0.75, 1}, 130 770 000…; configuración nominal de V14 de §61; «con» = cada robot actúa con su σ, «sin» = todos actúan con 0.5, mismos pesos).** Pendiente de T_i/T_max frente a σ_i [IC 95 %]: nominal **−0.061 [−0.096, −0.026]** con σ y +0.024 [−0.003, +0.052] sin σ; medido −0.030 [−0.060, +0.003] y +0.009; mezcla **−0.046 [−0.087, −0.004]** y −0.026 [−0.066, +0.017]. J_σ con/sin: 1.013 [0.987, 1.041], 0.988 [0.966, 1.009], 0.995 [0.978, 1.015]. Sin contactos.
**Lectura:** por primera vez la prioridad produce orden (el de σ alta llega antes: ~3.7 s de diferencia entre σ = 0 y σ = 1 en nominal), porque α ahora actúa. Pero el tiempo ponderado no mejora: la prioridad a mano reparte el tiempo, no lo reduce. Lo que le queda por ganar a la rama aprendida es J_σ.

**B. PRERREGISTRO DE V14 (sustituye para V14 al de §42; decisiones del usuario de §48, 49, 55).**
- **Sistema:** paquete `v13b/` con el perfil `v14`: escudo `radial + R2`; cautela `0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.85`; α(σ) = 0.5 + 0.5·(0.5 − σ), α ∈ [0, 1]; T_NH = 1.4 s; T_INV = 3 s. Escudo independiente de α y σ. Límites V_MAX ∈ {0.20, 0.30} (0.13 con robot poco visible), W_MAX 1.2.
- **Modelos, por orden de prioridad (usuario):** **V14-α** (acción a → α = clip(α(σ_ef) + 0.5·a, 0, 1); N13 calcula el movimiento) y después **V14-M** (corrección de (v, ω)). Misma red, misma recompensa de equipo y mismos hiperparámetros que V13 (§42). Etapa A simétrica (σ = 0.5; compañero de guion con p = 0.3: asertivo α = 0.1, tímido α = 1, quieto) y etapa B (rama de prioridad con A congelada). Presupuesto por modelo: A 20 M pasos de agente, B 10 M, 3 semillas. Semillas de entrenamiento 133 M. Estrato `mezcla`.
- **Selección:** banco 134 M (ya usado para V13; se reutiliza, declarado), 1000 episodios por brazo, regla de V13.
- **Confirmatorio:** bancos 137 M y 138 M (139 M de reserva), mismo diseño (1440 principales + 200 por estrato de robustez), ICs al 97.5 %, una hipótesis se acredita si pasa en los dos bancos. Brazos: B1 (nominal V14 con α(σ)), B2 (rama simétrica), V14, y descriptivo B1 con α fija 0.25.
- **Hipótesis por modelo:**
  - S: contactos ≤ 0.5 % y diferencia pareada con B1 con límite superior ≤ +0.5 puntos. Estrato pose: contactos ≤ 1 %.
  - H2: J_σ V14/B1 ≤ 0.95 (límite superior) en las 1440.
  - H3 (**enmendada**): en las 720 heterogéneas, pendiente de T_i frente a σ_i negativa con IC que excluye 0, y J_σ V14/B2 con límite superior < 1.00. Antes se pedía ≤ 0.95; lo cambio ANTES de entrenar porque el nominal muestra que la prioridad reparte tiempo sin reducir J_σ (con/sin ≈ 1.00) y el 5 % no tenía base. El usuario aprobó los umbrales originales: se le informa de este cambio.
  - H4: con σ = 0.5 la acción es idéntica a la etapa A (< 1e-6).
  - H5 (**enmendada**): en `medido`, éxito ≥ 90 %, contactos ≤ 1 % y J_σ V14/B1 con límite superior ≤ 1.00. Se retira «J_σ ≤ 1.25 × nominal», que el propio B1 incumplía.
  - H6: mediana de inversiones ≤ 3 por minuto y tiempo parado ≤ 10 % (el nominal está en ~1.7 y ~20 %: lo segundo se espera que falle; se reporta).
  - **Hα (nueva, sólo V14-α; objetivo del usuario):** (a) la política mueve α: desviación típica de α dentro del episodio, mediana ≥ 0.05; (b) α responde al otro: en escenas con un compañero de guion, la α media del agente es mayor con el asertivo que con el tímido (diferencia pareada con IC que excluye 0); (c) funciona con el sensado real: en `medido`, éxito ≥ 90 % y contactos ≤ 1 % (igual que H5). Descriptivo: J_σ frente a B1 con la mejor α fija (0.25).
- **Lectura prevista de un nulo:** si V14-α no pasa H2 pero sí Hα(a, b), se reporta como «α adaptativa que responde al entorno sin mejora de tiempo» (el usuario declaró que eso vale como registro). Si la política no mueve α, se reporta como tal.
- **Limitaciones:** planta sin validar (P2); percepción ajustada en una corrida; T_NH y la cautela calibrados sólo en simulación; sin auditoría de astra; H3 y H5 enmendadas por mí.


<a id="s63"></a>

## §63 — V14: entrenador listo, protocolo CONGELADO y entrenamiento LANZADO (Claude, 2026-11-14 01:46 local)

**Código** (agente Opus dirigido por Claude, en `v13b/`): perfil único `V13B_PERFIL=v14` (`v13b/perfil.py`) que fija todos los valores de §61/62 y que cada proceso trabajador comprueba contra el protocolo; `protocolo.py` sobre `rl/results/v14/protocol.json` (sha256 de los 19 `v13b/*.py` + perfil); métricas nuevas por agente (`alfa_media`, `alfa_std`, `guiones`); evaluación con el brazo descriptivo `B1fija` (α = 0.25), `respuesta_socio` (Hα b) y bancos 137/138 M. 85/85 pruebas con los valores por defecto y con `orig`; paridad exacta con v13 en `orig`. **Edición mía antes de congelar:** las semillas de `respuesta_socio` pasaban de base + 900 000 (solapaban con las de `baja_vis`) a base + 950 000 (`evaluar.py:267`); `test_v14.py` 15/15 después. No leí línea a línea los cambios de `mappo.py`, `evaluar.py` ni `orquestador.py`; sí los de `nominal.py`, `escudo.py` y `percepcion.py`.
**Humo (perfil v14, 16 procesos):** alfa A 3 min: 5840 pasos/s, sin NaN, **sin tendencia apreciable** (J_σ 35.6 → 36.1, |μ| 0.025 → 0.027; demasiado corto para juzgar); alfa B 2 min: J_σ 38.6 → 34.7; mov A 1 min: J_σ 37.1 → 34.8, éxito 0.70 → 0.80, pero ~42–46 inversiones por minuto con el ruido de exploración sobre ω (la corrección de (v, ω) se salta T_INV: riesgo conocido para H6 de V14-M).
**Protocolo congelado:** `rl/results/v14/protocol.json` (sha256 6fc81072fadfdca0…), 2026-11-14T07:46Z. Perfil: PISTA radial, ESTR r2, CAUTELA 0.02,0.35,0.35,2.0,0.35,2.0,1.0,0.85, ALFA 0.5,0.5,0.5, T_INV 3, T_NH 1.4, TIPO orig, DIR orig. Presupuesto A 20 M, B 10 M, 3 semillas, n_val 1000. **Desde ahora no se edita ningún `v13b/*.py`.**
**Entrenamiento lanzado 01:46 local:** `v13b.orquestador --modelos alfa` y, encadenado, `--modelos mov` (salida `rl/results/v14/orquestador.out`, estado `rl/results/v14/estado.json`, reanudable con el mismo comando, que está en `v13/CHECKPOINT.md`). Rendimiento observado ~6200 pasos/s → α ≈ 4.5 h, mov otras ≈ 4.5–5 h.


<a id="s64"></a>

## §64 — V14-α: entrenamiento terminado, validación y selección (banco 134 M); V14-M pausado a medias (Claude, 2026-11-14 08:50)

Entrenamiento según el protocolo congelado (§63), sin incidentes: V14-α completo (3 semillas, A 20 M + B 10 M; `rl/results/v14/estado.json`). Validación (1000 episodios por brazo, estrato `mezcla`, 134 M; NO es el confirmatorio):

| Brazo | J_σ | J_σ / B1 [IC 97.5 %] | Éxito | Contactos | α media | Desv. típica de α en el episodio (mediana) | Inversiones/min |
|---|---|---|---|---|---|---|---|
| B1 (nominal V14) | 36.55 | 1 | 73.3 % | 1 | 0.50 | 0 | 1.6 |
| V14-α semilla 0 | 36.22 | 0.991 [0.978, 1.004] | 74.0 % | 1 | 0.41 | 0.13 | 1.6 |
| V14-α semilla 1 | 36.54 | 1.000 [0.985, 1.015] | 73.1 % | 1 | 0.25 | 0.21 | 1.8 |
| **V14-α semilla 2** | 35.54 | **0.972 [0.959, 0.985]** | 73.7 % | 0 | 0.31 | 0.20 | 1.8 |

B2 (rama simétrica sola) por semilla: J_σ 36.17 / 36.20 / 35.37, es decir, igual o algo mejor que con la rama de prioridad. **Selección por la regla prerregistrada: semilla 2.**
**Lectura (descriptiva):** (1) **la política sí mueve α**: desviación típica dentro del episodio 0.13–0.21 (el umbral de Hα(a) es 0.05) y α media 0.25–0.41, por debajo de la base 0.5, en la dirección que predecía el barrido de α fija. Es la primera vez desde v9 que una política de α hace algo distinto del nominal. (2) **La ganancia de tiempo es pequeña:** sólo la semilla 2 se distingue de B1 (−2.8 %); H2 (≤ 0.95) previsiblemente falla. La mejor α fija (0.25) daba ~4–5 % en `mezcla` en el barrido: la política no la supera. (3) **La rama de prioridad aprendida no aporta** (V14 ≈ B2 en las tres semillas): H3 previsiblemente falla en su parte de razón; la pendiente frente a σ la pone el nominal. (4) Titubeo 1.6–1.8/min, contactos 0–1 de 1000.
**V14-M:** el orquestador de `mov` había terminado la etapa A de la semilla 0 y llevaba 19.6 M de 20 M en la semilla 1 cuando **el usuario pidió pausar (08:46)**; procesos detenidos, se reanuda desde el último punto de control con el comando de `v13/CHECKPOINT.md`. Sin resultados de V14-M todavía.
**Pendiente al reanudar:** terminar V14-M; `respuesta_socio` (Hα b) y confirmatorio en 137–138 M; paquete de despliegue.


<a id="s65"></a>

## §65 — Por qué la prioridad aprendida no aporta (Claude, 2026-11-14 16:40; V14-M reanudado 16:19 y en curso)

**Registros de la etapa B de V14-α (3 semillas):** la rama de prioridad casi no se mueve: KL ≈ 0.0005 → 0.000, α media y desviación sin cambio, J_σ sin tendencia. No es inestabilidad: no hay gradiente.
**Cuánto hay que ganar (`diag_v13/barrido_sigma.py`, nominal V14, 300 escenas heterogéneas por estrato, 130 770 000…; episodios en `rl/results/v13b/sigma_nominal_v14_episodios.json`).** Tiempo medio de llegada por σ (0 / 0.25 / 0.5 / 0.75 / 1), estrato nominal: con prioridad a mano 29.4 / 28.1 / 27.3 / 26.2 / 25.8 s; actuando todos con 0.5: 25.9 / 26.2 / 26.6 / 27.1 / 27.3 s. **Ceder le cuesta al de prioridad baja ~3.5 s y al de prioridad alta le ahorra ~1.5 s.** Razón de tiempo ponderado con/sin prioridad según la base b de los pesos w = b^(2σ−1) [IC 95 %]: b = 1: 1.036 [1.011, 1.065]; b = 2 (la del proyecto): 1.013 [0.986, 1.040]; b = 4: 0.996; b = 8: 0.987; b = 16: 0.982 [0.952, 1.014]. En medido 0.98–1.00 y en mezcla 0.99–1.00 con cualquier base.
**Lectura:** con la recompensa de equipo (κ = 1) y estos pesos, ordenar por prioridad NO reduce el tiempo ponderado: es de suma cero o negativa, incluso con pesos 16 veces más fuertes. Un aprendiz que maximiza J_σ del equipo hace bien en no añadir dependencia de σ; el nulo de la rama de prioridad (V13 y V14) es la respuesta correcta a ese objetivo, no un fallo de optimización. El orden por σ que se ve hoy lo pone la regla a mano α(σ).
**Opción que propongo al usuario (cambia la recompensa: decisión suya):** tratar σ como tipo privado que fija cuánto pesa el tiempo PROPIO frente al del equipo: r_i = ŵ_i·tarea_i + κ·Σ_j ŵ_j·tarea_j con κ < 1 (p. ej. 0.5) en la etapa B, y quitar la regla a mano (α base 0.5 para toda σ) de modo que la dependencia de σ sea toda aprendida. Hipótesis: pendiente de T_i frente a σ_i negativa con IC que excluye 0 (frente a ≈ 0 de la rama simétrica) y J_σ no peor que B2 en más de 2 %. Coste: sólo la etapa B (≈ 1.7 h para α), tras terminar V14-M (el protocolo congelado impide editar `v13b/*.py` mientras corre).


<a id="s66"></a>

## §66 — V14p: prioridad como tipo privado (κ < 1) — decisión del usuario y PRERREGISTRO (Claude, 2026-11-14 16:55; antes de codificar y entrenar)

**Decisión del usuario (16:50): «Sí, cámbiala»** a la propuesta de §65.
**Cambio.** Etapa B con recompensa r_i = ŵ_i·tarea_i + κ·Σ_{j≠i} ŵ_j·tarea_j con **κ = 0.5** (antes 1); el resto de términos igual. Se quita la regla a mano: α(σ) = 0.5 para toda σ (perfil `V13B_ALFA=0.5,0.0,0.5`), de modo que toda dependencia de σ sale de la rama de prioridad aprendida, μ = μ0 + (2σ_ef − 1)·μσ. La etapa A no cambia (σ = 0.5, pesos iguales): **se reutilizan los puntos de control de la etapa A de V14** (`rl/results/v14/<modelo>/A/seed{0,1,2}`). El escudo sigue sin depender de α ni de σ. Paquete: copia `v14p/` de `v13b/` (que sigue congelado mientras entrena V14-M); resultados en `rl/results/v14p/`. Código: agente Opus.
**Presupuesto:** etapa B 10 M pasos de agente × 3 semillas por modelo; primero α; mov después si V14-M termina y queda tiempo. Semillas de entrenamiento 133 300 000 / 133 900 000 + 100 000·k + 50 000 (distintas de las de V14-B).
**Brazos de evaluación:** B1 (nominal sin regla de prioridad), B1h (nominal CON la regla a mano α(σ) = 0.5 + 0.5(0.5 − σ); descriptivo), B2 (rama simétrica), V14p.
**Selección (134 M, 1000 episodios, mitad heterogéneos):** entre las semillas con tasa de contactos ≤ la de B1 + 0.5 puntos y J_σ/B2 ≤ 1.02 (puntual), la de pendiente de T_i frente a σ_i más negativa; si ninguna cumple, la de menor J_σ, y se declara.
**Hipótesis (confirmatorio 137–138 M; sustituyen a H3 de §62 para V14p; las demás, S, H2, H4, H5, H6, Hα, igual, con B1 = nominal sin regla):**
- P1 (prioridad aprendida): en las 720 heterogéneas, pendiente de T_i/T_max frente a σ_i de V14p negativa con IC 97.5 % que excluye 0. Descriptivo: pendiente de B2 (se espera ≈ 0) y de B1h.
- P2 (sin coste): J_σ V14p/B2 con límite superior ≤ 1.02.
- P3 (descriptivo): α media del agente por σ (se espera decreciente con σ) y tiempo medio por σ.
**Riesgos declarados:** con κ < 1 el incentivo individual es no ceder (§56: T propio siempre menor con α baja): si todos se vuelven asertivos puede subir la intervención del escudo y bajar el éxito; por eso P2 y S. κ = 0.5 se fija sin barrido (no hay tiempo): si P1 no aparece en la validación, una sola iteración con κ = 0.25. H4 se mantiene por construcción.


<a id="s67"></a>

## §67 — V14p: paquete listo, protocolo CONGELADO y etapa B de α LANZADA; V14-M pausado por Claude (2026-11-14 ~16:50)

**Código** (agente Opus): `v14p/` = copia de `v13b/` con perfil `v14p` (α(σ) = 0.5 para toda σ), κ configurable (`CfgEpisodio.kappa`, `CfgEntreno.kappa_B = 0.5`; etapa A κ = 1), orquestador que NO entrena A y arranca B desde `rl/results/v14/<modelo>/A/seed<k>/chk.pt` (sha256 anotado), brazos `B1` (sin regla), `B1h` (regla a mano por `alpha_fija`; sin el decaimiento σ_ef al bloquearse: declarado), `B1fija`, `B2`, `V14p`, tablas por σ, y P1/P2/P3 en el confirmatorio. Pruebas: 85/85 heredadas (paridad con v13 en `orig`, κ = 1) y 6/6 nuevas (κ a mano, rama simétrica congelada, σ = 0.5 ⇒ acción de A). No revisé el código línea a línea; me apoyo en las pruebas.
**Humo (4 min, 4 procesos, desde A semilla 2):** sin NaN ni contactos; la rama de prioridad se mueve (|μσ| 0 → 0.06). En 24 escenas la α media por σ derivó en sentido CONTRARIO al de la regla a mano (σ = 0: 0.31 → 0.25; σ = 1: 0.27 → 0.34) y la pendiente fue +0.06; con 4 minutos es ruido, pero queda anotado antes de ver el entrenamiento.
**Protocolo congelado:** `rl/results/v14p/protocol.json` (sha256 e3ef5f5f12e33ea4…), perfil v14p, pasos_B 10 M, 3 semillas, n_val 1000, κ_B 0.5. **No editar `v14p/*.py`.**
**Decisión mía:** pausé V14-M (tenía A_mov_0 y A_mov_1 hechos; A_mov_2 en curso, se reanuda desde su punto de control) para dar los 16 núcleos a la etapa B de α de V14p, porque el usuario fijó α y la prioridad aprendida por delante del modelo de movimiento. V14-M se reanuda al terminar.
**Lanzado ~16:50:** `v14p.orquestador --modelos alfa --kappa_B 0.5` (salida `rl/results/v14p/orquestador.out`; reanudable con el mismo comando). ≈ 1.7–2.3 h + validación.


<a id="s68"></a>

## §68 — Paquete de despliegue V14 (`despliegue_v14/`) — construido y probado SÓLO fuera de línea (agente Opus dirigido por Claude, 2026-11-14)

Sin contacto con robots ni red. No modifica `v13b/`, `v13/`, `rl/`, `despliegue_v12d/`.
**Arquitectura (la de v12d, con tres cambios):** el controlador corre en la laptop (`.venv-rl`, numba) a 10 Hz y habla por TCP con un relevo por robot en contenedor `ros:humble` (copia propia del relevo, versión `v14-despliegue-1`, tope de rapidez 0.30 en vez de 0.20); **OptiTrack entra en el lazo** por un único cliente NatNet (`ot_difusor.py`) que graba la verdad y reenvía por UDP local; no se usa SLAM ni mapa. El núcleo (`nucleo_v14.py`) importa `v13b` con el perfil v14, sin copiar código; política en NumPy.
**Paridad con la simulación:** 12 episodios (130 900 600–603; nominal, alfa σ = 0.5, alfa σ distintas), 2886 ticks, 8578 comparaciones: **diferencia máxima de (v, ω) y de la observación = 0.0**.
**Repetición en lazo abierto de `par_ot_213317`** (los robots grabados seguían a v12d: sin conclusiones de trayectoria), ventana de cruce de 130 s, robot1 / robot2: pistas confirmadas 4.56 / 2.02 por tick; sobre el otro robot real 0.90 / 0.73; el otro robot a ≤ 1.3 m tiene pista el 91 % / 84 % de los ticks; **fantasmas estáticos 2.48 / 0.33 por tick** y móviles 0.19 / 0.036; escudo 11 % / 7–8 %; inversiones 0–0.9 / 2.8–3.7 por minuto; edad del LIDAR p50 0.29–0.31 s, p95 0.36–0.40 s, huecos hasta 1.85 s; cómputo por tick p95 ≤ 2.4 ms, máx. 17.7 ms (presupuesto 100 ms). 0 excepciones.
**Sin comprobar (necesita hardware):** transporte real y parada real; convención de sellos del LaserScan; ids de Motive (los datos del 11-11 dan robot1 = 15, robot2 = 14, al revés que un docstring) y desfases de rumbo (+121.75°, −118.41°; caducan si se recrean los cuerpos); frenado y respuesta a ω = 1.2 rad/s (v12d usaba 0.4–0.6); validez de T_NH = 1.4 s; que la laptop vea a la vez la red de la Orin y DroneOps.
**Decisiones del agente:** vigilancias (LIDAR > 0.5 s, OptiTrack > 0.3 s, odometría > 0.3 s) que pausan sin enclavar; FALLO enclavado por desconexión o protocolo; archivo `ALTO`; arma tras 1 s estable; guiones de frenado (`prueba_frenado.py`, `analizar_frenado.py`, `frenado.sh`, con `--sin-ot` para el robot 3). Tabla de los cambios en caliente «3b» de v12d y su destino en `despliegue_v14/README.md` (ninguno se hereda tal cual).
**Pendiente:** el paquete carga el perfil `v14` y la política de V14-α; si se adopta V14p habrá que apuntarlo a `v14p` y repetir la paridad. No lo he revisado línea a línea.


<a id="s69"></a>

## §69 — V14p-α con κ = 0.5: validación — la política aprende α según σ en el sentido correcto, pero el orden de llegada NO aparece; iteración prevista con κ = 0.25 (Claude, 2026-11-14 21:15)

Entrenamiento según el protocolo (§67), sin incidentes (3 semillas × 10 M; terminó ~19:40). Validación en 134 M (1000 episodios por brazo, `mezcla`, mitad heterogéneos; NO es el confirmatorio). Resultados que se archivan en `rl/results/v14p_k050/` (renombrado desde `rl/results/v14p/`).

| Brazo | J_σ | Éxito | Contactos | Pendiente de T frente a σ [IC 95 %] | α media por σ (0 / 0.25 / 0.5 / 0.75 / 1) |
|---|---|---|---|---|---|
| B1 (nominal sin regla) | 36.80 | 74.5 % | 2 | +0.007 [−0.026, +0.042] | 0.50 en todas |
| B1h (regla a mano) | 36.57 | 74.0 % | 1 | **−0.045 [−0.076, −0.011]** | 0.75 / 0.62 / 0.50 / 0.38 / 0.25 |
| B1fija (α = 0.25) | 35.78 | 73.2 % | 2 | +0.013 | 0.25 |
| B2 semilla 0 / V14p semilla 0 | 36.17 / 36.07 | 74.3 / 74.3 % | 1 / 2 | +0.018 / −0.012 [−0.042, +0.020] | 0.41 / **0.50, 0.46, 0.41, 0.36, 0.31** |
| B2 semilla 1 / V14p semilla 1 | 36.20 / 36.06 | 74.2 / 73.8 % | 2 / 2 | −0.002 / **+0.039 [+0.004, +0.075]** | 0.23 / 0.29, 0.25, 0.23, 0.23, 0.23 |
| B2 semilla 2 / V14p semilla 2 | 35.37 / 35.40 | 74.2 / 74.3 % | 0 / 0 | +0.009 / +0.020 [−0.011, +0.054] | 0.30 / **0.37, 0.33, 0.30, 0.27, 0.22** |

J_σ V14p/B2: 0.997 [0.988, 1.007], 0.996 [0.986, 1.007], 1.001 [0.994, 1.008]. J_σ V14p/B1: 0.980, 0.980, 0.962 [0.946, 0.977]. Selección por la regla: semilla 0 (pendiente más negativa entre las que cumplen).
**Lectura:** (1) **por primera vez la rama de prioridad aprende algo**: en las tres semillas la α media baja al subir σ (prioridad alta = más asertivo), sin regla a mano; la amplitud es 0.06–0.19 (la regla a mano tiene 0.50). (2) **Ese comportamiento no llega a ordenar las llegadas:** ninguna semilla tiene pendiente negativa con IC que excluya 0 (una la tiene positiva); P1 fallaría. La regla a mano sí ordena (−0.045) con su amplitud 2.6–8 veces mayor. (3) Sin coste: J_σ igual que B2 (P2 pasaría), contactos 0–2 de 1000, titubeo 1.7–1.8/min. (4) La mejora de tiempo frente al nominal es 2–4 % (H2 ≤ 0.95 fallaría); la α fija 0.25 da 2.8 %.
**Por qué la amplitud es pequeña (hipótesis):** la etapa A ya dejó α en 0.23–0.41; por debajo de ~0.25 bajar α no ayuda ni al propio robot (§54/56: α = 0 es peor), así que al de prioridad alta no le queda recorrido hacia abajo; la diferencia sólo puede venir de que el de prioridad baja suba α, que con κ = 0.5 se premia poco.
**Iteración prevista en §66 (única): κ = 0.25**, mismo presupuesto y semillas, mismo código (`v14p/` sin cambios; protocolo nuevo sólo por κ). Después se reanuda V14-M. Si κ = 0.25 tampoco ordena las llegadas, se reporta: «la política aprende la dirección de la prioridad en α, sin efecto medible en el orden», y para los robots se usará la regla a mano α(σ) sobre la política simétrica (decisión a confirmar con el usuario).

**Pausa (2026-11-14 21:34, pedida por el usuario):** se detuvo la cadena de la noche con V14p-α κ = 0.25 en la semilla 0 (6.3 M de 10 M pasos; hay punto de control) y V14-M sin reanudar. Sin resultados nuevos. Al reanudar: `setsid nohup rl/results/v14p/cadena_noche.sh < /dev/null > /dev/null 2>&1 &` (retoma ambos orquestadores).


<a id="s70"></a>

## §70 — V14p-α con κ = 0.25: validación — la prioridad aprendida TAMPOCO ordena las llegadas (Claude, 2026-11-15 01:55)

Iteración única prevista en §66/69. Protocolo `rl/results/v14p/protocol.json` (sha 4c1d67a6…), 3 semillas × 10 M, pausada 21:34–23:59 por el usuario y reanudada desde el punto de control; terminó ~01:45. Validación 134 M (1000 episodios por brazo, `mezcla`, mitad heterogéneos). B1, B1h, B1fija y B2 son idénticos a los de κ = 0.5 (mismas semillas, mismo comportamiento).

| Semilla | J_σ V14p / B2 [IC] | J_σ V14p / B1 [IC] | Pendiente de T frente a σ [IC 95 %] | α media por σ (0 / 0.25 / 0.5 / 0.75 / 1) |
|---|---|---|---|---|
| 0 | 1.003 [0.995, 1.011] | 0.985 [0.968, 1.002] | +0.018 [−0.013, +0.054] | 0.39 / 0.41 / 0.41 / 0.41 / 0.41 |
| 1 | 0.993 [0.984, 1.002] | 0.977 [0.959, 0.993] | +0.031 [−0.002, +0.067] | 0.26 / 0.24 / 0.23 / 0.24 / 0.26 |
| **2 (seleccionada)** | 0.994 [0.986, 1.002] | **0.956 [0.939, 0.970]** | −0.025 [−0.055, +0.006] | 0.33 / 0.31 / 0.30 / 0.28 / 0.25 |
| (B1h, regla a mano) | — | 0.994 | **−0.045 [−0.076, −0.011]** | 0.75 / 0.62 / 0.50 / 0.38 / 0.25 |

**Resultado: NEGATIVO para la prioridad aprendida.** Ninguna semilla tiene pendiente negativa con IC que excluya 0; la amplitud de α según σ es 0–0.08, menor que con κ = 0.5 (0.06–0.19). Bajar κ no la aumentó. Sin coste (J_σ igual que B2, 0–2 contactos de 1000, 1.7–1.8 inversiones por minuto). La semilla 2 es la mejor política de α hasta ahora frente al nominal (−4.4 %), por la rama simétrica, no por la prioridad.
**Conclusión de las dos iteraciones (κ = 0.5 y 0.25):** con este canal (α ∈ [0, 1] sobre N13 con escudo) y esta recompensa, la rama de prioridad aprende como mucho la dirección correcta con amplitud pequeña, y no produce orden de llegada medible. El orden sólo aparece con la regla a mano (amplitud 0.5). Según lo dicho en §69, la decisión de qué prioridad va a los robots es del usuario.
V14-M (`v13b`) se reanudó automáticamente a las ~01:45 (cadena `cadena_noche.sh`).


<a id="s71"></a>

## §71 — V14-M: validación; decisión del usuario sobre los dos modelos para la arena; prerregistro del confirmatorio V14 (Claude, 2026-11-15 12:45)

**V14-M (corrección de (v, ω) sobre la base V14)**, entrenamiento completo (pausado y reanudado sin incidentes; terminó en la madrugada del 15). Validación 134 M (`mezcla`, 1000 por brazo):

| Brazo | J_σ | J_σ / B1 [IC 97.5 %] | Éxito | Contactos | Inversiones/min | Parado | Escudo |
|---|---|---|---|---|---|---|---|
| B1 (nominal V14) | 36.55 | 1 | 73.3 % | 1 | 1.6 | 24.6 % | 20.0 % |
| V14-M semilla 0 | 25.26 | 0.691 [0.677, 0.705] | 80.5 % | 1 | 11.7 | 15.9 % | 21.4 % |
| V14-M semilla 1 | 25.21 | 0.690 [0.675, 0.706] | 79.4 % | 1 | 10.8 | 15.4 % | 21.4 % |
| **V14-M semilla 2 (seleccionada)** | 24.91 | **0.682 [0.669, 0.695]** | 80.6 % | 0 | 10.4 | 14.9 % | 21.5 % |

B2-M (rama simétrica) por semilla: 25.34 / 25.01 / 24.97: la rama de prioridad tampoco aporta en V14-M. **Comparación con V13-M** (misma validación 134 M, base V13): J_σ/B1 0.675, 5 contactos, 18.2 inversiones/min; con el escudo corregido (desarrollo 130 M) 0 contactos en 3000. V14-M conserva la ganancia de tiempo (−32 %), sin contactos y con 43 % menos titubeo que V13-M, aunque lejos de ≤ 3/min (la corrección de ω se salta el bloqueo de T_INV).
**Convergencia:** V14-M etapa A en meseta desde la mitad (J_σ de entrenamiento 26.6–26.9 a mitad → 26.0–26.4 al final; tendencia del último 30 % −0.3 a 0 por 10 %); etapa B plana. V14-α y su etapa B, planas. Entrenar más con la misma configuración no cambiaría los resultados de forma apreciable.

**Decisión del usuario (12:40):** «vemos cómo funciona v14 tras el entreno. y si no nos quedamos con v13 con el escudo corregido (o su versión mejorada de v14 si hay) y también nos quedamos con uno con regla a mano [...] al final del día una aprendida y una elegida a mano.»
**Aplicación (Claude):** 
- **Modelo «aprendido»: V14-M semilla 2** (`rl/results/v14/mov/B/seed2/chk.pt`). Es la versión mejorada de «V13-M con escudo corregido»: misma ganancia, mismo escudo, 0 contactos y menos titubeo. V13-M + escudo queda como respaldo (requiere el perfil v13 en el despliegue; no preparado).
- **Modelo «a mano»: V14-α semilla 2** (`rl/results/v14/alfa/B/seed2/chk.pt`): α aprendida y prioridad por la regla a mano α(σ) = 0.5 + 0.5(0.5 − σ).
- **Referencia sin RL:** el nominal V14 (N13 + escudo, regla a mano) va en el mismo paquete (`--modo nominal`); se corre como línea base en la arena.
- Interpretación mía declarada: «aprendida / a mano» se lee como «política que aprende el movimiento» frente a «prioridad por regla a mano». Ninguno de los dos tiene prioridad aprendida con efecto (§70 y la tabla de arriba).

**Confirmatorio V14 (prerregistro §62, sin cambios salvo lo dicho aquí):** `v13b.evaluar.confirmatorio` en los bancos 137 M y 138 M con {mov: V14-M semilla 2, alfa: V14-α semilla 2}; se lanza ahora, ~1 h. Hipótesis por modelo como en §62 (S, H2, H3 enmendada, H4, H5 enmendada, H6, Hα sólo para α); una hipótesis se acredita sólo si pasa en los dos bancos. Lectura prevista: V14-M pasa S y H2 y falla H3 (prioridad) y H6 (titubeo ≈ 10/min); V14-α pasa S, falla H2 (≈ 0.97) y H3, y Hα(a) pasa.

**Paridad del despliegue con V14-M (2026-11-15):** `despliegue_v14/prueba_paridad.py` ampliado a `mov` (la prueba fijaba la acción en dimensión 1; corregido a 2 para `mov`; el núcleo ya lo manejaba). 20 episodios (130 900 600–603 × nominal, alfa σ iguales/distintas, mov σ iguales/distintas), 4052 ticks, 11 975 comparaciones: **diferencia máxima de mando y de observación = 0.0**; cómputo p95 ≤ 1.7 ms por tick. Incidente: el primer lanzamiento del confirmatorio abortó en `verificar()` porque dejé el guion lanzador dentro de `rl/results/v14/` (el protocolo prohíbe `.py` ahí); no corrió ningún episodio; salida guardada como `confirmatorio_intento_fallido_lanzador.out`; relanzado desde el scratchpad.


<a id="s72"></a>

## §72 — Verificación independiente del despliegue V14 (2026-11-15)

Pedida por el usuario («lanza un agente [...] para que verifique y se asegure que todo esté listo para desplegar estos dos en los robots físicos»). Encargo: `despliegue_v14/VERIFICACION_PEDIDO.md` (10 puntos, sólo lectura, sin robots ni red). Intentos: Cursor CLI con Claude Fable 5.2 — el plan del usuario no incluye ese modelo; astra (Codex, `gpt-6-astra`) — se agotó su uso a los pocos minutos sin informe (registro `despliegue_v14/verificacion_astra_sin_uso.log`; vuelve 19:03); agente Fable 5.2 de Claude Code — sin créditos al arrancar. **La hizo un revisor Opus 5.5** (respaldo acordado cuando astra no está), informe en `despliegue_v14/VERIFICACION_INFORME.md`.
**Veredicto: LISTO CON CONDICIONES.** OK: políticas (los `.npz` coinciden con la semilla 2 y su `chk.pt`), paridad (diferencia 0 en nominal, alfa y mov), cadena por tick, vigilancias (paran a ~0.31–0.33 s), tópicos, argumentos, repetición en modo mov (0 excepciones, ≤ 7.7 ms por tick). Confirmó con los datos que robot1 = cuerpo 15 y robot2 = cuerpo 14 (un docstring lo dice al revés).
**Bloqueantes:** F1 rumbo NaN de OptiTrack o del desfase → giro máximo (0, −1.2) sin parar; F2 `lanzar_par_ot.sh` no permite cuerpo ni desfase por robot; F3 V14-M sin integrar en README y política por defecto, y ninguna política comprobada por hash. **Condiciones:** F4 el análisis de frenado normaliza el signo de ω (un giro invertido no se vería); F5 el orden temporal de los rayos del LIDAR no está verificado (si va al revés, la corrección por giro duplica la distorsión a 1.2 rad/s); F6 saltos de odometría no detectados; F7 los controladores lanzados en par ignoran SIGINT (los para el archivo ALTO); F8 sin geocerca ni límites de meta; F9 huecos del protocolo de arena (roles del ALTO, reinicio de relevos, plan si PF-1 falla a 0.20, recalibrar rumbo, comprobar Z-up). Riesgos mayores: un cuerpo o rumbo de OptiTrack equivocado no se detecta solo; nunca se ha medido el giro a 1.2 rad/s; V14-M propone ω = 1.2 la mitad del tiempo y oscila 10.4 veces por minuto.
**Acción:** el agente que construyó el paquete corrige F1–F9 (sólo `despliegue_v14/`); después, paridad completa y humo.

**Correcciones (2026-11-15).** El agente que construyó el paquete corrigió el código de F1–F8 y el menor 6 (relevo rechaza clientes sin versión) y escribió `despliegue_v14/pruebas/pruebas_revision.py` y `despliegue_v14/orden_rayos.py`; se cortó por el límite semanal de Opus 5.5 antes de documentar. Claude completó: una prueba mal escrita (`--arena -3,3,…` leído como opción; corregido a `--arena=…`), y el README (modos con V14-M, comprobación por sha256, entradas inválidas, roles del ALTO, reinicio de relevos al cambiar `--vmax`, comprobación de Z-up, recalibración diaria del rumbo, plan si PF-1 falla a 0.20 → 0.13, signo de ω, orden de rayos, paso (f) mov con precauciones). **Resultados:** `pruebas_revision` 33/33 OK (rumbo NaN → (0, 0); cuadros NaN, no normalizados o en Y-up descartados; `--desfase-rumbo nan` y metas fuera de arena rechazadas; políticas con sha distinto → no arranca; geocerca; salto de odometría → FALLO; relevo rechaza cliente sin versión); humo TCP OK en nominal, alfa con ALTO y mov; **paridad completa repetida tras los cambios: 20 episodios, 4052 ticks, diferencia 0.0**. Sin verificar sin hardware: signo de ω, orden de rayos, frenado y giro a 1.2 rad/s, perro guardián del firmware, transporte DDS.


<a id="s73"></a>

## §73 — V14: RESULTADO CONFIRMATORIO (bancos 137 M y 138 M) (Claude, 2026-11-15 13:45)

Prerregistro §62 (H3 y H5 enmendadas antes de entrenar; Hα nueva), modelos de §71 (V14-M semilla 2, V14-α semilla 2). `rl/results/v14/confirmatorio_banco{1,2}.json`; 1440 escenas principales + 200 por estrato de robustez por banco; IC 97.5 %; una hipótesis se acredita sólo si pasa en los dos bancos. Incidente del lanzador declarado en §71.

| Hipótesis | V14-M banco 1 | banco 2 | V14-M | V14-α banco 1 | banco 2 | V14-α |
|---|---|---|---|---|---|---|
| S: contactos ≤ 0.5 % | 0 % | 0.07 % | | 0.14 % | 0 % | |
| S: V14 − B1, límite sup. ≤ +0.5 pp | −0.07 [−0.28, 0] | 0 [−0.21, +0.21] | **PASA** | +0.07 [−0.21, +0.35] | −0.07 [−0.28, 0] | **PASA** |
| H2: J_σ V14/B1 ≤ 0.95 | 0.643 [0.631, 0.654] | 0.649 [0.636, 0.662] | **PASA** | 0.967 [0.954, 0.980] | 0.963 [0.950, 0.975] | FALLA |
| H3: pendiente frente a σ < 0 (IC excluye 0) | −0.022 [−0.043, −0.004] | −0.012 [−0.030, +0.004] | | −0.024 [−0.049, −0.002] | −0.017 [−0.039, +0.003] | |
| H3: J_σ V14/B2, límite sup. < 1.00 | 1.003 [0.993, 1.014] | 1.009 [0.995, 1.030] | FALLA | 1.006 [0.985, 1.025] | 1.003 [0.989, 1.018] | FALLA |
| H4: σ = 0.5 ⇒ etapa A | 0.0 | 0.0 | **PASA** | 0.0 | 0.0 | **PASA** |
| H5 (medido): éxito ≥ 90 % | 98.5 % | 99.6 % | | 94.8 % | 96.3 % | |
| H5: contactos ≤ 1 % | 0 % | 0 % | | 0.42 % | 0 % | |
| H5: J_σ V14/B1, límite sup. ≤ 1.00 | 0.632 [0.614, 0.651] | 0.634 [0.618, 0.649] | **PASA** | 0.971 [0.948, 0.995] | 0.948 [0.930, 0.965] | **PASA** |
| H6: mediana de inversiones ≤ 3/min | 9.8 | 9.9 | | 1.96 | 1.95 | |
| H6: tiempo parado ≤ 10 % | 12.6 % | 12.8 % | FALLA | 21.5 % | 21.5 % | FALLA |
| Pose: contactos ≤ 1 % | 0/200 | 1/200 | **PASA** | 0/200 | 0/200 | **PASA** |
| Hα(a): desv. de α en el episodio ≥ 0.05 | — | — | — | 0.194 | 0.193 | **PASA** |
| Hα(b): α con socio asertivo > tímido | — | — | — | −0.002 [−0.013, +0.010] | +0.001 [−0.010, +0.011] | FALLA |
| Hα(c): medido, éxito ≥ 90 % y contactos ≤ 1 % | — | — | — | sí | sí | **PASA** |

Descriptivo: J_σ V14-M / V14-α = 0.664 [0.653, 0.676] y 0.674 [0.663, 0.685]; V14/B1fija (α = 0.25): V14-M 0.661 / 0.677, V14-α 0.995 / 1.005. Pendiente frente a σ del nominal B1 (regla a mano sola), por estrato: −0.03 a −0.06; con V14-α −0.004 a −0.035.

**Lectura.**
1. **V14-M acredita S, H2, H4, H5 y pose:** un 35 % más rápido que el nominal, sin contactos y robusto con localización medida. Es la primera política de movimiento que pasa la seguridad en el confirmatorio (V13-M fallaba S). Falla H3 (prioridad aprendida sin aporte frente a B2) y H6 (≈ 10 inversiones/min, 13 % parado).
2. **V14-α acredita S, H4, H5, pose, Hα(a) y Hα(c):** la política mueve α de verdad (desv. 0.19) y el sistema funciona con el sensado real; falla H2 (−3.5 a −3.7 %, no llega al 5 %), H3, H6 (cumple las inversiones, ≈ 2/min, pero 21.5 % parado) y Hα(b) (no responde al estilo del socio de guion).
3. **Prioridad:** la regla a mano ordena las llegadas en el nominal (pendiente −0.03 a −0.06), y la política de α la ATENÚA (−0.004 a −0.035): al bajar α para todos, reduce la diferencia que impone α(σ). Ninguna rama aprendida aporta.
4. Contactos en todo el confirmatorio: V14-M 1 de 2880 principales + 1 de 400 en pose; V14-α 2 de 2880.
**Para la arena:** los dos modelos quedan como se decidió (§71). Se mantiene el riesgo de V14-M con el giro a 1.2 rad/s (PF-1 decide).

<a id="s74"></a>

## §74 — Localización global por la arena (`arena_loc/`): diseño y PRERREGISTRO de la validación fuera de línea (Claude, 2026-11-16; antes de codificar y de correr la validación)

**Pedido del usuario (2026-11-16):** con los registros de los ensayos físicos (LIDAR de los robots + OptiTrack), un marco en el que el robot reconoce que el recuadro grande de puntos lejanos de su barrido ES la arena, se ubica respecto a él en el mapa global, y con eso puede ir a una coordenada corrigiendo el rumbo.

**Motivo técnico:** el 2026-11-11 (§36/37) slam_toolbox saltó 1.0–1.5 m y la odometría de robot1 derivó ~140°; los robots «llegaron» a 1.0–1.6 m de su meta. La arena es un rectángulo conocido: ajustar sus 4 paredes al barrido da la pose global directamente, sin mapa acumulado que se corrompa.

**Diseño (paquete nuevo `theory_sim/arena_loc/`, numpy puro; no toca fuentes congeladas ni `despliegue_v14/`):**
1. *Detector global* (sin pose previa): orientación dominante mod 90° (histogramas de proyección), paredes = envolvente exterior (picos más externos con soporte, separados W/H si se conocen las dimensiones; si no, se estiman), pose del robot respecto al centro del rectángulo. Devuelve las hipótesis simétricas (4 si es cuadrada, 2 si no).
2. *Desempate de simetría:* pista de arranque (rumbo o pose aproximada) y, opcional, firma del interior (cubos) contra un mapa de referencia.
3. *Localizador:* EKF iterado sobre (x, y, θ) en el marco de la arena; predicción con el incremento de odometría; corrección con residuos punto-pared (pesos robustos, compuerta), que tolera ver sólo 1–2 paredes; barrido desrotado con el giro de la odometría; monitor de integridad con re-detección global.
4. *Navegador:* ir a (x, y) con corrección continua de rumbo (gira en el sitio si el error es grande, avanza con ley proporcional, frena al llegar). No evita robots (eso es V14); es la capa de pose + ir-a-punto.
5. *Repetición* fuera de línea contra OptiTrack y *simulador* de lazo cerrado (odometría con deriva + barridos sintéticos de la arena con cubos).

**Datos y estatus:** `despliegue_v12d/registros/par_ot_213317` (robot1 y robot2, 2548 y 2230 barridos, OptiTrack continuo). Ya vi 7 barridos y el mapa acumulado de esta corrida para diseñar → esta validación es de DESARROLLO, no confirmatoria; la confirmatoria será una sesión nueva de arena. Verdad: `diag_v13` (`Truth`, delta de rumbo y desfase de `d012.pkl`). El marco arena↔OptiTrack (transformación rígida fija) se estima con UN robot y se aplica al OTRO (cruzado, en ambos sentidos). OptiTrack sólo entra como pista de arranque (rumbo ±45°) y como verdad.

**Criterios (por robot, los dos deben pasar; localizador completo = odometría + barridos, sin OptiTrack tras el arranque):**
- L1 posición: error mediano ≤ 0.05 m y p95 ≤ 0.15 m.
- L2 rumbo: |error| mediano ≤ 2° y p95 ≤ 5° (tras quitar el sesgo constante, que es la calibración de `delta`; el sesgo se informa).
- L3 sin vuelcos de simetría ni saltos > 0.30 m entre barridos consecutivos.
- L4 cobertura: ≥ 90 % de los barridos con corrección aceptada.
- D1 detector global solo (sin previa, módulo simetría): ≥ 85 % de los barridos a ≤ 0.10 m y ≤ 3° de la verdad.
- N1 simulación de lazo cerrado (100 metas aleatorias, odometría con deriva de rumbo 5 %/giro y escala 3 %): llegada real a ≤ 0.05 m de la meta en ≥ 95 %.
- Descriptivo: comparación con el error de SLAM de esa corrida; orden temporal de rayos (adelante/invertida/sin desrotar); arranque automático por firma de cubos (mapa de un robot, prueba en el otro).
Los fallos se informan tal como salgan. Nada se ejecuta en los robots en esta sección.

<a id="s75"></a>

## §75 — Localización global por la arena (`arena_loc/`): RESULTADOS de la validación fuera de línea prerregistrada en §74 (Claude Fable 5.2 → Opus 5.5, 2026-11-16/17)

**Resultado prerregistrado: NO PASA el conjunto.** Pasan L2, L3, L4 y D1 en los dos robots; **fallan L1 (posición, ambos robots) y N1 (simulación de lazo cerrado, 94 % frente a ≥ 95 %)**.

**Repetición contra OptiTrack (`par_ot_213317`, marco arena→OptiTrack estimado con el OTRO robot):**

| | arena supuesta | L1 pos. mediana / p95 (m) | L2 rumbo mediana / p95 (°) | L3 salto máx. / vuelcos | L4 cobertura | D1 detector solo |
|---|---|---|---|---|---|---|
| robot1 | nominal 4 × 4 | **0.107 / 0.112 ✗** | 0.53 / 2.17 ✓ | 0.029 m / 0 ✓ | 0.993 ✓ | **0.34 ✗** |
| robot2 | nominal 4 × 4 | **0.086 / 0.092 ✗** | 0.41 / 1.76 ✓ | 0.081 m / 0 ✓ | 0.940 ✓ | 0.97 ✓ |
| robot1 | medida por robot2 (3.947 × 3.927) | **0.068 / 0.073 ✗** | 0.13 / 1.73 ✓ | 0.028 / 0 ✓ | 0.999 ✓ | 0.99 ✓ |
| robot2 | medida por robot1 (3.927 × 3.937) | **0.063 / 0.079 ✗** | 0.21 / 1.02 ✓ | 0.022 / 0 ✓ | 0.996 ✓ | 0.99 ✓ |

La corrida nominal fue la primera; la de arena medida se añadió después de ver que la arena «4 × 4» mide por dentro ≈ 3.93–3.95 m. La medición es automática: el robot la estima con sus barridos y la refina con su localizador (`calibracion.py`), sin OptiTrack. Se aplica cruzada (robot1 usa la medida de robot2 y viceversa). Ninguna de las dos variantes pasa L1. Sesgo de rumbo constante, informado y no corregido: −0.7 a −2.1°.

**Descriptivo:**
- Con el marco ajustado al MISMO robot (cota inferior), la posición queda en 0.022 / 0.048 m (robot1) y 0.023 / 0.058 m (robot2).
- Diagnóstico exploratorio: casi todo el exceso del marco cruzado es constante entre robots y no es ruido del localizador. Tiene dos fuentes:
  - El centro del cuerpo rígido de Motive no coincide con el centro del LIDAR. El desplazamiento estimado es (−4.3, −0.8) cm en robot1 y (0.3, −1.1) cm en robot2, y no se modeló en la verdad.
  - Las paredes de cartón no son rectas: la pared +y tiene una pendiente de ~15 mrad y queda a 2.04–2.08 m, y la −y a 1.90–1.95 m.
- Ese mismo día slam_toolbox tuvo errores de 1.0–1.5 m (§37).
- Orden de los rayos: adelante e invertida dan lo mismo (giro ≤ 0.4 rad/s ese día). Sin desrotar, el p95 de rumbo empeora (robot1 2.96° frente a 1.73°).
- 0 saltos aceptados y 0 vuelcos de simetría en los 4777 barridos.

**N1 (simulación, 100 metas, semilla 740, `resultados/simulacion_N1_740_PRERREGISTRADO.json`): éxito 0.94 ✗.**
- Las 6 fallas son metas cuyo camino recto cruza el obstáculo central (robot4). El navegador no evade (así se declaró) y el simulador no tiene colisiones: el robot queda DENTRO del polígono, todos los rayos chocan a 0.23 m, por debajo de rmin = 0.30 m, y el robot se queda ciego.
  - 5 fallas: el robot se queda quieto en ESPERA, que es lo seguro.
  - 1 falla (ep. 13): el vigilante aceptó 4 «saltos» con detecciones de barridos ocluidos y la pose cayó en una hipótesis simétrica equivocada (2.5 m).
- Exploratorio (no rescata N1):
  - sin obstáculo central (semilla 742): 100 %, error real p95 0.040 m;
  - con la arena nominal de 4 m en lugar de la medida: 15 %, porque la tolerancia de llegada es de 4 cm.
- Cambio posterior al prerregistro, de desarrollo: el salto exige ahora una detección de calidad (≥ 60 puntos, ≥ 3 paredes) y 6 confirmaciones. Con eso, en la semilla 740 ya no hay volteos (error de localización máximo 0.027 m), pero el éxito queda en 88 %: siguen las metas a través de robot4, ahora todas en ESPERA ciega. La repetición real no cambia con el vigilante estricto.

**Lectura.**
1. Reconocer la arena como el recuadro grande de puntos lejanos funciona en datos reales: el detector global sin pose previa acierta en el 99 % de los barridos (≤ 0.10 m y ≤ 3°, módulo simetría) cuando conoce las dimensiones medidas.
2. El localizador odometría + paredes sigue sin perderse durante toda la corrida, con error de ~2 cm frente a su propio marco y de 6–7 cm frente a OptiTrack cruzado.
3. La simetría del cuadrado se resuelve con una pista de rumbo de ±40° al arrancar, o con la firma de los cubos (probada sólo en simulación).
4. L1 falla por 1–2 cm, por la calibración entre marcos, que no se puede separar con estos datos.
5. Para la arena:
   - el marco de la arena y el de OptiTrack difieren en 5–8 cm y −0.3 a −1.3°: medirlo una vez si se quieren metas en coordenadas de OptiTrack;
   - medir el cuerpo rígido contra el centro del LIDAR;
   - cualquier navegación con esta pose necesita evasión (V14 o la guarda frontal de `ir_a.py`).

**Software:** `arena_loc/` (geometria, ajuste, detector, firma, calibracion, localizador, navegador, repeticion, simulacion, `ir_a.py` en vivo sobre el relevo V14). Pruebas: pytest 30/30; humo de extremo a extremo con el núcleo de relevo real y el mundo falso de V14:
- llega a ≤ 0.039 m reales en 3 de 4 metas;
- la cuarta se detiene por la guarda frontal ante el poste, como se diseñó;
- ALTO por archivo confirmado.

Nada se ejecutó en los robots.

## §LIDAR-R3-20261117 — Continuación de arranque sin reconexión (prerregistro)
Robot3 autorizado por el usuario; no mover ruedas ni resetear hub compartido. Revisar evidencia de Fable,
observar escalera en el encendido actual, corregir supervisión/arranque automático y cancelación.
Criterio: datos LaserScan reales sostenidos ≥120 s y odometría simultánea; recuperación de una salida del proceso,
parada limpia; distinguir encendidos físicos de reinicios de procesos. Conservar fallos y registros anteriores.
No asumir causa eléctrica demostrada. No declarar resuelto si el encendido actual no produce datos.

### §LIDAR-R3-20261117 — Resultado intermedio
Boot b8808170: 0/25 respuestas de comandos; robusto/espera/reset/rebind/authorized fallidos.
usbreset ejecutado, verificación cortada por timeout420s. Espera30s y RTS0/1 sin INFO/HEALTH.
Pausas debidas al diagnóstico, no había slam activo. Correcciones y tests registrados en lidar_arranque/README §11.
Reinicio controlador completo bloqueado por revisión automática; autorización específica solicitada.

### §LIDAR-R3-20261117 — Prueba autorizada del controlador
Usuario autorizó explícitamente reinicialización del controlador USB completo y posible apagado/encendido
manual si falla reconexión. Ejecutada una vez mediante script remoto con restauración trap + timer30s.
SSH no regresó en las comprobaciones acotadas. No se automatiza ni repite. Log remoto pendiente de recuperar;
no afirmar que se cortó VBUS ni que kernel colgó sin evidencia. Se solicitó apagar/encender desde interruptor,
sin abrir robot ni reconectar LIDAR. Reparación NO validada todavía.

### §LIDAR-R3-20261117 — Nuevo encendido y continuidad real
Usuario apagó/encendió sin reconectar LIDAR. Boot423ff84a: verificación ronda1 8.52s,
servicio continuo arrancó automáticamente tras diagnóstico a uptime~29s. Prueba pasiva120s:
776 scans, 6.5778Hz, hueco máximo0.16745s, 4011 odom a33.8159Hz, 60 mapas, enabled0. PASS.
Laptop40s: 243 scans a6.1878Hz con hueco2.676s, odom con hueco2.906s. FAIL al umbral1s,
no repetir/reinterpretar como aprobado: interrupción recepción remota no presente en medida local simultánea.
Causa física original sigue sin demostrar. Sólo un encendido nuevo tras corrección, no20.

### §LIDAR-R3-20261117 — Cierre de supervisión
SIGTERM deliberado sólo a lidar_nodo: NRestarts1; reanudó barrido sin cables.
Después30s:198 scans6.6367Hz, máximo hueco0.15666s; odom34.2114Hz, enabled0. PASS.
Se deja lidar-continuo y agente activos. mDNS falla intermitentemente; SSH porIP192.168.100.61 funciona.
Registros, estado y documentación guardados; no commits.20 encendidos físicos y causa física pendientes.

## §LIDAR-PKG-20261117 — Paquete portable (prerregistro)
Usuario pide empaquetar controlador probado para otros robots. Copiar driver exacto (hash igual robot3),
configurar namespace/puerto/yaw/odom sin credenciales ni datos de otros robots. Instalación reversible,
udev por serie, dependencia Humble arm64, detección de conflictos antes de instalar. No desplegar en otros
robots sin identificarlos. Verificar con tests de selección puerto/config/integridad/rollback y humo
Humble sin red/hardware. Validación física disponible sólo robot3; no prometer causa física resuelta.

### §LIDAR-PKG-20261117 — Resultado
Creado swan_lidar_controller v1.0.0, driver copiado exacto porhash del robot3. Config porserie/namespace,
modos lidar/slam, migración explícita de servicios y restauración, instalación rootowned sin sudoers.
17/17 tests locales y17/17 en Python3.6 arm64 (QEMU, networknone); humo realimagen rclpy/imports y
puertoausente fallo controlado. systemd/BashsyntaxPASS. Imagen arm64 exportada (~682MiB), código~30KiB.
No instalado en robots2/4 ni sustituido robot3; paquete portable necesita aceptación física de cada robot.
Se excluyeron credenciales, logs privados y recuperación globalUSB fallida. Benchmark distingue reinicios
software de encendidosfísicos y conserva fallos. No garantiza curar defectos eléctricos.

### §LIDAR-DEPLOY-20261117 — Despliegue autorizado robots1/2/4 (prerregistro)
Usuario autoriza instalar por SSH/sudo. Acceso mediante Orin USB192.168.55.1 y hotspot10.42.0.1;
robots .11/.12/.14, identidades SSH verificadas. v1.0.2: conserva /odom robot1 y yawπ robots1/2;
robot4 modoLIDAR porque carece entornoROS/odometría. Excepción explícita para rosdev privilegiado
robot1 sólo tras comprobar que no tiene abierto el dispositivoLIDAR; mapas explícitos siguen bloqueados.
18/18 tests locales. Validar120s pasivos porrobot, conservar fallos; no moverruedas ni resetUSBglobal.

### §LIDAR-DEPLOY-20261117 — Instalación y resultados parciales
v1.0.2 instalado robots1/2/4, todos enabled. Robot4 imagenimportadaSHAverified, LIDARsolo.
Primeras pruebas físicas FALLAN enlos3: 7rondas/0descriptores/0nodos, INFOHEALTHnull.
R1/R2 ademásprueba fueraDocker RESETsinrespuesta y rebindcp210xaislado sinmejora.
Telemetría R1/R2 linktrue enabled0. R4 servicio parado durante pruebaacotada, sigueenabled.
Se solicitó cicloapagado30s R1/R2; R1 bootnuevo dbfa334e observado, luegoSSHlosttodos.
Orin USB sigueonline, hotspotactivo; tres vecinosFAILED. Esperandoconfirmaciónusuario.
NoresetUSBglobal, nocambiosWiFi, nocmdvel. Evidencias en swan_lidar_controller/deployments/20261117.

### §LIDAR-R12-FABLE-20261117 — Protocolo comparativo solicitado
Usuario pide aplicar estructura Fable de robot3 a1/2. Prerregistro: auditoría de propietarios por rdev,
HEALTH4Hz30s ordenmotorparado/60sgiro/30sparado, bytescrudos porconsulta, RTS0/1 con6sreposo,
SCANrobusto acotado20s. Comparar con192/192reposo y~54%giro deR3 sin transferir conclusiones.
Puerto porserie, noMCU, noUSBglobal; serviciosdetenidos, finalizarordenmotorparado. No20repeticiones
si0bytespersistente: distinguir bloqueo previoacomunicación de corrupción dependiente delmotor.
Extensión preregistrada: trascomparaciónmotor, ejecutar una verificación completa originalFable
(robusto, espera6s, RESET, rebind, authorized, USBDEVFS_RESET exclusivoLIDAR), detener alprimeréxito.
Timeouttotal600s SIGINT+gracia15s; nuncaUSBglobal/hub/WiFi. UsarLIDAR=/dev/swan_lidar,
helperoriginal sóloaliasadaptado; resultadossin20repeticiones si0bytesen todoslospeldaños.
Observaciónusuario duranteprotocolo: ambos cabezales giran/se detienen segúnfases. DTR controla
motor físicamente; esto NO demuestra que UARTTX/RX ni alimentaciónlógica estén sanos.
Resultadofase: R1yR2 0/120paradoinicial,0/240giro,0/120paradofinal,0bytesenlas480consultas.
Contrasta conR3respondíaenreposo; noatribuir automáticamente el mismo mecanismo.
R1/R2 escaleraFablecompleta6/6fallos, rc1normal, cero flujo; no timeout. R4 nuevoencendidofalla,
protocolo480consultas0bytes también. R3 controlpasivo30sPASS194scans6.55Hzgap0.158,
odom33.93Hz13mapas. Usuario confirma giro/paradaR1/R2. Causa física no demostrada.
Hipótesis nueva ordenarranque: R3host~7s; portable supervisor~12s+contenedor. R4success/failambos~12s,
noatribuircausa sinprueba. Experimento reversible sóloR2 early-test antescontenedor, serie+puertoexclusivo,
4testsPASS yPython3.6/systemdverificados. Habilitado, noejecutadoenbootnuevoaún; solicitadoapagado30s.
Informe legible y reversión: lidar_arranque/registros/robots12_20261117/INFORME.md y early-test/revertir.sh.
PruebaearlyR2bootab0bcb07: start6.18s/open7.65s,7rondas0bytes/0nodos,fin103.9s.
FALLO sin timeout; llevarprehcheckalhostantesDocker noresuelve. Retirar temprano experimental,
conservarlogs; no vendercausafísicaconfirmada. Falta prueba cruzada/mediciónsensor paraUART/adaptador/
alimentaciónlógica. R3continuapasivoPASS; R4nuevobootfalló trasprevioPASS120s (fiabilidadnoresuelta).


<a id="s76"></a>

## §76 — Robot 3: primera prueba de movimiento (PF-1) — encoder derecho sin lectura; pruebas detenidas (Claude, 2026-11-17 tarde)

Pedido del usuario: empezar el frenado con el robot 3 mientras él resuelve el LIDAR de los otros. Acceso: laptop → Orin por USB (192.168.55.1) → robot 3 (10.42.0.13) por SSH; la laptop no tiene ruta a 10.42.0.0/24. El relevo de `despliegue_v14` se copió a `~/v14_relevo` del robot y corre dentro de su contenedor `rosdev` (Humble compilado con Python 3.6; compila sin cambios). **Hallazgo de integración:** `prueba_frenado.py`/`enlace.reloj` asumen que el relevo corre en la misma máquina que el cliente (usa el monotónico del relevo como el propio); con el relevo en el robot el cliente descartaba todos los datos («datos no listos»). Solución sin tocar el código verificado: correr también la prueba dentro del robot y traer el registro. Primer arranque del relevo no recibía tópicos; reiniciado, sí (odometría ≈ 32 Hz, LIDAR ≈ 6.5 Hz).
**Empujón (0.05 m/s, 1 s; `despliegue_v14/registros/r3_empujon.jsonl`):** avance 6 cm por odometría, arranque a 0.11 s, giro de ~7° en un mando de recta. **Después del corte el robot siguió girando** (el LIDAR cambió en todas las direcciones con la odometría quieta); el usuario lo detuvo a mano. Mandé velocidad cero 4 s y cerré relevo y prueba.
**Diagnóstico:** encoder de la rueda derecha en 0.0 en todo momento (izquierda 2.45 rad tras el empujón); tras girar el usuario a mano la rueda derecha media vuelta, sigue en 0.0. **Encoder derecho (o su cable) sin lectura**: el lazo de velocidad de esa rueda no ve movimiento y la sigue empujando aunque el mando sea cero (el firmware 0.8.3 no corta por atasco; `/robot3/status` no lo marca). Además, el LIDAR del robot 3 está montado a 180° (como robots 1 y 2) aunque `slam.env` dice `LASER_YAW=0.0` (el usuario confirmó: 2.5 m libres delante, 1.36 m detrás).
**Estado:** pruebas del robot 3 DETENIDAS hasta reparar el encoder derecho. Nada de esto afecta a los robots 1 y 2, pero **el mismo modo de falla (encoder muerto → rueda desbocada sin corte) existe en todos los robots con este firmware**: conviene comprobar ambos encoders girando a mano cada rueda antes de armar en la arena.


<a id="s77"></a>

## §77 — Robot 2: PF-1 parcial (frenado en recta y giro en el sitio) (Claude, 2026-11-17 tarde)

Robot 1 sin batería; robot 3 fuera de la red tras la reparación del encoder; robot 4 sin pila de control de motores (el contenedor `swan-lidar` de astra es sólo LIDAR; montarlo requiere sudo del usuario). Robot 2: relevo y prueba corriendo dentro de su `rosdev` (como §76), `--laser-yaw 180`, `--sin-ot`. Nota: `enabled: 0` en `/robot2/status` sólo significa «sin mandos desde el arranque»; por ROS, el primer `cmd_vel` habilita. Ambos encoders cuentan (comprobado antes y después de cada corrida); el robot quedó quieto tras todas. Registros en `despliegue_v14/registros/r2_*.jsonl`.

| Corrida | Retardo de arranque | τ63 | Velocidad alcanzada | Frenado (odometría) | Modelo v·T_B (0.55 s) | Rumbo |
|---|---|---|---|---|---|---|
| empujón 0.05 m/s, 1 s | 0.06 s | 0.60 s | 0.10 (×2) | 0.8 cm | 2.8 cm | −4.6° |
| recta 0.10 m/s, 2.5 s | 0.16 s | 0.26 s | 0.127 (+27 %) | 2.3 cm (LIDAR 2.6 cm) | 5.5 cm | −5° |
| recta 0.20 m/s, 2.5 s | 0.10 s | 0.50 s | 0.20 | **10.4 cm** (retardo 1.0 s) | 11 cm | **−41°** |
| recta 0.30 | no corrida: espacio al frente insuficiente tras la curva | | | | | |

| Giro | Retardo | τ63 / t90 | ω máx. | ω media durante el mando | Giro tras el corte | Signo de ω |
|---|---|---|---|---|---|---|
| 0.6 rad/s, 1.5 s | 0.16 s | 0.71 / 2.35 s | 0.44 (−27 %) | 0.33 | **31.6°**, 1.66 s | correcto |
| 1.2 rad/s, 1.5 s | 0.17 s | 0.43 / 0.71 s | 1.14 (−5 %) | 0.94 | **24.1°**, 1.35 s | correcto |

**Lectura.** (1) Frenado lineal dentro del contrato del escudo hasta 0.20 m/s, pero justo (10.4 cm frente a 11 cm), con ~0.5 s a velocidad plena tras el corte. (2) **El robot no va recto:** a 0.20 m/s deriva −0.2 a −0.3 rad/s sin mando de giro (la rueda izquierda avanza ~25 % más); a 0.10 m/s oscila ±0.2 rad/s. (3) Puerta del giro para V14-M (retardo + τ63 ≤ 0.7 s, sobrepaso < 30 %): **pasa a 1.2 rad/s** (0.60 s, sin sobrepaso) y a 0.6 rad/s es lento (no llega al mando). (4) **El giro tarda 1.3–1.7 s en pararse y gira 24–32° de más tras el corte**: el escudo y la simulación suponen T_B = 0.55 s para el frenado y no modelan esta inercia de giro; afecta al titubeo y a la predicción de trayectoria del escudo. (5) Sobrepaso de velocidad a muy baja velocidad (pedido 0.05 → 0.10). Pendiente: recta a 0.30 y repeticiones (3 por velocidad), con el robot repuesto en recta; orden de rayos del LIDAR con un giro frente a paredes.


<a id="s78"></a>

## §78 — Robot 4: PF-1 (frenado y giro), orden de rayos; robot 3 reparado (Claude, 2026-11-17 noche)

Robot 4: astra montó su control de motores (servicio `diff-robot-agent`, configuración LittleFS escrita, ruedas verificadas una por una). Como su usuario no tiene Docker sin contraseña, el relevo y la prueba del robot 4 corren en el `rosdev` del robot 2 suscritos a `/robot4/*` por WiFi (misma situación que en la arena, donde el relevo estará fuera del robot). Ambas ruedas cuentan antes y después de cada corrida; quedó quieto tras todas. **El LIDAR del robot 4 también está a 180°** (al avanzar crece el rango a 0° del láser y baja el de 180°), aunque su configuración de `swan-lidar` dice 0. Robot 3: tras la reparación del usuario sus dos encoders cuentan (−0.80 / −1.71 rad).

| Robot 4 | Arranque | τ63 | Velocidad máx. | Frenado (odom.) | v·T_B | Rumbo |
|---|---|---|---|---|---|---|
| empujón 0.05 | 0.10 s | 0.37 s | 0.072 | 0.7 cm | 2.8 cm | +2.7° |
| recta 0.10 | 0.05 s | 0.23 s | 0.126 | 1.2 cm | 5.5 cm | 0° |
| recta 0.20 | 0.03 s | 0.19 s | 0.204 | 5.5 cm (retardo 0.96 s) | 11 cm | +2.2° |
| recta 0.30 | 0.03 s | 0.45 s | **0.233 (−22 %)** | 10.5 cm | 16.5 cm | **−31°** |

| Giro | Arranque | τ63 / t90 | ω máx. | ω media | Giro tras el corte |
|---|---|---|---|---|---|
| robot 4, 0.6 rad/s | 0.07 s | 0.51 / 0.51 s | **1.06 (+77 %)** | 0.71 | 3° |
| robot 4, 1.2 rad/s | 0.04 s | 0.21 / 0.30 s | 1.40 (+17 %) | 1.22 | **34°** (1.04 s) |
| robot 2, 1.2 rad/s (§77) | 0.17 s | 0.43 / 0.71 s | 1.14 | 0.94 | 24° (1.35 s) |

**Orden de los rayos (`orden_rayos.py`):** robot 4 **INVERTIDO** (giro a 1.2: 0 de 10 barridos favorecen el orden supuesto; a 0.6: 0 de 5) → el driver nuevo (`swan-lidar`) entrega los rayos en orden temporal inverso; hay que lanzar los controladores con `--rayos-invertidos`. Robot 2 (que ahora corre también `swan-lidar`): **no concluyente** (2 de 4 barridos); hay que repetir un giro más largo.

**Conclusiones para el despliegue (con robots 2 y 4; robot 1 sin batería):** (1) **0.30 m/s no es alcanzable** en el robot 4 (satura en 0.23 y se curva 31°); **velocidad base 0.20 m/s**, que frena dentro del contrato del escudo en los dos robots (5.5 y 10.4 cm frente a 11 cm). (2) A 1.2 rad/s la puerta del giro pasa en los dos (retardo + τ63 = 0.25 y 0.60 s) pero **ambos siguen girando 24–34° tras el corte** (no modelado: T_B = 0.55 s en simulación). (3) Robot 2 se curva a 0.20 m/s (−41°); el robot 4 va recto hasta 0.20. (4) `--rayos-invertidos` para el driver `swan-lidar`. (5) **Hallazgo de integración:** con el relevo fuera de la laptop, `enlace.reloj` usa el monotónico del relevo como si fuera el de la laptop y descarta todos los datos; `controlador_v14` en la laptop fallaría igual. Antes de desplegar hay que corregirlo (mapear el reloj del relevo al de la laptop) o dar a la laptop ruta a 10.42.0.0/24 para que el relevo corra en ella, como en v12d.

**Robot 2, giro largo para el orden de rayos (2026-11-17, `r2_giro_12_largo.jsonl`, 1.2 rad/s × 3 s, con los robots 1 y 3 a 35–40 cm, autorizado por el usuario):** sólo 2 barridos girando con barrido quieto de referencia; ambos favorecen el orden supuesto («ADELANTE», 2 de 2; acumulado con §77: 4 de 6). **Robot 2: sin `--rayos-invertidos`; robot 4: con `--rayos-invertidos`** (0 de 10). La diferencia con el mismo contenedor `swan-lidar` no está explicada; la evidencia del robot 2 es débil. En este giro el robot 2 respondió lento (ω media 0.70, τ63 1.6 s, frente a 0.43 s antes) y giró 38° tras el corte; posible batería baja.


<a id="s79"></a>

## §79 — Red, OptiTrack y robot 4 listos para el controlador V14 (Claude, 2026-11-17 noche)

**Red:** el usuario añadió en la laptop `ip route 10.42.0.0/24 via 192.168.55.1` y en la Orin dos reglas `iptables FORWARD` entre `l4tbr0` (USB) y `wlP1p1s0` (red de robots); los robots responden directo (2–11 ms). Ninguna sobrevive a un reinicio. Con eso los relevos corren en la laptop (`relevo.sh` con `PEERS`), como en la arquitectura verificada, y desaparece el problema de relojes de §76/78. Se retiraron los relevos que había dentro del robot 2.
**OptiTrack (cuerpos recreados en Motive):** `swan01` = id 14, `swan02` = id 17, `swan03` = id 16, `swan04` = id 15. Identificados girando cada robot 30° en el sitio: **robot 2 = id 17 (`swan02`)**, **robot 4 = id 15 (`swan04`)** (por nombre, probablemente robot 1 = id 14 y robot 3 = id 16; sin comprobar). **Los valores por omisión de `controlador_v14.py` (robot1 = 15, robot2 = 14) y los desfases de rumbo del 11-nov ya no valen**: hay que pasar `--cuerpo-ot`/`--desfase-rumbo` (o `CUERPO_R*`/`RUMBO_R*`). Desfase de rumbo del robot 4 calibrado con una recta de 20 cm: **+0.75° (dispersión 2.6°, n = 208)**; frenado por OptiTrack 2.0 cm a 0.10 m/s. Robot 2 sin calibrar.
**Robot 4:** su driver de LIDAR no publica la TF `base_link → laser`; se publica desde la laptop con `despliegue_v14/tf_laser.sh` (yaw 180°, z 0.1125; los participantes de la laptop necesitan `PEERS` con `127.0.0.1` para verse entre sí). `controlador_v14 --solo-observar` del robot 4: odometría 0.06 s, LIDAR 0.18–0.23 s, OptiTrack < 0.01 s, pose coherente; único impedimento para armar: `--solo-observar`. Comando: `./controlador.sh robot4 47814 --modo nominal --v_max 0.20 --meta=X,Y --cuerpo-ot 15 --desfase-rumbo 0.75 --puerto-ot 47914 --rayos-invertidos`. (Las metas con x negativa necesitan `--meta=`.)


<a id="s80"></a>

## §80 — Primera corrida del controlador V14 en un robot físico (robot 4, nominal) y robot 3 reparado (Claude, 2026-11-17 noche)

**Robot 4, `controlador_v14 --modo nominal`, v_max 0.20, desde (0.45, 0.63) a la meta (−1.0, 1.2), 1.56 m** (`despliegue_v14/registros/r4_nominal_1.jsonl`; relevo en la laptop, OptiTrack id 15, desfase +0.75°, `--rayos-invertidos`, TF del láser publicada desde la laptop): armó a la primera, **llegó a 1.6 cm de la meta en ~10 s**, rapidez 0.14–0.18 m/s, sin inversiones de giro visibles en la línea de estado, sin pausas por datos caducados, alto confirmado por el relevo. Pistas: 0–2 por tick a 1.2–2.2 m, una marcada móvil con todo quieto al final (fantasma o robot vecino; sin verificar). Es la primera vez que el controlador V14 mueve un robot real.
**Robot 3 tras la reparación del encoder** (relevo en la laptop): giro de 0.6 rad/s × 1 s: las dos ruedas cuentan en sentidos opuestos (−1.24 / +1.05 rad), signo correcto, giró 33°, 6° tras el corte, sobrepaso de ω ×1.9 (1.16 frente a 0.6 pedidos, como el robot 4); empujón 0.05 m/s × 1 s: ruedas +0.95 / +1.02 rad (recto), 5.7 cm por odometría y 5.3 cm por LIDAR con `--laser-yaw 180` (confirma el montaje a 180°), frenado 0.7 cm. **El robot 3 funciona.** Pendiente para usarlo con el controlador: su TF del láser la publica el contenedor `slam` con yaw 0 (incorrecto); hay que corregir `LASER_YAW` en su `slam.env` o publicar la TF desde la laptop como en el robot 4; su cuerpo de OptiTrack sería el id 16 (sin comprobar).
**Pausa pedida por el usuario** antes de los modelos, mientras carga la batería del robot 1. Quedan corriendo en la laptop: relevos de los robots 2, 3 y 4 (desarmados, publican cero), `ot_difusor.py` (CSV `registros/ot_20261117.csv`) y la TF del láser del robot 4.


<a id="s81"></a>

## §81 — Robot 4 con los dos modelos en físico; robot 3 preparado; bloqueos para los pares (Claude, 2026-11-17 noche)

**Robot 4, primeras corridas con RL** (relevo en la laptop, OptiTrack id 15, `--rayos-invertidos`, v_max 0.20, una corrida por brazo; trayectos distintos, NO es una comparación pareada):

| Corrida | Trayecto | Tiempo | Recorrido (recta) | Error final | Inversiones | Escudo | Parado | Cómputo p95 |
|---|---|---|---|---|---|---|---|---|
| nominal (`r4_nominal_1`) | (0.45, 0.63) → (−1.0, 1.2), β inicial −32° | 10.1 s | 1.58 m (1.55) | 1.6 cm | 0 | 0 ticks | 3 % | 0.6 ms |
| V14-α (`r4_alfa_1`) | (−0.99, 1.21) → (0.45, 0.63), β inicial −141° | 11.7 s | 1.61 m (1.54) | 4.1 cm | 1 | 0 | 9 % | 1.2 ms |
| V14-M (`r4_mov_1`) | (0.43, 0.59) → (−1.0, 1.2), β inicial −160° | 11.9 s | 1.67 m (1.53) | 13 cm | 2 | 0 | 13 % | 1.3 ms |

Los tres llegan y paran. V14-α movió α entre 0.05 y 1.0 (media 0.52). V14-M manda ω medio 0.62 rad/s (nominal 0.11) y un trayecto más sinuoso. Antes de la corrida de α la laptop saltó de DroneOps a la red del Tec y la Orin se reinició (se perdieron la ruta y las reglas `iptables`; el usuario las repuso).
**Robot 3:** `LASER_YAW` corregido a π en `~/slam_setup/slam.env` (copia `slam.env.antes_v14_20261117`) y contenedor `slam` recreado con `arrancar_slam.sh`: su TF del láser ya es 180°. Su cuerpo de OptiTrack es **id 16 (`swan03`)**.
**Bloqueos para los pares:** (1) **cuerpos rígidos de Motive inclinados**: la inclinación de su eje z respecto al piso es swan01 5.6°, swan04 8.2°, **swan02 13.2°, swan03 123°**; el controlador y `prueba_frenado` descartan cuadros con > 10° (protección F1 contra Motive en Y-up), así que robots 2 y 3 se quedan sin pose. Hay que realinear esos cuerpos en Motive con los robots en el piso (o hacer la protección relativa a una inclinación de referencia por robot). (2) Robot 1 (CycloneDDS en su `rosdev`): su relevo en la laptop no recibe odometría ni LIDAR (sí la recibían otros robots por la red); sin diagnosticar. (3) Robot 2 tras reiniciarse: odometría sí, LIDAR no publica.
**Experimentos de la GUI** (`terminal_GUI/js/experimento.js`): formaciones intercambio, frontal, cruce, rotación y convoy, con radio 1.5 m y separación 0.8 m; para dos robots el frontal es (−1.5, 0) ↔ (1.5, 0).


<a id="s82"></a>

## §82 — Cuerpos de Motive girados: corrección por orientación de referencia; estado de los robots 1–3 (Claude, 2026-11-17 noche)

El usuario recreó en Motive los cuerpos de los robots 2 y 3 con los robots planos mirando a +X; aun así su marco de cuerpo sale girado respecto del mundo (inclinación del eje z del cuerpo 141.9° y 157.3°) y el controlador los descartaba por la protección F1 (> 10°). **Cambio en `despliegue_v14/` (código verificado; sólo `enlace.py`, `controlador_v14.py`, `prueba_frenado.py`, `analizar_frenado.py`, más `ot_qref.py` nuevo):** opción `--ot-qref qx,qy,qz,qw` = orientación del cuerpo capturada con el robot quieto, plano y mirando a +X (`ot_qref.py registros/ot_X.csv <id>`); la rotación del robot se toma como q ⊗ q_ref⁻¹ y la comprobación de inclinación (protección contra Y-up) se aplica DESPUÉS de la corrección. Prueba sintética: cuerpo volteado 150° y robot girado 30° → sin q_ref descartado, con q_ref rumbo 30.00°; un Y-up añadido sigue detectado (90°). `pruebas_revision`: 32 OK, 0 fallos. q_ref capturados (dispersión ≤ 0.14°): robot 2 (id 17) `0.942758,-0.068114,0.326447,-0.000015`; robot 3 (id 16) `0.978543,-0.061787,0.196558,-0.000152`. Con eso el robot 3 da pose válida (0.46, −1.22, 0°) en `--solo-observar`; desfase de rumbo sin calibrar (se supone 0 por la captura a +X; la recta de calibración no cabe: 0.41 m libres al frente).
**Orden de rayos del robot 3: INVERTIDO** (1 de 5 y 0 de 3 barridos a favor del orden supuesto; mismo driver nuevo que el robot 4).
**Robot 1:** el agente micro-ROS había perdido la sesión con la placa tras quedarse sin batería; se reinició el proceso dentro de `rosdev` (el servicio lo relanzó) y la odometría llega. Su LIDAR publica localmente (slam_toolbox lo recibe) pero sus barridos y su TF no llegan por la red ni al relevo de la laptop ni al robot 3, aunque su odometría sí; contenedor `swan-lidar` reiniciado sin cambio. Hipótesis sin probar: enlace WiFi débil (−74 a −76 dBm) para mensajes grandes y fiables.
**Robot 2:** su contenedor `swan-lidar` no está corriendo; el último arranque terminó con `startup.ok = false` tras 7 rondas (el LIDAR no arrancó).


<a id="s83"></a>

## §83 — Experimento frontal de 2 robots (3 y 4) en físico; relevo a astra (Claude, 2026-11-17 ~20:45)

Formación «Frontal» de la GUI (`terminal_GUI/js/experimento.js`), robots 3 (OT id 17) y 4 (OT id 15), v_max 0.20, σ 0.5; registros `despliegue_v14/registros/frontal_*`. (1) nominal, y = 0: ambos llegan (0.5 / 4.5 cm; 23 s / 33 s), distancia mínima entre centros 0.57 m. (2) α, y = 0: r4 llega; **r3 queda encajonado** entre los robots 1 y 2 estacionados (pistas a 0.60 m a ambos lados; 148 inversiones, escudo 75 %, no llega en 60 s); mín. 0.68 m. Se movió el carril a y = +0.7. (3) α, y = 0.7: ambos llegan (3.8 / 3.7 cm; 25 s / 46 s, r3 parado 39 %), mín. 0.72 m. (4) mov, y = 0.7: **ninguno llega**: r4 parado por la vigilancia de OptiTrack (su cuerpo marcó 11.6° > 10° en esa zona; se añadió `--ot-qref` de sólo inclinación para el robot 4, opción `--solo-inclinacion` de `ot_qref.py`), r3 a 0.61 m de su meta con escudo 69 %; mín. 0.51 m. (5) mov: no corrió (error de argumentos: `--ot-qref` con valor negativo necesita `=`). Ningún contacto en todo el experimento. Observación del usuario: los robots son demasiado cautelosos con espacio de sobra (disco R_B 0.23 + C0 + margen de pistas no móviles); no se cambia sin decisión del usuario porque es lo entrenado.
Identificación definitiva tras recrear los cuerpos en Motive: **robot 2 = id 16, robot 3 = id 17** (los nombres `swan02`/`swan03` quedaron cruzados); robot 2: q_ref `0.978543,-0.061787,0.196558,-0.000152`, desfase −1.35° (recta con OptiTrack, dispersión 0.85°); robot 3: q_ref `0.942758,-0.068114,0.326447,-0.000015`, desfase +0.1°. Robot 2 con LIDAR de nuevo tras reiniciarse.
**Relevo:** Claude se quedó sin uso; los experimentos siguen con astra (Codex, terminal interactiva con el usuario). Documento de traspaso: `despliegue_v14/RELEVO_ASTRA.md`. Se cerró el relevo del robot 1 (sin LIDAR por red) para liberar una terminal.

<a id="s84"></a>

## §84 — Auditoría/relevo astra (2026-11-17, continuación en arena)

El usuario autoriza explícitamente mover robots 3 y 4 e incorporar robot 2; confirma haber retirado robot 1 de la arena. Se conservan las calibraciones definitivas de §83 y RELEVO_ASTRA.md, v_max 0.20 y el paquete/modelos congelados; sin commits. Primer paso: observación pasiva de los tres robots, registro de posiciones y compuertas antes de reposicionar. Se registrarán aquí también intentos fallidos, reposicionamientos y paradas. La observación anterior de exceso de cautela se conserva como hallazgo, sin cambiar R_B, C0 ni márgenes entrenados.

**Observación pasiva `astra_obs01` (12 s por robot):** r2 (0.74, −1.24, 2°), r3 (1.58, 0.13, 76°), r4 (1.46, 0.61, −90°). Las compuertas permiten telemetría; sólo inhiben `--solo-observar` y, en r4, «ya en la meta» (0.10 m). Edades observadas: odom 0.07–0.09 s, LIDAR 0.14–0.32 s, OT 0.00–0.01 s. Los tres terminan con ALTO confirmado. Separación r3–r4 ≈0.49 m: se crea ALTO y se pide reposicionamiento manual para comenzar el bloque con separación suficiente; no se enviaron mandos de movimiento. Registros `registros/astra_obs01_r{2,3,4}.{jsonl,out}`.

**Aclaración del usuario:** solicita reposicionamiento autónomo, no manual, y experimentos de tres robots tomados del diseño de `terminal_GUI/js/experimento.js`. La solicitud manual anterior queda descartada. Se añade `analisis_arena/corrida_astra.py`, sin modificar controladores/modelos: supervisor por CSV OT, caducidad 0.40 s, geocerca ±1.70 m y separación 0.50 m; ALTO al terminar/fallar. Excepción explícita de recuperación inicial con UN robot: desde separación ≈0.49 m se permite sólo abrir espacio, umbral inicial = max(0.48, separación inicial −0.005), restaurado a 0.50 al superar 0.55 m. No es una corrida experimental comparable. Primer movimiento: r4 a (1.5, 1.2), lejos del r3 estacionado debajo. Validación fuera de línea del supervisor: rechazo de proximidad, datos inválidos, geocerca, no finitos y caducidad; argumentos de los tres robots válidos con `--ot-qref=` y `--meta=`. El vigía añade sólo paradas, ninguna modificación de mandos del controlador.

**Corrida `astra_repos01_r4_arriba`**: modo nominal; plan `[{"robot":4,"meta":[1.5,1.2]}]`; duración máxima 30 s; fin: ALTO externo. Separaciones mínimas observadas (m): `{"2-3": 1.6102891268132564, "2-4": 1.9805293313016092, "3-4": 0.4913785191692856}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos01_r4_arriba_supervision.jsonl`.

**Resultado del reposicionamiento `astra_repos01_r4_arriba`: no hubo movimiento.** R4 permaneció NO_LISTO, sin odometría ni barridos durante el intento. Ping a 10.42.0.14 falló; r2, r3 y Orin sí responden. Se activó ALTO antes de armar y los tres relevos confirmaron cero. OptiTrack mantuvo las posiciones; separación mínima 0.49138 m. Diagnóstico SSH inicial usó por error alias swarm04 contra la Orin USB: verificación de clave rechazó la conexión; no se cambió ninguna clave ni se desactivó la comprobación. La clave de Orin coincide con la ya registrada para 192.168.55.1; usuario correcto `arasaka` recuperado del lanzador previo.

**Corrida `astra_repos02_r3_izquierda`**: modo nominal; plan `[{"robot":3,"meta":[-1.5,0.7]}]`; duración máxima 60 s; fin: ALTO externo. Separaciones mínimas observadas (m): `{"2-3": 1.607064913248373, "2-4": 1.9796123890663546, "3-4": 0.4913794855343474}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos02_r3_izquierda_supervision.jsonl`.

`astra_repos02_r3_izquierda`: r3 armó, giró de 76° a 42° y quedó bloqueado junto a r4 (posición ≈1.60,0.13; meta distante 3.15 m; u_N cero persistente). Parada deliberada para introducir una meta intermedia hacia abajo, sin cambiar escudo ni nominal. R4 sigue sin red; usuario lo revisa y pide continuar reposicionando r2/r3.

**Corrida `astra_repos03_r3_salida`**: modo nominal; plan `[{"robot":3,"meta":[1.15,-0.35]}]`; duración máxima 35 s; fin: OptiTrack inválido r4: ok. Separaciones mínimas observadas (m): `{}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos03_r3_salida_supervision.jsonl`.

**Cambio de alcance indicado por el usuario:** robot4 se quedó sin batería; continuar con robots2/3. La prueba de tres robots queda pendiente por hardware. El supervisor vigilará los cuerpos activos 16/17 (`--vigilar 2 3`); r4 apagado, si permanece en la arena, es obstáculo observado por el LIDAR, no se presupone retirado. `astra_repos03_r3_salida` fue rechazado antes de lanzar por pérdida de seguimiento OT del robot4 durante su revisión; no hubo movimiento en ese intento.

Resumen retrospectivo `astra_repos01_r4_arriba`: `{"r4": {"armado": false, "llego": false, "tiempo_llegada": null, "d_final": null, "pose_final": null, "escudo_pct": null, "parado_pct": null, "pausa_pct": null, "inversiones_mando": 0, "estado": "FALLO", "alto_confirmado": true}}`.

Resumen retrospectivo `astra_repos02_r3_izquierda`: `{"r3": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 3.1534, "pose_final": [1.6005, 0.1252, 0.7352], "escudo_pct": 26.5, "parado_pct": 100.0, "pausa_pct": 0.4, "inversiones_mando": 0, "estado": "FALLO", "alto_confirmado": true}}`.

**Corrida `astra_repos04_r2_sur`**: modo nominal; plan `[{"robot":2,"meta":[0,-1.5]}]`; duración máxima 30 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.6132460700215576}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos04_r2_sur_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 10.7, "d_final": 0.0254, "pose_final": [-0.0214, -1.4862, -3.0604], "escudo_pct": 0.0, "parado_pct": 20.6, "pausa_pct": 0.9, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `astra_repos05_r3_salida`**: modo nominal; plan `[{"robot":3,"meta":[0.8,-0.35]}]`; duración máxima 35 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.4428862589137093}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos05_r3_salida_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 8.4, "d_final": 0.0445, "pose_final": [0.8124, -0.3072, -2.0602], "escudo_pct": 0.0, "parado_pct": 15.5, "pausa_pct": 1.2, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `astra_repos06_r3_oeste`**: modo nominal; plan `[{"robot":3,"meta":[-1.5,0]}]`; duración máxima 35 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.156067355946443}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos06_r3_oeste_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 14.5, "d_final": 0.044, "pose_final": [-1.456, -0.001, 2.9576], "escudo_pct": 0.0, "parado_pct": 2.1, "pausa_pct": 0.7, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

**Plan de cruce con robots 2 y 3, derivado de la GUI:** formación `cruce.gen(2)`: r3 inicia (−1.5,0) y va a (1.5,0); r2 inicia (0,−1.5) y va a (0,1.5). Se reasignan los índices de GUI a los robots disponibles 3/2. Velocidad 0.20 m/s y σ=0.5. Primer bloque nominal → alfa → mov; si la continuidad de sensores y baterías lo permite, rotar siguientes bloques alfa → mov → nominal y mov → nominal → alfa. Reposicionamiento nominal por separado o en rutas despejadas. Posiciones/rumbos REALES se registran; no se afirma orientación inicial idéntica, porque el controlador de metas no fija orientación terminal. Toda corrida es descriptiva; no se descartan bloqueos ni intervenciones del vigía. Guardas del modelo sin cambios. Robot4 fuera del experimento por batería; frontal 3/4 `mov` y cruce con tres robots pendientes por esa causa.

**Corrida `astra_cruce23_b1_nominal`**: modo nominal; plan `[{"robot":3,"meta":[1.5,0],"sigma":0.5},{"robot":2,"meta":[0,1.5],"sigma":0.5}]`; duración máxima 60 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 0.6572877569968879}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cruce23_b1_nominal_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 40.9, "d_final": 0.1348, "pose_final": [0.0131, 1.3658, 2.5702], "escudo_pct": 15.6, "parado_pct": 25.2, "pausa_pct": 0.2, "inversiones_mando": 3, "estado": "LLEGO", "alto_confirmado": true}, "r3": {"armado": true, "llego": true, "tiempo_llegada": 24.3, "d_final": 0.0457, "pose_final": [1.4575, 0.0168, -0.2942], "escudo_pct": 14.8, "parado_pct": 17.7, "pausa_pct": 0.4, "inversiones_mando": 4, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `astra_repos07_r2_sur`**: modo nominal; plan `[{"robot":2,"meta":[0,-1.5]}]`; duración máxima 40 s; fin: ALTO externo. Separaciones mínimas observadas (m): `{"2-3": 1.9635384439699672}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos07_r2_sur_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 2.8483, "pose_final": [0.0143, 1.3483, -2.8764], "escudo_pct": 11.9, "parado_pct": 99.7, "pausa_pct": 0.3, "inversiones_mando": 0, "estado": "FALLO", "alto_confirmado": true}}`.

**Incidente r2 en `astra_repos07_r2_sur`:** tras girar a ~−165°, permaneció prácticamente inmóvil en (0.014,1.348), aunque el controlador enviaba v≈0.0894 m/s, ω≈+0.929 rad/s y el eco del relevo confirmaba esos valores; odometría vw≈(0,0), OT también quieto, compuertas vacías. No es bloqueo decidido por el escudo en ese tramo. Parada deliberada; diagnóstico de actuador/recepción/batería pendiente y se pregunta observación física al usuario. No se atribuye aún causa.

**Corrida `astra_repos08_r3_oeste`**: modo nominal; plan `[{"robot":3,"meta":[-1.5,0]}]`; duración máxima 35 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.3654354493786953}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos08_r3_oeste_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 19.2, "d_final": 0.0451, "pose_final": [-1.4554, 0.0061, -3.0854], "escudo_pct": 0.0, "parado_pct": 5.7, "pausa_pct": 0.5, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

Usuario observa robots funcionando, sin obstáculos salvo pared cercana; confirma batería baja pero disponible y pide llevar r2 al inicio. Se reintenta mediante metas intermedias. Estado MCU leído en Humble tras la parada: enabled=1, bad_cmds=0, stall_l=stall_r=0, cmd_age_ms=0; no aporta causa. La CLI DDS de laptop sin peers localhost no descubre al propio relevo; no se usa ese conteo para afirmar ausencia/duplicación de publicadores.

**Corrida `astra_repos09_r2_apartar`**: modo nominal; plan `[{"robot":2,"meta":[-0.5,0.9]}]`; duración máxima 25 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.4269676970926848}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos09_r2_apartar_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 5.1, "d_final": 0.1473, "pose_final": [-0.3532, 0.9126, -1.7804], "escudo_pct": 0.0, "parado_pct": 9.8, "pausa_pct": 2.0, "inversiones_mando": 1, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `astra_repos10_r2_sur`**: modo nominal; plan `[{"robot":2,"meta":[0,-1.5]}]`; duración máxima 30 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.173411352671347}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_repos10_r2_sur_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 15.9, "d_final": 0.0149, "pose_final": [0.0126, -1.4921, -0.9434], "escudo_pct": 0.0, "parado_pct": 1.9, "pausa_pct": 0.6, "inversiones_mando": 2, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `astra_cruce23_b1_alfa`**: modo alfa; plan `[{"robot":3,"meta":[1.5,0],"sigma":0.5},{"robot":2,"meta":[0,1.5],"sigma":0.5}]`; duración máxima 60 s; fin: OptiTrack caducado r2: 0.411s. Separaciones mínimas observadas (m): `{"2-3": 2.0971938050416323}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cruce23_b1_alfa_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": false, "llego": false, "tiempo_llegada": null, "d_final": 2.9922, "pose_final": [0.0126, -1.4921, -0.943], "escudo_pct": null, "parado_pct": null, "pausa_pct": null, "inversiones_mando": 0, "estado": "FALLO", "alto_confirmado": true}, "r3": {"armado": false, "llego": false, "tiempo_llegada": null, "d_final": 2.955, "pose_final": [-1.455, 0.006, -3.0872], "escudo_pct": null, "parado_pct": null, "pausa_pct": null, "inversiones_mando": 0, "estado": "FALLO", "alto_confirmado": true}}`.

`astra_cruce23_b1_alfa`: abortado antes de ARMADO en ambos robots por «OptiTrack caducado r2: 0.411s» del supervisor CSV. Las líneas del controlador mostraban OT 0.00–0.05 s antes del corte; no se demuestra fallo de seguimiento ni del modelo. Se detecta defecto de supervisión: evaluaba frescura sobre TODOS los cuadros de cada lote escrito al CSV, incluidos los históricos, en vez del último. Corregido: frescura real sobre el último cuadro (mismo límite 0.40 s), geometría/separación sobre TODOS los cuadros recibidos. Se conserva el intento fallido. Usuario pide probar ahora el modelo y luego incorporará obstáculos físicos; se prioriza `mov` y se dejará ALTO al acabar, sin iniciar otra corrida durante la colocación.

**Corrida `astra_cruce23_b1_mov`**: modo mov; plan `[{"robot":3,"meta":[1.5,0],"sigma":0.5},{"robot":2,"meta":[0,1.5],"sigma":0.5}]`; duración máxima 60 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 0.734630439574212}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cruce23_b1_mov_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 0.2343, "pose_final": [-0.0297, 1.2676, 2.594], "escudo_pct": 4.1, "parado_pct": 63.6, "pausa_pct": 0.2, "inversiones_mando": 3, "estado": "ALTO", "alto_confirmado": true}, "r3": {"armado": true, "llego": true, "tiempo_llegada": 22.5, "d_final": 0.0232, "pose_final": [1.5094, 0.0212, 0.7323], "escudo_pct": 16.0, "parado_pct": 6.7, "pausa_pct": 0.4, "inversiones_mando": 4, "estado": "LLEGO", "alto_confirmado": true}}`.

**Cierre antes de colocar obstáculos:** cruce `mov` terminó por duración de 60 s: r3 LLEGO en 22.5 s (error final 0.0232 m); r2 NO LLEGO (error 0.2343 m), con 34.5 s consecutivos inmóvil pese a mando no nulo publicado por el relevo; último mando (0,−1.2), odometría (0,0), compuertas vacías. Separación mínima 0.73463 m. No atribuir la falta de respuesta al modelo ni a batería sin diagnóstico: el mismo síntoma ocurrió en reposicionamiento nominal. Nominal previo: ambos llegaron, 24.3 s r3 / 40.9 s r2, mínimo 0.65729 m. Alfa no llegó a armarse por el defecto de frescura CSV corregido; no es una evaluación del modelo. Una corrida por brazo con distintos rumbos iniciales, no comparación estadística.
ALTO presente y confirmado en relevos r2/r3/r4; no quedan controladores activos. Verificación OT de 2 s: desplazamientos máximos `{"2": 3.3105890714470634e-05, "3": 6.444377394288185e-05}` m; posiciones `{"2": [-0.029675, 1.267569, 148.61093762240841], "3": [1.509302, 0.021204, 41.95772079405406]}`. Se conservan relevos, TF y difusor. Usuario colocará obstáculos; NO retirar ALTO ni lanzar mientras los coloca. Resumen: `despliegue_v14/registros/astra_cruce23_b1_comparacion.json`.

Diagnóstico pasivo adicional: consulta de publicadores `/robot2/cmd_vel` vía SSH al robot2 no devolvió salida en ~78 s pese al timeout interno; se terminó únicamente el cliente SSH local PID 81432. No se tocó ningún servicio ni se concluye cuántos publicadores ve el robot. Para próximas consultas usar límite externo de tiempo además de ConnectTimeout.

**Nueva solicitud del usuario:** cajas de ~0.50×0.30 m colocadas cerca del origen, arena libre; regresar autónomamente robots e iniciar experimento donde influyan. Solicita no cortar hasta llegar. Se añade `--hasta-llegar` en controlador y supervisor: suprime sólo plazo temporal, termina por llegada o ALTO/FALLO, conserva todas las vigilancias/escudo/políticas. Incompatible con `--seguir-al-llegar`. Humo TCP con mundo falso, modo mov y plazo nominal 2 s: continúa más allá del plazo y LLEGO a 4.1 cm con ALTO confirmado; registro `/tmp/astra_hasta_llegar_p02j3yty/robot.jsonl`. Segunda prueba específica de ALTO en marcha. `astra_obs02_cajas`: observación pasiva 10 s de r2/r3, telemetría válida y altos confirmados. Reposiciones alrededor del centro; después cruce GUI con cajas. Los retornos LIDAR de cajas grandes pueden estar clasificados como estructura, no necesariamente como pistas.

**Corrida `astra_cajas_repos01_r2_noroeste`**: modo nominal; plan `[{"robot":2,"meta":[-1.0,1.2]}]`; límite temporal ninguno (hasta llegar); fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.9802464092859757}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cajas_repos01_r2_noroeste_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 10.96, "d_final": 0.0507, "pose_final": [-0.9939, 1.1496, 2.3047], "escudo_pct": 2.7, "parado_pct": 6.4, "pausa_pct": 0.9, "inversiones_mando": 1, "estado": "LLEGO", "alto_confirmado": true}}`.

Humo `--hasta-llegar --alto` también PASS (salida `registros/astra_prueba_hasta_llegar_alto.out`), ALTO interrumpe aunque no haya plazo. Reposición r2 noroeste alcanzada en 10.96 s, error 0.0507 m. Barridos pasivos proyectados con OT (`astra_obs02_cajas.png`) muestran superficies de una caja alrededor de (0,0.5) y otra cerca de (0.5,−0.7), aproximaciones de caras visibles, no centros medidos. Se adapta el plan para ahorrar reposiciones y hacer que ambas influyan: **Intercambio diagonal NW–SE**, rotación de `intercambio.gen(2)` de la GUI, inicios r2 (−1.2,1.2), r3 (1.2,−1.2); metas intercambiadas. Radio efectivo 1.70 m (frente al 1.5 predeterminado), dentro de arena y márgenes. El controlador no recibe mapa/cajas; usa exclusivamente LIDAR. Ensayo exploratorio con obstáculos, no comparación pareada con el cruce previo.

**Corrida `astra_cajas_repos02_diagonal`**: modo nominal; plan `[{"robot":2,"meta":[-1.2,1.2]},{"robot":3,"meta":[1.2,-1.2]}]`; límite temporal ninguno (hasta llegar); fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 2.745584658982855}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cajas_repos02_diagonal_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 5.1, "d_final": 0.0404, "pose_final": [-1.2393, 1.1907, -1.9221], "escudo_pct": 0.0, "parado_pct": 5.9, "pausa_pct": 2.0, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}, "r3": {"armado": true, "llego": true, "tiempo_llegada": 9.6, "d_final": 0.0457, "pose_final": [1.2188, -1.1583, -2.0105], "escudo_pct": 0.0, "parado_pct": 9.4, "pausa_pct": 1.0, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

**Pausa solicitada por el usuario antes de lanzar el intercambio con cajas:** preparación diagonal completada (r2 −1.239,1.191; r3 1.219,−1.158; errores 4.0/4.6 cm). La corrida `mov` con cajas TODAVÍA NO SE LANZÓ. ALTO activado y confirmado; se consulta si el cable USB a Orin es necesario o puede sustituirse por SSH inalámbrico. Sólo inspección de red, sin cambiar interfaces ni rutas durante esta pausa.

**Corrida `astra_cajas_mov01`**: modo mov; plan `[{"robot":2,"meta":[1.2,-1.2]},{"robot":3,"meta":[-1.2,1.2]}]`; límite temporal ninguno (hasta llegar); fin: ALTO externo. Separaciones mínimas observadas (m): `{"2-3": 1.79695018561673}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cajas_mov01_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 1.566, "pose_final": [-0.2683, -0.6554, -0.151], "escudo_pct": 77.7, "parado_pct": 77.1, "pausa_pct": 0.2, "inversiones_mando": 1, "estado": "FALLO", "alto_confirmado": true}, "r3": {"armado": true, "llego": true, "tiempo_llegada": 23.0, "d_final": 0.0456, "pose_final": [-1.2253, 1.162, 2.8746], "escudo_pct": 3.5, "parado_pct": 4.8, "pausa_pct": 0.4, "inversiones_mando": 5, "estado": "LLEGO", "alto_confirmado": true}}`.

**Intercambio diagonal con cajas, astra_cajas_mov01.** El usuario reanudó por USB. R3 llegó en 23.0 s, error 4.56 cm. R2 quedó a 1.566 m. La sesión siguió más de 60 s. Con R2 inmóvil, su telemetría HTTP mostró enlace activo, ambas velocidades de rueda cero, enabled=1, sat_l=sat_r=1 y bad_cmds=0. ALTO manual por esa observación y cero confirmado en ambos relevos. Separación mínima 1.797 m entre centros. La causa de la saturación y el contacto con cajas quedan sin verificar. Gráfica OT y superficies LIDAR previas en registros/astra_cajas_mov01_trayectorias.png.

**Corrida `astra_cajas_mov02_recuperacion`**: modo mov; plan `[{"robot":2,"meta":[1.2,-1.2]}]`; límite temporal ninguno (hasta llegar); fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 2.0538671353741456}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_cajas_mov02_recuperacion_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 1.5661, "pose_final": [-0.2683, -0.6554, -0.1513], "escudo_pct": 45.8, "parado_pct": 100.0, "pausa_pct": 1.2, "inversiones_mando": 0, "estado": "ALTO", "alto_confirmado": true}}`.

**Observación del operador y prueba de recuperación de r2.** El operador vio unos 20 cm libres frente a la caja, sin choque, y considera las ruedas en buen estado. En el tramo quieto de astra_cajas_mov01 el controlador y el eco del relevo mantuvieron avance y giro (p. ej. en t=14842.48 s, publicado 0.0555 m/s y −1.014 rad/s, compuertas vacías). El ALTO manual fue posterior. Se añadió la opción experimental --rodeo: detecta 4 s de pose y odometría inmóviles y ensaya una submeta lateral elegida a partir de un barrido reciente, manteniendo la meta original y E13. Se validó selección con el barrido del atasco y rechazo de barridos vacíos/cerrados. Ensayo independiente astra_cajas_mov02_recuperacion: desde la pose inmóvil, r2 eligió (−0.216,−1.303) e intentó girar, pero no cambió la pose ni giraron las ruedas. El controlador terminó por ALTO tras el segundo tramo inmóvil. No llegó, error 1.566 m, r3 estacionado. «Terminación normal» en el resumen de supervisor indica salida ordenada del proceso; el evento del controlador da el resultado efectivo. Causa física o de firmware aún no determinada.

**Corrida `astra_loc_fisica01_r3`**: modo mov; plan `[{"robot":3,"inicio":[-1.2,1.2],"meta":[-1.2,0.5]}]`; límite temporal ninguno (hasta llegar); fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.4139926228439101}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_loc_fisica01_r3_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 5.6, "d_final": 0.108, "pose_final": [-1.2854, 0.4339, -1.3081], "escudo_pct": 0.0, "parado_pct": 14.3, "pausa_pct": 1.8, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

<a id="s85"></a>

## §85 — Astra, localización por arena y diagnóstico R2 (2026-11-17, antes de las 21:40)
**Integración.** V14 acepta --fuente-pose arena, --inicio-arena=x,y y --dimensiones-arena=W,H. FuenteArena ajusta las paredes con arena_loc usando la TF y las poses de odometría por rayo. La marca de inicio selecciona la simetría, sin rumbo de Motive. En este modo nunca se instancia el receptor OT. El supervisor independiente conserva ALTO por separación y geocerca usando OT. Una meta, sin --rodeo. El modo previo optitrack sigue siendo el predeterminado. El lanzador acepta inicio explícito en el plan por robot. Pruebas existentes de arena_loc: 30 pasaron. Humo TCP mov sin datagramas OT, meta alcanzada a 4.1 cm con ALTO confirmado. En la primera repetición falló el adaptador de sello JSONL (t_adq frente a t_acq interno), corregido antes de puntuar.

**Repeticiones del intercambio con cajas.** Con las dimensiones históricas de 3.94 × 3.94 m, la diferencia mediana directa entre los dos marcos fue 27.1 cm r2 y 18.3 cm r3. El cruce nominal anterior sin cajas produjo estimaciones LIDAR ciegas de lados largo/corto 3.872/3.613 y 3.742/3.487 m, sobre barridos alternados cada tres. Se tomó su promedio redondeado, 3.81 × 3.55 m, para una comparación exploratoria. Transformación rígida arena→Motive ajustada en el cruce anterior de ambos robots, utilizada sólo para puntuar. En el intercambio con cajas, mediana/p95 de error de posición 2.5/5.9 cm r2 y 4.1/6.6 cm r3, cobertura por tick 99.7/99.3 %. Rumbo mediana/p95 0.48/1.26° r2 y 2.69/4.92° r3. R3 excede los 2° de mediana históricos. La transformación con la geometría histórica daba 33.8/40.3 y 14.3/21.8 cm. Dimensiones aproximadas, sin medición con cinta. Comparación retrospectiva, no confirmatoria. Los ticks quietos de r2 tienen mucho peso. Ver arena_loc/resultados/astra_marcos_cajas.json.

**Pruebas pasivas físicas r3** en la marca noroeste y dos sesiones de 12 s sin armar. Con 3.94 × 3.94 quedó sin pose confiable al cierre. Con 3.81 × 3.55 obtuvo pose cerca de (−1.18,1.25,163°). Salida cero confirmada. Registros astra_loc_pasivo01/02_r3. **Primera prueba física activa** astra_loc_fisica01_r3: mov a 0.20 m/s, meta única (−1.2,0.5) en marco de arena, inicio asignado (−1.2,1.2), LLEGO 5.6 s desde armado. Error según arena_loc 0.108 m. Última pose del supervisor Motive (−1.3021,0.3185), meta equivalente (−1.1997,0.4126), error 0.1392 m. Cero poses OT en los ticks del controlador. Mínimo r2–r3 de 1.414 m. ALTO confirmado al cerrar. Ensayo funcional corto de un robot, no prueba de mejora de política ni evaluación de evasión.

**Diagnóstico r2.** Se verificó en la corrida anterior eco de velocidad no nula con encoders y OT inmóviles, sat_l=sat_r=1, enabled=1 y bad_cmds=0 en una muestra de estado. El código enlaza sat_l/r con saturación de los PI de rueda. El muestreo ROS actual no expone el duty aplicado, y la telemetría HTTP del puente muestra su propio campo cmd. En reposo después del ALTO los indicadores sat regresaron a 0. No hay evidencia suficiente para adjudicar el fallo a batería, fricción o control de rueda. Próximo diagnóstico: registrar simultáneamente referencia de cada rueda, duty aplicado tras el recorte, encoder, tensión bajo carga y OT con un arranque libre. El operador reposicionará r2 manualmente. No iniciar otra corrida hasta recibir su marca y arena libre.

**Trabajo de noche:** (1) medir los lados interiores y el desplazamiento del cuerpo Motive al centro de base, confirmar marco en puntos independientes y revisar el sesgo angular de r3; (2) capturar señales de r2 arriba en un ensayo corto desde reposo; (3) mañana repetir con igual inicio, rumbo y meta, sin submeta, para nominal/alfa/mov y registrar intervenciones y errores externos por separado. No hubo commits ni cambios en los módulos congelados.

**Corrida `astra_loc_fisica02`**: modo mov; plan `[{"robot":2,"inicio":[1.513,0.1353],"meta":[0.95,0.85]}]`; límite temporal ninguno (hasta llegar); fin: OptiTrack inválido r2: cuerpo inclinado 34° (¿Motive en Y-up?). Separaciones mínimas observadas (m): `{}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_loc_fisica02_supervision.jsonl`.
Resultados por robot: `{}`.

**Corrida `astra_loc_fisica03`**: modo mov; plan `[{"robot":2,"inicio":[1.513,0.1353],"meta":[0.95,0.85]}]`; límite temporal ninguno (hasta llegar); fin: ALTO externo. Separaciones mínimas observadas (m): `{"2-3": 2.7258492976687103}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_loc_fisica03_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 0.8508, "pose_final": [1.4356, 0.1514, 3.1051], "escudo_pct": 0.0, "parado_pct": 95.5, "pausa_pct": 0.4, "inversiones_mando": 0, "estado": "ALTO", "alto_confirmado": true}}`.

**Corrida `astra_loc_cajas04`**: modo mov; plan `[{"robot": 3, "inicio": [-1.301, 0.4043], "meta": [1.0, -1.0]}]`; límite temporal ninguno (hasta llegar); fin: terminación normal. Separaciones mínimas observadas (m): `{"2-3": 1.1599930649917698}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_loc_cajas04_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 18.1, "d_final": 0.0587, "pose_final": [1.0577, -0.9892, 1.8689], "escudo_pct": 0.0, "parado_pct": 1.7, "pausa_pct": 0.6, "inversiones_mando": 5, "estado": "LLEGO", "alto_confirmado": true}}`.

El usuario permitió expresamente compartir inicio y meta por OptiTrack. Recolocó r2; cuerpo 16 en (1.5071,0.0041) → marca inicial de arena (1.5130,0.1353). Observación pasiva con paredes dio ≈(1.54,0.15). astra_loc_fisica02 abortó antes de armar por inclinación absoluta aparente de 34°. En 347 cuadros válidos ésta fue estable (33.90°) y el usuario confirmó el robot plano. Referencia de postura recalibrada sólo para la supervisión de r2 (sin rumbo global, ver astra_r2_plano_2143.json). El supervisor sigue comprobando 10° relativos, altura ±3 cm, validez, geocerca y separación. Prueba sintética de 20° rechazada.
En astra_loc_fisica03, r2 autónomo por paredes, una meta (0.95,0.85), sin rodeo, avanzó 0.10 m y volvió a quedar inmóvil con ambos PI saturados, encoders quietos, u=(0.20,−1.20), escudo 0 % de ticks armados de navegación. Se dio ALTO manual, error final según localizador 0.8508 m. Evidencia sincronizable en astra_loc_fisica03_ruedas.jsonl. El fenómeno se reprodujo fuera del atasco original. No atribuir causa eléctrica específica hasta medir tensión y duty.

Ensayo físico con cajas astra_loc_cajas04: r3 con fuente arena y modelo mov, inicio por OT transformado a (−1.301,0.4043), una meta (1,−1), sin submeta ni rumbo objetivo, r2 inmóvil. LLEGO en 18.1 s, error interno 0.059 m y externo 0.086 m usando transformación del cruce de calibración. ALTO confirmado.

**Corrida `astra_v14_cajas_cmp01_nominal`**: modo nominal; plan `[{"robot": 3, "inicio": [1.0857, -0.9908], "meta": [-1.301, 0.4043]}]`; límite temporal ninguno (hasta llegar); fin: OptiTrack inválido r2: cuerpo inclinado 15° (¿Motive en Y-up?). Separaciones mínimas observadas (m): `{"2-3": 1.0843854195649258}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_v14_cajas_cmp01_nominal_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": false, "tiempo_llegada": null, "d_final": 2.5961, "pose_final": [0.9681, -0.857, 1.8878], "escudo_pct": 0.3, "parado_pct": 96.4, "pausa_pct": 0.1, "inversiones_mando": 1, "estado": "FALLO", "alto_confirmado": true}}`.

**Corrida `astra_v14_cajas_unica_alfa`**: modo alfa; plan `[{"robot": 3, "inicio": [0.9813, -0.8565], "meta": [-1.301, 0.4043]}]`; límite temporal 55 s; fin: terminación normal. Separaciones mínimas observadas (m): `{}`. ALTO confirmado r2/r3/r4: `[True, True, True]`. Registro de supervisión `despliegue_v14/registros/astra_v14_cajas_unica_alfa_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": false, "llego": false, "tiempo_llegada": null, "d_final": null, "pose_final": null, "escudo_pct": null, "parado_pct": null, "pausa_pct": null, "inversiones_mando": 0, "estado": "ALTO", "alto_confirmado": true}}`.


<a id="s86"></a>

## §86 — Análisis de todos los registros físicos del 2026-11-17 (Claude, 23:55; descriptivo, posterior)

Fuente: 33 registros de controlador con ≥ 20 ticks armados navegando (`despliegue_v14/registros/{frontal_*,astra_*,r4_*}.jsonl`) y §80…85. Para cada corrida: % de ticks con |v| real < 0.02 («parado») y, de esos, si el escudo recortó, si el nominal pedía ≈ 0, si el mando era un giro en el sitio o si se mandaba avance ≥ 0.05 sin que el robot se moviera.

**Lo que funciona (coincide con lo que vio el usuario):** en arena despejada los tres brazos llegan con error de 1–6 cm (17 de 19 corridas en que el robot no estaba bloqueado por otro robot parado, por su meta ocupada o por una falla de hardware); en reposicionamientos y corridas libres el tiempo parado es 2–15 % y casi todo es el giro inicial en el sitio; cero contactos en toda la jornada; cómputo ≤ 2.4 ms por tick.

**Modos de falla, por frecuencia e impacto:**
1. **Bloqueo frente a un robot parado o a la meta ocupada (5 corridas: `frontal_2_alfa_r3`, `frontal_4/5_mov_r3`, `astra_repos02_r3`, y r4 en `frontal_4_mov` por la causa 4).** El escudo E13 recorta el avance en el 95–96 % de los ticks parados con la pista más cercana a 0.55–0.60 m entre centros (los cuerpos se tocan a 0.46). En `frontal_4/5` la meta del robot 3 estaba ocupada por el robot 4, detenido por OptiTrack. En `frontal_2` el robot 3 oscila 152 veces por minuto entre dos robots estacionados a 0.60 m a cada lado. No hay ninguna conducta de salida: el nominal sigue empujando hacia la meta, el escudo lo frena y la política no aprendió a retroceder (v ∈ [0, v_max]: **los robots nunca van en reversa**).
2. **Gateo por cajas con velocidad dentro de la zona muerta (`astra_v14_cajas_cmp01_nominal_r3`: 96 % parado).** Con una caja entre el robot y la meta, la restricción dura por sectores v·n ≤ (ρ − R_B − C0)/TAU_S (TAU_S = 1.5 s) deja al nominal pidiendo 0.037 m/s hacia la caja; tras la cuantización se envían 0.03 m/s, que el robot no ejecuta (zona muerta medida ~0.03–0.05 m/s; §77–78). El robot queda «quieto pero satisfecho»: ni avanza ni rodea. Es el «demasiado conservador con el espacio» que observó el usuario, en su forma más visible.
3. **Robot 2 inmóvil con mando no nulo (`astra_cajas_mov01/02`, `astra_loc_fisica03`, `astra_repos07`: 77–100 % parado, el 77–100 % de ese tiempo con avance ≥ 0.05 mandado).** Eco del relevo correcto, firmware `enabled = 1`, ambos lazos PI saturados (`sat_l = sat_r = 1`), encoders y OptiTrack quietos, también lejos de obstáculos. Es hardware del robot 2 (tracción, motor o batería bajo carga), no del controlador ni del modelo. El firmware no corta por atasco (§76).
4. **Paradas por la calidad de OptiTrack:** el robot 4 se detuvo todo `frontal_4_mov` porque su cuerpo marcó 11.6° (> 10°); el supervisor de astra abortó dos corridas por inclinaciones aparentes de 15° y 34° del cuerpo del robot 2 con el robot plano. La protección funciona como se diseñó, pero un cuerpo de Motive mal definido deja al experimento sin robot.
5. **Arranque y red de LIDAR:** el robot 2 no levantó su LIDAR tras un reinicio (7 rondas, `startup.ok = false`); los barridos del robot 1 nunca salieron por la red; la Orin se reinició una vez y la laptop saltó de WiFi una vez (ruta e `iptables` perdidos).
6. **Titubeo:** 0–13 inversiones de giro por minuto en corridas libres (V14-M en el extremo alto, 10–13/min, como en simulación) y 152/min sólo cuando quedó atrapado (modo 1). El bloqueo de inversiones T_INV = 3 s es del nominal; la corrección de ω de V14-M no pasa por él.

**Conclusión:** el núcleo de control funciona; lo que falta es robustez ante situaciones que el entrenamiento no cubrió bien (metas ocupadas, cajas entre robot y meta, robots parados) y ante fallas de infraestructura. Propuestas en el mensaje al usuario de esta fecha; ninguna ejecutada.


<a id="s87"></a>

## §87 — Decisión del usuario: márgenes a la mitad y mejoras de robustez (2026-11-18 00:10)

Palabras del usuario: «podemos reducir a la mitad la distancia a la que se activan los escudos, aún hay muchísimo espacio disponible y aunque en simulación parece que hay colisiones en el robot real no. podemos irnos a .2 m en lugar de .5. implementa las otras mejoras». **Interpretación de Claude (declarada):** 0.5 m es la separación mínima entre centros que impone el escudo (2·R_B + C0 = 0.51 m); 0.2 m entre centros no es físicamente posible (los discos de cuerpo se tocan a 0.46 m), así que se reduce a la mitad el margen POR ENCIMA del cuerpo: C0 0.05 → 0.025, ε de pistas no móviles 0.05·s → 0.025·s, horizonte frente a estructura TAU_S 1.5 → 0.75 s, margen ORCA de la cautela a la mitad (0.01–0.175 m). R_B, EPS_MOVIL, T_P, T_B y los límites no cambian. Si el usuario se refería a otra distancia, se ajusta.
Implementación (agente de código, revisada por Claude al terminar): paquete `v14r/` (copia de `v13b/`, que sigue congelado), `--paquete v14r` en el despliegue, y mejoras activas con `v14r`: velocidad mínima fuera de la zona muerta (0.05 m/s si el escudo la admite), bloqueo de inversiones de giro de 3 s en la salida final de todos los modos, llegada por proximidad si la meta está ocupada, salida de atascos por submetas laterales (sin reversa), y `chequeo_previo.py`. Evaluación en simulación v14r frente a v13b con las políticas ya entrenadas (sin reentrenar) en el banco de desarrollo 130.8 M. Es un cambio fuera del protocolo confirmatorio de V14: lo que se mida en físico con v14r es descriptivo.


<a id="s88"></a>

## §88 — v14r (márgenes a la mitad) y mejoras de robustez: implementación y prueba en simulación (2026-11-18 madrugada)

Agente de código (Sonnet) dirigido por Claude; Claude verificó: diff de márgenes (sólo C0 0.025, TAU_S 0.75, EPS_ESTATICA 0.025, CAUTELA 0.01–0.175 m), `v13b` intacto (el protocolo V14 verifica), `controlador.sh` reenvía los argumentos y `pruebas_mejoras` 40/40. Reportado por el agente: `v14r/tests` 83 OK + 2 omitidas (paridad con v13, ya no aplica), paridad del despliegue 0.0 con `v13b` (11 975 comparaciones) y con `v14r` sin mejoras (12 221), `pruebas_revision` 32/32, `pruebas_chequeo` 18/18, humo TCP OK en los tres modos con cada paquete.
**Despliegue:** `--paquete v14r` (huella contra `despliegue_v14/manifiesto_v14r.json`; sha de políticas igual que antes). Con v14r, activas por omisión: C1 velocidad mínima 0.05 m/s si el escudo la admite; C2 bloqueo de inversiones de 3 s en la salida final de todos los modos (antes del escudo, que valida el ω que se manda); C3 llegada por proximidad si hay una pista a < 0.5 m de la meta, el robot a < 0.7 m y 2 s sin avanzar; C4 salida de atascos (no-progreso de 5 cm en 4 s y extensión < 0.35 m → submeta lateral 0.4–0.6 m al lado más libre, luego el contrario, máx. 3, sin reversa). Apagables (`--sin-mejoras` o por separado). `chequeo_previo.py`: semáforo por robot (ruta, ping, relevo con odom/scan/TF, OptiTrack fresco e inclinación corregida, metas libres).
**Simulación v14r frente a v13b** (sólo márgenes, sin C1–C4; mismas políticas; 1000 episodios pareados `mezcla`, banco 130.8 M; `rl/results/v14r/margenes_mitad.json`):

| Brazo | Éxito v13b → v14r | Contactos /1000 | J_σ v14r/v13b [IC 97.5 %] | Parado | Inversiones/min |
|---|---|---|---|---|---|
| B1 | 75.5 → 75.8 % | 2 → 8 | 0.980 [0.960, 1.002] | 24.3 → 23.0 % | 1.46 → 1.63 |
| V14-α | 74.5 → 75.0 % | 2 → 8 | 0.998 [0.977, 1.019] | 23.8 → 22.5 % | 1.67 → 1.72 |
| V14-M | 79.9 → 79.7 % | 1 → 3 | 0.980 [0.959, 1.002] | 14.9 → 13.6 % | 10.1 → 9.8 |

Lectura: en simulación la mitad de margen apenas cambia tiempo y éxito (−2 % de J_σ, IC que contiene 1) y los contactos suben de 1–2 a 3–8 por 1000 (diferencia pareada +0.2 a +0.6 puntos, IC que contiene 0). Holgura mínima mediana 0.173 → 0.156 m (B1). El banco casi no tiene cajas ni robots parados, donde se esperaba el beneficio; el efecto real se medirá en la arena (descriptivo). El usuario reporta que en físico no hubo colisiones con los márgenes completos.


<a id="s89"></a>

## §89 — Comparadores NO-RL puros (NH-ORCA, DD-AVOCADO, BB-PSO+RVO del profesor): diseño y PRERREGISTRO de la validación de fidelidad (Claude, 2026-11-18; antes de correrla)

**Pedido del usuario (2026-11-18):** paquete para desplegar en los robots físicos métodos NO-RL de la literatura y compararlos con el
nuestro; obligatorio el del artículo del profesor (Sanchez-Vaca, Sanchez-Ante, Abaunza 2026, BB-PSO + RVO con prioridades). Fecha: pruebas
físicas desde el **martes 2026-11-24**. Tres métodos: el usuario cambió RVO por ORCA y conserva AVOCADO y el del profesor. **Métodos PUROS**
(palabras del usuario: «nisiquiera v14 para paro de emergencia. metodos puros. si colisionan so be it»): sin N13, sin escudo E13, sin
cuantización, sin mejoras C1–C4, sin geocerca ni paro por proximidad. Sólo se reusa la infraestructura de V14: relevo, LIDAR → pistas
(rastreador de v13b), OptiTrack para la meta, registro, ALTO manual del operador, y mando cero si faltan datos.

**Paquete `theory_sim/comparadores/`** (no toca v12, v13b, v14r ni despliegue_v14):
- `metodos/bbpso.py`: ecs. 2, 5–14 del artículo (ec. 13 verificada sobre la imagen del PDF; ec. 4 con el signo físico correcto, el impreso
  es el de separación). Declarados D1–D7: `ip` = probabilidad por coordenada de muestra gaussiana (BB-PSO «exploiting»); partículas
  iniciales = RAV; RAV vacío → mayor tiempo a colisión; muestra fuera de RAV descartada; O = robots/objetos rastreados (paredes sólo en
  RAV); σ por coordenada; cota `norma` (texto, ec. 2) o `caja` (sus cifras: 26.11 m en 31.09 s = 0.84 m/s > v_max 0.7, y su RV en rejilla
  de la figura 1, sólo son compatibles con cota por componente). P_i = σ propia. a_max SWAN = 1.5 m/s² (el 2.0 del artículo es el del JetAuto).
- `metodos/avocado_dd.py`: DD-AVOCADO con el observador y la geometría ya verificados de v12 (tabla I: a .3, c .7, d 2, κ 14.15, ε 3.22,
  δ .57, b 0) y, del código público (actors.py), vecindad 2.5 m, 15 vecinos, τ = τ_obst = 2.5 s; ε_max 0.10, T 0.35 (hardware DD-AVOCADO);
  α = 1 − q sin suelo. **NH-ORCA** = el mismo núcleo con α = ½ y referencia = velocidad actual (RVO2), mismo ε_max/T/τ: la pareja
  ORCA–AVOCADO aísla el aporte de la opinión.
- `adaptador.py`: interfaz de N13 → sirve igual en `v14r.entorno` (sustituyendo `ep.n13[i]`) y en el robot. Marco F con la orientación de
  la odometría; vecinos = pistas confirmadas (móvil = recíproco); paredes = punto de estructura más cercano por sector de 10°; seguimiento
  NH-ORCA (T 0.35 s) para los tres (BB-PSO no tiene versión diferencial: declarado).
- Humo de desarrollo (no es la validación): 4 agentes, BB-PSO con P = 0 queda en un mínimo local de J (atracción α_i‖g − x'‖ contra la
  repulsión β_i/d de robots ya llegados); 8 robots en R = 1.63 m S3: 3 de baja prioridad no llegan; R = 3 m: todos llegan, 0 colisiones.
  La figura 2 del artículo muestra el círculo de **radio ≈ 12 m** (y de −6 a 18).

**Prerregistro de la validación de fidelidad** (`comparadores/validacion_papers.py`, simulador holónomo ideal `sim_holo.py`, estado de los
vecinos exacto como en los artículos):
- **V-BB** (artículo del profesor): 8 robots, R = 12 m, r 0.3, v_max 0.7, a_max 2.0, Δt 0.1, tol. 0.1 m, parámetros finales; S1–S10 × 10
  corridas (semilla base 1009 + k), BB-PSO y voraz, cota `norma` y `caja`. Criterios por cota: **B1** 0 pasos con colisión en todas las
  corridas; **B2** todos llegan (T_max 150 s); **B4** correlación de Spearman prioridad–tiempo de llegada < 0 con p < 0.05 en S3–S10
  (figura 3). Descriptivos: **B3** escenarios con tiempo y distancia medios dentro de ±15 % de las tablas 5/6 (leyéndolas como medias por
  robot); **B5** BB-PSO frente a voraz (ref. −1.38 % tiempo, −1.78 % distancia). Pasa la fidelidad del núcleo si B1, B2 y B4 pasan en la
  cota que se adopte; la cota se adopta según B3 (la que reproduzca las tablas), y si ninguna, `norma` (texto) y se declara.
- **V-AV** (AVOCADO): escenario de `simple_example.py` (10 agentes, R 3, r 0.2 ×1.1, v 1, Δt 0.1), sin no cooperativos y con {0, 3, 4} no
  cooperativos (lectura declarada del argumento `[0,3,4]`), 20 corridas. Criterios: **A1** sin no cooperativos, AVOCADO y ORCA sin
  colisiones y ≥ 95 % de llegadas; **A2** con no cooperativos, corridas con colisión de algún cooperativo AVOCADO ≤ ORCA (la afirmación
  central de AVOCADO).
- Si algo falla se reporta tal cual y se diagnostica antes de seguir al despliegue; no se reajustan parámetros para que pase.


<a id="s90"></a>

## §90 — Validación V-AV: FALLA A1 en la primera corrida; causa: referencia de la línea ORCA; corrección según el código público de AVOCADO (Claude, 2026-11-18)

**Resultado prerregistrado (§89), tal como salió** (`comparadores/validacion.out`, 20 corridas por brazo):
| brazo | corridas con colisión de un cooperativo | llegan los cooperativos | holgura mín. |
|---|---|---|---|
| AVOCADO, todos cooperativos | **20/20** | 100 % | −0.35 m |
| ORCA, todos cooperativos | 0/20 | **0 %** (60 s sin llegar) | +0.04 m |
| AVOCADO, {0,3,4} no cooperativos | 20/20 | 100 % | −0.40 m |
| ORCA, {0,3,4} no cooperativos | 0/20 (choques sólo entre no cooperativos) | 100 % | −0.40 m |
**A1 FALLA** (AVOCADO choca y ORCA no llega); A2 no evaluable con el núcleo defectuoso.

**Diagnóstico** (círculo de 10, desarrollo): con la referencia de la línea en la velocidad PREFERIDA (lectura de la ec. 7 del texto, la
que usaba v12) incluso α = ½ FIJO choca (20 pasos con colisión): el problema no es la opinión. Con la referencia en la velocidad ACTUAL,
AVOCADO no choca (0 pasos, holgura +0.005). El código público de los autores (`src/Agent.cpp`, `computeNewVelocity`, consultado
2026-11-18) usa `relativeVelocity = velocity_ − (other->velocity_ + (1 − attention)·noise)` y `line.point = velocity_ + (1 −
clip((α+1)/2, 0, 1))·u`, y **omite la línea si esa cuota es 0**; `prefVelocity_` sólo entra en `linearProgram2`. ORCA sin llegar = bloqueo
por simetría perfecta del círculo; el ejemplo Circle de RVO2 lo evita perturbando v_pref (‖δ‖ ≤ 1e-4), que aquí faltaba.
**Implicación para v12 (registro):** el DD-AVOCADO-SWAN de v12 usaba la referencia del texto; los resultados de v12 con ese brazo
heredan esta diferencia con el código de los autores.

**Corrección (desviación declarada del prerregistro, por error de implementación detectado por la propia prueba):** `referencia =
'actual'` por defecto y línea omitida con cuota 0 (`metodos/avocado_dd.py`); perturbación de simetría de RVO2 en la validación holónoma
(`sim_holo.correr(perturbar=1e-4)`; no se usa en SWAN ni en el robot). V-AV se repite con los MISMOS criterios A1/A2 y se reporta
como segunda corrida (`comparadores/resultados/validacion_av_v2.json`).


<a id="s91"></a>

## §91 — Validación de fidelidad: RESULTADOS (V-BB pasa con la cota por componente; V-AV: seguridad corregida, A1 falla por bloqueos) (Claude, 2026-11-18 noche)

**V-BB (artículo del profesor), prerregistro §89, 10 corridas × S1–S10 × {BB-PSO, voraz} × {norma, caja}:**
| cota / brazo | B1 0 colisiones | B2 todos llegan | B3 escenarios ±15 % | B4 Spearman P–T | T / D medios |
|---|---|---|---|---|---|
| norma / BB-PSO | sí | **no** | 4/10 | −0.41 (p 1e-27) | 41.6 s / 28.9 m |
| norma / voraz | sí | sí | 4/10 | −0.46 | 41.7 / 28.5 |
| **caja / BB-PSO** | **sí** | **sí** | **10/10** | **−0.18 (p 3e-6)** | **34.4 / 28.8** (artículo 35.4 / 29.2) |
| caja / voraz | sí | sí | 10/10 | −0.35 | 34.6 / 29.2 (artículo 35.9 / 29.8) |
B5 (BB-PSO − voraz): caja −0.6 % tiempo, −1.3 % distancia (artículo −1.38 %, −1.78 %); norma −0.05 % / +1.3 %. Ej. S1 caja: 30.3 s / 25.6 m
frente a 31.09 / 26.11. **La lectura por componente reproduce sus tablas; se ADOPTA `cota='caja'`** (por defecto en `bbpso.py` y en el
controlador). B1, B2, B4 pasan → núcleo BB-PSO fiel. Las tablas se leen como medias por robot (tiempo de llegada y longitud de
camino), círculo de radio 12 m (figura 2). El artículo previo de los autores (ICINCO 2025, SciTePress 10.5220/0013720000003982) tampoco
define `ip` ni la forma de la cota; D1 (ip) sigue siendo lectura nuestra.

**V-AV, corrida 2** (tras §90): AVOCADO todos cooperativos 9/20 con colisión; ORCA 0 % de llegadas. Causa adicional encontrada:
(i) error mío, la rama de AVOCADO seguía calculando u con v_pref; (ii) el observador de v12 (`v12.avocado.AVObserver`) difiere del
código público (`Agent.cpp`, `computeAlphas`) en cuatro puntos: la atención usa el tiempo a colisión con las velocidades ACTUALES
(v12: v_pref − v_j); la evidencia usa la u del paso ANTERIOR; la opinión no se recorta; con u = 0 inicial sí hay evidencia (negativa).
**Corrección:** observador `ObsCodigo` reescrito tal cual el código público, u con la velocidad actual (`metodos/avocado_dd.py`).
**V-AV, corrida 3** (`resultados/validacion_av_v3.json`, 20 corridas):
| brazo | corridas con colisión de cooperativo | llegan los cooperativos | t_fin medio |
|---|---|---|---|
| AVOCADO, todos cooperativos | **0/20** | **71 %** | 54.1 s |
| ORCA, todos cooperativos | 0/20 | **0 %** (anillo bloqueado a r ≈ 0.7 m) | 60 s |
| AVOCADO, {0,3,4} no cooperativos | 0/20 | 100 % | 8.9 s |
| ORCA, {0,3,4} no cooperativos | 0/20 | 100 % | 8.9 s |
**A1 FALLA** (llegadas < 95 % en los dos); **A2 pasa pero sin poder discriminar** (0 = 0). Lectura: los núcleos ya no chocan; el modo
de falla es el bloqueo simétrico en un círculo muy denso (10 agentes de radio 0.22 en R = 3; con 2 y 4 agentes ORCA llega). La lectura
del escenario `CircleSimulator(10, 3.0, [0,3,4])` es nuestra (el significado de los argumentos no está documentado). No se ajustó nada
para que pase. Para la arena (2–4 robots en 4 m) el bloqueo simétrico es un modo de falla esperable de ORCA y posible de AVOCADO.


<a id="s92"></a>

## §92 — Comparadores puros en la simulación SWAN (entorno V14 v14r, desarrollo): parámetros literales (Claude, 2026-11-18 ~02:00; descriptivo)

Banco 130 960 000 + k (200 episodios por brazo, estrato `mezcla`, v_max 0.20, mitad σ simétricas y mitad heterogéneas; misma escena,
planta y sensores por semilla). Brazos comparadores PUROS (en su proceso: escudo nulo, sin Q, sin pendiente); referencia V14 nominal con
su tubería completa. `comparadores/resultados/sim_swan_20261118_0147.json` y `_0159.json`.
| brazo | éxito | contacto (robot / estructura) | sin llegar a T_max | inversiones/min | parado | ms/tick |
|---|---|---|---|---|---|---|
| NH-ORCA (literal) | 31.0 % | 4.5 % (9 / 0) | 64.5 % | 48.5 | 40 % | 3.1 |
| DD-AVOCADO (literal) | 32.5 % | 6.0 % (12 / 0) | 61.5 % | 48.5 | 40 % | 3.2 |
| BB-PSO profesor (literal, caja) | 0 % | 74.5 % (0 / 149) | 25.5 % | 53.9 | 41 % | 91 |
| BB-PSO + envoltura NH-ORCA (D8) | 0 % | 11 % (0 / 22) | 89 % | 74.1 | 24 % | 95 |
| V14 nominal (referencia) | 72.5 % | 0 % | 27.5 % | 2.4 | 22 % | 2.6 |
Lectura (descriptiva, sin prerregistro de umbrales):
1. ORCA y AVOCADO: el titubeo (≈ 48 inversiones/min) y el 40 % parado salen del seguimiento NH con T = 0.35 s (valor de DD-AVOCADO en
   TurtleBot 2) frente al retardo de mando de los SWAN (0.10–0.27 s): es el mismo fenómeno que llevó a V13/V14 a T_NH 1.4 (§62).
2. BB-PSO: holónomo sin cota del error de seguimiento → choques con paredes; con la envoltura NH-ORCA (P_AHV + radios + ε_max) los
   choques caen a 11 % pero no llega nunca: con d_safe = 2.1 m (afinado en un círculo de 24 m con r = 0.3) la repulsión β_i/d supera a la
   atracción α_i en casi toda la arena de 4 m (mínimos locales de J; humo TCP: se detiene a 0.63 m de una meta a 0.71 m de un poste).
   91–95 ms/tick (10 Hz al límite en la laptop).
3. Los parámetros de los tres artículos son de su escala y su plataforma; la decisión de usarlos literales o reajustarlos con el
   procedimiento de ajuste de cada artículo (BB-PSO: búsqueda en rejilla con su puntaje S; AVOCADO: optimización bayesiana) queda al
   usuario.


<a id="s93"></a>

## §93 — Decisiones del usuario y PRERREGISTRO del reajuste de los comparadores (Claude, 2026-11-18 ~02:30; antes de correrlo)

**Decisiones del usuario (2026-11-18, respuestas a tres preguntas):** (1) **«Literal + reajustado»**: dos configuraciones por método, la
literal y una reajustada a la arena SWAN con el procedimiento de ajuste del propio artículo, mismo presupuesto, en simulación; se reporta
todo. (2) **BB-PSO con la envoltura NH-ORCA (D8)** (P_AHV + radios + ε_max), la misma adaptación holónomo→diferencial que los otros dos.
(3) **Vecinos por LIDAR**, el mismo contrato de información que V14 (sin OptiTrack de los demás).
Cambio de rendimiento sin efecto en el resultado: tiempo a colisión de BB-PSO vectorizado (S1 corrida 0 idéntico: 30.30 s / 25.63 m);
91 → 18 ms/tick en la simulación SWAN con 2 robots.

**Prerregistro del reajuste** (`comparadores/ajuste.py`): banco de AJUSTE 130 970 000 + k, 80 episodios pareados por evaluación (mezcla,
v_max 0.20, mitad σ heterogéneas), **36 evaluaciones por método**, criterio común S = 1000·(fracción con contacto) + media(J_σ)/T_max
(puntaje del artículo del profesor con J_σ de V14). NH-ORCA y DD-AVOCADO: optimización bayesiana (GP Matérn 5/2 + EI, implementación
propia; 8 de hipercubo latino + 28) en T ∈ [0.35, 1.6], ε_max ∈ [0.03, 0.12], τ = τ_obst ∈ [1, 6] (+ a ∈ [0.3, 3], κ ∈ [1, 20],
ε ∈ [0.5, 6], δ ∈ [0.1, 0.9] para AVOCADO; c, d, b fijos de la tabla I). BB-PSO: su rejilla por etapas I–III (12 + 16 + 8 = 36), con
d_safe escalado por R_B/0.3 (0.92–1.61 m) y el T, ε_max de la envoltura iguales a los elegidos para NH-ORCA. Se elige el menor S de
cada método (sin otro criterio).
**Comparación** (`comparadores/comparar_sim.py`): banco NUEVO 130 980 000 + k, 200 episodios pareados, literal y reajustado de cada
método + V14 nominal; descriptiva (éxito, contactos, J_σ, inversiones, parado). Al físico van la literal y la reajustada de cada método;
el protocolo físico se prerregistra aparte con el usuario.


<a id="s94"></a>

## §94 — Reajuste de los comparadores y comparación en simulación SWAN: RESULTADOS (Claude, 2026-11-18; descriptivo, según §93)

**Reajuste** (`comparadores/resultados/ajuste.json`, banco 130 970 000 + k, 80 episodios por evaluación; se elige el menor S, sin otro
criterio, como se prerregistró):
- **NH-ORCA** (36 evaluaciones BO): 13/36 sin contacto en el banco de ajuste; ganador T = 0.375 s, ε_max = 0.118 m, τ = τ_obst = 4.22 s
  (S 0.85; éxito 31 % en ese banco). La BO prefirió T cerca del límite inferior (0.35, el literal): subir T no mejoró S.
- **DD-AVOCADO** (36 BO): ninguna configuración sin contacto; ganador T = 0.571, ε_max = 0.115, τ = τ_obst = 1.01, a = 1.24,
  κ = 9.05, ε = 3.18, δ = 0.268 (S 38.3; contacto 3.75 %, éxito 36 %).
- **BB-PSO + D8** (rejilla por etapas): **34 evaluaciones distintas, no 36**: el punto base de las etapas II y III ya estaba evaluado en
  la etapa anterior y se reutilizó (efecto del diseño de la rejilla; no se agregaron evaluaciones para completar). Ganador α = 2, β = 7,
  T_h = 3.0, d_safe = 0.92 m (el menor de la rejilla, 1.2·R_B/0.3), N = 40, |RV| = 50, ip = 0.85, envoltura con T 0.375 / ε 0.118 de
  NH-ORCA (S 26.0; contacto 2.5 %). **Éxito 0 % en las 34 evaluaciones.**

**Comparación** (`comparadores/resultados/comparar_sim.json`, banco NUEVO 130 980 000 + k, 200 episodios pareados):
| brazo | éxito | contacto (robot / estructura) | sin llegar | T llegada | J_σ | inversiones/min | parado | ms/tick |
|---|---|---|---|---|---|---|---|---|
| NH-ORCA literal | 39.0 % | 3.0 % (6 / 0) | 58.0 % | 35.9 s | 49.6 | 48.0 | 38 % | 3.5 |
| NH-ORCA reajustado | 36.5 % | 2.0 % (4 / 0) | 61.5 % | 36.9 s | 50.7 | 47.7 | 39 % | 3.5 |
| DD-AVOCADO literal | 39.5 % | 3.5 % (7 / 0) | 57.0 % | 36.5 s | 50.0 | 48.5 | 37 % | 3.5 |
| DD-AVOCADO reajustado | 44.5 % | 3.0 % (6 / 0) | 52.5 % | 37.1 s | 48.6 | 33.4 | 33 % | 3.5 |
| BB-PSO + D8 literal | 1.0 % | 9.5 % (0 / 19) | 89.5 % | 44.6 s | 63.9 | 75.4 | 23 % | 35 |
| BB-PSO + D8 reajustado | 0 % | 9.0 % (0 / 18) | 91.0 % | 47.7 s | 64.5 | 73.4 | 26 % | 36 |
| V14 nominal (referencia) | 75.0 % | 1.0 % (2 / 0) | 24.0 % | 29.3 s | 32.3 | 2.8 | 20 % | 2.7 |

Lectura (descriptiva):
1. El reajuste casi no cambia a NH-ORCA (literal y reajustado dentro del ruido de 200 episodios). DD-AVOCADO reajustado sube 5 pp de
   éxito y baja las inversiones de 48 a 33/min (T 0.57 en vez de 0.35). BB-PSO no llega en ninguna de sus dos configuraciones.
2. Sesgo del ganador visible: contacto en el banco de ajuste 0 / 3.75 / 2.5 % frente a 2 / 3 / 9 % en el banco nuevo (ORCA / AVOCADO /
   BB-PSO). Se reporta el banco nuevo.
3. V14 nominal en este banco: 75 % de éxito y 1 % de episodios con contacto (2 contactos robot-robot), con su tubería completa. Se
   reporta tal cual (en §92, otro banco, fue 0 %).
4. Al físico van las dos configuraciones de cada método, congeladas en `comparadores/configs.py` (copia exacta de ajuste.json; prueba
   `test_configs_igual_a_ajuste`). `controlador_comparador.py` y `lanzar_grupo.sh` exigen `--config literal|reajustado`; BB-PSO va
   siempre con la envoltura D8 y la cota «caja». Se quitó la opción `--T-nh` del controlador (T sale sólo de la configuración).
5. **Humo TCP con las configuraciones congeladas** (`comparadores/humo_configs.out`, mundo falso de despliegue_v14: arena 4 m, poste en
   (0.35, 0.45), meta (0.9, 0)): NH-ORCA y DD-AVOCADO, literal y reajustado: **OK** (LLEGO, 0.04 m). BB-PSO y BB-PSO voraz, literal y
   reajustado: **FALLA** (arma, rodea el poste por abajo y queda a 0.6–0.9 m de la meta, del lado opuesto al poste, girando en el sitio
   a |ω| = 1.2 hasta agotar la duración). Diagnóstico con el registro: RAV no vacío (8–21 de 50), J constante ≈ 2.31: la meta queda
   ENTRE el robot y el poste, y la pendiente de la repulsión de la ec. 13 iguala a la de la atracción (literal: d_safe 2.1, poste a
   1.3 m; reajustado: β = 7 y la cola de tanh fuera de d_safe 0.92, poste a 1.6 m). Es un mínimo local de J [CORREGIDO en §110: causa principal = nuestro D5, no el método] (propiedad del método con
   esos parámetros, el mismo mecanismo que en §92), no una falla de infraestructura. Con la envoltura D8 el vH elegido es
   pequeño y lateral, y el seguimiento NH (región B) gira en el sitio en lugar de detenerse. No se corrige (métodos puros).

## §R12-20261119 — Diagnóstico comparativo pasivo (protocolo)
Con la arena a cargo de Claude, comparar por boot_id las respuestas serie, la transición al nodo y los barridos, con R3/R4 como referencias. Contrastar código portable contra arranque anterior y distinguir alimentación, enlace serie, publicación y tracción. Un éxito en un arranque no acredita reparación estable. No intervenir en servicios de la arena durante las pruebas.

### Resultado §R12-20261119 (sin intervención de servicios)
Historial portable agrupado por boot_id con preflight guardado: R1 4/8 encendidos con al menos un éxito, R2 2/8, R4 3/6. En ninguno de los encendidos con registros múltiples cambió el resultado entre intentos. Son registros operativos seleccionados, no tasas poblacionales. Los tres usan la misma biblioteca instalada (sha256 cf92c178…ff0ebc). El kernel sólo conservó el encendido actual de cada robot; no imputar cero alarmas a los anteriores. Datos de origen: Hackerboard Firmware/lidar_arranque/registros/estudio_r12_20261119/.

- R2 915d6965: dos comprobaciones consecutivas de siete rondas sin descriptor, INFO ni HEALTH. Aceptación local 15 s: 0 scans y 475 odometrías (31.63 Hz). USB enumerado, puente CP2102 serie 0001 en ttyUSB1, MCU CP2102N en ttyUSB0. Siete mensajes de kernel OC ALARM durante este encendido; cero para R1/R4 en la misma extracción. Sin canales de tensión encontrados en sysfs en R1/R2. Es evidencia a favor de medir la alimentación de R2, no medida de la tensión del sensor ni demostración de causalidad. Ya el 3-nov, con el driver anterior, R2 daba 0 bytes a HEALTH, INFO y RESET con R1 como control positivo. En octubre recuperó flujo tras abrir y revisar el robot. La prueba temprana fuera de Docker y el ensayo motor parado del 17-nov reproducen el silencio. Reparación a discriminar con hardware: mismos puertos y alimentación, cruce recíproco de conjunto sensor/adaptador/cable R2↔R4 con equipos apagados y R4 verificado previamente. Si el fallo migra, aislar primero el cable y después adaptador/cabezal; si permanece, contrastar con fuente compatible conocida buena, preservando el resto y midiendo tensión en el conector del sensor durante el encendido. Repetir condiciones en orden inverso por intermitencia.
- R1 27bdde4e: primer intento positivo, 1972 muestras válidas en arranque. En 15 s dentro del robot, 112 scans a 7.43 Hz, 360 rayos, mínimo 168 válidos, sin mensajes inválidos; hueco de 1.33 s, odom 27.52 Hz con hueco de 1.26 s. Driver informa 7.55 Hz / 0 bytes desalineados durante un minuto. Laptop en ventana posterior común de 30 s: R1 35 scans a 1.79 Hz entre primero y último, hueco 6.36 s y primera recepción a 10.34 s; 106 odometrías con hueco 5.80 s. El caudal de llegada se degrada también en odometría. AP midió -78 dBm para R1, -66/-63/-60 para R2/3/4. Se observó cola llena en SLAM de R1, también documentada el 3-nov con el software previo. La debilidad de enlace es una hipótesis comprobable; recepción local tampoco pasó el límite de hueco de 1 s. A/B propuesto: mover únicamente el AP más cerca de R1, preservar batería y software; verificar simultáneamente desde R1 y laptop en dos ventanas de 120 s, volver a posición inicial y repetir. Si persiste, comparar antes/después del software con la misma batería, topología y carga; conservar los fallos de arranque, primero comparar por boot y luego continuidad entre arranques exitosos.
- Controles de laptop 30 s: R4 204 scans a 7.39 Hz, hueco máximo 0.74 s (pasa). R3 cero scans y 958 odometrías; no usarlo como control positivo en esta sesión. La comprobación local de R4 por el usuario SSH sin acceso al daemon Docker no fue evaluable. Verificación de 30 s sólo descriptiva; para aceptar una reparación exigir verificación estándar de 120 s y reiteración en encendidos independientes. El problema de tracción de R2 requiere otra medición (duty y tensión bajo carga); las odometrías recibidas aquí sólo verifican publicación.

### §R1-TRANSPORTE-20261119 — Protocolo
Comparar la ruta local y recepción laptop de R1; explorar transporte alternativo reversible si persisten pérdidas, sin interferir con el relevo de arena ni enviar movimiento. Validación objetivo: 120 s, ≥4 Hz, hueco <1 s y barridos válidos. Registrar también fallos de acceso.


<a id="s95"></a>

## §95 — Arena 2026-11-19: estado de red, LIDAR y OptiTrack antes de las pruebas (Claude, ~15:10; descriptivo, sin mover robots)

**Red:** la Orin se había reiniciado (ruta de la laptop e `iptables` perdidas); el usuario las repuso. La laptop llega a los 4 robots (2–9 ms en reposo).
**LIDAR por robot (tras reinicios hechos por el usuario ~14:50):** r1 `swan-lidar` OK a la primera (3.6 Hz, 1972 válidos); r4 OK a la primera (3.2 Hz, 1871);
r2 mudo (7 rondas sin descriptor, mismo patrón del 17); r3 mudo en este arranque: `lidar_arranque` agotó toda la escalera (robusto, espera, reset,
rebind, authorized: `sin_flujo`) y por dependencia no arrancó `lidar-continuo` ni el contenedor `slam` (antes del reinicio publicaba 6.8 Hz).
**WiFi (canal 6, 2.4 GHz):** con los relevos de la laptop activos el ping a los robots sube a 0.2–3 s, también medido DESDE la Orin, así que es el aire,
no el reenvío USB. Sin relevos: r3/r4 2–3 ms, r1 75 ms medio (máx 670) con −78 dBm. Con sólo los relevos r3/r4: r4 5 ms, r3 34 ms, r1 327 ms.
El tráfico real es pequeño (≤ 120 kB/s por robot), así que el cuello es el tiempo de aire del enlace débil de r1. La laptop está en DroneOps 2.4 GHz
canal 10 (se solapa con el 6); existe DroneOps_5G (canal 153). Semáforo `chequeo_previo`: r4 VERDE; r3 ROJO (odom sí, sin barrido ni TF: contenedor caído);
r1 ROJO (sin ping/odom con el canal saturado).
**OptiTrack:** los cuerpos de Motive ahora son ids 1–4 (`swan01`…`swan04`), no 14–17: los q_ref y desfases del 17 NO valen. Inclinación aparente del eje z
de cada cuerpo 89°, 153°, 174°, 120° (marcos girados): hay que identificar qué cuerpo es cada robot y capturar q_ref (robot plano mirando a +X) y desfase.
Sesión: `despliegue_v14/registros/sesion_20261119/` (CSV OT, salidas de relevos y TF de r4).

### §R1-TRANSPORTE-20261119 — Resultados
Cuatro reconexiones del watchdog de R1 documentadas en dos logs independientes: 14:56:41→48, 15:01:25→33, 15:03:34→41 y 15:04:18→24. Mismo perfil, conectado, IP válida; tres pings fallidos disparan scan+activación. No prueba que los pings fueran falsos; sí que se fuerza una reasociación adicional. El WiFi tenía power_save off y USB activo. En una primera pareja 120s no se obtuvo salida (el relevo de R1 desapareció durante la prueba); se conservaron mediciones siguientes, con ventanas solapadas parcialmente. R1 local 910 scans/120s, 7.60 Hz, hueco 1.56 s; laptop independiente sin mapas 906/120s, 7.73 Hz, hueco 1.50 s; canal SSH comprimido 922 scans y hueco de llegada 2.576 s. Ninguna pasó el hueco <1 s. Se descarta instalar el túnel como solución. Pruebas previas a corrección, no aceptación posterior.
Se preparó wifi-watchdog-r1.sh basado en sha256 del instalado, con 3 rondas consecutivas antes de reactivar sólo el perfil host_environment. Estado reiniciado por ping exitoso; si está desconectado, reintento inmediato. Prueba con nmcli/ip/ping simulados: dos rondas sin activación, recuperación limpia contador, tres rondas provocan exactamente una activación, desconectado reconecta. Copia en ~/reparacion-r1/vigilante.sh de R1. Instalación privilegiada denegada por sudo (requiere contraseña); original intacto. Aplicador con hashes, copia de respaldo y reemplazo atómico en red_pruebas/robot/aplicar_vigilante_r1.sh. Pendiente validar en la arena, observar también huecos locales.
**Calibración OT (2026-11-19, ~15:25):** el usuario confirma `swanN` = robot N (ids 1–4) y que los cuatro robots estaban planos mirando a +X. q_ref capturados
(dispersión ≤ 0.19°, 3 s): r1 `0.698545,-0.032425,0.714830,0.001626`; r2 `0.984034,-0.035602,0.174346,-0.003559`; r3 `-0.995773,0.072779,0.055558,-0.007270`;
r4 `0.865072,-0.028218,0.500852,0.001112`. Inclinación corregida 0.0°. Desfase de rumbo supuesto 0 (sin recta). Semáforo: r4 VERDE con valores reales; r3 ROJO
(sin barrido). Tabla y comandos en `despliegue_v14/registros/sesion_20261119/CALIBRACION.md`.
**Recta de calibración r4 (2026-11-19, autorizada por el usuario):** 0.10 m/s × 2 s hacia +X (`registros/sesion_20261119/r4_recta_cal.jsonl`): avance 0.213 m
odometría / 0.217 m LIDAR, retardo de arranque 0.13 s, pico 0.167 m/s (sobrepaso ×1.67), frenado 1.3 cm OT / 1.6 cm odometría. **Desfase de rumbo −2.9°**
(dispersión 2.06°, n = 197). Es la diferencia entre la colocación «a +X» del usuario y el rumbo real; se usa `--desfase-rumbo=-2.9`. ALTO confirmado.

### R1 instalación y verificación poscambio; R2 tras reconexión (19-nov)
R1 instalado con copia anterior y hash verificado 4398e908…bceb1015. Timer activo, 0 reactivaciones del perfil registradas desde instalación hasta lectura posterior al ensayo. En 120 s: R1 local 866 scans, 7.21 Hz, hueco 2.136 s; odom hueco 2.107 s, 55 mapas. Observador laptop 845 scans, 7.40 Hz, hueco 1.472 s. Cero mensajes inválidos; ambos fallan continuidad <1 s. Resultados JSON en estudio_r12_20261119/r1-{local,laptop}-post.json. No se prueba causalidad de la pausa restante.
R2 boot cf151acd: USB ttyUSB1, 7 rondas sin descriptor, cero nodos. Verificación primaria sin JSON al reiniciarse el contenedor; repetir independientemente en rosdev 30 s: 0 scans, 978 odometrías a 32.58 Hz. Sin mandos de movimiento.
**r1 por la red (2026-11-19 ~15:45):** LIDAR local OK desde su arranque 27bdde4e. Con su relevo en la laptop el semáforo da VERDE (odom, barrido, TF, OT 0.0°),
pero en 15 s llegaron 49 odometrías (3.3 Hz; el robot publica ~27 Hz) y 12 barridos (0.8 Hz), con ping de 0.9–1.3 s durante la prueba. Con
T_LIDAR_MAX = 0.50 s el controlador estaría parado casi todo el tiempo: r1 NO es operable como robot activo con el enlace actual (−77 dBm). r4 no se degradó
(ping 3 ms). r2 se reinició otra vez (boot cf151acd): 3 arranques de LIDAR sin respuesta → failed. r3 sigue con el LIDAR mudo desde las 14:50.

### R2 — contraste retrospectivo por encendido y protocolo físico pendiente (19-nov)
Nueve boot_id con comprobación guardada. Dos éxitos en ronda 1 (misma serie del cabezal, salud 0); siete encendidos sin éxito, con 16 comprobaciones completas fallidas de 7 rondas y una interrumpida. Ninguna transición fallo→éxito dentro del mismo encendido observado. Último cf151acd ya en failed. Diagnóstico físico pendiente, no sustituir piezas por inferencia sola. Para minimizar cambios en arena, medir primero en el conjunto fallido la alimentación en el conector del cabezal durante el arranque y contrastar con referencia funcional. Si es estable, usar arnés compatible conocido bueno en R2, manteniendo fuente, adaptador, cabezal y puerto. Repetir en A/B/A porque el mero reencendido puede recuperar el sensor. Si persiste, separar adaptador y cabezal en condiciones equivalentes; un adaptador cambiado debe identificarse antes de interpretar resultados. Criterio propuesto para volver a arena: 5 arranques en frío consecutivos con salud y 120 s de barridos aceptados por encendido; no es garantía estadística de fiabilidad futura.

### R1–Orin: sondeo directo
Método: RTT entre extremos, control USB y otro cliente del mismo AP; contadores del AP al principio y al final. Muestreo en el estado actual sin cambiar radio ni mover robots.
Resultado: 60/60 respuestas por tramo; mediana/p95/máximo ms: USB 0.275/0.989/1.35, Orin→R1 2.28/17.4/24.4, R1→Orin 4.62/59.1/77.6, Orin→R4 2.05/7.89/16.6. Todos RTT. AP: R1 −77 dBm vs R4 −57 a −59. Prueba complementaria de 140 pings directos 0 pérdidas, máximo 50.95 ms; observador laptop 45 s sin scan ni odom. Ruta directa faltante confirmada (10.42.0.11 via 192.168.50.1 por WiFi), Orin ip_forward=1 y FORWARD autorizado. Ensayo de carga no evaluable; reponer ruta laptop requiere sudo local. R1 en boot nuevo, hash watchdog correcto, driver declara 7.67 Hz sin bytes desalineados, sin nuevas reactivaciones forzadas observadas en ese boot.
**~16:00:** r3 se reinició de nuevo (boot 2aec28c5) y su LIDAR arrancó solo: semáforo r3 VERDE (2.6 ms). Al mover la Orin cerca de r1 se reconectó el USB y la
laptop perdió la ruta (repuesta por el usuario). r1 con la Orin cerca: 116–119 barridos en 15 s (7.7 Hz) por la red, pero **0 odometrías** aunque en el robot
`/odom` sale a 30 Hz (agente micro-ROS en `rosdev` con CycloneDDS; se reconectó con la placa a las 15:18). Reiniciar el relevo de r1 no lo arregló; el ping a r1
volvió a picos de 0.4–1.2 s con su relevo activo. Su señal sigue en −77 dBm. r1 sigue ROJO.
**~16:10:** r2 reiniciado por el usuario (boot b9390598): `swan-lidar` OK a la primera (3.6 Hz, 1167 válidos); su relevo entrega odom, barrido y TF. Pero el cuerpo
`swan02` en Motive cambió de orientación (rumbo crudo −4.4° → −178.7°; antes apareció NO VÁLIDO en (−2.71, 1.84)): con el q_ref de las 15:25 su inclinación
corregida da 90.7° → hay que recapturar su q_ref. Semáforo: r3 y r4 VERDE; r2 ROJO sólo por OptiTrack; r1 ROJO (sin odometría por la red; relevo detenido
porque sube la latencia de los demás). Con relevos r2–r4 activos: ping medio 11–53 ms con picos de 0.1–0.4 s.

### R2 tras reemplazo de cable, encendido b9390598
Salud OK en primera ronda, servicio con cero reinicios al consultar. Prueba pasiva simultánea 120 s: local PASS, 837 scans 6.97 Hz, hueco máx 0.754 s; laptop FAIL, 827 scans 7.01 Hz, hueco 1.107 s (>1 s). Ambos 360 rayos por mensaje, mínimo 213 válidos, sin mensajes inválidos. Mapas 60/59 y odom ~30 Hz. Cuatro OC ALARM en el arranque observado. Un solo encendido tras la intervención; no prueba causalidad ni fiabilidad entre encendidos. Archivos r2-cable-b939-{local,laptop}.json en estudio_r12_20261119.
**~16:30 — rectas de calibración r2 y r3 (usuario: «tú arranca», aceptando la cercanía) y r1 tras reinicio.** r3 (`r3_recta_cal.jsonl`): avance 0.21 m odom /
0.22 LIDAR, frenado OT 3.6 cm, **desfase −1.84°** (disp. 1.41°, n 194); pasó a 0.406 m entre centros de r4 (estacionado), sin contacto. r2 (`r2_recta_cal.jsonl`,
`--d-parada 0.30` por r1 a 0.92 m enfrente): avance 0.21 m odom (LIDAR 0.30, discrepante), frenado OT 1.0 cm, **desfase −1.04°** (disp. 1.48°, n 216). Su LIDAR
dio «frente 2.43 m» con r1 a 0.92 m en línea: la mediana de ±10° no ve a un robot a ~0.9 m (pocos retornos), coherente con la detección mutua ≤ ~1.1 m.
r1 reiniciado (boot c361610c): LIDAR OK a la primera (4.0 Hz), −73 dBm con la Orin acercada. **Tasas en la laptop** (`ros2 topic hz` en cada relevo):
r1 odom 32.8 / scan 7.9 Hz (hueco máx 0.31 s), r2 31.7 / 7.4 (0.30), r3 34.2 / 7.2 (0.17), r4 33.9 / 7.7 (0.16); ping 2–12 ms medio. **Los 4 robots VERDES.**
Pendientes: desfase de r1 (sin recta) y orden de rayos de r1 (nunca medido) y r2 (17-nov «normal» con evidencia débil, pero usa el mismo driver swan-lidar
que r3/r4, que salieron invertidos): requiere giro a 1.2 rad/s + `orden_rayos.py`.
**~16:45 — r1 recta y orden de rayos de r1/r2 (autorizados por el usuario).** r1 (`r1_recta_cal.jsonl`): avance 0.21 m (odom y LIDAR), frenado OT 1.2 cm,
**desfase −3.3°** (disp. 2.72°, n 221). Giros 1.2 rad/s × 3 s + `orden_rayos.py`: **r2 INVERTIDA, 0 de 15 barridos a favor de «adelante»** (mediana 0.020 frente a
0.042 m) → corrige la conclusión del 17-nov («normal», 4/6, débil); con ella r2 habría corrido con la percepción en espejo. **r1 INVERTIDA débil** (11 de 18;
medianas 0.030 frente a 0.033 m) y «mitad» (sin desrotar) gana a ambas → desfase temporal odometría–barrido en r1 (CycloneDDS en su `rosdev`); coherente con
el mismo driver swan-lidar de r2–r4. Conclusión operativa: los cuatro robots con `--rayos-invertidos`. Tabla en `registros/sesion_20261119/CALIBRACION.md`.

**Corrida `repos_r3`**: modo alfa; plan `[{"robot":3,"meta":[1.5,0]}]`; límite temporal 60 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"1-2": 0.9497963511595526, "1-3": 1.1446800068250516, "1-4": 2.573541691408554, "2-3": 1.2835476350085337, "2-4": 2.537103039717938, "3-4": 1.2575351172329146}`. ALTO confirmado r1/r2/r3/r4: `[True, True, True, True]`. Registro de supervisión `despliegue_v14/registros/sesion_20261119/repos_r3_supervision.jsonl`.
Resultados por robot: `{"r3": {"armado": true, "llego": true, "tiempo_llegada": 16.0, "d_final": 0.1121, "pose_final": [1.3908, 0.0254, -0.1982], "escudo_pct": 0.0, "parado_pct": 18.1, "pausa_pct": 35.0, "inversiones_mando": 0, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `repos_r2`**: modo alfa; plan `[{"robot":2,"meta":[0,-1.5]}]`; límite temporal 60 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"1-2": 0.7356574480782478, "1-3": 1.265070552604083, "1-4": 2.573792994439918, "2-3": 1.9593899757592923, "2-4": 2.5373455931671978, "3-4": 2.023181967496251}`. ALTO confirmado r1/r2/r3/r4: `[True, True, True, True]`. Registro de supervisión `despliegue_v14/registros/sesion_20261119/repos_r2_supervision.jsonl`.
Resultados por robot: `{"r2": {"armado": true, "llego": true, "tiempo_llegada": 26.0, "d_final": 0.1086, "pose_final": [0.0009, -1.3914, -1.248], "escudo_pct": 16.5, "parado_pct": 49.2, "pausa_pct": 48.8, "inversiones_mando": 1, "estado": "LLEGO", "alto_confirmado": true}}`.

**Corrida `repos_r1`**: modo alfa; plan `[{"robot":1,"meta":[-1.5,0]}]`; límite temporal 75 s; fin: terminación normal. Separaciones mínimas observadas (m): `{"1-2": 0.7476117035266368, "1-3": 1.2650165312457382, "1-4": 2.573782843600641, "2-3": 1.9842249739064368, "2-4": 2.9086643364912357, "3-4": 2.0231477044689545}`. ALTO confirmado r1/r2/r3/r4: `[True, True, True, True]`. Registro de supervisión `despliegue_v14/registros/sesion_20261119/repos_r1_supervision.jsonl`.
Resultados por robot: `{"r1": {"armado": false, "llego": false, "tiempo_llegada": null, "d_final": null, "pose_final": null, "escudo_pct": null, "parado_pct": null, "pausa_pct": null, "inversiones_mando": 0, "estado": "ALTO", "alto_confirmado": true}}`.
**~17:00 — Posicionamiento para «Intercambio ×4» (GUI, radio 1.5) con V14-α + v14r** (supervisor nuevo `analisis_arena/corrida_20261119.py` = copia de
`corrida_astra.py` con la calibración del día; original intacto): r4 → (0.02, 1.52) 3 cm (controlador directo: r3–r4 estaban a 0.41 m < 0.46 del supervisor);
r3 → (1.39, 0.03) LLEGO a 0.11 m, 35 % en pausa por datos atrasados (odom/LIDAR 0.6–0.7 s); r2 → (0.00, −1.39) LLEGO a 0.11 m, 49 % en pausa, escudo 16.5 %;
r1 NO armó (60 s «sin odometría; barridos 0/5»: su enlace vuelve a cortarse). Las pausas por datos atrasados del lazo laptop↔WiFi dominan.
**Pedido del usuario (17:00):** usar la localización por arena (no OptiTrack) y correr el modelo A BORDO de cada robot; la laptop sólo da inicio, meta y arranque.
Inventario: Jetson Nano 2 GB / 2 núcleos; ROS Humble de los robots = dustynv L4T r32.7.1 con **Python 3.6.9**, numpy 1.19.5, sin scipy/numba/torch.
El controlador carga numpy, scipy, numba y torch (este último sólo por `v14r.red`, congelado). Los 69 `.py` de despliegue_v14, v14r, v13b y arena_loc
compilan en Python 3.10 (ros:humble oficial). `controlador_v14 --fuente-pose arena` ya existe (astra, 17-nov); con esa fuente C4 (rodeo) queda apagado.
**~17:30 — Dimensiones de la arena por LIDAR (pedido del usuario; su estimación ≈ 3.5 × 3.5 m).** (a) Barridos quietos de r2–r4 proyectados con la pose de
OptiTrack (42 512 puntos, `registros/sesion_20261119/arena_lidar_ot.png`): paredes en x = −1.90 / +1.97 (3.87 m) e y = −1.92 / +2.08 (4.00 m); centro de la
arena ≈ (+0.03, +0.08) en el marco de OptiTrack. Cajas pegadas a las paredes: cara en y ≈ −1.60 (x de −1.4 a 0.2) y cara en y ≈ +1.75 (x de −1.0 a 0.7): ahí el
espacio útil en y es ~3.35 m. (b) `arena_loc.detector.estimar_dimensiones` sobre 9 registros (≈ 640 barridos, marco del robot): mediana 4.00 × 3.85 m
(rango 3.79–4.04 × 3.69–3.90). Se usa `--dimensiones-arena=3.87,4.00` (ancho en x, alto en y). Con radio 1.5 el inicio (0, ±1.5) queda a 0.02–0.10 m de
las cajas: para el Intercambio ×4 conviene radio ≤ 1.25 en el eje y.

### §CABEZAS-01 — Detector conservador en sombra
Prototipo separado del controlador. Radio A1 35 mm, forma circular aislada y persistencia; rayos ambiguos siguen como obstáculo. Desarrollo en cruce23 nominal; evaluación descriptiva separada en cruce23 mov y cajas_mov01, R2/R3. Comparar centros vs cuerpo vecino rastreado a 0.20 m, asociación única; contar también omisiones incluso con posibles oclusiones en alcance 0.30–2 m. OT sólo para puntuar. Ensayo actual pasivo sin movimiento si disponible. Meta de precisión ≥95% con detecciones reales; si falla o hay escaso soporte, no activar.

Extensión: V1 sólo declara movimiento. En las corridas de desarrollo y evaluación retrospectiva obtuvo poca cobertura (4 declaraciones totales). V2 añade confirmación alternativa para cabeza estacionaria: cuerda ≥3.5 cm, ≥3 rayos, error radial máximo 6 mm, curvatura que mejora al ajuste de recta y tres observaciones con arco. Para movimiento exigir ≥1 arco o ≥3 observaciones de ≥3 rayos. Evaluación nueva sin ajuste posterior en repos05, repos08, repos09, repos10 y cajas_repos02. Sin nombres individuales, referencias incompletas por robots estacionados sin seguimiento.
Antes de ejecutar V2: se descarta declarar por forma en reposo (el control sintético es un poste del mismo radio); se conserva únicamente el refuerzo geométrico con movimiento. Una cabeza inmóvil puede permanecer como obstáculo ambiguo.

Resultado §CABEZAS-01: V2, datos físicos del 17-nov: en cruce23_mov R3 dos declaraciones a 0.189 y 0.172 m del cuerpo OT de R2, separadas por 0.283 s (un encuentro, no dos independientes). Ninguna con tolerancia de 0.10 m; cero declaraciones en cruce nominal y cajas_mov01. Cinco corridas distintas de evaluación: 592 barridos, 373 oportunidades geométricas y cero declaraciones (precisión indefinida). Falla la meta de validación; el umbral de movimiento descarta también vecinos reales estacionarios. Control sintético positivo cilindro en traslación / negativo poste del mismo radio inmóvil pasa. Muestra del 19-nov: R1 42 y R3 105 scans locales (sin pares scan/odom en sus capturas iniciales por laptop), R2 105 y R4 131 por laptop, sin declaraciones. R1/R2 tienen apoyo frecuente de pared, R3/R4 escaso; los demás ecos quedan conservadoramente como obstáculos. Resultados, muestra y visualización en theory_sim/cabezas/. Sin modificar control ni mover robots.

### §CABEZAS-QUIETOS — Captura y aprendizaje en sombra
Captura pasiva de ~60 s, cuatro vistas, rangos, calidad y metadatos del scan. Etiquetas débiles por proximidad a cuerpos OT del mismo periodo y calibración de hoy, sin OT ni coordenadas absolutas como variables de clasificación. Agrupar por observador y ventana temporal; dejar observador completo fuera, reportar asociación y omisiones sobre pares físicos, sin tratar scans repetidos como escenas independientes. No mover ni desplegar en control.
Resultado del primer ajuste lineal: 25 aciertos etiquetados y 30 declaraciones de fondo en exclusión por observador, todos los falsos en vista R3. Se conserva. Segunda variante (exploratoria): banco de prototipos de forma y fondo por sensor, sin ángulo ni posición de escena. Ajustar sólo en la primera mitad de cada vista, evaluar en la segunda dejando una ventana de separación. Comparar también con sensor completo excluido; esta comparación reutiliza vistas exploradas y no es confirmatoria.

§CABEZAS-QUIETOS, cierre. Primera captura 439/421/431/460 scans R1–4, segunda 468/435/424/463. Cuatro cuerpos OT válidos y quietos. Primer modelo lineal y comparación por sensor en resultado.json. Banco de firmas de 12 atributos entrenado por observador en primera mitad: validación temporal 63 asociaciones/0 fondo. Prueba excluyendo sensor completo: 0 asociaciones y 8 de fondo. Pesos congelados antes de segunda captura. Repetición independiente en tiempo, misma geometría: 137 asociaciones débiles y 1 fondo, 140 positivos entre candidatos, 330 oportunidades geométricas; R1→R2 29/29 y R1→R3 29/29, R2→R1 27/27, R3→R1 4/26 + un falso, R4→R2 20/28 y R4→R3 28/28. Centro R1→R3 a 10.8 cm, en el límite de asociación. No se atribuyen IDs a partir del LIDAR ni se acredita generalización. Modelo, datos y figura en theory_sim/cabezas/quietos/. Sin movimiento ni despliegue.

<a id="s96"></a>

## §96 — Despliegue A BORDO (controlador V14 dentro de cada robot, pose por arena) — primeras pruebas (Claude, 2026-11-19 ~18:00)

Pedido del usuario: los robots deben ser autónomos; laptop y Orin sólo observan (inicio, meta, arranque, ALTO). Paquete nuevo `theory_sim/despliegue_abordo/`:
imagen `swan/v14a:arm64` (ros:humble-ros-base Python 3.10 + venv /opt/v14 con numpy 2.2.6, scipy 1.15.3, numba 0.61.2, torch 2.5.1 CPU; 490 MB
comprimida; construida con QEMU), `sincronizar.sh` (copia sólo despliegue_v14, v14r, arena_loc, v12* usados y las dos políticas), `abordo.sh`
(contenedor, relevo, TF, controlador, ALTO dentro del robot), `lanzar_abordo.py` (laptop: arranque simultáneo por SSH + OptiTrack sólo para medir y
ALTO de emergencia). Verificado en QEMU: importa, huella v14r = manifiesto, rclpy OK. Los relevos de la laptop de r3/r4 se detuvieron (publican ceros).
**r3 a bordo:** numba precalienta 37 s la 1.ª vez (1 s con caché). Con `--dimensiones-arena=3.87,4.00` la detección inicial acierta pero TODAS las correcciones
fallan por rms 0.10; reproducido fuera de línea con los mismos barridos: con **4.00,3.87** pasan 60/60 → se usa 4.00 × 3.87. Pasivo: pose (1.453, −0.023,
−12°), σ < 1 mm, corrección cada 0.21 s; OptiTrack ≈ (1.36, −0.055) en el marco de la arena. **Primera corrida autónoma a bordo (`abordo1_r3`, V14-α, v14r):**
de (1.45, −0.02) a (0.6, 0) → LLEGO a 0.045 m según su pose de arena en 9.8 s, 21 % parado, sin pausas por datos, cómputo p95 12.4 ms en el Nano; OptiTrack final
(0.49, 0.05): sesgo de la pose de arena ≈ 10 cm en x (escala del rectángulo). **r4 a bordo:** precalentamiento 106 s; detección inicial en y = 1.70 (real ≈ 1.44)
y luego sin pose: a ~0.23 m de la cara de cajas de y ≈ +1.75 (≈ 1.7 m de largo), que el localizador toma por la pared. r2 está igual frente a las cajas de abajo.
**~18:30 — Intercambio diagonal ×4 a bordo: comprobación pasiva en las esquinas** (el usuario colocó los robots a mano: r1 SE (1.14, −1.20), r2 SO (−1.09, −1.32),
r3 NE (1.03, 1.09), r4 NO (−1.23, 1.25) en OptiTrack; r3 llegó antes a su esquina por sí solo, LLEGO 4.4 cm). Localización por arena a bordo (20 s, sólo observar):
**r3 99 % de ticks con pose fiable** (σ ≈ 1 cm); **r2 4 %** y **r4 1 %**: sólo la detección inicial y luego todas las correcciones rechazadas por rms (r2 0.082–0.087,
r4 0.061–0.066; reproducido fuera de línea). La detección inicial de r4 quedó ≈ 0.4 m corrida hacia las cajas (rechazo correcto); la de r2 ≈ 0.12 m. Las caras de cajas
pegadas a las paredes (y las tablas diagonales de las esquinas) rompen el modelo de rectángulo en la mitad izquierda. El cuerpo de Motive de r2 volvió a marcar 11°
de inclinación tras moverlo a mano.

### §CABEZAS-ESQUINAS: observación en segundo plano
Ventana acotada a 30 min, bloques por recepción laptop. Evaluar primero V1; enriquecer V2 con primer bloque quieto suficiente. Validar en bloques posteriores y repetición previa. Separar movimiento (por OT por ventana) y no usar mediana del montaje anterior en disposición móvil. Sólo suscripciones.
Esquinas: el relevo laptop de R4 había terminado, por lo que la serie principal usa lectura local en los cuatro robots. Serie esquinas_20261119_164329, inicio 16:43:29, captura prevista 30 min. Las calibraciones de R2 y R4 dan inclinación no aceptable (~11°/20°): se conserva su XY como referencia de vecino y se excluye su vista de etiquetas. V1 dio un falso en R3 en bloque 000, cero positivos geométricos en vistas R1/R3. V2 separada añade sólo esa firma de fondo y conserva los 137 aciertos anteriores, reduciendo de 1 a 0 las alarmas de fondo en repetición anterior (comparación retrospectiva). En 001, V1 una falsa alarma, V2 cero y ningún positivo etiquetable. En 000, entre barridos con referencia quieta, R1→R2 aportó ecos próximos sólo en 7/320 y los otros cinco pares observados cero (R3 400 barridos); no confundir falta de eco con ausencia del vecino. Estado actualizado en estado.json. Sin cambios al control.

<a id="s97"></a>

## §97 — Localización a bordo por MAPA + ICP (decisión del usuario: OptiTrack sólo ayuda al inicio y cuando el robot se pierde) (Claude, 2026-11-19 ~19:30)

Motivo: con cajas pegadas a las paredes y tablas diagonales en las esquinas, el localizador de rectángulo (`arena_loc.fuente_v14`) rechaza o desliza la pose
en la mitad izquierda aun sembrado con la pose de OptiTrack (fuera de línea: r2 rms 0.085 en todos los barridos y se re-engancha 12 cm corrido; r4 se desliza
23 cm). Nuevo `arena_loc/mapa_icp.py`: mapa fijo de puntos en el marco de OptiTrack (`arena_loc/mapa_arena_20261119.npz`, 2541 puntos de 209 barridos quietos de
r2–r4 con su pose de OptiTrack; interior |x|,|y| < 1.25 vacío y discos de robots estacionados quitados; `despliegue_abordo/mapa_20261119.py`) e ICP 2D punto a punto
con recorte (acepta n ≥ 60, fracción ≥ 0.35, rms ≤ 0.045 m, salto ≤ 0.30 m / 15°). OptiTrack: pose inicial (`--pose-inicial`) y archivo de rescate que la laptop
escribe a ~2 Hz y el robot lee SÓLO tras > 1 s sin corrección (contado en `loc_stats`). `controlador_v14.py`: nueva `--fuente-pose mapa` (+ `--mapa`, `--pose-inicial`,
`--archivo-rescate`, registro `icp`/`loc_stats`; copia previa `controlador_v14.py.antes_mapa_20261119`); fuentes optitrack y arena sin cambios; `pruebas_revision`
32/32, huella v14r = manifiesto. `lanzar_abordo.py` reescrito (pose inicial y rescate desde OptiTrack; vigilancia sólo por posiciones).
**Validación fuera de línea contra OptiTrack** (deja-uno-fuera, con tramos en movimiento): r2 3.0 cm (p95 6.2), r4 3.9 cm (p95 6.2), r3 8.5 cm (p95 14; sin sus datos el
mapa de la pared derecha es pobre; 2.1 cm con el mapa completo); rumbo 0.5–3° de mediana; 99–100 % de barridos corregidos. En las esquinas donde fallaba el
rectángulo: r2 85/85, r3 142/142, r4 151/151 corregidos.
**Pasivo a bordo con los 4 robots** (`pasivo_mapa4`, 30 s, esquinas): r1 205/205, r2 140/140, r3 214/214, r4 231/231 barridos corregidos, 0 rescates; pose a bordo frente
a OptiTrack: r1 8 cm, r2 6.6 cm, r3 3 cm, r4 2.7 cm; los cuatro listos para armar.

<a id="s98"></a>

## §98 — Primer Intercambio diagonal ×4 a bordo; bloqueos retirados y titubeo corregido (Claude, 2026-11-19 ~20:15)

**`diag4_alfa_1`** (V14-α, v14r, mapa+ICP a bordo, los 4 arrancados a la vez): r1, r2 y r4 se detuvieron solos en el primer segundo con `FALLO: 3 ticks seguidos de
más de 0.25 s`; sólo r3 navegó (LLEGO_PROXIMIDAD a 0.45 m: su meta la ocupaba r2 detenido); mín. 0.54 m (r2–r3), sin contactos; ICP 100 % en los 4. Causa: **r1, r2 y r4
están en el modo de energía de 2 núcleos a 0.92 GHz; r3 en 4 núcleos a 1.48 GHz** (nvpmodel): periodo del ciclo r1 0.5 s, r2 0.9 s, r4 0.2 s, r3 0.10 s; carga 4–7.
(Los `python3 - robotN` dentro de `rosdev` son de otra sesión de diagnóstico, ~8 % CPU cada uno.)
**Titubeo de r3 sin obstáculos:** rumbo oscilando ±20° alrededor de la meta (periodo ~3.5 s, 6 inversiones/min): el nominal mandaba ω = 0 con β de 17–21° → el bloqueo de
inversiones de giro de 3 s (T_INV del perfil v14 dentro del nominal + C2 en la salida) impide corregir el sobrepaso del robot real (ω ×1.3–1.9, retardo).
**Pedido del usuario: sin bloqueos.** Cambios (despliegue; v14r congelado intacto, huella = manifiesto): `nucleo_v14.py` — `V14_T_INV_NOMINAL` (T_INV del nominal
configurable) y `d_encuentro` (C2 sólo con una pista a < d m); `controlador_v14.py` — `--sin-bloqueos` (sin FALLO por ticks lentos ni saltos de odometría; datos y pose
tolerados hasta 2 s), `--t-inv-nominal`, `--d-encuentro`; `mapa_icp` — ICP con ≤ 180 puntos y 10 iteraciones; `lanzar_abordo.py` — por omisión `--sin-bloqueos
--t-inv-nominal 0 --d-encuentro 1.0 --no-registrar-barridos` y SIN ALTO automático de la laptop (sólo Ctrl-C; `--con-bloqueos` restaura). Copias `*.antes_bloqueos_20261119`.
Pruebas: `pruebas_revision` 32/32, `pruebas_mejoras` 40/40, humo TCP alfa y mov con el modo nuevo: LLEGO 4.1 / 3.3 cm. **`regreso_r3b`** (r3 a su esquina): LLEGO 4.1 cm
(OptiTrack ≈ 7 cm), **0 inversiones** (antes 2 en un tramo igual), |β| mediana 4.6°, ciclo 0.10 s, ICP 160/160.

### §CRUCES-DIAG4 — Auditoría retrospectiva pasiva de los cruces alfa de hoy
Contrastar pistas en marco arena publicadas por el controlador con los otros tres cuerpos OT. Asociación única por tick a ≤0.20 m, medir cobertura de par dirigido ≤1 m en ticks de navegación con pose y pistas (incluidas listas vacías). Usar tiempo de adquisición OT y verificar desfase con capturas; denominadores son observaciones correlacionadas. No modificar controlador ni pesos.

Cruces alfa 1/2/3: mínimas OT 0.540 m (R2–R3), 0.632 m (R2–R4), 0.629 m (R3–R4). Alfa 1: tres fallos por ticks lentos y R3 llegó por proximidad. Alfa 2/3 llegaron los cuatro. Cobertura de pistas activas en encuentros ≤1 m (asociación a ≤0.20 m de vecino) 59/79, 580/703 y 452/637 observaciones dirigidas; son ticks repetidos. En alfa 3, R3→R1: 44/45 barridos crudos evaluables con eco a radio 0.09+0.015*d; 8/62 ticks con pista asociada en marco arena vs 60/62 usando las mismas pistas relativas y sólo la pose propia OT para proyectarlas. Error mediano de pose R3 0.160 m y 7.66°. R1→R3 61/62 en ambas proyecciones. R2→R4: 0/10 barridos cercanos evaluables y 0/13 ticks con pista asociada, R4→R2: 10/10 y 14/14. Diagnóstico offline, no se suministró OT al detector. En cruces 1/3 se cotejaron sellos de barridos coincidentes; en cruce 2 no se registraron barridos en los JSONL del controlador. Auditoría en cabezas/quietos/{cruces,ecos_cruces,contraste_pose}.py y JSON correspondientes.

<a id="s99"></a>

## §99 — Máximo rendimiento, Intercambio diagonal ×4 a bordo con V14-α y V14-M; radio entre robots 0.10 m (v14s) (Claude, 2026-11-19 ~22:00)

El usuario puso r1, r2, r4 en `nvpmodel -m 0` (4 núcleos a 1.48 GHz, como r3): ciclo de control 0.100 s en los 4 (núcleo 5–7 ms). Caché de numba copiada de r3.
**`diag4_alfa_2`** (V14-α, sin bloqueos, d_encuentro 1.0): los 4 LLEGO (2.2–10 cm por su pose); mín. 0.63 m; ICP 100 %, 0 rescates. OptiTrack final: r1 14 cm, r2 5, r4 7, **r3 0.53 m**:
su pose se deslizó ~20 cm en x mientras bajaba pegado a la pared izquierda (≈ 0.3 m: la pared queda bajo el rango mínimo de 0.30 m) sin que subiera el rms del ICP.
Inversiones 9–14/min, 31 de 35 con la pista más cercana entre 1.0 y 1.3 m (encuentros fuera del radio de 1.0 m). Arreglos: ICP con condicionamiento (fracción de
la restricción en la peor dirección, normales del mapa; 735 barridos buenos: mín 0.31, mediana 0.45 → umbral 0.25), rango mínimo 0.22 m, rescate directo con la pose
de OptiTrack si el robot lleva > 1 s sin corrección y el ICP no la fija; d_encuentro 1.6 m.
**`diag4_alfa_3`** (regreso, con arreglos, barridos registrados): los 4 LLEGO; **OptiTrack final 2–5 cm**; mín. 0.63 m; ICP 993/996, 0 rescates; inversiones 3.5–4.8/min;
giro total 490–562°; recorrido ×1.10–1.62; parado 9–20 %. **`diag4_mov_1`** (V14-M, misma configuración, ida): los 4 LLEGO; mín. 0.51 m; inversiones 5.5–8.5/min; giro
598–849°; recorrido ×1.47–1.53; escudo 1–32 %; OptiTrack final 3, 16, 38 (r3, esquina SO otra vez), 15 cm. Una corrida por brazo: descriptivo.
Observación del usuario: titubean, dan vueltas innecesarias, no saben si ceder o avanzar. **Pedido: radio de protección de cada robot 0.1 m** → paquete `v14s` (copia de
v14r; manifiesto `despliegue_v14/manifiesto_v14s.json`): `R_ROBOT = 0.10` sólo frente a OTROS robots (escudo: RZ de pistas y tentativas = 2·R_ROBOT − R_B; nominal: radio
ORCA 2·R_ROBOT + M y discos de pistas no móviles); paredes/estructura siguen con R_B = 0.2301. Separación mínima del escudo entre centros 0.485 → 0.225 m; radio ORCA
(α = 0.5) 0.553 → 0.292 m. **Aviso:** r3 y r4 estuvieron estacionados a 0.41 m sin tocarse, pero el tamaño físico no está medido: con 0.225 m puede haber contacto.
Mismas políticas (sin reentrenar). Humo TCP v14s mov OK en laptop y DENTRO de cada robot (4.2–4.4 cm); pruebas_revision 32/32.
**`diag4_mov_v14s_2`** (V14-M + v14s, regreso; la 1.ª tentativa `diag4_mov_v14s_1` no arrancó: `abordo.sh` fijaba V14_PAQUETE=v14r, corregido): los 4 LLEGO en 21–28 s
(antes 28–35 s con v14r), recorrido ×1.15–1.41 (antes ×1.47–1.53), giro total 375–668° (antes 598–849°), parado 4–11 % (antes 5–23 %), escudo 0–15 % (antes 1–32 %),
inversiones 6.3–13.1/min (sin cambio claro); OptiTrack final 4–13 cm. **Mínima entre centros 0.45 m (r1–r2)**, la menor del día; contacto físico sin confirmar por el
usuario. Una corrida: descriptivo.

<a id="s100"></a>

## §100 — Por qué se perdían y por qué daban vueltas; correcciones (Claude, 2026-11-19 ~23:00)

**`diag4_alfa_v14s_1`** (V14-α + v14s, ida): los 4 LLEGO; r1 22 s ×1.05, r2 25 s ×1.16, r4 26 s ×1.31 (2.8–4.8 inv/min, 3–5 cm reales); r3 53 s ×1.85, giro 1149°, 3 rodeos,
0.18 m real; mín. 0.44 m (r1–r2). **Error de la pose a bordo frente a OptiTrack** (`despliegue_abordo/error_localizacion.py`, alineando relojes): r1/r2/r4 mediana 2–5 cm con
picos; r3 7–14 cm en todas las corridas. Los picos (0.2–0.43 m) caen junto a la pared de abajo con el robot creyéndose ~0.33 m más arriba. **Causa: la arena cambió
después del mapa de las 17:30** — se quitaron las cajas de abajo (cara en y = −1.60; hoy los barridos ven la pared en y = −1.92) y se pusieron tablas diagonales nuevas en
las 4 esquinas (`mapa_vs_barridos_actuales.png`); el ICP encajaba la pared real con la cara vieja. **Mapa nuevo** `arena_loc/mapa_arena_20261119b.npz`
(`despliegue_abordo/mapa_20261119b.py`: 155 barridos quietos de r1, r2, r4 antes de armar, pose inicial de OptiTrack, otros robots tapados). Reproducción completa de las 4
corridas con sus barridos (`reproducir_loc.py`): r1 p95 38 → 11 cm (máx 43 → 18), r2/r4 p95 5–7 cm, r3 p95 19–28 → 8–19 cm. r3: con la pose exacta su barrido se ajusta
7 cm a la izquierda (otros ≤ 2 cm); desplazar el láser ±7 cm no mejora → no es un descentrado simple (pendiente).
**Giros** (giro total por fase, 4 corridas): encuentros (pista < 1.6 m) 62 %, libre 19 %, llegada (< 0.4 m) 12 %, alinear al inicio 8 %. La pista más cercana es un robot
real en el 71 % de los ticks (estructura 1.5 %). Rodeo C4 activado en las corridas peores (r3: 3 rodeos, 1149°): confunde ceder con atasco. Junto a la meta el robot buscaba
5 cm (ARRIVE_STOP) aunque la llegada cuenta a 0.15 m (ARRIVE): con 3–5 cm de error de pose gira en el sitio (hasta 247°). Los 4 robots llevaban σ = 0.5 (caso simétrico,
el más ambiguo para ceder).
**Correcciones (despliegue):** mapa b; `--no-rodeo` por omisión en el lanzador; `--parar-en-llegada` (nucleo: mando cero al entrar a ARRIVE = 0.15 m, mismo criterio de
LLEGO); `FuenteMapa(desfase_laser=…)` disponible (sin usar). pruebas_revision 32/32, pruebas_mejoras 40/40, humo alfa/mov v14s LLEGO a 0.11 m.
**`diag4_alfa_v14s_2`** (V14-α + v14s, regreso, CON las correcciones de §100): los 4 LLEGO (paran al entrar a 0.15 m; OptiTrack final 5–11 cm). **Localización a bordo:
p95 frente a OptiTrack 4.8–9.0 cm en los 4 robots (r3 incluido; antes 16–34 cm), 0 pérdidas.** Pero r1 y r2 tardaron 39–42 s con giro 807–848° y recorrido ×1.45–1.53;
**mínima entre centros 0.26 m (r1–r2)** y 0.35 m (r2–r4): con R_ROBOT = 0.10 el escudo admite 0.225 m; probable contacto físico (sin confirmar). σ = 0.5 en los 4.

<a id="s101"></a>

## §101 — Glorieta emergente con σ iguales; corrida con prioridades distintas y radio 0.18 m (Claude, 2026-11-19 ~23:30)

El usuario no vio toques; vio «un robot que se va a la posición de otro antes de la suya». En `diag4_alfa_v14s_2` (σ = 0.5 en los 4) r1, r3 y r4 se desviaron 0.88–1.32 m
de la recta pasando por la esquina vecina: glorieta emergente (todos esquivan hacia el mismo lado y rodean el centro). `v14s` ahora lee `V14S_R_ROBOT` (defecto 0.10;
`controlador_v14 --r-robot`, `lanzar_abordo --r-robot`; R_ROBOT sólo se usa fuera del código numba; manifiesto v14s regenerado).
**`diag4_alfa_sigma_1`** (V14-α, v14s, R_ROBOT 0.18 → escudo 0.385 m entre centros, mapa b, sin rodeo, parar en llegada; **σ r1 1.0, r2 0.67, r3 0.33, r4 0**; ida):
los 4 LLEGO; **tiempos 25, 26, 28, 33 s y recorrido ×1.05, ×1.03, ×1.30, ×1.59 ordenados por σ** (desvío lateral 0.34, 0.17, 1.07, 1.07 m); **α mediana 0.01 (σ = 1),
0.17, 0.09, 0.36 (σ = 0)**: el de más prioridad toma poca responsabilidad y cruza casi recto. Mín. 0.45 m (r1–r2). Localización p95 5.6–9.5 cm. Giro total aún 450–613°;
inversiones 3.7–7.3/min. Una corrida: descriptivo, pero es la primera vez en físico que el orden de llegada sigue a σ.

<a id="s102"></a>

## §102 — Barrido de configuraciones a bordo (Intercambio diagonal ×4): modelo × radio entre robots × prioridades (Claude, 2026-11-20 ~00:00)

Pedido del usuario: probar configuraciones con α y M hasta encontrar la mejor. `despliegue_abordo/barrido_config.py` (alterna ida/regreso, comprueba esquinas con
OptiTrack, se detiene si un robot no llega; métricas en `comparacion/barrido.csv`, log `barrido_1.log`). Todas: v14s, mapa b, sin bloqueos, sin rodeo, parar en llegada,
T_INV nominal 0, d_encuentro 1.6; σ «dist» = r1 1.0, r2 0.67, r3 0.33, r4 0. **8/8 corridas, 32/32 llegadas.** Medias de los 4 robots:
M 0.18 dist 25.1 s (máx 26), ×1.36, 538°, 8.3 inv/min, sep 0.49 | M 0.14 dist 26.4 (30), ×1.41, 572°, 6.8, 0.47 | α 0.14 dist 29.7 (35), ×1.27, 568°, 5.0, **0.35** |
α 0.18 igual 32.9 (37), ×1.22, 578°, 6.0, 0.44 | M 0.18 igual 34.0 (36), ×1.54, 754°, 5.7, 0.39 | α 0.10 dist 32.5 (34), ×1.32, 596°, 6.0, **0.27** | M 0.10 dist 28.9 (36),
×1.50, 662°, 9.4, 0.40 | α 0.18 dist 30.6 (34), ×1.27, 667°, 2.5, 0.50 (y `diag4_alfa_sigma_1`: 28.0 (33), ×1.24, 551°, 5.5, 0.45). Error final real 0.09–0.13 m, localización
p95 0.08–0.12 m en todas. Lectura (una corrida por celda, sentidos mezclados: descriptivo): σ distintas mejor que iguales en ambos modelos; radio 0.18 mejor que 0.10/0.14
(no se gana tiempo y baja la separación); finalistas M 0.18 dist (más rápido, menos giro, más inversiones) y α 0.18 dist (rutas más cortas, menos inversiones).
Siguiente: repeticiones de las dos finalistas en ambos sentidos.

<a id="s103"></a>

## §103 — r2 inmóvil (cuerpo de Motive volteado); arranque con búsqueda de rumbo; confirmación de finalistas (Claude, 2026-11-20 ~00:40)

`conf_mov_018_dist_31713`: r2 no armó (637/637 barridos rechazados, frac 0.14–0.16): su cuerpo de Motive se volteó otra vez (inclinación 88°) y la pose inicial traía un
rumbo falso; r3 se dio por llegado por C3 a 0.54 m (meta ocupada por r2). **`mapa_icp`: si la pose inicial o de rescate no cuadra, el robot prueba 12 rumbos cada 30° desde
esa POSICIÓN y toma el mejor ajuste** (stat `rumbo_buscado`); con los barridos fallidos de r2: rumbo hallado en el 1.er barrido, 40/40 corregidos. r2 y r3 repuestos a sus
metas (`reponer_r2r3`, r2 con rumbo buscado). `barrido_config.py` ya registra «no llegó» en vez de caerse. Barridos `barrido_2.log`, `barrido_3.log`.
**Agregado de `comparacion/barrido.csv` (sólo corridas con los 4 robots llegados):** M 0.18 dist (4 corridas, 2 ida + 2 regreso) 27.7 s (25.1 en 3 de 4), ×1.35, 576°,
7.6 inv/min, sep peor 0.36 m, error final 0.13 m | α 0.18 dist (3 en el CSV + `diag4_alfa_sigma_1`) 31.8 s, ×1.30, 659°, **4.9 inv/min**, sep 0.39 m, error 0.09 m.
**α mediana por σ en α 0.18 dist: σ 1 → 0.05, 0.67 → 0.16, 0.33 → 0.27, 0 → 0.37 (monótona en todas las corridas).** La corrida lenta de M (`conf_mov_018_dist_32100`,
r1 64 s ×1.76): r2 se dio por llegado por C3 a 0.59 m de su meta (pista a < 0.5 m de la meta: probablemente la tabla diagonal de la esquina, a ~0.6 m) y estorbó.
Cambio: `lanzar_abordo --meta-ocupada 0.35` por omisión (v14r: 0.5).
**Validación de C3 0.35 (`barrido_4.log`, `c3_*`):** M reg 22.1 s ×1.28 476° sep 0.51 | α ida 35.1 s ×1.20 594° 4.1 inv/min sep 0.41 | M reg 34.8 s ×1.56 830° 10 inv/min |
α ida: **r1 (σ = 1) NO llegó en 90 s**: se metió de frente contra la cara de cajas de arriba en (0.45, 1.46) con la meta atrás (β ≈ 140°); escudo cortando el avance 646
ticks y el nominal sólo pedía ω pequeñas: interbloqueo (lo resolvía el rodeo C4, apagado). **C5 giro de desbloqueo** (`nucleo_v14 desbloqueo`, `--desbloqueo`, lanzador por
omisión 2 s): quieto, con el escudo cortando el avance ≥ 2 s y |β| > 60° → (0, ±0.8 rad/s) hacia la meta hasta |β| < 30°; girar en el sitio no acerca el disco del robot a nada.
pruebas_revision 32/32, pruebas_mejoras 40/40, humo α/M LLEGO. Prueba en vivo: `reponer_r1_c5` desde esa misma pose atascada → LLEGO a su esquina (0.108 m).
**Tanda final (`barrido_5.log`, `fin_mov_018_dist_32800`):** r2, r3, r4 LLEGO; **r1 perdió el WiFi a mitad de la corrida** (deja de estar asociado al hotspot; quedó quieto en
(−0.52, 0.13)) y el lanzador cortó por plazo. Defecto de diseño: `abordo.sh control` corría el controlador atado a la sesión SSH, así que al caer el enlace se cortaba el
controlador y el relevo paraba al robot. Arreglo: el controlador arranca con `docker exec -d` (desacoplado) y la sesión sólo sigue su salida mientras vive; probado en r4
(sólo observar, pose inicial con rumbo falso: `rumbo_buscado` 1, 45/45 corregidos). Pendiente: r1 sin red (revisión física del usuario) y repetir la tanda final.

<a id="s104"></a>

## §104 — r1 sin batería (obstáculo fijo); contacto r2–r1; objetos DESCONOCIDOS fuera del mapa (Claude, 2026-11-20 ~01:30)

r1 se quedó sin batería en (−0.52, 0.13) y el usuario lo dejó como obstáculo físico; las corridas siguen con r2–r4 (`barrido_config --robots 2 3 4`, mide la distancia
mínima a r1). `fin3_mov_018_dist_33693` (M, ida): 3/3 LLEGO, 27.6 s, a 0.46 m de r1. `fin3_alfa_018_dist_33752` (α, regreso): **contacto leve r2–r1 (reportado por el
usuario): 0.29 m entre centros**; r2 no llegó (duración cumplida, junto a r1; altura de su cuerpo de Motive 0.137 → 0.149 m). r2 nunca tuvo una pista para r1 (la más
cercana a 0.86 m): r1 inmóvil sólo deja ver la cabeza de su LIDAR (R_H 3.6 cm) y quedó como «estructura»; el escudo mantiene R_B + C0 = 0.255 m al PUNTO, y el cuerpo de r1
(bajo el plano del barrido) toca. Barrido detenido tras esa corrida; r3 y r4 terminaron solos (controlador desacoplado). **Arreglo `nucleo_v14._desconocidos`
(`controlador --desconocidos`, lanzador por omisión):** retornos de estructura a > 0.20 m del mapa de la arena, a < 2.5 m y a > 0.35 m de cualquier pista, agrupados en
celdas de 0.30 m (≥ 2 rayos) → pistas QUIETAS con cuerpo de robot (escudo 2·R_ROBOT + C0; nominal: disco estático; también entran en la observación como pistas no
móviles). Prueba con la geometría del contacto: escudo con 0.15 m/s hacia r1 → v = 0.00 (sin el arreglo 0.04); pared del mapa no genera desconocidos. pruebas_revision
32/32, humo α/M LLEGO. En vivo `salir_r2`: r2 sale desde el contacto (0.29 m) hacia su esquina, LLEGO 0.109 m, desconocido detectado 107/293 ticks.
**Tanda `fin3b` (r2–r4, r1 obstáculo; `barrido_7.log`):** M ida 3/3 LLEGO 37.4 s ×1.52 (a 0.42 m de r1) | α regreso 3/3 34.3 s ×1.37 4.8 inv/min (0.43 m de r1) | M ida: **r4 no
llegó**: 44 s bloqueado junto a r1 (pista quieta a 0.40 m, adelante-izquierda, meta a ~50°: el escudo corta todo avance, el nominal no rodea, C5 no aplica con |β| < 60°) y
luego quedó junto a la pared izquierda (localización 4 cm mediana: no fue pérdida). Cambios: **C4 rodeo reactivado sólo sin robots en movimiento a < 1.5 m**
(`--rodeo-estatico`; lanzador por omisión) y **maniobra de escape** en C5: bloqueado ≥ 2 s con la meta a ≤ 60° y un obstáculo a < 0.7 m adelante → girar en el sitio
alejándose de él hasta dejarlo a ≥ 100° y avanzar hasta 2 s con el escudo (`n_mejoras['escape']`). pruebas_revision 32/32, humo α/M LLEGO. En vivo r4 en un hueco real
(pared, tabla diagonal SO y r3 estacionado a 0.37 m; paso libre ~0.5 m < márgenes ~0.64 m): rodeo «sin_opcion», escape gira pero no hay salida → se apartó a r3
(`aparta_r3`), r4 llegó a su esquina (`reponer_r4c`, 0.101 m) y r3 volvió (`regresa_r3`).
**Tanda final `fin3c` (r2–r4 con todas las correcciones, r1 obstáculo; `barrido_8.log`): 12/12 llegadas.** α regreso 37.5 s (42) ×1.38 830° 5.7 inv/min, a 0.45 m de r1 |
M ida 26.8 s (34) ×1.42 585° 8.0, 0.40 m | α regreso 54.9 s (59) ×1.60 1126° 6.0, **0.35 m de r1** | M ida 29.0 s (42) ×1.43 712° 8.7, 0.39 m. Error final real 0.06–0.13 m;
localización p95 0.10–0.19 m. Con un obstáculo fijo en el centro, α tarda más y gira más que M (una o dos corridas por celda; los sentidos no son simétricos: el regreso
de α pasa junto a r1).

<a id="s105"></a>

## §105 — Cierre de la sesión de arena del 2026-11-19/20 (Claude, ~02:30)

Logros del día (todo descriptivo; nada confirmatorio): (1) **robots autónomos a bordo** — relevo + controlador V14 dentro de cada Jetson (imagen `swan/v14a:arm64`), la
laptop sólo da inicio/meta/arranque y mide; controlador desacoplado de la sesión SSH (sigue si cae el WiFi). (2) **Localización a bordo por mapa + ICP** con OptiTrack sólo
para la pose inicial y el rescate, búsqueda de rumbo propia (Motive volteó cuerpos dos veces) y detección de pérdida por condicionamiento; con el mapa de la arena
actual, p95 5–19 cm. (3) Bloqueos retirados (pedido del usuario) y causas de titubeo y vueltas identificadas y corregidas (T_INV en encuentros, rodeo sólo frente a cosas
quietas, parar al llegar, C3 0.35, giro de desbloqueo y escape). (4) **Mejor configuración: radio entre robots 0.18 m (v14s) y prioridades σ distintas**; M es el más
rápido (~25–29 s), α el que menos titubea y cuyo α baja monótonamente con σ (0.37 → 0.05). (5) Objetos fuera del mapa tratados como robots quietos tras el contacto
r2–r1. Total de la noche: ~30 corridas a bordo con 4 y 3 robots; registros, barridos y métricas en `despliegue_v14/registros/sesion_20261119/` y `comparacion/barrido.csv`.
Pendiente para el día siguiente (decisión del usuario: analizar, elegir y probar; martes 24 comparación física con los métodos sin RL): figuras y comparación; tamaño físico
de los robots (para fijar R_ROBOT con datos); el desfase de ~7 cm de r3; recapturar el cuerpo de Motive de r2; r1 sin batería; repetir las finalistas con más corridas
por celda; portar los comparadores (`comparadores/`) al despliegue a bordo con la misma localización por mapa.


<a id="s106"></a>

## §106 — ¿Qué falta por mejorar en físico? Análisis de las 21 corridas de la configuración final (v14s, r 0.18, σ distintas) (Claude, 2026-11-20; descriptivo)

72 recorridos robot-corrida (`despliegue_v14/registros/sesion_20261119/*_018_dist_*`). (1) **Inversiones del ω mandado** (|ω| ≥ 0.2, signo contrario a < 3 s): α 1.1/min, M 2.1/min (lejos de las 12/min del 13-nov). En M, el **59 % las crea la política** (la corrección de ω cambia de signo con el nominal estable; 18 % de ellas al sobrepasar el rumbo en espacio libre); en α vienen del nominal (43 %) y del escudo (38 %). (2) **Vueltas:** recorrido/recta mediana 1.67 (α) y 1.50 (M), giro total mediano 634° y 568° (el mínimo para una diagonal es ~90–180°); el **~70 % del giro ocurre con otro robot a < 1.6 m** (esquivas del cruce ×4 por el centro): es decisión (nominal + política), no localización. (3) **Física:** ganancia real del giro (ω real/ω mandado, retardo 0.2 s, giros sostenidos): r1 0.70–1.13, r2 0.68–1.10, r3 0.74–1.17, **r4 0.05–0.97 (mediana ~0.5): el robot 4 gira a la mitad de lo que se le manda** (en PF-1 del 17-nov se pasaba: batería o rueda); radio de giro mayor → rodeos más amplios. (4) Localización ya no es la causa principal (p95 5–19 cm con el mapa vigente; §100–105). Lectura: lo que queda de titubeo en M es de la política; las vueltas son sobre todo del comportamiento en encuentros, entrenado con discos de 0.23 m y márgenes v13b, distinto de lo desplegado (r 0.18, márgenes a la mitad, planta real).


<a id="s107"></a>

## §107 — Documento de requisitos de V15 (Claude, 2026-11-20; para aprobación, sin código ni entrenamiento)

Pedido del usuario: «diseña un documento explicando lo que sería necesario que una política v15 cumpla, donde la prioridad también se note y tenga un efecto». `v15/doc/requisitos_v15.{tex,pdf}` (4 páginas). Diagnóstico de por qué la prioridad no se aprendió (objetivo de suma cero, §65; egoísmo sin coordinación con κ < 1, §69–70; pocos conflictos; canal α con poca palanca; sin comunicación). Propuesta: eliminar la regla a mano α(σ); recompensa de equipo sobre el RETRASO respecto del trayecto solo con pesos convexos 10:1 más un término cooperativo de «derecho de paso» por conflicto (usa las σ sólo en el entrenamiento, CTDE); V15-α con factor de ceder (escala de la rapidez del nominal) y V15-M con ω en incrementos limitados y penalización de inversiones; escenarios densos en conflictos (formaciones de la GUI, 2–4 robots, cajas, robots detenidos), currículo; aleatorización con los rangos medidos en la arena; criterios: prioridad ≥ 80 % de conflictos con |Δσ| ≥ 0.5 resueltos a favor del de mayor σ, ablación pierde ≥ 50 % del efecto, titubeo ≤ 2/min, recorrido ≤ 1.25×, giro ≤ 350°, contactos ≤ 0.5 %. Calendario: después de la comparación física del martes 24 (decisión del usuario pendiente, junto con otras tres).

**Decisión del usuario (2026-11-20):** «sí y no. entrena dos variantes una con las prioridades a mano y otra como está en el documento. (no entrenes todavía, sólo mantenlo en el registro)». V15 tendrá dos variantes con el mismo MDP, escenarios, aleatorización y criterios: **V15-mano** (conserva α(σ) = 0.5 + 0.5(0.5 − σ), sin término de derecho de paso) y **V15-aprendida** (sin regla a mano, pesos 10:1 y derecho de paso). RF1 se evalúa en ambas; su contraste mide lo que aporta el aprendizaje a la prioridad. **No entrenar hasta que el usuario lo indique.** Abiertas: entrenar los dos modelos (α y M) o uno, y fecha (antes o después del martes 24). Documento actualizado (`v15/doc/requisitos_v15.pdf`, sección «Decisión del usuario»).


<a id="s108"></a>

## §108 — V15: auditoría del documento de requisitos por un CONSEJO de 4 agentes y paquete `v15/` (Claude, 2026-11-20 tarde; sin entrenar)

Pedido del usuario: «V15, modelo final. revisa el documento de v15 que hay, audítalo con un consejo de agentes. y de ahí quédate listo para entrenar. aún no empieces a entrenar».
**Consejo** (4 agentes Opus, sólo lectura, cada uno con un ámbito; contexto común y auto-revisión previa de Claude A–L en el scratchpad): REC recompensa/aprendizaje, S2R sim2real/despliegue, MET métricas/protocolo, IMP implementación/cómputo. **Los cuatro: APROBADO-CONDICIONADO-A-SUS-ARREGLOS** (arreglos locales). Hallazgos principales y su resolución:
- **REC-1 (bloqueante): el diagnóstico «suma cero» de §1 era falso.** Recalculado con los episodios pareados de §65: la regla a mano SUBE el tiempo medio sin ponderar +0.94 s/agente [0.33, 1.57] (suma NEGATIVA); con 10:1, J_σ con/sin regla 1.005 [0.981, 1.032]: los pesos 10:1 solos no vuelven rentable ese orden. Causas reales del nulo: mecanismo (α) que reparte el tiempo con pérdida; ganancia por conflicto ≈ 0.6 frente a σ de retorno por episodio ≈ 15 (SNR ≈ 0.04); casi sin exploración en B (std 0.17, KL 3e-4→1e-5); horizonte GAE corto; potencia de evaluación baja. V14-M (palanca completa) también salió nulo ⇒ el problema es el incentivo, no sólo el canal. → §1 del documento reescrito.
- **REC-2 (bloqueante): prueba de oráculo de la recompensa antes del prerregistro** (P0 nominal, P1 ceder sólo en conflicto, P2 lento global; exige P1 > P0 con IC y P1 > P2). → `v15/oraculo.py`.
- **REC-3/MET D1–D2: «quién pasa primero» indefinido y término ±½ farmeable.** → una sola definición (`v15/conflictos.py`), sobre poses verdaderas u OptiTrack: ventana por par UNA vez por episodio, abierta con distancia < 1.5 m y máximo acercamiento de las trayectorias de INTENCIÓN (recta a la meta a 0.185 m/s; frenar no la manipula) con d_cpa ≤ 0.8 m; «prevalece» = mayor avance hacia la meta dentro de la ventana (empate < 0.1 m cuenta como NO correcto). Derecho de paso Ψ = −λ_c|Δσ|·clip((A_baja − A_alta)/0.3, 0, 1), pagado denso como ΔΨ a los dos: suma por conflicto ≤ 0 (sin farmeo), λ_c = 3.
- **REC-4: con 10:1 global, ir lento todo el episodio le sale barato al de σ baja.** → pesos 10:1 sólo en los ticks con ventana disputada (σ distintas), 1 fuera.
- **REC-5:** la fórmula escrita cambiaba la escala frente a seguridad → se conserva la tarea potencial de V14 (T_solo es constante: IMP-11, E de la auto-revisión confirmado).
- **REC-6/7:** el crítico no veía el conflicto → priv +5 (ventana); exploración en B: log_std_B inicial −1.0, entropía 0.01 el primer 30 %, λ_GAE 0.97, P(σ = 0.5) = 0.1, 20 % de episodios con σ iguales.
- **REC-8 / F: factor de ceder mal centrado** (s = 0.65 con a = 0). → s = clip(1 + 0.7·a_s, 0.3, 1/h(α)), |Δs| ≤ 0.1/tick, multiplica la rapidez de crucero junto con h(α); a ≡ 0 ⇒ nominal EXACTO (verificado bit a bit).
- **REC-9 / G: los incrementos de ω de 0.3 rad/s por tick eran la pendiente ya existente.** → en M la CORRECCIÓN sigue al objetivo con pendiente 0.02 m/s y 0.06 rad/s por tick (a ≡ 0 ⇒ c ≡ 0); la penalización de inversión pasa al ω de DECISIÓN.
- **REC-10/IMP-4 / I: V15-mano.** → etapa A COMÚN (con σ = 0.5 las dos variantes son idénticas; ahorra un tercio); B-mano = regla α(σ) + rama residual del mismo tamaño SIN σ ni compuerta, mismos pesos y ventanas, sin derecho de paso; B-aprendida = sin regla, rama con σ y compuerta (2σ_ef − 1), derecho de paso. Misma semilla de B en las dos (pareadas).
- **REC-11 / J:** σ_ef decae sólo tras 6 s de bloqueo (gracia), en las dos variantes.
- **S2R-1 / A (bloqueante): contacto 2·R_B = 0.46 m incompatible con R_ROBOT 0.18** (y la cercanía empujaba a > 0.56 m: origen de rodeos). → contacto robot-robot con la HUELLA real orientada (casco convexo del CAD + 1 cm; frente–frente 0.13 m, lado–lado 0.24, trasera–trasera 0.47) en numba (`v15/huella.py`); cercanía robot-robot con umbral 0.04 m; paredes siguen con R_B.
- **S2R-2:** el giro en el sitio (C5) podía barrer con la trasera (0.234 m) fuera del disco 0.18 → el giro de C5/escape se anula si la huella girada entra en el disco R_ROBOT + C0 de una pista.
- **S2R-3 / B (bloqueante): la pila desplegada no era la entrenada** (y la paridad 0.0 de V14 se midió con C1–C5 apagadas). → `v15/capas.py` (un solo código para simulación y robot): llegada por pose CREÍDA + C3, C2 (3 s, pista < 1.6 m), C1 v_min 0.05, C5 desbloqueo/escape 2 s, desconocidos, parar en llegada; T_INV del nominal 0 (como a bordo); C4 se QUITA del despliegue de V15; v_max fija 0.20; localización 85 % mapa / 15 % medido; bono de llegada sólo si la distancia verdadera ≤ 0.25 m.
- **S2R-5: tabla de aleatorización.** → ganancia de giro por robot 85 % U[0.8, 1.25] + 15 % U[0.45, 0.8] (r4 midió 0.47; < 0.7 marcado fuera de contrato), zona muerta del cuerpo v U[0.02, 0.05] m/s y giro en el sitio U[0.10, 0.20] rad/s, retardo U[0.08, 0.30], localización mapa σ U[0.015, 0.06] + sesgo ≤ 0.07 m + saltos 0.1–0.3 m cada ~60 s. La inercia de giro ya estaba cubierta (19/27/38°). Se QUITAN del documento el orden de rayos aleatorio (es configuración fija) y la fluctuación ±30 % del ciclo (medido 0.099–0.104 s).
- **S2R-6/IMP-12: escenas.** → familia `gui` (formaciones de `terminal_GUI/js/experimento.js`, 2–4 robots, arena de 3.94 m, rotación/escala/ruido, 0–3 cajas, robot muerto con p = 0.3) en el 50 % de los episodios. Las escenas de V14 ya daban 72 % de conflictos reales (IMP), así que no hace falta rechazo por cuota (se mide en el humo).
- **S2R-7/IMP-7:** observación 127 = las 113 de V14 (σ sigue en 112, así el brazo V14 corre en el entorno V15 con obs[:113]) + por pista t*, d* de máximo acercamiento e historia de rapidez POR ID (H confirmado) + estado de la acción. RN1 se reescribe como p95 < 20 ms y p99.9 < 60 ms (máximo medido a bordo hoy 33–48 ms).
- **MET-1 (bloqueante): métricas distintas en simulación y arena** (inversiones sin ventana en el CSV de la arena; la señal `cmd` ya trae C2; giro integrando saltos del ICP). → definiciones únicas: titubeo sobre ω de DECISIÓN (antes de C2 y del escudo; campo nuevo `u_pre_c2`) y sobre ω enviado; recorrido/recta; giro EXCEDENTE; contacto con la huella. Calibración ANTES de congelar (`v15/calibrar.py`, MET-8).
- **MET-2/3/4: σ confundida con el robot en la arena; ≥ 3 s sin potencia; P_ok con σ = (1, .67, .33, 0) da ≤ 3 conflictos por corrida.** → σ en cuadrado latino rotando entre robots; diseño σ = {1, 1, 0, 0} (4 conflictos |Δσ| = 1 + 2 de desempate por corrida); en físico criterio P̂_ok ≥ 0.75 con límite inferior > 0.5 y lo demás descriptivo.
- **MET-5/6:** dos ablaciones; eficiencia relativa (α frente a B1h, M frente a V14-M); J_σ primario con los pesos de V14.
- **MET-7/IMP-13:** bancos NUEVOS 140–149 M (140 desarrollo/humo/calibración/oráculo, 141 entrenamiento, 142 validación, 143–144 confirmatorio, 145 reserva, 146 figuras).
- **MET-10:** selección con filtros duros frente a B1h (contactos, éxito real, titubeo) y orden por P_ok (aprendida) o J_σ (mano); si ninguna semilla pasa, FALLA.
- **IMP-1/2/3 (bloqueantes):** rutas copiadas a v14r, R_ROBOT fuera del perfil, variante cargable con el perfil equivocado. → `rl/results/v15`, perfil `v15` con V15_R_ROBOT, la variante es campo de configuración y viaja en el .npz.
- **IMP cómputo:** V14 rindió 5 600 pasos-agente/s (A) con 16 trabajadores; techo de CPU. α con A común: A 3×10 M + B 2 variantes × 3 × 10 M ≈ 6–8 h (A de α ya estaba en meseta al 10 %); M otro tanto. Un currículo de 3 etapas añadiría 50–100 % → se QUITA (mezcla de N 40/35/25 en GUI; V14 aprendió sin currículo).

**Paquete `v15/` construido** (copia de v14s con lo anterior; v14s/v14r/v13b intactos): `huella.py`, `capas.py`, `conflictos.py`, `oraculo.py`, `calibrar.py` nuevos; `params`, `planta` (numba: ganancia de giro, zona muerta), `nominal` (regla por variante, s, B_RODEO 0.535), `entorno`, `red`, `exportar`, `mappo`, `mundo`, `evaluar`, `orquestador`, `protocolo`, `humo` modificados. Primeras comprobaciones: con acción cero V15-α y V15-M reproducen el nominal exacto; paridad torch–NumPy 3e-8 en las dos variantes; los 6 brazos (B1, B1h, V15, abl, V14a, V14m) corren en paralelo. Descriptivo de 32 episodios con σ {1, 1, 0, 0}: P_ok B1 0.42, B1h 0.36, V14-α 0.39, V14-M 0.63; titubeo de DECISIÓN del nominal ≈ 12/min (C2 lo enmascara en lo enviado). Sigue: humo, pruebas, oráculo, calibración, documento v2 y prerregistro (§109).


<a id="s109"></a>

## §109 — V15: oráculo, calibración y PRERREGISTRO; entrenamiento LANZADO (Claude, 2026-11-23 ~02:10)

**Decisión del usuario (2026-11-23 02:06):** «ok. dale, lanza v15. todo el proceso, para que para el martes podamos tener v15 entrenado y probar en la arena.» Se toma como aprobación de las propuestas pendientes del documento v2: λ_c = 45, los dos modelos (α primero, luego M), lanzar ya.

**Humo (140 9xx xxx):** extremo a extremo sin errores; A 4 533 pasos-agente/s, B 3 955 (aprendida) / 3 876 (mano); 0 contactos; Ψ ya actúa en B-aprendida. **Pruebas** `v15/tests/test_v15.py`: 13/13 (a = 0 ⇒ nominal bit-exacto en α y M y ambas variantes; etapa A idéntica entre variantes; compuerta σ = 0.5 ⇒ μ = μ0; paridad torch–NumPy < 1e-5; generadores independientes de las acciones; huella; conflictos guionados; derecho de paso sólo en aprendida y nunca positivo neto; factor de ceder; reanudación exacta en CPU — en GPU hay diferencias de redondeo de CUDA, heredado de V14).

**Localización corregida antes de congelar:** con 15 % de perfil «medido» (odometría + saltos 5–21°) el 90 % de esas llegadas quedaban a > 0.25 m y el éxito real caía a 0.6; con «mapa» la mediana del error final es 0.106 m (arena: 6–13 cm). Se fija 95 % mapa / 5 % medido.

**Oráculo de la recompensa (REC-2; `v15/oraculo.py`, 300 escenas pareadas 140 1xx xxx, σ extremos/heterogéneas, λ fijo 3 en la corrida y R(λ) lineal en Ψ):** P0 nominal P_ok 0.40, T 28.9 s; P1 ceder frenando 0.69, 35.8 s, 4 contactos; P2 lento global 0.63, 37.2 s; P3 α coordinado 0.51, 29.7 s; P4 P3 + frenar a 0.7: 0.58, 31.1 s, 1 contacto. **Con λ_c = 3 (v1) ninguna cesión gana a P0** (P4 − P0 = −2.0 [−4.1, 0.0]). Hallazgo: ceder retrasa también al de σ alta (en la pila desplegada la prioridad no ahorra tiempo, lo reparte con pérdida). Rejilla: P4 − P0 = +0.5 [−1.8, 2.7] con 20, +2.0 [−0.6, 4.5] con 30, **+4.2 [1.2, 7.2] con 45** (y P4 > P2 en todas) ⇒ **λ_c = 45** (regla: el menor de la rejilla con la mejor cesión > P0 con IC 95 % > 0 y > P2). Costo esperado ≈ +7 % de tiempo medio (P4/P0).

**Calibración (MET-8; `v15/calibrar.py`, 200 escenas por celda, 140 0xx xxx; P_ok / J_σ / titubeo decisión / titubeo enviado / contactos / éxito real):** mezcla heterogéneas B1 0.43/28.7/12.7/0.63/0/0.78, B1h 0.49/28.4/12.4/0.61/0/0.78, V14-α 0.44, V14-M 0.47/22.0/13.5/1.31/0/0.78; σ {1,1,0,0} B1 0.38, B1h 0.45 (1 contacto), V14-α 0.48 (2), V14-M 0.43; intercambio ×4 de la GUI B1 0.44 (2 contactos), B1h 0.52, V14-α 0.44 (2), V14-M 0.44 (4). Los umbrales absolutos de la v1 (P_ok ≥ 0.8, titubeo ≤ 2/min, J_σ ≤ 0.95) no eran alcanzables/coherentes → criterios RELATIVOS.

**PRERREGISTRO (congelado con `rl/results/v15/protocol.json` antes de entrenar):**
- Paquete `v15/` (sha256 de v15/*.py en el protocolo; perfil `v15`). Modelos: α (A común 3 semillas × 10 M pasos-agente; B 10 M por variante y semilla) y luego M (A 3 × 20 M; B 10 M). Semillas de entrenamiento 141 M (B de las dos variantes con la MISMA semilla). λ_c = 45. Reglas de selección `orquestador.REGLAS_SELECCION` (contactos ≤ 0.5 % y ≤ B1h + 0.3 pp; éxito real ≥ B1h − 2 pp; titubeo enviado ≤ B1h + 0.5/min; aprendida → mayor P_ok, empate 0.02 → menor J_σ; mano → menor J_σ con P_ok ≥ P_ok(B1h) − 0.03; si ninguna pasa, FALLA). Validación 142 000 000–142 000 999 (mitad heterogéneas, mitad {1,1,0,0}).
- **Confirmatorio** en 143 M y 144 M (las dos réplicas deben pasar; IC 97.5 % por remuestreo pareado de episodios; brazos B1, B1h, V15, abl, V14-α, V14-M): **H-S compuerta**: contactos de huella ≤ 1.5 % y diferencia con B1h límite superior ≤ +0.5 pp. **H-P1 (aprendida, principal)**: P_ok − P_ok(abl) límite inferior ≥ +0.10 y P_ok − P_ok(B1h) límite inferior > 0. **H-P2 (mano)**: P_ok − P_ok(B1h) límite inferior ≥ −0.05. **RF5**: titubeo enviado ≤ B1h + 0.3/min (límite superior); titubeo de decisión − B1h límite superior ≤ +0.5/min. **Costo**: T medio / B1h límite superior ≤ 1.10 (aprendida), ≤ 1.03 (mano). **RF6**: medianas de recorrido/recta ≤ B1h + 0.05 y giro excedente ≤ B1h. Aprendida vs mano: descriptivo bilateral. Holm sobre H-P1 y H-P2 por modelo.
- **Arena**: σ {1,1,0,0} en cuadrado latino rotando entre robots/esquinas, bloques aleatorizados; criterios P̂_ok ≥ 0.65 con límite inferior > 0.5 y 0 contactos de huella (OptiTrack); lo demás descriptivo.
- **Cuenta como fallo**: ninguna semilla pasa los filtros; una hipótesis falla en cualquiera de los dos bancos; presupuesto incumplido o NaN; cualquier cambio de código o umbral tras congelar (invalida el confirmatorio y obliga a usar 145 M).
- Desviaciones declaradas frente al documento v2: «desempate» (RF2, σ iguales) sólo descriptivo (fracción parado en la celda «iguales»); sin currículo; desfase de arranque de la GUI no modelado.


<a id="s110"></a>

## §110 — Auditoría cruzada de los comparadores (auditor Opus ↔ Claude) y PRERREGISTRO de la corrección D5′ de BB-PSO (Claude, 2026-11-23 ~02:30; antes de correr)

Pedido del usuario (2026-11-23): «lanza un agente para asegurarse que los otros métodos se presenten de manera honesta y firme… para una
comparación científica… auditense entre ustedes». Auditor: agente Opus, sólo lectura (scripts propios en el scratchpad). Antes, hoy:
**comparadores portados al despliegue A BORDO** (misma infraestructura que V14: `abordo.sh comparador`, `lanzar_abordo.py --metodo
--config`, `sincronizar.sh` con comparadores/ y v13b/; `controlador_comparador` con `--fuente-pose mapa`, mismas tolerancias
`--sin-bloqueos` y misma percepción «desconocidos»; copias `*.antes_comparadores_20261123`). Humo TCP `--abordo` (mapa de las paredes del
mundo falso): ORCA y AVOCADO OK (0.035 m), BB-PSO FALLA como antes (`comparadores/humo_abordo.out`).

**Hallazgos del auditor que verifiqué yo (Claude) antes de aceptarlos:**
1. **(bloqueante) D5 era un error de adaptación.** El artículo simula «without static obstacles» (§3.2, l. 301 del texto) y O son los otros
   agentes; nuestro D5 metía en O TODAS las pistas del LIDAR (cajas, fantasmas, robots quietos). Verificado en el texto del PDF y en su
   script (`O` = vecinos con `reciproco`, es decir pistas móviles). Su lote de 40 episodios (banco 130 980 000): BB-PSO + D8 literal con
   O = móviles 45 % de éxito, 55 % de robots que llegan, 15 % con contacto (6 robot-robot), 86 inversiones/min, frente a 0 % / 4 % con
   D5. **La frase de §94 («mínimo local de J, propiedad del método con esos parámetros») queda CORREGIDA: la falla de llegada se
   debía sobre todo a nuestro D5.**
2. **(bloqueante) El artículo se contradice en los pesos:** el resumen dice «α = 4, β = 2» (l. 22); la tabla de §4.1 (l. 431) y la figura
   de resultados (l. 487) dicen α = 2, β = 3. Lo resuelve el autor: **pregunta para el profesor (la hace el usuario).** Hasta su respuesta,
   literal = α 2, β 3 (cuerpo del artículo); se simula también 4/2 como contingencia.
3. El giro en el sitio de BB-PSO es interacción de la envoltura D8 (rectángulo P_AHV chico, gbest en sus esquinas con signo lateral
   alterno) con un optimizador estocástico, no una propiedad de BB-PSO holónomo.
4–12 (se adoptan en el protocolo, §113 [número corregido: §111 lo usó V15]): V14 se configuró en el MISMO escenario y arena (declarar; escenario B opcional); radios
distintos (R_B 0.2301 fiel en comparadores, 0.18 en V14; contactos sólo por huella); con 4 corridas por brazo el análisis es DESCRIPTIVO
(permutación por bloque con p mínima 0.125); ALTO manual sólo del robot en riesgo, regla de 2 s; contacto con estructura medido fuera de
línea con la huella contra el mapa + video fijo de todas las corridas; cómputo de BB-PSO en el Nano (frecuencia efectiva, dt fijo 0.1
declarado); semilla de AVOCADO por robot; declarar el parche Q_W1 de la simulación (ayuda a los comparadores), la rejilla de BB-PSO frente
a la BO de ORCA/AVOCADO y la ausencia de la perturbación de simetría de RVO2; comandos exactos de V14 (`--paquete v14s --r-robot 0.18`).
Verificado por el auditor: cifras de §94 = `comparar_sim.json`; igualdad de información a bordo resuelta.

**PRERREGISTRO de la corrección D5′** (`CfgBBPSO.O_moviles = True`: O = vecinos móviles; quietos y paredes sólo como VO en el RAV;
el valor por omisión sigue siendo D5 para reproducir lo anterior). `comparadores/correccion_d5.py`, 4 procesos (V15 entrena en paralelo):
(1) 200 episodios del banco de comparación 130 980 000 + k, BB-PSO + D8 literal con D5′ (α 2, β 3, d_safe 2.1, T 0.35, ε 0.10);
(2) ídem con α 4, β 2; (3) la MISMA rejilla por etapas de §93 (banco de ajuste 130 970 000 + k, 80 episodios, T/ε de NH-ORCA, se elige el
menor S) con D5′, en `ajuste.json['bbpso_dd_Omov']`; (4) 200 episodios del ganador. Descriptivo, como §94. Al físico van BBPSO-L =
literal D5′ (o 4/2 si el profesor lo confirma antes de la sesión) y BBPSO-R = ganador D5′; los resultados con D5 original quedan
reportados (§92, §94) y no van al físico. Si D5′ también da ~0 % de éxito, se reporta tal cual.


<a id="s110b"></a>

## §110 — V15: paquete de despliegue a bordo, confirmatorio y vigilante (Claude, 2026-11-23 ~03:00; entrenamiento en curso)

Construido FUERA de `v15/` (su hash está congelado) mientras entrena:
- **`despliegue_v15/nucleo_v15.py`**: núcleo de UN robot sin ROS que IMPORTA `v15` (perfil v15) y reproduce `v15.entorno` (capas C1–C3, C5, desconocidos con la KD del mapa, llegada por pose creída, observación 127, acción de V15, variante desde el .npz). **Paridad simulación ↔ núcleo 0.0 EXACTA** (`prueba_paridad_v15.py`: 16 episodios, α y M, aprendida y mano, 2–4 robots, todas las capas activas, observación y mando tick a tick; vigilancias apagadas y T_BL identidad sólo en la prueba).
- **`despliegue_v15/controlador_v15.py`**: envoltorio ROS/TCP = copia de controlador_v14 con el núcleo V15 (sin C4; desconocidos siempre; --variante; v_max 0.20 y R_ROBOT 0.18 fijos; integridad: v15/*.py == `rl/results/v15/protocol.json` y sha de la política == `despliegue_v15/manifiesto_v15.json`). Registro a bordo con `u_pre_c2` (titubeo de decisión), `s`, `c_mov` y contadores de capas. **Humo TCP de extremo a extremo OK** (`despliegue_v15/pruebas/humo_tcp_v15.py`, modo nominal: arma, navega, llega; tick máx. 18.8 ms en la laptop).
- Scripts propios (sin tocar `despliegue_abordo/abordo.sh`, `lanzar_abordo.py`, `sincronizar.sh`, que otra sesión — «Paquete de deployment para modelos físicos» — está editando hoy; se le avisó): `abordo_v15.sh` (control/parar a bordo), `sincronizar_v15.sh` (añade v15 al robot), `lanzar_abordo_v15.py` (laptop; --modo lanza V15, --metodo sigue siendo de los comparadores), `manifiesto_v15.py`, `planes/sigma_{A,B,C,D,I}_{ida,regreso}.json` (σ {1,1,0,0} en cuadrado latino + iguales), `PROTOCOLO_ARENA_V15.md`.
- **`v15c/confirmatorio.py`**: implementa el confirmatorio prerregistrado en §109 (bancos 143 y 144 M; celdas heterogéneas 480, {1,1,0,0} 480, iguales 240, intercambio ×4 de la GUI 240; brazos B1, B1h, V14 desplegado, V15 y abl de cada variante; H-S, H-P1, H-P2, RF5, costo, RF6, Holm). Ensayado en 140 M con políticas nulas (resultado esperado: H-P1 falla, H-P2 pasa) y carga .npz→torch exacta.
- **Vigilante `despliegue_v15/tras_entrenar.sh`** (desacoplado): al seleccionar cada modelo escribe el manifiesto y corre la paridad con las políticas REALES; al terminar el orquestador corre el confirmatorio de α y M. Registro `rl/results/v15/tras_entrenar.log`.

**Adenda de prerregistro (ronda 2 de la auditoría, 2026-11-23 ~02:40; antes de correrla):** el auditor señaló que D5′ sobre-corrige a
favor de BB-PSO en vivacidad (el artículo SÍ mantiene en O a los agentes detenidos). Sensibilidad **D5″** (`CfgBBPSO.O_historial`: O =
pistas móviles o cuyo id fue móvil alguna vez; cajas y fantasmas quietos fuera): 200 episodios del banco 130 980 000, literal + D8
(`comparadores/sensibilidad_d5pp.py`). Se reportan SIEMPRE D5, D5′ y D5″ juntos en la tabla de simulación; la lectura que va al físico es
D5′ (prerregistrada antes de ver D5″) y D5″ queda como sensibilidad. Resultado ya visto antes de esta adenda: D5′ literal 200 ep.
= 51.5 % de éxito, 16.5 % con contacto (32 robot-robot, 1 estructura), 90 inversiones/min, 57 % de robots que llegan.


<a id="s111"></a>

## §111 — V15: análisis de corridas de arena con las definiciones de la simulación (Claude, 2026-11-23 ~03:20)

`despliegue_v15/analizar_arena_v15.py`: por corrida, P_ok con `v15.conflictos` sobre OptiTrack a 10 Hz (metas y σ del plan del lanzador, llegada = LLEGO a bordo alineado por UTC), contactos con `v15.huella` (OptiTrack a 50 Hz; supuesto declarado: centro del cuerpo de Motive = eje/LIDAR, sin calibración cuerpo→eje), tiempo ARMADO→LLEGO, titubeo de decisión (`u_pre_c2`; en registros de V14 sólo existe `u_q`, que ya trae C2: se marca) y enviado, recorrido/recta y giro excedente. Agregado: P̂_ok por corrida con límite unilateral 95 % (t) y el criterio físico de §109. Dos correcciones de medición encontradas al probarlo: los saltos de rumbo de un cuerpo de Motive volteado (> 0.3 rad entre cuadros) se descartan, y el rumbo se promedia a 10 Hz antes de integrar el giro (sumar |Δθ| a 124 Hz acumulaba el ruido de Motive: 1765° → 490° en r2). **Prueba descriptiva con 4 corridas V14 del 19-nov (σ 1/.67/.33/0):** P̂_ok 0.58 (límite inferior 0.21), 0 contactos de huella (mínimas 0.0–0.03 m en algunos pares: rozando), giro excedente 85–735°, recorrido/recta 1.03–1.47.


<a id="s112"></a>

## §112 — Comparadores: resultados de la corrección D5′ de BB-PSO, D5″ y la rejilla D5′ (Claude, 2026-11-23 ~05:10; prerregistrado en §110 «Auditoría cruzada de los comparadores»)

Nota de numeración: hay dos secciones §110 (la de comparadores, «Auditoría cruzada…», y la de V15, «paquete de despliegue a
bordo») porque dos sesiones escribieron a la vez; la **adenda de prerregistro D5″** que aparece al final de la §110 de V15 es de
COMPARADORES (se escribió antes de correr D5″). La §111 es de V15; el protocolo físico de comparadores se congela en §113.

**Resultados (200 episodios del banco de comparación 130 980 000 + k, `mezcla`, mismas métricas que §94; descriptivo).**
`comparadores/resultados/correccion_d5.json`, `correccion_d5pp.json`; D5 original y los demás brazos de `comparar_sim.json`.

| brazo | éxito | episodios con contacto (robot / estructura) | timeout | inversiones/min | robots que llegan | ms/tick (laptop) |
|---|---|---|---|---|---|---|
| V14 nominal (tubería N13 SIN política RL, con E13; no es V14alfa/V14M) | 75 % | 1 % (2 / 0) | 24 % | 2.8 | — | 2.7 |
| ORCA literal / reajustado | 39 / 36.5 % | 3 / 2 % | 58 / 61.5 % | 48 / 48 | — | 3.5 |
| AVOCADO literal / reajustado | 39.5 / 44.5 % | 3.5 / 3 % | 57 / 52.5 % | 48.5 / 33 | — | 3.5 |
| BB-PSO+D8 literal **D5** (error de adaptación) | 1 % | 9.5 % (0 / 19) | 89.5 % | 75 | — | 35 |
| BB-PSO+D8 literal **D5′** (va al físico: BBPSOL) | **51.5 %** | **16.5 %** (32 / 1) | 32 % | 90 | 57 % | 23 |
| BB-PSO+D8 literal D5′ con α 4, β 2 (resumen del artículo) | 46.5 % | 21.5 % (43 / 0) | 32 % | 95 | 53 % | 26 |
| BB-PSO+D8 literal **D5″** (sensibilidad: + robots que fueron móviles) | 41.5 % | 10.5 % (18 / 3) | 48 % | 83 | 58 % | 27 |
| BB-PSO+D8 **reajustado D5′** (va al físico: BBPSOR) | **51 %** | **7 %** (14 / 0) | 42 % | 100 | 60 % | 23 |

**Rejilla D5′** (misma rejilla por etapas de §93, banco de ajuste 130 970 000, 80 episodios, S = 1000·contacto + J_norm, T/ε
de NH-ORCA reajustado; `ajuste.json['bbpso_dd_Omov']`, 34 evaluaciones): ganador **α 1, β 5, T_h 2.5, d_safe 1.6107, n_iter 40,
n_rv 30, ip 0.85** (S 38.35: contacto 3.75 %, éxito 46 %). La etapa 3 (n_iter/n_rv/ip) bajó el contacto de 15 % a 4–11 %
[sin interpretar: con 80 episodios cada episodio vale 1.25 pts]. Copiado EXACTO
a `comparadores/configs.py` (prueba `test_configs_igual_a_ajuste`, 7/7). El reajustado de D5 (α 2, β 7, T_h 3.0, d_safe 0.92) queda
retirado.

**Lectura (sin rescate):**
1. Con D5′, BB-PSO literal deja de fallar en llegada (1 → 51.5 %); ORCA literal 39 %, AVOCADO literal 39.5 %, AVOCADO reajustado
   44.5 % (n = 200, error estándar ≈ 3.5 pts; frente a AVOCADOR la diferencia es chica). Es el comparador que más choca (16.5 % de episodios con contacto, casi todo robot-robot) y el que más titubea (90 inversiones/min).
   El reajustado conserva el éxito y baja el contacto a 7 %.
2. Ningún comparador se acerca a V14 nominal en simulación (75 % / 1 % / 3 inversiones/min); se reporta, pero V14 nominal NO es un
   brazo físico (no lleva la política RL de V14alfa/V14M, que no tienen cifra en este banco), tiene escudo y los comparadores son puros
   (decisión del usuario), y el banco `mezcla` no es el escenario físico. La simulación dura 60 s y termina al primer contacto; el
   físico dura 90 s y sigue tras contacto: las tasas no se comparan uno a uno.
5. Sesgo de selección del ganador (como §94 punto 2): contacto 3.75 % en el banco de ajuste → 7 % en el de comparación. Presupuesto:
   la rejilla con D5 (34 evaluaciones) se descarta; cuenta sólo la de D5′ (34, frente a 36 de BO para ORCA/AVOCADO).
3. D5″ (incluir a robots detenidos en O, como el artículo) baja éxito (41.5 %) y contacto (10.5 %): D5′ favorece la vivacidad de
   BB-PSO frente a la lectura más fiel; va al físico D5′ porque así se prerregistró antes de ver D5″. Se reportan las tres juntas.
4. Los pesos del resumen (α 4, β 2) dan más contacto (21.5 %) y algo menos de éxito; si el profesor los confirma, BBPSOL = 4/2.

**Humo a bordo simulado** (`pruebas/humo_tcp --abordo`, mapa de paredes del mundo falso; `comparadores/humo_abordo.out`; el de D5
en `humo_abordo_D5.out`): bbpso literal OK (0.031 m, p95 del núcleo 15 ms), reajustado OK (0.018 m, 34 ms), voraz literal OK
(0.020 m), voraz reajustado OK (0.017 m). ORCA/AVOCADO OK como antes (0.035–0.037 m, 3–5 ms). El cómputo de BBPSOR en el Nano se
mide en el pasivo del protocolo.


<a id="s113"></a>

## §113 — Comparadores: protocolo físico del martes 2026-11-24 CONGELADO (Claude, 2026-11-23 ~05:15; antes de la primera corrida)

`comparadores/PROTOCOLO_FISICO.md` **v4.1 CONGELADO** tras tres rondas de auditoría cruzada con un agente Opus (pedido del usuario:
«auditense entre ustedes»). Ronda 3 (final): todas las cifras de §112 y de la tabla de §7 del protocolo verificadas contra los
JSON; sin bloqueantes. Ajustes de la ronda 3, aplicados ANTES de congelar (verificados por Claude en el código):
(1) «V14 nominal» = tubería N13 SIN política RL (`sim_swan`, modo 'nominal'), con E13: no es V14alfa ni V14M; V14alfa/V14M sin cifra
en ese banco; (2) sesgo de selección de BBPSOR declarado (contacto 3.75 % ajuste → 7 % comparación); (3) presupuesto: la rejilla D5 se
descarta, cuenta sólo la de D5′ (34 evaluaciones frente a 36 de BO); (4) cifras junto a cada «supera»; (5) punto 4 (baterías) del §4
separado; (6) simulación 60 s y termina al primer contacto, físico 90 s y sigue: no se comparan tasas uno a uno; (7) D5′ favorece la
vivacidad de BBPSOL frente a D5″, declarado en §10.

**Lo congelado (resumen; el texto completo manda):** 8 brazos (V14alfa, V14M, ORCAL/R, AVOCADOL/R, BBPSOL/R) × 4 bloques
(Intercambio diagonal ×4; bloques 1 y 3 ida, 2 y 4 regreso; orden por bloque con `default_rng(20261124)`, tabla en §3) = 32 corridas.
Métodos PUROS (sin escudo ni paro), misma infraestructura a bordo (mapa+ICP, percepción v13b con desconocidos, `--sin-bloqueos`,
10 Hz, v_max 0.20, 90 s, σ fijas 1/.67/.33/0). ALTO manual sólo por riesgo físico (> 2 s empujando), sólo del robot en riesgo.
Primarias: llegada real por OptiTrack ≤ 0.25 m (por recorrido) y contacto robot-robot por huella CAD (por corrida); análisis
`comparadores/analisis_fisico.py`, DESCRIPTIVO (permutación exacta por bloque, p mínima 0.125: nada se declara significativo).
BBPSOL = α 2, β 3 salvo que el profesor confirme 4/2 antes del inicio de la sesión. V15 entra sólo si pasa su confirmatorio (§109),
con posición sorteada con `default_rng(20261126)`. Escenario B opcional (`default_rng(20261125)`), reportado aparte.

**Huellas SHA-256** de los archivos que definen el estudio: `comparadores/congelado_20261123.sha256` (verificar con
`sha256sum -c comparadores/congelado_20261123.sha256` desde theory_sim antes de la primera corrida; cualquier diferencia = desviación
declarada con hora y motivo).

<a id="s114"></a>

## §114 — V15: entrenamiento interrumpido por apagado de la máquina y REANUDADO (Claude, 2026-11-26 ~01:00)
- La máquina se apagó el lun 2026-11-23 12:45 y volvió el mié 25 21:10, por lo que el entrenamiento quedó a medias y la sesión de arena del martes 24 no tuvo V15.
- **Estado al corte:**
  - α completo y seleccionado (aprendida semilla 1, mano semilla 0). El manifiesto y la paridad con las políticas reales dieron PARIDAD OK (peor 0).
  - Etapa A de M: semillas 0 y 1 hechas (20 M pasos, ~5000 s cada una); semilla 2 iba en la iteración ~130.
- **Reanudación 2026-11-26 00:58**, con el mismo comando y el mismo protocolo (hash sin cambios, nada en v15/ tocado):
  - El orquestador saltó α y retomó A_mov_2 desde su punto de control (it 125). El registro no tiene iteraciones duplicadas.
  - El vigilante se relanzó. Único cambio: espera a que termine un confirmatorio que ya esté corriendo aparte antes de lanzar el suyo.
  - El confirmatorio de α (bancos 143/144) se lanzó YA, en paralelo, con 4 procesos.
- El log anterior del orquestador quedó en orquestador_20261123.log.
- **ETA:** A_mov_2 ~02:20; B de M (6 bloques) ~07:00; selección de M ~07:30; confirmatorio de M después.
- Sin cambios al prerregistro (§109).


<a id="s115"></a>

## §115 — Comparadores: revisión para el día de pruebas físicas y cambios de INFRAESTRUCTURA (Claude, 2026-11-26 ~01:10; antes de la primera corrida)

Pedido del usuario: «revisa por errores y asegúrate que todo esté listo para mañana». El estudio NO cambia: `sha256sum -c
comparadores/congelado_20261123.sha256` da OK en los 16 archivos; protocolo, métodos, configuraciones, planes y análisis intactos.

**Desviación declarada (fecha):** la sesión no fue el martes 2026-11-24 (la máquina estuvo apagada del 23 12:45 al 25 21:10, §114); se
corre el día que se haga, con la MISMA tabla de bloques (`default_rng(20261124)`, recalculada y verificada) y el mismo protocolo.

**Errores de infraestructura encontrados y corregidos (ninguno toca un archivo congelado):**
1. **Riesgo de BORRAR el OptiTrack del 19-nov.** `despliegue_v14/ot_difusor.py` abría su CSV con 'w' y el lanzador lee la sesión fija
   `sesion_20261119/ot_20261119.csv` (780 MB): lanzar el difusor hacia ese archivo para que el lanzador lo encontrara lo habría
   sobrescrito. Arreglos: (a) `analisis_arena/corrida_20261119.py` toma la sesión de `SWAN_SESION` si existe (registros en
   `despliegue_v14/registros/$SWAN_SESION/`, OptiTrack en `.../ot.csv`); sin la variable todo queda como antes (copia
   `*.antes_sesion_20261126`); (b) `ot_difusor.py` AGREGA si el CSV existe (encabezado sólo en archivo nuevo; copia `*.antes_20261126`),
   así reiniciarlo a media sesión no pierde corridas; (c) `ot_20261119.csv` quedó de sólo lectura (`chmod a-w`).
2. **Los registros a bordo no llegaban a la laptop.** `lanzar_abordo.py` no baja `<tag>_rN.jsonl` (el 19-nov lo hacía
   `barrido_config.py`), y `analisis_fisico.py` los necesita. Nuevo `comparadores/corrida.py` (ayudante del operador): casilla (bloque, k)
   → brazo de la tabla (verificada contra la semilla al importar), chequeo OptiTrack de salida del §3 (≤ 0.10 m, rumbo al centro ± 20°;
   si falla no corre salvo `--forzar`, que se anota), comando EXACTO del §5, baja los registros a bordo y resume por robot (ICP %,
   cómputo del núcleo p50/p95, periodo real, LLEGO/ALTO). También `--pasivo`, `--tabla`, `--bajar`, `--seco`; se niega a correr sin
   `SWAN_SESION`. Guía paso a paso `comparadores/DIA_PRUEBAS.md` (red tras el reinicio, difusor, robots, pasivos, 32 corridas, análisis).

**Verificado:** pruebas 8/8 (nueva `test_corrida_tabla_y_comandos`: tabla == §3 del protocolo y == semilla; comandos == §5); el
lanzador real (con SSH simulado) arma los comandos de los 9 brazos, normal y pasivo, y TODOS pasan por el analizador de argumentos del
controlador a bordo con los parámetros esperados (V14: v14s, r 0.18, rodeo estático, parar en llegada, C3 0.35, desbloqueo 2 s,
d_encuentro 1.6, sin bloqueos, desconocidos; comparadores: configuración de `configs.py`, semilla por robot sólo ORCA/AVOCADO, sin bloqueos,
desconocidos, rescate); el árbol que copia `sincronizar.sh` compila e importa en la imagen real `swan/v14a:arm64` (Python 3.10.12,
numpy 2.2.6, scipy 1.15.3, emulada con QEMU). Humo a bordo DENTRO de esa imagen: ORCA literal y reajustado OK; AVOCADO literal no llega
en los 40 s (0.25 m) porque la emulación tarda ~105 ms por tick (> 100 ms), mientras en la laptop el mismo humo da OK (0.037 m, 4.6 ms):
es la lentitud de QEMU, no el código. **Cómputo esperado en el Nano:** el núcleo de V14 tarda 7 ms (p50) a bordo contra ~2.7 ms en la
laptop (≈ 2.6×); BBPSOR (p95 37 ms en la laptop) quedaría cerca de 100 ms y puede estirar el periodo de 10 Hz: se mide en su pasivo y se
reporta como dice §4.3 del protocolo (se corre igual).


<a id="s116"></a>

## §116 — Comparadores: auditoría matemática de la representación de NH-ORCA / DD-AVOCADO / BB-PSO y PRERREGISTRO de la sensibilidad P_AHV (Claude, 2026-11-26 ~01:29; antes de correr)

Pedido del usuario: revisar «errores matemáticos o que hagan que los otros modelos no estén representados correctamente».

**Contrastado contra el texto de NH-ORCA** (Alonso-Mora et al., DARS 2010; PDF de la página de Disney Research, extraído con pdftotext):
control óptimo (ecs. 8–9: ω = θ_H/T, v* = V_H θ_H sin θ_H/(2(1 − cos θ_H)), saturación v_max,ω, giro en el sitio si θ_H/T > ω_max),
error de seguimiento (ecs. 10–12, con **T²** en el término central de R_A2: coincide con `v12.orca_dd.tracking_error`), radios r + E,
referencia ORCA = «current holonomic velocity» (el adaptador pasa la v_H comprometida del paso anterior), c = ½ recíproco y c = 1
para obstáculos: TODO COINCIDE. **Contra el artículo de BB-PSO** (main.pdf): ecs. 13–14, Δt = 0.1 s, RVO 2v′ − v_i − v_j, VO
v′ − v_j, tiempo a colisión (con el signo físico correcto; la ec. 4 impresa usa x_j − x_i con v_i − v_j, ya declarado): COINCIDE; la
prioridad P = σ va en el mismo sentido que en V14 (σ alta = menos responsabilidad).

**Hallazgo 1 (representación de NH-ORCA y de la envoltura D8 de BB-PSO): P_AHV rectangular.** El artículo de NH-ORCA implementa
P_AHV como «a convex polygon P_AHV that lies inside S_AHV» (§3) y en su Observación 2 describe el rectángulo máximo como la opción
«faster but more restrictive» (P_AHV,B). Nosotros usamos el rectángulo para ORCA, AVOCADO y la envoltura D8 de BB-PSO. Para
DD-AVOCADO el rectángulo SÍ es lo del artículo (v12/ESTADO_ARTE_claude.md, con el PDF leído entonces: «rejilla en (v_x, v_y) y
aproximación rectangular del conjunto admisible», declarada por sus autores como subóptima). Con los parámetros de los brazos, el
rectángulo cubre el 64–68 % del área del polígono convexo inscrito (`comparadores/pahv_poligono.py`, 65 vértices, convexidad e
inclusión verificadas en malla 321²) y limita el rumbo a plena rapidez a 21–26° frente a 36–42° de S_AHV.
**Hallazgo 2 (declarar): «ORCAL» no usa los valores del artículo NH-ORCA** (E = 0.01 m, T = 0.35 s, τ = 7 s, e-puck de r 0.05 m)
sino los de DD-AVOCADO (ε 0.10, T 0.35, τ 2.5 s, para aislar la opinión). Con E = 0.01 en un SWAN, P_AHV casi se reduce a girar en
el sitio (Obs. 3 del artículo); no se cambia, se declara.
**Hallazgo 3 (declarar): obstáculos estáticos.** Cada punto de estructura entra como el semiplano fijo v·n ≤ (‖q‖ − R)/τ_obst, que
EXCLUYE el VO entero (es seguro) pero es más conservador que la línea ORCA con c = 1 del artículo («following [2]»), que se
linealiza en la velocidad actual y deja pasar rozando por el borde del cono.

**PRERREGISTRO de la sensibilidad** (`comparadores/sensibilidad_pahv.py`, 4 procesos; V15 entrena en paralelo): los MISMOS 200
episodios del banco de comparación 130 980 000 + k y el mismo código, cambiando SÓLO lo indicado, en el proceso de la simulación
(ningún archivo congelado se toca): (a) P_AHV = polígono para ORCAL, ORCAR, AVOCADOL, AVOCADOR y BBPSOL (D8 con D5′);
(b) ORCAL con polígono + líneas ORCA c = 1 para los obstáculos. Comparación pareada contra las cifras ya publicadas (§94, §112).
Descriptivo. **Regla de decisión fijada antes de ver:** si el polígono sube el éxito de algún brazo NH (ORCA o BB-PSO, cuyo artículo
no usa el rectángulo) en ≥ 5 puntos sin subir los episodios con contacto en más de 2 puntos, se propone al usuario cambiar ESE brazo
al polígono en el físico como desviación declarada ANTES de la primera corrida (el rectángulo queda reportado); si no, se queda el
rectángulo y se declaran los hallazgos 1–3. AVOCADO se queda con el rectángulo de su artículo en cualquier caso (se reporta la cifra).


<a id="s117"></a>

## §117 — Comparadores: RESULTADO de la sensibilidad P_AHV (§116) y verificación de AVOCADO contra su código público (Claude, 2026-11-26 ~02:50)

**Sensibilidad P_AHV** (`comparadores/resultados/sensibilidad_pahv.json`; mismos 200 episodios del banco 130 980 000 + k que §94/§112;
el parche se validó antes: con el rectángulo pasado como polígono reproduce EXACTO los episodios originales de ORCA, AVOCADO y BB-PSO):

| brazo | rectángulo (físico): éxito / contacto / inv/min | polígono convexo: éxito / contacto / inv/min |
|---|---|---|
| ORCAL | 39 / 3 % / 48 | 37.5 / 6.5 % / 48 |
| ORCAR | 36.5 / 2 % / 48 | 36 / 4 % / 46 |
| AVOCADOL | 39.5 / 3.5 % / 49 | 35 / 9 % / 47 |
| AVOCADOR | 44.5 / 3 % / 33 | 38 / 8.5 % / 31 |
| ORCAL + obstáculos como línea ORCA c = 1 | — | 34 / 13.5 % (25 robot, 2 estructura) / 48 |
| BBPSOL (D8, D5′) | 51.5 / 16.5 % / 90 | 56 / 18 % / 76 (robots que llegan 57 → 62 %) |

**Regla prerregistrada** (≥ 5 puntos de éxito sin subir el contacto más de 2): ningún brazo la cumple. BBPSOL sube 4.5 puntos (+1.5 de
contacto, −14 inversiones/min): queda JUSTO por debajo del umbral; ORCA y AVOCADO empeoran con el polígono (menos éxito y el doble o
triple de contactos) y la línea ORCA de obstáculos también empeora a ORCAL. **Decisión según la regla: el físico se queda con el
rectángulo para todos**; los hallazgos 1–3 de §116 se declaran con estas cifras (adenda `comparadores/PROTOCOLO_ADENDA_20261126.md`).
Lectura sin rescate: el rectángulo NO perjudica a ORCA/AVOCADO en esta simulación; a BB-PSO quizá un poco (4.5 puntos, dentro del ruido
de 200 episodios, ≈ 5 puntos de error estándar de una diferencia no pareada; no se guardaron episodios para la diferencia pareada).

**AVOCADO contra su código público** (src/Agent.cpp, rama main, leído hoy): `computeAlphas` y la construcción de la línea de
`computeNewVelocity` se transcribieron literalmente a Python (`comparadores/pruebas/verificar_avocado_cpp.py`) y se compararon con
`ObsCodigo` + `v12.orca_dd.u_vector` en 300 secuencias aleatorias × 80 pasos: diferencia máxima 1.5·10⁻¹⁶ en la opinión, 0 en la
atención, 5.6·10⁻¹⁷ en el punto de la línea, 7.7·10⁻¹² en u (numba), y las líneas se omiten en los MISMOS casos (cuota ≤ 0).
Diferencias que NO son matemáticas y se declaran: (i) las pistas QUIETAS del LIDAR (cajas, robots detenidos) entran con cuota 1 fija,
sin dinámica de opinión (en el código, un agente quieto con rumbo de colisión lleva la opinión hacia cuota ≈ 1 por la evidencia
α̂ ≈ −0.92; sin rumbo de colisión la línea no restringe); (ii) el observador de un vecino se olvida tras 5 s sin verlo como móvil (el
código lo conserva); (iii) velocidades de vecinos estimadas por el rastreador LIDAR (el código usa las exactas del simulador);
(iv) ruido σ = 1e-4 de la tabla I (el ejemplo público usa 5e-4).


<a id="s118"></a>

## §118 — Comparadores: percepción de los vecinos y PRERREGISTRO de la sensibilidad «percepción perfecta» (Claude, 2026-11-26 ~03:05; antes de correr)

Pedido del usuario: revisar la percepción de los vecinos (punto 2 de la lista de pendientes de la auditoría).
**Cómo perciben hoy los comparadores (igual que V14):** rastreador de v13b (`v13b/percepcion.py`); sólo pistas CONFIRMADAS (2 detecciones
en 3 barridos); «móvil» si se apartó > 0.10 m del ancla o sostuvo > 0.04 m/s durante 1 s (umbrales compensados por el giro propio), y
la bandera dura 3 s tras la última evidencia (extrapolando como mucho 0.5 s); una pista quieta sale con velocidad 0. Para ORCA y
AVOCADO «móvil» = recíproco (si no, toman toda la evasión); BB-PSO (D5′) sólo mete en su costo a las móviles. Los artículos suponen el
estado EXACTO de los demás agentes. Comprobado en un episodio (130 980 003): las pistas del LIDAR coinciden con la verdad en marco y
signo (±0.05 m, ±0.06 m/s), y se ven las fallas reales: un robot que ya llegó sigue «móvil» con su última velocidad hasta 3 s, y una
pista se asocia al cuerpo equivocado (0.8 m de error). V14 tiene además memoria de encuentros («heredadas»), propia de su diseño.

**PRERREGISTRO** (`comparadores/sensibilidad_percepcion.py`, 4 procesos): los MISMOS 200 episodios del banco 130 980 000 + k, mismo
código; cambia SÓLO la lista de pistas: «oráculo» = los otros robots con pose y velocidad VERDADERAS en el marco del observador;
recíproco = robot activo que no ha llegado; pasivo = llegó o robot quieto del escenario; sin fantasmas (las cajas y paredes siguen
llegando como estructura del LIDAR). Brazos: ORCAL, AVOCADOL, BBPSOL (D5′) y, como referencia, V14 nominal (N13 con su escudo).
Comparación pareada contra §94/§112 (mismo banco). Descriptivo; NO cambia el físico (en los robots sólo hay LIDAR y no hay
comunicación entre robots): mide cuánto pierde cada método por la percepción común. **Se declarará como desventaja de percepción**
para un método si con el oráculo sube su éxito ≥ 5 puntos MÁS de lo que sube V14 nominal con el oráculo (la percepción le pesa más a
ese método que a nuestro sistema), y se reporta junto a los resultados físicos.

<a id="s119"></a>

## §119 — Comparadores: sensibilidad «percepción perfecta» (§118), corrida v1 con DEFECTO de implementación y corrección v2 (Claude, 2026-11-26 ~18:01; antes de correr v2)

**v1 (tal cual salió; `resultados/sensibilidad_percepcion_v1.json`)**, pareado contra §94/§112 (LIDAR → oráculo, éxito / contacto / timeout):
ORCAL 39 / 3 / 58 → 48.5 / 0 / 51.5; AVOCADOL 39.5 / 3.5 / 57 → 48.5 / 0 / 51.5; BBPSOL D5′ 51.5 / 16.5 / 32 → 50 / 0.5 / 49.5;
V14 nominal 75 / 1 / 24 → **42** / 1.5 / 56.5.
**Defecto encontrado al revisar la caída de V14 (antes de interpretar nada):** v1 sustituía las pistas en `preparar` del controlador
(adaptador / N13), pero el ESCUDO de V14 (`ES.escudo`, `v14r/entorno.py` l. 427) y las demás lecturas de `ep.per[i]` seguían recibiendo las
pistas del LIDAR: el brazo V14 quedó mitad oráculo, mitad LIDAR, contra lo prerregistrado («N13 con su escudo»). Además la lista del
oráculo no iba ordenada por distancia (el rastreador la ordena, `v13b/percepcion.py` l. 748, y hay consumidores de `pistas[:3]`).
En los comparadores el escudo es nulo, pero el orden sí puede tocar el LP.
**v2 (corrección, misma regla de decisión de §118, sin cambiarla):** el oráculo se inyecta en la FUENTE (`Percepcion.salida` de cada
robot), así todos los consumidores ven lo mismo; lista ordenada por distancia; `tentativas = []`. Se corren otra vez los 4 brazos.
v1 queda registrada; la regla se aplica a v2.
**Segunda causa, encontrada al trazar la caída de V14 (episodio 130 980 000, 2 robots; ~18:02):** NO es el defecto de arriba. Con el
oráculo los dos robots quedan a 0.73 m, el nominal manda avanzar (uN = 0.17 m/s) y la planta queda en v = 0 todo el episodio: los
detiene el ESCUDO de V14, que trata a una pista «móvil» como algo que puede venir hacia él (margen que crece). En §118 «móvil» del
oráculo = «agente recíproco» (activo y no llegó, el supuesto de los artículos), aunque esté parado. Para el rastreador, «móvil» = «se
movió hace poco» (3 s), y con el LIDAR un robot parado 3 s deja de ser móvil y se destraban. Es una DIFERENCIA DE SIGNIFICADO de la
bandera, no un error de percepción. Comprobado: con «móvil» = contraparte VERDADERA de la bandera del rastreador (|v| verdadera > 0.04 m/s
en los últimos 3 s) el episodio 0 vuelve a llegar (21.9 / 20.2 s; LIDAR 21.5 / 13.9) y los episodios 0–3 dan el mismo patrón que el LIDAR.
**Plan v2 (declarado ANTES de correrla):** 8 brazos, los mismos 200 episodios, oráculo en la fuente: {ORCAL, AVOCADOL, BBPSOL D5′,
V14 nominal} × {«activo» = la definición prerregistrada de §118, «real» = contraparte verdadera de la bandera (exploratoria, añadida
después de ver v1)}. **Aplicación de la regla de §118 (fijada ahora):** la referencia de V14 se toma de «real», porque con «activo» la
bandera significa para su escudo otra cosa que la que significa en el rastreador. Para cada comparador se toma la MEJOR de sus dos
definiciones (la más favorable a él). Desventaja de percepción declarada si Δéxito(comparador, mejor) − Δéxito(V14, real) ≥ 5 puntos
(Δ pareado contra el LIDAR, §94/§112). Se reportan los 8 brazos.
**RESULTADO v2 (~19:43; `resultados/sensibilidad_percepcion_v2.json`).** Éxito / contacto / timeout en %, LIDAR (§94/§112) → oráculo «real» | oráculo «activo»:
- ORCAL 39 / 3 / 58 → 47 / 0 / 53 | 48.5 / 0 / 51.5
- AVOCADOL 39.5 / 3.5 / 57 → 46.5 / 0 / 53.5 | 48.5 / 0 / 51.5
- BBPSOL D5′ 51.5 / 16.5 / 32 → 49 / 0 / 51 | 50 / 0 / 50
- V14 nominal 75 / 1 / 24 → **64.5** / 0.5 / 35 (robots que llegan 81 %) | 15.5 / 1 / 83.5 (el escudo, ver arriba)

v2 «activo» ≈ v1 en los comparadores, en los que el escudo es nulo; el orden de la lista no cambió nada apreciable.
**Regla (fijada arriba):** Δéxito V14 (real) = −10.5. Mejor Δ de cada comparador: ORCAL +9.5, AVOCADOL +9, BBPSOL −1.5. Diferencias
+20, +19.5 y +9 puntos, todas ≥ 5. **Se DECLARA desventaja de percepción para los tres.**
**Lectura obligada:**
1. La regla salta sobre todo porque V14 BAJA con el oráculo (−10.5): está ajustado con su rastreador. No se investigó qué parte del
   oráculo (sin retardo de confirmación, robots ocultos visibles, velocidades sin suavizar) le cuesta.
2. Lo que la percepción sí les cuesta a los comparadores: a ORCA y AVOCADO ~9 puntos de éxito y todo su contacto (3–3.5 % → 0). A BB-PSO,
   su contacto (16.5 % → 0), sin cambiar el éxito.
3. Aun con información exacta, ningún comparador pasa de 50 % de éxito; su falla dominante sigue siendo el timeout (50–53 %), no el
   choque. V14 con su LIDAR (75 %) y con oráculo (64.5 %) queda por encima de los tres con oráculo.
4. En el físico no hay oráculo: el resultado se reporta como declaración junto a los resultados físicos (adenda, punto 5).

<a id="s120"></a>

## §120 — Comparadores: revisión final antes del día de pruebas y relectura de DD-AVOCADO (Claude, 2026-11-27 ~00:35)

Pedido: «revisa todos los puntos. déjalo listo para probar en unas horas». Puntos de la lista de la auditoría: 1 (AVOCADO contra su código, §117),
2 (percepción, §118–119) y 4 (adenda) ya estaban hechos. Hoy se cerraron el 3 y el chequeo general.
- **Integridad:** los 16 archivos de `congelado_20261123.sha256` dan OK. Los manifiestos de V14 (`manifiesto_v14s.json`,
  `manifiesto_v14r.json`, 19 + 19 archivos) coinciden. `test_comparadores.py`: 8 passed.
- **Humo a bordo simulado** (`pruebas/humo_tcp --abordo`, sin robots), todos LLEGO:
  - orca literal 0.038 m y reajustado 0.036 m;
  - avocado literal 0.035 m y reajustado 0.040 m;
  - bbpso literal 0.032 m y reajustado 0.022 m;
  - bbpso_voraz 0.019 m.
  p95 del núcleo en la laptop: ORCA/AVOCADO ~0.85 ms, BB-PSO ~8.5 ms, voraz 1.2 ms. V14 (`despliegue_v14.pruebas.humo_tcp`, v14s): α LLEGO
  0.037 m y M LLEGO 0.043 m.
- **Ayudante:** `comparadores.corrida --tabla` reproduce los 4 bloques de `default_rng(20261124)`. `--seco` (B1 k1, B2 k3, B4 k8 y el
  pasivo de BBPSOL) arma el comando exacto de cada brazo, avisa de casillas previas faltantes y NO corre sin el CSV de OptiTrack. Se
  usó la sesión desechable `sesion_seco_prueba_claude`, borrada después. El mapa `mapa_arena_20261119b.npz` y los dos planes existen,
  y `sincronizar.sh` los lleva.
- **Punto 3, DD-AVOCADO releído** (MDPI, en el navegador integrado; las fórmulas se sacaron del MathJax de la página). Coincide con el
  código:
  - P_AHV rectangular sobre una malla 80×80, girado con el rumbo;
  - radio r_r + r_i + 2ε_max;
  - control y error de NH-ORCA;
  - hardware ε_max 0.1 m y T 0.35 s.

  Diferencias, declaradas en la adenda (punto 6):
  - la línea OCA del texto toma como referencia la velocidad preferida y el código de los autores la actual (se sigue el código, §90);
  - su control es de 0.05 s y el nuestro de 10 Hz para todos los brazos;
  - sus vecinos vienen de captura de movimiento + EKF;
  - no tiene obstáculos estáticos;
  - su robot es un TurtleBot 2.
- **Red y robots:** la laptop está en una red doméstica (sin la Orin, sin Motive, sin robots), como se esperaba fuera del
  laboratorio. Se conecta en el paso 1 de `DIA_PRUEBAS.md`. No se tocó hardware.
- **Pendiente del día (no se puede antes):**
  - α/β del profesor (sin respuesta, BBPSOL = 2/3);
  - cómputo de BB-PSO en el Nano, en su pasivo;
  - ICP ≥ 95 % en los pasivos;
  - cámara y baterías.

<a id="s121"></a>

## §121 — V15: RESULTADOS. Pasa α-aprendida; fallan α-mano y M (Claude, 2026-11-27 ~18:15; según el prerregistro §109, nada relajado)
- **Entrenamiento:** terminó el 26-nov ~07:50 (A_mov_2 6310 s; B de M 2600–3700 s por bloque). Los dos confirmatorios se corrieron con el hash congelado de v15/.
- **Modelo M: FALLA la selección (MET-10) en las dos variantes**, por eso no tiene confirmatorio. Validación en 142 M, 1000 episodios.
  - Umbrales frente a B1h: contactos ≤ 0.5 %; éxito real ≥ 0.758; titubeo enviado ≤ 1.15/min; en mano, además, P_ok ≥ 0.445.
  - **Aprendida:** las 3 semillas exceden el titubeo enviado (1.29, 1.39 y 1.29/min); la semilla 1 tiene además contactos 0.8 %.
    - Es el resultado más llamativo sin certificar: P_ok 0.64/0.59/0.71 (B1h 0.48) y T medio 22.5–22.9 s (B1h 29.1 s), es decir ~22 % más rápido y con prioridad mucho mejor respetada.
    - Pero titubea el doble que B1h en el ω enviado (B1h 0.65/min).
  - **Mano:** la semilla 0 excede el titubeo (1.18/min). Las semillas 1 y 2 pasan los filtros duros, pero su P_ok (0.384/0.407) queda bajo 0.445. T medio ~20.5 s.
- **Modelo α: confirmatorio en 143 M y 144 M**, 1440 episodios pareados por banco; IC 97.5 %.
  - **Aprendida: PASA TODO en los dos bancos** (H-S, H-P1, RF5, costo, RF6). Holm rechaza la nula de H-P1 en los dos bancos.
    - P_ok 0.548/0.548, frente a 0.489/0.507 de B1h y 0.390/0.409 de abl.
    - Diferencia con abl +0.158 [0.128, 0.187] / +0.139 [0.109, 0.168]; con B1h +0.059 [0.028, 0.089] / +0.041 [0.010, 0.073].
    - Contactos 0.28 % [0, 0.63 %], igual a B1h.
    - T/B1h 0.968 [0.944, 0.992] / 0.956 [0.928, 0.983]: ~4 % más rápido.
    - Titubeo de decisión −0.66/−0.57 por min respecto de B1h; el enviado no cambia (+0.07 [0.01, 0.13] en 144, bajo el límite 0.3).
    - Recorrido/recta 1.34/1.32 (B1h 1.33/1.32); giro excedente 359/358° (B1h 370/368°).
  - **Mano: FALLA** H-S, H-P2 y RF6 en los dos bancos.
    - H-S: contactos 0.56 %; diferencia con B1h, límite superior +0.83/+0.63 pp (> 0.5).
    - H-P2: P_ok 0.452/0.474; diferencia con B1h −0.036 [−0.068, −0.007] (límite ≥ −0.05).
    - RF6: recorrido/recta 1.40 (B1h + 0.07 > +0.05).
- **Lectura:**
  - La prioridad APRENDIDA con σ como entrada (variante 'aprendida') supera a la regla a mano α(σ) dentro del mismo stack: P_ok +0.10 en los dos bancos, sin costo en seguridad y algo más rápida.
  - La regla a mano con residuo aprendido queda peor que el nominal con la misma regla (B1h).
  - Ojo: P_ok simulado de α-aprendida es 0.55, por debajo del criterio físico de §109 (P̂_ok ≥ 0.65). Es esperable que la prueba de arena propia de V15 NO alcance ese criterio aunque el modelo sea el certificado.
- **Para la arena:**
  - La política certificada es `rl/results/v15/alfa/politica_seleccionada_aprendida.npz` (semilla 1).
  - Manifiesto en `despliegue_v15/manifiesto_v15.json`; paridad con las políticas reales 0.0 (23-nov).
  - En el protocolo de comparadores (§8 de PROTOCOLO_FISICO.md), V15 entra como **V15-α, variante aprendida** (M no existe). Su posición se sortea con `default_rng(20261126)`.
- **Desviación menor:** el confirmatorio de α corrió con 4 procesos, en paralelo al entrenamiento de M. Es determinista; el número de procesos no cambia los episodios.

<a id="s122"></a>

## §122 — Comparadores, día físico 2026-11-27: TRES robots y entrada de V15-α (Claude, 2026-11-27 ~18:14; ANTES de sortear y de correr)

**Robots.** El usuario (en la arena): «r2 está deshabilitado de momento. Sólo haremos las pruebas con 3 robots». Desviación del
protocolo §113, que tiene 4 robots en Intercambio diagonal:
- se quita el robot 2 y nada más. r1, r3 y r4 conservan esquinas de salida, metas y σ (1.0, 0.33, 0.0) de
  `plan_comparacion_{ida,regreso}.json`;
- archivos nuevos `plan_comparacion_{ida,regreso}_3r.json`; los congelados no se tocan;
- con 3 robots siguen los dos cruces: r1↔r4 de frente por la misma diagonal y r3 cruzando el centro (r3 pierde a su compañero de frente);
- los resultados NO se mezclan con los de 4 robots ni con la simulación de 4, y se reportan como escenario de 3.

**V15-α (§8 del protocolo; §121: pasa α-aprendida y M no existe).** Entra como 9.º brazo `V15alfa`:
- comando de §8: `despliegue_v15/lanzar_abordo_v15.py --modo alfa --variante aprendida`, mismo plan, 90 s y mapa;
- una corrida por bloque. Regla del sorteo, fijada ahora, antes de sortear: `rng = default_rng(20261126)`; para b = 1…4, en ese
  orden, `pos_b = rng.integers(1, 10)`. V15alfa queda en la casilla pos_b (1–9) del bloque b y las que estaban en pos_b… se
  recorren una casilla, sin cambiar su orden;
- los bloques quedan de 9 corridas (36 en total); las repeticiones de §9 pasan a k ≥ 10.
**Sorteo (hecho después de escribir la regla, ~18:14):** pos = [1, 9, 2, 1]. V15alfa va en B1 k1, B2 k9, B3 k2 y B4 k1.

<a id="s123"></a>

## §123 — Día físico 2026-11-27: verificación de robots y RECALIBRACIÓN del rumbo de OptiTrack (Claude, ~18:27; antes de los pasivos)

**Verificación (r1, r3, r4; r2 deshabilitado):**
- Las reglas de la Orin se habían perdido al reiniciar y se repusieron; la ruta de la laptop la puso el usuario; la laptop está en DroneOps.
- Los 3 robots están en MAXN, con el código del día y V15 sincronizados y con contenedor y relevo arriba. LIDAR: r1 7.3 Hz, r3 6.5 Hz,
  r4 7.1 Hz. El usuario reinició r3 y r4 para revivir su LIDAR.
- **Defecto encontrado:** tras reiniciar la Jetson (sin batería de RTC) el agente micro-ROS arranca con el reloj atrasado, y la
  Hackerboard estampa la odometría con esa hora: r1 8 días atrás, r4 ~270 s. El controlador rechazó 646/647 odometrías («fuera de
  rango») y descartó los barridos.
- **Arreglo:** reiniciar el agente (`docker exec rosdev pkill -9 -f micro_ros_agent`; `diff-robot-agent.service` lo relanza en
  5 s). Después la odometría sale con la hora actual. Pasivo de r1 (`verif_r1_v14alfa_b`): ICP 148/148 y 0 mensajes malos.

**OptiTrack:**
- Las posiciones coinciden con el ICP a 1.5 cm (r1: OT (1.044, −0.971), ICP (1.042, −0.986)), así que el marco del mundo de Motive es el
  del 19-nov.
- Las ORIENTACIONES de los cuerpos ya no cuadran con los `q_ref` de `CAL` del 19-nov: hoy swan01 y swan03 salen planos en crudo
  (incl 1.5° y 0.1°), y con el `q_ref` viejo r1 sale con «incl 90°» y rumbo 88°, cuando el ICP encuentra −2°. Lo más probable es
  que se rehicieron los cuerpos en Motive.
- swan04 sale con 16° de inclinación en crudo.

**Recalibración (procedimiento fijado ahora, antes de calcular):**
1. Pasivo de 20 s de los 3 robots (`--solo-observar`) con los robots quietos y planos.
2. Para cada robot, q_ref nuevo = su cuaternión crudo medio en el pasivo. Así el robot queda por definición plano y con rumbo
   crudo 0, y la inclinación de swan04 se absorbe. Desfase nuevo = rumbo del ICP en estado estable (grados).
3. Se escribe `despliegue_v14/registros/sesion_20261127/cal_ot.json`. `analisis_arena/corrida_20261119.py` la usa SÓLO con
   esa sesión (respaldo `*.antes_cal_20261127`); el 19-nov no cambia.
4. **Validación (debe pasar antes de usarla):** un segundo pasivo con los robots en otra posición o rumbo (las esquinas de salida
   de «ida», mirando al centro). Con la calibración nueva el ICP debe aceptar el rumbo inicial de OptiTrack SIN búsqueda de rumbo
   (`rumbo_buscado` 0), y |rumbo OT − rumbo ICP| ≤ 5° y |posición| ≤ 0.05 m en los 3 robots. Si falla, no se corre y se informa.
**Paso 1–3 hechos (~18:35, `verif_cal_1`, ICP 147/130/141 de 147/130/141, 100 %):**

| robot | rumbo crudo | rumbo ICP (= desfase) | inclinación con el `q_ref` nuevo |
|---|---|---|---|
| r1 | −175.7° | −2.12° | 0° |
| r3 | 13.0° | 12.39° | 0° |
| r4 | −177.1° | 1.93° | 0° |

- Las diferencias crudo↔ICP son ≈ 180° o ≈ 0° más unos grados, lo esperable de un cuerpo de Motive definido hacia atrás o hacia
  adelante. No hay saltos de 90° (que indicarían una simetría falsa del ICP).
- **Desplazamiento OT − ICP en el marco del robot** (pivote del cuerpo de Motive frente al centro que localiza el ICP):
  r1 (0.004, 0.021) m, r3 (0.038, 0.032) m, r4 (0.062, −0.001) m. Queda anotado en `cal_ot.json` y NO se corrige: `analisis_fisico`
  usa la posición de OT tal cual. Se reportará, y la validación del paso 4 dirá si es constante (pivote) o error del ICP.
**Paso 4, validación (`verif_cal_2_r13`, r1 y r3).** Los robots están en sus esquinas de «ida» mirando al centro; los llevó la sesión de
V15 a pedido del usuario. Están a unos 135° de la pose de calibración.

| robot | búsqueda de rumbo | rumbo OT / ICP | Δ rumbo | Δ posición | ICP |
|---|---|---|---|---|---|
| r1 | NO | 135° / 136.05° | ~1° | ~0.02 m | 148/148 |
| r3 | NO | −140° / −140.2° | <1° | ~0.01 m | 132/132 |

- **PASA en r1 y r3.**
- El desplazamiento OT−ICP de r3 pasó de 5 cm a 1 cm: no es un pivote fijo, es ruido del ICP o de OT del orden de centímetros.
- r4 queda PENDIENTE: el usuario está junto a su esquina (−1.1, 1.1). Se valida en cuanto esté colocado y, hasta entonces, no se usa la
  calibración de r4.
- **Defecto de día anotado (no es del estudio):** tras cada reinicio de un robot hay que reiniciar su agente micro-ROS y relanzar
  `v14a` y el relevo (no vuelven solos).

<a id="s124"></a>

## §124 — V15 en físico: SERIE de 11 escenas × {V15-α aprendida, B1h}, PRERREGISTRO (Claude, 2026-11-27 ~19:00; antes de la primera corrida)
- **Pedido del usuario:** "probar v15 con una serie de experimentos distintos, varia entre geometria y posiciones iniciales"; usar toda la arena como en el entrenamiento, no sólo diagonales. Brazos: V15 + B1h.
- **Robots:** r1, r3 y r4 (r2 deshabilitado). Mapa `mapa_arena_20261119b.npz`. Sesión `sesion_20261127`, con la calibración de OptiTrack de §123.
- **Escenas** (`despliegue_v15/serie_20261127.py`, `default_rng(20261127)`, planes en `despliegue_v15/planes/serie27/`):
  - Usan los MISMOS generadores del entrenamiento (`v15.mundo.generar_escena`), sin cubos:
    - S01–S04: formaciones de la GUI con N = 3 (intercambio, frontal, cruce, rotación).
    - S05: intercambio de la GUI con N = 2 + quieto. El convoy (3.2 m) no cabe en la arena real.
    - S06: círculo de V14, N = 3. S07: círculo con σ iguales (0.5).
    - S08–S11: familias de 2 robots de V14 (frontal, cruce, ángulo, intercambio), con el tercer robot QUIETO como objeto desconocido (fuera del mapa).
  - Filtro físico: puntos a ≥ 0.40 m del mapa real, inicios separados ≥ 0.70 m, metas ≥ 0.60 m.
  - σ: N = 3 → permutación de (1, 0.5, 0); N = 2 → (1, 0).
  - Orden de brazos alternado por escena (V15→B1h en S01, B1h→V15 en S02, …).
- **Ejecución** (`despliegue_v15/serie_correr.py`):
  - Posicionamiento automático: nominal de V15 a bordo hacia los inicios si el robot está a > 0.25 m; luego ajuste fino con `arena_loc.ir_a` (meta + rumbo final).
  - Se corre sólo con todos a ≤ 0.10 m y ± 20° de su inicio (OptiTrack).
  - Lanzamiento con `lanzar_abordo_v15.py`, 90 s. V15 = `--modo alfa --variante aprendida`; B1h = `--modo nominal --variante mano`.
  - Etiquetas v15x_<ESC> / b1hx_<ESC>.
- **Análisis:** `analizar_arena_v15.py` por brazo; contactos también contra el robot quieto.
  - P_ok sólo en conflictos con |Δσ| ≥ 0.5. Criterio prerregistrado §109: P̂_ok ≥ 0.65, límite inferior > 0.5 y 0 contactos.
  - Con 11 corridas por brazo el análisis es descriptivo y pareado por escena. Se informan llegada (OptiTrack ≤ 0.25 m), tiempo, titubeo, recorrido/recta y giro excedente.
  - Predicción (§121): P_ok simulado 0.55, así que se espera NO alcanzar 0.65.
- **Corridas inválidas** (se repiten una vez, `_rep1`): sólo por infraestructura (robot no arma, OptiTrack > 10 % sin datos, batería, error de lanzamiento). Contactos, atascos y giros NO invalidan.
- **Adenda (2026-11-27 ~19:25, antes de la primera corrida):** r2 vuelve a estar disponible (pedido del usuario: incorporarlo) y quedó parado sobre la meta de r3 en S01, así que la serie «a» de 3 robots NO se corre.
  - Se corre la serie «b» de 4 robots (`serie_20261127.py b`, `default_rng(202611272)`, `planes/serie27b/`):
    - T01–T05: N = 4 (GUI intercambio/frontal/cruce/rotación; círculo).
    - T06: círculo N = 4 con σ iguales.
    - T07–T10: N = 3 + el cuarto robot QUIETO (GUI intercambio/frontal/rotación; círculo).
  - σ N = 4 = permutación de (1, 0.67, 0.33, 0). Orden de brazos alternado. Mismo análisis y criterios.
  - r2 preparado con `sincronizar_v15.sh r2`, contenedor y relevo; calibración de OptiTrack del cuerpo «2» de §123.
  - El primer posicionamiento de S01 (tags pos27_S01_*) tardó porque r4 no avanzó en tres rondas, probablemente frenado por una persona a 0.7 m; en la cuarta avanzó. No cuenta como corrida.
- **Adenda 2 (2026-11-27 ~19:50, antes de cualquier corrida válida):** el usuario observó en los traslados que los robots "solo fueron recto": pidió experimentos que OBLIGUEN la intersección.
  - La serie «b» se reemplaza por la «c» (`serie_20261127.py c`, `default_rng(202611273)`, `planes/serie27c/`). Hay respaldo «c3» de 3 robots (`default_rng(202611274)`).
  - Sólo familias que cruzan el centro: intercambio y cruce de la GUI, y círculo antipodal. U01–U06 con N = 4 (U06 con σ iguales); U07–U10 con N = 3 + el cuarto robot quieto.
  - Filtro de conflicto forzado: con trayectorias rectas a 0.185 m/s, cada robot móvil pasa a < 0.35 m de otro en el mismo instante.
  - r2: su placa no publicaba `/robot2/odom` hasta que el usuario reinició la base; después, 33 Hz.
  - `arena_loc/ir_a.py` recibe `--sin-reversa` (d_reversa = 0) para el posicionamiento: el relevo rechaza v < 0, y antes dejaba robots en FALLO a medio ajuste.

<a id="s125"></a>

## §125 — V15 en físico: primeras corridas, robots "que se detienen, rodean y se atascan", y PISTAS FANTASMA (Claude, 2026-11-27 ~20:45; descriptivo)
- **Corridas válidas hasta ahora:** v15x_U01 (V15-α aprendida) y b1hx_U01 (B1h): intercambio de la GUI con 4 robots, cruce forzado.
  - b1hx_U02 es INVÁLIDA: r4 quedó atorado en la esquina noroeste, junto a la tabla diagonal, a 1.1 m de su inicio. Se repite como b1hx_U02_rep1 en el lote de la Orin, que no llegó a correr.
- **Observación del usuario:** salvo la primera corrida de V15, "se detienen, rodean innecesariamente, chocan o se dirigen a los otros robots y se quedan ahí".
  - Aclaración: la ÚNICA corrida con política fue v15x_U01. Todo lo demás que se vio fue el NOMINAL con el mismo stack (B1h y todos los traslados de posicionamiento).
- **U01, medido con OptiTrack:**

  | brazo | T por robot | recorrido/recta | contactos | huella mínima |
  |---|---|---|---|---|
  | V15 | 21–24 s | 1.12–1.37 | 0 | 0.001 m (r1–r3) |
  | B1h | 27–38 s | 1.10–1.86 | 0 cuadros < 0 | 0.000 m (r2–r3, roce) |

  - P_ok: V15 0/3, B1h 3/3 (descriptivo, una corrida).
- **Registros a bordo (ticks ARMADO):**
  - Escudo activo entre el 11 % y el 24 % del tiempo con V15, y entre el 11 % y el 38 % con B1h.
  - Robot detenido (|v| < 0.02) entre el 8 % y el 29 % con V15, y entre el 19 % y el 37 % con B1h.
  - El bloqueo de inversión C2 (`inv_final`) se disparó 27–128 veces por robot.
- **PISTAS FANTASMA:**
  - En U01 no había ningún robot quieto, y aun así cada robot rastrea en mediana 1–4 pistas QUIETAS (hasta 7).
  - Cruzadas con OptiTrack, entre el 74 % y el 93 % de esas pistas quietas están a > 0.40 m de todo robot real: son FANTASMAS.
  - Tienden a quedarse donde ARRANCARON los otros robots. Ejemplo: en B1h, r1 vio una pista quieta en la salida de r3 durante ~10 s después de que r3 se fue.
  - Origen: el 77–80 % viene del RASTREADOR (pistas que dejaron de ser móviles y siguen vivas por la regla R2 de "apoyo de estructura" o por T_KEEP 1.5 s); el resto, de la capa de DESCONOCIDOS (retornos fuera del mapa).
  - En muchos ticks con escudo activo, la pista más cercana al robot era un fantasma: r2 24/24 con V15 y 59/61 con B1h; r3 25/25 con V15.
  - Así que buena parte de las paradas y los rodeos son reacciones a robots que no existen. Explica "se detienen / rodean / se quedan ahí" mejor que la política, y afecta igual a V15 y a B1h.
- **Por qué no se corrige ahora:**
  - La percepción (`v15/percepcion.py`, `v15/capas.py`) es parte del paquete CONGELADO y del modelo entrenado: la observación de la política se arma con esas pistas.
  - Cambiarla rompe la paridad 0.0 y el confirmatorio. Si se quiere, sería una variante de despliegue declarada (p. ej., olvidar pistas quietas sin detección propia tras < 1.5 s o exigir confirmación de los desconocidos), con su propia prueba.
- **Decisión del usuario (~20:40):** seguir sólo con V15, sin B1h.
  - Lote encadenado desde la laptop: `despliegue_v15/lote_v15.sh` = serie «c» U02–U10 (V15) + serie «c2» W01–W11 (`default_rng(202611275)`, mismo filtro de cruce forzado), 20 cruces con V15.
  - Después: paquete de deployment de los comparadores.
- **Infraestructura agregada hoy:**
  - Agente de la Orin (`despliegue_v15/agente_orin.py`): sin OptiTrack, con llave SSH propia autorizada en swarm01–04 (`orin-agente-v15-20261127`, se puede quitar de `~/.ssh/authorized_keys`).
  - `arena_loc/ir_a.py` con `--sin-reversa` y `--solo-girar`.
  - Corrección del sesgo de ir_a frente a OptiTrack en `serie_correr.py`: el localizador de paredes de ir_a supone la pared norte en y = 1.97, y la real está en ≈ 1.73.

<a id="s126"></a>

## §126 — V15 en físico: serie de cruce forzado DETENIDA a pedido del usuario; resultados de las 5 corridas válidas (Claude, 2026-11-27 ~20:55; descriptivo)
- **Fin:** el usuario pidió, por la sesión de comparadores, interrumpir y finalizar la serie para darles los robots.
  - v15x_U06 se cortó a la mitad con ALTO: es INVÁLIDA y sus archivos quedaron como `INVALIDA_cortada_*`.
  - No quedó ningún controlador corriendo en r1–r4 (verificado).
- **Corridas válidas, todas con V15-α aprendida y 4 robots** (U01–U05, serie «c», cruce forzado):

  | corrida | escena | P_ok | contactos | huella mínima | T por robot |
  |---|---|---|---|---|---|
  | U01 | intercambio GUI | 0/3 | 0 | 0.001 m | 21–24 s |
  | U02 | cruce GUI | 2/3 (1 empate) | 0 | 0.001 m | 27–31 s |
  | U03 | círculo | 2/3 | 0 | 0.001 m | 25–33 s |
  | U04 | intercambio GUI | 1/3 | 0 | 0.000 m (roce r1–r4) | hasta 36 s |
  | U05 | cruce GUI | 1/2 | 0 | 0.001 m | 23–27 s |

  - Agregado: P̂_ok = 0.43, con límite inferior 95 % de 0.17. **NO pasa** el criterio físico de §109 (≥ 0.65, límite > 0.5); se había predicho en §121 por el P_ok simulado de 0.55.
  - Se cumple la parte de seguridad: 0 contactos de huella en las 5 corridas. Hay roces de ≤ 1 mm entre pares en todas, porque el escudo deja pasar muy cerca.
  - Llegada: todos los robots llegaron en todas las corridas; error final de OptiTrack 6–12 cm en U01–U03.
  - T medio 28.3 s; recorrido/recta mediano 1.41; giro excedente mediano 472°; titubeo de decisión mediano 12.6/min.
  - El titubeo enviado sale 0.0/min en todas: sospechoso, posiblemente por cómo se registra `u` tras C2; queda por revisar.
  - Resultado guardado en `rl/results/v15/arena_serie27_v15.json`. Prioridades por tick (σ, σ_ef, OptiTrack, pose a bordo) en `<ses>/v15x_U0*_prioridades.csv` (`despliegue_v15/exportar_prioridades.py`).
- **Incidencias de la serie:**
  - r1 se reinició dos veces (la red primero, el LIDAR después).
  - r2 necesitó reiniciar la base y el agente micro-ROS.
  - El cuerpo rígido de r4 en Motive se volteó 180° tras U01 y luego se enganchó a marcadores de r3: r4 arrancó U02 y U03 mirando hacia atrás, y en el traslado de U04 se fue hacia r3. El usuario rehízo el cuerpo y se recalibró r4 (`cal_r4_20261127b`, rumbo de OptiTrack = ICP).
  - Traslados de posicionamiento con la política V15 desde U04; tolerancia final de 25 cm y 35°.
- No corrieron U06–U10 ni la serie «c2»; el lote de la Orin (agente) no se usó.

<a id="s127"></a>

## §127 — Comparadores en físico: SERIE CORTA de 5 corridas por método puro (AVOCADO → BB-PSO → ORCA), PRERREGISTRO (Claude, 2026-11-27 ~20:22; antes de la primera corrida)

- **Pedido del usuario (~20:15):** «interrumpe y finaliza las corridas de v15, y empieza por hacer 5 corridas de cada modelo, empezamos con avocado, después bbpso o el de mi profe y al final el último».
  - La serie V15 se detuvo en U06; los 4 robots quedaron quietos (ALTO puesto, sin controladores corriendo; verificado por SSH ~20:19).
- **Lo que se corre:** 5 corridas por brazo, en este orden: AVOCADOL ×5, luego BBPSOL ×5, luego ORCAL ×5.
  - «El último» se interpreta como NH-ORCA, el método puro que queda; V14/V15 no entran en esta serie.
  - Configuración LITERAL (parámetros publicados = «métodos puros»); los R (reajustados) no se corren aquí.
- **Robots:** los 4 (r2 volvió y responde), con los planes congelados `plan_comparacion_{ida,regreso}.json` (sin `SWAN_ROBOTS`).
- **Sentido:** se alternan ida, regreso, ida, regreso, ida dentro de cada brazo (la meta de un sentido es la salida del otro).
  - El sentido de la 1.ª corrida de cada brazo es el que corresponda a donde quedaron los robots.
- **Posicionamiento entre corridas:** automático, con el procedimiento de `despliegue_v15/serie_correr.py` (traslado + `ir_a` a bordo), importado sin modificarlo. Las metas son las esquinas de salida, con rumbo al centro.
  - Chequeo antes de lanzar: el de `corrida.py` (≤ 0.10 m, ± 20°).
  - Si tras 3 rondas un robot queda dentro de ≤ 0.25 m / ± 35° (la tolerancia que el usuario aceptó hoy para V15), se lanza con `--forzar`, y queda anotado en `corridas_operador.jsonl`.
- **Etiquetas:** `ser_<BRAZO>_<n>` (n = 1…5), 90 s, mismo mapa `mapa_arena_20261119b.npz`.
  - No ocupan casillas de la tabla aleatorizada de §113/§122; esa tabla sigue intacta para el día completo.
- **Análisis:** descriptivo, por brazo y sin prueba confirmatoria (n = 5 no da potencia):
  - llegadas (P_ok), contactos/colisiones según OptiTrack, tiempo de llegada y razón recorrido/recta;
  - cómputo a bordo por tick (BB-PSO en el Nano).
  - Se reportan TODAS las corridas, también las que choquen («si colisionan, so be it»).
- **Advertencia previa (de §125):** los comparadores usan la misma percepción a bordo que V14/V15 (rastreador + desconocidos), con las PISTAS FANTASMA que se vieron hoy. Afecta a todos los brazos por igual; se anota, no se corrige.
- **Actualización (~20:30), corrida 1 y cambio de orden:**
  - `ser_AVOCADOL_1` (regreso): r1 y r4 LLEGO, r3 ALTO por duración (no llegó en 90 s). r2 NO SE MOVIÓ: su controlador falló al arrancar (`No module named 'comparadores'`: r2 estaba deshabilitado cuando se sincronizaron los comparadores el 23-nov). Quedó quieto en su esquina, como obstáculo estático. Sin registro a bordo de r2.
  - **El usuario la declara VÁLIDA** (~20:31). Se reporta con esa nota: 3 robots con AVOCADO + r2 quieto.
  - Se paró el posicionamiento de la corrida 2 (ALTO confirmado en los 4) y se sincronizó r2 con `despliegue_abordo/sincronizar.sh r2`. El hash de `controlador_comparador.py` + `metodos/*.py` es igual en r2, r1 y la laptop (5bf0cb43…), y el import funciona a bordo.
  - **Nuevo orden, por pedido del usuario:** «el siguiente que sea el de bbpso… 1, 1 y 1… rotar». Rotación BBPSOL → ORCAL → AVOCADOL hasta 5 de cada uno: 14 corridas más, la primera en ida y alternando el sentido.
- **Resultados hasta ~20:38:**
  - `ser_BBPSOL_1` (ida): r1 y r2 LLEGO; r3 y r4 sin llegar a los 90 s. Núcleo BB-PSO en el Nano: p50 58–68 ms, p95 78–101 ms; el periodo del ciclo sube a 200 ms en parte de los ticks.
  - `ser_ORCAL_1` (regreso): ninguno llegó a los 90 s (los 4 terminaron por duración).
- **Parada en [3/14] AVOCADOL_2:** el chequeo marcó r3 con −56° de rumbo e incl. 84°, aunque a bordo estaba en −138° (su objetivo).
  - Causa: el cuerpo swan03 se REHIZO en Motive. El cuaternión crudo pasó de casi vertical a (−0.649, −0.171, −0.703, 0.237), estable con std ≤ 8e-5; la incl. ya era de 47–49° en el chequeo de AVOCADOL_1.
  - Se recalibró r3 con el método de §123: q_ref = media quieto, desfase = rumbo a bordo de ir_a (−138.3°). Respaldo en `cal_ot.json.antes_r3b`. Tras recalibrar: incl. 0°, rumbo vs centro −3°.
  - Para el análisis: las corridas anteriores a ~20:40 tienen r3 con el cuerpo nuevo y la calibración vieja (rumbo de OT de r3 inválido). La POSICIÓN no se afecta salvo por el pivote del cuerpo nuevo (unos cm), que hay que revisar.
  - r1 y r2 marcan incl. de 29–35° en sus esquinas, aunque su rumbo cuadra con ir_a (r1: OT 130° frente a ir_a 131.6°). Queda anotado.
- Se reanuda la rotación: 12 corridas, empezando por AVOCADOL_2 en ida.
- **CIERRE DEL DÍA (~20:47, «terminamos por hoy»):** se detuvo la rotación durante el posicionamiento de ORCAL_2 (no llegó a lanzarse). ALTO confirmado en los 4 y ningún controlador ni ir_a corriendo.
  - **Corridas hechas (5):** AVOCADOL ×2, BBPSOL ×2, ORCAL ×1. Faltan, para completar 5 de cada uno: AVOCADOL ×3, BBPSOL ×3, ORCAL ×4.
  - **Resumen rápido con OptiTrack** (`comparadores/resumen_serie.py`; llegar = ≤ 0.15 m de la meta; los tiempos cuentan desde el arranque del lanzador e incluyen ~10–15 s de arranque a bordo):

    | corrida | llegan | mín. entre centros |
    |---|---|---|
    | AVOCADOL_1 (r2 quieto) | r1, r4 (r3 a 0.64 m) | 0.53 m |
    | BBPSOL_1 | r1, r2 | 0.54 m |
    | ORCAL_1 | ninguno | 0.46 m |
    | AVOCADOL_2 | ninguno | 0.46 m |
    | BBPSOL_2 | r1, r2 | 0.60 m |

  - Ninguna distancia entre centros < 0.46 m, así que no se vieron contactos (falta el análisis de huella con analisis_fisico.py).
  - **ORCA y AVOCADO:** atasco simétrico a ~2 m de la meta. Los robots pasan el 48–70 % del tiempo con v = 0, girando en sitio a |ω| = 1.2 (registro a bordo, `enviado`). Los fantasmas de §125 pueden contribuir; está sin separar.
  - **BB-PSO:** r1 y r2 llegan en las dos corridas, mientras que r3 y r4 se quedan. Núcleo a bordo p50 ~60 ms, y el periodo del ciclo sube a 200 ms.
  - **Pendiente para el análisis:**
    - r3 tenía el rumbo de OT inválido antes de ~20:40 (y su `--pose-inicial` salió de ese rumbo en AVOCADOL_1, BBPSOL_1 y ORCAL_1; ICP ok 100 % igual);
    - el pivote del cuerpo nuevo de swan03;
    - las incl. de 29–35° de r1 y r2.

<a id="s128"></a>

## §128 — Comparadores en físico: comparación de la serie corta del 2026-11-27 y AUDITORÍA de justicia, PRERREGISTRO (Claude, 2026-11-29 ~02:15; antes de calcular)

- **Pedido:** con las 5 corridas `ser_*` del 2026-11-27 (§127) armar la comparación de los métodos puros (AVOCADOL ×2, BBPSOL ×2,
  ORCAL ×1), auditar que se implementaron y corrieron bien y de forma JUSTA, y escribir `comparadores/REPORTE_FISICO_20261127.md`.
- **Lo que ya se conocía antes de este registro** (no se oculta): el resumen rápido de §127 (llegadas a 0.15 m, mínimas entre centros,
  atasco de ORCA/AVOCADO con v = 0 y |ω| = 1.2 el 48–70 % del tiempo, cómputo de BB-PSO). También leí el código de los comparadores
  (P_AHV literal = [−0.0025, 0.185] × [±0.071] m/s, ω_trk 1.2 rad/s, radio par ORCA/AVOCADO = 2·0.2301 + 2·0.10 = 0.66 m), pero
  NO calculé nada sobre los registros todavía.
- **Script:** uno nuevo, `comparadores/analisis_serie_20261127.py` (no toca ningún archivo congelado; reusa `leer_ot`, `a_10hz`,
  `inversiones` y `contacto_estructura` de `analisis_fisico.py` y `v15.huella`), con `SWAN_SESION=sesion_20261127` (toma `cal_ot.json`).
  Figuras en `comparadores/resultados/fisico_20261127/`.

**Métricas (por recorrido robot-corrida; por método = conteos y medianas con rango; TODO descriptivo, n = 5 corridas):**
1. **Llegada a ≤ 0.15 m** (pedido): primer instante con distancia OptiTrack a la meta ≤ 0.15 m. Se reporta también la llegada del
   protocolo §113 (≤ 0.25 m en el último cuadro) y la declarada a bordo (evento LLEGO).
2. **Tiempo de llegada**, con tres orígenes: (a) t0 propio = primer tick ARMADO a bordo, llevado al reloj de la laptop; (b) primer
   movimiento propio (> 0.05 m de su pose inicial, OptiTrack); (c) t0 común del protocolo (primer movimiento de cualquiera). Primario: (b).
   **Alineación de relojes robot ↔ laptop:** desfase que minimiza la distancia mediana entre la pose a bordo (ICP) y la de OptiTrack
   del mismo robot (búsqueda en rejilla ±30 s, paso 0.02 s). Se reporta el residuo (= error de localización a bordo).
3. **Distancia mínima entre centros** por par y **por huella** (`v15.huella.distancia`); contacto = huella ≤ −0.03 m, dudoso
   |huella| ≤ 0.03 m (definición de `analisis_fisico.py`). En AVOCADOL_1 el r2 quieto entra como cuerpo (sí cuenta para contacto).
   Rumbo para la huella: OptiTrack si su diferencia mediana con el rumbo ICP es ≤ 10° en esa corrida; si no, el rumbo ICP alineado
   (declarado por robot y corrida). Contacto con estructura con la definición del protocolo.
4. **Recorrido/recta** (OptiTrack a 10 Hz; recta = pose inicial → meta) y giro total.
5. **Fracción detenido** = ticks ARMADO (antes de LLEGO) con |v enviado| < 0.02 m/s; **girando en sitio** = además |ω enviado| ≥ 0.2;
   y la contraparte OptiTrack (rapidez < 0.02 m/s). Inversiones/min de §106.
6. **Cómputo a bordo** = `tiempos.total` p50/p95 por robot; **periodo real** = diferencia entre ticks ARMADO consecutivos (p50/p95,
   % de ciclos > 150 ms). También la región NH (A1/A2/B) y `lp_falla` / `rav_vacio` por tick.

**Auditoría de justicia (criterios fijados ahora):**
- **J1 Hashes:** los `hashes_comparadores` del evento `comparador` de cada robot y corrida deben ser iguales a
  `congelado_20261123.sha256` en los 7 archivos de `comparadores/` que están en esa lista y viajan al robot. Cualquier diferencia = falla.
- **J2 Mismas condiciones:** en los `comandos` del evento `arranque` sólo pueden cambiar `--metodo`, `--semilla`, `--sigma`, `--meta`,
  `--pose-inicial`, el robot, el puerto y la etiqueta; todos con `--config literal --v_max 0.20 --sin-bloqueos --desconocidos
  --duracion 90`, el mismo mapa y las metas/σ de `plan_comparacion_{ida,regreso}.json`. Posición de salida: la del chequeo
  (≤ 0.10 m / ± 20°, o `--forzar` con ≤ 0.25 m / ± 35° anotado en `corridas_operador.jsonl`).
- **J3 Parámetros contra los papers:** los `kw` y `T_nh` registrados a bordo frente a los artículos (NH-ORCA; DD-AVOCADO: ε 0.1 m,
  T 0.35 s, rejilla 80×80, radio r_r + r_i + 2ε_max; BB-PSO: α 2, β 3, T_h 1.5, d_safe 2.1, N 40, |RV| 50, ip 0.85). Las desviaciones ya
  declaradas en §116–§120 y en la adenda no cuentan como falla si así se registraron.
- **J4 Desventajas que no vienen del método:** se cuantifican con los registros, sin corregir nada: periodo 100 ms (paper DD-AVOCADO
  50 ms); ciclos de 200 ms de BB-PSO; pistas fantasma; r2 quieto en AVOCADOL_1; rumbo OT de r3 inválido antes de ~20:40 (y su
  `--pose-inicial`); inclinaciones de 29–35° de r1/r2.
- **J5 ¿El atasco de ORCA/AVOCADO es fiel?** Reproducción FUERA DE LÍNEA del método, tick por tick, con lo registrado a bordo:
  `pistas_robot`, d_meta/β, la v_H comprometida del tick anterior (de `vH_robot` girada por el Δθ de la odometría) y, como estructura,
  los puntos del mapa en el marco del robot (el más cercano por sector de 10°; los barridos no se registraron, declarado).
  ORCA no tiene estado salvo v_H; AVOCADO se reproduce en secuencia desde el arranque.
  - **Fidelidad exigida antes de interpretar:** la reproducción con todas las pistas debe dar la misma región NH (B = giro en sitio
    frente a A1/A2) que el registro en ≥ 90 % de los ticks; si no, J5 queda «no concluyente» y se dice.
  - **Fantasma** = pista a > 0.40 m de todo robot real (OptiTrack, al instante alineado), como en §125.
  - **Contrafactual:** misma reproducción quitando sólo las pistas fantasma. Un tick de giro en sitio es «atribuible a fantasmas» si
    con todas las pistas sale B y sin fantasmas sale A1/A2. Si en la mayoría de los ticks de giro el giro persiste sin fantasmas, el
    atasco es del método con robots reales (o de la estructura), y se busca la causa geométrica (solape del radio 0.66 m, líneas
    infactibles → LP3, P_AHV con x ≥ −0.0025).
  - **Defecto de implementación** = algo que NO hace el artículo / código público y que cambia la decisión. Si aparece: evidencia +
    propuesta de corrección, SIN tocar archivos congelados.
- **Veredicto por método:** «implementación fiel y corrida justa» (J1–J3 pasan, sin defecto en J5), «fiel con desventajas declaradas»
  (J1–J3 pasan y alguna desventaja J4 pesa sobre ese método más que sobre otros), o «no justa» (falla J1–J3 o defecto en J5).
- **Contexto, no comparación:** V15 (U01–U05, otras escenas, §126) y V14 (sesión del 19-nov, mismo Intercambio diagonal ×4 pero otro día
  y configuración ajustada en esa arena) se citan sólo como referencia.

**RESULTADO (~03:10; detalle y figuras en `comparadores/REPORTE_FISICO_20261127.md`, cifras en `comparadores/resultados/fisico_20261127/metricas.json`):**
- **Llegadas ≤ 0.15 m (OptiTrack):** BBPSOL 4/8 (r1 y r2 en las dos, 72–80 s desde su movimiento salvo r2 de _1, 43 s), AVOCADOL 2/7
  (r1 y r4, ambos en AVOCADOL_1, la corrida con r2 quieto; 51 y 61 s), ORCAL 0/4. Con ≤ 0.25 m al final los conteos son iguales.
  **0 contactos** robot-robot y con estructura; huella mínima 0.18–0.32 m (ORCA 0.18, AVOCADO 0.18–0.20, BB-PSO 0.21–0.32) y
  centros mínimos 0.46–0.60 m. Con el rumbo de OT en lugar del ICP la huella mínima es 0.20–0.32 m: no cambia nada.
- **J1 hashes PASA:** los 19 registros a bordo coinciden con `congelado_20261123.sha256`. **J2 PASA:** los 20 comandos son idénticos
  salvo método, semilla, σ, meta y pose; plan y σ correctos; chequeo de salida OK sin `--forzar`. **J3 PASA:** parámetros literales,
  con las desviaciones ya declaradas.
- **J5, atasco de ORCA/AVOCADO = FIEL.**
  - Reproducción fuera de línea (`comparadores/reproduccion_atasco_20261127.py`): misma región NH que a bordo en el 99.1–100 % de los
    ticks (criterio ≥ 90 %, pasa).
  - **Quitar las pistas fantasma elimina el 0 % de los ticks de giro** (prerregistrado). Exploratorio: sin paredes 0 %, robots reales
    como recíprocos 1–5 %, sin ninguna pista 18–44 %.
  - Mecanismo: el vecino real queda en mediana a 0.66 m, justo r_r + r_i + 2ε_max. En el 34–54 % de los ticks de giro está dentro de
    ese radio y entra la rama de colisión de ORCA (u ∝ R/Δt). LP3 + P_AHV sólo hacia adelante + ec. 8 de NH-ORCA → giro en el sitio
    a ω_max.
  - Simulación exploratoria de la MISMA escena (`comparadores/sim_diagonal4_20261127.py`, 20 semillas, banco 130 991 000): con
    percepción perfecta, ORCA y AVOCADO llegan 34–38 % y giran en el sitio el 68–72 % del tiempo (con LIDAR 37.5–38.8 % y 55 %).
  - No hay defecto de implementación ni del adaptador.
- **Desventajas de infraestructura (J4) que pesan sobre BB-PSO:**
  1. El **relevo publicó cero por mando vencido** el 14–32 % del tiempo en r1–r3 (8–28 s de 90; ORCA/AVOCADO ≤ 2 %). El cómputo de
     60–110 ms lleva el ciclo a 200 ms, y el mando sellado al iniciar el tick llega con > 0.25 s (STALE).
  2. **r4 no ejecuta el mando «esquina» (0.09, ±1.05)** que BB-PSO manda en el 53–80 % de sus ticks: queda quieto el 53–63 % de las
     veces (r1 y r3 ≤ 1 %), coherente con §106.
  3. r2 armó 24 s tarde en BBPSOL_1 (numba sin caché), lo que le favoreció.

  Sin efecto medible: los fantasmas, el rumbo de OT de r3 antes de las 20:40 (ICP 100 %, error de posición igual que después) y las
  inclinaciones de r1/r2 (sólo afectan al rumbo de OT).
- **Defecto de análisis** (no de los métodos): `v15/huella.distancia` devuelve la cota inferior d_centros − 2·RADIO_MAX con centros a
  > 0.469 m. Con `analisis_fisico.py` eso marca como «dudosos» pares que están a ~0.18 m. El script nuevo usa la distancia exacta.
- **Veredicto:**
  - **ORCAL y AVOCADOL:** implementación fiel y corrida justa (desventajas comunes ya declaradas). AVOCADOL_1 tuvo 3 robots móviles.
  - **BBPSOL:** implementación fiel, pero **sus 2 corridas son una cota inferior** por el relevo y por r4. Hay que resolver ambos antes
    de completar sus corridas.
- **Propuestas** (para decidir con el usuario; ningún archivo congelado se tocó):
  - STALE 0.35 s para todos los brazos, o sellar `t_env` al terminar el cálculo;
  - revisar r4;
  - pasivo de precompilación tras cada sincronización;
  - distancia exacta de huella.
- **Faltan** AVOCADOL ×3, BBPSOL ×3 y ORCAL ×4.

<a id="s129"></a>

## §129 — PAQUETE DE DESPLIEGUE 2 («marco común»): mismos framework, entrada y capas para V15 y los comparadores; capas NEUTRAS; PRERREGISTRO (Claude, 2026-12-08; antes de escribir código y de correr nada)

**Pedido del usuario (2026-12-08):** «para realizar una prueba para paper que sea justa… generar un paquete de deployment 2, donde el
framework de entrada, y todo sea lo mismo, y lo único que cambie es que en lugar de la política entrenada es bbpso, avocado y nhorca»;
luego «diseña una capa de escudo y c5 neutra, para tener ambos comparadores»; «sólo vamos a realizar un par de corridas más; lanza un
agente de Opus como auditor; diseña y revisa el paquete hasta que esté listo en la mañana».

**Motivo.** La comparación física de §127/§128 no aísla el método: los comparadores corrieron PUROS sobre la pila de V14 (percepción
v13b, sin capas) y V15 corrió sobre su pila (percepción v15, escudo E13, C1–C3, C5, desconocidos) en otras escenas. Ninguna diferencia
se puede atribuir al planificador.

### Diseño (paquete nuevo `theory_sim/despliegue_marco/`; NO toca v15/, despliegue_v15/, comparadores/ congelados, rl/ ni la raíz)
- **Ranura única.** En V15 todo el lazo es `percepción v15 → pose creída (mapa+ICP) → desconocidos → llegada → PLANIFICADOR (self.n13)
  [+ política] → capas → vigilancias → relevo`. El paquete 2 cambia SÓLO el objeto planificador (y, en el marco neutro, el objeto
  capas). Brazos de planificador:
  - `V15a`: N13 + política V15-α (variante aprendida; la seleccionada en §121).
  - `B1`: N13 sin política, sin regla (la base de V15-α aprendida; aísla el aporte del RL).
  - `B1h`: N13 sin política, con la regla α(σ) (referencia del confirmatorio §109).
  - `ORCA`, `AVOCADO`, `BBPSO`: `comparadores.adaptador.AdaptadorComparador` con la configuración **literal** congelada
    (`comparadores/configs.py`, BB-PSO con D5′ + envoltura D8 + «caja»), en la ranura de N13 (misma interfaz; el adaptador no se modifica).
- **Dos marcos** (todo lo demás idéntico, incluido el código):
  - `M15` = las capas de V15 tal cual (`v15.capas.Capas`: pendiente, Q, C2, E13, C1, C2, C5, C3, parar en llegada).
  - `MN` = **marco neutro** (`despliegue_marco/capas_neutras.py`), con estos criterios de neutralidad, fijados ANTES de evaluar:
    - N1 entradas: sólo percepción, twist medido, mando propuesto y (para C5) meta relativa; nunca σ, α, lados ni estado interno del
      planificador.
    - N2 intervención mínima: si el mando propuesto es admisible sale sin cambios; si no, se elige el admisible MÁS CERCANO al
      propuesto en la métrica (Δv/v_max)² + (Δω/ω_max)² sobre un conjunto de candidatos simétrico y fijo; (0, 0) como último recurso.
    - N3 parámetros: sólo valores de la especificación original o derivados de MEDICIONES (física, sensor); ninguno elegido por el
      desempeño de algún brazo (se excluyen R_ROBOT 0.18, C0 0.025 y EPS_ESTATICA 0.025, que se eligieron por el éxito de V14).
    - N4 la capa no genera movimiento que el planificador no propuso, salvo la maniobra de C5 neutra, cuyo disparo y forma no dependen
      del planificador.
  - Capas de MN:
    - Se mantienen (planta / infraestructura, idénticas a M15): pendiente (PEND_V 1.5, PEND_W 3.0: límites de la plataforma), Q (zona
      muerta de los motores), desconocidos (percepción), llegada por pose creída + C3 «meta ocupada» (definición de llegada común) y
      parar en llegada.
    - Se quitan: C1 (sube v a 0.05: genera movimiento) y C2 (anula inversiones de ω en encuentros: ajustada a los titubeos de N13).
    - **Escudo neutro EN:** el MISMO predicado geométrico de E13 (trayectoria con latencia T_P 0.35 y frenado T_B 0.55, modo de pistas
      del perfil, exención «la distancia no disminuye», núcleos numba de `v15.escudo` sin cambios) con márgenes de N3:
      robot-robot R_B + R_B = 0.4602 (discos que cubren el SWAN; E13 usa 2·R_ROBOT = 0.36), C0 = 0.05 (especificación; E13 0.025),
      ε móvil 0.15·s (medido: error de velocidad p90 0.19, igual que E13), ε de pista confirmada quieta 0 (especificación; E13 0.025·s),
      tentativas V_MAX·s (igual). Candidatos: el propuesto; luego la rejilla v ∈ v_p·{1, .75, .5, .25, 0} × ω ∈ ω_p + {0, ±0.15, ±0.30}
      (recortada a ±ω_max; la vecindad que la pendiente de ω alcanza en un tick), cuantizados con Q; elección por N2; desempate por
      menor v y luego menor |ω − ω_p|.
    - **C5 neutro:** disparo SÓLO por falta de progreso, sea cual sea la causa: no llegado y, en una ventana de 5 s, desplazamiento
      traslacional (∫|v_med|dt) < 0.10 m y reducción de la distancia creída a la meta < 0.10 m. Maniobra fija: (A) girar en el sitio a
      ±0.8 rad/s hacia la dirección más libre de los 36 sectores de la percepción dentro de ±90° de la meta (empate: la más cercana a
      la meta), hasta |error| < 15° o 3 s; (B) avanzar a 0.10 m/s recto 2 s pasando por EN (termina si EN corta); (C) 3 s de
      enfriamiento devolviendo el control al planificador; la ventana se reinicia. El giro se anula si la huella girada choca con una
      pista (`v15.capas._giro_choca`, como en V15).
- **Relevo:** en el controlador del paquete 2 el mando se sella (`t_env`) al TERMINAR el cálculo del tick, para TODOS los brazos (§128
  propuesta b). La vigencia de los datos sigue vigilada por `obs` en el relevo. No cambia ningún método.
- **Desventaja declarada de V15-α en MN:** su política se entrenó con las capas de M15 en el lazo; en MN corre fuera de su distribución
  de entrenamiento. Es el costo de la neutralidad y se informa como tal.

### Compuertas antes de cualquier resultado (si una falla se corrige y se informa; no se evalúa hasta pasar)
- G1 paridad: `ControladorMarco(B1h|B1|V15a, M15)` = `ControladorV15` bit a bit en una secuencia sintética/reproducida; y en simulación,
  `B1h|M15` del paquete 2 = `v15.evaluar` B1h (métricas idénticas) en 10 semillas de desarrollo.
- G2 neutralidad de EN: (a) mando admisible ⇒ salida idéntica; (b) simetría especular (y → −y, ω → −ω) exacta; (c) la firma no recibe
  σ ni estado del planificador; (d) frente a obstáculos fijos, ningún mando de EN viola el predicado.
- G3 C5 neutro: se dispara con un robot que gira en el sitio sin avanzar 5 s; no se dispara mientras progresa; la maniobra termina.
- G4 humo a bordo (sin robots: `--solo-observar` contra un relevo simulado o sólo el núcleo con datos sintéticos) y hash de los
  archivos congelados intacto (`comparadores/congelado_20261123.sha256`, v15 frente a protocol.json).
- G5 auditoría independiente (agente Opus) del diseño y del código; sus hallazgos se corrigen o se rechazan con razón escrita aquí.

### Evaluación en simulación (entorno v15, episodios PAREADOS entre los 12 brazos = 6 planificadores × 2 marcos)
- Bancos NUEVOS: **147 M** desarrollo/humo (no se usa para elegir nada de los brazos); **148 M** estudio; 149 M reserva. 143–146 M no
  se tocan.
- Celdas como el confirmatorio §109 (estrato «mezcla»): σ heterogéneo (+0), extremos {1,1,0,0} (+100 000), iguales (+200 000) e
  Intercambio ×4 de la GUI con extremos (+300 000). n por celda: el mayor que quepa en ~6 h de cómputo con 16 procesos, fijado tras
  medir la duración en 147 M y ANTES de mirar resultados de 148 M (se anota aquí).
- Medidas: éxito del episodio, robots que llegan, contactos (huella verdadera), T medio de llegada, P_ok (conflictos |Δσ| ≥ 0.5),
  titubeo enviado, recorrido/recta, fracción girando en el sitio, intervenciones de cada capa por brazo.
- **Comparaciones primarias** (IC 97.5 % por remuestreo pareado de episodios, 4000 réplicas; Holm sobre las 6 por medida):
  V15a − {ORCA, AVOCADO, BBPSO} en M15 y en MN, para éxito de episodio y contactos.
  «V15a supera a X en el marco F» ⇔ límite inferior de Δéxito > 0 y límite superior de Δcontactos ≤ +0.5 pp.
- **Secundarias (descriptivas, con IC):** aporte del RL = V15a − B1 en cada marco; sensibilidad al marco = brazo|M15 − brazo|MN;
  B1h como referencia.
- Lo que no se puede concluir de antemano: si los comparadores mejoran o empeoran en M15 frente a sus corridas puras (§93/§128) es
  descriptivo; esas corridas puras se mantienen como resultado secundario «fiel al artículo».

### Físico
- El usuario anticipa «un par de corridas más». El paquete 2 debe dejar listas corridas a bordo de cualquier brazo × marco con el
  mismo lanzador y registro. Con 2–4 corridas el físico sólo es demostración descriptiva; la inferencia viene de la simulación.

**§129, enmienda 1 (2026-12-08 ~00:33, al escribir `capas_neutras.py`, antes de correr nada):** la C5 neutra NO se dispara si hay una
pista MÓVIL a < 2.0 m (ceder el paso a un robot que pasa no es un atasco; el criterio sigue sin mirar el planificador: sólo la
percepción). En el atasco mutuo de ORCA/AVOCADO los robots giran en el sitio y sus pistas quedan quietas, así que sí se dispara.
Desempate de EN dentro de un mismo costo: menor v, menor |ω − ω_p|, mayor margen y, sólo en empate exacto, ω positivo (rompe la
simetría especular únicamente en configuraciones exactamente simétricas; G2(b) se prueba con entradas genéricas).

**§129, enmienda 2 — respuesta a la auditoría Opus del diseño (2026-12-08 ~00:38; veredicto del auditor APROBADO-CONDICIONADO).**
Hasta aquí sólo se corrieron la humo de 1 semilla por brazo (147.0 M) y la paridad G1 (147.9 M); nada de 148 M. Decisiones:
- H1 (ε de pista quieta = 0 reproduce un mecanismo de contacto medido): **aceptado**. ε_quieta de EN se CALIBRA como medición del
  marco, sin ningún brazo: los N robots con un planificador «ciego» fijo (persecución directa a la meta, v = min(0.15, d)·max(0, cos β),
  ω = 1.5·β, el guion 'ciego' del entorno) en la ranura del planificador y las capas MN completas; 200 episodios de 147.1 M
  (σ heterogéneo, estrato mezcla); se elige el MENOR ε de {0, 0.025, 0.05, 0.10, 0.15} con 0 contactos robot-robot; si ninguno da 0,
  el de menos contactos (empate: el menor). Regla fijada antes de correr la calibración.
- H2 (C2 es parte de N13: el perfil v15 pone T_INV = 0 porque «el bloqueo lo hace C2»): **aceptado, con la misma regla para C1**.
  Frontera método/marco: las reglas que se añadieron para corregir el comportamiento de N13/V14 (C1 v mínima y C2 anti-inversiones)
  viajan CON los brazos N13 (V15a, B1, B1h) también en MN, como envoltura de su planificador (mismo código y orden que v15.capas, con EN
  en lugar de E13); los comparadores no las llevan en MN. En M15 (el marco de V15 tal cual) las llevan todos; se informa `inv_final` y
  `v_min_*` por brazo.
- H3 (la rejilla de ω de EN genera giros, abarata Δω y no es simétrica): **aceptado**. EN usa EXACTAMENTE los candidatos y el orden de E13
  (propuesto, v·{0.75, 0.5, 0.25}, (0, ω), (0, 0); el primero admisible): sólo frena. La única diferencia entre EN y E13 son los
  márgenes; prueba nueva: EN con los márgenes de E13 = E13 bit a bit. Se retira el criterio N2 de «mínima desviación» y queda «el
  primero admisible de una secuencia fija que sólo reduce v» (simétrica por construcción).
- H4: **aceptado**. El giro de la maniobra de C5 neutra se comprueba con el predicado de EN ((0, ±0.8) admisible) en lugar de
  `_giro_choca` (que usa R_ROBOT y C0 0.025). La condición de pista móvil cercana ya estaba (enmienda 1, 2.0 m). Empate entre dos
  sectores igual de libres y a la misma distancia angular de la meta: el de ángulo positivo. Umbrales de C5 (5 s, 0.10 m, 0.10 m,
  2.0 m, 0.8 rad/s, 15°, 3 s, 0.10 m/s, 2 s, 3 s) fijados a priori, ninguno ajustado.
- H5: la sustitución en simulación sigue el patrón de sim_swan (preparar con dth = 0 y fijar uN/uN_vH tras reset); **G1 ya se extendió a
  los 12 brazos y pasa con 0.0 exacto** (núcleo ↔ simulación, mando y observación, 2 semillas por brazo) y sim_marco sin sustitución da
  las mismas métricas que v15.evaluar/v15.mappo (B1h, B1, V15a). Se añade la verificación modo 'nominal' para comparadores.
- H6: correcto que el perfil v15 usa 'radial' (núcleo `_margen`). `_obstaculos` se reutiliza SÓLO por la geometría (Z, V recortada);
  RZ y ε se reescriben por categoría. Prueba de equivalencia con E13 añadida (H3).
- H7: **aceptado**. En el controlador del paquete 2 (todos los brazos): mando cero si al ENVIAR la edad de los datos supera
  T_P + DC = 0.45 s (lo que suponen E13/EN); se registran dt del tick, edad de datos y la fracción de ciclos > 100 ms; G4 mide los
  tiempos en el Jetson con BB-PSO + EN; precompilación antes de armar.
- H8 estadística: **aceptado**. (a) n se fija con la tasa de contactos y la varianza medidas en 147 M y el presupuesto de cómputo, ANTES de
  tocar 148 M, y se informa el margen de no inferioridad alcanzable (si es mayor que 0.5 pp, se declara así). (b) Prueba: p-valores
  unilaterales por remuestreo pareado ESTRATIFICADO por celda, Holm a α = 0.025 dentro de cada medida sobre las 6 comparaciones
  primarias; éxito y contactos combinados por intersección-unión (sin corrección entre ellos). (c) Contactos: intervalo de Newcombe
  (puntaje híbrido, proporciones pareadas) para la diferencia. (d) Celdas con el mismo n ⇒ peso igual por episodio. (e) Se informan
  `exito` y `exito_real`; primaria `exito_real` (llegada verdadera ≤ 0.25 m) y LLEGO_PROXIMIDAD por brazo. (f) Tiempo: media
  restringida a T_max (censura).
- H9: (a) **aceptado**: marco M0 «puro» en el MISMO entorno (sin pendiente, Q, escudo ni C1–C5; sólo llegada por pose creída sin C3 y
  recorte a límites) para ORCA, AVOCADO, BBPSO y B1, secundario. (b) **aceptado**: brazos «reajustado» de los tres comparadores en M15 y
  MN, secundarios. (c) B1 − comparador como secundaria. (d) cómputo por brazo informado. (e) fracción de escenas con inicios/metas a
  menos de 2·R_B + C0_N (0.51 m) entre robots, informada.
- H10: declarado: ORCA/AVOCADO ignoran σ (P_ok descriptiva para ellos); «misma entrada» = misma salida de percepción (N13 usa sectores
  y pistas; el adaptador, pistas y puntos de estructura, sin tentativas).

**§129, resultado de la calibración de ε_quieta (2026-12-08 ~01:05, regla de la enmienda 2):** 200 episodios de 147.1 M con el
planificador ciego y MN completo: 0 contactos robot-robot y 0 con estructura para TODOS los ε {0, 0.025, 0.05, 0.10, 0.15} (éxito
0.355 / 0.310 / 0.305 / 0.275 / 0.200). Por la regla, **ε_quieta = 0** (el valor de la especificación). Limitación declarada: la
calibración no discriminó (ningún ε produjo contactos con el planificador ciego, que se atasca pronto: llegan 37 % de los robots), así
que no descarta el mecanismo de contacto que menciona la auditoría H1 (dos robots parados que arrancan a la vez); los contactos de cada
brazo en MN se informarán con su mecanismo (quién se movía, pista quieta o móvil). Archivo: despliegue_marco/resultados/calibracion_eps.json.

**§129, enmienda 3 — respuesta a la auditoría Opus del CÓDIGO (2026-12-08 ~00:53; veredicto APROBADO-CONDICIONADO).** Nada de 148 M
se ha tocado. Cambios:
- F1: cuando la guarda de edad pone el mando en cero, el núcleo también lo sabe (`ctl.u_env = (0, 0)`, como sus vigilancias) y el
  registro por tick dice lo que de verdad se mandó (`marco_tick`: edad, cero_por_edad, dt).
- F2: la C5 neutra integra ∫|v|dt con el dt REAL entre muestras y HUECO_MAX pasa a 1.0 s (a bordo el ciclo varía; en simulación da lo
  mismo salvo redondeo).
- F4: la edad del dato se mide también desde la ADQUISICIÓN (odometría y último barrido), y se usa el máximo de las dos.
- F5: manifiesto `despliegue_marco/manifiesto_marco.json` (sha de despliegue_marco/*.py, v12/avocado.py, v12/orca_dd.py,
  v12b_v3/geom.py), generado al sincronizar y comprobado a bordo.
- F6: `abordo_marco.sh precalentar` compila numba de los planificadores a bordo antes de la primera corrida.
- F7: M0 a bordo sólo con `--permitir-m0-sin-escudo`.
- F8: en simulación las capas nuevas evalúan la llegada en t = 0, como a bordo.
- F9 (declaraciones): la C5 de V15 también nació para atascos de V14, pero NO viaja con N13 en MN porque se sustituye por la C5 neutra,
  común a todos; C1/C2 sí viajan porque no tienen reemplazo en MN. La fase «avanzar» de la maniobra no es recta en sus primeros 2–3
  ticks (la pendiente baja ω de 0.8 a 0). Las semillas de la calibración (147 100 000 + k) coinciden con la celda «extremos» del piloto
  de 147 M (banco de desarrollo; sin consecuencia).
- **F3 — prueba DIRIGIDA de ε_quieta (prerregistrada aquí, antes de correrla; sustituye a la elección de la calibración anterior si da
  otro valor):** dos robots parados a d ~ U(0.55, 0.65) m (semilla), ambos con planificador ciego a v_max = 0.20
  (v = min(0.20, d_meta)·max(0, cos β), ω = clip(1.5·β)) que arranca en el mismo tick, capas MN; variante «frente» (de frente, cada meta
  1.5 m detrás del otro) y variante «90°» (trayectorias que se cruzan en ángulo recto, ambos a d/√2 del cruce); poses con ±0.02 m y ±5°;
  estrato mezcla; 20 semillas 147 200 000 + k por variante; T_max 20 s. Regla: el MENOR ε de {0, 0.025, 0.05, 0.10, 0.15} con 0 contactos
  robot-robot en las 40; si ninguno, el de menos contactos (empate: el menor).

**§129, resultado de la prueba DIRIGIDA de ε_quieta (F3; 2026-12-08 ~01:00):** 2/40 contactos robot-robot con TODOS los ε (centros
mínimos 0.14 m en los dos contactos, ambos en la variante «frente»; 0/20 en «90°»). Regla ⇒ **ε_quieta = 0 se mantiene**. Diagnóstico
(semillas 147 200 000 y 147 200 006, script en el scratchpad): (1) en los primeros ~0.4 s la percepción todavía no tiene pista ni
tentativa del otro robot, así que los dos arrancan a 0.20 m/s y quedan a ~0.35 m entre centros; (2) el contacto llega después (5.8 s y
14.4 s), con los robots parados a ~0.35 m girando en el sitio: la huella real no es un disco y una esquina toca al otro. Con EN con los
márgenes de E13 y con el marco M15 completo pasa EXACTAMENTE lo mismo (mismas semillas, mismo tipo de contacto), así que es una
propiedad COMÚN de la percepción y de los escudos (ambos modelan al robot propio como disco y no vigilan los giros del planificador),
no del ε ni del marco neutro. Las corridas físicas parten a 2.2 m (no aplica); en la simulación del estudio cada contacto se informa con
su brazo y su mecanismo.

**§129, n del estudio (fijado 2026-12-08 ~01:00, ANTES de tocar 148 M; enmienda 2 H8-a).** Piloto 147 M (80 episodios por brazo,
código anterior a F2/F8; sólo para tiempos y varianza): un juego de los 12 brazos primarios cuesta ~4.2 s de reloj por episodio con
16 procesos (BB-PSO domina); los 10 secundarios ~7 s (BBPSO_R ~2 s por episodio). Contactos en los primarios del piloto: 0. Con 0 frente
a 0 contactos, el límite superior de Newcombe (α = 0.025/6 unilateral) es ≈ z²/n: 0.35 pp con n = 2000, por debajo del margen de
0.5 pp; la semianchura del IC de Δéxito con sd ≈ 0.5 es ≈ ±0.025. Decisión:
- **primarios: n = 2000 por brazo** (celdas heterogéneo 600, extremos 600, iguales 400, GUI ×4 400);
- **secundarios: n = 600 por brazo** (180, 180, 120, 120), con las mismas semillas que las primeras 180/180/120/120 de cada celda de los primarios (pareados).
- Margen de no inferioridad de contactos: 0.5 pp (el prerregistrado), alcanzable con este n si las tasas son ~0; si no, se informa el
  margen alcanzado. Primero corren los primarios y luego los secundarios; nada se mira de 148 M hasta que terminen los primarios.

**§129, compuertas tras la enmienda 3 y arranque del estudio (2026-12-08 ~01:05):** G1-a paridad núcleo↔simulación 0.0 exacto en los
22 brazos (`resultados/paridad_marco_v2.out`); G1-b métricas = v15 OK; G2/G3 13/13; G4 humo TCP OK (BBPSO|MN, V15a|MN; M0 rechazado a
bordo sin la bandera). Potencia con el piloto: n = 2000 ⇒ semianchura de Δéxito ±0.02–0.03 y límite de Newcombe 0.35 pp con 0/0
contactos. Código del estudio congelado en `despliegue_marco/resultados/hashes_estudio_148.sha256` (y en el JSON de salida). Lanzado
`sim_marco --banco 148` primarios (n 600/600/400/400) y después secundarios (180/180/120/120). No se mira 148 M hasta que terminen los
primarios.

**§129, verificación del auditor (fase 3, 2026-12-08 ~01:25): «listo para las corridas físicas, nada bloqueante».** F1, F2, F4, F5,
F7 y F8 verificados en el código; con los registros del 27-nov la guarda de edad casi nunca se dispara (V15/ORCA/AVOCADO 0 %, BB-PSO
pila vieja 0.34 % de ticks). Declaraciones añadidas para el paper (antes de mirar 148 M):
1. Ningún escudo (E13 ni EN) protege de giros en el sitio cuando dos robots ya están dentro del margen: ambos modelan el cuerpo propio
   como disco. En MN el giro de la maniobra C5n tampoco está vigilado (en M15 `_giro_choca` vigila el de C5, con R_ROBOT).
2. Ceguera de arranque ~0.4 s (confirmación de pistas): las configuraciones que empiezan a < ~0.6 m quedan fuera de la garantía.
3. ε_quieta = 0 sale de la regla, no de una demostración de seguridad (la calibración no discriminó).
4. Análisis adicional prerregistrado: cada contacto de MN se re-ejecuta con trazas (episodios deterministas) y se clasifica por
   mecanismo (arranque / giro del planificador / giro de la maniobra C5n / acercamiento; pista quieta o móvil). Un contacto durante
   el giro de C5n se atribuye al MARCO MN, no al brazo. Se informa `cero_por_edad` por brazo en el físico (> 2 % de ticks ⇒ desventaja
   de infraestructura declarada). En el físico se analiza con `enviado` / `publicado`, nunca con `u` / `cmd`.

**§129, RESULTADOS del estudio 148 M (2026-12-08; primarios 01:05–03:19, secundarios 03:19–04:08; 0 errores; hashes del código
intactos al terminar).** Reporte completo: `despliegue_marco/REPORTE_MARCO_148.md`.
- **Primarias** (n = 2000 pareados; Δ exito_real IC 97.5 %, Holm; Δcontactos Newcombe, margen 0.5 pp):
  - MN: V15a − ORCA +0.352 [0.327, 0.379], − AVOCADO +0.352 [0.326, 0.380], − BBPSO +0.206 [0.180, 0.232]; Δcontactos +0.05 pp
    [−0.30, +0.44] ⇒ **SUPERA en los tres**.
  - M15: V15a − ORCA +0.541, − AVOCADO +0.543, − BBPSO +0.549 (los tres Holm rechazan); Δcontactos +0.20/+0.25 pp con límite superior
    0.72–0.76 pp > 0.5 ⇒ **no se demuestra** (por la regla). Margen alcanzado ≈ 0.8 pp. V15a|M15 tiene 5/2000 episodios con contacto
    (4 estructura, 1 robot por giro del planificador); los comparadores 0–1, con tiempo agotado en 62–67 % de los episodios.
- **Secundarias:** aporte del RL V15a − B1 = −0.002 [−0.021, +0.016] (M15) y +0.000 [−0.021, +0.021] (MN); T −1.1 / −0.8 s; P_ok 0.43 → 0.56.
  B1h − B1 ≈ 0. Sensibilidad al marco: N13 +5 pp en M15; comparadores +14 a +29 pp en MN. V15a − _R: +0.25 a +0.69. MN − M0: B1 +0.01
  y −18.7 pp de contactos; ORCA/AVOCADO/BBPSO −4 a −6 pp de éxito, BBPSO −19.3 pp de contactos.
- **Contactos por mecanismo:** 0 contactos robot–robot en MN y ninguno por la maniobra C5n. Los robot–robot de M15 son todos giros en el
  sitio (C5 o planificador).
- **Descriptivo NO prerregistrado:** V15a|MN − {ORCA, AVOCADO, BBPSO}|M0 = +0.300 / +0.303 / +0.142 (n = 600).
- **Lectura:** con todo igual salvo el planificador, V15a supera a los tres comparadores; la ventaja es del planificador N13, no de la
  política RL (equivalente en éxito; mejora tiempo y P_ok).

**§129, auditoría Opus fase 4 de los resultados (2026-12-08 ~04:20): APROBADO-CONDICIONADO.** Recalculó los números clave desde los
JSON y coinciden. Los veredictos primarios aplican la regla tal como se prerregistró y NO se cambian. Condiciones y respuesta:
- H1: el contacto con estructura del entorno v15 usa el DISCO R_B, no la huella (`v15/entorno.py` `_contactos`). La medida primaria
  («cualquier contacto») quedó congelada antes de 148 M y se mantiene. Se añaden dos análisis de SENSIBILIDAD, declarados aquí ANTES de
  correrlos y NO prerregistrados en origen:
  - (a) la regla primaria aplicada sólo a contactos robot–robot (huella real);
  - (b) re-ejecución determinista de cada episodio con contacto de estructura de los primarios, comprobando si la HUELLA real (HU.POLI,
    la misma definición de los contactos robot–robot) entra en la estructura. Se informa cuántos son toques reales.
- H2: los _R y M0 se comparan con sus literales en el subconjunto PAREADO de 600; fig6 se rehace con ese subconjunto.
- H3: se añade la tabla de C1/C2/llegada por proximidad. La ganancia de los comparadores en MN no se atribuye sólo a C5n: MN quita
  C1/C2 y añade C5n, y el estudio no separa ambos efectos.
- H4: se corrige la redacción. MN es neutro POR DISEÑO, no por lo observado; «el más favorable de los dos marcos primarios»; M0 va como
  exploratorio.
- H5–H8: se aceptan:
  - V15a|MN − X|M0 se mueve a un apartado exploratorio;
  - datos de α (ORCA ≡ 0.5, AVOCADO adaptativo);
  - «no se detecta efecto del RL en éxito», con IC de ΔP_ok;
  - la brecha entre éxito de creencia y exito_real «sobre todo» por localización.
- **Resultado de las sensibilidades (04:30):**
  - (a) Sólo robot–robot: límite superior de Newcombe en M15 de 0.44 / 0.44 / 0.39 pp ≤ 0.5. Cumpliría la no inferioridad; MN 0.35 pp.
  - (b) Los 18 episodios con contacto de estructura de los primarios (V15a/B1/B1h; M15 12, MN 6) se reproducen. En todos, el disco
    penetra 0–12 mm y la HUELLA real queda fuera (mínimo 5.6 mm, típico ~0.1 m): 0 toques reales.
  - El veredicto primario de M15 sigue siendo «no se demuestra»; se debe a la definición conservadora del contacto con estructura.
  - Además:
    - pareados n = 600: AVOCADO_R − AVOCADO = +0.100 (M15) y +0.067 (MN); ORCA_R ≈ ORCA; BBPSO_R peor;
    - ΔP_ok V15a − B1 = +0.131 [+0.104, +0.158] (M15) y +0.130 [+0.104, +0.156] (MN);
    - α ORCA ≡ 0.5 y AVOCADO 0.91–0.94.
  - Scripts en `despliegue_marco/post148/`. Reporte actualizado.
- **Verificación final del auditor (fase 4, ~04:45): APROBADO.**
  - H1–H8 cumplidos, y el método de H1-b es válido: holgura 1-Lipschitz, muestreo de 5 mm, todos los sub-pasos, POLI inflada 10 mm.
  - Tres retoques de redacción aplicados en el reporte:
    - la huella se comprobó sólo en el instante del contacto del disco, que termina el episodio;
    - C2 interviene ~5.7× más con los comparadores, pero su efecto sobre el éxito no se aísla;
    - ORCA/AVOCADO puros «probablemente» evitan acercamientos por su restricción de velocidades.
  - Reporte final: `despliegue_marco/REPORTE_MARCO_148.md`.

**§129, revisión de metodología tipo comité de tesis (agente Opus con skills Shapiro + Andrews, 2026-12-08 ~11:45; sólo lectura).**
Texto completo en `despliegue_marco/REVISION_METODOLOGIA_148.md`. Veredicto: el resultado prerregistrado sobre ESTAS configuraciones
se sostiene, pero la comparación NO es todavía justa en el sentido de un paper: N13 es NH-ORCA adaptado a la plataforma (T_NH 1.4,
R_ROBOT 0.18) y los comparadores no (T 0.35, radio de par 0.66 m). Verificado por Claude en `comparadores/resultados/ajuste.json`
(130.97 M, 80 ep/eval): ORCA elegida éxito 0.312 / 0 % contacto; mejor éxito 0.562 / 12.5 %; AVOCADO elegida 0.362 / 3.75 %, mejor
0.537 / 8.7 %; las de mayor éxito se descartaron por la penalización 1000·contacto SIN escudo. El reajuste _R no es un ajuste justo en
MN (otro simulador, otro criterio, radio fuera del espacio) ⇒ la frase «reajustar no cierra la brecha» queda retirada hasta B1/B2.
Propuestas (NINGUNA corrida aún; cada una requiere su prerregistro): B1 comparadores con T alto / radio de N13 en MN (147 M elegir,
149 M confirmar), B2 reajuste en MN con criterio primario y presupuesto igual, B3 ablaciones C1/C2 y C5n, B4 desglose por N desde el
JSON, B5 predicción de la escena física exacta, B6 α de AVOCADO sólo con vecinos recíprocos. Corridas físicas: NO listas hasta r4, G4,
script de análisis congelado con hash, B5 y sorteo ABBA prerregistrados. Decisión del usuario pendiente.

<a id="s130"></a>

## §130 — Comparadores ADAPTADOS a la plataforma en el marco neutro (B1/B2 de la revisión de comité): PRERREGISTRO (Claude, 2026-12-08 12:00; antes de escribir código y de correr nada)

**Pedido del usuario (2026-12-08):** «Sí, B1/B2 primero» (antes de las corridas físicas del paquete 2).

**Pregunta.** En 148 M, V15a|MN superó a ORCA/AVOCADO/BB-PSO por +35/+35/+21 pp, pero N13 lleva constantes de plataforma elegidas para
el SWAN (T_NH 1.4 s; radio de par frente a pistas móviles 2·R_ROBOT + M_ORCA = 0.46 m) y los comparadores no (T 0.35 s; radio de par
2·R_B + 2·ε_max = 0.66 m); su reajuste _R se hizo en otro simulador, sin escudo y con otro criterio. ¿Cuánto de la brecha sobrevive
cuando los comparadores reciben (B1) las mismas constantes de plataforma que N13 y (B2) un ajuste propio en el MISMO marco con el
criterio primario?

**Brazos nuevos (todos en el marco MN, capas `CapasNeutras(envoltura_n13=False)`, entorno v15 sin modificar; misma sustitución que
`despliegue_marco.sim_marco.sustituir`).** El radio del cuerpo r se inyecta con un objeto PR que delega en `v15.params` y sólo cambia
R_B dentro del adaptador del comparador (afecta a r propio y de vecinos y al radio frente a estructura r + ε_max). NO se tocan archivos
congelados (`comparadores/*`, `despliegue_marco/*.py`, v15); el código nuevo va en `despliegue_marco/post148/`.
- **B1 — `X_P` (plataforma):** parámetros del MÉTODO literales; constantes de PLATAFORMA las de N13: T (T_nh en BB-PSO) = 1.4,
  r = R_ROBOT = 0.18, ε_max = 0.05 ⇒ radio de par 2·0.18 + 2·0.05 = 0.46 m = el de N13. Sin búsqueda.
- **B2 — `X_A` (ajustado en MN):** el mejor de un ajuste en 147 M con presupuesto IGUAL para los tres:
  - episodios de ajuste: 120 fijos y pareados en todas las evaluaciones, celdas como el estudio en proporción 36/36/24/24
    (heterogéneo 147 010 000 + k, extremos 147 110 000 + k, iguales 147 210 000 + k, GUI ×4 extremos 147 310 000 + k);
  - criterio (mayor es mejor): Q = exito_real − 10·max(0, c − 0.005), c = fracción de episodios con contacto;
  - 36 evaluaciones por método: 3 puntos semilla + 5 de hipercubo latino + 28 de optimización bayesiana (GP Matérn 5/2 + EI, la
    implementación de `comparadores/ajuste.py`, copiada; semillas fijas 13001/13002/13003). Semillas: literal, X_P y, para ORCA/AVOCADO,
    la configuración de MAYOR éxito de `comparadores/resultados/ajuste.json` (r = 0.2301); para BB-PSO, su _R;
  - espacios: ORCA: T ∈ [0.35, 2.0], ε_max ∈ [0.03, 0.12], r ∈ [0.15, 0.2301], τ ∈ [1, 6], τ_obst ∈ [0.5, 6]. AVOCADO: los mismos + a ∈
    [0.3, 3], κ ∈ [1, 20], ε ∈ [0.5, 6], δ ∈ [0.1, 0.9]. BB-PSO: T_nh ∈ [0.35, 2.0], ε_max ∈ [0.03, 0.12], r ∈ [0.15, 0.2301], d_safe ∈
    [0.5, 2.1], α ∈ [1, 3], β ∈ [3, 9], T_h ∈ [1.5, 3]; n_iter, |RV|, ip, O_moviles y cota los literales;
  - elección: máximo Q; empate ⇒ menos contactos ⇒ menor índice. La elección se congela (hash del JSON) antes de 149 M.

**Compuerta G-130 (antes de 147 M):** el camino nuevo con la configuración literal y r = 0.2301 debe reproducir EXACTAMENTE `ORCA|MN` y
`BBPSO|MN` de `sim_148_primarios.json` (exito_real, contacto, T_llegada) en 8 y 4 semillas (2 y 1 por celda). Si falla, no se corre.

**Evaluación confirmatoria única en 149 M (reserva, nunca usada):** celdas y n del estudio 148 M (600/600/400/400 = 2000 por brazo,
149 000 000 + desplazamientos 0 / 100 000 / 200 000 / 300 000), episodios pareados. Brazos (todos MN): V15a, B1, ORCA, AVOCADO, BBPSO
(literales: réplica de 148 M), ORCA_P, AVOCADO_P, BBPSO_P, ORCA_A, AVOCADO_A, BBPSO_A.
- **Primarias (3):** V15a|MN − X_A|MN, X ∈ {ORCA, AVOCADO, BBPSO}. Regla de 148 M: «supera» = IC 97.5 % de Δexito_real con límite
  inferior > 0 (bootstrap pareado estratificado por celda, 4000 réplicas, Holm a α = 0.025 sobre 3) Y límite superior de Δcontactos
  ≤ +0.5 pp (Newcombe pareado, Bonferroni α/3).
- **Escalera de lectura (por método, sobre la estimación puntual de Δ_A = V15a − X_A):** Δ_A ≥ +15 pp ⇒ «la ventaja propia de N13 se
  sostiene frente al comparador ajustado»; +5 ≤ Δ_A < +15 ⇒ «ventaja parcial: parte de la brecha de 148 M era adaptación a la
  plataforma»; Δ_A < +5 pp ⇒ «la brecha de 148 M era sobre todo adaptación a la plataforma». Se informa con su IC.
- **Secundarias (descriptivas, IC 97.5 %):** V15a − X_P; V15a − X (réplica); X_A − X y X_P − X (ganancia de la adaptación); B1 − X_A;
  por número de robots y celda (R9). Si X_P supera a X_A en 149 M, se informa ambos; la primaria sigue siendo X_A (fijada antes) y el
  «mejor de los dos» se marca como selección sobre el banco de evaluación.
- Declarado de antemano: N13/V15a NO se reajustan en MN (llevan el desarrollo V13–V15); el ajuste B2 tiene 36×120 episodios, mucho
  menos que el desarrollo de N13 — una cota inferior del comparador bien ajustado, no su óptimo. Sólo MN (no M15 ni M0).
- Sin análisis no prerregistrado salvo los que se declaren aquí antes de correrlos. Fallos y errores se informan como ocurran.

**§130, nota de ejecución (2026-12-08 ~12:20).** G-130 PASÓ (ORCA|MN 8/8 y BBPSO|MN 4/4 idénticos a 148 M en exito_real, contacto,
T_llegada, llego_real). Primer arranque del ajuste: KeyError mío (inicialización de R['AVOCADO'] cortocircuitada por `any`) antes de
guardar ninguna evaluación; corregido (sólo esa línea) y relanzado ~12:22; `codigo_sha256` del JSON = b12.py actual. b12.py NO se edita
más mientras corre (A8). Rondas 0 y 1 ya vistas (literal y X_P) al escribir la enmienda siguiente.

**§130, enmienda 1 — respuesta a la auditoría Opus del diseño (2026-12-08 ~12:35; veredicto APROBADO-CONDICIONADO; nada obliga a
reiniciar el ajuste; todo se declara ANTES de 149 M).** Nombres: el estudio B1 se llama ahora «B-P» (brazos X_P) y B2 «B-A» (X_A), para no
chocar con el brazo B1 = N13 sin regla (A12).
- **A1 (redacción):** con el perfil v15 el radio ORCA de N13 es Rc(α) = 0.37 + 0.165·α (α = 0.75 − 0.5σ): 0.41–0.49 m, 0.4525 con
  σ = 0.5; M_ORCA no se usa. «0.46» = radio efectivo de N13 con σ = 0.5. Se retira «ε_max = M_ORCA/2».
- **A2 (aceptado):** X_P es una traducción PARCIAL (sólo seguimiento T y radio de par; N13 además no tiene P_AHV, usa horizonte móvil
  τ_d(α) 3.0–6.4 s, TAU_S 0.75 frente a estructura, pistas quietas como duras a 0.385 m y crucero v_max·(1 − 0.15α)). Brazo secundario
  nuevo **X_PH** (ORCA, AVOCADO): X_P + horizontes de N13 con σ = 0.5 (τ = 4.7, τ_obst = 0.75). BB-PSO no tiene análogo (declarado). B-A
  cubre estos valores en su espacio.
- **A3 (aceptado, opción a):** C1/C2 son adaptación a la plataforma que viaja con N13 en MN. Brazos secundarios nuevos en 149 M:
  **B1s|MN** (N13 sin RL y SIN envoltura C1/C2) y **X_Ae|MN** (X_A CON la envoltura C1/C2, `CapasNeutras(envoltura_n13=True)`; la
  envoltura no lee el estado del planificador). Secundarias: V15a − X_Ae, B1s − X_A, B1 − B1s, X_Ae − X_A.
- **A4 (aclaración de la regla):** la decisión de las primarias es Holm (α = 0.025, m = 3) sobre p unilateral = (#{Δ* ≤ 0} + 1)/(B + 1)
  del bootstrap pareado estratificado por celda (B = 4000, semilla 129); el IC 97.5 % bilateral es descriptivo. Contactos: Newcombe con
  z de α/3, margen 0.5 pp; «supera» = ambas.
- **A5 (aceptado):** secundaria f_X = (X_A − X)/(V15a − X) en 149 M (razón de medias pareadas, IC bootstrap estratificado). Si el IC de
  Δ_A cruza un umbral de la escalera se informa «entre escalones». Escalón C reformulado: «la brecha de 148 M se debía sobre todo a la
  configuración de los comparadores (plataforma + parámetros) en este marco».
- **A6 (aceptado, dos etapas):** tras las 36 evaluaciones, el top-3 por Q de cada método (elegibles, ver A7) se re-evalúa en 500
  episodios NUEVOS de 147 M (147 040 000 + k ×150, 147 140 000 + k ×150, 147 240 000 + k ×100, 147 340 000 + k ×100 GUI ×4); X_A = máximo
  Q en esa segunda etapa (empate: menos contactos, luego mejor Q de la etapa 1). Sólo puede favorecer a los comparadores.
- **A7:** una evaluación con errores > 0 no es elegible (ni en etapa 1 ni 2). En 149 M se informan errores por brazo; si los hay en un
  brazo primario, sensibilidad contando el error como fracaso.
- **A8:** enmiendas en módulo nuevo `post148/b12_enm.py` (importa b12 sin cambiarlo). Antes de 149 M se anotan aquí los sha256 de
  `b12_ajuste_147.json`, del JSON de la etapa 2, las configuraciones elegidas y los sha256 de b12.py, b12_enm.py y analizar_b12.py; la
  evaluación aborta si un JSON de 149 M existente tiene otros hashes.
- **A9 (compuerta G-130b, tras el ajuste y antes de 149 M):** ORCA|MN, AVOCADO|MN, BBPSO|MN por `sim_marco` en las 120 semillas del
  ajuste deben reproducir EXACTAMENTE evals[0] (exito_real, contacto, T_restringido), y X_P por la ruta de 149 M (configuración en el
  inicializador) evals[1]. Si falla, no se corre 149 M.
- **A10–A13 (declarados):** la tercera semilla de BB-PSO es su _R con |RV| = 50 (literal), no 30. Dimensiones 5/9/7 con 36 evaluaciones y
  GP de longitud fija: en AVOCADO la búsqueda es casi aleatoria; BB-PSO tiene sus literales en el borde (d_safe, T_h). Si un valor
  elegido queda a < 2 % de un borde se informa «óptimo en frontera ⇒ cota inferior» y NO se amplía el espacio. 147 M pasa de «no elige
  nada» (§129) a banco de AJUSTE de §130. Con 120 episodios el umbral 0.005 de Q está bajo la resolución: un contacto cuesta 3.3 pp y
  dos 11.7 pp.
- Brazos de 149 M tras la enmienda (todos MN, 2000 episodios): V15a, B1, B1s, ORCA, AVOCADO, BBPSO, ORCA_P, AVOCADO_P, BBPSO_P,
  ORCA_PH, AVOCADO_PH, ORCA_A, AVOCADO_A, BBPSO_A, ORCA_Ae, AVOCADO_Ae, BBPSO_Ae. Primarias sin cambio (V15a − X_A, 3).

**§130, congelado ANTES de 149 M (2026-12-08 14:27).** Ajuste 147 M terminado: 36 evaluaciones por método, 0 errores. Mejor Q de la
etapa 1 (120 episodios): ORCA 0.767, AVOCADO 0.725, BB-PSO 0.725 (todas con 0 contactos). Etapa 2 (A6, 500 episodios nuevos de 147 M):
- ORCA: candidatos i = 22 / 8 / 33 ⇒ Q2 0.692 / 0.660 / 0.652 ⇒ **ORCA_A = i22** (T 1.351, ε_max 0.107, r 0.177, τ 5.25, τ_obst 1.87).
- AVOCADO: i = 24 / 32 / 34 ⇒ 0.656 / 0.666 / 0.670 ⇒ **AVOCADO_A = i34** (T 1.764, ε_max 0.112, r 0.220, τ 3.31, τ_obst 3.58, a 1.13,
  κ 8.19, ε 4.60, δ 0.527).
- BB-PSO: i = 21 / 30 / 12 ⇒ 0.704 / 0.724 / 0.692 ⇒ **BBPSO_A = i30** (T_nh 0.670, ε_max 0.099, r 0.171, d_safe 0.802, α 2.61, β 6.26,
  T_h 2.24).
- Ninguno en frontera (< 2 %).
Lectura de desarrollo, NO inferencia: en 147 M las configuraciones literales daban 0.28 / 0.29 / 0.51 y X_P 0.17 / 0.18 / 0.20 (la
traducción parcial de plataforma EMPEORA; el ajuste completo sube mucho). G-130b PASÓ: ORCA, AVOCADO y BBPSO por sim_marco y sus X_P por
la ruta de 149 M reproducen exactamente evals[0] y evals[1].
Huellas (sha256, rutas relativas a despliegue_marco/):
```
1af01cd9ff376320bb8afa1a9928f6d52ad76ae78580d6eeaaa2ceb94aaf0ccb  resultados/b12_ajuste_147.json
f59a9da5c08d69832163c888af632f0fd9fe457969dc2b266aa92b465dff2b22  resultados/b12_etapa2_147.json
b1262c12407aae145fd252ea73d45d6235b0ede2d10114a435788ea4d1ba37f5  post148/b12.py
04dc7f3f2bb5a552b36af54de1d6d4573e1f36cd15ae77b57919ef0ccd7aa0a6  post148/b12_enm.py
6d0b809410c621245b7281af1ae9ee105d6681347ac14b72375aca2f9766845f  post148/analizar_b12.py
```
Se lanza ahora la evaluación única en 149 M con los 17 brazos de la enmienda 1.

**§130, RESULTADOS 149 M (2026-12-08, evaluación terminada ~17:40; anotado ANTES de interpretar).** 17 brazos × 2000 episodios, 0
errores en todos (A7 no aplica). Huellas del JSON = las congeladas arriba (verificado con sha256sum). Salida literal de
`analizar_b12`: `resultados/sim_149_b12.analisis.out` / `.analisis.json`.
- exito_real por brazo: V15a 0.747, B1 0.751, B1s 0.757; literales ORCA 0.368, AVOCADO 0.367, BBPSO 0.537 (réplica de 148 M: 0.37 /
  0.37 / 0.53 aprox.); X_P 0.219 / 0.226 / 0.242; X_PH 0.272 / 0.269; **X_A 0.688 / 0.671 / 0.695**; X_Ae 0.655 / 0.623 / 0.545.
  Contactos ≤ 0.05 % en todos salvo X_P (0.3 / 0.3 / 1.3 %).
- **Primarias (Holm α 0.025, m = 3; Newcombe α/3, margen 0.5 pp):**
  - V15a − ORCA_A = +0.059 [+0.035, +0.085], p_Holm 0.0007, Δc +0.05 pp [−0.24, +0.38] ⇒ SUPERA; entre escalones (B por punto).
  - V15a − AVOCADO_A = +0.076 [+0.051, +0.102], p_Holm 0.0007, Δc +0.05 pp [−0.24, +0.38] ⇒ SUPERA; escalón B.
  - V15a − BBPSO_A = +0.052 [+0.027, +0.076], p_Holm 0.0007, Δc 0.00 pp [−0.33, +0.33] ⇒ SUPERA; entre escalones (B por punto).
- f_X = (X_A − X)/(V15a − X): ORCA 0.84 [0.79, 0.90], AVOCADO 0.80 [0.74, 0.86], BBPSO 0.75 [0.65, 0.86].
- Secundarias: B1s − X_A +7.0 / +8.6 / +6.2 pp (IC inferiores > 0); V15a − B1 −0.4 [−2.5, +1.6]; B1 − B1s −0.5 [−2.5, +1.5];
  X_Ae − X_A −3.2 / −4.9 / −14.9 pp; X_P − X −14.9 / −14.1 / −29.5 pp; V15a − X_PH +47.5 / +47.8 pp. ΔT restringido V15a − X_A −11.2 …
  −8.2 s (ver tabla).
- Por N (V15a − X_A, medias sin IC en la salida del script): ORCA N2 +0.8, N3 −1.6, N4 +10.2, GUI×4 +20.3; AVOCADO +3.4 / +3.6 / +6.6 /
  +21.0; BBPSO +2.3 / +1.4 / +9.4 / +11.0 pp.
- **Declarado antes de calcularlo:** el prerregistro pide «por número de robots y celda» con IC 97.5 %; el script sólo dio medias por N.
  Completo esa secundaria (IC bootstrap pareado, 4000 réplicas, semilla 130, por N y por celda, para V15a − X_A y V15a − X) en
  `post148/porN_ic.py`, descriptivo. No se añade ningún otro análisis antes de la auditoría.

**§130, auditoría Opus de los resultados (2026-12-08 ~18:30): APROBADO-CONDICIONADO, nada bloqueante.** Recalculó desde el JSON las
primarias, f_X, B1s − X_A, X_Ae − X_A, la tabla por N y la tabla por brazo; todo coincide. Hashes, bancos y aislamiento entre brazos en
el pool verificados. Condiciones 1–7 (redacción e interpretación) y recomendaciones 8–13 aplicadas en `REPORTE_B12_149.md`. Lo principal:
la conclusión se enuncia con el escalón B prerregistrado, no con la frase del C; «con 2–3 robots no se distingue» pasa a «diferencia
pequeña, sin corrección por multiplicidad»; «la envoltura no es portable» se acota a «añadida sin reajuste»; se añade la limitación de
ventaja local (N13 y la GUI ×4 se calibraron en este simulador).
- **Errata del bloque RESULTADOS (no se edita, se corrige aquí):**
  - «ΔT restringido V15a − X_A −11.2 … −8.2 s» eran los valores de B1 − X_A. Los de V15a − X_A son −12.0 [−13.0, −11.0], −13.8
    [−14.7, −12.8] y −9.1 [−9.7, −8.4] s (IC calculados por el auditor).
  - La evaluación terminó ~18:09 (mtime del JSON), no ~17:40.
  - Las horas de la nota de ejecución y de la enmienda son aproximadas: los mtimes de b12.py (12:01) y de b12_enm.py y analizar_b12.py
    (12:09) no cuadran con lo anotado. Los hashes del congelado certifican el código que corrió.
- **Declaración sobre `porN_ic.py`:** se escribió DESPUÉS de ver las medias por N de `analizar_b12`. Además de lo declarado, calcula
  B1s − X_A por N y celda y el éxito por N de cada brazo. Esto es descriptivo y NO prerregistrado; en el reporte va marcado así.
- **Cálculos del auditor (descriptivos, no prerregistrados), citados en el reporte con esa etiqueta:**
  - Δ en celdas mezcla: +2.4 [−0.1, +4.9], +4.3 [+1.6, +6.9] y +3.8 [+1.1, +6.4] pp.
  - P_ok V15a − B1: +10.8 pp [+8.2, +13.4].

**§130, corrección (2026-12-09):** el reporte (y la primera versión publicada) decían que la escena física es de 2 robots. Es el
intercambio diagonal ×4 (`DIA_MARCO.md`), así que la referencia de simulación es la celda GUI ×4: V15a − X_A +20.3 / +21.0 / +11.0 pp.
Corregido en `REPORTE_B12_149.md` y en el artifact (CW27YHrWwX5ECARuk9m8Ey). El error es mío; la auditoría no lo detectó. Ningún
número del estudio cambia.

**§130, preparación física 1/3 (2026-12-09): ruta a bordo de los comparadores ajustados.** El usuario pidió preparar «1 de los 3» pasos
de laptop. Hecho: ORCA_A / AVOCADO_A / BBPSO_A a bordo, SIN tocar archivos congelados. Todo está en `despliegue_marco/post148/`:
- `abordo_b12.py`: registra los X_A en marco/controlador_marco congelados; mismo kw y PRr que b12.py; conf desde la etapa 2 congelada.
- `conf_abordo_b12.json` y `manifiesto_b12.json` (se comprueban a bordo).
- `abordo_b12.sh`, `lanzar_b12.py`, `corrida_b12.py`, `sincronizar_b12.sh`, `humo_tcp_b12.py`.
- Guía: `GUIA_FISICO_B12.md`.

**Compuerta `paridad_b12` (con el archivo final): OK.**
- P1: kw y radio idénticos a b12.
- P2: núcleo a bordo ↔ simulación con |Δu| = 0 en 6 episodios.
- P3: reproduce exactamente 24 episodios guardados de 149 M (2 por celda × 3 brazos).
- Las llegadas del núcleo difieren de las del entorno en el último robot. Es igual con los brazos literales congelados (ORCA, BBPSO y B1
  en la semilla 147 900 000): es del arnés, no de la ruta.

**HUMO TCP OK con BBPSO_A y ORCA_A.** El registro lleva el evento `b12` con la conf y `marco.planificador` = nombre real.

**Nota sobre el manifiesto:** `despliegue_marco/manifiesto_marco.json` estaba desfasado. Era anterior a `figuras_marco.py`, que no está
en el lazo. Lo regeneré con `manifiesto_marco.py`, igual que hace `sincronizar_marco.sh` en cada sincronización; el anterior se guardó en
el scratchpad. No es un .py congelado.

Hashes:
```
1e8161da4aa34fda812e3ffbbf26a7f7d405da0da84a3da1604933784a969b99  abordo_b12.py
f9f58c14a3b4cc3a83c2eeff06a805a54e476f307f1dc1319d32e7210b04194b  conf_abordo_b12.json
29c71ef7569fd8169b68f55cb47715dea09eb76485ff2cb97e0474be2268eb38  paridad_b12.py
8cc9d17eefafdfe2fb0aff51cbd3126b189388f28e122366cc27509fa19bc6e9  abordo_b12.sh
bc41c6f5cfa28f7465aefbb3b7d56b1df489c058017f3779a00ac86c727d5767  lanzar_b12.py
505e157f382d7047179b9c916b39e1f653a0456d7e989465ad6bb8322c3177b2  corrida_b12.py
71f48ee05ed0f1fcf97b87620d1918f545df51e6ed651e9175a2834092b5c597  sincronizar_b12.sh
6b4f4b7bbf2cd19f8b1a5c609059bfc3d10509484f4c1aad51a76cde6959bb5e  humo_tcp_b12.py
```

Faltan: B5 (predicción de la escena exacta), el prerregistro físico (script con hash, ABBA sorteado) y, en los robots, r4 y G4.

<a id="s131"></a>

## §131 — Corridas físicas del paquete 2 con el comparador ajustado: predicción B5 de la escena exacta y PRERREGISTRO físico (Claude, 2026-12-09; antes de simular B5, de escribir el script de análisis y de ir a la arena)

**Pedido del usuario (2026-12-09):** «ahora prepara la predicción B5 de la escena y el preregistro fisico». Base: la revisión de comité
(R12, `REVISION_METODOLOGIA_148.md`), §130 (el comparador justo es X_A) y la ruta a bordo de los X_A (§130, preparación física 1/3).

### Parte 1 — B5: predicción en simulación de la escena exacta (se fija antes de correrla)

- **Escena** = la de `DIA_MARCO.md` §4: intercambio diagonal ×4, planes `comparadores/plan_comparacion_{ida,regreso}.json`, σ por robot
  1 / 0.67 / 0.33 / 0, v_max 0.20, T_max 90 s. Entorno v15 sin modificar, marco MN, misma sustitución que §129/§130
  (`sim_marco.sustituir`), X_A por `post148/abordo_b12.instalar()` (la ruta a bordo, idéntica a b12 por `paridad_b12`).
- **Arena:** paredes en los extremos del mapa de los robots (`arena_loc/mapa_arena_20261119b.npz`, nota «sin cajas abajo, tablas
  diagonales en las esquinas»): x ∈ [−2.02, 2.07], y ∈ [−2.04, 2.13]. Las 4 tablas diagonales son segmentos ajustados por SVD a los
  puntos del mapa en cada esquina, redondeados a cm:
  - (−1.95, −0.93)–(−1.00, −2.03);
  - (1.02, −2.04)–(2.01, −1.00);
  - (1.19, 1.93)–(2.01, 1.00);
  - (−2.07, 1.15)–(−1.01, 1.91).
  Sin cajas ni robots quietos.
- **Salidas:** la esquina (±1.1, ±1.1) de `corrida.salidas(sentido)`, con perturbación uniforme dentro de la tolerancia del chequeo de
  salida: posición uniforme en un disco de 0.10 m y rumbo = hacia el centro + U(−20°, +20°). Es conservador: ensancha las bandas.
- **Brazos:** V15a|MN y BBPSO_A|MN (par de la serie), ORCA_A|MN (opcional). **n** = 300 episodios por brazo y sentido. Semillas del
  banco nuevo 150 M: 150 000 000 + k (ida) y 150 100 000 + k (regreso), pareadas entre brazos. 150 M no lo usa ningún otro estudio.
- **Medidas por episodio (análogas a las físicas):**
  - **M1** = número de robots (0–4) a ≤ 0.25 m de su meta VERDADERA al final;
  - **M2** = mediana sobre los 4 robots de la fracción de ticks propios, antes de su llegada declarada, con mando enviado |v| < 0.02 y
    |ω| ≥ 0.2;
  - **M4** = tiempos de llegada;
  - **M3** = contacto (huella del entorno v15) y distancia mínima entre centros.
- **Bandas al 95 %:**
  - M2: percentiles 2.5–97.5 por brazo y sentido.
  - M1 (discreta): el menor intervalo de valores consecutivos con probabilidad ≥ 0.95; se informa además la distribución completa.
- **Lectura fijada:** si las bandas de M2 de V15a y BBPSO_A no se solapan en ninguno de los dos sentidos, el físico puede mostrar la
  diferencia de mecanismo. Si se solapan, se declara que no puede. M1 sólo se usa para calificar corridas, nunca para comparar brazos.
- **Compuertas:** integridad v15 y comparadores (`sim_marco.integridad`), manifiesto b12, 0 errores.
- **Limitaciones declaradas:**
  - fantasmas, retardos y la planta física no están modelados más allá del entorno v15;
  - la arena es la del mapa, no medida aparte;
  - B5 no se re-ejecuta tras ver corridas físicas.

### Parte 2 — Prerregistro físico (antes de ir a la arena)

- **Brazos y ruta:** V15a|MN y BBPSO_A|MN, ambos por `post148/corrida_b12` (la misma ruta a bordo), plan congelado, 90 s.
  `GUIA_FISICO_B12.md`.
- **Orden ABBA**, con el brazo que abre sorteado con `numpy.random.default_rng(20261209).choice(['V15a|MN', 'BBPSO_A|MN'])`. El sorteo
  da **A = V15a|MN** (ejecutado al escribir esto; es determinista). Orden:
  1. V15a|MN ida;
  2. BBPSO_A|MN ida;
  3. BBPSO_A|MN regreso;
  4. V15a|MN regreso.
  Si sólo caben 2 corridas, son la 1 y la 2. ORCA_A|MN sólo después de las 4 (ida y regreso), descriptivo.
- **Iguales entre brazos:** asignación robot↔esquina por sentido (planes), σ, mapa `mapa_arena_20261119b.npz`, v_max 0.20, umbral de
  batería de la sesión, `--sin-bloqueos` (por omisión).
- **Métricas por robot y corrida**, calculadas con `post148/analizar_fisico_b12.py` (su sha256 se anota aquí ANTES de la primera
  corrida). Reusa sin modificarlo `comparadores/analisis_serie_20261127.analizar`:
  - **M1:** robots a ≤ 0.25 m de su meta según OptiTrack al final.
  - **M2:** fracción de ticks ARMADO antes de LLEGO con `enviado` |v| < 0.02 y |ω| ≥ 0.2; por corrida, la mediana sobre robots.
  - **M3:** contacto entre huellas (exacta, ≤ −0.03 m contacto, |h| ≤ 0.03 dudoso), contacto con estructura y holgura mínima.
  - **M4:** tiempo de llegada (OT ≤ 0.15 m desde el primer movimiento propio).
  - **M5:** del evento `marco_fin`: `cero_por_edad`/`ticks_enviados`, `ciclos_lentos`/`ticks_enviados`, dt p95 de `marco_tick`.
- **Calificación de cada corrida:** «consistente» si M1 y M2 de la corrida caen dentro de las bandas B5 de su brazo y sentido;
  «discrepante» si alguna cae fuera (se dice cuál).
- **Validez (si falla, la corrida es inválida):**
  - los 4 robots arman a < 2 s entre sí;
  - no aparece «NO ARRANCA» (ni «NO ARRANCA (b12)») en ningún `.out`;
  - `cero_por_edad` ≤ 2 % en cada robot;
  - las poses iniciales del lanzador cumplen el chequeo de salida (≤ 0.10 m, ± 20°). Se recalcula desde el evento `arranque`; no
    vale `--forzar`.
  Una corrida inválida se repite como máximo una vez, con el mismo brazo y sentido, y se informa. Un ALTO del operador por seguridad
  cuenta como corrida válida y fallida. Se informan todas las corridas; ninguna se repite para sustituir un fracaso.
- **Precondiciones (si una falla, la serie no se corre):**
  - **r4:** con el relevo en marcha, mando (0.09, ±1.05) durante 3 s en cada sentido. Pasa si la odometría da |ω| medio ≥ 0.7 rad/s
    en los últimos 2 s de cada uno.
  - **G4:** en la pasada `--precalentar` de BBPSO_A|MN, `ciclos_lentos`/`ticks_enviados` < 5 % en cada robot.
  - Hashes de `analizar_fisico_b12.py`, de la salida B5 y de los archivos de la ruta a bordo, anotados aquí.
- **Qué se puede afirmar:** sólo demostración. Todos los brazos corren a bordo con el mismo marco, y el mecanismo (M2) es o no
  consistente con la simulación. La comparación de métodos viene de §130 (simulación). Con 2–4 corridas no se infiere éxito ni
  seguridad: 0 contactos en 4 corridas deja una cota superior al 95 % de ≈ 53 % por corrida.

**§131, enmienda 1 (2026-12-09, antes de correr B5; la única ejecución fue una prueba de humo que falló en la construcción del episodio,
sin simular nada):** el entorno v15 sólo acepta semillas de 140–149 M (`semilla_valida`), así que el banco 150 M no es posible. Se usan
sub-rangos de 149 M que ningún estudio usó: §130 llegó hasta 149 300 399.
- ida: 149 500 000 + k;
- regreso: 149 600 000 + k.
La escena es fija, así que la semilla sólo cambia la planta, el LIDAR y la perturbación de la salida. Salida:
`resultados/b5_escena_149.json`.

**§131, RESULTADO B5 (2026-12-09 ~16:05; 300 episodios por brazo y sentido, 0 errores; `resultados/b5_escena_149.json` / `.out`).**
Bandas al 95 %:

| brazo, sentido | M1: banda (prob) y pmf de 0–4 | M2: banda [mediana] | éxito real | T llegada mediana |
|---|---|---|---|---|
| V15a ida | [3, 4] (0.957); .000/.003/.040/.243/.713 | [0.028, 0.149] [0.072] | 0.71 | 39.0 s |
| V15a regreso | [3, 4] (0.953); .000/.007/.040/.207/.747 | [0.027, 0.154] [0.071] | 0.75 | 39.1 s |
| BBPSO_A ida | [2, 4] (0.990); .007/.003/.043/.300/.647 | [0.059, 0.255] [0.149] | 0.62 | 48.8 s |
| BBPSO_A regreso | [2, 4] (0.987); .000/.013/.050/.257/.680 | [0.074, 0.263] [0.145] | 0.69 | 49.6 s |
| ORCA_A ida | [0, 4] (1.000); .130/.010/.057/.250/.553 | [0.059, 0.304] [0.155] | 0.55 | 56.4 s |
| ORCA_A regreso | [0, 4] (1.000); .147/.027/.053/.233/.540 | [0.059, 0.294] [0.159] | 0.53 | 55.7 s |

0 contactos en todos los brazos. La distancia mínima entre centros tiene mediana de 0.48–0.52 m.

**Lectura fijada en la parte 1:** las bandas de M2 de V15a y BBPSO_A **se SOLAPAN** en los dos sentidos
([0.028, 0.149] frente a [0.059, 0.255] en ida; [0.027, 0.154] frente a [0.074, 0.263] en regreso).
- Por tanto, **el físico NO puede mostrar la diferencia de mecanismo corrida a corrida.**
- Sólo puede mostrar que ambos brazos corren a bordo con el mismo marco y si cada corrida es consistente con su propia predicción.
- Las medianas de M2 sí difieren (0.07 frente a 0.15), pero eso no es criterio prerregistrado y no se usa.

**Prueba del script de análisis** con dos corridas reales del 2026-11-27 (ser_BBPSOL_1, ser_ORCAL_1; otro controlador). Corre
completo y las marca inválidas por lo esperado: sin eventos marco y r2 armó tarde en la primera. La salida de prueba quedó en
`resultados/fisico_b12/sesion_20261127/` y no es parte del estudio.

**Hashes congelados antes de la primera corrida física** (rutas relativas a despliegue_marco/):
```
d7f5b1e10ba8eff90abfdee355073e85da3dabff407c61d5a6f0881e026b031a  post148/analizar_fisico_b12.py
3c36661a3c9c3286abdf9811794b279b724331e9bfd54700f7d5b3e4aa35afa7  post148/b5_escena.py
61641ea6575747395eb0e256de5e37433b200de2f448835171631edf45f40e7b  resultados/b5_escena_149.json
1e8161da4aa34fda812e3ffbbf26a7f7d405da0da84a3da1604933784a969b99  post148/abordo_b12.py
f9f58c14a3b4cc3a83c2eeff06a805a54e476f307f1dc1319d32e7210b04194b  post148/conf_abordo_b12.json
5ae19a1e6b5c6d63d8d682663b9c356805301d0f2cda92abdf86679f2017f73e  post148/manifiesto_b12.json
505e157f382d7047179b9c916b39e1f653a0456d7e989465ad6bb8322c3177b2  post148/corrida_b12.py
bc41c6f5cfa28f7465aefbb3b7d56b1df489c058017f3779a00ac86c727d5767  post148/lanzar_b12.py
8cc9d17eefafdfe2fb0aff51cbd3126b189388f28e122366cc27509fa19bc6e9  post148/abordo_b12.sh
71f48ee05ed0f1fcf97b87620d1918f545df51e6ed651e9175a2834092b5c597  post148/sincronizar_b12.sh
```

**§131, enmienda 2 — respuesta a la auditoría Opus del prerregistro (2026-12-09 ~17:00; APROBADO-CONDICIONADO, 1 bloqueante; antes
de cualquier corrida física; B5 no se re-ejecuta).** La auditoría recalculó las bandas, el solape, el sorteo, las semillas y los hashes,
y todo coincide.

1. **(Bloqueante, corregido.)** G4 no podía pasar: con `--solo-observar` el robot no arma y `ticks_enviados` = 0. Ahora
   **G4 = ciclos_lentos / número de registros `tick` de la pasada --precalentar < 5 %** en cada robot. Probado con un registro en
   modo observar del mundo falso: 0/60, G4 OK. Además, en cada corrida real se informa `ciclos_lentos/ticks_enviados`. Si en BBPSO_A
   supera el 5 %, la corrida se marca «G4 no se sostiene en marcha»; es descriptivo y no invalida.
2. **r4 con script.** `post148/prueba_r4.py` reusa sin modificarlo `despliegue_v14/prueba_frenado.py --tipo giro`. Envuelve el cliente
   del relevo para mandar (0.09, ±1.05) 3 s y pasa si la odometría da |ω| ≥ 0.7 rad/s en los últimos 2 s.
   - Probado contra el mundo falso y el relevo real del humo TCP: publica (0.09, ±1.05), |ω| 1.05, PASA en los dos signos.
   - Se evalúa en el robot 4; en los otros tres es informativo. Sin su salida PASA no se corre la serie.
   - Se sincroniza con `sincronizar_b12.sh`.
3. **Nivel conjunto.** Bajo B5, cada corrida es consistente con probabilidad 0.91–0.94; al menos una discrepante en 4 corridas tiene
   probabilidad ≈ 0.26 aunque la simulación sea exacta. Una discrepancia aislada no refuta la predicción.
4. **M1 por regla de cola**, en lugar de la banda discreta, que era inestable por Monte Carlo: **M1 discrepante si P_B5(M1 ≤ m_obs) <
   0.025.** P(M1 ≤ 2) = 0.043 / 0.047 / 0.053 / 0.063 (V ida, V regreso, B ida, B regreso), así que M1 = 2 es consistente en todos y
   M1 ≤ 1 discrepante en todos. Se informa siempre P_B5(M1 ≤ m_obs).
5. **Redacción.** La perturbación de salida ensancha las bandas. Es conservadora para afirmar diferencias y permisiva para calificar una
   corrida como consistente. Se informa el desplazamiento real de salida de cada corrida (chequeo_salida).
6. **Lectura de M2.** Con la regla de bandas, el físico no puede mostrar la diferencia de mecanismo. Como descriptivo prerregistrado se
   informa si M2(V15a) < M2(BBPSO_A) en cada sentido (primera corrida válida de cada brazo). Bajo B5 eso ocurre en ambos sentidos con
   P = 0.83, frente a 0.25 sin diferencia. No es una prueba: son 2 pares y la brecha simulación-realidad no está modelada.
7. **Validez ampliada:**
   - todos los robots con registro a bordo;
   - `hashes_b12` del evento `b12` iguales a `manifiesto_b12.json`;
   - la repetición de una corrida inválida va inmediatamente, antes de la siguiente del orden ABBA.
8. **Igualdad entre brazos:**
   - tensión de cada robot anotada antes de cada corrida, con un mínimo fijado antes de la sesión; si un robot cae por debajo, se cambia
     su batería antes de la corrida siguiente, sea cual sea el brazo;
   - **ALTO del operador sólo** si hay contacto inminente (< 5 cm a ojo) entre robots o con estructura, o si un robot sale de la arena;
     el motivo se anota;
   - mismo operador y mismos robots en las mismas esquinas por sentido; ABBA equilibra la deriva lineal (batería, temperatura);
   - antes de la serie, foto de la arena y residuo ICP del primer barrido; si las tablas cambiaron, B5 no aplica y se declara.
9. **M4** físico (desde el primer movimiento propio) y T de B5 (desde t = 0) tienen orígenes distintos y no se comparan.
10. **Cota de seguridad.** 0 contactos en 4 corridas deja una cota superior al 95 % de 53 % por corrida; con 2 corridas, de 78 %.

**Hashes congelados (sustituyen a la lista anterior).** Incluyen las dependencias que se usan sin modificar. Rutas relativas a
theory_sim/:
```
f7a43a62b405a3c3fbde0698b4ab8b6b4343e6177347a5b80b2c0f4735be4d48  despliegue_marco/post148/analizar_fisico_b12.py
e01f98fadea2e9862f71f080620bfacb9b214ab66ff52673ab8087ea07e725d6  despliegue_marco/post148/prueba_r4.py
c171c4dfe3cc33ab6eb10ffaaa5938197539a442063e86a85b28529c19228d56  despliegue_marco/post148/sincronizar_b12.sh
0313c47964fd06d2be3fbef5e0b264befbab0473264f9c3746f31a332ec3673c  despliegue_marco/post148/GUIA_FISICO_B12.md
3c36661a3c9c3286abdf9811794b279b724331e9bfd54700f7d5b3e4aa35afa7  despliegue_marco/post148/b5_escena.py
61641ea6575747395eb0e256de5e37433b200de2f448835171631edf45f40e7b  despliegue_marco/resultados/b5_escena_149.json
1e8161da4aa34fda812e3ffbbf26a7f7d405da0da84a3da1604933784a969b99  despliegue_marco/post148/abordo_b12.py
f9f58c14a3b4cc3a83c2eeff06a805a54e476f307f1dc1319d32e7210b04194b  despliegue_marco/post148/conf_abordo_b12.json
5ae19a1e6b5c6d63d8d682663b9c356805301d0f2cda92abdf86679f2017f73e  despliegue_marco/post148/manifiesto_b12.json
505e157f382d7047179b9c916b39e1f653a0456d7e989465ad6bb8322c3177b2  despliegue_marco/post148/corrida_b12.py
bc41c6f5cfa28f7465aefbb3b7d56b1df489c058017f3779a00ac86c727d5767  despliegue_marco/post148/lanzar_b12.py
8cc9d17eefafdfe2fb0aff51cbd3126b189388f28e122366cc27509fa19bc6e9  despliegue_marco/post148/abordo_b12.sh
29c71ef7569fd8169b68f55cb47715dea09eb76485ff2cb97e0474be2268eb38  despliegue_marco/post148/paridad_b12.py
8336dff9d335625d08ae3eb4d736b721ee308de66b0426fbcd67fa098244316d  comparadores/analisis_serie_20261127.py
6eeda993fca9e9fd4eef2458320005cba63529e6690983533bd9c6a4bf2f5c28  comparadores/analisis_fisico.py
51b5bcc134a7e56c70fc3b37160dfb0e3ffe820159f91ff0358adf7f52f9eea1  comparadores/corrida.py
965115ad479d9e3e19629c2c04bbb98907c1a1f0d2ef46edf35e9c89f9da4e73  comparadores/plan_comparacion_ida.json
9174aa61f8ddb8fd4a9e8a362592f22f324017d02e611dea63a417c4e0331e78  comparadores/plan_comparacion_regreso.json
7f20ba5dacbaa9ff34cb8989d184ceedb39b3e9f37053377883dcd14a6b9b80d  arena_loc/mapa_arena_20261119b.npz
a7ad053a23b2ba1b6290b91d3424eba54f58a8d8df9c432a45548891fcc6377f  despliegue_marco/corrida_marco.py
af78fef9a2dff694cd9f9c0a15b5f4cd225d48eafdfd6c7dc8495c1f76666089  despliegue_marco/lanzar_abordo_marco.py
a8cbfae637ec0e9b09cd14fa72042800d7083b17240d8b54a14467fb8dbebf40  despliegue_marco/controlador_marco.py
d20c32a8f33dce529fe05525d5e36f87563fea638e38c64d331088b857440c4e  despliegue_v14/prueba_frenado.py
```

<a id="s132"></a>

## §132 — Serie física del paquete 2 con los CUATRO planificadores intercalados: DESVIACIÓN declarada del ABBA de §131 (Claude, 2026-12-10 19:05; antes de la primera corrida)

**Pedido del usuario (2026-12-10 ~19:00, robots ya en sus esquinas en la arena):** «empieza con las corridas del deployment 2, donde
vamos a probar v15, avocado, bbpso y nhorca. los 4, y que sean 1 y 1 y así sucesivamente. es la comparación física entre los modelos».

**Qué cambia respecto a §131 (desviación declarada, por decisión del usuario):**
- Brazos: `V15a|MN`, `AVOCADO_A|MN`, `BBPSO_A|MN`, `ORCA_A|MN` (comparadores AJUSTADOS de §130, marco neutro, misma ruta a bordo
  `post148/corrida_b12`). El ABBA V15a/BBPSO_A de 2 brazos queda sustituido; ORCA_A deja de ser «sólo después de las 4».
- Orden fijo por bloques en el orden que dio el usuario (sin sorteo): bloque 1 = V15a ida, AVOCADO_A regreso, BBPSO_A ida, ORCA_A
  regreso; bloque 2 = V15a regreso, AVOCADO_A ida, BBPSO_A regreso, ORCA_A ida. Así cada brazo tiene 1 ida + 1 regreso cada 2 bloques y
  el sentido no se confunde con el brazo. Si hay tiempo se repiten los bloques 1-2 en el mismo orden. Se para cuando el usuario diga.
- Todas las corridas con `--posicionar` (traslado + ajuste fino con OptiTrack); el chequeo de salida decide la validez de arranque.
- Las bandas B5 sólo existen para V15a y BBPSO_A; para AVOCADO_A y ORCA_A todo es descriptivo (M1, M2, huella mínima, contacto, tiempos).
  Con 1–2 corridas por brazo y sentido NO hay inferencia: es una comparación descriptiva/demostración (§130: con escena GUI ×4 la sim
  predice V15a − X_A ≈ +11…+21 pp; el físico no tiene potencia para verlo).

**Lo que NO cambia (§131 enmienda 2):** precondición r4 (`prueba_r4` PASA) y G4 antes de la serie; validez (registros a bordo de todos,
hashes b12 = manifiesto); una corrida inválida se repite una sola vez inmediatamente; ALTO del operador sólo por contacto inminente o
salida de arena y cuenta como válida-fallida; no se repiten fracasos; batería anotada si el usuario la da; mismo análisis
`analizar_fisico_b12` (hash congelado) más resumen por brazo.

**Estado de arranque (19:03):** relevos activos en r1–r4, `ot_difusor` activo, precompilación (AVOCADO V15a BBPSO ORCA) OK en los 4.
Chequeo de salida «ida»: posiciones Δ 0.02–0.13 m salvo r4 (0.45 m; en el posicionamiento de las 19:00 r4 mandaba (0.10, −1.00) y su
rumbo no cambiaba: mismo síntoma que §128) y rumbos no apuntan al centro ⇒ se necesita `--posicionar`.

**§132 — precondición r4 (19:04–19:07): FALLA; la serie corre igual por decisión del usuario (desviación declarada).**
- `prueba_r4` (0.09, ±1.05): + |ω| 0.693 / 0.558 (dos intentos); − 0.074 / 0.000. OptiTrack (cuerpo 4) confirma: con + rota ~0.8 rad/s,
  con − 0.00–0.09 rad/s. El relevo SÍ publica (0.09, −1.05) en /robot4/cmd_vel los 3 s (n_pub_nz +60) y la odometría sigue viva.
- Diagnóstico extra con `prueba_frenado --tipo giro`: (0, −1.0) → ω −0.56, v −0.05; (0.15, −0.8) → ω −0.38, v −0.04 (¡retrocede con
  mando de avance!); (0, +1.0) → ω +0.74, v +0.02. Lectura: la rueda que debe avanzar en el giro horario no arranca a baja velocidad
  (zona muerta/fricción de motor), así que r4 gira a la derecha sólo cuando la otra rueda va hacia atrás. Es hardware, igual para todos
  los brazos.
- Usuario: «yo sí vi al robot 4 girar… vuelve a probar. y si no tal cual». ⇒ Serie con r4 tal cual. Consecuencia declarada: r4 tiene
  mando degradado en giros horarios con avance; puede atascarse en cualquier brazo; B5 (que supone mando ideal) aplica aún menos.

**§131, enmienda 3 — desviación del análisis: envoltorio `tiempos['nominal']` (Claude, 2026-12-10 ~19:15; tras la corrida
`mrc_V15a_MN_1` y ANTES de reportar cualquier resultado de la serie).**
- **Causa:** `analizar_fisico_b12.py` (sha256 `f7a43a62…4be4d48`, sin cambios) llama a `comparadores/analisis_serie_20261127.analizar`
  (sha256 `8336dff9…8316d`, sin cambios), que en la línea 213 lee `d['tiempos']['nominal']` de cada tick ARMADO. Los ticks del brazo
  V15a sólo traen `tiempos['total']` ⇒ `KeyError: 'nominal'` en la primera corrida real. El script sólo se había probado con corridas
  BBPSO/ORCA del 27-nov, cuyos ticks sí traen `nominal`.
- **Arreglo, sin tocar ningún archivo hasheado:** `despliegue_marco/resultados/fisico_b12/envoltorio_nominal.py`
  (sha256 `daf90dfdd7194bc6c532d736109ff44ce3b6a0ab2af1d2fd6fb50a802504f4b5`). Envuelve `leer_jsonl`: si un tick trae `total` y no
  `nominal`, pone `nominal = total` y marca `_nominal_relleno`. Luego ejecuta `analizar_fisico_b12` tal cual. Uso:
  `SWAN_SESION=sesion_20261210 .venv-rl/bin/python despliegue_marco/resultados/fisico_b12/envoltorio_nominal.py [--tags …]`.
- **Alcance:** `nominal` sólo alimenta la métrica descriptiva de cómputo por tick (`nom`). M1–M5, la validez y la calificación contra
  B5 no la usan, así que el arreglo no cambia ningún resultado prerregistrado. En los brazos que sí traen `nominal`, el envoltorio no
  cambia nada.
- **En el reporte:** para V15a el cómputo «nominal» se marca **no disponible**, porque es igual a `total` por construcción.

**§132 — criterio de salida cambiado por el usuario (19:20), desviación declarada.** Usuario: «no me importa mucho la orientación inicial si
después el robot en la corrida lo soluciona… solo lanza las corridas cuando estén en su posición inicial». Desde la corrida 2: sin
`--posicionar` (sin reorientar), se lanza con `--forzar` cuando cada robot está a Δ ≤ 0.15 m de su salida (OptiTrack); el rumbo inicial
es libre y se registra. Corrida 1 (V15a ida) sí se posicionó con rumbo (3 rondas; r4 vaivén por su mando degradado). Si un robot no está
en posición se lleva sólo ese robot (posicionar) o lo mueve el usuario.

**§132 — G4 (pasada `mrcpre_BBPSO_A_MN_191629`, 19:16–19:17): FALLA en los 4 robots (Claude, sesión de análisis, 2026-12-10 ~19:20).**
- Se corrió tras `mrc_AVOCADO_A_MN_1`, a pedido del usuario. Comprobado con `analizar_fisico_b12 --g4`, a través del envoltorio de la
  §131, enmienda 3, que en estos registros no rellena nada.
- Ciclos lentos / ticks, de `marco_fin` (umbral < 0.05): r1 **0.481** (64/133), r2 **0.143** (25/175), r3 **0.236** (38/161),
  r4 **0.099** (18/182).
- Cómputo por tick de BBPSO_A en pasivo: p50 58–67 ms, p95 78–98 ms, máximo 97–115 ms. El periodo entre ticks tiene p50 100 ms y
  p95 200 ms; el 10–48 % de los periodos pasan de 150 ms. Es igual en la primera y en la segunda mitad de la pasada, así que no es
  compilación.
- `cero_por_edad` = 0 en los 4: con el sellado al final del cálculo, el relevo ya no pone el mando en cero (el problema del 27-nov,
  §128). Lo que queda es que BBPSO_A corre de hecho a un ciclo de 100/200 ms alternado, cuando el método supone Δt = 0.1 s.
- En comparación, en las corridas de la serie V15a y AVOCADO_A el cómputo p95 es de 9–15 ms y hay 0 % de periodos > 150 ms.
- **Consecuencia según §131/§132:** la precondición G4 no se cumple. BBPSO_A ida NO se corre sin una decisión explícita del usuario.
  Las salidas posibles son repetir G4, correr BBPSO_A declarando la desventaja de ciclo, o quitar BBPSO_A de la serie física.

**§132 — validez de `mrc_AVOCADO_A_MN_1` con el criterio de salida del usuario (19:20).** `analizar_fisico_b12` aplica el criterio
prerregistrado de ≤ 0.10 m y ± 20°, y por eso la marca inválida: r4 salió a 0.122 m y 63°. Con el criterio declarado por el usuario
(Δ ≤ 0.15 m, rumbo libre) los 4 robots están en posición (r1 0.030, r2 0.079, r3 0.021, r4 0.122 m), así que la corrida es
**válida** y no se repite. En el reporte se darán las dos lecturas: la prerregistrada y la del criterio del usuario.

**§132 — G4 (19:16): FALLA; se sigue por decisión del usuario.** Pasada `mrcpre_BBPSO_A_MN_191629` (20 s, sólo observar): ciclos > 100 ms
r1 0.48, r2 0.14, r3 0.24, r4 0.10 (todas > 0.05), sostenido en ambas mitades; núcleo p50 58–67 ms, periodo p95 200 ms. Los 4 robots en
modo máximo (4 núcleos, 1.48 GHz). V15a y AVOCADO_A en sus corridas: 0 % de dt > 150 ms. Es costo de cómputo de BBPSO_A en la Jetson
Nano; el relevo actual sólo anula datos > 0.45 s, así que no queda sin mando. Usuario: «Seguir, BBPSO tal cual» ⇒ desventaja de cómputo
declarada; en cada corrida de BBPSO_A se informa ciclos_lentos/ticks_enviados.
Corridas hasta ahora: 1 `mrc_V15a_MN_1` ida (posicionada con rumbo): 4/4 LLEGO, mín. 0.487 m. 2 `mrc_AVOCADO_A_MN_1` regreso (--forzar,
r4 Δ 0.122 m y rumbo +63°): r1–r3 LLEGO, r4 no (fin de 90 s), mín. 0.489 m.
**§132 — tolerancia de posición de salida = 0.25 m** (desde la corrida 3; sustituye al 0.15 m anotado arriba): es el radio de LLEGO y la
tolerancia que el usuario ya pidió en la serie V15 del 27-nov (`serie_correr.TOL_D`), así un robot que llegó a su meta queda en su salida
siguiente sin reposicionar. Δ de salida y rumbo se registran en cada corrida (chequeo_salida en el log).

**§132 — corrida 3 `mrc_BBPSO_A_MN_1` (BBPSO_A ida, 19:18): INVÁLIDA por armado; resultado sólo descriptivo (Claude, análisis ~19:23).**
- **Validez:** la salida está bien con el criterio del usuario (Δ 0.13–0.19 m ≤ 0.25 m, rumbo libre de 34–154°). Falla «armado a < 2 s
  entre robots»: r3 armó **19.2 s** después que r4. En ese lapso r3 alternó `sin pose confiable de arena` / `PARADO: inhibido` mientras
  los otros 3 ya se movían cerca de él. Es infraestructura (localización inicial), no el método, y le facilitó la escena a r3, igual que
  r2 en BBPSOL_1 del 27-nov (§128).
- Lo lanzó la sesión de corridas a las 19:18:31, antes del veredicto de G4 (~19:20). El usuario decidió después «Seguir, BBPSO tal
  cual».
- **Descriptivo:** M1 3/4 (r4 no llega: 0.35 m al final, fin de 90 s); M2 0.158; huella mínima 0.397 m; sin contacto; B5 «consistente».
- **Ciclo (desventaja declarada):** ciclos_lentos/ticks_enviados r1 0.566, r2 0.331, r3 0.738, r4 0.135; periodo p95 200–201 ms (p50
  r1 y r3 = 200 ms); cómputo p95 77–99 ms; cero_por_edad 2/2/0/0.
- Según §131/§132, una corrida inválida se repite una vez, inmediatamente, con el mismo brazo y sentido. Lo decide el usuario.

**§132 — corrida 3 INVÁLIDA y relevo a agente ChatGPT (Claude, 19:35).** `mrc_BBPSO_A_MN_1` (ida): r3 armó 15.2 s después del primer tick
(«sin pose confiable de arena»), los demás 1.6–1.8 s ⇒ falla «armado < 2 s» (detectado por la sesión de análisis, verificado). Descriptivo:
r1–r3 LLEGO, r4 no; mín. 0.678 m. Usuario: «sí repite» (BBPSO_A ida, una vez). Los robots quedaron en las esquinas de regreso (el
usuario los acercó); r1 aparece en OptiTrack con inclinación 165° (por revisar). Por uso, el usuario pide pasar la serie a un agente
ChatGPT (gpt-6-luna, Codex). Instrucciones completas: `despliegue_marco/post148/serie132/INSTRUCCIONES_AGENTE.md`; ayudante
`serie132/serie132.py` (estado / posicionar a 0.25 m con rumbo libre / correr / validez); logs en `serie132/logs/`. El agente anota cada
corrida aquí como «§132 (agente …)».

**§132 [revisión Claude, 19:50] — cambio de duración pedido por el usuario y corrida 4.** Usuario a luna (~19:38): «quita lo del límite
de tiempo… tú déjalos llegar». Desde la corrida 4 se lanza con `--hasta-llegar` (opción ya existente del lanzador congelado
`lanzar_abordo_marco.py`, pasada por el envoltorio nuevo `serie132/correr_hasta_llegar.py`; ningún archivo congelado editado).
Verificado en los 4 robots: corre `post148.abordo_b12` (paquete 2) con sha256 = manifiesto (abordo_b12.py 1e8161da…, conf f9f58c14…).
**Consecuencia declarada:** las corridas 1–3 se cortaron a 90 s; desde la 4 no. Para comparar, cada corrida informa M1 a 90 s (criterio
original) y además llegada final y tiempo de llegada por robot (desde su primer ARMADO).
Tiempos de llegada (s): V15a_1 ida 32/33/41/41; AVOCADO_A_1 regreso 53/57/43/no(90 s); BBPSO_A_1 ida (inválida) 59/57/52/no(90 s);
**BBPSO_A_2 ida (repetición, VÁLIDA: armado 1.7–1.9 s)**: 36/48/52/93 ⇒ M1 a 90 s = 3/4, final 4/4; mín. entre robots 0.447 m, sin
contacto; ciclos con periodo p95 200 ms (r3 p50 200 ms). Voltajes: el usuario no puede anotarlos (no se registran).

**§132 (agente GPT-6) — corrida 4, 19:42:** `mrc_BBPSO_A_MN_2`, `BBPSO_A|MN` — ida (repetición única de la corrida 3 inválida). Δ de salida: r1 0.170 m, r2 0.152 m, r3 0.147 m, r4 0.171 m. Llegaron 4/4 en 36/48/52/93 s desde su primer armado; mínima entre robots 0.447 m. **VÁLIDA:** armado 1.7–1.9 s, sin «NO ARRANCA» y registros a bordo de los cuatro. Ciclos lentos/ticks enviados: r1 95/263 (0.361), r2 131/346 (0.379), r3 210/310 (0.677), r4 85/847 (0.100); ciclos >100 ms frecuentes, periodo p95 200–201 ms. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 [revisión Claude, 19:58] — corrida 5 ORCA_A regreso INVÁLIDA; r1 fuera; la serie sigue con 3 robots (decisión del usuario).**
`mrc_ORCA_A_MN_1` (regreso, `--hasta-llegar`, paquete 2 verificado en .out: «planificador ORCA_A, marco MN»): r1 dejó de responder en red
a ~19:44 (su .out se corta; al bajar: «No route to host»); antes estuvo detenido por ESCUDO en el centro (−0.26, 0.0). No hay registro a
bordo de r1 ⇒ INVÁLIDA por «registros a bordo de todos». El usuario cortó con Ctrl-C («ALTO A TODOS»). Descriptivo r2–r4: armado 1.8 s,
LLEGO r2 62 s, r3 47 s, r4 84 s; mín. 1-2 0.279 m (con r1 parado), sin contacto informado. Usuario 19:55: «r1 se apagó (batería), vamos a
continuar con sólo 3 robots». No se puede repetir con 4 ⇒ queda inválida (declarada).
**Estrato de 3 robots (r2, r3, r4; mismas esquinas, metas y σ que en el plan de 4):** planes `serie132/plan_{ida,regreso}_sin_r1.json`;
se activa con `export SERIE132_SIN_R1=1` (parche en memoria de `comparadores.corrida.ROBOTS/plan_de`; el congelado sólo acepta
SWAN_ROBOTS 1,2,3,4 o 1,3,4 y sus planes _3r quitan a r2). Orden, elegido para alternar sentidos sin reposicionar (robots ahora en las
salidas de ida): AVOCADO_A ida → BBPSO_A regreso → ORCA_A ida → V15a regreso → V15a ida → AVOCADO_A regreso → BBPSO_A ida → ORCA_A
regreso; cada brazo 1 ida + 1 regreso con 3 robots. El análisis separa los estratos de 4 y de 3 robots (no se mezclan).

**§132 (agente luna) — corrida 6, 19:57:** estrato 3 robots; base 1/8 · ejecución #6 · `mrc_AVOCADO_A_MN_2`, `AVOCADO_A|MN` — ida. Salida (Δ): r2 0.152 m, r3 0.133 m, r4 0.082 m; r1 excluido por batería. Llegada desde primer ARMADO: r2 42.9 s, r3 33.7 s, r4 67.1 s. **M1 a 90 s = 3/3; M1 final = 3/3.** Mínima entre robots 0.595 m. **VÁLIDA:** armado 1.6–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 (agente luna) — corrida 7, 20:04:** estrato 3 robots; base 2/8 · ejecución #7 · `mrc_BBPSO_A_MN_3`, `BBPSO_A|MN` — regreso. Salida (Δ): r2 0.137 m, r3 0.125 m, r4 0.119 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 32.6 s, r3 38.5 s, r4 177.8 s. **M1 a 90 s = 2/3 (r2–r3); M1 final = 3/3.** Mínima entre robots 0.579 m. **VÁLIDA:** armado 1.7–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Ciclos lentos/ticks enviados: r2 75/254 (0.295), r3 143/241 (0.593), r4 201/1575 (0.128); periodo p95 200 ms. A petición del usuario se enviaron archivos ALTO a r2–r4 cuando estaban junto a sus metas; el lanzador terminó normalmente y registró LLEGO de los tres. Sin contacto. Voltajes no proporcionados.

**§132 (agente luna) — corrida 8, 20:06:** estrato 3 robots; base 3/8 · ejecución #8 · `mrc_ORCA_A_MN_2`, `ORCA_A|MN` — ida. Salida (Δ): r2 0.113 m, r3 0.139 m, r4 0.148 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 24.1 s, r3 25.6 s, r4 53.9 s. **M1 a 90 s = 3/3; M1 final = 3/3.** Mínima entre robots 0.535 m. **VÁLIDA:** armado 1.7–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 (agente luna) — corrida 9, 20:08:** estrato 3 robots; base 4/8 · ejecución #9 · `mrc_V15a_MN_2`, `V15a|MN` — regreso. Salida (Δ): r2 0.124 m, r3 0.138 m, r4 0.049 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 45.9 s, r3 43.5 s, r4 61.6 s. **M1 a 90 s = 3/3; M1 final = 3/3.** Mínima entre robots 0.484 m. **VÁLIDA:** armado 1.7–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 [revisión Claude, ~20:15] — ¿V15 rinde peor que el 27-nov? (pregunta del usuario; descriptivo).** Sí cambió el sistema, no la política:
27-nov `v15x_U01–U05` = despliegue_v15 con sus capas M15 (escudo E13 + C-capas), escena «cruce forzado» con metas más cortas (p. ej. r1 →
(1.15, 0.10)); hoy `mrc_V15a_MN_*` = misma política V15a pero en el marco NEUTRO MN (escudo EN de márgenes físicos + C5n) y escena
intercambio diagonal ×4 (~3.1 m por robot). Medido por tick ARMADO: el EN interviene en 81–89 % de los ticks en V15a_MN_1 y 25–76 % en
V15a_MN_2 (0 % el 27-nov, no existía); fracción parada 0.14–0.53 hoy vs 0.04–0.39; llegada 32–41 s (4 r) y 44–62 s (3 r) vs 21–36 s.
Lectura: la diferencia se explica por MN (escudo neutro más conservador, elegido para que todos los planificadores tengan la misma capa)
más un recorrido más largo; no es regresión del paquete. Comparación V15 entre marcos no es parte del diseño (§129: M15 vs MN en sim).

**§132 (agente luna) — corrida 10, 20:10:** estrato 3 robots; base 5/8 · ejecución #10 · `mrc_V15a_MN_3`, `V15a|MN` — ida. Salida (Δ): r2 0.191 m, r3 0.109 m, r4 0.220 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 32.6 s, r3 42.3 s, r4 53.7 s. **M1 a 90 s = 3/3; M1 final = 3/3.** Mínima entre robots 0.577 m. **VÁLIDA:** armado 1.6–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 (agente luna) — corrida 11, 20:13:** estrato 3 robots; base 6/8 · ejecución #11 · `mrc_AVOCADO_A_MN_3`, `AVOCADO_A|MN` — regreso. Salida (Δ): r2 0.104 m, r3 0.080 m, r4 0.096 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 26.6 s, r3 24.2 s, r4 68.2 s. **M1 a 90 s = 3/3; M1 final = 3/3.** Mínima entre robots 0.659 m. **VÁLIDA:** armado 1.6–1.8 s, sin «NO ARRANCA» y registros a bordo de r2–r4. Sin ALTO ni contacto. Voltajes no proporcionados.

**§132 (agente luna) — corrida 12, 20:17:** estrato 3 robots; base 7/8 · ejecución #12 · `mrc_BBPSO_A_MN_4`, `BBPSO_A|MN` — ida. Salida (Δ): r2 0.153 m, r3 0.072 m, r4 0.145 m; r1 excluido por batería. Llegadas desde primer ARMADO: r2 27.5 s, r3 36.9 s, r4 sin llegada (`ALTO`). **M1 a 90 s = 2/3; M1 final = 2/3.** Mínima entre robots 1.004 m. **Condiciones de armado/registros: VÁLIDAS** (armado 1.7 s, sin «NO ARRANCA», 3/3 registros); resultado fallido por ALTO del operador a r2–r4 tras >90 s sin avance de r4, a petición del usuario. Ciclos lentos/ticks enviados: r2 56/222 (0.252), r3 123/245 (0.502), r4 143/1353 (0.106); periodo p95 200 ms. Sin contacto. Voltajes no proporcionados.

**§132 — registro de corridas e incidencias de implementación observadas (2026-12-10, agente luna; serie abierta).** Este apunte consolida lo ejecutado y los fallos que afectaron la operación; no cierra la serie. **Corridas físicas realizadas:** estrato de 4 robots, ejecuciones #1–#5: `mrc_V15a_MN_1` ida; `mrc_AVOCADO_A_MN_1` regreso; `mrc_BBPSO_A_MN_1` ida; repetición `mrc_BBPSO_A_MN_2` ida; `mrc_ORCA_A_MN_1` regreso. Estrato de 3 robots (r2–r4), ejecuciones #6–#12: `mrc_AVOCADO_A_MN_2` ida; `mrc_BBPSO_A_MN_3` regreso; `mrc_ORCA_A_MN_2` ida; `mrc_V15a_MN_2` regreso; `mrc_V15a_MN_3` ida; `mrc_AVOCADO_A_MN_3` regreso; `mrc_BBPSO_A_MN_4` ida. Los resultados, tiempos, validez e incidentes por corrida están en sus entradas individuales inmediatamente anteriores. La siguiente corrida del estrato de 3 robots, base 8/8 `ORCA_A|MN` regreso (ejecución #13), **no se ha realizado**.

**Incidencias observadas y resolución propuesta:**
- **Identidad OptiTrack de r4 dudosa.** En el pulso de diagnóstico dirigido al robot físico 4, la odometría de r4 respondió (`|ω| medio 0.729 rad/s`, PASA), mientras la observación de la sesión indicó movimiento bajo la etiqueta/cuerpo 1 y ausencia del cuerpo 4. La calibración de sesión leída durante la revisión aún asignaba r1→cuerpo 1 y r4→cuerpo 4 (con r2→3 y r3→2). Esto apunta a desajuste de identidad entre robot físico, rigid body de Motive y `cal_ot.json`; no se debe lanzar basándose en esa asociación sin validarla. **Resolución:** confirmar los IDs de los rigid bodies de Motive contra los robots físicos; actualizar solo la calibración de la sesión (`cal_ot.json`) con asociación única y calibración de orientación correcta, y verificar que un movimiento individual de r2, r3 o r4 aparezca bajo el ID esperado. No intercambiar solo el número de cuerpo conservando un cuaternión que no corresponda.
- **El posicionador dejó a r4 sin llegar a la esquina.** En tres rondas de 35 s de `serie132 posicionar regreso`, r2 y r3 quedaron cerca de sus salidas, pero r4 no avanzó hacia su salida; el proceso terminó cada ronda con ALTO por duración. **Resolución:** no repetir ese ciclo acotado como si acreditara llegada; revisar primero la identidad OptiTrack, comprobar la salida con `estado` y, si r4 sigue lejos, llevarlo manualmente a su esquina y volver a verificar Δ≤0.25 m antes de correr.
- **r1 se apagó por batería y perdió red.** `mrc_ORCA_A_MN_1` quedó inválida al faltar el registro de r1. **Resolución aplicada:** mantener r1 fuera del estrato y usar `SERIE132_SIN_R1=1` con los planes `plan_{ida,regreso}_sin_r1.json`; no incluirlo en ARRANCADOS.
- **El resumen de estado conserva una línea de r1 en modo sin r1.** El helper puede mostrar “OptiTrack no lo ve” para r1 aunque el estrato use r2–r4, lo que confunde la lectura del chequeo. Las corridas observadas sí confirmaron el plan sin r1 y `ARRANCADOS: [2, 3, 4]`. **Resolución propuesta:** hacer que el resumen del helper indique explícitamente que r1 está excluido y calcule el veredicto solo con r2–r4; mientras tanto, verificar el plan y la lista `ARRANCADOS` en el log.
- **BBPSO_A alterna periodos de 100/200 ms y r4 no progresó en la corrida #12.** El log conserva registros y fin normal del lanzador tras el ALTO; r2 y r3 llegaron y r4 no. **Resolución operativa:** mantener vigilancia de movimiento durante toda corrida y aplicar la regla de ALTO acordada si un robot se queda sin avance; conservar ciclos lentos/ticks enviados en el registro para distinguir rendimiento del planificador de fallos de localización o actuación.

<a id="s133"></a>

## §133 — PAQUETE DE DESPLIEGUE 3 («marco nativo» + arreglos de infraestructura): revisión de la serie §132 y PRERREGISTRO (Claude, sesión de análisis, 2026-12-11 ~11:50; antes de escribir código o simular)

**Pedido del usuario (2026-12-11):** «revisa los resultados preliminares de las pruebas que si se corrieron, identifica errores que se
hayan podido resolver desde el codigo y prepara un paquete de deployment 3. (que eso de nerfear v15 se me hace raro, y con los otros
metodos puede estar pasando lo mismo)». Paquete en `theory_sim/despliegue_marco3/`. Nada congelado ni con hash de los paquetes 1–2 se
modifica (se importa y se envuelve, como post148).

### A. Lo que se vio en §132 (12 corridas, `sesion_20261210`; descriptivo, ya medido antes de este prerregistro)
- **El «nerf» es real y es por diseño de MN, no un fallo físico.** Intervención del escudo EN (candidato idx > 0) por tick ARMADO:
  V15a 0.23, AVOCADO_A 0.26, ORCA_A 0.25, BBPSO_A 0.06; frena del todo (idx ≥ 4) 0.19 / 0.20 / 0.22 / 0.05. La simulación de 149 M
  predice lo mismo (frac_escudo MN, N = 3/4: V15a 0.24/0.28, ORCA_A 0.30/0.36, AVOCADO_A 0.26/0.32, BBPSO_A 0.15/0.18). La entrada
  §132 de las ~20:15 da 81–89 % para V15a_MN_1 con otra definición (cualquier tick con margen finito); aquí cuenta sólo cuando el EN
  cambia el mando. En la simulación de 148 M el marco cuesta: V15a|M15 0.784 → V15a|MN 0.732 (−5 pp); los comparadores literales
  pierden 2–4 pp de M0 a MN (ORCA 0.405 → 0.379, AVOCADO 0.402 → 0.380, BBPSO 0.563 → 0.525), pero BBPSO|M0 tiene 19 % de episodios
  con contacto. Así que MN le quita algo a todos; a V15a un poco más, porque V15a se entrenó dentro de M15 y los X_A se ajustaron
  dentro de MN.
- **Lazo a 200 ms (BBPSO_A).** `controlador_marco.main` agenda en una rejilla de 100 ms; si un tick termina tarde, salta al SIGUIENTE
  hueco (`nxt += (int((now − nxt)/0.1) + 1)·0.1`), y el periodo se vuelve 200 ms. El tick = núcleo + ~30 ms de percepción/registro.
  BBPSO_A: núcleo p50 63–70 ms, tick p50 94–108 ms, > 100 ms en 35–63 % de los ticks; V15a/ORCA: tick p50 ~38 ms, 0 %. Es lo que
  hizo fallar G4.
- **Armado tardío de r3 (BBPSO_A_MN_1, 15 s).** `arena_loc/fuente_v14.FuenteArena.pose` exige `0 ≤ ahora − t_odom ≤ 0.30`. Cuando
  la odometría llega DURANTE el tick, queda sellada después de t0 (edad negativa) y la pose se descarta («sin_pose»). Eso reinicia la
  ventana de 1 s de LISTO; en r3 pasó en 30 de 98 ticks previos al armado, siempre con odometría posterior a t0 (coincidencia exacta).
  Ya ARMADO sólo pasó en 0.9 % de los ticks de esa corrida y 0 % en las demás.
- **r4 BBPSO_A_MN_4 «no se movió».** No fue el planificador: mandó (0.144, 0.547) y (0, 1.2) y se enviaron, pero la odometría quedó en
  0 desde t ≈ 14 s (actuación muerta, como r1 por batería). No había un vigía que lo detectara.
- **r4 degradado** (ya sabido): en recta, velocidad por OptiTrack 0.11–0.13 de 0.17 mandados (r2/r3: 0.15); girando y avanzando, 0.02–
  0.05 de 0.07–0.09. Hardware; no se compensa en código (cambiaría la planta respecto a la simulación). Se estratifica y se reporta.
- **Contacto OptiTrack r1–r2 en ORCA_A_MN_1**: probablemente artefacto (cuerpo de r1 con inclinación mediana 162–165° en esa corrida y
  en BBPSO_A_MN_2, 4° en V15a_MN_1; las pistas LIDAR de r2 nunca bajaron de 0.518 m).
- **Análisis prerregistrado no adaptado**: falta `tiempos['nominal']` (enmienda 3), aplica salida ≤ 0.10 m/±20° cuando el usuario fijó
  0.15 → 0.25 m con rumbo libre, no separa estratos de 3/4 robots, no tiene M1 a 90 s con `--hasta-llegar`.

### B. Contenido del paquete 3
**B1 — Marco nativo (la respuesta al «nerf»).** Cada método corre con las capas con las que fue hecho: V15a|M15 (escudo E13 + capas
C, con las que se entrenó); comparadores en M0 (sólo límites + llegada; su propia seguridad: NH-ORCA/AVOCADO/BB-PSO con la envoltura
D8), **re-ajustados en M0** con el MISMO presupuesto y criterio de §130 (X_0). MN queda como referencia secundaria (ya hay 12 corridas).
- Ajuste: `despliegue_marco3/sim/ajuste_m0.py` = la BO de `post148/b12.py` (mismos espacios, semillas de BO, 3 semillas + 5 LHS + 28
  BO = 36 evaluaciones, Q = exito_real − 10·max(0, c − 0.005)), con marco M0 y celdas NUEVAS de 147 M: 147 410 000 + k heterogéneo
  (36), 147 510 000 + k extremos (36), 147 610 000 + k iguales (24), 147 710 000 + k extremos/gui_intercambio N = 4 (24).
- Etapa 2 (= b12_enm): top-3 elegibles (errores = 0) por Q re-evaluados en 500 episodios nuevos: 147 420 000 (150), 147 520 000 (150),
  147 620 000 (100), 147 720 000 (100); X_0 = máximo Q ahí (desempate −contacto, −i).
- Evaluación en simulación, **banco 149 M sub-rangos nuevos** (§130 llegó a 149 300 399; B5 usó 149 500 000–149 600 299): celdas
  149 650 000 + k heterogéneo (600), 149 750 000 + k extremos (600), 149 850 000 + k iguales (400), 149 950 000 + k extremos/gui ×4
  (400). Brazos: V15a|M15, V15a|MN, ORCA_0|M0, AVOCADO_0|M0, BBPSO_0|M0, ORCA_A|MN, AVOCADO_A|MN, BBPSO_A|MN.
- **Primarias (3)**: V15a|M15 − X_0|M0 en exito_real, con la regla de `analizar_b12` tal cual (bootstrap pareado estratificado por celda,
  4000 réplicas, unilateral, Holm α = 0.025 sobre 3) y contactos (Newcombe pareado, margen 0.5 pp); «supera» = ambas.
- **Secundarias (descriptivas, IC 97.5 %)**: V15a|M15 − V15a|MN (cuánto le quita MN a V15a, réplica de 148 M); X_0|M0 − X_A|MN (cuánto
  le quita MN a cada comparador ajustado en su marco); V15a|MN − X_A|MN (réplica de §130).
- **Compuerta de seguridad física de X_0 (G-S)**: un X_0 sólo corre en físico sin escudo si en 149 M su tasa de contacto ≤ 0.005 y su
  IC 97.5 % superior ≤ 0.01. Si no la pasa, el brazo físico de ese método es X_A|MN y se reporta que el método necesita el escudo.
- **Compuerta de paridad (G-P3)**: X_0 a bordo = X_0 de la simulación (kw y radio idénticos; ControladorMarco a bordo ↔ sim con
  |Δu| = 0; reproduce exactamente 2 episodios guardados por celda y brazo).

**B2 — Arreglos de infraestructura (iguales para todos los brazos; ninguno toca el planificador ni las capas):**
- I1 **agenda del lazo**: si un tick termina tarde, el siguiente empieza de inmediato y la rejilla se re-ancla (`nxt = max(nxt + 0.1,
  ahora)`); nunca se salta un hueco entero. Periodo = max(100 ms, duración del tick). Se registra el periodo real.
- I2 **odometría con sello posterior a t0**: se acepta edad ≥ −0.05 s (la odometría recién llegada es la MÁS fresca); el resto del
  criterio (≤ 0.30 s, corrección ICP ≤ 0.5 s, covarianza) igual.
- I3 **vigía de actuación**: con mando |v| ≥ 0.08 m/s o |ω| ≥ 0.6 rad/s durante 3 s seguidos y odometría |v| < 0.01 y |ω| < 0.05:
  evento `actuacion_muerta`; a los 8 s seguidos, ALTO de ese robot (motivo registrado). El análisis marca ese robot como fallo de
  hardware (no del planificador).
- I4 **análisis adaptado** (`despliegue_marco3/analisis/analizar_fisico_m3.py`): usa el análisis congelado de b12 para lo que ya hace y
  añade: salida ≤ 0.25 m con rumbo libre (≤ 0.15 m para las dos primeras corridas de §132, como se declaró), estrato por conjunto de
  robots, M1 a 90 s y al final, dispersión de armado (G-arm ≤ 3 s), guardia OptiTrack (inclinación del cuerpo ≤ 20° y |OT − ICP|
  mediana ≤ 0.15 m; si falla, los contactos OptiTrack de ese robot no cuentan y se usa la separación de pistas LIDAR como respaldo
  descriptivo), fallo de actuación por robot, y la cadena de mando (EN por tick).
- I5 **G4′** (sustituye a G4): con I1, periodo p95 ≤ 130 ms y ciclos > 150 ms ≤ 5 % en cada robot en la pasada `mrcpre_*` de cada brazo.

**B3 — Serie física propuesta (la decide el usuario; nada se corre sin él):** brazos V15a|M15, ORCA_0|M0, AVOCADO_0|M0, BBPSO_0|M0
(o X_A|MN si falla G-S), intercambio diagonal como §132, bloques intercalados, ida/regreso alternados, ≥ 4 corridas por brazo (2 ida,
2 regreso), estrato r2–r4 si r1 no tiene batería, `--hasta-llegar` con M1 también a 90 s, salida ≤ 0.25 m rumbo libre. Criterio físico
igual al de §131 (exito/contacto por corrida, descriptivo con n pequeño). Las 12 corridas MN de §132 se reportan como el brazo MN.

**Cuenta como fallo / se reporta tal cual:** G-P3 falla (no hay X_0 a bordo); un X_0 falla G-S; las primarias no se cumplen; cualquier
cambio de código, semillas o regla después de ver resultados de 149 M (anular y declarar). r4 degradado no se arregla en código.

**§133 [análisis] — paquete 3 construido y verificado SIN robots (Claude, 2026-12-11 ~12:40); la simulación de B1 sigue en curso.**
- **Código** en `despliegue_marco3/`:
  - `abordo_m3.py/.sh`: I1 agenda re-anclada, I2 sello posterior ≤ 50 ms, I3 vigía, I6 barrera GO con `--esperar-go`; envuelve
    `post148/abordo_b12` → `controlador_marco`, sin copiar el núcleo;
  - `lanzar_m3.py`: hilo de barrera, GO por ssh en paralelo, `<tag>_go.json`;
  - `corrida_m3.py` (siempre `--hasta-llegar`) y `sincronizar_m3.sh`;
  - `sim/ajuste_m0.py`: BO de b12 con marco M0 y las semillas de §133;
  - `paridad_m3.py` (G-P3);
  - `analisis/analizar_fisico_m3.py` (I4 + `--g4p`);
  - `GUIA_M3.md` y `REPORTE_M3.md`.
- **I6 no estaba en el prerregistro de arriba; se añade antes de cualquier corrida.** Barrera de arranque: cada robot espera en LISTO
  (sólo bloquea el armado, mediante la compuerta `--solo-observar` de controlador_v15) hasta que existe `/reg/GO_<tag>`. El lanzador
  lo crea en todos a la vez cuando todos los .out tienen `LISTO_GO`; si falta uno en 120 s, no hay GO. Motivo: en AVOCADO_A_MN_2,
  V15a_MN_2 y V15a_MN_3, r3 armó 5.6–6.1 s después que los otros, pero 1.7 s después de su propio arranque. Su numba tardó igual
  (1.1–1.3 s), así que la demora es del arranque del proceso (ssh/docker), no del armado.
- **Pruebas** (`pruebas/prueba_infra_m3.py`), todas OK:
  - T-I1: ticks de 105 ms → periodo 200 ms con la agenda del paquete 2 y 105 ms con la del paquete 3; 40 ms → 100 ms en ambas;
  - T-I2: 8 casos;
  - T-I3: 6 casos;
  - T-I6: GO sólo con todos listos.
- **Humo TCP** (`pruebas/humo_tcp_m3`) de V15a|M15: HUMO OK. Con `--go-tras 4`: listo_go → go → ARMADO 1.1 s después → LLEGO; periodo
  máximo 101 ms; 0 periodos > 150 ms.
- **I2 sobre el registro real** de r3 en BBPSO_A_MN_1: 30 de los 31 ticks «sin_pose» previos al armado habrían tenido pose (odometría
  0.1–10 ms posterior a t0).
- **Re-análisis de las 12 corridas de §132 con I4** (`resultados/fisico_m3/sesion_20261210/metricas.json`):
  - 6 válidas: V15a_MN_1, AVOCADO_A_MN_1, BBPSO_A_MN_2, BBPSO_A_MN_3, ORCA_A_MN_2 y AVOCADO_A_MN_3. Todas con M1 = n/n y sin
    contacto.
  - Inválidas: BBPSO_A_MN_1 por armado (19 s); AVOCADO_A_MN_2, V15a_MN_2 y V15a_MN_3 por arranque de r3 (5.6–6.1 s; con el ≤ 2 s
    original ya eran inválidas); ORCA_A_MN_1 por r1 sin registro; BBPSO_A_MN_4 por cero_por_edad, con r4 marcado fallo de hardware
    por el vigía fuera de línea.
  - Periodo p95: 200 ms en todos los robots de las 4 corridas de BBPSO_A, ~100 ms en los demás brazos.
  - Guardia OT: el cuerpo de r2 sube de 2° a 45° de inclinación a lo largo de la sesión; el de r1 sale volteado (162–165°) en
    BBPSO_A_MN_2 y ORCA_A_MN_1; r3 y r4 suben a 10–16°. Por eso el contacto OT de ORCA_A_MN_1 (huella −0.043) no cuenta: las pistas
    LIDAR de r2 nunca bajaron de 0.52 m.
  - Descriptivo, n = 1 por brazo y estrato: no hay comparación entre métodos.
- **Simulación B1** (`sim/ajuste_m0.py todo`, 18 procesos) lanzada ~12:00:
  - humo previo con ORCA, BBPSO, V15a|M15 y ORCA|M0: 0 errores;
  - primeras rondas del ajuste en M0: éxito 0.69–0.76 con contactos de 2.5–22 % (Q las penaliza).
  - G-P3 y G-S se corren cuando termine; nada se corre en físico antes.

**§133 [análisis] — etapa 1 del ajuste en M0 TERMINADA; simulación en pausa por apagado del equipo (Claude, 2026-12-11 13:07).**
- 36 evaluaciones por método, 0 errores.
- `resultados/m0_ajuste_147.json` (sha256 f4cd377b57b7879be97c31b2b7fb22647295b33f3a12a862be7bd26a820c3bfb).
- Mejor configuración por Q en 120 episodios:

  | método | Q | éxito_real | contacto |
  |---|---|---|---|
  | ORCA | 0.733 | 0.767 | 0.0083 |
  | AVOCADO | 0.742 | 0.775 | 0.0083 |
  | BBPSO | 0.575 | 0.775 | 0.025 |

- Lectura provisional, no confirmatoria: la elección es la de la etapa 2.
- El proceso se detuvo a propósito justo después de congelar la etapa 1, antes de la etapa 2, porque el usuario tenía que apagar el
  equipo. No se perdió nada.
- Para reanudar: `.venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 todo`. La etapa 1 está completa, así que el script sigue con
  la etapa 2 y la evaluación en 149 M.
- Siguen pendientes la etapa 2, la evaluación, G-P3 y G-S.

**§133 [análisis] — simulación reanudada y script de análisis fijado ANTES de ver la etapa 2 o 149 M (Claude, 2026-12-11 15:10).**
- Reanudada a las 15:07 con `ajuste_m0 todo`. La etapa 1 se saltó sin cambios: el sha f4cd…c3bfb se recalculó idéntico, y el código
  de ajuste_m0.py y b12.py es el mismo de la etapa 1.
- `despliegue_marco3/sim/analizar_m3.py` implementa las primarias, secundarias y G-S de arriba con las funciones de
  `despliegue_marco/analizar_sim` y las constantes de `post148/analizar_b12` (MARGEN 0.005, α 0.025).
- G-S usa Wilson bilateral 97.5 % (z = 2.24, la lectura más exigente de «IC 97.5 % superior»).
- Añade, como secundaria descriptiva, el análisis por N (N = 2/3/4 y GUI×4), como §130.

**§133 [análisis] — preparación operativa para la serie física de esta noche (Claude, 2026-12-11 15:20).**
- Horario fijado por el usuario: instalación a las 18:00 y serie desde 18:30–19:00, sesión `sesion_20261211`.
- Archivos nuevos, sin tocar nada congelado:
  - `despliegue_marco3/serie133.py`: ayudante del operador. Hace `estado`, `posicionar`, `g4`, `correr`, `validez` y `plan`, y corre
    por `corrida_m3`. La opción `SERIE133_SIN_R1=1` usa los planes sin r1 de §132.
  - `despliegue_marco3/DIA_20261211.md`: lista con horarios.
- Orden de la serie (B3): 4 bloques intercalados de 4 brazos, sentido alternado, 16 corridas (4 por brazo: 2 ida y 2 regreso).
  - Bloque 1: V15a, ORCA, AVOCADO, BBPSO.
  - Bloque 2: BBPSO, V15a, ORCA, AVOCADO.
  - Bloque 3: AVOCADO, BBPSO, V15a, ORCA.
  - Bloque 4: ORCA, AVOCADO, BBPSO, V15a.
- El brazo de cada comparador lo decide G-S (`X_0|M0` o `X_A|MN`) al leer `sim_149_m3.analisis.json`.
- Regla de repetición igual que §132: una corrida inválida se repite una sola vez y de inmediato; los fracasos no se repiten.

**§133 [análisis] — etapa 2 en M0 cerrada; conf a bordo generada; ERROR del paquete 3 encontrado y corregido antes del físico (Claude, 2026-12-11 15:50).**
- Etapa 2 (500 episodios; sha 11b506db…a1f6):

  | método | candidato | éxito_real | contacto |
  |---|---|---|---|
  | ORCA | i=2 | 0.718 | 0.004 |
  | AVOCADO | i=2 | 0.704 | 0.004 |
  | BBPSO | i=6 | 0.722 | **0.052** |

  - Los otros candidatos de BBPSO tienen contacto 0.056 y 0.074.
- BBPSO_0 casi seguro fallará G-S. Esto es sólo una lectura: G-S se decide con 149 M.
- La parte de ORCA y AVOCADO en la frontera `r` está declarada (frontera=['r']).
- Se generaron `conf_abordo_m3.json` (sha e0e9…945f) y `manifiesto_m3.json`.
- G-P3 adelantado:
  - P1 OK: kw/r idénticos y manifiestos OK.
  - P2 OK: peor |Δu| = 0 en ORCA_0, AVOCADO_0 y BBPSO_0 en M0, y en V15a|M15.
  - P3 espera a 149 M.
- **Error del paquete 3:** `despliegue_marco/controlador_marco.py` (congelado, auditoría F7) rechaza `--marco M0` sin
  `--permitir-m0-sin-escudo`, y ni `lanzar_m3`, ni `abordo_m3.sh`, ni `abordo_m3.main` lo pasaban. Todas las corridas X_0|M0 habrían
  dado «NO ARRANCA» en el robot. El humo TCP previo sólo había probado V15a|M15.
  - Corrección: `abordo_m3.main` añade la bandera sólo si el planificador está en BRAZOS_0. Cualquier otro planificador en M0 se
    rechaza con «NO ARRANCA (m3)»; V15a|M0 se comprobó rechazado.
  - Manifiesto regenerado (abordo_m3.py sha 6441…e7e3).
  - El humo TCP con GO pasa para ORCA_0, AVOCADO_0 y BBPSO_0 en M0, y P1 se repitió OK.
  - El mando no cambia: sólo se levanta el cerrojo de argumentos.

**§133 [análisis] — RESULTADOS 149 M de los brazos primarios, G-S y G-P3 (Claude, 2026-12-11 16:45).**
- El análisis prerregistrado (`sim/analizar_m3.py`) corrió sobre los 5 brazos ya completos de `sim_149_m3.json`: V15a|M15, V15a|MN y los
  tres X_0|M0. Los X_A|MN, secundarios, seguían en evaluación.
- Primarias (2000 episodios por brazo, 0 errores). Las tres SUPERAN: Holm rechaza y los contactos son no inferiores.

  | V15a\|M15 − | Δ exito_real | IC | Δ contacto | IC |
  |---|---|---|---|---|
  | ORCA_0\|M0 | +0.035 | [+0.011, +0.059] | −0.0060 | [−0.0134, +0.0007] |
  | AVOCADO_0\|M0 | +0.050 | [+0.025, +0.073] | −0.0045 | [−0.0116, +0.0020] |
  | BBPSO_0\|M0 | +0.034 | [+0.013, +0.058] | −0.0490 | [−0.0625, −0.0371] |

- Por brazo:

  | brazo | exito_real | contacto |
  |---|---|---|
  | V15a\|M15 | 0.754 | 0.0045 |
  | V15a\|MN | 0.716 | 0.0005 |
  | ORCA_0 | 0.719 | 0.0105 |
  | AVOCADO_0 | 0.705 | 0.0090 |
  | BBPSO_0 | 0.720 | 0.0535 |

- La ventaja se concentra en GUI×4 (+0.11 a +0.18). En las mezclas de N=2 y N=3 es casi 0 (−0.017 a +0.014). Es el mismo patrón de
  §130: la ventaja está localizada en los encuentros simétricos de 4.
- Secundaria: V15a M15 − MN = +0.038 [+0.017, +0.060]. El escudo EN le cuesta a V15a ~4 pp de éxito y le baja los contactos de 0.45 % a
  0.05 %.
- **G-S: FALLA en los tres.**

  | brazo | contactos | tasa | Wilson 97.5 % |
  |---|---|---|---|
  | ORCA_0 | 21/2000 | 0.0105 | [0.0065, 0.0170] |
  | AVOCADO_0 | 18/2000 | 0.0090 | [0.0053, 0.0151] |
  | BBPSO_0 | 107/2000 | 0.0535 | [0.0433, 0.0659] |

  - Ningún comparador re-ajustado sin escudo es físicamente seguro. Según la regla prerregistrada, en físico corren como X_A|MN.
  - La serie de esta noche queda así: V15a|M15, ORCA_A|MN, AVOCADO_A|MN y BBPSO_A|MN. La comparación física es la secundaria
    «V15a|M15 − X_A|MN».
  - Lectura: sin escudo, los comparadores casi igualan el éxito de V15a, pero con 2× (ORCA, AVOCADO) a 12× (BBPSO) sus contactos. El
    «nerf» del escudo es el precio de su seguridad, no un defecto que haya que corregir.
- **G-P3 OK:** P1 OK, P2 con peor |Δu| = 0 y P3 con 24/24 episodios de 149 M reproducidos idénticos.
- `resultados/sim_149_m3.analisis.json` se escribió con estos 5 brazos. Se re-escribirá al terminar los X_A|MN; G-S no puede cambiar
  porque sólo depende de X_0.
- BBPSO_0 tardó 1674 s en 149 M contra ~300 s de los otros brazos (cómputo de BBPSO).

**§133 [análisis] — evaluación 149 M COMPLETA: 8 brazos, 0 errores (Claude, 2026-12-11 17:02).**
- Brazos con escudo:

  | brazo | exito_real | contacto |
  |---|---|---|
  | ORCA_A\|MN | 0.671 | 0 |
  | AVOCADO_A\|MN | 0.654 | 0 |
  | BBPSO_A\|MN | 0.673 | 0.0010 |

- Las primarias y G-S son idénticas a las de la entrada de 16:45 (mismos brazos), y `sim_149_m3.analisis.json` está re-escrito con los
  8 brazos.
- Secundarias (IC 97.5 %):

  | comparación | ORCA | AVOCADO | BBPSO |
  |---|---|---|---|
  | V15a\|MN − X_A\|MN (réplica de §130) | +0.044 | +0.061 | +0.042 |
  | X_0\|M0 − X_A\|MN | +0.048 | +0.050 | +0.046 |
  | **V15a\|M15 − X_A\|MN** | **+0.083 [+0.058, +0.107]** | **+0.100 [+0.075, +0.124]** | **+0.081 [+0.055, +0.104]** |

  - La réplica cae dentro de lo visto en §130 (+5–8 pp).
  - X_0|M0 − X_A|MN es el costo del escudo a los comparadores: ~5 pp, con +0.9 a +5.3 pp de contactos.
  - V15a|M15 − X_A|MN es la comparación física de esta noche.
- Predicción de la simulación para el físico de esta noche: V15a|M15 ~8–10 pp de éxito por encima de cada X_A|MN, con contactos de
  0.35–0.45 pp más (V15a sin escudo externo).

**§133 [operación] — red de la Orin para la serie de esta noche (Claude, 2026-12-11 ~18:25; antes de cualquier corrida).** Cambio de
infraestructura, igual para los 4 brazos; no toca planificador, marco, análisis ni nada hasheado (manifiesto_m3 sin cambios).
- El usuario trajo la Orin: robots en su hotspot `host_environment` (10.42.0.1N), Orin por USB (192.168.55.1), laptop en DroneOps
  sólo para Motive. Comprobado 18:19: r1 entró solo a `host_environment` (prioridad 100 > DroneOps 90; guardián DroneOps inactivo),
  10.42.0.11, señal −72…−78 dBm; `rssh.sh r1` por la Orin OK. r2–r4 aún apagados.
- La laptop sólo habla con los robots por SSH (`rssh.sh`, salto por la Orin); OptiTrack se queda en la laptop (ot_difusor → 127.0.0.1).
  No hace falta ruta 10.42.0.0/24 ni iptables en la Orin.
- Código: `despliegue_marco3/serie133.py` forzaba `SWAN_DIRECTO=1` (modo DroneOps); ahora con `SWAN_RED=orin` lo quita (sha256
  5853c172a6267b7b…). Nuevos: `despliegue_marco3/red_orin.sh` (sólo lee: estaciones de la Orin + red de cada robot; 6e36235195a9281d…) y
  `despliegue_marco3/aislar_dds_orin.sh` (aplica `aislar_dds.sh` con sudo tecleado por el usuario; 95f64ef121cca95c…). La guía
  `DIA_20261211.md` no tenía el paso de aislar DDS: añadido (A.1b). r1 aún no tiene `despliegue_marco3` (se sincroniza en A.2).

**§133 [operación] — instalación y G4′ (Claude, 2026-12-11 18:30–19:02; sesion_20261211, red de la Orin).**
- Los 4 robots en `host_environment`; paquete 3 sincronizado; DDS aislado en los 4 (contraseñas del usuario); contenedor + relevo;
  odometría 32–34 Hz y LIDAR 6.8–7.7 Hz en los 4; precalentado OK. Incidencias: el LIDAR de r2 no arrancó al primer encendido
  (swan-lidar «0 descriptores»); mi reinicio del servicio del LIDAR de r3 lo dejó caído y el usuario reinició r3 (error mío: no se
  vuelve a tocar el servicio del LIDAR); tras reiniciar r2/r4 su odometría llegaba con sello 218 s atrasado ⇒ en la primera pasada
  G4′ de V15a (mrcpre_V15a_M15_185541) r2/r4 no localizaron (NO_LISTO «sin odometría; barridos 0/5»). Arreglo documentado: reiniciar
  micro_ros_agent + relevo ⇒ sellos al día; pasada repetida.
- OptiTrack: marcadores rehechos por el usuario; `cal_ot.json` nuevo (q_ref con robots mirando a +X, desfase 0); cuerpo N = rN
  (confirmado: el cuerpo 2 y el 3 se movieron cuando el usuario reinició r2 y r3; swan04 recreado para r4). `estado`: inclinación 0° en los 4.
- G4′ (I5; p95 ≤ 130 ms y > 150 ms ≤ 5 % en cada robot): V15a|M15 (185833) PASA; ORCA_A|MN (185917) PASA; AVOCADO_A|MN (185959) PASA,
  todos con 0 % > 150 ms. **BBPSO_A|MN (190040) FALLA en r1**: p95 142 ms, > 150 ms 4.3 % (r2 121 ms/0.5 %, r3 126/0.5 %, r4 103/0 %:
  PASAN). Núcleo BBPSO p50 55–70 ms. Según §133 se anota y lo decide el usuario; la corrida 4 (primera de BBPSO_A) espera esa decisión.

**§133 [operación] — corrida 1 `mrc_V15a_M15_1` (V15a|M15 ida, GO 19:05) y herramientas nuevas (Claude, 2026-12-11 ~19:20).**
- Salida: r1 0.080, r2 0.174, r3 0.145, r4 0.042 m (r4 acercado a mano por el usuario tras fallar `posicionar`). Barrera GO a los 4 en 0.87 s.
- Resultado: r1 y r3 LLEGO; r2 y r4 quedaron **bloqueados de frente cerca del centro** (centros 0.197 m según OptiTrack, mínima a los
  ~70 s; seguían a 0.216 m). En modo `--hasta-llegar` no termina sola; el usuario pidió ALTO (~19:11, «sí, alto») ⇒ ALTO del operador a
  los 4. Análisis adaptado: M1 2/4, M1_90 1/4, huella mínima −0.051 m ⇒ **contacto r2–r4**.
- `analizar_fisico_m3` la marca **inválida** por «armado_a_menos_de_3s» (Δarm 108.1 s), pero es un artefacto de alineación: el
  desfase de reloj de r2 lo estima el análisis congelado ajustando la trayectoria OT contra la del robot, y r2 pasó casi toda la corrida
  quieto. En los registros a bordo los 4 arman 2.7–3.5 s después de su primer estado y la barrera dio GO a los 4 en 0.87 s. **Lectura
  de Claude: válida-fallida** (ALTO por seguridad tras contacto); se reportan las dos lecturas y NO se repite.
- Vigía `gpt-6-luna` (Codex) lanzado a petición del usuario: sólo lectura, alertas en `despliegue_marco3/vigia_luna/alertas.md`
  (instrucciones sha256 4736b67ed8151b3f…). Marcó la separación r2–r4 como GRAVE (19:09:36).
- Posicionador nuevo a petición del usuario («genera un algoritmo para que llegue a su posición»): `despliegue_marco3/posicionar_ot.py`
  (b17c577841ca7025…) + `despliegue_marco3/puente_mando.py` a bordo (807a11b6a28a9cf8…). Lazo en la laptop con OptiTrack: GIRO en el sitio y luego AVANCE recto
  (ω = 0), sin la combinación giro horario + avance que r4 no ejecuta. Causa del fallo anterior: `serie_correr.posicionar` traslada con
  el nominal si Δ > 0.35 m y sólo afina con ir_a si Δ ≤ 0.40 m; r4 quedó en 0.43 m y no se volvió a mover. Simulación con la zona muerta
  de r4: 4/4 a ≤ 0.10 m en 2–6 s. Primera prueba real (r3, regreso): 0.194 → 0.081 m en 1.2 s. Infraestructura, igual para todos los brazos.
- (~19:30) **Registros mezclados con el 10-dic**: el controlador a bordo AÑADE a `~/v14a/registros/<tag>_rN.jsonl` y el 10-dic se usaron
  las mismas etiquetas (`mrc_ORCA_A_MN_1`…). La corrida 2 quedó con el registro del 10-dic delante (línea rota en la unión) ⇒ el análisis
  falló. Arreglo: en la laptop se dejaron sólo las líneas desde el último `inicio` (originales en `sesion_20261211/mezclados_con_20261210/`);
  en cada robot se movieron los `mrc_*` del 10-dic a `~/v14a/registros/previas_20261210/`. La corrida 1 no estaba mezclada (1 `inicio`).
  Re-análisis: `mrc_ORCA_A_MN_1` válida, M1 4/4, M1_90 4, sin contacto.
- (~19:30) **Decisión del usuario sobre G4′ de BBPSO_A (falla sólo r1, p95 142 ms)**: «se corre tal cual», con los 4 robots. A partir de
  aquí el análisis por corrida lo lleva el vigía luna; Claude sólo opera la serie.
- (~19:27, corrida 4 `mrc_BBPSO_A_MN_1`, observación en vivo a pregunta del usuario) **r4 orbita su meta**: d_meta 0.22–0.29 m con la meta
  a ~85–90° a su derecha (β ≈ −85°); el mando nominal pide v 0.14 con ω −0.55…−0.82 (radio v/ω ≈ 0.17–0.25 m ≈ d_meta) ⇒ círculo
  alrededor de la meta sin entrar; intercala giros en el sitio −1.2 rad/s. Agravado por la zona muerta de r4 al girar a la derecha
  (§132). Es la ley nominal del marco (avance mínimo sin escalar por el error de rumbo), común a todos los brazos; no se toca a media serie.
- (~19:30) corrida 4: ALTO del operador a los 4 tras ~7 min con r4 orbitando su meta a 0.23 m (los demás LLEGO); misma regla operativa que la corrida 1.
- (~19:38) **Regla de cierre por zona** (pedido del usuario: «si está en la zona, se jode, llegó… si es un fix rápido, dale»):
  `despliegue_marco3/cierre_zona.py` (sha256 fb09a89938b921c1…) corre en la laptop junto a cada
  `correr`: si los 4 robots están a ≤ 0.25 m de su meta por OptiTrack (LLEGA_PROT, la misma con la que se mide M1) durante 2 s seguidos,
  manda ALTO a los 4 ⇒ fin de corrida. No cambia controladores, marco ni métricas; sólo evita órbitas o titubeos indefinidos ya dentro
  de la zona en modo --hasta-llegar. Aplica a todos los brazos **desde la corrida 5** (corridas 1–4 sin ella; 1 y 4 cerradas con ALTO a mano).

**§133 [operación] — pausa de la serie y firmware 0.8.4 (Claude, 2026-12-11 ~19:45–19:55, pedido del usuario).**
- Corrida 6 `mrc_V15a_M15_2`: r2 con ALTO por actuación muerta (mando 0.10 m/s, −1.01 rad/s; odometría 0 en ambas ruedas 8 s).
  Usuario: «no está atorado, pero no se mueve». Se pausó la serie (ALTO a los 4 durante el posicionamiento de la corrida 7).
- r4 corrida 4 (odometría de ruedas vs mando): avanza+der pide v 0.13/ω −0.68, logra v 0.05/ω +0.10; giro en sitio der 32 %.
- Diagnóstico (simulador con el PI y la sincronización REALES del firmware, planta con fricción estática; scratchpad simfw):
  mi primera hipótesis (la sincronización de 0.8.3 frena la rueda exterior) NO se reproduce. El límite es el **techo de duty 0.40**
  (`OpenLoopState::kDefaultMaxDuty`) aplicado DESPUÉS del PI: el PI (límites ±1) no se entera, su antiwindup y su bandera `sat`
  quedan ciegos (/status sat=0 con la rueda sin despegar). Con ruedas que despegan a 0.35, el mando avanza+der logra ω −0.16
  (pedido −0.68); con techo 0.70 dentro del PI logra −0.68.
- **Firmware 0.8.4-techo-sync** (`~/diff_robot_custom_fw`, fuentes 0.8.3 en `backup/fw-0.8.3-fuentes-11dic/`): techo por omisión
  0.70; los límites del PI = ±techo (antiwindup y `sat` reales); la sincronización no frena la rueda adelantada si la atrasada está
  saturada. `pio test -e native` 64/64 (2 nuevas); `firmware.bin` sha256 19102da073b76fdb…, copia en `backup/fw-0.8.4-techo-sync/`.
  Flasheado (sólo app 0x10000, LittleFS intacto): r1 y r2 por `flash-hackerboard` (hash verificado, agente activo); r3 y r4 con
  `despliegue_marco3/flashear_084_r34.sh` (el usuario escribe sudo).
- Consecuencia para la comparación: corridas 1–6 con 0.8.3 (techo 0.40), corridas desde la 7 con 0.8.4. Afecta a todos los brazos
  por igual dentro de cada bloque; se reporta como cambio de plataforma a mitad de serie.
- (~20:00) serie reanudada en cadena desde la corrida 6r (repetición de V15a regreso por fallo HW de r2), después 7–16; r3 llevado a mano a su salida por el usuario (teleop_teclado).
- (~20:00) corrida 6r `mrc_V15a_M15_3` (primera con fw 0.8.4): válida, M1 4/4, M1_90 4, Δarm 0.5 s, sin contacto. Desde la corrida 8 (pedido del usuario «reduce el tiempo entre corridas»): traslado nominal sólo si algún robot está a > 0.6 m (si no, sólo afinado OptiTrack), `SERIE_RAPIDA=1` en serie133 (la validez por corrida corre en segundo plano → `<tag>_validez.out`; luna la lee), cierre por zona sostenido 1 s (antes 2 s). Sin cambio en controladores ni métricas.
- (~20:12) **Decisión del usuario**: la corrida 8 `mrc_AVOCADO_A_MN_2` (dispersión de armado 3.52 s > 3 s, M1 4/4, sin contacto) **se toma como válida** («tómala como válida la 8»). Desviación del criterio G-arm registrada. Corrida 9 `mrc_AVOCADO_A_MN_3` sin GO (r4 sin odometría: su Hackerboard se desconectó del USB ~20:01 y ~20:03 y el firmware no volvió a conectar) ⇒ se repite. El usuario atribuye el fallo al software, no al hardware; sospechoso principal: el techo de duty 0.70 de fw 0.8.4 (más corriente).
- (~20:17) r4 reiniciado por el usuario; se canceló el reflasheo a techo 0.55 («no veo la necesidad»): los 4 siguen en 0.8.4 (techo 0.70). r1–r3 sin desconexiones USB con 0.8.4; r4 con 2 durante la corrida 8. Serie reanudada en cadena: 9r, 10–16; chequeo automático de odometría antes de cada corrida (reinicia agente+relevo si falta).
- (~20:16) corrida 9: intentos `mrc_AVOCADO_A_MN_3` y `_4` SIN GO (r4 sin odometría: primero desconexión USB, luego timestamps 21 min atrasados tras reinicio; corregido reiniciando su agente). Ningún robot se movió en esos intentos ⇒ no cuentan como corridas; la corrida 9 es `mrc_AVOCADO_A_MN_5` (GO a los 4). luna lo marca como tercer intento; Claude lo registra como fallos de arranque de infraestructura, no repeticiones de una corrida ejecutada.
- (~20:26) corrida 12 `mrc_ORCA_A_MN_3`: r4 perdió odometría a mitad de corrida (Hackerboard de r4 desconectada del USB 3 veces desde su reinicio ~20:10: ~20:16, ~20:19, ~20:19; r1–r3 ninguna) ⇒ fallo HW, se repite como 12r. Pedido del usuario: 5–10 corridas por método o hasta que diga parar ⇒ serie extendida con bloques intercalados (V15a, BBPSO, AVOCADO, ORCA rotando) después de la 16.
- (~20:27) r4 flasheado con **0.8.4b-techo055** (techo de duty 0.55; sha256 8b187d7002103989…), a petición del usuario («Sí, flashea r4»), por las desconexiones USB repetidas de su Hackerboard con techo 0.70. r1–r3 siguen en 0.8.4 (0.70). Serie relanzada desde 12r (la 12r anterior, interrumpida para flashear, no cuenta).
- (~20:50) OptiTrack: el cuerpo swan03 quedó en (1.39, 1.18, z 0.13) mientras r3 está realmente en (−1.15, −1.06) según su ICP (LLEGO en la corrida 19 `mrc_AVOCADO_A_MN_7`). Por eso la corrida 20 (ORCA_A regreso) no se lanzó (r3 «a 3.38 m») y el afinado no pudo mover a r3. Serie pausada para no mover a r3 con una pose falsa (el lanzador también usa OT como pose inicial). **Decisión del usuario:** la corrida 19 se toma como válida para la comparación.
- (~20:58) Corrección: OptiTrack tenía razón; el que estaba mal era el ICP a bordo de r3 (se creía en (−1.15, −1.06) y estaba en (1.39, 1.18), junto a r2). r3 reportó LLEGO en la corrida 19 con esa pose falsa (el usuario la mantiene como válida). El usuario llevó a r3 a su esquina con teleop; serie reanudada desde la corrida 20.
- (~20:53) Corrida 20 (ORCA_A regreso) NO se corrió: el afinado (posicionar_ot) movió mal a r2 y r3 porque usa el rumbo de OptiTrack y los cuerpos swan02/swan03 reportan inclinación ~90° (orientación OT inservible para ellos; OT sólo sirve para posición). r2 terminó en (1.04, 1.65) y r3 en (0.10, −1.46). La serie además saltó a la 21 en vez de detenerse; corregido: ahora se detiene si una corrida no se lanza. El usuario reposiciona r2/r3 con teleop.
- (~21:03) Corrida 22 (V15a regreso, `mrc_V15a_M15_7`): r2 bloqueado ~2 min junto a la pared oeste en (−1.64, −0.72) (OT confirma), meta a 0.66 m detrás (β ≈ 126°), una pista estática (la pared) a 0.55 m; la política V15a emitía u_N = (0, 0) de forma sostenida (también vio ESCUDO). Interbloqueo de la política, no fallo de HW. ALTO a los 4 ⇒ r2 NO LLEGÓ (resultado del método).
- (~21:10) **Cierre de la serie física 2026-12-11 (decisión del usuario: «ya hay suficientes corridas»).** Corrida 23 no se corrió. Válidas por método (GO a los 4, sin fallo HW; la 8 = AVOCADO_2 por decisión del usuario pese a Δarm 3.5 s):
  - V15a|M15: 5 (V15a_3–7), M1 19/20 (r2 bloqueado en V15a_7 por política u=0 frente a la pared). V15a_1 = válida fallida a juicio de Claude (2/4, contacto r2–r4; Δarm 108 s es artefacto); V15a_2 = fallo HW r2 (fw 0.40 techo).
  - ORCA_A|MN: 6 (ORCA_1, 2, 4–7), M1 23/24. ORCA_3 = fallo HW r4 (sin registro).
  - AVOCADO_A|MN: 5 (AVOCADO_1, 2*, 5–7), M1 19/20 (en AVOCADO_7 r3 reportó LLEGO con ICP falso; OT lo cuenta como no llegado). AVOCADO_3/4 = sin GO (r4 sin odometría), no son corridas.
  - BBPSO_A|MN: 5 (BBPSO_1–5), M1 18/20.
  Firmware al cierre: r1–r3 0.8.4-techo-sync (0.70), r4 0.8.4b-techo055 (0.55). Fuente del firmware en ~/diff_robot_custom_fw quedó en 0.8.4b (0.55). El afinado automático se desactivó a las 20:55 (rumbo OT de r2/r3 inservible). luna dejó de vigilar a las 20:41 (fin del plan de 16); corridas 17–22 sin vigía.
- (~21:15) Análisis final `analizar_fisico_m3 --tags` (todas las corridas con GO; excluye AVOCADO_3/4 sin GO y ORCA_3 sin registro r4) → `despliegue_marco3/resultados/fisico_m3/sesion_20261211/metricas.json`. Resumen de válidas (script; AVOCADO_2 fuera por Δarm 3.5 s, el usuario la cuenta como válida): V15a|M15 5 corridas, M1 19/20, M1_90 19, T llegada mediana 38.5 s, escudo 0.22; AVOCADO_A 4, 15/16, 15, 41.4 s, 0.31; BBPSO_A 5, 18/20, 16, 46.5 s, 0.09; ORCA_A 6, 23/24, 15, 67.8 s, 0.39. Contactos con OT confiable: 0 en todos. Resultado descriptivo (n pequeño), sin prueba confirmatoria.
