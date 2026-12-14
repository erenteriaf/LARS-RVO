# Reporte físico 2026-11-27 — comparación de los métodos puros (serie corta) y auditoría de justicia

Claude, 2026-11-29. Prerregistro: `project_findings.md` §AAAAAA-128, escrito antes de calcular. Todo es **descriptivo**: con n = 5
corridas (2 + 2 + 1) no hay prueba confirmatoria y no se declara ninguna diferencia como significativa.

Todas las cifras salen de los registros de `despliegue_v14/registros/sesion_20261127/`: OptiTrack `ot.csv` con `cal_ot.json`,
lanzador y registro a bordo. Se pueden regenerar con los scripts de la §10.

---

## Resumen ejecutivo

- **Llegadas a ≤ 0.15 m (OptiTrack):** BBPSOL 4/8, AVOCADOL 2/7 (más r2, que estuvo quieto por falla de arranque), ORCAL 0/4. Con el
  criterio del protocolo (≤ 0.25 m al final) salen exactamente los mismos conteos.
  - **BB-PSO:** en sus dos corridas llegaron r1 (σ 1) y r2 (σ 0.67); r3 y r4, los de menor prioridad, no llegaron.
  - **AVOCADO:** sólo llegaron robots en AVOCADOL_1 (r1 y r4), la corrida en la que r2 no se movió y quedaron 3 robots móviles.
  - **ORCA y AVOCADOL_2:** ninguno llegó; todos quedaron a 1.6–2.4 m de su meta.
- **Seguridad:** 0 contactos robot-robot y 0 contactos con estructura en las 5 corridas.
  - Distancia mínima entre huellas: ORCA 0.18 m, AVOCADO 0.18–0.20 m, BB-PSO 0.21–0.32 m.
  - Distancia mínima entre centros: 0.46–0.60 m.
- **Atasco de ORCA/AVOCADO:** en ORCAL_1 y AVOCADOL_2 los 8 robots pasan el 47–68 % del tiempo detenidos girando en el sitio y dan
  1860–5040° de giro total cada uno. En AVOCADOL_1, con 3 robots móviles, ese tiempo baja a 20–57 %. **Es el comportamiento fiel del método, no un defecto ni una reacción a fantasmas.** La evidencia:
  - La reproducción fuera de línea, tick por tick, da la misma decisión que a bordo en el 99–100 % de los ticks.
  - Quitar las pistas fantasma elimina el **0 %** de los ticks de giro, y quitar las paredes también el 0 %.
  - El giro lo producen los **robots reales**: los robots se quedan a ~0.66 m entre sí. Esa es exactamente la suma de radios de
    DD-AVOCADO, r_r + r_i + 2ε_max = 2·0.23 + 0.20.
  - En simulación, con el mismo código, la misma escena y **percepción perfecta** (sin fantasmas), ORCA y AVOCADO también se atascan:
    llegan 34–38 % de los robots y giran en el sitio el 68–72 % del tiempo.
- **BB-PSO corrió en desventaja de infraestructura, ajena al método:**
  1. Su cómputo a bordo (p50 57–69 ms, p95 78–110 ms) estira el ciclo a 200 ms.
  2. Con eso, el **relevo a bordo publicó v = ω = 0 por «mando vencido» (> 0.25 s)** entre el 14 % y el 32 % del tiempo en r1, r2
     y r3: de 8 a 28 s de 90. A ORCA y AVOCADO esto les pasó ≤ 2 % del tiempo.
  3. r4 no ejecuta el mando típico de BB-PSO, (v 0.09, |ω| 1.05): se queda quieto el 53–63 % de las veces que lo recibe, contra
     ≤ 3 % en r1 y r3. Ya en el 19-nov se había visto que r4 gira la mitad de lo que se le manda (§106).
