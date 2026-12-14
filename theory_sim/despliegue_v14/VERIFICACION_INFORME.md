# Verificación independiente del despliegue V14 (2026-11-15)

**Veredicto: LISTO CON CONDICIONES.** El núcleo (paridad exacta en nominal, alfa y mov), las vigilancias y el relevo funcionan
fuera de línea. Antes de correr RL o pares hay que corregir 3 fallos pequeños (F1–F3) y añadir 2 comprobaciones a PF-1 (F4, F5).
Para PF-1 y para `nominal` con un robot (a)–(c) basta con lo que hay, siempre que se siga el protocolo manual de ids y rumbo.

Revisor: agente Opus en el papel de auditora (astra sin uso). Todo fue fuera de línea, en esta máquina. Sin robots, sin red, sin ROS ni
Docker. No modifiqué ningún archivo del proyecto salvo este informe. Mis guiones de prueba y sus salidas están en el scratchpad de la
sesión (`paridad_sin_escribir.py`, `repeticion_mov.py`, `humo_fallas.py`, `deskew.py`). No sobrescribí `resultados/paridad.json` ni
`resultados/repeticion_*.json`: llamé a las funciones de los módulos sin pasar por su `main`.

## Tabla de los 10 puntos

| # | Punto | Estado | Evidencia breve |
|---|---|---|---|
| 1 | Políticas correctas | **OK** (con F3) | Los dos `politica_seleccionada.npz` coinciden tensor a tensor con `politica_seed2.npz` (no con seed0 ni con seed1) y con el `actor` de `{alfa,mov}/B/seed2/chk.pt` (42 tensores, diferencia 0; it 328 y 353). Se eligió la semilla 2 en los dos casos (`estado.json`). alfa: modelo `alfa`, etapa B, d = 1. mov: modelo `mov`, etapa B, d = 2. sha256: alfa `e6f56ed1…`, mov `50f9ae79…`. `ControladorV14('mov', …, alfa.npz)` y `('alfa', …, mov.npz)` dan ValueError. El chk sólo normaliza retornos, no la observación, así que la inferencia NumPy sin normalizador es correcta. Falta: no hay política mov por defecto ni sha fijado (F3). |
| 2 | Paridad | **OK** | Corrí de nuevo las 4 semillas × 5 configuraciones (nominal, alfa, alfa σ distintas, mov, mov σ distintas): 4052 ticks, diferencia de mando 0.0 y de observación 0.0, 37 s. La paridad NO cubre: la pose por rayo (`HistorialOdom`), T_BL = π, la extrapolación de OptiTrack, la llegada propia, las vigilancias, el lazo TCP ni la conversión de relojes. Las revisé leyendo el código y con humo e inyección de fallas (ver §2). Hay dos supuestos sin verificar: el orden temporal de los rayos (F5) y la validación de entradas no finitas (F1). |
| 3 | Cadena por tick | **OK** | `nucleo_v14.py:272-353` sigue el orden percepción → N13 (preparar/resolver) → obs 113 → política → comprometer → ũ recortado → pendiente → Q → E13 → (0, ±Q_W1), igual que `entorno.step` y `_percibir_todo`. σ entra sólo por `obs[112]` y por `N13.sigma`, que da α(σ) = 0.5 + 0.5·(0.5 − σ) (comprobado: 0.65 / 0.5 / 0.35 para σ = 0.2 / 0.5 / 0.8). `ES.escudo` no recibe σ. El perfil se fija antes de importar v13b, y el núcleo rechaza `V13B_*` explícitas y `V13B_PERFIL=orig` (probado). La huella de v13b coincide con `protocol.json` (`distintos = []`). |
| 4 | Seguridad | **OK con fallos** (F1, F6, F7) | Inyección de fallas por TCP local en modo mov: un corte de 1.5 s de OptiTrack, de LIDAR o de odometría deja de publicar no-cero a los 0.31 / 0.33 / 0.31 s. El ALTO por archivo funciona (humo `--alto`). El relevo es copia literal de v12d (diff: sólo paquete, nombre del nodo y VERSION/VMAX). Sólo se manda en ARMADO, y el relevo sólo publica no-cero en ARMADO, con mando de ≤ 0.25 s y obs ≤ 0.6 s. Recorte final y v ≥ 0. Llegada enclavada. Hay un camino a mando no nulo con datos inválidos: un rumbo NaN se convierte en (0, −1.2) sin parar (F1). No se detecta un salto de odometría (F6). `pkill -INT` no llega a los controladores lanzados por `lanzar_par_ot.sh` (F7, mitigado por el archivo ALTO). |
| 5 | Marcos y unidades | **OK / NO VERIFICABLE** (F5) | El rumbo de OptiTrack es Z-up, con la misma fórmula en `enlace.py:303`, `diag_v13/load.py:18` y `natnet_cliente.rumbo_plano`. Los desfases +121.75 / −118.41° (`d012.pkl`) vienen de la dirección de avance, como en el controlador. **Ids confirmados con los datos**: la rapidez OT del cuerpo 15 correlaciona 0.982 con la odometría de robot1 (0.363 con la de robot2), y el cuerpo 14 correlaciona 0.973 con robot2. El docstring de `Observer_GUI/optitrack/natnet_cliente.py:5` está mal. T_BL sale de la TF estática (tolerancia de 5°). Metros, radianes y grados en la CLI se convierten bien. Sin verificar: el signo de ω del firmware y el orden temporal de los rayos del LaserScan (F5). |
| 6 | Tópicos y arranque | **OK** | El relevo usa por defecto `/robotN/{scan,odom,tf,tf_static,cmd_vel}`. robot1 lleva `--odom-topic /odom --cmd-topic /cmd_vel`, igual que en v12d (README v12d:77,83). Los `.sh` concuerdan con el README. El relevo v14 con `vmax` 0.31 se rechaza. Un cliente v14 contra un relevo v12d da FALLO en el saludo («versión del relevo 'v12d-despliegue-3b' ≠ …»). El rechazo es sólo del lado del controlador: el relevo v14 ARMA a cualquier cliente que no declare versión (probado). Es aceptable porque el controlador de v12d también comprueba la versión (`controlador_v12d.py:375`). |
| 7 | Argumentos | **OK con fallos menores** (F8) | `--help` funciona sin importar numba. Se rechazan: `--v_max` 0.31, 0 y nan; `--sigma` 1.2 y nan; `--wmax` ≠ 1.2; mov sin `--politica`; nominal con `--politica`; meta no finita o mal formada; `--desfase-reloj` nan; robot3 sin `--cuerpo-ot`. Se aceptan y no deberían: `--desfase-rumbo nan` (F1), `--meta 1e9,0` (F8) y un robot desconocido con `--cuerpo-ot` pero sin `--puerto-ot` (falla después, con TypeError). `--modo mov --politica alfa.npz` pasa el parseo pero el núcleo lo rechaza al construirse (antes de conectar). |
| 8 | Repetición fuera de línea (mov) | **OK** | `repeticion.correr` con la política mov, σ 0.5/0.5 y 0.2/0.8, ventanas de 130 s y completa: 0 excepciones, 0 mandos fuera de [0, 0.20] × [−1.2, 1.2], cómputo por tick ≤ 7.7 ms (el único de 311 ms es la compilación de `precalentar`). \|μ\| máx 1.13; saturado en el 0–1.5 % de los ticks. A tener en cuenta: el ω propuesto por mov está saturado a 1.2 rad/s la mitad del tiempo (mediana \|w_prop\| 1.0–1.2) y el escudo interviene en el 14–43 % de los ticks (robot2 completa: 0.41–0.43). |
| 9 | Protocolo de arena | **FALLO (documentación)** (F2, F3, F4, F9) | Sí tiene PF-1 antes de RL, la comprobación de ids, 0.20 primero, el empujón de 10 cm y criterios de aborto. Le falta: el paso de V14-M (el modelo «aprendido» que se despliega); pasar `--desfase-rumbo` y `--cuerpo-ot` por robot en `lanzar_par_ot.sh`; comprobar el signo de ω y el orden de los rayos a 1.2 rad/s en PF-1; asignar quién pulsa cada ALTO y quién tiene el corte físico; el plan si PF-1 falla a 0.20 (bajar a 0.13, que también está entrenada); y reiniciar los relevos al pasar de `--vmax 0.30` (PF-1) a 0.20. |
| 10 | Riesgos abiertos | ver §4 | |

