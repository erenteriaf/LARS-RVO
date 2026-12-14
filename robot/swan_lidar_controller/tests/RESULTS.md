# Validación 17 noviembre2026

- 17 pruebas unitarias: PASS (selección por serie incluso con tty invertidos, dispositivos ambiguos,
  identidad MCU, namespace/geometría, acceso Docker sólo a LIDAR, udev específico, lectura de configuración
  sin evaluar shell, integridad, rollback y estados previos, reintento/cancelación/error de salud).
- Driver idéntico por SHA256 al desplegado/probado en robot3: PASS.
- Imagen swan/slam:2.6.10, arm64, ejecución QEMU sin red ni dispositivos: Python3.6 y rclpy importan el driver.
- Arranque del paquete sin /dev/rplidar: falla controladamente con código1 y estado ok=false.
- El instalador portable NO se ha ejecutado en robots2/4. La envoltura nueva requiere su propia aceptación física.
- Antecedente en robot3: 776 barridos/120s, 6.58Hz, mayor hueco0.167s; recuperación del proceso automática.
  Medida WiFi tuvo un hueco2.7s ausente localmente. No confundir este antecedente con prueba física del paquete.
- Causa física no demostrada;20 apagados/encendidos pendientes.
- Suite completa repetida con Python3.6 de la imagen arm64:17/17 PASS.
- Unidad systemd generada: validación de sintaxis PASS; scripts Bash: sintaxis PASS.
