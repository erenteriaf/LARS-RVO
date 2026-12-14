# Protocolo físico — comparación V14 (RL) vs métodos NO-RL puros, martes 2026-11-24

Estado: **CONGELADO v4.1 (2026-11-23 ~05:15)**, tras tres rondas de auditoría cruzada (auditor Opus ↔ Claude, findings §AAAAAA-110 «Auditoría
cruzada de los comparadores») y con los resultados de D5′ (§AAAAAA-112). Se congela al registrarlo en `project_findings.md`
(§AAAAAA-113) ANTES de la primera corrida; cualquier cambio posterior se registra como desviación con hora y motivo.
(Nota: hay dos secciones §AAAAAA-110 en los findings; la de comparadores es «Auditoría cruzada…», la otra es de V15.)

## 1. Pregunta

En los SWAN reales, en la misma arena, con la MISMA infraestructura a bordo (sensado, localización, frecuencia, v_max, metas, prioridades,
registro y medición), ¿cómo se comparan en llegada, contactos, tiempo y titubeo nuestro sistema (V14 desplegado, completo) y tres métodos
de la literatura implementados de forma PURA (sin escudo, sin paro de emergencia, sin ninguna pieza de V14 en el lazo de decisión)?
El estudio es **DESCRIPTIVO** (ver §7): no se prueba ninguna hipótesis de superioridad.

## 2. Brazos (8; V15 sólo si cumple §8)

| brazo | qué corre a bordo | parámetros |
|---|---|---|
| V14alfa | `controlador_v14 --modo alfa` | configuración final del 19/20-nov: `--paquete v14s --r-robot 0.18` + opciones por omisión de `lanzar_abordo.py` (sin bloqueos, rodeo estático, parar en llegada, meta ocupada 0.35, desbloqueo 2 s, desconocidos) |
| V14M | `controlador_v14 --modo mov` | ídem |
| ORCAL / ORCAR | `comparadores.controlador_comparador --metodo orca` | `--config literal` / `reajustado` (`comparadores/configs.py`) |
| AVOCADOL / AVOCADOR | `--metodo avocado` | ídem |
| BBPSOL / BBPSOR | `--metodo bbpso` (envoltura NH-ORCA D8, cota «caja», **O = vecinos móviles (D5′)**) | literal = α 2, β 3 del cuerpo del artículo, d_safe 2.1, T_h 1.5, n_iter 40, n_rv 50, ip 0.85; envoltura T 0.35, ε 0.10 (α 4, β 2 si el profesor confirma la del resumen antes de la sesión). Reajustado = ganador de la rejilla con D5′: α 1, β 5, T_h 2.5, d_safe 1.6107, n_iter 40, n_rv 30, ip 0.85; envoltura T/ε de NH-ORCA reajustado |

BB-PSO voraz (base del artículo del profesor) NO entra en la comparación principal (tiempo); sólo si sobra tiempo, como descriptivo.

**Lo común a TODOS los brazos (misma información y misma infraestructura):**
- Relevo y controlador DENTRO de cada robot (contenedor `v14a`).
- Localización por mapa + ICP (`arena_loc/mapa_icp.py`, el MISMO mapa vigente para todos). OptiTrack sólo da la pose inicial y el rescate tras más de 1 s sin corrección; cada uso se cuenta.
- Percepción LIDAR de v13b (idéntica en v13b y v14s salvo imports), con «desconocidos»: objetos fuera del mapa → pistas quietas.
- Tolerancias de datos `--sin-bloqueos`.
- 10 Hz; v_max 0.20 m/s, ω_max 1.2 rad/s.
- Mismas metas, mismas σ y duración de 90 s.
- Registro JSONL por tick a bordo, más OptiTrack en la laptop.
- Nadie recibe la pose de los otros robots: los vecinos se conocen sólo por LIDAR.

**Lo que NO es común (declarado; es parte de cada método o de su historia de ajuste):**
- **Seguridad y control:** V14 tiene escudo E13, cuantización, pendiente de mando, rodeo y desbloqueo. Los comparadores no tienen nada de eso (decisión del usuario: «métodos puros… si colisionan so be it»).
- **Ajuste:** **la configuración de V14 se eligió en ESTE mismo escenario y en ESTA arena** (unas 30 corridas físicas del Intercambio diagonal ×4 con σ distintas, más los parches C3, C5, escape, rodeo estático, parar en llegada, d_encuentro y r 0.18). Los comparadores se ajustaron sólo en simulación: 36 evaluaciones de BO para ORCA y AVOCADO, y una rejilla por etapas para BB-PSO, en el banco `mezcla` (§AAAAAA-93/94/110).
- **Radios:**
  - Los comparadores usan R_B = 0.2301 m. Es el disco que circunscribe el CAD (vértice más lejano 0.224 + 0.01): el «r» fiel de los artículos, que les da seguridad y les quita vivacidad.
  - V14 usa un radio de protección entre robots de 0.18 m, por debajo de su propio disco circunscrito: le da agilidad y le resta margen.
  - Los contactos se miden con la HUELLA, nunca con discos.