## 1. Fallos con archivo:línea y corrección propuesta

### Bloqueantes para la parte RL y para los pares, (d)–(f). Son cambios pequeños.

**F1. Una pose de OptiTrack con rumbo no finito produce un mando NO NULO sin ninguna parada.**
- `enlace.py:302-304`: `ReceptorOT` valida sólo `pos` y no el cuaternión (ni finitud, ni norma, ni inclinación).
- `controlador_v14.py:98-101`: acepta `--desfase-rumbo nan` (probado: el parseo lo deja pasar).
- `nucleo_v14.py:284-291` y `368`: la única comprobación de finitud es sobre la SALIDA del escudo, y el NaN se pierde por el camino
  (`max(0.0, nan)` = 0.0, recortes, cuantización).
- Probado con el núcleo, pose `(0, 0, nan)` y meta a 2 m: manda **(0.0, −1.2)** en todos los ticks, con `motivos = []`. Es decir, giro
  en el sitio a la ω máxima, para siempre.
- Corrección:
  - (a) En `ReceptorOT._bucle`, considerar inválido el cuadro si el cuaternión no es finito, si |‖q‖ − 1| > 0.05 o si la inclinación es
    > 10°. Se puede reutilizar `marcos.planar` con una tolerancia de inclinación propia. Esto además detecta un Motive en Y-up.
  - (b) En `parse_args`, exigir que `--desfase-rumbo` sea finito y esté en [−180, 180].
  - (c) En `ControladorV14.paso`, antes del paso 4: si `bel`, `od` o `tw` no son finitos, tratarlo como `sin_pose`/`no_finito` (mando
    cero y motivo registrado). El paso 10 debería comprobar también la finitud de las entradas, no sólo la de `ve`/`we`.