- **Auditoría:** los hashes a bordo coinciden con los congelados en los 19 registros; los comandos son idénticos salvo método, semilla,
  meta, σ y pose inicial; los parámetros son los literales.
  - **Veredicto:** ORCAL y AVOCADOL son **fieles y se corrieron de forma justa**, con las desventajas comunes ya declaradas
    (percepción LIDAR y 10 Hz).
  - BBPSOL es **fiel como método**, pero **sus 2 corridas subestiman su desempeño** por el relevo y por r4: léanse como una cota
    inferior.

---

## 1. Qué se corrió

Escena: Intercambio diagonal ×4, con los planes congelados `plan_comparacion_{ida,regreso}.json`. Salidas en (±1.1, ±1.1) y cada robot
va a la esquina opuesta. σ = 1 / 0.67 / 0.33 / 0 para r1–r4. v_max 0.20 m/s, 90 s a bordo, configuración **literal** y método puro:
sin escudo, sin geocerca y sin paro.

| corrida | sentido | inicio | notas |
|---|---|---|---|
| `ser_AVOCADOL_1` | regreso | 20:23 | r2 **no se movió**: su controlador no arrancó (`No module named 'comparadores'`). El usuario declaró la corrida válida, así que quedaron 3 robots con AVOCADO más r2 quieto como obstáculo. Los 3 robots precompilaron numba ~27 s antes de armar, igual para los tres. |
| `ser_BBPSOL_1` | ida | 20:28 | r2 recién sincronizado: precompiló numba 27 s y **armó ~24 s después** que los demás. |
| `ser_ORCAL_1` | regreso | 20:32 | — |
| `ser_AVOCADOL_2` | ida | 20:37 | primera corrida con r3 recalibrado en OptiTrack. |
| `ser_BBPSOL_2` | regreso | 20:41 | — |

Las 5 pasaron el chequeo de salida (≤ 0.10 m y ± 20°) sin `--forzar`, según `corridas_operador.jsonl`. OptiTrack cubrió el 99.2–100 %
de cada ventana. El ICP a bordo corrigió el 100 % de los barridos, sin rescates.

---

## 2. Tabla por método

Medianas [rango] sobre los recorridos con registro a bordo; en AVOCADO se excluye a r2 quieto. «t desde mov» = tiempo desde el
primer movimiento propio (> 0.05 m) hasta entrar a ≤ 0.15 m.

| | **AVOCADOL** (2 corridas) | **BBPSOL** (2) | **ORCAL** (1) |
|---|---|---|---|
| llegan a ≤ 0.15 m | **2/7** (r1 y r4, ambos en _1) | **4/8** (r1 y r2 en las dos) | **0/4** |
| llegada del protocolo (≤ 0.25 m al final) | 2/7 | 4/8 | 0/4 |
| corridas con contacto robot-robot / estructura | 0/2 / 0/2 | 0/2 / 0/2 | 0/1 / 0/1 |
| huella mínima por corrida (m) | 0.196, 0.183 | 0.211, 0.316 | 0.177 |
| centros mínima por corrida (m) | 0.532, 0.463 | 0.543, 0.603 | 0.464 |
| t de llegada desde el movimiento propio (s) | 56.0 [51.2–60.8] | 75.7 [43.3–79.6] | — |
| t de llegada desde el primer tick armado (s) | 56.8 [52.0–61.6] | 77.7 [58.7–81.4] | — |
| distancia final a la meta (m) | 1.68 [0.05–2.23] | 0.63 [0.05–2.85] | 2.08 [1.57–2.40] |
| recorrido/recta | 1.54 [1.35–2.06] | 1.58 [0.56–2.02] | 1.58 [1.16–1.81] |
| recorrido/recta de los que llegan | 1.40 [1.29–1.51] | 1.69 [1.18–1.88] | — |
| giro total (°) | 4008 [924–5043] | 2900 [711–3477] | 4487 [2322–4987] |
| detenido (v enviado < 0.02) | 0.57 [0.21–0.70] | 0.16 [0.01–0.32] | 0.62 [0.49–0.68] |
| …de eso, girando en el sitio (\|ω\| ≥ 0.2) | 0.57 [0.20–0.68] | 0.15 [0.01–0.31] | 0.60 [0.48–0.66] |
| quieto según OptiTrack (< 0.02 m/s) | 0.13 [0.04–0.36] | 0.21 [0.08–0.74] | 0.15 [0.13–0.37] |
| relevo en cero por mando vencido | 0.00 [0.00–0.02] | **0.18 [0.02–0.32]** | 0.00 [0–0] |
| inversiones de ω / min (§106) | 62 [26–81] | 45 [19–90] | 55 [47–83] |
| cómputo por tick a bordo, p50 / p95 (ms) | 5.9 / 10.4 | **61.9 / 88.8** | 5.8 / 9.5 |
| periodo real p50 / p95 (ms); ciclos > 150 ms | 100 / 101; 0 % | 100 / **200**; **30 % [10–61]** | 100 / 101; 0 % |
| mando «esquina» de P_AHV (v ≈ 0.09, \|ω\| ≥ 1) | 0.15 | **0.57** | 0.14 |

