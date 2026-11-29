#!/usr/bin/env python3
"""Strict operator-controlled dependency gate. Never infer approval from CI success."""
import json,sys,hashlib,re,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1];p=json.loads((root/'ci/dependency-approval.json').read_text());lock=root/'server/production/package-lock.json'
if not (p.get('status')=='APPROVED_FOR_DISPOSABLE_TEST_ONLY' and p.get('lifecycleScriptsReviewed') is True and isinstance(p.get('reviewReference'),str) and p['reviewReference'].strip() and isinstance(p.get('lockSHA256'),str) and re.fullmatch('[a-f0-9]{64}',p['lockSHA256']) and isinstance(p.get('postgresImage'),str) and re.fullmatch(r'(?:docker.io/library/)?postgres@sha256:[a-f0-9]{64}',p['postgresImage']) and lock.is_file() and hashlib.sha256(lock.read_bytes()).hexdigest()==p['lockSHA256']):
 sys.exit('HOLD: exact reviewed lock, official image digest and lifecycle review required. No install or database started.')
if len(sys.argv)!=2:sys.exit('Specify new evidence directory')
subprocess.run([sys.executable,str(root/'ci/certify-dependencies.py'),str(root),'--execute-local','--reviewed-lock',str(lock),'--lock-sha256',p['lockSHA256'],'--postgres-image',p['postgresImage'],'--evidence',sys.argv[1]],check=True)
