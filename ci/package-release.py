#!/usr/bin/env python3
"""Deterministic UNCERTIFIED release ZIP for future authorized GitHub CI only."""
from pathlib import Path,PurePosixPath
import hashlib,json,sys,zipfile
root=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();assert not out.exists() and not out.is_relative_to(root)
m=json.loads((root/'RELEASE_MANIFEST.json').read_text());assert m['status']=='UNCERTIFIED'
expected={('runtime/'+x['path']):x['sha256'] for x in m['runtime']};expected.update({x['path']:x['sha256'] for x in m['server']});expected['RELEASE_MANIFEST.json']=hashlib.sha256((root/'RELEASE_MANIFEST.json').read_bytes()).hexdigest();sums={line.split('  ',1)[1]:line.split('  ',1)[0] for line in (root/'RELEASE_SHA256SUMS.txt').read_text().splitlines()};assert sums==expected
expected['RELEASE_SHA256SUMS.txt']=hashlib.sha256((root/'RELEASE_SHA256SUMS.txt').read_bytes()).hexdigest();actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()};assert actual==set(expected)
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n,h in sorted(expected.items()):
  p=root/n;assert not p.is_symlink() and p.resolve()==p and not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts;data=p.read_bytes();assert hashlib.sha256(data).hexdigest()==h,n
  i=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));i.create_system=3;i.external_attr=0o100644<<16;i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
with zipfile.ZipFile(out) as z:assert z.testzip() is None and set(z.namelist())==set(expected)
print('UNCERTIFIED archive verified:',len(expected),'files;',hashlib.sha256(out.read_bytes()).hexdigest())
