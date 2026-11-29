#!/usr/bin/env python3
"""Disposable dependency certification only. Default is read-only preflight.
No cloud calls; no production configuration accepted. Run on trusted Linux host.
"""
import argparse, hashlib, json, os, pathlib, re, secrets, shutil, subprocess, tempfile, time
if not __debug__: raise SystemExit("Do not run under Python optimization (-O)")
P=pathlib.Path
H=P(__file__).resolve().parent
ap=argparse.ArgumentParser(__doc__)
ap.add_argument('candidate',type=P); ap.add_argument('--execute-local',action='store_true')
ap.add_argument('--reviewed-lock',type=P); ap.add_argument('--lock-sha256'); ap.add_argument('--postgres-image'); ap.add_argument('--evidence',type=P)
a=ap.parse_args(); root=a.candidate.resolve(); sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((H/'source-inventory.json').read_text()); rows=m['files']
for r in rows:
    p=root/r['path']; assert p.is_file() and not p.is_symlink() and p.stat().st_size==r['bytes'] and sha(p)==r['sha256'], 'Candidate mismatch: '+r['path']
print('PASS: verified',len(rows),'candidate paths')
for tool in ('node','npm','docker','git','openssl','python3'):
    print(tool,shutil.which(tool) or 'MISSING')
if not a.execute_local:
    print('READ-ONLY PREFLIGHT; no install, image pull, database or service started'); raise SystemExit(0)
assert a.reviewed_lock and a.lock_sha256 and a.postgres_image and a.evidence, 'Explicit reviewed lock, digest, pinned image and evidence directory required'
assert re.fullmatch(r'[a-f0-9]{64}',a.lock_sha256) and sha(a.reviewed_lock)==a.lock_sha256,'Lock digest mismatch'
assert re.fullmatch(r'(?:docker.io/library/)?postgres@sha256:[a-f0-9]{64}',a.postgres_image),'Use reviewed official Postgres digest'
assert all(shutil.which(t) for t in ('node','npm','docker','openssl')),'Missing tools'
# Use only the local default Unix daemon. Refuse inherited remote contexts.
assert not os.environ.get('DOCKER_HOST') and not os.environ.get('DOCKER_CONTEXT'),'Remote/overridden Docker contexts not accepted'
ctx=json.loads(subprocess.check_output(['docker','context','inspect','default'],text=True))[0]
assert ctx['Endpoints']['docker']['Host']=='unix:///var/run/docker.sock','Use local Linux Docker only'
assert subprocess.check_output(['docker','context','show'],text=True).strip()=='default','Switch to local default context before execution'
lock=json.loads(a.reviewed_lock.read_text()); pkg=json.loads((root/'server/production/package.json').read_text())
assert lock['packages']['']['dependencies']==pkg['dependencies'],'Lock root mismatch'
for n,v in pkg['dependencies'].items(): assert lock['packages']['node_modules/'+n]['version']==v,'Pin mismatch: '+n
for path,r in lock['packages'].items():
    if path: assert r.get('resolved','').startswith('https://registry.npmjs.org/') and r.get('integrity','').startswith('sha512-'),'Unexpected package source: '+path