## 3. Escenario, orden y repeticiones

**Intercambio diagonal ×4** (el de las sesiones del 19/20-nov):
- Los 4 robots salen de las esquinas (±1.1, ±1.1) y cada uno va a la opuesta.
- Planes: `comparadores/plan_comparacion_ida.json` y `plan_comparacion_regreso.json`.
- σ fijas por robot: r1 1.0, r2 0.67, r3 0.33, r4 0. Las usan V14 y BB-PSO; ORCA y AVOCADO no tienen prioridad.

Diseño:
- **4 bloques.** Cada bloque es una corrida de cada uno de los 8 brazos, en orden aleatorio: numpy `default_rng(20261124)`, una permutación por bloque.
- Los bloques 1 y 3 van en sentido ida; el 2 y el 4, en regreso.
- Total: **32 corridas, 128 recorridos robot-corrida, 16 por brazo.**

| bloque | sentido | orden |
|---|---|---|
| 1 | ida | AVOCADOL, V14alfa, BBPSOR, AVOCADOR, BBPSOL, ORCAL, ORCAR, V14M |
| 2 | regreso | ORCAR, V14M, ORCAL, BBPSOL, AVOCADOR, BBPSOR, V14alfa, AVOCADOL |
| 3 | ida | BBPSOL, ORCAL, V14alfa, BBPSOR, V14M, ORCAR, AVOCADOL, AVOCADOR |
| 4 | regreso | AVOCADOL, AVOCADOR, BBPSOR, V14alfa, BBPSOL, ORCAR, V14M, ORCAL |

**Reposición entre corridas:** a mano, a las esquinas de salida del bloque, sobre marcas en el piso. OptiTrack confirma |Δ| ≤ 0.10 m y rumbo hacia el centro ± 20° antes de lanzar. Es igual para todos los brazos: no se usa ningún método para regresar.

**Si no da el tiempo:** se corren bloques COMPLETOS en orden (1, 2, 3, 4). Nunca se corta un bloque a la mitad.

**Escenario B (opcional, sólo si sobran ≥ 45 min tras los 4 bloques):**
- Es un escenario que NO se usó para configurar V14: 2 robots frontales que intercambian lado (y = 0, x = ±1.1) y 2 robots estacionados apagados en (0, ±0.6).
- 1 corrida por brazo, en orden aleatorio con `default_rng(20261125)`. Los robots apagados se pasan al análisis con `--cuerpos-extra`
  para medir contactos con su huella (sólo dejan ver la cabeza del LIDAR a los demás, §AAAAAA-104).
- Se reporta aparte, marcado como «no usado para ajustar ningún brazo».

## 4. Antes de empezar (verificación, sin mover robots salvo lo indicado)

1. **Preparación de la arena:** red, `nvpmodel -m 0` en los 4, contenedores y relevos como en `v13/CHECKPOINT.md` («Retomar»).
   - Si se movieron cajas desde el 19-nov, reconstruir el mapa (`despliegue_abordo/mapa_20261119b.py`) y usar el MISMO mapa para todos los brazos.
2. **Código:** sincronizarlo a los 4 robots con `despliegue_abordo/sincronizar.sh rN`, que ahora incluye `comparadores/` y `v13b/`.
3. **Pasivo por método:** `--solo-observar`, 20 s, los 4 robots a la vez en sus esquinas. Un pasivo de V14alfa, uno de V14M, uno de cada comparador en su configuración literal y uno de BBPSOR.
   - Se registra el tiempo de cómputo por tick a bordo (p50/p95) y el periodo efectivo del ciclo de cada método.
   - Criterio de arranque: ICP ≥ 95 % de barridos corregidos en los 4 robots.
   - Si BB-PSO supera 100 ms por tick en el Nano, se corre igual (método puro). Se reporta su frecuencia efectiva y se declara que RV y x′ usan dt = 0.1 fijo. El artículo reporta 141.76 ms por robot e iteración en su equipo.
     Referencia en la laptop (humo a bordo simulado, p95 del núcleo): BBPSOL 15 ms, BBPSOR 34 ms; ORCA/AVOCADO 3–5 ms.
