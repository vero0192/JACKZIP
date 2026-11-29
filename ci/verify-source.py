#!/usr/bin/env python3
"""Verify consolidated source bytes; approval and reviewed dependency lock are separate gates."""
from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parents[1];m=json.loads((root/'ci/source-inventory.json').read_text())
for row in m['files']:
 p=root/row['path'];assert p.is_file() and not p.is_symlink() and p.resolve()==p and p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],row['path']
print('PASS: verified',len(m['files']),'immutable source paths; review approval and production lock separately')
