# Paquete 2 (marco común): estudio en simulación, banco 148 M

Prerregistro: `project_findings.md` §AAAAAA-129, con las enmiendas 1–3, el n fijado y las declaraciones del auditor, todo escrito ANTES
de tocar 148 M. Corrida: 2026-12-08, 01:05–03:19 los primarios y 03:19–04:08 los secundarios. Código congelado en
`resultados/hashes_estudio_148.sha256`, verificado intacto al terminar los primarios. Hubo 0 episodios con error.

**Auditoría Opus de los resultados (fase 4): APROBADO-CONDICIONADO.** Recalculó los números clave desde los JSON y coinciden.
- Sus cuatro condiciones (H1–H4) y las recomendaciones H5–H8 están aplicadas en esta versión.
- Los análisis añadidos por la auditoría se marcan como **sensibilidad / exploratorio (no prerregistrado)**. Se declararon en findings
  antes de correrlos.
- Los veredictos primarios NO cambian.

## Qué se comparó

Todos los brazos usan el MISMO framework de V15:
- la misma percepción;
- la misma pose de creencia;
- los mismos desconocidos y la misma llegada;
- la misma planta y las mismas escenas y semillas, con episodios pareados entre brazos.

Sólo cambian el planificador y las capas.

| | |
|---|---|
| **Planificadores** | `V15a`: N13 + política RL V15-α. `B1`: N13 sin RL. `B1h`: N13 + regla α(σ) a mano. `ORCA`, `AVOCADO`, `BBPSO`: config literal del artículo. |
| **Marcos** | `M15`: capas de V15 tal cual (E13 + C1, C2, C3, C5). `MN`: capas neutras (escudo EN con márgenes físicos que sólo frena + C5 neutra por falta de progreso). |

Celdas: σ heterogéneo (600), extremos (600), iguales (400) y la GUI Intercambio ×4 con extremos (400), es decir 2000 episodios por brazo.

**Medida primaria: `exito_real`**. Un episodio cuenta como éxito sólo si se cumplen las tres condiciones:
- todos los robots llegan;
- ninguno tiene contacto;
- cada robot llegó a su meta VERDADERA, no sólo a la que creía.

Regla prerregistrada: «V15a supera a X en el marco F» exige las dos cosas:
- **Éxito:** el límite inferior del IC 97.5 % de Δexito_real es > 0 (Holm sobre 6).
- **Contactos:** el límite superior de Δcontactos (Newcombe pareado, Bonferroni) es ≤ +0.5 pp.

## Resultado principal

| marco | comparación | Δ exito_real [IC 97.5 %] | Holm | Δ contactos [IC] | no inferior (≤ 0.5 pp) | veredicto |
|---|---|---|---|---|---|---|
| M15 | V15a − ORCA | **+0.541** [0.516, 0.568] | rechaza | +0.25 pp [−0.14, +0.76] | no | **no se demuestra** |
| M15 | V15a − AVOCADO | **+0.543** [0.517, 0.570] | rechaza | +0.25 pp [−0.14, +0.76] | no | **no se demuestra** |
| M15 | V15a − BBPSO | **+0.549** [0.524, 0.576] | rechaza | +0.20 pp [−0.23, +0.72] | no | **no se demuestra** |
| MN | V15a − ORCA | **+0.352** [0.327, 0.379] | rechaza | +0.05 pp [−0.30, +0.44] | sí | **SUPERA** |
| MN | V15a − AVOCADO | **+0.352** [0.326, 0.380] | rechaza | +0.05 pp [−0.30, +0.44] | sí | **SUPERA** |
| MN | V15a − BBPSO | **+0.206** [0.180, 0.232] | rechaza | +0.05 pp [−0.30, +0.44] | sí | **SUPERA** |

En el marco NEUTRO, V15a supera a los tres comparadores según la regla prerregistrada completa.

En el marco de V15 (M15) la ventaja en éxito es todavía mayor (+0.54). Aun así, la no inferioridad en contactos NO se demuestra con el
margen de 0.5 pp. V15a tuvo 5 episodios con contacto de 2000 y los comparadores 0–1. El margen que sí se alcanza es ≈ 0.8 pp, y la
regla dice que se informe así. Este veredicto se mantiene: la definición de contacto quedó congelada antes de ver los datos.

