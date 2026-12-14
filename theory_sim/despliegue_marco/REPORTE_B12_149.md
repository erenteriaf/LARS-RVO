# Paquete 2: comparadores adaptados a la plataforma (B-P / B-A), banco 149 M

Prerregistro: `project_findings.md` §AAAAAA-130 + enmienda 1 (A1–A13), escrito antes de correr. Las configuraciones ajustadas y los
hashes de los tres scripts se congelaron antes de tocar 149 M. Evaluación única en 149 M (reserva, nunca usada):
- 17 brazos × 2000 episodios pareados, marco MN;
- 0 episodios con error en todos los brazos;
- las huellas del JSON de resultados coinciden con las del congelado.

**Auditoría Opus de los resultados: APROBADO-CONDICIONADO, nada bloqueante.**
- Recalculó desde el JSON las primarias, f_X, las secundarias de atribución, la tabla por N y la tabla por brazo: todo coincide.
- Verificó hashes, que 149 M no se usó antes y que no hay contaminación entre brazos en el pool de procesos.
- Sus condiciones 1–7 (redacción e interpretación) y recomendaciones 8–13 están aplicadas en esta versión.
- Lo que no estaba prerregistrado se marca **(descriptivo, no prerregistrado)**.

## La pregunta

En 148 M, V15a|MN superó a ORCA, AVOCADO y BB-PSO por +35, +35 y +21 pp de éxito real. La revisión de comité (R1/R2,
`REVISION_METODOLOGIA_148.md`) señaló un problema: N13 lleva constantes elegidas para el SWAN y los comparadores no.
- **N13:** seguimiento T 1.4 s, radio de par 0.41–0.49 m, horizonte móvil 3–6 s.
- **Comparadores:** T 0.35 s, radio de par 0.66 m, τ 2.5 s.

Además, su reajuste `_R` se hizo en otro simulador. ¿Cuánto de la brecha sobrevive cuando los comparadores reciben las mismas
constantes de plataforma (B-P) o un ajuste propio en el MISMO marco (B-A)?

## Qué se comparó

Todos los brazos usan el marco neutro MN: la misma percepción, pose de creencia, escudo EN, C5n, escenas y semillas. Sólo cambian el
planificador, sus parámetros y, en los brazos `_Ae`, la envoltura C1/C2.

| brazo | qué es |
|---|---|
| `V15a` | N13 + política RL V15-α (sin reajustar en MN) |
| `B1` | N13 sin RL (con envoltura C1/C2, como en 148 M) |
| `B1s` | N13 sin RL y SIN envoltura C1/C2 |
| `X` | configuración literal del artículo (réplica de 148 M) |
| `X_P` | literal + constantes de plataforma de N13: T 1.4, r 0.18, ε_max 0.05 ⇒ radio de par 0.46 m |
| `X_PH` | X_P + horizontes de N13 (τ 4.7, τ_obst 0.75); sólo ORCA y AVOCADO |
| `X_A` | **ajustado en MN** sobre 147 M (abajo); es el comparador de las primarias |
| `X_Ae` | X_A + envoltura C1/C2 de N13 |

X ∈ {ORCA, AVOCADO, BB-PSO}. Celdas como en 148 M: σ heterogéneo 600, extremos 600, iguales 400, GUI Intercambio ×4 400.

### El ajuste (desarrollo en 147 M, no inferencia)

El presupuesto fue igual para los tres métodos:
- **Etapa 1:** 36 configuraciones por método × 120 episodios pareados.
  - Semillas: literal, X_P y el mejor de `ajuste.json`. En BB-PSO la tercera es su _R, con |RV| = 50 literal (A10).
  - Después, 5 puntos de hipercubo latino y 28 de optimización bayesiana (GP Matérn 5/2 + EI).
  - Los espacios incluyen r ∈ [0.15, 0.23] y T hasta 2 s.
- **Criterio:** Q = exito_real − 10·max(0, c − 0.005).
- **Etapa 2:** el top-3 de cada método se re-evaluó en 500 episodios nuevos de 147 M; X_A = el máximo Q ahí. En total, 5 820 episodios
  de ajuste por método.

