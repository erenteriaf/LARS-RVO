"""V14: con V13B_PERFIL=v14 en el entorno, resultados en rl/results/v15/humo/ (protocolo.RESULTADOS); `etapas` elige A y/o B.

V13 fase 2: corridas de humo (ESPEC_FASE2 §6): 5 min de etapa A por modelo y 3 min de etapa B (desde el final de su A), 16
procesos, semillas 130 9xx xxx, resultados en rl/results/v15/humo/<modelo>/<etapa>/. No es entrenamiento: sólo comprueba que el
entrenador corre de extremo a extremo, su rendimiento y que nada diverge.

Uso (desde theory_sim):  .venv-rl/bin/python -m v15.humo [alfa|mov ...]
"""
import json
import sys
import time

from v15 import mappo as MP
from v15 import perfil as PF
from v15 import protocolo as PT

BASE = PT.RESULTADOS / 'humo'
SEM = dict(alfa=(140_910_000, 140_915_000), mov=(140_920_000, 140_925_000))


def humo(modelo, seg_A=300.0, seg_B=180.0, n_trab=16, etapas=('A', 'B_aprendida', 'B_mano')):
    """[v15] A común y las B de las dos variantes (desde la misma A)."""
    out = {}
    for etapa, seg in [(e, seg_A if e == 'A' else seg_B) for e in etapas]:
        d = BASE / modelo / etapa
        var = 'aprendida' if etapa == 'A' else etapa[2:]
        cfg = MP.CfgEntreno(modelo=modelo, etapa=etapa[0], semilla=SEM[modelo][0 if etapa == 'A' else 1], directorio=str(d),
                            iteraciones=1000, n_trab=n_trab, max_segundos=seg, cada_chk=5, variante=var,
                            desde_A=str(BASE / modelo / 'A' / 'chk.pt') if etapa != 'A' else '')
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
