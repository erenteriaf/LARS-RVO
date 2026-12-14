# SWAN LIDAR Controller 1.0.2

Paquete portable para Jetson Nano arm64 (Ubuntu18.04/L4T32.x), RPLIDAR A1 fw1.29 y ROS2 Humble en Docker.
Fable desarrolló la secuencia robusta y el driver; Astra completó supervisión, verificaciones y este paquete.
Los archivos `driver/lidar_lib.py` y `driver/lidar_nodo.py` son **idénticos por SHA256** a los probados en robot3.
No contiene contraseñas, claves SSH ni el reinicio del controlador USB completo que hizo perder WiFi.

**Estado:** listo para transferir e instalar. Driver probado físicamente en robot3; envoltura portable probada
con17 tests y humo en imagen arm64 real sin hardware. Falta aceptación física del paquete en robots2 y4.
No garantiza arreglar averías eléctricas: hubo un encendido que la recuperación por software no resolvió.

## Qué instala

- Código propiedad de root en `/opt/swan-lidar`; configuración en `/etc/swan-lidar/config.json`.
- Servicio `swan-lidar.service` y contenedor `swan-lidar`, con acceso **únicamente al USB del LIDAR**.
- Regla `/dev/swan_lidar` por número de serie, excluida de ModemManager/gpsd.
- Identificación independiente del orden ttyUSB0/1: verifica también la serie de la Hackerboard.
- Modo `lidar`: publica `/<robot>/scan`; modo `slam`: además TF y mapa aislados por robot.
- Arranque: motor parado, consultas/SCAN, comprobación de datos; después mantiene barrido.
- Recuperación si termina un nodo, con máximo3 inicios por hora. Al agotarlos queda fallido para diagnóstico.
- Resultados en `/var/lib/swan-lidar`; los logs de Docker rotan a5MB×3.
- Verificación de120s y benchmark de reinicios de software; registro por boot_id para encendidos.

No modifica firmware, ganancias de ruedas, micro-ROS, WiFi ni sudoers. No transmite `cmd_vel`.
No utiliza EXPRESS_SCAN ni GET_LIDAR_CONF. No corta VBUS ni reinicia hub/controlador USB.

## Archivos transferibles

En `dist/`:
- `swan-lidar-1.0.2.tar.gz` y `.sha256`: código, instalador, pruebas y documentación.
- `swan-lidar-runtime-arm64.tar.gz` y `.sha256`: imagen ROS/SLAM existente exportada para instalación sin Internet.
  Se necesita sólo si el robot no tiene `swan/slam:2.6.10` compatible. Imagen expandida ~2.2GB; reservar al menos4GB libres.
- `.image.json`: procedencia de la imagen. Al instalar, se fija su ID local y se comprueba al arrancar.

El paquete de código es pequeño; transferir la imagen grande sólo una vez por robot. Ningún paquete instala
bibliotecas en Python global: el host usa sólo biblioteca estándar, ROS vive en el contenedor.

## Transferencia

Desde esta carpeta en la laptop:

```bash
bash tools/upload.sh swarm02
# Si falta la imagen en el robot:
scp dist/swan-lidar-runtime-arm64.tar.gz* swarm02:./
```

`upload.sh` exige host SSH ya conocido; no desactiva comprobación de identidad.
En el robot (por SSH):

```bash
sha256sum -c swan-lidar-1.0.2.tar.gz.sha256
tar xzf swan-lidar-1.0.2.tar.gz
# Sólo si transferiste la imagen:
# El .sha256 de la imagen se distribuye con nombre base, verificable desde esta carpeta.
sha256sum -c swan-lidar-runtime-arm64.tar.gz.sha256
gzip -dc swan-lidar-runtime-arm64.tar.gz | sudo docker load
cd swan-lidar-1.0.2
python3 controller.py devices
```

Si ya estaba instalada una imagen con la misma etiqueta, verificar su identidad antes de sustituirla;
`docker load` cambia la etiqueta pero no borra contenedores anteriores. El instalador no descarga imágenes.

## Robot2: migrar LIDAR + SLAM

Comprobar primero (sin cambiar archivos/servicios; sólo contenedor efímero sin red para comprobar dependencias):

```bash
sudo python3 install.py --robot robot2 --user swarm02 --mode slam \
  --laser-yaw 3.141592653589793 --replace-legacy --disable-gpsd --check
```

Si las comprobaciones pasan, instalar:

```bash
sudo python3 install.py --robot robot2 --user swarm02 --mode slam \
  --laser-yaw 3.141592653589793 --replace-legacy --disable-gpsd
```

El yawπ es el montaje documentado de robot2: confirmarlo antes de usar navegación. Si `slam.env` ya tiene
`LASER_YAW`, se puede omitir `--laser-yaw` y se conserva. También conserva `ODOM_TOPIC` y el archivo de parámetros
SLAM existente. No adivina el yaw si falta en modoSLAM. `--laser-z` permite corregir la altura (por defecto0.1125m).
`--domain-id` por defecto0 debe coincidir con la configuración del firmware.

`--replace-legacy` detiene/deshabilita sólo `lidar-arranque` y `lidar-continuo`, y detiene el contenedor `slam`
anterior sin borrarlo. Guarda sus estados para restaurarlos. No modifica el workspace antiguo.
`--disable-gpsd` permite detener/enmascarar gpsd; usarlo sólo en robots que no usan GPS. Sin la opción, si gpsd
está activo/habilitado se rechaza la instalación, explicando el conflicto.

## Robot4: empezar con LIDAR solo

La orientación y la odometría de robot4 no se asumen calibradas ni disponibles. Instalar inicialmente:

```bash
sudo python3 install.py --robot robot4 --user swarm04 --mode lidar --disable-gpsd --check
sudo python3 install.py --robot robot4 --user swarm04 --mode lidar --disable-gpsd
```

