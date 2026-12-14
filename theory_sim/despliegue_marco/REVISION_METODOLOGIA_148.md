# Revisión de la metodología de comparación (paquete 2, estudio 148 M)

Revisor: agente Opus en papel de miembro del comité de tesis, con las skills de asesoría de Shapiro y de feedback de Isaiah Andrews
(2026-12-08). Sólo lectura: no modificó archivos y calculó únicamente sobre los JSON existentes.

Verificado por Claude: la afirmación central de R1 sobre `comparadores/resultados/ajuste.json` (banco 130.97 M, 80 episodios por
evaluación) es correcta. La configuración elegida de ORCA tuvo éxito 0.312 con 0 contactos; la de mayor éxito, 0.562 con 12.5 % de
episodios con contacto. AVOCADO: elegida 0.362 (3.75 %), mayor éxito 0.537 (8.7 %). Lo demás está sin verificar; la hipótesis de R5 el
revisor la marca él mismo como no verificada.

## Evaluación global

El estudio está bien hecho en lo que controla. Tiene episodios pareados por semilla, una regla de decisión (intersección-unión) fijada
antes de ver 148 M, compuertas de paridad y un brazo B1 que deja ver que el RL no aporta éxito, cosa que muchas tesis esconden. El fallo
de M15 se informa con honestidad. Ese brazo B1 es la mejor decisión de diseño del paquete.

**Veredicto:** la comparación **no es justa todavía en el sentido que le importa a un revisor**. Lo que mide el +35 pp es esto: un
planificador de la familia NH-ORCA (N13), adaptado a la plataforma durante V13–V15, contra NH-ORCA, DD-AVOCADO y BB-PSO con los
parámetros de sus artículos o reajustados en otro simulador y con otro criterio.

La prueba más fuerte sale de los propios datos. En `ajuste.json`, ORCA con T ≈ 1.0–1.1 s llegaba a 0.53–0.56 de éxito, frente a 0.31 de
la configuración elegida. Esas configuraciones se descartaron sólo por la penalización 1000·contacto en un entorno sin escudo, y en MN
es justamente el escudo el que se ocupa de los contactos.

- **Para la tesis:** sirve si se redacta como «N13 dentro del marco común frente a estas configuraciones».
- **Para un paper:** antes hace falta un comparador ajustado a la plataforma en el mismo marco (R1–R2), y conviene que sea un análisis
  confirmatorio en el banco 149 M. Ese análisis cuesta horas, no semanas.

El núcleo de casi todas las observaciones es una pregunta: ¿cuánto del +35 pp viene de adaptar a la plataforma (T del seguimiento NH,
radio del cuerpo) y cuánto es propio de N13? Hoy nada en el estudio separa las dos cosas.

## Comentarios anclados

Severidad: ★ = central.

| | Tema | Severidad | Corrección |
|---|---|---|---|
| R1 ★ | Comparadores no adaptados a la plataforma; N13 sí | Invalida la afirmación generalizada; no el resultado prerregistrado sobre estas configuraciones | B1 + reemplazo 1 |
| R2 ★ | El reajuste _R no fue un ajuste justo en el marco evaluado | Debilita; invalida «Reajustar no cierra la brecha» | B2 |
| R3 | MN es neutro de entradas, no de desarrollo | Aclarar | B3 |
| R4 | Calibración de ε con planificador ciego | Aclarar (ya declarado) | — |
| R5 | Fidelidad de ORCA/AVOCADO | Debilita «implementación fiel» | B6 |
| R6 | Misma entrada | Aclarar: sí | una frase |
| R7 | Contactos: dirección del sesgo y exposición | Aclarar | B4 |
| R8 | El marco del titular se eligió tras ver los datos | Debilita levemente | reemplazos 1–2 |
| R9 ★ | El promedio esconde la heterogeneidad por N | Debilita la cifra agregada | B4 |
| R10 ★ | Atribución al RL | Cambiar el enmarque de la tesis | B4 + enmarque |
| R11 | Validez externa | Delimitar | opcional |
| R12 | Preparación de las corridas físicas | Debilita | precondiciones |

**R1 — Los comparadores no están adaptados a la plataforma; N13 sí.**
- N13 es NH-ORCA modificado: LP de RVO2 más control NH con T_NH 1.4 (`v15/nominal.py:1–13`, `v15/params.py:58`) y radio de protección
  R_ROBOT 0.18 (`params.py:21`), elegidos por el éxito de V14.
- Los comparadores usan T = 0.35 s y un radio de par de 2·R_B + 2·ε_max = 0.66 m (`avocado_dd.py:139–143`, `adaptador.py:129,137`).
  §128 identifica justamente ese radio como el mecanismo del atasco.
