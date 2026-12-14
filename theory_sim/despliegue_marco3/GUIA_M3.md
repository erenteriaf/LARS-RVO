# Paquete de despliegue 3 — guía de operación (findings §AAAAAA-133)

Autor: Emiliano Rafael Renteria Flores. Paquete preparado el 2026-12-11. Todo se probó fuera de línea, sin robots.

## Qué cambia respecto al paquete 2

| | paquete 2 (§129–§132) | paquete 3 |
|---|---|---|
| Marco de V15a | MN (escudo neutro EN + C5n) | **M15**: el marco con el que se entrenó |
| Comparadores | X_A ajustados dentro de MN | **X_0 re-ajustados en M0** (sin escudo externo), mismo presupuesto y criterio que §130 |
| MN | marco principal | referencia secundaria: ya hay 12 corridas (§132) |
| Agenda del lazo | rejilla de 100 ms; un tick tarde salta al hueco siguiente (BBPSO_A a 200 ms) | se re-ancla: periodo = max(100 ms, duración del tick) |
| Odometría sellada después del inicio del tick | pose descartada; el armado se retrasa (r3: 15 s) | se acepta si llega ≤ 50 ms tarde |
| Motor que no responde | nadie lo detecta (r4 en BBPSO_A_MN_4) | aviso a 3 s y ALTO de ese robot a 8 s |
| Arranque | cada robot arma cuando está listo (r3: 6 s tarde en 3 corridas) | **barrera GO**: todos esperan en LISTO y el lanzador da GO a la vez |
| G4 | ciclos > 100 ms < 5 % | **G4′**: periodo p95 ≤ 130 ms y > 150 ms ≤ 5 % |
| Análisis | salida ≤ 0.10 m/±20°, sin estratos, falla con V15a | salida ≤ 0.25 m con rumbo libre, estratos, M1 a 90 s, guardia OptiTrack, fallo de hardware |

Los arreglos de infraestructura no tocan el planificador ni las capas: con las mismas entradas, el mando es el mismo que en el
paquete 2. Son iguales para todos los brazos.

## Brazos

- `V15a|M15`
- `ORCA_0|M0`, `AVOCADO_0|M0`, `BBPSO_0|M0`. Un X_0 sólo corre sin escudo si pasa la compuerta de seguridad **G-S**:
  - contactos en 149 M ≤ 0.005;
  - IC 97.5 % superior ≤ 0.01.

  Si un X_0 no la pasa, ese método corre como `X_A|MN` y se reporta que necesita el escudo.

## Antes del día (laptop)

1. Simulación: `.venv-rl/bin/python -m despliegue_marco3.sim.ajuste_m0 todo --procesos 18` (≈ 3–4 h; reanuda).
   - Hace el ajuste de 147 M, la etapa 2 y la evaluación en 149 M.
   - Salidas en `despliegue_marco3/resultados/`.
2. Generar la ruta a bordo: `.venv-rl/bin/python -m despliegue_marco3.abordo_m3 --generar`. Escribe `conf_abordo_m3.json` y `manifiesto_m3.json`.
3. Compuerta **G-P3**: `.venv-rl/bin/python -m despliegue_marco3.paridad_m3`. Tiene que decir `COMPUERTA G-P3 … OK`.
4. Pruebas sin robots:
   - `.venv-rl/bin/python -m despliegue_marco3.pruebas.prueba_infra_m3` (I1, I2, I3 y la barrera);
   - `.venv-rl/bin/python -m despliegue_marco3.pruebas.humo_tcp_m3 ORCA_0 M0 --go-tras 4 /tmp/GO_humo`.
5. Análisis de la simulación (primarias y G-S): ver §133.

## El día (orden)

1. **Batería.** No hay telemetría de voltaje: cargar todos los robots antes y cambiar la batería cada ~1 h de serie. r1 murió a la mitad de §132.
2. **OptiTrack.** En §132 la inclinación del cuerpo de r2 subió de 2° a 45° a lo largo de la sesión, y la de r3 y r4 de ~2° a 10–16°.
   - El cuerpo de r1 apareció volteado (162–165°) en dos corridas.
   - Por eso el contacto OptiTrack r1–r2 de ORCA_A_MN_1 no es creíble: las pistas LIDAR de r2 nunca bajaron de 0.52 m.
   - Antes de la serie:
     - revisar los marcadores (¿se despegan?);
     - recrear los rigid bodies con el robot plano;
     - mover cada robot por separado y confirmar su ID;
     - comprobar inclinación < 10° en `estado`.
   - El análisis marca «OT no confiable» si la inclinación mediana es > 20° o si |OT − ICP| mediana es > 0.15 m.
3. **r4.** Avanza al 65–75 % de lo mandado y casi no gira mientras avanza (hardware). Decidir si entra.
   - Si entra, el análisis lo estratifica.
   - El vigía lo para si queda mandado sin moverse 8 s.
4. Sincronizar cada robot: `bash despliegue_marco3/sincronizar_m3.sh rN`. Precompilar: `despliegue_marco/abordo_marco.sh precalentar V15a ORCA AVOCADO BBPSO` en cada robot.
5. **G4′ por brazo** (20 s sin armar):
   - `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --precalentar --brazo "BBPSO_0|M0"`;
   - después `… -m despliegue_marco3.analisis.analizar_fisico_m3 --g4p mrcpre_BBPSO_0_M0_HHMMSS`.
6. **Corridas.**
   - Comando: `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.corrida_m3 --brazo "V15a|M15" --sentido ida [--posicionar]`.
   - Siempre con `--hasta-llegar`.
   - El lanzador espera `LISTO_GO` de todos y da GO. Si en 120 s falta uno, avisa y no da GO: detener con Ctrl-C y repetir.
7. Plan propuesto (§133 B3):
   - 4 brazos en bloques intercalados, alternando ida y regreso;
   - ≥ 4 corridas por brazo (2 ida, 2 regreso);
   - salida ≤ 0.25 m con rumbo libre;
   - estrato r2–r4 si r1 no tiene batería.
8. Análisis: `SWAN_SESION=… .venv-rl/bin/python -m despliegue_marco3.analisis.analizar_fisico_m3`. Salida en `resultados/fisico_m3/<sesión>/metricas.json`.

## Archivos

| archivo | qué es |
|---|---|
| `abordo_m3.py`, `abordo_m3.sh` | controlador a bordo (envuelve `post148/abordo_b12` → `controlador_marco`) |
| `lanzar_m3.py`, `corrida_m3.py` | lanzador con barrera GO y ayudante del operador (importan los del paquete 2) |
| `sincronizar_m3.sh` | copia el paquete 2 + X_A + paquete 3 al robot |
| `sim/ajuste_m0.py` | ajuste en M0, etapa 2 y evaluación en 149 M (importa la BO de `post148/b12.py`) |
| `paridad_m3.py` | compuerta G-P3 |
| `analisis/analizar_fisico_m3.py` | análisis físico adaptado y G4′ |
| `diagnostico/cadena_mando.py` | cuánto cambia el escudo el mando, tick a tick |
| `pruebas/` | pruebas de infraestructura y humo TCP |

Nada de `despliegue_marco/`, `post148/`, `comparadores/`, `v15/` ni `despliegue_v15/` se modificó.