**F2. `lanzar_par_ot.sh` no puede dar valores por robot.**
- `lanzar_par_ot.sh:24-28`: los argumentos extra (`"$@"`) van a LOS DOS controladores.
- Si el día de la prueba hay que recalibrar el desfase de rumbo (README §5: «si se recrearon los cuerpos… recalibrar»), o cambiar un
  id, no hay forma de pasarlo por robot: los pares usarán los valores fijos de `controlador_v14.py:39-41`.
- Si alguien pasa `-- --cuerpo-ot 15`, **los dos controladores seguirán el mismo cuerpo**: robot2 creería estar donde está robot1.
- Corrección:
  - Variables `CUERPO_R1`/`CUERPO_R2` y `RUMBO_R1`/`RUMBO_R2` (obligatorias o con los valores por defecto impresos), que se pasen como
    `--cuerpo-ot`/`--desfase-rumbo` a cada robot.
  - Rechazar `CUERPO_R1 == CUERPO_R2`.
  - Rechazar `--cuerpo-ot` y `--desfase-rumbo` dentro de `"$@"`.

**F3. V14-M no está integrado en el paquete ni en el protocolo.**
- `README.md:24-25` dice «`mov` … necesita `--politica` del modelo mov cuando exista». El modelo existe y es el «aprendido» que se va a
  desplegar.