**Qué mide «contacto» (auditoría, H1).** La medida primaria suma dos tipos:
- **Robot–robot:** con la HUELLA real orientada del robot (el polígono del CAD + 0.01 m).
- **Con estructura (paredes y cubos):** con el DISCO circunscrito R_B = 0.230 m, que el entorno v15 usa para la estructura. Es
  conservador.

De los 5 contactos de V15a|M15, 4 son con la estructura y 1 entre robots. En los primarios de M15 y MN hay 18 episodios con contacto de
estructura. Los re-ejecuté de forma determinista y comprobé la huella real contra la estructura:
- **El disco penetra entre 0.0 y 12 mm.**
- **La huella real estaba fuera en los 18:** a 5.6 mm como mínimo y a ~0.1 m típicamente, en el instante del contacto del disco. Ese
  contacto termina el episodio.

Hice dos análisis de sensibilidad, declarados antes de correrlos y no prerregistrados en origen:
- **(a) La regla primaria con sólo contactos robot–robot.** M15 pasaría a cumplir la no inferioridad: límite superior 0.44 / 0.44 /
  0.39 pp ≤ 0.5. MN: 0.35 pp.
- **(b) Con huella real también frente a la estructura.** Ninguno de los 4 contactos de estructura de V15a era un toque de la huella
  al terminar el episodio. Qué habría pasado si el episodio hubiera seguido no se observa.

En ese sentido, «no se demuestra» en M15 se debe a contactos del disco R_B que no eran toques de la huella cuando se detectaron.

Los comparadores tienen 0–1 contactos. En M15 pasan el 55 % del tiempo parados y el 62–67 % de sus episodios acaban por tiempo agotado.

### Tabla por brazo (2000 episodios cada uno)

| brazo | éxito (creencia) | **exito_real** | robots que llegan | contactos | T restringido (s) | tiempo agotado | P_ok | giro en sitio | fracción con escudo | C5 / C5n |
|---|---|---|---|---|---|---|---|---|---|---|
| V15a\|M15 | 0.957 | **0.784** | 0.986 | 0.25 % | 29.3 | 4.1 % | 0.561 | 0.058 | 0.167 | 1560 / – |
| B1\|M15 | 0.958 | **0.786** | 0.985 | 0.30 % | 30.4 | 4.0 % | 0.429 | 0.055 | 0.167 | 1880 / – |
| B1h\|M15 | 0.955 | **0.780** | 0.985 | 0.30 % | 30.6 | 4.3 % | 0.509 | 0.056 | 0.165 | 1696 / – |
| ORCA\|M15 | 0.367 | **0.242** | 0.458 | 0 | 72.0 | 63.3 % | 0.396 | 0.278 | 0.059 | 1232 / – |
| AVOCADO\|M15 | 0.378 | **0.241** | 0.462 | 0 | 71.7 | 62.2 % | 0.404 | 0.278 | 0.058 | 1193 / – |
| BBPSO\|M15 | 0.331 | **0.234** | 0.559 | 0.05 % | 73.3 | 67.0 % | 0.730 | 0.181 | 0.057 | 1023 / – |
| V15a\|MN | 0.929 | **0.732** | 0.977 | 0.05 % | 32.1 | 7.0 % | 0.554 | 0.068 | 0.251 | – / 1788 |
| B1\|MN | 0.939 | **0.732** | 0.980 | 0.10 % | 33.0 | 6.0 % | 0.424 | 0.062 | 0.250 | – / 1562 |
| B1h\|MN | 0.932 | **0.729** | 0.978 | 0.15 % | 33.1 | 6.7 % | 0.488 | 0.062 | 0.251 | – / 1669 |
| ORCA\|MN | 0.507 | **0.379** | 0.581 | 0 | 65.0 | 49.3 % | 0.382 | 0.451 | 0.130 | – / 15697 |
| AVOCADO\|MN | 0.512 | **0.380** | 0.586 | 0 | 64.6 | 48.8 % | 0.378 | 0.449 | 0.129 | – / 15545 |
| BBPSO\|MN | 0.711 | **0.525** | 0.797 | 0 | 57.6 | 28.9 % | 0.488 | 0.307 | 0.159 | – / 12962 |

Notas sobre la tabla:
- **Éxito de creencia frente a `exito_real`.** La diferencia (≈ 17–20 pp en los brazos N13, 10–19 pp en los comparadores) son episodios
  donde todos «llegaron» según su localización, pero alguno quedó lejos de su meta verdadera. Se debe sobre todo a la localización
  compartida, pero varía entre 10 y 20 pp según el brazo: depende también de cómo se acerca cada planificador y de la llegada C3. No se
  ha descompuesto.