Notas para leer la tabla:
- **«Detenido» frente a «quieto según OptiTrack».** En ORCA/AVOCADO la diferencia es el giro en el sitio: el robot está detenido en v
  pero sí gira. En BB-PSO es al revés: el método manda avanzar, pero el robot no se mueve. Las causas son el relevo en cero y r4
  (§5.4).
- **Inversiones.** Las de los comparadores (19–90 por min) se pueden comparar con las de V14 del 19-nov, 1.1–2.1 por min (§106), sólo
  como contexto.

### Por corrida y robot (llegada ≤ 0.15 m)

| corrida | r1 (σ 1) | r2 (σ 0.67) | r3 (σ 0.33) | r4 (σ 0) |
|---|---|---|---|---|
| AVOCADOL_1 | **llega** 51.2 s | quieto (falla) | no, 0.64 m | **llega** 60.8 s |
| BBPSOL_1 | **llega** 79.6 s | **llega** 43.3 s (armó 24 s tarde) | no, 1.17 m | no, 2.41 m |
| ORCAL_1 | no, 1.81 m | no, 1.57 m | no, 2.36 m | no, 2.40 m |
| AVOCADOL_2 | no, 2.23 m | no, 2.17 m | no, 2.06 m | no, 1.68 m |
| BBPSOL_2 | **llega** 79.0 s | **llega** 72.3 s | no, 1.45 m | no, 2.85 m |

Tiempos desde el primer movimiento propio. «no, X m» = distancia final a la meta.

---

## 3. Figuras (`comparadores/resultados/fisico_20261127/`)

- `fig1_trayectorias.png`: trayectorias de OptiTrack por corrida, sobre el mapa a bordo.
- `fig2_distancia_meta.png`: distancia a la meta contra el tiempo. Se ve el estancamiento de ORCA/AVOCADO a ~2 m.
- `fig3_tiempo_detenido.png`: tiempo detenido por robot, separado en giro en el sitio, detenido sin girar y relevo en cero.
- `fig4_computo_periodo.png`: cómputo a bordo y periodo real del ciclo.
- `fig5_contrafactual_atasco.png`: reproducción fuera de línea; qué fracción del giro desaparece en cada contrafactual.
- `fig6_sim_vs_fisico.png`: la misma escena en simulación (LIDAR y percepción perfecta) junto al físico.

![trayectorias](resultados/fisico_20261127/fig1_trayectorias.png)
![distancia](resultados/fisico_20261127/fig2_distancia_meta.png)
![detenido](resultados/fisico_20261127/fig3_tiempo_detenido.png)
![computo](resultados/fisico_20261127/fig4_computo_periodo.png)
![contrafactual](resultados/fisico_20261127/fig5_contrafactual_atasco.png)
![sim](resultados/fisico_20261127/fig6_sim_vs_fisico.png)

En la fig. 3 el relevo en cero puede solaparse con tiempo en que el método ya mandaba v = 0, así que la barra total es una cota
superior.

---

## 4. Auditoría de implementación (J1–J3)

