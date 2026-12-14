# Código de terceros

Todo el repositorio está bajo la licencia MIT (`LICENSE`), salvo los archivos de esta lista. Los archivos no llevan
cabecera de licencia porque varios están fijados por sha256 en los manifiestos de despliegue; esta lista hace sus veces.

| archivo | origen | licencia |
|---|---|---|
| `theory_sim/v12/orca_dd.py`: programa lineal (`linearProgram1/2/3`) y corrección mínima `u_vector` | traducción a Python de RVO2 Library, © 2008 University of North Carolina at Chapel Hill; J. van den Berg, S. J. Guy, J. Snape, M. C. Lin, D. Manocha (github.com/snape/RVO2) | Apache-2.0, `LICENSES/Apache-2.0.txt` |
| `theory_sim/v12b_v3/geom.py`: `u_vector_side` | copia modificada de `u_vector` anterior: conserva el lado de la pata del VO entre pasos | Apache-2.0 |
| `theory_sim/comparadores/metodos/avocado_dd.py`: clase `ObsCodigo` | reescritura de `computeAlphas` de AVOCADO, © 2024 University of Zaragoza (github.com/dmartinezbaselga/AVOCADO, `src/Agent.cpp`) | AGPL-3.0-or-later, `LICENSES/AGPL-3.0.txt` |
| `Hackerboard Firmware/flasheo_jetson/vendor/esptool.py` | esptool 3.3.3, Espressif Systems | GPL-2.0, `vendor/LICENSE.esptool` |
| `Hackerboard Firmware/flasheo_jetson/vendor/serial/` | pySerial 3.5, © 2001-2020 Chris Liechti | BSD-3-Clause, `LICENSES/BSD-3-Clause-pyserial.txt` |

El resto de `avocado_dd.py` y de `v12/` es propio. Los métodos de los artículos citados en `theory_sim/comparadores/README.md`
se implementaron a partir de su texto; sólo las piezas de la tabla siguen código publicado.
