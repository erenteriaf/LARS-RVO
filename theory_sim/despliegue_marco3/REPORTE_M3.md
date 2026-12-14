# Revisión de la serie física §132 y paquete de despliegue 3

> Este reporte se escribió antes de la serie física final del 11 dic. El resultado de esa serie está en
> `resultados/fisico_m3/sesion_20261211/metricas.json` y en el README de la raíz del repositorio.

Emiliano Rafael Renteria Flores — 2026-12-11. Prerregistro: `project_findings.md` §AAAAAA-133. Todo el análisis es fuera de línea.

## 1. En pocas palabras

- **El «nerf» existe, pero es del marco MN, no un fallo físico. Y no afecta sólo a V15.**
  - El escudo neutro EN cambió el mando en el 23 % de los ticks de V15a, 25 % de ORCA_A, 26 % de AVOCADO_A y 6 % de BBPSO_A. Lo frenó del todo en el 19–22 % (BBPSO_A: 5 %).
  - Es lo que predice la simulación de 149 M (24–36 %), así que el sistema físico se comporta como se diseñó.
  - En simulación (148 M), MN le quita 5 pp de éxito a V15a (0.784 → 0.732) y 2–4 pp a los comparadores literales. A BBPSO, además, le quita contactos: 19 % de los episodios en M0 contra 0 % en MN.
  - V15a sale más castigado porque se entrenó dentro de M15 (su escudo E13 es parte de lo que aprendió), mientras que los X_A se ajustaron dentro de MN.
- **Con el código se pueden arreglar cuatro cosas que afectaron la serie**:
  - el lazo de BBPSO_A a 200 ms;
  - el armado tardío por odometría sellada «en el futuro»;
  - que nadie detectara un motor muerto;
  - el desfase de arranque entre robots.

  También estaba el análisis, que no se había adaptado a los cambios del día.
- **Paquete 3** (`despliegue_marco3/`): cada método en su marco nativo, que es lo justo frente al «nerf»:
  - V15a|M15;
  - comparadores re-ajustados en M0 con el mismo presupuesto que §130;
  - MN queda como referencia.

  Además lleva los arreglos de infraestructura, iguales para todos. Las pruebas sin robots pasan. La simulación que elige y evalúa los comparadores en M0 está corriendo.

## 2. Resultados preliminares (12 corridas, 2026-12-10)

Análisis adaptado (`analisis/analizar_fisico_m3.py`):
- salida ≤ 0.25 m con rumbo libre (0.15 m en las dos primeras);
- armado a ≤ 3 s entre robots;
- M1 = robots a ≤ 0.25 m de su meta al final.

T = llegada a 0.15 m (OT) desde el primer movimiento propio. «esc» = fracción de ticks en que el escudo EN cambia el mando.

| corrida | robots | válida | M1 | T llegada (s) | esc | periodo p95 | huella mín |
|---|---|---|---|---|---|---|---|
| V15a_MN_1 | r1–r4 | sí | 4/4 | 40, 39 (r1, r2 llegaron a 0.15–0.25 m) | 0.12–0.48 | 100 ms | +0.24 |
| AVOCADO_A_MN_1 | r1–r4 | sí | 4/4 | 56 | 0.27–0.45 | 100 ms | +0.23 |
| BBPSO_A_MN_1 | r1–r4 | no (r3 armó 19 s tarde) | 3/4 | 55, 50 | 0.01–0.26 | **200 ms** | +0.40 |
| BBPSO_A_MN_2 | r1–r4 | sí | 4/4 | 44, 49, 92 | 0.00–0.21 | **200 ms** | +0.20 |
| ORCA_A_MN_1 | r1–r4 | no (r1 sin batería, sin registro) | 3/4 | 45, 78 | 0.19–0.49 | 100 ms | −0.04 (OT de r1 volteado: no creíble) |
| AVOCADO_A_MN_2 | r2–r4 | no (r3 arrancó 5.6 s tarde) | 3/3 | 40, 32, 52 | 0.16–0.30 | 100 ms | +0.29 |
| BBPSO_A_MN_3 | r2–r4 | sí | 3/3 | 30, 37, 93 | 0.00–0.13 | **200 ms** | +0.27 |
| ORCA_A_MN_2 | r2–r4 | sí | 3/3 | 23, 24, 50 | 0.01–0.26 | 100 ms | +0.23 |
| V15a_MN_2 | r2–r4 | no (r3 arrancó 6.0 s tarde) | 3/3 | 41 | 0.03–0.26 | 100 ms | +0.24 |
| V15a_MN_3 | r2–r4 | no (r3 arrancó 6.1 s tarde) | 3/3 | 31, 40, 48 | 0.13–0.45 | 100 ms | +0.28 |
| AVOCADO_A_MN_3 | r2–r4 | sí | 3/3 | 22, 63 | 0.11–0.24 | 100 ms | +0.41 |
| BBPSO_A_MN_4 | r2–r4 | no (r4: motor muerto desde 14 s) | 2/3 | 25, 34 | 0.00 | **200 ms** | — |