### J1. Hashes — PASA

`sha256sum -c comparadores/congelado_20261123.sha256` da OK en los 16 archivos de la laptop.

A bordo, el evento `comparador` de cada robot (19 registros: 5 corridas × 4 robots, menos r2 en AVOCADOL_1) trae los hashes de los 8
`.py` congelados que viajan al robot: `controlador_comparador`, `nucleo_comparador`, `adaptador`, `configs` y `metodos/*`. Los 19
coinciden con la lista congelada. Los dos juegos de hashes a bordo sólo difieren en `corrida.py`, el ayudante de la laptop, que no
está en el lazo de decisión.

### J2. Mismas condiciones — PASA

- **Comandos.** Los 20 comandos del evento `arranque`, quitando método, semilla, σ, meta y pose inicial, son el MISMO texto:
  `--config literal --v_max 0.20 --fuente-pose mapa --rayos-invertidos --duracion 90 --mapa …/mapa_arena_20261119b.npz --archivo-rescate
  … --sin-bloqueos --desconocidos --no-registrar-barridos`.
- **Plan.** Metas y σ coinciden con el plan del sentido en los 20.
- **A bordo.** El registro confirma `puro=True`, `sin_bloqueos=True`, `desconocidos=True`, `fuente_pose=mapa`, v_max 0.2 y ω_max 1.2.
- **Salida.** Chequeo OK en las 5 corridas, sin `--forzar`.

### J3. Parámetros contra los artículos — PASA (con las desviaciones ya declaradas en §116–§120 y en la adenda)

| método | registrado a bordo | artículo | estado |
|---|---|---|---|
| DD-AVOCADO | ε_max 0.10 m, T 0.35 s, P_AHV rectángulo en malla 80×80 = [−0.0025, 0.185] × [±0.071] m/s, radio par r_r + r_i + 2ε_max = 0.66 m, opinión a 0.3 / c 0.7 / d 2 / κ 14.15 / ε 3.22 / δ 0.57, τ 2.5 s, 15 vecinos a 2.5 m | Robotics 15(4):72 y código público (§117, §120) | coincide |
| NH-ORCA | α = ½, control NH ecs. 8–9 (giro en el sitio si θ_H/T > ω_max), referencia = v_H actual, mismos ε, T y τ que DD-AVOCADO | Alonso-Mora et al. 2013 | coincide; ε 0.10 en lugar de 0.01 y τ 2.5 en lugar de 7 (declarado, adenda 2) |
| BB-PSO | α 2, β 3, T_h 1.5 s, d_safe 2.1 m, N 40, \|RV\| 50, ip 0.85, P = σ, D5′, caja, envoltura D8 (T 0.35, ε 0.10), a_max 1.5 m/s² | Sanchez-Vaca et al. §4.1 | coincide; a_max 1.5 del SWAN en lugar de 2.0 del JetAuto (declarado en `adaptador.py`) |

---

## 5. Auditoría de justicia (J4) y del atasco (J5)

### 5.1 J5 — ¿El atasco de ORCA/AVOCADO es fiel? **Sí.**

**Método** (`comparadores/reproduccion_atasco_20261127.py`):
- Se vuelve a ejecutar el MISMO código del método con las entradas registradas en cada tick: pistas en el marco del robot, meta, rumbo
  de odometría y la v_H comprometida del tick anterior.
- Como estructura se usa el mapa en el marco del robot, porque los barridos no se registraron.
- AVOCADO se reproduce en secuencia, con su opinión.

**Fidelidad** (criterio prerregistrado: ≥ 90 %): en los 11 robots-corrida de ORCA/AVOCADO la reproducción da la misma región NH que a
bordo en el **99.1–100 %** de los ticks. El error de v_H tiene mediana 0.000 m/s y p90 ≤ 0.002 m/s. **Pasa.**

**Contrafactuales.** Fracción de los ticks de giro reproducidos que desaparece (mediana [rango] de los 11):

