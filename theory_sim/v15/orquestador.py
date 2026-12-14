"""V14 (sobre V13 fase 2): orquestador reanudable. Estado en <base>/estado.json (por defecto rl/results/v15/).

V14: lanzado como programa (`-m v15.orquestador`) fija V13B_PERFIL=v14 ANTES de importar nada de v14r (las demás variables V13B_*
explícitas siguen mandando); el perfil efectivo se comprueba contra el del protocolo antes de cada bloque, contra el de estado.json al
reanudar, y en cada proceso trabajador (mappo._ini_trabajador). Semillas: protocolo.SEMILLAS (133 M; validación 134 M).

Para cada modelo (orden configurable; por defecto ('alfa', 'mov')): etapa A de las semillas -> etapa B de las semillas (cada B parte del
final de su A) -> exportación .npz de cada semilla -> validación -> selección -> exportación de la seleccionada.
- Presupuesto por etapa en PASOS DE AGENTE: la etapa termina en la primera iteración que lo alcanza; punto de control cada 25
  iteraciones y al final (mappo.Entrenador). Un bloque interrumpido se reanuda desde su último punto de control.
- Validación (banco 134 000 000–134 000 999 por defecto): n_val episodios por brazo en `mezcla`, la mitad con todas las σ = 0.5 y la otra
  mitad con σ independientes de {0, 0.25, 0.5, 0.75, 1}; brazos B1 (una vez por modelo), B2 y V13 de cada semilla; episodios pareados.
- Selección: mejor J_σ (media sobre los n_val episodios) de V13 entre las semillas cuya tasa de contactos no supera la de B1 en más de
  0.5 puntos; si ninguna cumple, se declara y NO se selecciona.
- Verifica el protocolo congelado antes de CADA bloque (desactivable sólo para la prueba de humo). No evalúa en 135–136 M.
- Las bases de semillas son un parámetro (`semillas`); la prueba de humo usa 130 9xx xxx y no toca 131–134 M.

Uso (lo lanza Claude tras congelar):
  .venv-rl/bin/python -m v15.orquestador --pasos_A N --pasos_B M [--n_val 1000] [--modelos alfa,mov] [--base rl/results/v15]
"""
import os

if __name__ == '__main__':
    os.environ['V13B_PERFIL'] = 'v15'      # V14: antes de importar nada de v14r

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import torch  # noqa: E402

from v15 import evaluar as EV  # noqa: E402
from v15 import exportar as EX  # noqa: E402
from v15 import mappo as MP  # noqa: E402
from v15 import perfil as PF  # noqa: E402
from v15 import protocolo as PT  # noqa: E402
from v15 import red as RD  # noqa: E402


def semillas_humo(base=140_960_000, n_sem=1):
    """bases de semillas de la prueba de humo del orquestador (140 9xx xxx)."""
    return {'alfa_A': [base + 1000 * k for k in range(n_sem)], 'alfa_B': [base + 2000 + 1000 * k for k in range(n_sem)],
            'mov_A': [base + 4000 + 1000 * k for k in range(n_sem)], 'mov_B': [base + 6000 + 1000 * k for k in range(n_sem)],
            'validacion': [base + 10_000, base + 10_999]}


# [v15, MET-10] filtros de selección (se congelan con el protocolo; los valores se fijan en el prerregistro tras la calibración)
REGLAS_SELECCION = dict(contactos_max=0.005, contactos_sobre_B1h=0.003, exito_bajo_B1h=0.02, inv_sobre_B1h=0.5)


class Interrupcion(RuntimeError):
    pass