Lectura:
- Todos los brazos llegan con todos los robots cuando la corrida es válida.
- Las diferencias de tiempo están dominadas por r4, el más lento en casi todas.
- Con una corrida por brazo y estrato no hay comparación posible entre métodos: es un piloto.
- No hubo contacto creíble. El único (ORCA_A_MN_1) viene de un cuerpo OptiTrack mal calibrado.
- 6 de 12 corridas son válidas. Cinco de las seis inválidas lo son por fallos que el paquete 3 corrige o detecta (§3), y la sexta por la batería de r1.

## 3. Errores que se resuelven desde el código

| # | qué pasó | evidencia | arreglo en el paquete 3 |
|---|---|---|---|
| I1 | **BBPSO_A a 200 ms.** La agenda del paquete 2 salta al hueco siguiente de la rejilla de 100 ms cuando un tick llega tarde. | Tick de BBPSO_A p50 94–108 ms (núcleo 63–70 ms + ~30 ms de percepción). > 100 ms en 35–63 % de los ticks; periodo p95 200 ms. V15a/ORCA: 38 ms, 0 %. Por esto falló G4. | Re-anclar: periodo = max(100 ms, tick). Prueba: con ticks de 105 ms, el periodo pasa de 200 a 105 ms; con 40 ms no cambia. |
| I2 | **r3 armó 15–19 s tarde.** La pose por mapa exige 0 ≤ ahora − t_odom; la odometría que llega durante el tick queda sellada después de t0 y se descarta. Cada descarte reinicia la ventana de 1 s de LISTO. | En BBPSO_A_MN_1, 31 ticks «sin_pose» antes de armar; en todos la odometría era 0.1–10 ms posterior a t0. | Se acepta hasta 50 ms posterior. Con la regla nueva, 30 de los 31 ticks habrían tenido pose. |
| I3 | **Nadie detectó el motor muerto de r4** (BBPSO_A_MN_4). | Se enviaba (0.14, 0.55) y (0, 1.2), pero la odometría quedó en 0 desde t ≈ 14 s. No era el planificador. | Vigía: aviso a 3 s y ALTO de ese robot a 8 s; el análisis lo marca como fallo de hardware. |
| I6 | **r3 arrancó su proceso 6 s tarde** en tres corridas. | Armó 1.7 s después de su propio arranque, como los demás; numba tarda igual en todos (1.1–1.3 s). La demora es de ssh/docker. | Barrera GO: todos esperan en LISTO y el lanzador da GO a la vez. Humo: GO → ARMADO en 1.1 s. |
| I4 | **El análisis no estaba adaptado.** | Faltaba `tiempos['nominal']`. Aplicaba salida ≤ 0.10 m/±20°. No separaba estratos. No tenía M1 a 90 s. | `analizar_fisico_m3.py`, más G4′ por periodo real. |

## 4. Lo que no es de código

