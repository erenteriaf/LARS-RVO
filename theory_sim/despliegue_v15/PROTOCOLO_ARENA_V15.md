# V15 en la arena — protocolo y comandos (martes 2026-11-24)

Prerregistro: findings §AAAAAA-109. Criterio físico: P̂_ok ≥ 0.65 con límite inferior > 0.5 (unidad = corrida) y 0 contactos de huella
(OptiTrack); tiempo, titubeo y rodeos descriptivos. La comparación con los métodos sin RL va en la misma sesión (comandos de `--metodo`,
que mantiene la otra sesión en `despliegue_abordo/lanzar_abordo.py`).

## 0. Antes de ir a la arena (laptop, theory_sim)
1. Entrenamiento terminado y seleccionado: `cat rl/results/v15/estado.json | grep -A6 seleccion`
   (el vigilante `despliegue_v15/tras_entrenar.sh` ya escribió `despliegue_v15/manifiesto_v15.json` y corrió la paridad con las políticas
   reales: `tail rl/results/v15/tras_entrenar.log` debe decir `PARIDAD OK (peor 0)` para α y M).
2. Si el vigilante no corrió: `.venv-rl/bin/python despliegue_v15/manifiesto_v15.py` y
   `.venv-rl/bin/python despliegue_v15/prueba_paridad_v15.py --n 3 --seleccionadas alfa,mov`.

## 1. Red, OptiTrack y robots (igual que V14: `v13/CHECKPOINT.md`, sección 2026-11-19/20)
- Ruta + iptables (`python -m despliegue_v14.chequeo_previo --reponer-red`), `sudo nvpmodel -m 0` en cada Jetson, `ot_difusor.py`.
- **Revisar r4** (giraba a la mitad: batería/rueda) antes de empezar; recapturar el cuerpo de Motive de r2 si se voltea.
- En cada robot: `despliegue_abordo/rssh.sh rN '~/v14a/theory_sim/despliegue_abordo/abordo.sh contenedor && …/abordo.sh relevo robotN 4781N'`
  (r1 además `--odom-topic /odom --cmd-topic /cmd_vel`; r4 además `abordo.sh tf robot4`).
- **Código de V15 a cada robot** (añade, no borra): `bash despliegue_v15/sincronizar_v15.sh rN` (N = 1..4).

## 2. Corridas (intercambio diagonal ×4; un bloque = una corrida de cada brazo en orden aleatorio, ida y regreso alternados)
Asignaciones de σ (cuadrado latino; `despliegue_v15/planes/sigma_<X>_{ida,regreso}.json`):
| X | r1 | r2 | r3 | r4 | |
|---|---|---|---|---|---|
| A | 1 | 1 | 0 | 0 | iguales en filas |
| B | 0 | 0 | 1 | 1 | |
| C | 1 | 0 | 0 | 1 | iguales en la diagonal |
| D | 0 | 1 | 1 | 0 | |
| I | ½ | ½ | ½ | ½ | desempate (σ iguales) |

Brazos: **V15-aprendida** y **V15-mano** (modelo elegido para la arena: M si pasó la selección, si no α), **B1h** (nominal con regla a
mano, `--modo nominal --variante mano`), y los métodos sin RL. Orden sugerido: bloques A, B, C, D (σ distintas) y luego I; si sobra tiempo,
repetir A–D. Unos 3 min por corrida.

Comando (laptop, theory_sim; X = A..D/I, P = ida|regreso, MODO = alfa|mov):
```
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag v15_<brazo>_<X>_<P> --modo MODO --variante aprendida --plan despliegue_v15/planes/sigma_<X>_<P>.json
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag v15_<brazo>_<X>_<P> --modo MODO --variante mano      --plan despliegue_v15/planes/sigma_<X>_<P>.json
.venv-rl/bin/python despliegue_v15/lanzar_abordo_v15.py --tag b1h_<X>_<P>        --modo nominal --variante mano   --plan despliegue_v15/planes/sigma_<X>_<P>.json
```
Por omisión: sin bloqueos, rescate por OptiTrack sólo si se pierde > 1 s, mapa `mapa_arena_20261119b.npz` (rehacerlo si se movieron
cajas: `despliegue_abordo/mapa_20261119b.py`). ALTO: Ctrl-C en el lanzador o `abordo.sh alto`. Parar todo: `abordo_v15.sh parar`.

## 3. Medición (`despliegue_v15/analizar_arena_v15.py`, mismas definiciones que la simulación)
Tras copiar los registros a bordo a la carpeta de la sesión (como en V14), desde theory_sim:
```
.venv-rl/bin/python despliegue_v15/analizar_arena_v15.py TAG1 TAG2 ... [--ses DIR] [--csv OT.csv] --salida rl/results/v15/arena_<brazo>.json
```
Un llamado por brazo (todas sus corridas). Informa por corrida P_ok (conflictos |Δσ| >= 0.5, `v15.conflictos` sobre OptiTrack a 10 Hz),
contactos de huella (`v15.huella`, OptiTrack a 50 Hz; supuesto: centro del cuerpo de Motive = eje), tiempo ARMADO→LLEGO, titubeo de
decisión (`u_pre_c2`) y enviado (`u`), recorrido/recta y giro excedente (rumbo de OptiTrack promediado a 10 Hz, saltos de cuerpo volteado
descartados). Agregado: P̂_ok por corrida, límite inferior unilateral 95 % (t) y si pasa el criterio físico (≥ 0.65, límite > 0.5, 0 contactos).
Por omisión `--ses`/`--csv`/calibración CAL son los de `analisis_arena/corrida_20261119.py` (los que usa el lanzador): si la sesión del
martes usa otro CSV o se recalibra un cuerpo de Motive, actualizar ese módulo o pasar `--ses`/`--csv`.
Probado con 4 corridas de V14 del 19-nov (σ 1/.67/.33/0): P̂_ok 0.58 (límite 0.21), 0 contactos, giro excedente 85–735°.