- **P_ok de ORCA/AVOCADO es descriptiva:** estos métodos ignoran σ (declaración H10).

### Por celda (exito_real)

| brazo | heterogéneo | extremos | iguales | GUI ×4 |
|---|---|---|---|---|
| V15a\|M15 | 0.790 | 0.805 | 0.775 | 0.752 |
| B1\|M15 | 0.807 | 0.798 | 0.777 | 0.745 |
| ORCA\|M15 | 0.290 | 0.305 | 0.312 | 0.007 |
| AVOCADO\|M15 | 0.300 | 0.285 | 0.312 | 0.015 |
| BBPSO\|M15 | 0.328 | 0.243 | 0.310 | 0.005 |
| V15a\|MN | 0.770 | 0.730 | 0.738 | 0.670 |
| B1\|MN | 0.748 | 0.758 | 0.733 | 0.665 |
| ORCA\|MN | 0.453 | 0.462 | 0.458 | 0.065 |
| AVOCADO\|MN | 0.467 | 0.465 | 0.440 | 0.060 |
| BBPSO\|MN | 0.600 | 0.612 | 0.593 | 0.217 |

El intercambio simétrico ×4 de la GUI es donde los comparadores colapsan (0.5–22 %). Los brazos N13 siguen en 0.67–0.75.

## Secundarias (descriptivas, IC 97.5 %)

### No se detecta aporte del RL en éxito

| comparación | Δ exito_real | Δ contactos | Δ T (s) |
|---|---|---|---|
| V15a − B1 \| M15 | −0.002 [−0.021, +0.016] | −0.05 pp [−0.40, +0.30] | −1.1 [−1.5, −0.8] |
| V15a − B1 \| MN | +0.000 [−0.021, +0.021] | −0.05 pp [−0.25, +0.15] | −0.8 [−1.2, −0.5] |
| B1h − B1 \| M15 | −0.005 [−0.023, +0.013] | 0 | +0.1 |
| B1h − B1 \| MN | −0.003 [−0.024, +0.018] | +0.05 pp | +0.1 |

No se detecta efecto de la política RL en éxito ni en contactos. El IC excluye efectos mayores de ~2 pp. No había margen de
equivalencia prerregistrado, así que esto es ausencia de diferencia, no equivalencia demostrada. La ventaja frente a los comparadores
es del planificador N13.

Lo que sí aporta el RL:
- **Tiempo:** ~1 s menos (≈ 3 %), con IC que excluye 0.
- **P_ok (respetar σ en conflictos, el objetivo con que se entrenó):**

  | comparación | ΔP_ok [IC 97.5 %] | conflictos |
  |---|---|---|
  | V15a − B1 \| M15 | **+0.131** [+0.104, +0.158] | ~2950 |
  | V15a − B1 \| MN | **+0.130** [+0.104, +0.156] | ~2950 |
  | B1h − B1 \| M15 | +0.080 [+0.053, +0.105] | |
  | B1h − B1 \| MN | +0.064 [+0.039, +0.088] | |

  El IC es por remuestreo estratificado de episodios (razón de sumas), un análisis de sensibilidad añadido en la auditoría.
- La política aprendida supera a la regla α(σ) a mano en P_ok.
- BBPSO|M15 tiene un P_ok más alto (0.730) pero con 23 % de éxito: resuelve pocos conflictos, y los que resuelve los resuelve «bien».

### N13 sin RL frente a los comparadores

| comparación | Δ exito_real |
|---|---|
| B1 − ORCA / AVOCADO / BBPSO \| M15 | +0.543 / +0.545 / +0.551 |
| B1 − ORCA / AVOCADO / BBPSO \| MN | +0.352 / +0.352 / +0.206 |

Todos los IC están lejos de 0. Son prácticamente las mismas cifras que con V15a.

### Sensibilidad al marco (brazo|M15 − brazo|MN)

| brazo | Δ exito_real | Δ T (s) |
|---|---|---|
| V15a | +0.052 [+0.031, +0.073] | −2.8 |
| B1 | +0.054 [+0.035, +0.074] | −2.5 |
| B1h | +0.052 [+0.032, +0.072] | −2.5 |
| ORCA | −0.137 [−0.158, −0.116] | +7.0 |
| AVOCADO | −0.139 [−0.160, −0.117] | +7.1 |
| BBPSO | −0.291 [−0.316, −0.266] | +15.7 |