- `controlador_v14.py:38` sólo define `POLITICA_ALFA`, y en `91-92` mov exige `--politica`.
- El protocolo (e) sólo tiene `alfa`; no hay un paso (f) para mov.
- Ninguna política se compara con un sha esperado: sólo se registra.
- Corrección:
  - Añadir `POLITICA_MOV = RAIZ/'rl/results/v14/mov/politica_seleccionada.npz'` como valor por defecto de mov.
  - Añadir `SHA_ESPERADO = {'alfa': 'e6f56ed1525daf9b3397a45d2cfcc5d9c7d31ac5bb1302e884c3383d612d017d',
    'mov': '50f9ae790c20f1058fd6cd9f132306290719a7623fa92e72d6cc97902b91f3a8'}` y negarse a arrancar si no coincide (salvo con una
    bandera explícita).
  - Añadir al README el paso (f) mov con el mismo esquema que (e): σ iguales y distintas, orden alternado nominal/alfa/mov. Hasta que
    esté, el comando que funciona es `./lanzar_par_ot.sh mov 0.20 X2,Y2 X1,Y1 0.5 0.5 -- --politica ../rl/results/v14/mov/politica_seleccionada.npz`
    (la ruta es relativa a `despliegue_v14/`).

### Condiciones (antes de (d)/(e)/(f); se resuelven con datos de PF-1 o con cambios pequeños)

**F4. El signo de ω no se verifica explícitamente.**
- `analizar_frenado.py:52` multiplica la ω de odometría por `copysign(1, ref)`. Si el robot gira al revés, el análisis da `t10 = None` y
  `sobrepaso ≈ −2`, pero no dice «SIGNO INVERTIDO». El giro tras el corte se reporta en valor absoluto (`:79`, `:110-111`).
- Corrección: reportar `signo_odom_ok = sign(mean ω_odom durante el mando) == sign(ref)` y `signo_ot_ok` con Δrumbo de OptiTrack
  (desenrollado). Exigir los dos en el criterio de PF-1.

**F5. El orden temporal de los rayos está supuesto, no verificado.**
- `nucleo_v14.py:152-154` (`t_s + i·ti`) supone que el índice del rayo crece con el tiempo y que el sello es el del primer rayo.
- En los drivers de RPLIDAR (rplidar_ros / sllidar_ros2) los rangos se reordenan por ángulo y se invierten (`M_PI − ángulo`), y el sello
  es el inicio de `grabScanDataHq`. El orden real puede ser el inverso.
- Si el orden está invertido, la desrotación DUPLICA la distorsión en vez de quitarla: ±ω·T ≈ ±0.17 rad en los extremos a 1.2 rad/s,
  unos 17 cm a 1 m. La simulación entrenó con un residuo de sólo N(0, 0.02·|ω|) (`v13b/mundo.py:312`).
- Lo probé con `par_ot_213317`: barridos girando contra un barrido parado de ≤ 6 s antes. El resultado no es concluyente porque v12d
  giraba a ≤ 0.4 rad/s. «Adelante» gana 66/146 y 96/190 barridos frente a 56/146 y 54/190 «invertida». Las diferencias son de mm.
- Corrección:
  - En PF-1 giro a 1.2 rad/s (con estructura a 1–2 m), repetir esta comparación con el registro de `prueba_frenado` (guarda los
    barridos crudos y la odometría). Elegir el orden con menor distancia al barrido parado.
  - Si gana «invertida», añadir en `poses_rayos` un parámetro de orden (`t_s + (n−1−i)·ti`).
  - Mi guion `deskew.py` sirve tal cual cambiando la fuente de datos.

**F6. Un salto o reinicio de la odometría no se detecta.**
- `controlador_v14.py:184-191` y `nucleo_v14.py:115-123` aceptan cualquier pose con sello creciente.
- Si el agente micro-ROS o el firmware se reinician (odometría vuelve a 0), la memoria de estructura y las pistas (en el marco de
  odometría) quedan desplazadas. El escudo podría no ver obstáculos reales o frenar ante fantasmas. La pose para la meta (OptiTrack) no
  se entera.
- Corrección: en `_odom`, si ‖Δp‖ > |v|·Δt + 0.05 m o |Δθ| > |ω|·Δt + 5° respecto de la muestra anterior → `enclavar('FALLO',
  'salto de odometría')`.

