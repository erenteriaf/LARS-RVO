#!/usr/bin/env python3
"""Restaura servicios anteriores; conserva resultados e imagen Docker."""
import os
from pathlib import Path
import sys
from install import restore, STATE
if os.geteuid()!=0: sys.exit('Ejecutar con sudo')
backups=sorted(STATE.glob('backup-*/installation.json'))
if not backups: sys.exit('No hay respaldo de instalación: no se borra nada')
restore(backups[-1].parent)
print('Restaurados servicios anteriores. Evidencias conservadas en '+str(STATE))