class Orquestador:
    def __init__(self, base, pasos_A, pasos_B, n_val=1000, modelos=('alfa', 'mov'), semillas=None, n_sem=3, protocolo=None,
                 verificar=True, n_trab=16, procesos_eval=16, parar_tras=None, reglas=None):
        self.base = Path(base)
        self.base.mkdir(parents=True, exist_ok=True)
        self.pasos_A, self.pasos_B, self.n_val = int(pasos_A), int(pasos_B), int(n_val)
        self.modelos = tuple(modelos)
        self.sem = semillas or PT.SEMILLAS
        self.n_sem = n_sem
        self.protocolo = protocolo
        self.verif = verificar
        self.n_trab, self.proc_eval = n_trab, procesos_eval
        self.parar_tras = parar_tras
        self.reglas = dict(REGLAS_SELECCION, **(reglas or {}))          # sólo pruebas: interrumpe tras completar ese número de bloques en esta llamada
        self.ruta_estado = self.base / 'estado.json'
        self.estado = (json.loads(self.ruta_estado.read_text()) if self.ruta_estado.exists()
                       else dict(hechos=[], seleccion={}, resultados={}, tiempos={}))
        if self.estado.setdefault('perfil', PF.RESUMEN) != PF.RESUMEN:
            raise RuntimeError('estado.json se creó con el perfil %s y este proceso tiene %s' % (self.estado['perfil'], PF.RESUMEN))
        self._hechos_ahora = 0

    def _guardar(self):
        tmp = self.ruta_estado.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.estado, indent=1, default=float))
        tmp.replace(self.ruta_estado)

    def _bloque(self, nombre, fn):
        if nombre in self.estado['hechos']:
            return
        if self.parar_tras is not None and self._hechos_ahora >= self.parar_tras:
            raise Interrupcion('interrupción de prueba antes de %s' % nombre)
        if self.verif:
            PT.verificar(self.protocolo)
        t0 = time.time()
        res = fn()
        self.estado['hechos'].append(nombre)
        self.estado['tiempos'][nombre] = time.time() - t0
        if res is not None:
            self.estado['resultados'][nombre] = res
        self._hechos_ahora += 1
        self._guardar()

    # [v15] la etapa A es COMÚN a las dos variantes (IMP-4/REC-10): <base>/<modelo>/A/seed<k>; la B de cada variante parte de ella y
    # usa la MISMA semilla de entrenamiento (episodios y σ pareados entre variantes): <base>/<modelo>/B_<variante>/seed<k>
    VARIANTES = ('aprendida', 'mano')

    def dir_run(self, modelo, etapa, k, variante=None):
        return self.base / modelo / (etapa if etapa == 'A' else 'B_' + variante) / ('seed%d' % k)

    def entrenar(self, modelo, etapa, k, variante='aprendida'):
        cfg = MP.CfgEntreno(modelo=modelo, etapa=etapa, semilla=self.sem['%s_%s' % (modelo, etapa)][k], variante=variante,
                            directorio=str(self.dir_run(modelo, etapa, k, variante)), n_trab=self.n_trab,
                            presupuesto_pasos=self.pasos_A if etapa == 'A' else self.pasos_B, cada_chk=25,
                            desde_A=str(self.dir_run(modelo, 'A', k) / 'chk.pt') if etapa == 'B' else '')
        E = MP.Entrenador(cfg)
        E.entrenar()
        return dict(iteraciones=E.it, pasos=E.pasos_tot)

    def actor(self, modelo, k, variante):
        ck = torch.load(self.dir_run(modelo, 'B', k, variante) / 'chk.pt', map_location='cpu', weights_only=False)
        a = RD.Actor(RD.D_ACC, variante)
        a.load_state_dict(ck['actor'])
        return a

    def exportar(self, modelo):
        for v in self.VARIANTES:
            for k in range(self.n_sem):
                EX.exportar(self.actor(modelo, k, v), self.base / modelo / ('politica_%s_seed%d.npz' % (v, k)), modelo,
                            meta=dict(semilla=k, base=str(self.base), variante=v))

    def validar(self, modelo):
        """banco de validación (142 M): la mitad de los episodios con σ 'heterogeneo' y la mitad 'extremos' ({1, 1, 0, 0}); brazos B1, B1h
        y V15 de cada variante y semilla; episodios pareados."""
        lo, _ = self.sem['validacion']
        h = self.n_val // 2
        S = {'heterogeneo': list(range(lo, lo + h)), 'extremos': list(range(lo + h, lo + self.n_val))}

        def ambos(pesos, variante, brazo):
            return [m for t, sem in S.items() for m in EV.correr(pesos, modelo, variante, [brazo], 'mezcla', sem, t, self.proc_eval)[brazo]]
        out = {}
        for b in ('B1', 'B1h'):
            out[b] = EV.resumen(ambos(None, 'aprendida', b))
        for v in self.VARIANTES:
            for k in range(self.n_sem):
                out['%s_seed%d' % (v, k)] = EV.resumen(ambos(MP._pesos_a_bytes(self.actor(modelo, k, v)), v, 'V15'))
        return out

    def seleccionar(self, modelo):
        """[v15, MET-10] filtros duros (contactos, éxito real, titubeo enviado) frente a B1h; orden: aprendida -> mayor P_ok (empate a
        <= 0.02 -> menor J_σ); mano -> menor J_σ entre las de P_ok >= P_ok(B1h) − 0.03. Si ninguna cumple, el modelo FALLA (no se relaja)."""
        val = self.estado['resultados']['validar_%s' % modelo]
        R = self.reglas
        b = val['B1h']
        bc = b['contactos'] / b['n']
        out = {}
        for v in self.VARIANTES:
            cand = []
            for k in range(self.n_sem):
                x = val['%s_seed%d' % (v, k)]
                c = x['contactos'] / x['n']
                if (c <= R['contactos_max'] and c <= bc + R['contactos_sobre_B1h'] and x['exito_real'] >= b['exito_real'] - R['exito_bajo_B1h']
                        and x['inv_sis_por_min'] <= b['inv_sis_por_min'] + R['inv_sobre_B1h']):
                    cand.append((k, x))
            sel = None
            if cand and v == 'aprendida':
                mejor = max(x['p_ok'] for _, x in cand)
                sel = min([(x['J_sigma'], k) for k, x in cand if x['p_ok'] >= mejor - 0.02])[1]
            elif cand:
                c2 = [(x['J_sigma'], k) for k, x in cand if x['p_ok'] >= b['p_ok'] - 0.03]
                sel = min(c2)[1] if c2 else None
            self.estado['seleccion']['%s_%s' % (modelo, v)] = sel if sel is not None else 'FALLA: ninguna semilla cumple los filtros'
            if sel is not None:
                EX.exportar(self.actor(modelo, sel, v), self.base / modelo / ('politica_seleccionada_%s.npz' % v), modelo,
                            meta=dict(semilla=sel, variante=v, validacion=val['%s_seed%d' % (v, sel)]))
            out[v] = dict(seleccion=sel, candidatas=[k for k, _ in cand])
        return out

    def correr(self):
        for m in self.modelos:
            for k in range(self.n_sem):
                self._bloque('A_%s_%d' % (m, k), lambda m=m, k=k: self.entrenar(m, 'A', k))
            for v in self.VARIANTES:
                for k in range(self.n_sem):
                    self._bloque('B_%s_%s_%d' % (m, v, k), lambda m=m, k=k, v=v: self.entrenar(m, 'B', k, v))
            self._bloque('exportar_%s' % m, lambda m=m: self.exportar(m))
            self._bloque('validar_%s' % m, lambda m=m: self.validar(m))
            self._bloque('seleccionar_%s' % m, lambda m=m: self.seleccionar(m))
        self.estado['completo'] = True
        self._guardar()
        return self.estado


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--pasos_A', type=int, required=True)
    ap.add_argument('--pasos_B', type=int, required=True)
    ap.add_argument('--n_val', type=int, default=1000)
    ap.add_argument('--modelos', default='alfa')
    ap.add_argument('--base', default=str(PT.RESULTADOS))
    a = ap.parse_args()
    print(json.dumps(Orquestador(a.base, a.pasos_A, a.pasos_B, a.n_val, tuple(a.modelos.split(','))).correr(), indent=1,
                     default=float))
