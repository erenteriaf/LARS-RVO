"""V14: con V13B_PERFIL=v14 en el entorno, resultados en rl/results/v14r/humo/ (protocolo.RESULTADOS); `etapas` elige A y/o B.

V13 fase 2: corridas de humo (ESPEC_FASE2 §6): 5 min de etapa A por modelo y 3 min de etapa B (desde el final de su A), 16
procesos, semillas 130 9xx xxx, resultados en rl/results/v14r/humo/<modelo>/<etapa>/. No es entrenamiento: sólo comprueba que el
entrenador corre de extremo a extremo, su rendimiento y que nada diverge.

Uso (desde theory_sim):  .venv-rl/bin/python -m v14s.humo [alfa|mov ...]
"""
import json
import sys
import time

from v14s import mappo as MP
from v14s import perfil as PF
from v14s import protocolo as PT

BASE = PT.RESULTADOS / 'humo'
SEM = dict(alfa=(130_910_000, 130_915_000), mov=(130_920_000, 130_925_000))


def humo(modelo, seg_A=300.0, seg_B=180.0, n_trab=16, etapas=('A', 'B')):
    out = {}
    for etapa, seg in [x for x in (('A', seg_A), ('B', seg_B)) if x[0] in etapas]:
        d = BASE / modelo / etapa
        cfg = MP.CfgEntreno(modelo=modelo, etapa=etapa, semilla=SEM[modelo][0 if etapa == 'A' else 1], directorio=str(d),
                            iteraciones=1000, n_trab=n_trab, max_segundos=seg, cada_chk=5,
                            desde_A=str(BASE / modelo / 'A' / 'chk.pt') if etapa == 'B' else '')
        t0 = time.time()
        regs = MP.Entrenador(cfg).entrenar()
        out[etapa] = dict(seg_pared=time.time() - t0, iteraciones=len(regs),
                          pasos_agente=int(sum(r['pasos_agente'] for r in regs)), registros=regs)
        print('%s %s: %d iteraciones, %d pasos de agente en %.0f s (%.0f pasos/s de extremo a extremo)' % (
            modelo, etapa, len(regs), out[etapa]['pasos_agente'], out[etapa]['seg_pared'],
            out[etapa]['pasos_agente'] / out[etapa]['seg_pared']), flush=True)
    out['perfil'] = PF.RESUMEN
    (BASE / modelo / 'humo.json').write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    for m in (sys.argv[1:] or ['alfa', 'mov']):
        humo(m)