| variante | ¿prerregistrada? | giro que desaparece |
|---|---|---|
| sin pistas fantasma (> 0.40 m de todo robot real) | sí | **0.00 [0.00–0.002]** |
| sin paredes ni cajas | exploratoria | 0.00 [0–0] |
| robots reales como recíprocos (α = ½ u opinión) en lugar de pasivos | exploratoria | 0.03 [0.01–0.05] |
| sin ninguna pista | exploratoria | 0.31 [0.18–0.44] |

**Lectura:**
1. **Los fantasmas no causan el atasco.** En estas corridas el 0–41 % de las pistas son fantasmas, pero casi nunca son la pista más
   cercana: lo son en el 0–3 % de los ticks en ORCA/AVOCADO y en ≤ 17 % en BB-PSO. Además están lejos: hay ≤ 0.1 fantasmas por tick a
   menos de 0.96 m. Quitarlas no cambia ninguna decisión.
2. **La causa son los robots reales y la geometría del método.**
   - En los ticks de giro, el vecino real más cercano está en mediana a **0.66 m**, justo la suma de radios inflada de DD-AVOCADO.
   - En el 34–54 % de esos ticks hay un robot real dentro de ese radio. Entonces la línea ORCA usa la rama de «colisión», con
     u ∝ R/Δt = 6.6 m/s, y el LP queda infactible: el 23–38 % de los ticks de giro pasan por LP3.
   - P_AHV sólo admite avanzar (x ≥ −0.0025 m/s), así que la v_H de menor violación queda atrás o de lado del robot.
   - El control NH-ORCA, ec. 8 (si θ_H/T > ω_max), manda **girar en el sitio a ω_max = 1.2**.
   - Al girar, la meta queda detrás: el contrafactual «sin pistas» sólo quita el 31 % del giro, porque el resto es girar de vuelta
     hacia la meta. El robot vuelve a acercarse, choca otra vez con el radio de 0.66 m, y el ciclo se repite.
3. **Tratar a un robot detenido como pasivo** (α = 1, la lectura declarada en §118) **apenas pesa**: 1–5 % del giro.
4. **Simulación, exploratoria** (`comparadores/sim_diagonal4_20261127.py`): MISMA escena, mismo código, 20 semillas, 90 s.

   | brazo | percepción | robots que llegan | giro en el sitio (mediana) | episodios con contacto |
   |---|---|---|---|---|
   | ORCAL | LIDAR simulado | 37.5 % | 0.55 | 5 % |
   | ORCAL | **perfecta** (oráculo «real» de §119) | 33.8 % | **0.72** | 0 % |
   | AVOCADOL | LIDAR simulado | 38.8 % | 0.55 | 10 % |
   | AVOCADOL | **perfecta** | 35.0 % | **0.70** | 0 % |
   | BBPSOL | LIDAR simulado | 61.3 % | 0.34 | 20 % |
   | BBPSOL | **perfecta** | 66.3 % (r4 σ 0: 0 %) | 0.09 | 5 % |

   - Con estado exacto y sin fantasmas, ORCA y AVOCADO **giran más**, no menos. Esto confirma que el atasco es del método en esta
     escena. El físico (ORCA 0/4, AVOCADO 2/7) queda en el mismo orden que la simulación.
   - En BB-PSO con percepción perfecta el robot de σ = 0 no llega nunca, por la ec. 14 con d_safe 2.1 m. El patrón del físico
     (llegan r1 y r2, no r3 ni r4) es el esperado de su prioridad.

**Conclusión J5:** no hay defecto de implementación ni del adaptador DD. El atasco es la respuesta prescrita por NH-ORCA / DD-AVOCADO,
con sus parámetros de hardware (ε_max 0.10, T 0.35), al radio que circunscribe al SWAN (R_B 0.23 m) en un intercambio de 2.2 m por
lado. La suma de radios de 0.66 m no deja pasar a 4 robots por el centro. No se propone corrección: cambiar el radio o ε sería un brazo
«reajustado», no el literal.

### 5.2 J4 — Desventajas que no vienen del método