Necesita la imagen arm64 exportada y la Hackerboard identificable por `/dev/diff_robot_mcu`.
Si la regla MCU no existe, indicar `--mcu /dev/serial/by-id/<serie-de-la-Hackerboard>`; nunca adivinar ttyUSB0.
Si hay varios adaptadores candidatos, indicar `--lidar-serial <serie>`; el instalador rechaza ambigüedades.
No requiere firmware de ruedas publicando ROS para el modo `lidar`. Para SLAM sí necesita odometría y yaw medido.

Para robot1 usar `--robot robot1 --user swarm01 --odom-topic /odom` y su yaw existente; como ya funciona,
no migrarlo sin una razón. Robot3 también es compatible, pero su instalación probada se dejó intacta al preparar
este paquete. No hay instalaciones automáticas en todos los robots.

## Verificar y usar

Dejar ~60–120s para la comprobación inicial y el arranque (sin mover el robot):

```bash
systemctl status swan-lidar --no-pager
sudo swan-lidar verify --seconds 120 --output /var/lib/swan-lidar/aceptacion.json
sudo docker logs --tail 40 swan-lidar
```

`verify` es pasivo, mide mensajes reales y devuelve código0 sólo si pasa:
- Barrido≥4Hz, ≥4×duración mensajes, huecos<1s, datos recientes, 360rayos y distancias finitas.
- En modoSLAM, además odometría>10Hz y al menos un mapa.
- En modoLIDAR, la falta de odometría no cuenta como fallo.

La lectura de estado del servicio no demuestra barridos. El `.json` guarda métricas, boot_id e ID de imagen.
El driver probado tiene una diferencia angular pendiente de caracterizar frente al anterior (§README de
`lidar_arranque`); comprobar geometría antes de usar navegación, no asumir que el éxito de comunicación calibra el sensor.

```bash
sudo systemctl stop swan-lidar     # parada persistente; puede tardar hasta15s
sudo systemctl start swan-lidar
# Si alcanzó el límite de reintentos: revisar causa antes de rearmarlo.
sudo systemctl reset-failed swan-lidar
sudo systemctl start swan-lidar
```

No arrancar simultáneamente el driver antiguo ni usar sólo `docker stop`: el supervisor lo volvería a iniciar.
No instalar otra copia encima de la existente: el instalador rechaza rutas reservadas ya ocupadas.

## Benchmark y troubleshooting

Prueba de cinco reinicios **de software** (provoca pausas deliberadas del LIDAR, no de las ruedas):

```bash
sudo python3 /opt/swan-lidar/benchmark.py run --trials 5 --seconds 30 \
  --output /var/lib/swan-lidar/benchmark.json
python3 /opt/swan-lidar/benchmark.py summary
```

Cada intento comprueba un contenedor nuevo y datos reales. Conserva todos los fallos y restaura al final
el estado encendido/apagado que tenía el servicio. No equivale a cinco encendidos físicos.

Validación de encendido:20 veces apagar desde interruptor, esperar≥30s, encender y esperar≥120s.
No desconectar el LIDAR. `preflight_boots.jsonl` registra cada verificación (boot_id, éxito, rondas, tiempos).
Boot_id sólo identifica reinicio del sistema: anotar externamente cuáles fueron apagados físicos.
Criterio:20/20 encendidos correctos y comprobación de continuidad después del último.

| Síntoma | Comprobación / acción |
|---|---|
| No encuentra LIDAR/MCU | `swan-lidar devices`; revisar serie y alimentación, no cambiar a ttyUSB0 a ciegas |
| Puerto ocupado | detener driver anterior; el instalador rechaza contenedores conflictivos |
| gpsd activo | decidir si se usa GPS; en estos robots sin GPS, instalar con `--disable-gpsd` |
| Se para y vuelve a girar al inicio | es la comprobación previa; después debe quedar continuo |
| Reinicios repetidos | `docker logs swan-lidar`, `journalctl -u swan-lidar`; servicio limita reintentos |
| Barrido local correcto, cortes en laptop | medir local y remoto por separado; WiFi puede perder datos |
| Sigue sin respuestas tras los intentos | conservar logs y parar servicio; no automatizar reinicio USB global |

El estado mudo persistente no siempre se recuperó con software. Alimentación, ruido y firmware son hipótesis;
este paquete no sustituye una reparación eléctrica si se confirma necesaria.

## Desinstalación / reversión

```bash
sudo python3 /opt/swan-lidar/uninstall.py
```

Detiene sólo el nuevo controlador, borra sus archivos de sistema y restaura los servicios y contenedor antiguos
según `backup-*/installation.json`. Conserva imagen Docker y resultados para auditoría. Si una operación de
instalación falla, intenta esta misma reversión automáticamente. No sobrescribe firmware ni scripts antiguos.

## Construir de nuevo

```bash
# Usar el entorno del proyecto; no instalar paquetes globales.
../../theory_sim/.venv-rl/bin/python -m unittest discover -s tests -v
python3 tools/build.py
bash tools/export_image.sh swan/slam:2.6.10 dist/swan-lidar-runtime-arm64.tar.gz
```

Los hashes prueban integridad, no son una firma criptográfica. `PROVENANCE.json` documenta origen y límites.

### Migración del rosdev antiguo de robot1

Si rosdev usa --privileged y monta /dev completo, el detector rechaza la instalación por omisión.
Tras auditarlo, --allow-shared-container rosdev permite conservarlo únicamente si ningún descriptor
dentro de ese contenedor tiene abierto el LIDAR. Se vuelve a comprobar al iniciar el nuevo servicio.
No iniciar después un driver LIDAR dentro del rosdev antiguo.