**F7. `alto.sh` no llega por SIGINT a los controladores de `lanzar_par_ot.sh`.**
- Los procesos lanzados en segundo plano por un shell no interactivo (`lanzar_par_ot.sh:26`) heredan SIGINT ignorado. Comprobado:
  `signal.getsignal(SIGINT) == SIG_IGN` en un subshell idéntico. Python no instala su KeyboardInterrupt, así que `pkill -INT`
  (`alto.sh:11`) no hace nada.
- Hoy no es grave: `alto.sh:8` crea el archivo ALTO antes, el controlador lo lee en cada tick (≤ 0.1 s) y además el relevo se enclava
  por su puerto de ALTO. Tampoco existe el «Enter en la terminal» (README:54) en ese modo.
- Corrección: en `controlador_v14.main`, instalar `signal.signal(signal.SIGINT, on_term)` explícitamente (como SIGTERM), o usar
  `pkill -TERM` en `alto.sh`. Documentar en el README que con `lanzar_par_ot.sh` los ALTO son el archivo y `alto.sh`.

**F8. No hay geocerca ni límites para la meta.**
- `controlador_v14.py:76-82` acepta cualquier meta finita. Una errata como `12,0` en vez de `1.2,0` hace que el robot vaya derecho a la
  pared y dependa sólo del escudo.
- Corrección: exigir |x|, |y| ≤ límite de la arena (p. ej. 2.0 m, configurable) para `--meta`. En el núcleo, ALTO si la pose de
  OptiTrack sale del rectángulo de la arena menos 0.3 m.

**F9. Al README le faltan pasos operativos.**
- Quién pulsa cada ALTO: una persona con `alto.sh` listo, una por robot con el corte físico o `robot_gui /api/stop`, y una que vigila
  la línea de estado.
- Reiniciar los relevos al cambiar `--vmax` entre PF-1 (0.30) y (c) (0.20). Si no se hace, el saludo da FALLO, lo cual es seguro pero
  confuso.
- Qué hacer si PF-1 falla a 0.20: v_max 0.13, que también está entrenada (`V_MAX_BAJA`) y la acepta el controlador.
- Recalibrar el desfase de rumbo con PF-1 recta CADA día y compararlo con +121.75 / −118.41°. Si difiere > 5°, pasar el valor nuevo
  (requiere F2).
- Comprobar en la salida de `ot_difusor.py` que z ≈ constante (~0.14 m), como señal de que Motive sigue en Z-up.

### Menores (no bloquean)

- `prueba_frenado.py:56,98`: el «frente» usa `--laser-yaw` fijo y no la TF. Si el robot 3 (casa) tuviera el LIDAR sin girar, el corte
  por LIDAR miraría hacia atrás. El recorrido está acotado por `--t-mando` (≤ 0.75 m desde ≥ 1.65 m libres), así que el riesgo es bajo.
  Corrección: leer la TF estática como `controlador_v14._laser` y abortar si difiere > 5°.
- `controlador_v14.py:145-146`: si v13b difiere del protocolo congelado, sólo AVISA. Debería negarse a armar.
- `controlador_v14.py:280-281`: durante NO_LISTO, `--solo-observar` y el segundo de armado, la GRU y el estado de N13 (t_b,
  encuentros) avanzan con `u_env = 0` y `u_N ≠ 0`, una combinación poco frecuente en entrenamiento. Es probablemente inocuo, pero se
  puede hacer `ctl.pol.reiniciar()` al pasar a ARMADO. La paridad no lo cubre porque empieza en t = 0.
- `controlador_v14.py:102`: para un robot sin puerto OT por defecto, si sólo se da `--cuerpo-ot` se cae con TypeError en `ReceptorOT`.
  Corrección: exigir `--puerto-ot`.
- `nucleo_relevo.py:365-388`: el relevo no comprueba la versión del cliente (cualquier script que hable el protocolo puede armar).
  Mitigado porque los controladores sí la comprueban. Si se toca el relevo, añadir `version` a `armar`.
- La geometría del barrido real tiene n = 360 y `da` = 2π/359, así que el último rayo repite ±π. Sim: 2π/360. El error angular llega a
  ~0.5° a media vuelta. Es despreciable, sólo lo anoto.
