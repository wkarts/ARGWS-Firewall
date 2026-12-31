#!/usr/bin/env python3
"""Create signed candidate catalog for the already tested Transformer archive."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('artifact', type=Path)
p.add_argument('--key', type=Path, required=True)
p.add_argument('--version', required=True)
p.add_argument('--out', type=Path, required=True)
a=p.parse_args()
if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',a.version):
    p.error('Expected X.Y.Z')
if a.artifact.name not in {f'ARGWS-Firewall-Transformer-{a.version}-dev.tar.gz',f'ARGWS-Firewall-Transformer-{a.version}.tar.gz'}:
    p.error('Unexpected artifact name')
data=a.artifact.read_bytes()
if not 0<len(data)<=64*1024*1024:
    p.error('Unexpected artifact size')
a.out.mkdir(exist_ok=True)
manifest=a.out/'argws-update.json'
signature=a.out/'argws-update.sig'
if manifest.exists() or signature.exists():
    p.error('Output already exists')
release={'schema':1,'kind':'transformer','tag':f'argws-update-v{a.version}-candidate',
         'version':a.version,'profiles':['26.7','26.7.11'],'asset':a.artifact.name,
         'sha256':hashlib.sha256(data).hexdigest(),'size':len(data),
         'expires_utc':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ')}
manifest.write_text(json.dumps(release,indent=2)+'\n')
try:
    subprocess.run(['openssl','dgst','-sha256','-sign',str(a.key),'-out',str(signature),str(manifest)],check=True)
except Exception:
    manifest.unlink(missing_ok=True);signature.unlink(missing_ok=True);raise