El marco importa, y en sentidos opuestos:
- **M15 favorece a N13 (+5 pp).** Sus capas nacieron con N13.
- **MN favorece a los comparadores (+14 a +29 pp).** MN cambia DOS cosas a la vez para ellos, y el estudio no separa ambos efectos:
  - les quita C1 (v_min) y C2 (anti-inversión);
  - les añade la C5 neutra.

Capas por brazo (sumas sobre los 2000 episodios):

| brazo | C2 `inv_final` | C1 `v_min` | llegada por proximidad | C5 | C5n |
|---|---|---|---|---|---|
| V15a\|M15 | 0.37 M | 80 k | 173 | 1560 | – |
| B1\|M15 | 0.39 M | 62 k | 153 | 1880 | – |
| ORCA\|M15 | **2.14 M** | 128 k | 402 | 1232 | – |
| AVOCADO\|M15 | **2.13 M** | 128 k | 434 | 1193 | – |
| BBPSO\|M15 | **2.06 M** | 32 k | 378 | 1023 | – |
| V15a\|MN | 0.40 M | 102 k | 291 | – | 1788 |
| B1\|MN | 0.41 M | 79 k | 290 | – | 1562 |
| ORCA\|MN | 0 | 0 | 276 | – | 15697 |
| AVOCADO\|MN | 0 | 0 | 296 | – | 15545 |
| BBPSO\|MN | 0 | 0 | 307 | – | 12962 |

Lo que muestra la tabla:
- **En M15, C2 anula giros de los comparadores unas 5.7 veces más que de N13.** C2 se diseñó contra el titubeo de N13 y con ORCA/
  AVOCADO/BB-PSO interviene ~5.7 veces más; el estudio no aísla su efecto sobre el éxito.
- **En MN no tienen C1/C2.** C5n dispara ~7 veces por episodio en ORCA/AVOCADO y < 1 en N13.

MN es el marco neutro POR DISEÑO: sus criterios se fijaron antes del estudio y no miran el planificador. No se elige por lo observado.
Los dos marcos eran primarios. En el más favorable de los dos para los comparadores (MN), la brecha es de +21 a +35 pp.

### Brazos secundarios (600 episodios, pareados con los primeros 180/180/120/120 de cada celda)

| brazo | exito_real | robots que llegan | contactos | T restringido (s) | C5 / C5n |
|---|---|---|---|---|---|
| ORCA_R\|M15 | 0.197 | 0.443 | 0 | 74.3 | 353 / – |
| AVOCADO_R\|M15 | 0.318 | 0.517 | 0 | 67.8 | 385 / – |
| BBPSO_R\|M15 | 0.063 | 0.253 | 0 | 83.3 | 361 / – |
| ORCA_R\|MN | 0.327 | 0.554 | 0 | 67.2 | – / 4804 |
| AVOCADO_R\|MN | 0.423 | 0.649 | 0 | 61.9 | – / 3226 |
| BBPSO_R\|MN | 0.453 | 0.753 | 0 | 63.4 | – / 3580 |
| B1\|M0 | 0.712 | 0.844 | **18.8 %** | 34.8 | – |
| ORCA\|M0 | 0.405 | 0.575 | 0.17 % | 64.1 | – |
| AVOCADO\|M0 | 0.402 | 0.579 | 0.17 % | 64.0 | – |
| BBPSO\|M0 | 0.563 | 0.699 | **19.3 %** | 58.1 | – |

**Ojo: el subconjunto de 600 es más difícil que el total.** En las mismas 600 semillas, todos los brazos bajan de 1 a 4 pp; por ejemplo,
V15a|MN da 0.705 frente a 0.732, y ORCA|MN 0.342 frente a 0.379. Por eso los _R y M0 se comparan SIEMPRE pareados en esas 600 semillas.

**Reajustado frente a literal** (pareado, n = 600, Δ exito_real):

| comparación | M15 | MN |
|---|---|---|
| ORCA_R − ORCA | −0.035 [−0.070, +0.000] | −0.015 [−0.052, +0.022] (empate) |
| AVOCADO_R − AVOCADO | **+0.100** [+0.065, +0.135] | **+0.067** [+0.028, +0.108] |
| BBPSO_R − BBPSO | **−0.173** [−0.212, −0.135] | **−0.053** [−0.097, −0.008] |

**V15a frente a los comparadores reajustados.** Reajustar no cierra la brecha:

| comparación | M15 | MN |
|---|---|---|
| V15a − ORCA_R | +0.558 [0.510, 0.605] | +0.378 [0.328, 0.427] |
| V15a − AVOCADO_R | +0.437 [0.388, 0.483] | +0.282 [0.233, 0.328] |
| V15a − BBPSO_R | +0.692 [0.647, 0.735] | +0.252 [0.203, 0.300] |

En MN, los _R tienen 0 contactos y V15a también.

**MN frente a puro (M0, sin capas), es decir, lo que cuesta o aporta el marco neutro a cada planificador:**

| planificador | Δ exito_real (MN − M0) | Δ contactos |
|---|---|---|
| B1 | +0.008 [−0.035, +0.050] | **−18.7 pp** [−22.3, −15.2] |
| ORCA | −0.063 [−0.102, −0.025] | −0.17 pp |
| AVOCADO | −0.045 [−0.080, −0.010] | −0.17 pp |
| BBPSO | −0.057 [−0.102, −0.013] | **−19.3 pp** [−23.0, −16.0] |

Lo que muestra el cuadro:
- **MN quita a los comparadores 4–6 pp de éxito frente a correr puros.** El estudio no separa cuánto se debe al frenado de EN y cuánto
  a la maniobra C5n.
- **A cambio, MN elimina casi todos los contactos** de los planificadores que sin escudo sí chocan (N13 y BB-PSO, ~19 %).
- **ORCA y AVOCADO puros ya casi no chocan** (0.17 %): probablemente porque su restricción de velocidades ya evita los
  acercamientos.

### Exploratorio (NO prerregistrado, n = 600)

ORCA, AVOCADO y BB-PSO rinden más puros (M0) que en cualquiera de los dos marcos primarios. Cabe entonces comparar V15a|MN con cada
comparador puro:

| comparación | Δ exito_real | contactos de X\|M0 |
|---|---|---|
| V15a\|MN − ORCA\|M0 | +0.300 [0.247, 0.350] | 0.17 % |
| V15a\|MN − AVOCADO\|M0 | +0.303 [0.253, 0.353] | 0.17 % |
| V15a\|MN − BBPSO\|M0 | +0.142 [0.095, 0.190] | **19.3 %** (V15a\|MN: 0 %) |

Es coherente con el resultado primario, pero no forma parte de la inferencia prerregistrada.

## Contactos por mecanismo (re-ejecución determinista con trazas, declaración 4 del auditor)

| brazo | estructura | robot–robot (mecanismo) |
|---|---|---|
| V15a\|M15 | 4 | 1 (giro del planificador) |
| B1\|M15 | 4 | 2 (1 giro C5, 1 giro del planificador) |
| B1h\|M15 | 4 | 2 (giro C5) |
| BBPSO\|M15 | 0 | 1 (giro del planificador) |
| V15a\|MN | 1 | 0 |
| B1\|MN | 2 | 0 |
| B1h\|MN | 3 | 0 |
| ORCA, AVOCADO (ambos marcos), BBPSO\|MN | 0 | 0 |

La columna «estructura» usa el disco R_B. Con la huella real, ninguno de esos 18 episodios es un toque (ver «Resultado principal»).

En los primarios hay 0 contactos robot–robot en MN, y ninguno se atribuye a la maniobra C5n. Todos los contactos robot–robot de M15
ocurren girando en el sitio, ya sea por la C5 de V15 o por el planificador. Es el hueco declarado en la declaración 1: ningún escudo
vigila los giros en el sitio dentro del margen.

Secundarios:
- **Los _R:** 0 contactos.
- **ORCA|M0 y AVOCADO|M0:** 1 cada uno, por acercamiento.
- **B1|M0:** 113 episodios con contacto: 89 con estructura, 15 por acercamiento y 9 por giro del planificador.
- **BBPSO|M0:** 116 episodios con contacto: 87 por giro del planificador, 25 por acercamiento y 4 con estructura.

Sin escudo, BB-PSO choca sobre todo girando en el sitio: sus partículas proponen giros sin traslación. N13 sin escudo choca sobre todo
con la estructura.

## Respuesta a la pregunta («¿el paquete LARS supera a los métodos previos?»)

1. **Con todo igual salvo el planificador** (marco MN, neutro por diseño):
   - V15a supera a ORCA, AVOCADO y BB-PSO por +35, +35 y +21 pp de éxito real, sin más contactos.
   - Cumple la regla prerregistrada completa. Es la comparación para el paper.