- En `ajuste.json`: ORCA con T = 1.13 tuvo 0.562 de éxito y 12.5 % de contactos; con T = 1.04, 0.525 y 10 %. La elegida (T = 0.37),
  0.312 y 0 %. AVOCADO: 0.537 con T = 1.04, frente a 0.362 la elegida. BB-PSO heredó el T de ORCA (`ajuste.py:177`).

**R2 — El reajuste _R no es justo en el marco evaluado.**
- Se ajustó en `v14r` sin escudo (`sim_swan.py:4–9`), banco 130.97 M, 36 evaluaciones × 80 episodios (`ajuste.py:36–38`).
- El criterio fue S = 1000·contacto + J (`ajuste.py:5`), no `exito_real`, y el radio quedó fuera del espacio de búsqueda.
- BBPSO_R rinde peor que BBPSO literal (−17 pp en M15): firma de un ajuste que no se transfiere.
- Propuesta: reajuste prerregistrado en MN sobre 147 M con el criterio primario (`exito_real` sujeto a contactos ≤ 0.5 pp), presupuesto
  igual para los tres, radio y T dentro del espacio, y evaluación única en 149 M con la misma regla. Escalera escrita antes de correr:
  V15a − ORCA_aj|MN ≥ +15 pp ⇒ la ventaja propia de N13 se sostiene; < +5 pp ⇒ la contribución es la adaptación a la plataforma. Ambas
  lecturas sirven para la tesis.

**R3 — Neutralidad de MN.** C1/C2 viajan con N13 en MN: el «método» es N13 + C1 + C2 y así debe llamarse. MN cuesta 4–6 pp a los
comparadores frente a M0 y ≈ 0 a B1; un escudo que sólo frena rompe el supuesto de reciprocidad de ORCA. La comparación exploratoria con
el mejor marco de cada comparador (+30 / +30 / +14 pp) es la mejor respuesta a esta objeción y merece aparecer en el paper, etiquetada
como no prerregistrada y con la salvedad de que BBPSO|M0 tiene 19 % de contactos.

**R4 — ε con planificador ciego.** No discriminó y la prueba dirigida da los mismos 2/40 contactos con todo ε. No hay sesgo visible;
basta la declaración 3.

**R5 — Fidelidad.** El criterio A1 de validación contra los artículos falló (§91): ORCA llegó en el 0 % y AVOCADO en el 71 % en el
círculo de 10 agentes del ejemplo público. Decir «reproduce la seguridad, no la vivacidad del ejemplo público». BB-PSO sí reproduce las
tablas 5 y 6. Además, el α registrado de AVOCADO promedia también vecinos pasivos con α = 1 (`adaptador.py:151–152`,
`avocado_dd.py:197–200,210`), así que «α media 0.91 = adaptación activa» no lo demuestra. Hipótesis no verificada: en el atasco las
pistas quedan quietas, el adaptador las trata como pasivas y ORCA y AVOCADO resuelven el mismo LP.

**R6 — Misma entrada.** Sí: todos ven la misma salida de percepción; ninguno usa tentativas. La observación de V15a añade σ propia, edad
de localización e historia de pistas (`entorno.py:393–420`); es parte del método, no información privilegiada.

**R7 — Contactos.** El disco R_B frente a la estructura castiga a N13, que pasa más cerca de las paredes: sesgo en contra de V15a
(conservador). La medida por episodio ignora la exposición: los comparadores pasan el 55 % del tiempo parados, así que la no
inferioridad frente a ellos es una prueba débil de seguridad. La seguridad la aporta el marco (B1|M0 tiene 18.8 % de contactos). Añadir
contactos por robot-minuto en movimiento y no escribir «sin más contactos» como afirmación de seguridad de N13.

**R8 — Bifurcación.** Los dos marcos eran primarios; «es la comparación para el paper» se escribió tras ver que M15 fallaba. Lo que está
bien: enmiendas 1–3 anteriores a 148 M; Holm, Bonferroni α/6 e intersección-unión bien implementados (`analizar_sim.py:174–193`);
sensibilidades bien etiquetadas. Corregir: el titular informa los dos marcos; los p están en el piso del remuestreo (p_holm 0.0015):
escribir «p < 0.002, límite de 4000 réplicas»; justificar en una línea el margen de 0.5 pp.

**R9 — Heterogeneidad.** Δ`exito_real` pareado en MN por número de robots (calculado por el revisor):

| | N = 2 | N = 3 | N = 4 | GUI ×4 |
|---|---|---|---|---|
| V15a − ORCA | +19 pp | +35 pp | +40 pp | +61 pp |
| V15a − BBPSO | +7 pp [+4, +11] | +13 pp | +29 pp | +45 pp |