4. **Baterías:** voltaje de cada robot al inicio de cada bloque (registrado). Un robot sin batería se cambia o se carga antes del bloque.
5. **Video:** cámara fija (celular en trípode) que vea toda la arena y grabe TODAS las corridas, con la etiqueta de la corrida dicha en voz alta o en pantalla al inicio.

## 5. Durante cada corrida

**Lanzador:** `despliegue_abordo/lanzar_abordo.py --tag cmp_B<b>_<k>_<brazo> --plan comparadores/plan_comparacion_<sentido>.json`, con duración de 90 s.
**Nombres de brazo** (sin «-» ni «_», el lanzador los rechaza; el análisis sólo reconoce éstos): `V14alfa`, `V14M`, `ORCAL`, `ORCAR`,
`AVOCADOL`, `AVOCADOR`, `BBPSOL`, `BBPSOR`, `V15alfa`, `V15M` (`BBPSOVL` = voraz literal, opcional). k = posición en el bloque (1–8);
una repetición por §9 usa k ≥ 9. Ej.: `cmp_B1_3_BBPSOR`.

Comandos EXACTOS por brazo:
- V14alfa: `--modo alfa --paquete v14s --r-robot 0.18`
- V14M: `--modo mov --paquete v14s --r-robot 0.18`
- Comparadores: `--metodo orca|avocado|bbpso --config literal|reajustado`

Antes de cada corrida de V14 se revisa en el evento `arranque` del registro del lanzador que los comandos llevan `--paquete v14s --r-robot 0.18`.

**Sin paro automático en ningún brazo.** El lanzador, por omisión, no para por distancia, geocerca ni OptiTrack congelado.

**ALTO manual SÓLO por riesgo de daño físico, con la misma regla para todos:**
- **Cuándo:** un robot empuja contra otro robot o contra una pared más de 2 s, se sube a algo, o va a caer o a arrancar un cable.
- **Cómo:** se detiene SÓLO a ese robot (`comparadores/alto_robot.sh N TAG motivo`, que además lo anota en
  `comparadores/registros/altos.jsonl`); los demás siguen. Ctrl-C en el lanzador (los 4) sólo si el riesgo es de varios robots a la vez.
- **Qué NO se para:** un robot que gira en el sitio o se queda quieto. Corre hasta los 90 s.
- **Registro y cómputo:** cada ALTO manual se anota (hora, robot, motivo). El robot detenido cuenta como NO llegada, marcado «ALTO».

## 6. Métricas (un mismo script para todos: `comparadores/analisis_fisico.py`, probado con las corridas del 19-nov; OptiTrack para lo físico, registro a bordo para lo interno)

**Por recorrido robot-corrida:**
- **Llegada real (primaria):** distancia OptiTrack del centro del robot a su meta ≤ 0.25 m al terminar la corrida (a los 90 s, o antes si llegó y paró). También se reporta la llegada declarada por el robot (pose a bordo).
- **Tiempo de llegada** (sólo llegadas reales; PRIMARIO el común): desde el inicio común t0 (primer cuadro en que CUALQUIER robot se alejó > 0.05 m de su
  pose inicial) hasta entrar y quedarse a ≤ 0.25 m. Secundario: desde el primer movimiento del PROPIO robot. Se reporta además el
  retardo de arranque (lanzamiento → primer movimiento) por brazo: precalentamiento e infraestructura, no decisión.
- **Medible:** el último cuadro OptiTrack del robot debe estar a ≤ 1 s del fin de la corrida; si no, «no medible» (se resuelve con §9).
- **ALTO:** un recorrido con ALTO manual o de emergencia (evento ALTO del robot que no sea el fin normal, o anotado por `alto_robot.sh`,
  o ALTO global del lanzador antes de que ese robot llegara) cuenta como NO llegada aunque quede cerca de la meta.
- **Otras:**
  - recorrido/recta y giro total (°);
  - **inversiones del ω enviado** por minuto (|ω| ≥ 0.2 con signo contrario al último giro ≥ 0.2 de hace < 3 s, definición de
    §AAAAAA-106); se reporta también sin ventana (la de `metricas_corrida.py`, cualquier cambio de signo);
  - recorrido y giro con OptiTrack submuestreado a 10 Hz (a 124 Hz el ruido del rumbo infla el giro);
  - fracción parado;
  - tiempo de cómputo por tick a bordo y periodo efectivo;
  - usos del rescate de OptiTrack.

