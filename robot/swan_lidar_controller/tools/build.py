#!/usr/bin/env python3
"""Construye tar.gz determinista de código + SHA256SUMS (sin registros, claves ni scripts USB globales)."""
import gzip
import hashlib
import io
from pathlib import Path
import tarfile
BASE=Path(__file__).resolve().parents[1]
VERSION='1.0.2'
files=sorted(p for p in BASE.rglob('*') if p.is_file() and
             not any(x in ('dist','__pycache__','.pytest_cache') for x in p.relative_to(BASE).parts)
             and p.name!='SHA256SUMS')
manifest=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(BASE).as_posix()+'\n' for p in files)
(BASE/'SHA256SUMS').write_text(manifest)
files=sorted(files+[BASE/'SHA256SUMS'])
out=BASE/'dist'/('swan-lidar-'+VERSION+'.tar.gz');out.parent.mkdir(exist_ok=True)
with out.open('wb') as raw, gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='') as zipped, tarfile.open(fileobj=zipped,mode='w|') as t:
    for p in files:
        info=tarfile.TarInfo('swan-lidar-'+VERSION+'/'+p.relative_to(BASE).as_posix())
        data=p.read_bytes();info.size=len(data);info.mode=0o644;info.mtime=0
        t.addfile(info,io.BytesIO(data))
(out.parent/(out.name+'.sha256')).write_text(hashlib.sha256(out.read_bytes()).hexdigest()+'  '+out.name+'\n')
print(out)
