#!/usr/bin/env bash
# V14: dos robots con OptiTrack (pose de control Y verdad externa: un solo cliente NatNet, ot_difusor.py).
#   DESFASE_R1=0.028 DESFASE_R2=0.033 ./lanzar_par_ot.sh MODO V_MAX META1 META2 [SIGMA1 SIGMA2] [-- args extra para ambos]
#   ej.: DESFASE_R1=0.028 DESFASE_R2=0.033 ./lanzar_par_ot.sh nominal 0.20 1.21,-0.01 -1.38,0.10
#        DESFASE_R1=0.028 DESFASE_R2=0.033 ./lanzar_par_ot.sh alfa 0.20 1.21,-0.01 -1.38,0.10 0.2 0.8
#        DESFASE_R1=0.028 DESFASE_R2=0.033 ./lanzar_par_ot.sh mov  0.20 1.21,-0.01 -1.38,0.10 0.5 0.5
# Valores POR ROBOT (variables de entorno; se imprimen al lanzar):
#   DESFASE_R1/DESFASE_R2  reloj robot − laptop (s), OBLIGATORIOS, medidos ese día
#   CUERPO_R1/CUERPO_R2    id de Motive (por defecto 15 / 14, confirmados con par_ot_213317); deben ser distintos
#   RUMBO_R1/RUMBO_R2      desfase de rumbo cuerpo->robot en grados (por defecto +121.75 / -118.41; recalibrar con PF-1 cada día)
# Los args extra NO pueden llevar --cuerpo-ot ni --desfase-rumbo (irían a los dos robots).
# Requisitos: relevos ya corriendo (./relevo.sh robot1 47811 --vmax V_MAX --wmax 1.2 ... y robot2 47812), robots en sus inicios,
# archivo ALTO borrado. Detener: `touch ALTO` (para los dos) o ./alto.sh 47811 47812.
set -u
cd "$(dirname "$0")"
MODO=${1:?modo}; VMAX=${2:?v_max}; META1=${3:?meta robot1 x,y}; META2=${4:?meta robot2 x,y}; shift 4
S1=0.5; S2=0.5
if [ $# -ge 2 ] && [ "$1" != "--" ]; then S1=$1; S2=$2; shift 2; fi
[ "${1:-}" = "--" ] && shift
for x in "$@"; do
    case "$x" in
        --cuerpo-ot*|--desfase-rumbo*) echo "no pases $x en los args extra (iría a los dos robots): usa CUERPO_R1/R2 y RUMBO_R1/R2" >&2; exit 1;;
    esac
done
: "${DESFASE_R1:?exporta DESFASE_R1 (reloj robot1 − laptop, s, medido hoy)}"
: "${DESFASE_R2:?exporta DESFASE_R2 (reloj robot2 − laptop, s, medido hoy)}"
CUERPO_R1=${CUERPO_R1:-15}; CUERPO_R2=${CUERPO_R2:-14}
RUMBO_R1=${RUMBO_R1:-121.75}; RUMBO_R2=${RUMBO_R2:--118.41}
if [ "$CUERPO_R1" = "$CUERPO_R2" ]; then echo "CUERPO_R1 y CUERPO_R2 son iguales ($CUERPO_R1): cada robot debe seguir SU cuerpo" >&2; exit 1; fi
[ -e ALTO ] && { echo "existe el archivo ALTO: bórralo (rm ALTO) antes de lanzar" >&2; exit 1; }
echo "robot1: cuerpo $CUERPO_R1, rumbo $RUMBO_R1°, reloj $DESFASE_R1 s, meta $META1, σ $S1"
echo "robot2: cuerpo $CUERPO_R2, rumbo $RUMBO_R2°, reloj $DESFASE_R2 s, meta $META2, σ $S2"
for p in $(pgrep -f "controlador_v14[.]py"); do kill -TERM "$p"; done
pkill -f "ot_difusor[.]py" 2>/dev/null; sleep 1
D="registros/par_${MODO}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$D"
OT_SERVIDOR=${OT_SERVIDOR:-192.168.50.141}
(nohup ../.venv-rl/bin/python ot_difusor.py --servidor "$OT_SERVIDOR" --csv "$D/optitrack.csv" --puertos 47911 47912 --duracion 900 \
    > "$D/optitrack.out" 2>&1 &)
sleep 2
for r in "robot1:47811:$DESFASE_R1:$META1:$S1:$CUERPO_R1:$RUMBO_R1" "robot2:47812:$DESFASE_R2:$META2:$S2:$CUERPO_R2:$RUMBO_R2"; do
    IFS=: read -r rob port des meta sig cuerpo rumbo <<< "$r"
    (OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nohup ../.venv-rl/bin/python controlador_v14.py --robot "$rob" --puerto "$port" \
        --modo "$MODO" --sigma "$sig" --v_max "$VMAX" --meta "$meta" --desfase-reloj "$des" --cuerpo-ot "$cuerpo" \
        --desfase-rumbo "$rumbo" --duracion 180 --registro "$D/$rob.jsonl" "$@" > "$D/$rob.out" 2>&1 &)
done
echo "$D   (sigue con: tail -f $D/robot1.out $D/robot2.out)"
