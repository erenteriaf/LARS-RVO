#!/usr/bin/env bash
# Comparador PURO en 1–4 SWAN a la vez (todos con el MISMO método), con OptiTrack (un solo cliente NatNet, ot_difusor.py).
#   ./lanzar_grupo.sh METODO CONFIG V_MAX ROBOT_SPEC [ROBOT_SPEC ...] [-- args extra para todos]
#   ROBOT_SPEC = robotN:PUERTO:META_X,META_Y:SIGMA:CUERPO_OT:RUMBO_GRADOS:RELOJ_S[:QREF_qx,qy,qz,qw]
# ej. (valores del 2026-11-17, §AAAAAA-83; RECALIBRAR rumbo y reloj el día de la prueba):
#   ./lanzar_grupo.sh avocado literal 0.20 \
#       robot3:47813:1.5,0:0.5:17:0.1:0.03:0.942758,-0.068114,0.326447,-0.000015 \
#       robot4:47814:-1.5,0:0.5:15:0.75:0.02 -- --rayos-invertidos
# METODO: orca | avocado | bbpso | bbpso_voraz.  CONFIG: literal | reajustado (comparadores/configs.py, §AAAAAA-94).  σ sólo la usa bbpso (prioridad P_i del artículo del profesor).
# SIN escudo, SIN supervisor, SIN geocerca ni paro por proximidad (métodos puros; decisión del usuario 2026-11-18).
# Detener: `touch ../despliegue_v14/ALTO` (para TODOS) o ../despliegue_v14/alto.sh PUERTO...; corte físico a la mano.
# Requisitos: relevos corriendo (../despliegue_v14/relevo.sh robotN PUERTO --vmax V_MAX --wmax 1.2 ...), robots en sus inicios,
# archivo ../despliegue_v14/ALTO borrado. Registros: registros/grupo_<metodo>_<config>_<fecha>/.
set -u
cd "$(dirname "$0")"
METODO=${1:?metodo}; CONFIG=${2:?config literal|reajustado}; VMAX=${3:?v_max}; shift 3
case "$CONFIG" in literal|reajustado) ;; *) echo "CONFIG debe ser literal o reajustado" >&2; exit 1;; esac
SPECS=()
while [ $# -gt 0 ] && [ "$1" != "--" ]; do SPECS+=("$1"); shift; done
[ "${1:-}" = "--" ] && shift
[ ${#SPECS[@]} -ge 1 ] || { echo "falta al menos un ROBOT_SPEC" >&2; exit 1; }
for x in "$@"; do
    case "$x" in --cuerpo-ot*|--desfase-rumbo*|--desfase-reloj*|--ot-qref*|--meta*|--sigma*|--puerto*|--robot*)
        echo "no pases $x en los args extra: va en el ROBOT_SPEC de cada robot" >&2; exit 1;; esac
done
ALTO=../despliegue_v14/ALTO
[ -e "$ALTO" ] && { echo "existe $ALTO: bórralo (rm $ALTO) antes de lanzar" >&2; exit 1; }
for p in $(pgrep -f "controlador_(v14|comparador)"); do kill -TERM "$p"; done
pkill -f "ot_difusor[.]py" 2>/dev/null; sleep 1
D="registros/grupo_${METODO}_${CONFIG}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$D"
PUERTOS_OT=()
CUERPOS=()
for s in "${SPECS[@]}"; do
    IFS=: read -r rob port meta sig cuerpo rumbo reloj qref <<< "$s"
    n=${rob#robot}; PUERTOS_OT+=("$((47910 + n))"); CUERPOS+=("$cuerpo")
done
if [ "$(printf '%s\n' "${CUERPOS[@]}" | sort | uniq -d)" != "" ]; then echo "cuerpos de OptiTrack repetidos: ${CUERPOS[*]}" >&2; exit 1; fi
OT_SERVIDOR=${OT_SERVIDOR:-192.168.50.141}
(cd ../despliegue_v14 && nohup ../.venv-rl/bin/python ot_difusor.py --servidor "$OT_SERVIDOR" --csv "../comparadores/$D/optitrack.csv" \
    --puertos "${PUERTOS_OT[@]}" --duracion 900 > "../comparadores/$D/optitrack.out" 2>&1 &)
sleep 2
for s in "${SPECS[@]}"; do
    IFS=: read -r rob port meta sig cuerpo rumbo reloj qref <<< "$s"
    n=${rob#robot}
    Q=(); [ -n "${qref:-}" ] && Q=("--ot-qref=$qref")
    echo "$rob: puerto $port, meta $meta, σ $sig, cuerpo $cuerpo, rumbo $rumbo°, reloj $reloj s ${qref:+q_ref $qref}"
    (cd .. && OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nohup .venv-rl/bin/python -m comparadores.controlador_comparador \
        --metodo "$METODO" --config "$CONFIG" --robot "$rob" --puerto "$port" --puerto-ot "$((47910 + n))" --meta="$meta" --sigma "$sig" --v_max "$VMAX" \
        --cuerpo-ot "$cuerpo" --desfase-rumbo="$rumbo" --desfase-reloj="$reloj" "${Q[@]}" --duracion 180 \
        --registro "comparadores/$D/$rob.jsonl" "$@" > "comparadores/$D/$rob.out" 2>&1 &)
done
echo "$D   (sigue con: tail -f $D/robot*.out)"