| método | Q literal | Q X_P | mejor Q etapa 1 | Q etapa 2 (elegido) | configuración elegida |
|---|---|---|---|---|---|
| ORCA | 0.283 | 0.167 | 0.767 | 0.692 | T 1.35, ε 0.107, r 0.177, τ 5.25, τ_obst 1.87 |
| AVOCADO | 0.292 | 0.175 | 0.725 | 0.670 | T 1.76, ε 0.112, r 0.220, τ 3.31, τ_obst 3.58, a 1.13, κ 8.19, ε_e 4.60, δ 0.53 |
| BB-PSO | 0.508 | 0.200 | 0.725 | 0.724 | T_nh 0.67, ε 0.099, r 0.171, d_safe 0.80, α 2.61, β 6.26, T_h 2.24 |

- Ninguna elección quedó en la frontera del espacio (< 2 %).
- La compuerta G-130b pasó exactamente en los 6 brazos.
- **De la etapa 1 a la 2 hubo regresión a la media:** −7.5 / −5.5 / −0.1 pp. Muchas configuraciones de la etapa 1 tenían Q1 entre 0.68 y
  0.77, una meseta en la que la elección la domina el ruido. Esto apoya leer X_A como cota inferior.
- La etapa 2 predijo bien 149 M: X_A da 0.688 / 0.671 / 0.695 de éxito real. BB-PSO queda 2.9 pp por debajo (0.724 en la etapa 2).

## Resultado principal (primarias)

| comparación | Δ exito_real [IC 97.5 %] | p Holm | Δ contactos [IC] | no inferior | veredicto | escalera |
|---|---|---|---|---|---|---|
| V15a − ORCA_A | **+5.9 pp** [+3.5, +8.5] | 0.0007 | +0.05 pp [−0.24, +0.38] | sí | **supera** | entre escalones (B por punto) |
| V15a − AVOCADO_A | **+7.6 pp** [+5.1, +10.2] | 0.0007 | +0.05 pp [−0.24, +0.38] | sí | **supera** | B |
| V15a − BBPSO_A | **+5.2 pp** [+2.7, +7.6] | 0.0007 | 0.00 pp [−0.33, +0.33] | sí | **supera** | entre escalones (B por punto) |

n = 2000 pares por comparación. El p unilateral es el mínimo del bootstrap (1/4001) en los tres.

Contactos: cada X_A tuvo 0 (ORCA, AVOCADO) o 1 (BB-PSO), frente a 1 de V15a. Con tasas cercanas a 0 % la no inferioridad es casi
automática; la seguridad la aporta sobre todo el marco (escudo EN).

**Lectura prerregistrada.** V15a supera a los tres comparadores ajustados según la regla completa. La ventaja es de +5 a +8 pp, no de
+21 a +35:
- **Escalón B, «ventaja parcial», en los tres** por estimación puntual.
- **Para ORCA y BB-PSO el IC cruza +5 pp:** se informa «entre escalones B y C».
- Como X_P empeora frente al literal, la «adaptación a la plataforma» del escalón B se lee como «configuración (plataforma +
  parámetros)», igual que la reformulación A5 del escalón C. Es una aclaración; el veredicto no cambia.

### Cuánto de la brecha frente a los literales cierra el ajuste

f_X = (X_A − X)/(V15a − X) es la fracción de la brecha frente al literal que cierra el ajuste en el mismo banco (secundaria A5). Se mide
sobre la brecha en 149 M, que replica la de 148 M:

| método | brecha frente al literal (V15a − X) | ganancia del ajuste (X_A − X) | **f_X** [IC 97.5 %] |
|---|---|---|---|
| ORCA | +37.9 pp | +32.0 pp | **0.84** [0.79, 0.90] |
| AVOCADO | +38.0 pp | +30.3 pp | **0.80** [0.74, 0.86] |
| BB-PSO | +20.9 pp | +15.8 pp | **0.75** [0.65, 0.86] |

**El ajuste en el mismo marco cierra el 84 / 80 / 75 % de la brecha frente a los literales** (IC 97.5 %: 79–90 / 74–86 / 65–86 %).

## Tabla por brazo (2000 episodios cada uno)

