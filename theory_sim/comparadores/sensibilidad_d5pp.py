"""Sensibilidad D5″ de BB-PSO (ronda 2 de la auditoría, findings §AAAAAA-110): literal + D8 con O = pistas móviles o que fueron móviles
alguna vez (robots detenidos sí; cajas/fantasmas no). 200 episodios del banco 130 980 000, 3 procesos. Uso (desde theory_sim):
.venv-rl/bin/python -u -m comparadores.sensibilidad_d5pp"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from comparadores import sim_swan as SW, correccion_d5 as CD
kw = dict(CD.LIT, O_historial=True)
out = Path(__file__).resolve().parent / "resultados" / "correccion_d5pp.json"
if __name__ == '__main__':
    with ProcessPoolExecutor(3, initializer=SW._ini, initargs=(True,)) as ex:
        r, _ = CD.comparar(ex, kw)
    out.write_text(json.dumps({'literal_D5pp': r}, indent=1, default=float))
    print('literal_D5pp', json.dumps(r, default=float), flush=True)