| desventaja | a quién afecta | magnitud medida | efecto probable |
|---|---|---|---|
| **Relevo en cero por mando vencido.** Cómputo de 60–110 ms → el ciclo salta a 200 ms → el mando llega con > 0.25 s y el relevo publica cero. El mando se sella al INICIAR el tick y el relevo lo vence 0.25 s después; el siguiente llega a 0.2 s + cómputo ≈ 0.26–0.31 s. | **BB-PSO** | r1–r3: 14–32 % del tiempo armado (8–28 s de 90); r4: 2–4 %; ORCA/AVOCADO ≤ 2 % | Frena a BB-PSO a pulsos; sus llegadas (75–80 s, al límite de 90) y las no llegadas de r3 quedan **subestimadas**. No previsto en el protocolo §4.3, que sólo anticipaba reportar la frecuencia. |
| **r4 no ejecuta el mando «esquina» (0.09, ±1.05)**: una rueda queda a −0.016 m/s y la otra a 0.20 m/s | sobre todo **BB-PSO**, que lo manda en el 53–80 % de los ticks de r4 | r4 quieto tras ese mando: 53–63 % en BB-PSO y 33–43 % en ORCA/AVOCADO; r1/r3 ≤ 1 %; r2 0–23 % | BB-PSO r4 avanzó netamente sólo 0.7 y 0.3 m hacia su meta (distancia final 2.41 y 2.85 m de 3.1); su falla es en buena parte de la planta. Coincide con §106: r4 gira la mitad de lo mandado. |
| **Cómputo de BB-PSO**, ciclo de 200 ms | BB-PSO | 10–61 % de ciclos > 150 ms; el método supone Δt 0.1 fijo | Declarado en el protocolo §4.3; el artículo reporta 142 ms. |
| **Periodo de 100 ms** frente a los 50 ms del hardware de DD-AVOCADO | ORCA y AVOCADO | 100 ms exactos (p95 ≤ 102) | Declarado (adenda 6). No se puede medir aquí; en la simulación a 100 ms el atasco aparece igual. |
| **Pistas fantasma** de la percepción común | todos | 0–41 % de las pistas, casi nunca la más cercana | **Sin efecto medible** en ORCA/AVOCADO (contrafactual 0 %). En BB-PSO entran sólo como VO en el RAV (D5′). |
| **Percepción LIDAR** en lugar del estado exacto | los tres (§119) | en la escena física simulada, perfecta frente a LIDAR: ORCA y AVOCADO llegan ~3–4 puntos menos, BB-PSO 5 más | Ya declarado como desventaja de percepción (adenda 5); en esta escena no explica el atasco. |
| **r2 quieto en AVOCADOL_1** | AVOCADO | 3 robots móviles + 1 obstáculo fijo | Escena distinta y probablemente MÁS fácil: las dos únicas llegadas de AVOCADO son de esa corrida. No se mezcla sin nota. |
| **r2 armó 24 s tarde en BBPSOL_1** (numba sin caché tras sincronizar) | BB-PSO | entró cuando los demás ya habían cruzado | Probablemente le facilitó la llegada a r2 (43 s desde su movimiento). En AVOCADOL_1 los 3 robots precompilaron ~27 s: simétrico. |
| **Rumbo de OptiTrack de r3 inválido antes de ~20:40** y `--pose-inicial` derivada de él (AVOCADOL_1, BBPSOL_1, ORCAL_1) | todos, en esas 3 | rumbo inicial de r3 a bordo: 39.8° en AVOCADOL_1 (`args.pose_inicial`) | **Sin efecto medible.** ICP corrigió el 100 % sin rescates. El error ICP↔OT de r3 en posición tiene mediana 3.4–5.6 cm, igual que en AVOCADOL_2/BBPSOL_2 (4.2–5.0 cm). Con la calibración nueva (q_ref del cuerpo rehecho) la posición de OT de r3 es válida en las 5. |
| **Inclinaciones de 29–45° de r1/r2** en OptiTrack (q_ref viejo) | medición | rumbo OT frente a ICP: r1/r2 10–21°; r4 2–7° | Sólo afecta al **rumbo** de OT, no a la posición. Validación independiente con la dirección del movimiento (avance recto): el error de ICP tiene mediana 2–12° y el de OT 2–16°; en r1/r2 el ICP es menor en 5 de 8 casos, así que ninguno es claramente mejor. Para la huella se usó el rumbo ICP (regla prerregistrada: > 10°). **Sensibilidad:** con el rumbo de OT en todos, la huella mínima por corrida es 0.234 / 0.209 / 0.199 / 0.199 / 0.316 m, frente a 0.196 / 0.211 / 0.177 / 0.183 / 0.316 m con ICP. El «0 contactos» no depende del rumbo. |

