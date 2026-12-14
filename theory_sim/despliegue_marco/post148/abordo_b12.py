#!/usr/bin/env python3
"""[findings §130, preparación física] Comparadores AJUSTADOS (X_A de §130) a bordo, sin tocar ningún archivo congelado.

Registra ORCA_A, AVOCADO_A y BBPSO_A en el núcleo congelado (`despliegue_marco.marco` y `despliegue_marco.controlador_marco`) y
construye su planificador EXACTAMENTE como la simulación de 149 M (`post148/b12.py`: AdaptadorComparador con kw = literal + conf
ajustada y v15.params con R_B = r). Las configuraciones salen de `conf_abordo_b12.json` (generado en el laptop desde
`resultados/b12_etapa2_147.json`); `manifiesto_b12.json` lleva los sha256 de este archivo y de la conf, y se comprueba a bordo.
Sólo importa lo del paquete a bordo (sin scipy): por eso kw_adaptador y PRr se repiten aquí y `paridad_b12.py` prueba que son iguales.

Todos los brazos (también V15a) pueden correr por aquí: para los que no son X_A no cambia nada respecto a controlador_marco.

Laptop:   .venv-rl/bin/python -m despliegue_marco.post148.abordo_b12 --generar
A bordo:  python -m despliegue_marco.post148.abordo_b12 --planificador ORCA_A --marco MN [args de controlador_marco]
"""
import hashlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

CONF = AQUI / 'conf_abordo_b12.json'
MANIFIESTO = AQUI / 'manifiesto_b12.json'
BRAZOS = {'ORCA_A': 'ORCA', 'AVOCADO_A': 'AVOCADO', 'BBPSO_A': 'BBPSO'}
METODO = {'ORCA': 'orca', 'AVOCADO': 'avocado', 'BBPSO': 'bbpso'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def kw_adaptador(X, c):
    """= b12.kw_adaptador: (método, kwargs de AdaptadorComparador, r)."""
    from comparadores import configs as CF
    m = METODO[X]
    kw = CF.kw_de('literal', m)
    for k, v in c.items():
        if k != 'r':
            kw[k] = float(v)
    return m, kw, float(c['r'])


class PRr:
    """= b12.PRr: v15.params con R_B cambiado (sólo lo ve el adaptador del comparador)."""

    def __init__(self, r):
        from v15 import params as PR
        self._PR = PR
        self.R_B = float(r)

    def __getattr__(self, k):
        return getattr(self._PR, k)


def cargar():
    return json.loads(CONF.read_text())


def integridad():
    if not MANIFIESTO.exists() or not CONF.exists():
        return ['falta %s o %s' % (MANIFIESTO.name, CONF.name)]
    ref = json.loads(MANIFIESTO.read_text())
    act = {'abordo_b12.py': sha(AQUI / 'abordo_b12.py'), 'conf_abordo_b12.json': sha(CONF)}
    return ['post148/%s distinto del manifiesto' % f for f in act if ref.get(f) != act[f]]


def instalar():
    """registra los X_A en el núcleo congelado (idempotente)."""
    from despliegue_marco import marco as MA
    if getattr(MA, '_abordo_b12', False):
        return
    conf = cargar()['brazos']
    original = MA.crear_planificador

    def crear_planificador(planificador, v_max, sigma, id_robot=0, semilla=0):
        if planificador in conf:
            from comparadores.adaptador import AdaptadorComparador
            m, kw, r = kw_adaptador(conf[planificador]['metodo'], conf[planificador]['conf'])
            return AdaptadorComparador(m, PRr(r), v_max, sigma=sigma, id_robot=id_robot, semilla=semilla, **kw)
        return original(planificador, v_max, sigma, id_robot, semilla)

    MA.crear_planificador = crear_planificador
    MA.PLANIFICADORES = tuple(MA.PLANIFICADORES) + tuple(conf)
    MA.COMPARADORES = dict(MA.COMPARADORES, **{b: (METODO[c['metodo']], 'ajustado_b12') for b, c in conf.items()})
    MA._abordo_b12 = True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['--generar']:
        return generar()
    instalar()
    from despliegue_marco import marco as MA
    from despliegue_marco import controlador_marco as CM
    CM.PLANIFICADORES = MA.PLANIFICADORES
    err = integridad()
    if err and '--SOLO-PRUEBAS-sin-comprobar-sha' not in argv:
        raise SystemExit('NO ARRANCA (b12): ' + '; '.join(err))
    base = CM.ControladorM
    datos = cargar()

    class ControladorB12(base):
        def __init__(self, a, *args):
            super().__init__(a, *args)
            c = datos['brazos'].get(a.planificador)
            self.log.write('evento', que='b12', planificador=a.planificador, conf=c, fuente=datos['fuente'],
                           hashes_b12={'abordo_b12.py': sha(AQUI / 'abordo_b12.py'), 'conf_abordo_b12.json': sha(CONF)})

    CM.ControladorM = ControladorB12
    return CM.main(argv)


def generar():
    """laptop: escribe conf_abordo_b12.json desde la etapa 2 congelada (la misma fuente que 149 M) y el manifiesto."""
    from despliegue_marco.post148 import b12_enm as E
    cA = E.conf_A()
    R149 = json.loads(E.B.EVAL.read_text())
    for X in BRAZOS.values():
        if R149['conf']['%s_A' % X] != cA[X]:
            raise SystemExit('la conf de %s_A no coincide con la de 149 M' % X)
    datos = dict(fuente=dict(prerregistro='findings §AAAAAA-130', etapa2_sha256=sha(E.ETAPA2), sim_149_conf='idéntica (comprobado)'),
                 brazos={b: dict(metodo=X, conf=cA[X]) for b, X in BRAZOS.items()})
    CONF.write_text(json.dumps(datos, indent=1, sort_keys=True))
    MANIFIESTO.write_text(json.dumps({'abordo_b12.py': sha(AQUI / 'abordo_b12.py'), 'conf_abordo_b12.json': sha(CONF)}, indent=1))
    print('escritos', CONF.name, MANIFIESTO.name)
    print(json.dumps(datos, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
