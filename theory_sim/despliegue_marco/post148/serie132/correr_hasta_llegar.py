#!/usr/bin/env python3
"""Run one serie132 trial with the onboard launcher's --hasta-llegar mode."""
import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ))

from comparadores import corrida as C
from despliegue_marco.post148 import corrida_b12 as B
from despliegue_marco.post148.serie132 import serie132 as S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brazo", required=True)
    ap.add_argument("--sentido", choices=("ida", "regreso"), required=True)
    ap.add_argument("--progreso", required=True)
    args = ap.parse_args()

    print("PROGRESO | " + args.progreso, flush=True)
    if S.estado(args.sentido, args.brazo):
        print("NO SE LANZA: algún robot está fuera de 0.25 m", flush=True)
        return 3

    pl, mc = args.brazo.split("|")
    sup = C.sesion()
    n = 1
    while any(sup.SES.glob("mrc_%s_%s_%d_*" % (pl, mc, n))):
        n += 1
    tag = "mrc_%s_%s_%d" % (pl, mc, n)

    run_original = B._run

    def run_hasta_llegar(cmd, **kwargs):
        return run_original(list(cmd) + ["--hasta-llegar"], **kwargs)

    B.CR.subprocess.run = run_hasta_llegar
    rc = B.CR.main(["--brazo", args.brazo, "--sentido", args.sentido, "--forzar"])
    S.validez(tag)
    return rc


if __name__ == "__main__":
    sys.exit(main())