- **Baterías.** r1 murió a mitad de la serie y r4 probablemente al final. No hay telemetría de voltaje: hay que cargar y cambiar baterías.
- **OptiTrack.**
  - La inclinación del cuerpo de r2 subió de 2° a 45° durante la sesión; la de r3 y r4, de ~2° a 10–16°.
  - El cuerpo de r1 apareció volteado (162–165°) en dos corridas.
  - Hay que revisar los marcadores y recrear los rigid bodies.
  - El análisis ya descarta contactos OT con cuerpos no confiables.
- **r4 degradado.** Avanza al 65–75 % de lo mandado y casi no gira mientras avanza. No se compensa en código, porque cambiaría la planta respecto a la simulación: se estratifica.

## 5. Paquete 3: resultados de simulación y lo que corre esta noche

**149 M** (2000 episodios por brazo, 0 errores, seeds nuevas):

| brazo | éxito real | contactos |
|---|---|---|
| V15a\|M15 | 0.754 | 0.45 % |
| V15a\|MN | 0.716 | 0.05 % |
| ORCA_0\|M0 | 0.719 | 1.05 % |
| AVOCADO_0\|M0 | 0.705 | 0.90 % |
| BBPSO_0\|M0 | 0.720 | 5.35 % |
| ORCA_A\|MN | 0.671 | 0 % |
| AVOCADO_A\|MN | 0.654 | 0 % |
| BBPSO_A\|MN | 0.673 | 0.10 % |

- **Primarias (V15a|M15 − X_0|M0, Holm sobre 3): V15a SUPERA a los tres en su marco nativo.**
  - ORCA: +3.5 pp [+1.1, +5.9].
  - AVOCADO: +5.0 pp [+2.5, +7.3].
  - BBPSO: +3.4 pp [+1.3, +5.8].
  - En contactos, V15a es no inferior a los tres.
  - La ventaja está casi toda en el intercambio simétrico de 4 robots (GUI×4: +11 a +18 pp). En mezclas de 2–3 robots es prácticamente 0.
- **El «nerf» tenía un precio, pero también una razón.**
  - El escudo EN le cuesta a V15a 3.8 pp de éxito, pero le baja los contactos de 0.45 % a 0.05 %.
  - Sin escudo, los comparadores re-ajustados alcanzan el éxito de V15a|MN, pero con 2× (ORCA, AVOCADO) a 12× (BBPSO) los contactos de V15a|M15.
- **G-S (¿un X_0 es seguro sin escudo en físico?): falla en los tres.**
  - Contactos: ORCA 1.05 %, AVOCADO 0.90 %, BBPSO 5.35 %; el límite es 0.5 %.
  - Por la regla prerregistrada, en la arena corren con el escudo, como X_A|MN.
- **G-P3 (paridad a bordo ↔ simulación): OK.**
  - Diferencia de mando |Δu| = 0.
  - 24 de 24 episodios de 149 M reproducidos idénticos.
- **Error encontrado y corregido antes del físico.**
  - El controlador congelado del paquete 2 rechaza M0 sin una bandera explícita, y el paquete 3 no la pasaba.
  - Ahora se pasa sólo para los X_0, y se probó con el humo TCP.
  - Hoy no afecta, porque ningún X_0 corre en físico.

**Serie física de esta noche** (`DIA_20261211.md`, ayudante `serie133.py`):
- Brazos: V15a|M15, ORCA_A|MN, AVOCADO_A|MN y BBPSO_A|MN.
- 16 corridas en 4 bloques intercalados, con sentido alternado.
- Cambia respecto al 10-dic: V15a corre en su marco nativo, hay barrera GO, el lazo de BBPSO_A va a 100 ms, el vigía detecta motores muertos y se acepta la odometría con sello posterior.

**Qué espera la simulación para esta noche:**
- V15a|M15 debería llegar ~8–10 pp por encima de cada X_A|MN:
  - ORCA: +8.3 [+5.8, +10.7];
  - AVOCADO: +10.0 [+7.5, +12.4];
  - BBPSO: +8.1 [+5.5, +10.4].
- Con 4 corridas por brazo, la serie física sólo puede mostrar si la tendencia se ve. No tiene potencia para confirmarla.