**Por corrida:**
- **Contacto robot-robot (primaria de seguridad):** distancia entre huellas (`v15/huella.py`, envolvente del CAD) ≤ 0 con las poses de OptiTrack, en algún cuadro. También se reporta la separación mínima entre centros.
- **Contacto con estructura:** huella del robot (pose de OptiTrack) contra los puntos del mapa usado (marco de OptiTrack), fuera de
  línea: penetración > 0.01 m en ≥ 2 cuadros seguidos (~30 Hz); se reporta la profundidad máxima. El operador anota además lo que vea, y el video lo confirma.
- Éxito de corrida (los 4 llegan), makespan y ALTO manual sí/no.

## 7. Análisis y reporte (prerregistrado; DESCRIPTIVO)

**Qué se reporta por brazo:**
- Conteos exactos: k/16 llegadas reales, k/4 corridas con contacto robot-robot, k/4 con contacto con estructura, k/4 corridas con éxito.
- Medianas (y rango) de tiempo, recorrido/recta, giro e inversiones/min.

**Cómo se comparan los brazos:**
- Diferencias de cada comparador contra V14alfa y contra V14M por bloque: proporción de llegadas por corrida (con prueba de permutación
  exacta de signo por bloque, 2⁴ = 16 asignaciones) y contacto robot-robot 0/1 (sólo descriptivo).
- Las corridas declaradas inválidas por §9 se pasan con `--invalidas TAG…` y salen en tabla aparte; la repetición entra en su bloque.
- **La p mínima alcanzable es 0.125: con n = 4 corridas por brazo ninguna diferencia puede declararse significativa, y no se hará.** No se escribe «mejor» ni «peor»; sólo cifras y conteos.
- Literal vs reajustado de cada método: descriptivo.

**Qué más se incluye:**
- TODAS las corridas, más las inválidas por §9 en una tabla aparte.
- La tabla simulación ↔ físico por brazo (§AAAAAA-94/112). Línea base en simulación (200 episodios del banco de comparación
  130 980 000, `mezcla`; NO es este escenario físico):

  | brazo | éxito | episodios con contacto | inversiones/min |
  |---|---|---|---|
  | V14 nominal (tubería N13 SIN política RL, con escudo E13; referencia del entorno, NO es V14alfa ni V14M) | 75 % | 1 % | 3 |
  | ORCAL / ORCAR | 39 / 36.5 % | 3 / 2 % | 48 / 48 |
  | AVOCADOL / AVOCADOR | 39.5 / 44.5 % | 3.5 / 3 % | 49 / 33 |
  | BBPSOL / BBPSOR (D5′) | 51.5 / 51 % | 16.5 / 7 % | 90 / 100 |
  | BB-PSO literal D5 (error de adaptación) / D5″ / D5′ con α 4 β 2 | 1 / 41.5 / 46.5 % | 9.5 / 10.5 / 21.5 % | 75 / 83 / 95 |
  | V14alfa / V14M | sin cifra comparable en este banco | | |

  La simulación dura 60 s y el episodio TERMINA al primer contacto (el contacto censura el éxito); en el físico la corrida dura 90 s y
  sigue tras un contacto. Las tasas de simulación y de físico NO se comparan uno a uno.
- El escenario B, si se corrió, por separado.

**Texto de interpretación obligado:** «V14 se configuró en esta arena y en este escenario. Los comparadores son puros (sin escudo) y se
ajustaron sólo en simulación. Las diferencias de seguridad y de llegada se atribuyen al SISTEMA COMPLETO (V14 con su escudo y su
configuración), no a la política de RL sola. Con 4 corridas por brazo el análisis es descriptivo.»

## 8. V15

Si V15 termina y PASA su confirmatorio (§AAAAAA-109) antes de la sesión, se añade como brazo V15-α (y V15-M si existe):
- Son 4 corridas intercaladas en los mismos 4 bloques. Su posición se sortea con `default_rng(20261126)` al añadirlo y se registra antes de correr.
- Comando: `.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag <tag> --modo alfa|mov --variante aprendida --plan
  comparadores/plan_comparacion_<sentido>.json --duracion 90` (antes, `bash despliegue_v15/sincronizar_v15.sh rN`). Variante
  `aprendida` (la de prioridad aprendida). Modelo M si pasa su selección y su confirmatorio; si no, α.
- Veredicto en `rl/results/v15/confirmatorio_<modelo>.json`, campo «veredicto» (estimado ~20:15 del 23-nov).
- Su prueba de arena propia (σ {1,1,0,0}, cuadrado latino) es otro protocolo (§109) y no se mezcla con éste.
- Si no pasa o no termina, no entra.