2. **Con las capas de V15** (M15):
   - La brecha en éxito es mayor (+54 pp).
   - Formalmente «no se demuestra» que V15a supera a los comparadores. Su tasa de contactos (0.25 %, 4 de 5 con estructura) no cumple
     la no inferioridad de 0.5 pp; los comparadores tienen tiempo agotado en el 62–67 % de los episodios.
   - **Sensibilidad (no prerregistrada):** contando sólo robot–robot, o la huella real frente a la estructura, sí la cumpliría. En el
     instante del contacto del disco, que termina el episodio, la huella real estaba a ≥ 5.6 mm en los 18 contactos de estructura.
3. **La ventaja no viene del RL.**
   - B1 (N13 sin política) logra el mismo éxito que V15a en ambos marcos: no se detecta diferencia, con IC ±2 pp.
   - El RL aporta ~1 s menos y más respeto a σ (ΔP_ok +0.13 [+0.10, +0.16]), no éxito.
   - Redacción propuesta para el paper: «el planificador N13 dentro del marco V15 supera a los comparadores; no se detecta efecto de la
     política aprendida en el éxito, y mejora el tiempo y el respeto a σ».

## Declaraciones para el paper (del prerregistro y del auditor, escritas antes de mirar 148 M)

1. Ningún escudo (E13 ni EN) protege de giros en el sitio cuando dos robots ya están dentro del margen: los dos modelan el cuerpo propio
   como disco. El giro de la maniobra C5n tampoco está vigilado.
2. Hay una ceguera de arranque de ~0.4 s (confirmación de pistas): las configuraciones que empiezan a menos de ~0.6 m quedan fuera de la
   garantía.
3. ε_quieta = 0 sale de la regla de calibración, no de una demostración de seguridad: la calibración no discriminó.
4. Los contactos de MN se clasificaron por mecanismo; un contacto durante el giro de C5n se atribuiría al marco. En los primarios no hubo
   ninguno.

## Limitaciones

- **V15a corre fuera de distribución en MN.** Su política se entrenó con las capas M15. Aun así no pierde frente a B1|MN, así que la
  desventaja declarada no cambia el resultado.
- **La configuración literal de los comparadores** es la del artículo para robots de otro tamaño y otra dinámica. Los «_R» reajustados
  se informan como secundarios.
- **Sólo simulación.** El físico del paquete 2 («un par de corridas») será una demostración descriptiva.
- **La localización es compartida.** Explica sobre todo los 10–20 pp de episodios que «llegan» sin llegar de verdad. Que el efecto
  varíe según el brazo no se ha descompuesto.
- **ORCA y AVOCADO dan cifras agregadas casi idénticas.** No es un error de configuración:
  - **α:** ORCA tiene α ≡ 0.5 en todos los episodios. La adaptación de AVOCADO está activa: α media 0.91 (M15) / 0.94 (MN), con rango
    0.66–0.99.
  - **Tiempos de llegada idénticos:** hay 867 episodios en M15 y 730 en MN. La mayoría son episodios en que ningún robot llega en
    ninguno de los dos brazos (784 en M15, 546 en MN); el resto, probablemente, son episodios sin interacción.
- **El contacto con estructura del entorno v15 se mide con el disco R_B**, no con la huella. Es conservador (ver «Resultado principal»).

## Archivos

Todo en `despliegue_marco/resultados/`:

| contenido | archivos |
|---|---|
| episodios | `sim_148_primarios.json`, `sim_148_secundarios.json` |
| análisis | `*.analisis.json`, `sim_148_primarios.analisis.out` |
| potencia | `sim_148_primarios.potencia.json` |
| contactos | `*.contactos.json` |
| figuras | `fig1_exito.png` … `fig6_secundarios.png` |
| auditoría (sensibilidad / exploratorio) | `sim_148_post_auditoria.json` / `.out`, `sim_148_primarios.huella_estructura.json` |

Los scripts de la auditoría están en `despliegue_marco/post148/`: `extra.py`, `huella_estructura.py` y `fig6_pareado.py`.

Notas sobre los archivos:
- `sim_148_secundarios.analisis.json` se calculó sobre la unión de los dos archivos de episodios, para parear cada brazo secundario
  con los brazos primarios en las mismas semillas, como dice el prerregistro.
- `fig6` está rehecha (auditoría, H2): todas sus barras son del subconjunto pareado de 600.