### 5.3 Defecto de ANÁLISIS encontrado (no de los métodos)

`v15/huella.distancia` devuelve la cota inferior `d_centros − 2·RADIO_MAX` cuando los centros están a más de 0.469 m. Esa cota vale
≈ 0 entre 0.47 y 0.50 m. Con la regla de `analisis_fisico.py` («dudoso» si |h| ≤ 0.03), eso marca como **dudosos** pares que en
realidad están a ~0.18 m. Aquí lo hizo en ORCAL_1 r1–r3 y en AVOCADOL_2 r2–r4.

- `analisis_serie_20261127.py` calcula la distancia **exacta** (SAT / punto-segmento) en todo cuadro con centros a < 1 m.
- **Propuesta:** en el análisis de las corridas que faltan, usar la distancia exacta. `analisis_fisico.py` está congelado: se cambia
  sólo como desviación declarada, o se usa este script.

### 5.4 Propuestas de corrección (ningún archivo congelado se tocó)

1. **Relevo y BB-PSO.** Antes de las corridas que faltan, elegir UNA de estas opciones y declararla:
   - (a) STALE = 0.35 s para TODOS los brazos (`despliegue_v14/nucleo_relevo.py`; el paro sigue siendo < 0.5 s);
   - (b) sellar `t_env` al TERMINAR el cálculo (`controlador_v14.py`);
   - (c) correr BB-PSO a 5 Hz honestos (Δt 0.2 en el método).

   (a) y (b) no cambian ningún método. Verificarlo con un pasivo de BB-PSO: el contador `vencido` debe quedar ≈ 0.
2. **r4:** probar en el sitio el mando (0.092, ±1.05) y la zona muerta de sus ruedas, con batería llena. Si no responde como r1/r3,
   repararlo, o rotar qué robot ocupa cada esquina/σ para no cargar siempre a σ = 0 con r4.
3. **numba:** después de cada `sincronizar.sh`, correr un pasivo para precompilar. Así todos arman a la vez.
4. **Análisis:** distancia exacta de huella (§5.3).
5. **ORCA/AVOCADO:** nada que corregir; el atasco es fiel.

---

## 6. Veredicto de justicia por método

| método | J1 | J2 | J3 | J5 (defecto) | desventaja J4 propia | **veredicto** |
|---|---|---|---|---|---|---|
| **ORCAL** | pasa | pasa | pasa (ε/τ de DD-AVOCADO, declarado) | no hay defecto; atasco fiel | periodo 100 ms (declarado) | **Implementación fiel y corrida justa.** Sólo pesan las desventajas comunes ya declaradas (percepción LIDAR, 10 Hz). Ninguna explica su 0/4. |
| **AVOCADOL** | pasa | pasa | pasa | no hay defecto; atasco fiel | periodo 100 ms; AVOCADOL_1 con r2 quieto (escena más fácil) | **Implementación fiel y corrida justa**, con la nota de que AVOCADOL_1 tuvo 3 robots móviles: sólo AVOCADOL_2 es el escenario de 4. |
| **BBPSOL** | pasa | pasa | pasa (D1–D8, a_max SWAN) | no aplica (sin atasco de giro; patrón de prioridad fiel) | **relevo en cero 14–32 %**, **r4 no ejecuta su mando típico**, ciclo de 200 ms; r2 armó tarde en _1 (a favor) | **Implementación fiel, con desventajas de infraestructura importantes que no vienen del método.** Sus 4/8 llegadas y sus tiempos (75–80 s) son una **cota inferior**. Para una comparación justa con BB-PSO hay que resolver el relevo y r4 (§5.4) antes de completar sus corridas. |