| brazo | éxito (creencia) | **exito_real** | robots que llegan | contactos | T restringido (s) | P_ok | fracción con escudo |
|---|---|---|---|---|---|---|---|
| V15a | 0.936 | **0.747** | 0.979 | 0.05 % | 31.9 | 0.53 | 0.25 |
| B1 | 0.942 | 0.751 | 0.980 | 0 | 32.8 | 0.42 | 0.25 |
| B1s | 0.946 | 0.757 | 0.982 | 0.05 % | 30.2 | 0.40 | 0.24 |
| ORCA | 0.498 | 0.368 | 0.577 | 0 | 65.1 | 0.38 | 0.13 |
| AVOCADO | 0.503 | 0.367 | 0.578 | 0 | 65.1 | 0.39 | 0.13 |
| BB-PSO | 0.718 | 0.537 | 0.801 | 0 | 57.2 | 0.50 | 0.16 |
| ORCA_P | 0.275 | 0.219 | 0.306 | 0.30 % | 72.4 | 0.36 | 0.74 |
| AVOCADO_P | 0.278 | 0.226 | 0.310 | 0.30 % | 72.2 | 0.37 | 0.74 |
| BBPSO_P | 0.378 | 0.242 | 0.666 | 1.30 % | 61.0 | 0.74 | 0.41 |
| ORCA_PH | 0.329 | 0.272 | 0.366 | 0 | 69.1 | 0.37 | 0.61 |
| AVOCADO_PH | 0.323 | 0.269 | 0.362 | 0 | 69.8 | 0.39 | 0.61 |
| **ORCA_A** | 0.859 | **0.688** | 0.897 | 0 | 44.0 | 0.40 | 0.32 |
| **AVOCADO_A** | 0.854 | **0.671** | 0.920 | 0 | 45.7 | 0.40 | 0.28 |
| **BBPSO_A** | 0.911 | **0.695** | 0.969 | 0.05 % | 41.0 | 0.61 | 0.16 |
| ORCA_Ae | 0.829 | 0.655 | 0.874 | 0 | 46.6 | 0.40 | 0.34 |
| AVOCADO_Ae | 0.806 | 0.623 | 0.888 | 0 | 49.4 | 0.39 | 0.29 |
| BBPSO_Ae | 0.725 | 0.545 | 0.891 | 0.05 % | 53.1 | 0.70 | 0.15 |

La réplica de los literales es consistente con 148 M: 0.368 / 0.367 / 0.537 en 149 M frente a 0.379 / 0.380 / 0.526 (V15a: 0.747 frente a
0.732). Las semillas son distintas y las diferencias están dentro del error muestral.

P_ok (respeto a la prioridad σ) es descriptivo, no prerregistrado aquí: V15a − B1 = +10.8 pp [+8.2, +13.4], calculado por el auditor.

## Secundarias (descriptivas, IC 97.5 %)

### ¿De dónde viene la ventaja residual?

| comparación | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| B1s − X_A (N13 sin RL ni C1/C2) | +7.0 [+4.4, +9.4] | +8.6 [+6.0, +11.3] | +6.2 [+3.7, +8.6] |
| B1 − X_A | +6.4 [+3.9, +8.9] | +8.1 [+5.6, +10.5] | +5.7 [+3.3, +8.2] |
| X_Ae − X_A (la envoltura en el comparador) | −3.2 [−5.7, −0.7] | −4.9 [−7.2, −2.4] | −14.9 [−17.5, −12.4] |
| V15a − X_Ae | +9.1 [+6.6, +11.7] | +12.4 [+9.9, +15.1] | +20.2 [+17.5, +22.7] |

| comparación | Δ exito_real |
|---|---|
| V15a − B1 (aporte del RL) | −0.4 pp [−2.5, +1.6] |
| B1 − B1s (aporte de la envoltura C1/C2 a N13) | −0.5 pp [−2.5, +1.5] |

- **La ventaja residual no se explica por el RL ni por C1/C2:** la conserva N13 sin ambos (B1s). No se detecta aporte del RL en éxito
  (como en 148 M), ni de C1/C2 a N13. Es atribuible al planificador N13 tal como se desarrolló para esta plataforma y este simulador
  (V13–V15).
- **C1/C2 tampoco ayuda a los comparadores.** Añadida sin reajuste a los X_A, los empeora (−3 / −5 / −15 pp), así que no explica la
  ventaja residual. No se probó un X ajustado con la envoltura puesta. La primaria (X_A sin envoltura) es la comparación justa.

### La traducción parcial de plataforma empeora