El agregado depende de la mezcla de celdas (GUI ×4 pesa el 20 %). La mayoría de los fallos de los comparadores son atascos, no
lentitud frente a T_max; una CDF de tiempos de llegada lo muestra sin correr nada.

**R10 — Atribución al RL.** V15a ≈ B1 en éxito (±2 pp). ΔP_ok es la medida con la que se entrenó (recompensa `derecho_paso`) y se
condiciona a conflictos detectados a posteriori, con conteos que difieren un poco entre brazos (2947 frente a 2956). Llamarla «medida
de entrenamiento» y añadir un P_ok definido de antemano (p. ej. quién pasa primero en el cruce geométrico predefinido de «extremos» y
GUI ×4). Enmarque propuesto, en este orden: (1) el marco común de despliegue, que además es lo que hace segura a N13; (2) N13 como
planificador recíproco adaptado a la plataforma; (3) la política RL como refinamiento de prioridades σ, desplegada a bordo, sin costo
detectable. Pregunta de control: si un lector que ya usa NH-ORCA pregunta «¿qué me llevo?», ¿es N13 o la política? Esa respuesta debe
ser el título.

**R11 — Validez externa.** N de 2 a 4, arena 4×4 m, v_max 0.20 y el generador de escenas con que se desarrolló N13 y se entrenó V15a: es
la cancha de N13. Opcional: una familia externa (círculo con N = 6–8 en arena mayor). Si no, escribir el alcance en el resumen.

**R12 — Corridas físicas.** `DIA_MARCO.md` no nombra un script de análisis congelado para las corridas `mrc_*`; «orden echado a la
suerte» no dice con qué procedimiento; siguen pendientes r4 y G4. r4 no ejecuta el mando (0.09, ±1.05) y BB-PSO lo manda en el 53–80 %
de sus ticks (§128): sin arreglarlo, BBPSO vuelve a ser una cota inferior.

## Corridas físicas del paquete 2

**Qué pueden mostrar 2–4 corridas:** que todos los planificadores corren a bordo con el mismo marco, y si el mecanismo predicho aparece
en los robots reales. En la celda GUI ×4 de 148 M, la fracción de giro en el sitio es V15a|MN mediana 0.09 (p90 0.13), BBPSO|MN mediana
0.41 (p10 0.27), ORCA|MN p10 0.42: las distribuciones no se solapan.

**Qué no pueden mostrar:** diferencias de éxito (con 0.67 y 0.22 simulados, el orden limpio V15a 2/2 y BBPSO 0/2 sale sólo con
probabilidad ≈ 0.27) ni seguridad (0 contactos en 4 corridas deja una cota superior al 95 % de ≈ 53 % por corrida).

**Diseño propuesto:** V15a|MN y BBPSO|MN, dos corridas cada uno, orden ABBA (bloque 1 «ida», bloque 2 «regreso»), el brazo que abre
sorteado con una semilla anotada en findings antes de ir a la arena. Con sólo 2 corridas: una por brazo, mismo sentido, orden sorteado.
Iguales: asignación robot↔esquina por sentido, plan de σ, mapa y umbral de batería.

**Precondiciones (si una falla, no se corre):** r4 arreglado; G4 medido (ciclos > 100 ms < 5 % con BBPSO+EN); script de análisis escrito
y con su hash en findings; predicciones de la escena exacta (B5) registradas.

**Texto propuesto para prerregistrar:**
> Corridas físicas del paquete 2: V15a|MN y BBPSO|MN, intercambio diagonal ×4, plan congelado, 90 s, orden ABBA (semilla S). Son
> demostración, no inferencia: la comparación de métodos viene sólo de la simulación de 148 M.
>
> Métricas por robot y corrida, calculadas con `<script>` (hash H): (M1) robots a ≤ 0.25 m de su meta según OptiTrack al final; (M2)
> fracción de ticks girando en el sitio (`enviado`: |v| < 0.02 y |ω| ≥ 0.2); (M3) contactos por huella y holgura mínima; (M4) tiempo de
> llegada; (M5) `cero_por_edad`, dt p95 y ciclos > 100 ms.
>
> Predicción de la simulación de la escena exacta (B5): bandas al 95 % de M1 y M2 por brazo. Cada corrida se califica «consistente» o
> «discrepante» según M2 y M1.
>
> Validez: los 4 robots arman a < 2 s entre sí, no aparece «NO ARRANCA», `cero_por_edad` ≤ 2 % en cada robot y el chequeo de salida pasa
> sin `--forzar`. Una corrida inválida se repite como máximo una vez, con el mismo brazo y sentido, y se informa. Un ALTO del operador
> por seguridad cuenta como corrida válida y fallida. Se informan todas las corridas; ninguna se repite para sustituir un fracaso.

