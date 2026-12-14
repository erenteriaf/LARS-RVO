#!/bin/bash
# [2026-11-27, findings §AAAAAA-127] corridas en ROTACIÓN de brazos (una de cada uno, en orden), alternando sentido, con posicionamiento automático.
# Uso (desde theory_sim): SWAN_SESION=sesion_20261127 comparadores/serie_corta.sh SENTIDO_INICIAL BRAZO1 BRAZO2 ...   (la secuencia completa)
set -u
S=$1; shift
PY=.venv-rl/bin/python
N=$#; i=0
for B in "$@"; do
  i=$((i+1))
  echo "########## [$i/$N] $B, sentido $S — $(date +%H:%M:%S)"

  $PY -u -m comparadores.corrida --serie "$B" --sentido "$S" --posicionar; rc=$?
  if [ $rc -eq 2 ]; then
    # tolerancia aceptada hoy (≤ 0.25 m, ± 35°): se lanza con --forzar (queda anotado)
    if $PY - "$S" <<'PYEOF'
import sys, math
from comparadores import posicionar_cmp as P, corrida as C
Pq = P.SC.poses(); ok = True
for r, (sx, sy) in C.salidas(sys.argv[1]).items():
    if Pq.get(r) is None: ok = False; continue
    x, y, th = Pq[r]; g = math.degrees(math.atan2(-sy, -sx))
    d = math.hypot(sx - x, sy - y); e = (g - th + 180) % 360 - 180
    print('  r%d Δ %.3f m Δθ %+.0f°' % (r, d, e)); ok &= d <= 0.25 and abs(e) <= 35
sys.exit(0 if ok else 1)
PYEOF
    then
      echo "  dentro de 0.25 m / 35°: se lanza con --forzar"
      $PY -u -m comparadores.corrida --serie "$B" --sentido "$S" --forzar; rc=$?
    else
      echo "PARO: posicionamiento fuera de tolerancia ([$i/$N] $B, $S)"; exit 3
    fi
  fi
  echo "  rc=$rc"
  [ "$S" = ida ] && S=regreso || S=ida
done
echo "########## FIN — $(date +%H:%M:%S)"