| comparación | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| V15a − X_P (prerregistrada) | +52.8 [+50.0, +55.4] | +52.1 [+49.3, +54.7] | +50.4 [+47.7, +53.1] |
| X_P − X (prerregistrada) | −14.9 [−17.3, −12.4] | −14.1 [−16.6, −11.6] | −29.5 [−32.3, −26.8] |
| X_A − X_P (en el script congelado) | +46.9 [+44.2, +49.6] | +44.5 [+41.6, +47.4] | +45.3 [+42.4, +48.0] |
| X_PH − X (por medias; descriptivo, no prerregistrado) | −9.6 | −9.8 | — |

Poner sólo T 1.4 y el radio de N13 sobre los parámetros literales (X_P) baja el éxito real 14–30 pp. Con los horizontes de N13 (X_PH) se
recupera un poco, pero sigue por debajo del literal. El escudo actúa mucho más (fracción 0.61–0.74 frente a 0.13).

Los parámetros de cada método están acoplados entre sí: copiar constantes de N13 no adapta el método, y sólo el ajuste conjunto lo hace.
Para el paper: **X_P no es «el comparador adaptado»**; lo es X_A.

### Heterogeneidad por número de robots y celda (secundaria prerregistrada, R9)

Δ exito_real V15a − X_A [IC 97.5 %].
- Las medias por N salen del script congelado.
- Los IC son de `post148/porN_ic.py`, escrito DESPUÉS de ver esas medias para completar la secundaria prerregistrada («por N y celda,
  con IC 97.5 %»). Usa el mismo bootstrap estratificado.
- No hay corrección por multiplicidad: son 7 IC distintos por comparador, 21 frente a los X_A. Con Bonferroni sobre 21, ninguno de
  N = 2 ni N = 3 excluye 0, y AVOCADO N = 4 tampoco ([−2.5, +16.3], calculado por el auditor).

| grupo (n) | ORCA_A | AVOCADO_A | BBPSO_A |
|---|---|---|---|
| N = 2, celdas mezcla (706) | +0.8 [−1.7, +3.5] | +3.4 [+0.6, +6.4] | +2.3 [−0.7, +5.2] |
| N = 3 (501) | −1.6 [−6.6, +3.4] | +3.6 [−1.8, +8.8] | +1.4 [−3.6, +6.2] |
| N = 4 (393) | +10.2 [+3.6, +16.8] | +6.6 [+0.3, +13.0] | +9.4 [+2.8, +16.3] |
| GUI Intercambio ×4 (400) | +20.3 [+13.8, +27.0] | +21.0 [+14.5, +27.8] | +11.0 [+4.5, +17.5] |

Por celda (exito_real de V15a − X_A):

| celda | ORCA_A | AVOCADO_A | BBPSO_A |
|---|---|---|---|
| heterogéneo | +1.3 [−2.8, +5.5] | +3.8 [−0.7, +8.3] | +3.2 [−1.3, +7.7] |
| extremos | +4.8 [+0.7, +9.2] | +4.8 [+1.0, +8.8] | +6.2 [+1.8, +10.3] |
| iguales | +0.3 [−4.8, +5.5] | +4.0 [−1.3, +9.2] | +1.0 [−4.3, +6.0] |
| GUI ×4 | +20.3 [+13.8, +27.0] | +21.0 [+14.5, +27.8] | +11.0 [+4.5, +17.5] |

Éxito real por N (descriptivo, no prerregistrado):

| brazo | N = 2 | N = 3 | N = 4 | GUI ×4 |
|---|---|---|---|---|
| V15a | 0.874 | 0.741 | 0.588 | 0.688 |
| ORCA_A | 0.865 | 0.756 | 0.486 | 0.485 |
| AVOCADO_A | 0.840 | 0.705 | 0.522 | 0.477 |
| BBPSO_A | 0.851 | 0.727 | 0.494 | 0.578 |

**La ventaja se concentra en el intercambio simétrico de cuatro robots (+11 a +21 pp) y, en menor medida, en cuatro robots en escenas
mezcla (+7 a +10 pp).**
- Con dos o tres robots la diferencia es pequeña: estimaciones de −1.6 a +3.6 pp, con límite superior del IC 97.5 % ≤ +9 pp.
- Frente a AVOCADO_A, N = 2 da +3.4 [+0.6, +6.4], que excluye 0 sin corrección.
- No es una prueba de equivalencia.

En las tres celdas mezcla juntas (descriptivo, no prerregistrado, calculado por el auditor), la ventaja es:

| | ORCA | AVOCADO | BB-PSO |
|---|---|---|---|
| Δ en celdas mezcla [IC 97.5 %] | +2.4 [−0.1, +4.9] | +4.3 [+1.6, +6.9] | +3.8 [+1.1, +6.4] |
| parte de la brecha global que aporta la GUI ×4 (el 20 % de los episodios) | 68 % | 55 % | 42 % | Ese escenario estaba en el banco de ajuste (24 de 120 episodios), así que los comparadores tuvieron la oportunidad de
adaptarse a él.

### Tiempo

V15a llega antes que los comparadores ajustados: T restringido 31.9 s frente a 44.0 / 45.7 / 41.0 s.
- ΔT = −12.0 [−13.0, −11.0], −13.8 [−14.7, −12.8] y −9.1 [−9.7, −8.4] s (IC calculados por el auditor; descriptivo).
- Parte de esto es mecánico: un episodio fallido cuenta T_max.
- La medida primaria es el éxito real; el tiempo es secundario.

## Respuesta a la pregunta

1. **Por la escalera prerregistrada: escalón B (ventaja parcial) en los tres; ORCA y BB-PSO entre B y C** (el IC cruza +5 pp). En
   términos relativos (secundaria A5), el ajuste en el mismo marco cierra el 75–84 % de la brecha frente a los literales (IC 97.5 %
   65–90 %).
2. **Sigue habiendo una ventaja de N13, menor y localizada.**
   - V15a supera a los tres comparadores ajustados por +5 a +8 pp sin más contactos (regla prerregistrada completa, Holm sobre 3).
   - La ventaja se concentra en el intercambio simétrico de cuatro robots y, en menor medida, en cuatro robots en escenas mezcla.
   - Con dos o tres robots la diferencia es pequeña (≤ +9 pp en el límite superior del IC).
3. **La ventaja residual no se explica por el RL ni por C1/C2:** la conserva N13 sin ambos (B1s). Es atribuible al planificador N13 tal
   como se desarrolló para esta plataforma y este simulador (V13–V15).
4. **El ajuste de los comparadores es una cota inferior.** +5 a +8 pp es la ventaja frente a ese ajuste, no frente al mejor posible de
   cada método.
   - Los comparadores tuvieron 36 configuraciones por método (28 de optimización bayesiana) más la re-evaluación de las 3 mejores
     (5 820 episodios por método).
   - N13 tuvo el desarrollo V13–V15 en esta plataforma.

### Redacción propuesta para el paper (sustituye a «+21 a +35 pp»)

> «En un marco común con capas neutras, y con cada comparador ajustado en el mismo marco y con el mismo criterio (36 evaluaciones, 28 de
> ellas de optimización bayesiana, más una segunda etapa de validación en episodios nuevos), el planificador N13 supera a ORCA, AVOCADO
> y BB-PSO por 5–8 puntos de éxito real sin más contactos (bootstrap pareado, Holm; no inferioridad con margen de 0.5 pp). La ventaja se
> concentra en el intercambio simétrico de cuatro robots (+11 a +21 puntos) y, en menor medida, en cuatro robots en escenas mixtas; con
> dos o tres robots la diferencia es pequeña. Frente a las configuraciones publicadas la brecha es de 21–38 puntos, pero el ajuste cierra
> entre el 75 % y el 84 % de ella (IC 97.5 % 65–90 %). No detectamos efecto de la política aprendida en el éxito; sí aumenta el respeto a
> la prioridad σ (P_ok +11 puntos, descriptivo).»

La comparación con los literales puede quedar como secundaria, con la advertencia de que esas configuraciones se publicaron para otra
plataforma.

## Qué implica para las corridas físicas del paquete 2

**Corrección (2026-12-09, después de la auditoría):** la primera versión decía «con 2 robots». La escena física del paquete 2
(`DIA_MARCO.md`) es el **intercambio diagonal con 4 robots**, con plan congelado y 90 s. El error es mío y la auditoría no lo detectó.

- **El comparador físico debe ser X_A**, no el literal: con el literal la comparación física repetiría el problema de R1/R2.
  - Hoy el paquete a bordo sólo conoce los planificadores con que se congeló (literal y _R).
  - Hace falta una ruta a bordo para X_A en `post148/`, con paridad contra la simulación, sin tocar los congelados.
