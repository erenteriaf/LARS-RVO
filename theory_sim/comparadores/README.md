# comparadores

Tres métodos de evasión sin aprendizaje, implementados para el SWAN y comparados con V15 en simulación y en la arena: NH-ORCA,
DD-AVOCADO y BB-PSO + RVO con prioridades. `adaptador.AdaptadorComparador` les da la interfaz de N13, así que el mismo objeto
corre en la simulación (`ep.n13[i]`) y a bordo (`controlador_comparador.py`).

## Fidelidad

| | NH-ORCA | DD-AVOCADO | BB-PSO + RVO |
|---|---|---|---|
| fuente | Alonso-Mora et al. 2013; ORCA, van den Berg et al. 2011 | Martinez-Baselga et al., T-RO 2025; código público `dmartinezbaselga/AVOCADO` | Sanchez-Vaca, Sanchez-Ante y Abaunza 2026 |
| núcleo | LP de RVO2, α = ½ | LP de RVO2 con opinión por vecino, α = 1 − q | velocidades candidatas fuera de RVO/VO y optimización BB-PSO sobre el costo del artículo |
| prioridad σ | no usa | no usa | P_i = σ |
| no holonomía | del artículo | del artículo | el artículo no la trata: envoltura NH-ORCA (D8) |
| validación | — | igual a `src/Agent.cpp` de AVOCADO (§AAAAAA-117) | reproduce las tablas del artículo, 10/10 |

Las desviaciones de cada método respecto a su artículo están declaradas en el código (`metodos/bbpso.py`, D1–D8) y en
`PROTOCOLO_ADENDA_20261126.md`. Común a los tres: vecinos = pistas confirmadas del LIDAR, paredes por sector de 10°, pose por
mapa e ICP, llegada a d ≤ 0.15 m.

## Configuraciones

| nombre | origen | dónde se usó |
|---|---|---|
| `literal` | parámetros de cada artículo | arena 27 nov, métodos puros |
| `reajustado` | menor costo en la simulación SWAN (`ajuste.py`) | simulación, §AAAAAA-94 |
| X_A | ajuste conjunto en el marco neutro MN, banco 147 M | `despliegue_marco/post148/conf_abordo_b12.json`; serie física final |
| X_0 | ajuste conjunto sin escudo (M0), mismo presupuesto | `despliegue_marco3/conf_abordo_m3.json`; sólo simulación |

`configs.py` congela `literal` y `reajustado`; `congelado_20261123.sha256` fija los archivos de los métodos.

## Resultados

- Simulación con parámetros literales: los tres quedan muy por debajo de N13 (§AAAAAA-92 a 94), sobre todo por constantes de
  plataforma que no corresponden al SWAN.
- Arena del 27 nov, métodos puros: BB-PSO 4/8 llegadas, DD-AVOCADO 2/7, NH-ORCA 0/4, sin contactos. NH-ORCA y DD-AVOCADO se
  atascan girando en el sitio; con percepción perfecta en simulación ocurre lo mismo, así que es propiedad del método con su
  radio de 0.66 m (`REPORTE_FISICO_20261127.md`).
- Ajustados al SWAN, la distancia a V15 baja de 21–35 pp a 3–8 pp (`despliegue_marco/REPORTE_B12_149.md`,
  `despliegue_marco3/REPORTE_M3.md`).

## Uso

```bash
.venv-rl/bin/python -m comparadores.pruebas.humo_tcp --metodo avocado --config literal   # extremo a extremo, sin robots
.venv-rl/bin/python -m comparadores.validacion_papers 16                                 # fidelidad contra los artículos
.venv-rl/bin/python -m comparadores.sim_swan 200 16 orca,avocado,bbpso,v14_nominal         # simulación SWAN
```

A bordo, los comparadores se lanzan con el mismo camino que V15: `despliegue_marco3/corrida_m3.py --brazo "ORCA_A|MN"`.