- `Observer_GUI/optitrack/natnet_cliente.py:5`: el docstring («swan01 id 14, swan02 id 15») contradice los datos. Los datos dicen
  robot1 = 15 y robot2 = 14, con correlación 0.98 frente a 0.36. Corregir el docstring cuando se pueda (está fuera del paquete).
- Ejecutar `prueba_paridad`/`repeticion` como dice el README SOBRESCRIBE `resultados/*.json`. Es inofensivo, pero conviene saberlo si
  esos archivos están citados en findings.

## 2. Lo que la paridad no cubre, revisado aparte

- **Pose por rayo** (`HistorialOdom.poses_en`): interpola x, y y θ desenrollado entre muestras con hueco ≤ 0.15 s y extrapola en arco
  fuera de ellas. Es correcta. El rumbo envuelto de la odometría ROS no rompe N13 (usa cos/sin de Δθ y `DIR = orig`) ni la percepción
  (`wrap` en `_giro`). El supuesto de orden temporal está en F5.
- **OptiTrack**: el sello es el monotónico de la laptop al recibir el cuadro (`ot_difusor.py:363`), el mismo reloj que el del
  controlador. No se descuenta la latencia de Motive (decenas de ms). La extrapolación con el twist de odometría está acotada por la
  vigilancia de 0.3 s. Los cuadros `valido = False` no actualizan, así que la pose caduca y el robot se para. No se valida el cuaternión
  (F1). En d012 hay un desfase de −0.06 s entre la rapidez OT y la odometría: es pequeño y no importa para el control.
- **Llegada**: d ≤ 0.15 m con la pose creída y |v_odom| < 0.02, enclavada. Arrancar ya en la meta impide armar. Tras LLEGO se manda
  un cero, el relevo publica ceros a los 0.25 s y `cerrar` manda `stop` con ACK.
- **Vigilancias**: probadas con TCP local (§1, punto 4). En la repetición real, la edad del LIDAR por sello es de p50 0.29–0.30 s, p95
  0.36–0.37 s y máx 0.56–0.80 s frente al umbral de 0.5 s: hubo 1–4 pausas en 130 s (14–46 en la corrida completa). Coincide con la
  latencia simulada (0.25–0.40 s), pero el margen es de sólo ~0.2 s. Un `--desfase-reloj` mal medido que envejezca los datos 0.2 s
  produciría «PARADO frecuente».
- **Relojes**: t_adq = rel − (ros − (sec − desfase)). Odometría y barrido se desplazan igual con un error del desfase, así que la
  alineación relativa por rayo se mantiene. Lo que se desplaza es la edad absoluta. La latencia < −0.05 s da FALLO.

## 3. Pruebas ejecutadas (todas fuera de línea; 1 proceso cada una, ≤ 1 min)

| prueba | resultado |
|---|---|
| `controlador_v14.py --help` y 20 casos de `parse_args` | ver punto 7 |
| políticas frente a seed0/1/2 y `chk.pt` | idénticas a la semilla 2 (diferencia 0) |
| paridad (4 semillas × 5 configuraciones, sin escribir `resultados/`) | 4052 ticks, diferencia 0.0 / 0.0 |
| repetición `par_ot_213317` en modo mov (8 corridas) | 0 excepciones, 0 mandos fuera de límites, máx 7.7 ms |
| humo TCP nominal / `--alto --modo alfa` / `--frenado recta` / `--frenado giro` | HUMO OK ×2; frenado: desfase recuperado 121.74° (verdadero 121.75°) |
| humo TCP mov con cortes de OT, LIDAR y odometría de 1.5 s | parada a 0.31 / 0.33 / 0.31 s; |w| máx 0.78; tick máx 10 ms |
| relevo v12d ↔ cliente v14; relevo v14 con vmax 0.31; relevo v14 con cliente sin versión | rechazo / rechazo / ARMA (ver punto 6) |
| `V13B_T_NH=0.7` y `V13B_PERFIL=orig` al importar `nucleo_v14` | RuntimeError (correcto) |
| núcleo con rumbo NaN y con meta 1e9 | (0, −1.2) sin parada (F1); avanza a 0.185 m/s sin límite (F8) |
| SIGINT en un proceso lanzado como en `lanzar_par_ot.sh` | SIG_IGN (F7) |
| correlación cuerpo ↔ odometría en `par_ot_213317` | 15 = robot1 (0.982), 14 = robot2 (0.973) |
| orden de los rayos (adelante / invertida / mitad) con datos reales | no concluyente a ≤ 0.4 rad/s (F5) |