## 9. Corridas inválidas (se repiten una sola vez al final del bloque; máximo una repetición por casilla)

**Invalidan** sólo las fallas de INFRAESTRUCTURA independientes del método, verificables en el registro:
- un robot no arma (sin localización inicial, relevo caído, contenedor detenido);
- OptiTrack sin datos más del 10 % de la corrida (no se puede medir);
- batería agotada o falla mecánica documentada;
- error de lanzamiento (plan o brazo equivocado).

**NO invalidan**, porque son resultado del método:
- contacto;
- robot atascado o girando;
- pérdida de localización DURANTE la corrida;
- ALTO manual por riesgo físico;
- cómputo lento.

## 10. Desviaciones declaradas de los comparadores frente a sus artículos

**NH-ORCA y DD-AVOCADO:**
- La referencia de la línea ORCA es la velocidad actual (código público de AVOCADO).
- Los vecinos se toman por LIDAR (pistas del rastreador): móvil = recíproco, quieta = pasiva.
- Las paredes son el punto más cercano por sector de 10°, como obstáculo estático.
- Radio R_B = 0.2301 m.
- v ≥ 0: sin reversa, igual que V14.
- Llegada: ≤ 0.15 m y |v| < 0.02 m/s.
- La semilla del ruido de AVOCADO va por robot.
- Sin la perturbación de simetría del ejemplo «Circle» de RVO2.

**BB-PSO:**
- D1–D7 (`metodos/bbpso.py`).
- D8, envoltura NH-ORCA (aprobada por el usuario). El giro en el sitio que produce es interacción de la envoltura con el optimizador estocástico, no del BB-PSO holónomo.
- Cota por componente (reproduce sus tablas 10/10, §AAAAAA-91).
- **D5′: O = vecinos móviles.** Las pistas quietas (cajas, fantasmas, robots detenidos) y las paredes sólo entran como VO en el RAV. D5 original metía todas las pistas en O y fue un error de adaptación (§AAAAAA-110). Ojo: el artículo incluye también a los agentes detenidos en O, y el LIDAR no distingue un robot quieto de una caja.
- Prioridad P = σ.
- d_safe literal 2.1 m, afinado en un círculo de 24 m.
- **El artículo se contradice en los pesos:** el resumen dice α 4, β 2; §4.1 y la figura de resultados dicen α 2, β 3. Lo aclara el autor;
  **hora límite: el inicio de la sesión.** Sin respuesta, BBPSOL = α 2, β 3. Si responde 4/2, BBPSOL = 4/2 (simulado como contingencia)
  y se declara que la rejilla reajustada no incluye α > β (rejilla del artículo, α ≤ β; su ganador es α 1, β 5).
- **BBPSOR** se eligió con el mismo criterio S de §AAAAAA-93 (pesa mucho el contacto) en 80 episodios del banco de ajuste; en los 200
  del banco de comparación iguala el éxito de BBPSOL (51 vs 51.5 %) con menos contacto (7 vs 16.5 %). Sesgo de selección declarado
  (como §AAAAAA-94 para ORCA/AVOCADO): su contacto pasó de 3.75 % en el banco de ajuste a 7 % en el de comparación.
- **Presupuesto de ajuste:** BB-PSO tuvo dos rejillas de 34 evaluaciones; la primera (con D5) se descartó por el error de adaptación y
  sólo cuenta la de D5′ (34 evaluaciones, frente a 36 de BO para ORCA y AVOCADO).
- **BBPSOL usa D5′, que favorece su vivacidad** frente a la lectura más fiel D5″ (incluir a los robots detenidos en O: 41.5 % de éxito,
  10.5 % con contacto, contra 51.5 / 16.5 % de D5′).
- **Lecturas de O en simulación, reportadas siempre juntas:** D5 (todas las pistas; error de adaptación), D5′ (móviles; va al físico,
  elegida antes de ver D5″) y D5″ (móviles o que fueron móviles: incluye robots detenidos; sensibilidad).

**Simulación:**
- A los comparadores se les quitaron la cuantización y la pendiente.
- Queda el parche Q_W1 del entorno (v = 0 con |ω| < 0.2 → ω = 0.2), que les ayuda.
- BB-PSO se ajustó con la rejilla de su artículo, sin reescalar (α ≤ β siempre); ORCA y AVOCADO, con BO continua.
- A bordo, el relevo es el mismo para todos.