## Análisis baratos propuestos

Scripts nuevos en `despliegue_marco/post148/` (no en el nivel superior de `despliegue_marco/`, ni en `rl/` ni en la raíz).

| | Análisis | Banco y n | Resuelve |
|---|---|---|---|
| B1 ★ | ORCA y AVOCADO con las configuraciones de mayor éxito de `ajuste.json` (T ≈ 1.04–1.13) y una variante con el radio de N13 (R_B = 0.18 vía un objeto PR en el `AdaptadorComparador`, sin tocar congelados), en MN | elegir en 147 M; confirmar en 149 M, n = 600–2000 | R1 |
| B2 | Reajuste prerregistrado en MN con el criterio primario | 147 M ajuste; 149 M evaluación única | R2 |
| B3 | B1\|MN sin C1/C2 y ORCA\|MN sin C5n | 600 semillas pareadas | R3 |
| B4 | Desde el JSON: tabla por N y familia, CDF de llegadas, contactos por robot-minuto, P_ok por episodio | `sim_148_primarios.json` | R7, R9, R10 |
| B5 | Escena física exacta en el entorno v15 con `sustituir()`, V15a\|MN y BBPSO\|MN | ~200 semillas nuevas | predicciones físicas |
| B6 | Trazas de α de AVOCADO sólo con vecinos recíprocos | ~20 episodios | R5 |

Costo estimado por el revisor (no medido): decenas de minutos para ORCA, AVOCADO y B1 con 600 episodios; horas para BB-PSO.

## Redacción de reemplazo propuesta

**1. Resultado principal:**
> En simulación (arena de 4×4 m, 2–4 robots SWAN, 2000 episodios pareados por brazo), con percepción, localización, llegada y un escudo
> de sólo frenado comunes a todos los métodos (marco MN, definido como neutro antes del estudio), N13 con la política aprendida completó
> el 73 % de los episodios, frente al 38 % de NH-ORCA y DD-AVOCADO y el 53 % de BB-PSO en sus configuraciones publicadas (+35, +35 y
> +21 pp; IC 97.5 % lejos de 0), sin más contactos (no inferioridad a 0.5 pp). La ventaja se concentra en escenas con 3–4 robots e
> intercambios simétricos; con 2 robots es de +19 pp frente a NH-ORCA y de +7 pp frente a BB-PSO.

Cuando esté B1: «Frente a NH-ORCA ajustado a la plataforma en el mismo marco, la diferencia es de X pp.»

**2. M15:**
> Con las capas de V15, diseñadas junto con N13, la ventaja en éxito es mayor (+54 pp), pero la regla prerregistrada no demuestra la no
> inferioridad en contactos: el límite superior es 0.76 pp, mayor que 0.5 pp. Cuatro de los cinco contactos de V15a fueron del disco
> circunscrito con la estructura; un análisis no prerregistrado indica que en esos cuatro casos la huella real no tocaba la estructura.

**3. Reajuste:**
> Un reajuste de presupuesto acotado (36 evaluaciones de 80 episodios), hecho en el simulador de V14 sin escudo y con un criterio
> dominado por los contactos, no cierra la brecha. Ese reajuste no optimizó el éxito en el marco evaluado, así que no establece el
> rendimiento de comparadores bien ajustados.

**4. RL:**
> La ventaja en éxito proviene del planificador N13, de la familia NH-ORCA y adaptado a la plataforma, no de la política aprendida: sin
> ella (B1) el éxito es el mismo (Δ = 0.000, IC 97.5 % [−0.021, +0.021]). La política aumenta el respeto a la prioridad σ, que es la
> medida con la que se entrenó (ΔP_ok +0.13 [0.10, 0.16]), y reduce el tiempo de llegada en ~1 s, sin costo detectable en éxito ni en
> contactos.

**5. Neutralidad y físico:**
> MN es neutro respecto de entradas y parámetros (criterios N1–N4, fijados antes del estudio), no respecto del desarrollo: N13 y su
> envoltura C1/C2 se desarrollaron con un escudo de sólo frenado en el lazo, y MN reduce el éxito de los comparadores en 4–6 pp frente
> a correr sin capas.
>
> Las corridas físicas son una demostración de despliegue y de mecanismo; no estiman diferencias de éxito.

Recomendación final del revisor: leer `REPORTE_MARCO_148.md` de corrido, como un revisor externo; tras seis rondas de auditoría, el texto
mezcla lo prerregistrado con lo descubierto después en más sitios de los marcados.