---

## 7. Limitaciones

- **n = 5 corridas** (AVOCADO 2, una de ellas con 3 robots móviles; BB-PSO 2; ORCA 1). Todo es descriptivo: no hay prueba
  confirmatoria, intervalo útil ni orden entre métodos. El orden de los brazos no se sorteó: fue el del día (§127).
- **Escena única,** Intercambio diagonal ×4, la misma en la que se ajustó V14.
- **Medición:**
  - los rumbos de OptiTrack de r1, r2 y r3 están afectados por cuerpos de Motive rehechos o inclinados;
  - la huella usa el rumbo ICP, con un error de 2–12° frente a la dirección del movimiento;
  - el centro del cuerpo de Motive no se calibró al eje de la huella (pivote de 1–6 cm, §123).
- **Lo exploratorio:** la reproducción usa el mapa como estructura, no los barridos; su fidelidad fue de 99–100 %. La simulación
  diagonal y los contrafactuales distintos de «sin fantasmas» se añadieron después del prerregistro: son exploratorios.
- **El tiempo de llegada** de los que llegan está cerca del límite de 90 s en BB-PSO: con más tiempo podrían llegar más.
- **Faltan del protocolo:** no hubo video ni registro de baterías por corrida.

## 8. Qué falta para 5 corridas por método

**AVOCADOL ×3, BBPSOL ×3, ORCAL ×4** (12 corridas, en rotación BBPSOL → ORCAL → AVOCADOL, alternando sentido, §127). Antes de correr:
- resolver el relevo para BB-PSO (§5.4-1) y revisar r4 (§5.4-2);
- precompilar numba en los 4 robots;
- confirmar los 4 robots en `comparadores/` (r2);
- usar la distancia exacta de huella.

La tabla aleatorizada de 32 corridas de §113/§122 sigue intacta y sin usar.

## 9. Contexto (NO es comparación directa)

- **V14** (sesión del 19/20-nov, misma escena Intercambio diagonal ×4, otra fecha, configuración ajustada en esa arena con r 0.18 y σ
  distintas; §99–§106): en la configuración final llegaban los 4 robots en ~25–29 s (M), con 1.1–2.1 inversiones/min, y hubo un
  contacto leve r2–r1 en ~30 corridas.
- **V15-α** (mismo día, escenas U01–U05 de cruce forzado, distintas de esta; §126): llegaron todos los robots en las 5 corridas, T
  medio 28 s, 0 contactos de huella y P̂_ok 0.43.
- Por cómo se protocolizó (§113, §7): las diferencias se atribuyen al SISTEMA completo, con su escudo y su configuración, y no se
  comparan cifras entre escenas distintas.

## 10. Reproducir

Desde `theory_sim`, con `export SWAN_SESION=sesion_20261127`:

```bash
.venv-rl/bin/python -m comparadores.analisis_serie_20261127
```
```bash
.venv-rl/bin/python -m comparadores.reproduccion_atasco_20261127
```
```bash
.venv-rl/bin/python -m comparadores.sim_diagonal4_20261127 20 10
```
```bash
.venv-rl/bin/python -m comparadores.figuras_fisico_20261127
```

Salidas en `comparadores/resultados/fisico_20261127/`: `metricas.json`, `reproduccion_atasco.json`, `sim_diagonal4.json`,
`analisis_serie.out` y `sim_diagonal4.out`. El caché del OptiTrack recortado está en `ot_ser.npz`. Ningún archivo congelado se
modificó: `sha256sum -c comparadores/congelado_20261123.sha256` da OK.
