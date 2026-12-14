"""Configuraciones CONGELADAS de los comparadores para el físico (decisión del usuario 2026-11-18: «Literal + reajustado»).

  literal     parámetros de cada artículo tal cual (NH-ORCA/DD-AVOCADO: tabla I de AVOCADO y T = 0.35 s de su TurtleBot 2;
              BB-PSO: valores finales del artículo del profesor, d_safe = 2.1 m, con la envoltura NH-ORCA D8 en T = 0.35, ε_max 0.10).
  reajustado  el menor S de `comparadores.ajuste` (findings §AAAAAA-93 prerregistro, §AAAAAA-94 resultados), copiado EXACTO de
              comparadores/resultados/ajuste.json (la prueba `test_configs_igual_a_ajuste` lo comprueba).

[2026-11-23] BB-PSO usa D5′ (O = vecinos móviles; auditoría §AAAAAA-110). Su reajustado es el ganador de la rejilla con D5′
(ajuste.json['bbpso_dd_Omov']['mejor'], `correccion_d5.py`).
BB-PSO (y su base voraz) corre SIEMPRE con la envoltura D8 (decisión del usuario «Sí, envoltura NH-ORCA») y la cota por componente
(«caja», §AAAAAA-91). Estas son las mismas configuraciones de los brazos `<metodo>|literal` / `<metodo>|reajustado` de
comparadores/comparar_sim.py.
"""

CONFIGS = {
    'literal': {
        'orca': {},
        'avocado': {},
        'bbpso': dict(d_safe=2.1, T_nh=0.35, eps_max=0.10, O_moviles=True),     # D5′ (§AAAAAA-110) = correccion_d5.LIT
    },
    'reajustado': {
        'orca': dict(T=0.37472039949690683, eps_max=0.11810130639141513, tau=4.216320644400373, tau_obst=4.216320644400373),
        'avocado': dict(T=0.5705468597402519, eps_max=0.11464761841066061, tau=1.0075484574872604, a=1.2393871291770264,
                        kappa=9.053810835809484, eps_e=3.181548727324382, delta_A=0.26795034712547894,
                        tau_obst=1.0075484574872604),
        # ganador de la rejilla D5′ (ajuste.json['bbpso_dd_Omov']['mejor']['kw'], 2026-11-23); el de D5 (alfa 2, beta 7,
        # T_h 3.0, d_safe 0.9204, n_rv 50) queda retirado.
        'bbpso': dict(alfa=1.0, beta=5.0, T_h=2.5, d_safe=1.6107, n_iter=40, n_rv=30, ip=0.85, T_nh=0.37472039949690683,
                      eps_max=0.11810130639141513, O_moviles=True),
    },
}


def kw_de(config, metodo):
    """kwargs de AdaptadorComparador / ControladorComparador para `metodo` (orca | avocado | bbpso | bbpso_voraz)."""
    if config not in CONFIGS:
        raise ValueError('config %r no es una de %s' % (config, tuple(CONFIGS)))
    base = 'bbpso' if metodo.startswith('bbpso') else metodo
    kw = dict(CONFIGS[config][base])
    if base == 'bbpso':
        kw.update(bbpso_dd=True, cota='caja')
    return kw