out=a.evidence.resolve();out.mkdir(mode=0o700,parents=False,exist_ok=False)
# No cloud credentials, inherited npm tokens, DSNs or production flags enter child processes.
env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','TMPDIR','SYSTEMROOT') if k in os.environ}
name='jackzip-cert-'+secrets.token_hex(8); password=secrets.token_hex(32); cid=None
with tempfile.TemporaryDirectory(prefix='jackzip-deps-') as tmp:
    t=P(tmp); w=t/'candidate'; w.mkdir(); env['HOME']=str(t/'home'); P(env['HOME']).mkdir(); env['npm_config_cache']=str(t/'npm-cache'); env['npm_config_registry']='https://registry.npmjs.org/'
    # Copy only the verified source inventory; do not copy credentials, node_modules or unrelated files.
    for r in rows:
        dest=w/r['path'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/r['path'],dest)
    shutil.copyfile(a.reviewed_lock,w/'server/production/package-lock.json')
    def run(cmd,cwd=w,label=None,e=env):
        r=subprocess.run(cmd,cwd=cwd,env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        log=r.stdout.replace(password,'[REDACTED]')
        if label:(out/(label+'.log')).write_text(log)
        if r.returncode: raise RuntimeError((label or cmd[0])+' failed; inspect local evidence before continuing')
        return log
    try:
        # Requires separately reviewed lifecycle scripts; do not use audit fix or change versions automatically.
        run(['node','--version'],label='node-version');run(['npm','--version'],label='npm-version')
        dep=w/'server/production'; run(['npm','ci','--no-fund','--no-audit'],cwd=dep,label='dependency-install')
        run(['npm','audit','--audit-level=high','--json'],cwd=dep,label='dependency-audit')
        run(['npm','ls','--all','--json'],cwd=dep,label='dependency-tree')
        run(['npm','sbom','--sbom-format=cyclonedx'],cwd=dep,label='dependency-sbom')
        assert sha(dep/'package-lock.json')==a.lock_sha256,'Lock changed during install'
        run(['docker','pull',a.postgres_image],label='postgres-pull'); run(['docker','image','inspect',a.postgres_image],label='postgres-image')
        # Synthetic password, local loopback ephemeral port, no persistent volume.
        e={**env,'POSTGRES_PASSWORD':password,'POSTGRES_DB':'jackzip_jz_test','POSTGRES_USER':'jackzip_fixture'}
        cid=run(['docker','run','--pull=never','--detach','--rm','--name',name,'--publish','127.0.0.1::5432','--env','POSTGRES_PASSWORD','--env','POSTGRES_DB','--env','POSTGRES_USER',a.postgres_image],e=e).strip()
        assert re.fullmatch('[a-f0-9]{64}',cid),'Unexpected container ID'
        for _ in range(60):
            r=subprocess.run(['docker','exec',cid,'pg_isready','-h','127.0.0.1','-U','jackzip_fixture','-d','jackzip_jz_test'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if r.returncode==0:break
            time.sleep(1)
        else:raise RuntimeError('Disposable database not ready')
        port=run(['docker','port',cid,'5432/tcp']).strip();assert re.fullmatch(r'127\.0\.0\.1:[0-9]+',port),'Unexpected non-loopback publication'
        e={**env,'JZ_TEST_PG_DSN':f'postgresql://jackzip_fixture:{password}@{port}/jackzip_jz_test','JZ_TEST_PG_CONFIRM_EMPTY':'yes'}
        tap=run(['node','--test','tests-production/dependencies.test.mjs'],label='dependencies',e=e)
        for pat in (r'^# tests 3$',r'^# pass 3$',r'^# fail 0$',r'^# skipped 0$'):assert re.search(pat,tap,re.M),'Dependency suite incomplete; HOLD'
        run(['bash','ci/run-node.sh'],label='all-node-regressions')
        release=t/'release-a';release2=t/'release-b'
        run(['node','scripts/build-production.mjs',str(release)],label='build-a');run(['node','scripts/build-production.mjs',str(release2)],label='build-b')
        files=lambda d:{str(p.relative_to(d)):sha(p) for p in d.rglob('*') if p.is_file()}
        assert files(release)==files(release2),'Non-reproducible build'
        assert json.loads((release/'RELEASE_MANIFEST.json').read_text())['status']=='UNCERTIFIED'
        run(['node','--test','tests-production/local.test.mjs','tests-production/https.test.mjs'],label='production-local',e={**env,'JZ_TEST_RELEASE':str(release)})
        shutil.copyfile(dep/'package-lock.json',out/'package-lock.json');shutil.copyfile(release/'RELEASE_MANIFEST.json',out/'RELEASE_MANIFEST.json');shutil.copyfile(release/'RELEASE_SHA256SUMS.txt',out/'RELEASE_SHA256SUMS.txt')
        print('Dependency tests passed; still UNCERTIFIED. Review logs, licenses, SBOM and staging gates.')
    finally:
        # Remove only our named local disposable container and anonymous data volume.
        subprocess.run(['docker','rm','-f','-v',name],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