## 4. Riesgos abiertos, por gravedad

1. **Cuerpo o rumbo equivocados en OptiTrack** (ids cambiados, cuerpo recreado, desfase viejo). No hay ninguna comprobación automática
   de que el rumbo de OptiTrack concuerde con el giro de la odometría o con la dirección de avance. Sólo existe la prueba manual del
   empujón de 10 cm. Con F2 sin corregir, no se puede pasar un desfase nuevo en pares. Propuesta: tras los primeros 0.3 m o 30° desde
   el armado, comparar el Δrumbo de OptiTrack con el Δθ de odometría y la dirección del desplazamiento de OptiTrack con el rumbo creído.
   Si difieren > 20°, FALLO.
2. **ω a 1.2 rad/s sin medir en el robot** (respuesta, sobrepaso, signo y orden de los rayos; F4, F5). V14-M propone |ω| = 1.2 la
   mitad del tiempo, y v12d nunca pasó de 0.4 rad/s. Si la desrotación está invertida, la percepción a esa ω queda fuera de lo
   entrenado: fantasmas móviles, frenazos del escudo o, peor, estructura mal colocada.
3. **Comportamiento de V14-M**: en validación tiene 10.4 inversiones/min frente a 1.6 del nominal y J_σ/B1 0.68. Es exactamente la
   «oscilación» que el usuario pidió reducir. En el robot real puede verse como un zigzag brusco. No es un fallo del despliegue, pero
   hay que decidirlo antes de la sesión.
4. **Reinicio de la odometría a mitad de una corrida** (F6): la memoria de estructura queda corrupta sin que se note.
5. **Entradas no finitas** (F1): giro en el sitio a 1.2 rad/s sin parada. La probabilidad es baja; la corrección es trivial.
6. **Margen de la vigilancia del LIDAR** (edad mediana 0.3 s frente a 0.5 s): pausas frecuentes si el desfase de reloj se mide mal.
   Medirlo cada día.
7. **Fantasmas estáticos** (~2.5 pistas por tick en robot1 en la repetición): rodeos y frenazos innecesarios. Es conocido y el escudo
   lo trata de forma conservadora.
8. **Operación del ALTO**: no hay responsables asignados. `pkill -INT` es ineficaz en modo par (F7), mitigado por el archivo ALTO.
9. **Perro guardián del firmware**: la documentación dice 500 ms (`diff_robot_custom_fw/FLASHING.md:229-232`). No verifiqué que la
   versión cargada en robot1 y robot2 lo tenga. Si el relevo muriera de golpe, es la última barrera junto con el corte físico.

## 5. No verificable sin hardware

- El signo de ω y la respuesta a 0.6 y 1.2 rad/s; la distancia de frenado frente a v·0.55 (PF-1).
- El orden temporal real de los rayos y la convención del sello del driver del RPLIDAR a ω alta (F5).
- El perro guardián de 500 ms del firmware cargado; que haya un único publicador de `/cmd_vel` (README paso 4).
- Que Motive siga en Z-up con los cuerpos 15/14 y que los desfases de rumbo sigan vigentes ese día.
- El desfase de reloj de cada robot ese día; el transporte DDS con `PEERS` en la red de la Orin; que el relevo Humble arranque en el
  contenedor (no ejecuté Docker).
- La detección del otro robot según la distancia en la arena (PF-2) y la tasa real de fantasmas con los robots en movimiento.
