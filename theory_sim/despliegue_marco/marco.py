"""[paquete 2, findings §AAAAAA-129] Núcleo a bordo del marco común: `ControladorMarco` = `despliegue_v15.nucleo_v15.ControladorV15`
con UNA sola diferencia por brazo: el objeto planificador (`self.n13`) y, en el marco neutro, el objeto capas (`self.capas`).
Todo lo demás (percepción v15, pose creída, desconocidos, llegada, observación, política, vigilancias) es el código de V15 sin copiar.

Planificadores:  V15a (N13 + política V15-α aprendida) | B1 (N13, sin regla) | B1h (N13, regla α(σ)) | ORCA | AVOCADO | BBPSO
                 (comparadores.adaptador.AdaptadorComparador, configuración congelada 'literal') | ORCA_R | AVOCADO_R | BBPSO_R
                 (los mismos con la configuración 'reajustado', secundarios; §129 enmienda 2, H9-b).
Marcos:          M15 (v15.capas.Capas, las capas de V15) | MN (capas_neutras.CapasNeutras; C1/C2 sólo con los brazos N13)
                 | M0 (capas_neutras.CapasPuras, secundario).
"""
import hashlib
import math
import time
from pathlib import Path

import numpy as np

from despliegue_v15 import nucleo_v15 as NV
from comparadores import configs as CF
from comparadores.adaptador import AdaptadorComparador
from despliegue_marco.capas_neutras import CapasNeutras, CapasPuras

PR, EN, CA = NV.PR, NV.EN, NV.CA
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
PLANIFICADORES = ('V15a', 'B1', 'B1h', 'ORCA', 'AVOCADO', 'BBPSO', 'ORCA_R', 'AVOCADO_R', 'BBPSO_R')
N13S = ('V15a', 'B1', 'B1h')
COMPARADORES = {'ORCA': ('orca', 'literal'), 'AVOCADO': ('avocado', 'literal'), 'BBPSO': ('bbpso', 'literal'),
                'ORCA_R': ('orca', 'reajustado'), 'AVOCADO_R': ('avocado', 'reajustado'), 'BBPSO_R': ('bbpso', 'reajustado')}
MARCOS = ('M15', 'MN', 'M0')
PAQUETE = 'marco'
POLITICA_V15A = RAIZ / 'rl' / 'results' / 'v15' / 'alfa' / 'politica_seleccionada_aprendida.npz'


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def hashes_paquete():
    """sha256 del paquete 2 y de los módulos de comparadores que entran en el lazo (para el registro)."""
    out = {('despliegue_marco/' + p.name): sha256(p) for p in sorted(AQUI.glob('*.py'))}
    for p in ['adaptador.py', 'configs.py', 'metodos/__init__.py', 'metodos/avocado_dd.py', 'metodos/bbpso.py', 'metodos/geometria.py']:
        out['comparadores/' + p] = sha256(RAIZ / 'comparadores' / p)
    for f in ('v12/avocado.py', 'v12/orca_dd.py', 'v12b_v3/geom.py'):
        out[f] = sha256(RAIZ / f)
    return out


def crear_planificador(planificador, v_max, sigma, id_robot=0, semilla=0):
    """objeto para la ranura n13 de un comparador (None para V15a/B1/B1h: los crea ControladorV15)."""
    if planificador not in COMPARADORES:
        return None
    met, config = COMPARADORES[planificador]
    return AdaptadorComparador(met, PR, v_max, sigma=sigma, id_robot=id_robot, semilla=semilla, **CF.kw_de(config, met))


def crear_capas(marco, planificador):
    if marco == 'M15':
        return CA.Capas()
    if marco == 'MN':
        return CapasNeutras(envoltura_n13=planificador in N13S)
    if marco == 'M0':
        return CapasPuras()
    raise ValueError('marco %r no es uno de %s' % (marco, MARCOS))


class ControladorMarco(NV.ControladorV15):
    def __init__(self, planificador, marco, sigma=0.5, politica=None, id_robot=0, semilla=0, **kw):
        if planificador not in PLANIFICADORES:
            raise ValueError('planificador %r no es uno de %s' % (planificador, PLANIFICADORES))
        if marco not in MARCOS:
            raise ValueError('marco %r no es uno de %s' % (marco, MARCOS))
        if planificador == 'V15a':
            super().__init__('alfa', sigma, politica or POLITICA_V15A, **kw)
            if self.pol.variante != 'aprendida':
                raise ValueError('V15a usa la variante aprendida; la política dada es %r' % self.pol.variante)
        else:
            if politica is not None:
                raise ValueError('%s no lleva política' % planificador)
            super().__init__('nominal', sigma, None, variante='mano' if planificador == 'B1h' else 'aprendida', **kw)
        self.planificador, self.marco = planificador, marco
        self.id_robot, self.semilla = int(id_robot), int(semilla)
        ad = crear_planificador(planificador, self.v_max, self.sigma, id_robot, semilla)
        if ad is not None:
            assert self.modo == 'nominal' and self.pol is None      # el adaptador no tiene resolver(α, s) (auditoría H5)
            self.n13 = ad
        self.capas = crear_capas(marco, planificador)
        self.modo_marco = '%s|%s' % (planificador, marco)

    def precalentar(self):
        """compila numba (percepción, E13/EN, métodos) en una instancia aparte con datos sintéticos; no toca el estado de ESTE."""
        t0 = time.perf_counter()
        c = ControladorMarco(self.planificador, self.marco, self.sigma, politica=None if self.pol is None else self.pol,
                             id_robot=self.id_robot, semilla=self.semilla, T_BL=self.percep.T_BL, vigilancias=False)
        n = 360
        rr = np.where(np.abs(np.linspace(-math.pi, math.pi, n, endpoint=False)) < 2.0, 1.5, np.inf)
        rr[100:103] = 0.8
        for k in range(12):
            t = 0.1 * k
            c.paso(t, [dict(t_s=t - 0.05, ranges=rr, a0=-math.pi, da=2 * math.pi / n, poses=(0.0, 0.0, 0.0))],
                   (t, (0.0, 0.0, 0.0), (0.0, 0.0)), (t, (0.0, 0.0, 0.0), t), (2.0, 0.0))
        if self.pol is not None:
            self.pol.reiniciar()
        return time.perf_counter() - t0

    def paso(self, *args, **kw):
        v, w, info = super().paso(*args, **kw)
        info['planificador'], info['marco'] = self.planificador, self.marco
        if self.planificador in COMPARADORES:
            info['metodo'] = getattr(self.n13, 'diag', None)
        return v, w, info
