# Comparadores ajustados a bordo (ORCA_A / AVOCADO_A / BBPSO_A)

Ruta a bordo de los comparadores ajustados de §130. No toca ningún archivo congelado: registra los tres brazos en el núcleo del paquete 2
desde `post148/` y los construye igual que la simulación de 149 M. Todo lo demás es `despliegue_marco/DIA_MARCO.md`. Sólo cambian los
comandos de los pasos 1 y 4.

## Antes de ir a la arena (laptop)

```bash
.venv-rl/bin/python -m despliegue_marco.post148.paridad_b12 --n 2 --k 2
```
Debe terminar en `COMPUERTA b12 a bordo: OK`. Comprueba tres cosas:
- kw y radio iguales a los de 149 M;
- núcleo a bordo ↔ simulación con |Δu| = 0;
- reproduce exactamente 24 episodios guardados de 149 M.

```bash
.venv-rl/bin/python -m despliegue_marco.post148.humo_tcp_b12 BBPSO_A MN
```
Debe imprimir `HUMO OK`. Es el controlador completo contra un mundo falso en 127.0.0.1.

## 1. Sincronizar (sustituye al paso 1 de DIA_MARCO)

```bash
for r in r1 r2 r3 r4; do bash despliegue_marco/post148/sincronizar_b12.sh $r; done
```
Hace lo de `sincronizar_marco.sh` y además copia `post148/{abordo_b12.py, abordo_b12.sh, conf_abordo_b12.json, manifiesto_b12.json}`.

## 3. Precompilar

Igual que en DIA_MARCO, con los literales: los X_A usan las mismas funciones compiladas.
```bash
... abordo_marco.sh precalentar V15a BBPSO ORCA
```

## 4. Una corrida (sustituye al paso 4 de DIA_MARCO)

Los dos brazos de la serie van por la MISMA ruta (`corrida_b12`), para que sólo cambie el planificador:
```bash
.venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --brazo "BBPSO_A|MN" --sentido ida --posicionar
```
```bash
.venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --brazo "V15a|MN" --sentido ida --posicionar
```

Cada robot registra además el evento `b12`, con el brazo, su configuración y los sha256 de `abordo_b12.py` y `conf_abordo_b12.json`. Si
en el `.out` aparece «NO ARRANCA (b12)», la copia del robot no coincide con el manifiesto: hay que volver a `sincronizar_b12.sh`.

## La serie prerregistrada (findings §131)

### Precondiciones: si una falla, la serie no se corre

1. **r4.** Con el relevo en marcha, en el robot 4. Para los otros tres es informativo: se cambia robot4, el puerto y `r4_pre`.
   ```bash
   despliegue_abordo/rssh.sh r4 'docker exec v14a bash -c "cd /ts && /opt/v14/bin/python -m despliegue_marco.post148.prueba_r4 --robot robot4 --puerto 47814 --vmax 0.20 --sin-ot --archivo-alto /reg/ALTO_r4 --registro-base /reg/r4_pre_$(date +%H%M%S)"'
   ```
   Manda (0.09, +1.05) durante 3 s y luego (0.09, −1.05) durante 3 s. Debe terminar en `PRECONDICIÓN r4: PASA`: la odometría da
   |ω| medio ≥ 0.7 rad/s en los últimos 2 s de cada mando. Si el relevo no acepta dos sesiones seguidas, se corre con `--un-sentido +`
   y luego con `--un-sentido -`. Puertos: r1 47811, r2 47812, r3 47813, r4 47814 (`lanzar_abordo_v15.PUERTO`). Se baja el registro a la sesión.
2. **G4.** Se hace la pasada de precalentamiento de BBPSO_A y luego se comprueba:
   ```bash
   .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --precalentar --brazo "BBPSO_A|MN"
   ```
   ```bash
   .venv-rl/bin/python -m despliegue_marco.post148.corrida_b12 --bajar mrcpre_BBPSO_A_MN_HHMMSS
   ```
   ```bash
   SWAN_SESION=$SWAN_SESION .venv-rl/bin/python -m despliegue_marco.post148.analizar_fisico_b12 --g4 mrcpre_BBPSO_A_MN_HHMMSS
   ```
   Debe imprimir `G4 OK`: ciclos > 100 ms < 5 % en cada robot.

### Igualdad entre brazos (enmienda 2)

- **Batería:** antes de cada corrida se anota la tensión de cada robot. El mínimo se fija antes de la sesión. Si un robot cae por
  debajo, se cambia su batería antes de la corrida siguiente, sea cual sea el brazo.
- **ALTO del operador:** sólo si dos robots, o un robot y una estructura, van a tocarse de forma inminente (< 5 cm a ojo), o si un
  robot sale de la arena. El motivo se anota.
- **Arena:** antes de la serie, foto de la arena y comprobar que las tablas diagonales están donde las pone el mapa (residuo ICP del
  primer barrido). Si cambió, B5 no aplica y se declara.

### Orden ABBA (sorteado con la semilla 20261209)

| corrida | brazo | sentido |
|---|---|---|
| 1 | V15a\|MN | ida |
| 2 | BBPSO_A\|MN | ida |
| 3 | BBPSO_A\|MN | regreso |
| 4 | V15a\|MN | regreso |

Si sólo caben 2 corridas, son la 1 y la 2. ORCA_A|MN sólo después de las 4 (ida y regreso), y es descriptivo.

- Una corrida inválida se repite **una vez como máximo**, inmediatamente (antes de la siguiente del orden), con el mismo brazo y
  sentido.
- Un ALTO del operador por seguridad cuenta como corrida válida y fallida.
- No se repite ninguna corrida para sustituir un fracaso.

### Análisis (al terminar la sesión)

```bash
SWAN_SESION=$SWAN_SESION .venv-rl/bin/python -m despliegue_marco.post148.analizar_fisico_b12
```
Imprime para cada corrida:
- su validez;
- M1 (robots a ≤ 0.25 m de la meta) y M2 (giro en el sitio);
- la huella mínima y si hubo contacto;
- la calificación frente a las bandas B5: consistente o discrepante.

Escribe `despliegue_marco/resultados/fisico_b12/<sesión>/metricas.json`. El sha256 del script tiene que coincidir con el anotado en
findings §131.