- **La celda de simulación más cercana es la GUI Intercambio ×4.** Ahí está la mayor ventaja frente a los ajustados:
  - V15a − ORCA_A +20.3 [+13.8, +27.0];
  - V15a − AVOCADO_A +21.0 [+14.5, +27.8];
  - V15a − BBPSO_A +11.0 [+4.5, +17.5];
  - con éxito real de V15a 0.69 frente a BBPSO_A 0.58.
  - Esa celda varía las escenas; la escena exacta del arena no está simulada. Falta la predicción B5 (bandas de M1 llegada y M2 giro
    en el sitio por brazo).
- **Con 2–4 corridas el físico sigue siendo una demostración descriptiva.** Con 0.69 frente a 0.58 por episodio, ni siquiera un orden
  limpio de éxitos distinguiría a los brazos. Lo que sí puede verse es el mecanismo, por ejemplo la fracción de giro en el sitio, si B5
  predice bandas que no se solapan.
- **Sigue pendiente de 148:**
  - prerregistro físico con script de análisis y su hash, y orden ABBA sorteado;
  - el problema de comando de r4;
  - tiempos de BB-PSO + EN en la Jetson (BBPSO_A cuesta 15 s de CPU por episodio en el laptop, 5× ORCA_A);
  - las predicciones B5.

## Limitaciones

- **Asimetría de presupuesto, a favor de N13.**
  - N13 lleva el desarrollo V13–V15 en esta plataforma.
  - Los comparadores tuvieron 36 configuraciones y una re-evaluación del top-3 (5 820 episodios por método).
  - Que V15a corra en MN fuera de la distribución de su entrenamiento no compensa la asimetría: el RL no importa para el éxito
    (V15a ≈ B1 ≈ B1s).
- **Ventaja local.** N13 se desarrolló y calibró en este simulador, con su percepción y sus pistas fantasma.
  - Eso incluye la familia de intercambio ×4 de la GUI, donde se concentra la ventaja: entró en la calibración de V15 (MET-8) y en su
    confirmatorio §109.
  - Los comparadores sólo la vieron en 24 de 120 episodios del ajuste, con una configuración única para todas las celdas.
  - Parte de los +5–8 pp puede ser específica del simulador; sólo el físico lo separa.
- **Estructura no traducible.** Los comparadores no tienen análogos del horizonte móvil τ_d(α), las pistas quietas duras ni el crucero
  de N13 (A2). Es otra razón para leer X_A como cota inferior.
- **Peso de la celda GUI ×4.** La primaria depende de la mezcla de celdas prerregistrada: la GUI pesa el 20 % de los episodios y aporta
  el 42–68 % de la brecha.
- **La envoltura C1/C2 se añadió a los X_A sin reajustarlos con ella puesta.**
- **Sólo marco MN.** No se evaluó X_A en M15 ni en M0.
- **El GP con longitud fija y 36 evaluaciones** (A11) hace que en AVOCADO (9 dimensiones) la búsqueda sea casi aleatoria. Un ajuste más
  largo podría cerrar parte de los +5 a +8 pp.
- **Resolución de Q** (A13): con 120 episodios un contacto cuesta 3.3 pp de Q. En 149 M los X_A tienen 0–1 contactos, así que no afectó la
  elección en la práctica.
- **El desglose por N y celda es descriptivo**, sin corrección por multiplicidad (7 IC distintos por comparador, 21 frente a los X_A).
  La celda GUI ×4 sólo existe con 4 robots y con σ extremos, así que «N = 4» y «simetría» no se separan del todo.
- **Sólo simulación.**

## Archivos

Todo en `despliegue_marco/`:

| contenido | archivos |
|---|---|
| ajuste 147 M | `resultados/b12_ajuste_147.json` / `.out`, `resultados/b12_etapa2_147.json` / `.out`, `resultados/b12_compuerta_b.out` |
| episodios 149 M | `resultados/sim_149_b12.json`, `resultados/sim_149_b12.out` |
| análisis | `resultados/sim_149_b12.analisis.json` / `.out`, `resultados/sim_149_b12.porN_ic.json` / `.out` |
| código | `post148/b12.py` (ajuste), `post148/b12_enm.py` (etapa 2, compuerta, 149 M), `post148/analizar_b12.py` (primarias), `post148/porN_ic.py` (IC por N y celda) |
