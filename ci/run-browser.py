#!/usr/bin/env python3
"""Execute existing browser harnesses; missing, failed or blocked reports fail CI."""
import argparse,json,os,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--release',type=Path);p.add_argument('--suite',choices=['offline','native','all'],default='all');a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
if not os.environ.get('JZ_CHROMIUM_PATH'):
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  bundled=Path(pw.chromium.executable_path)
 os.environ['JZ_CHROMIUM_PATH']=str(bundled if bundled.is_file() else Path('/usr/bin/chromium'))
assert Path(os.environ['JZ_CHROMIUM_PATH']).is_file(),'Chromium unavailable'
suites=[('integration-tests/browser-access.py',46),('integration-tests/browser-prior.py',73),('audit-tests/browser-security.py',49),('motion-tests/browser-motion.py',16),('visual-tests/browser-visual.py',88),('cert-tests/browser-cert.py',19)]
results=[]
if a.suite in ('offline','all'):
 for script,count in suites:
  stem=Path(script).stem; report=out/(stem+'.json');cmd=[sys.executable,script,str(report)]
  if stem in ('browser-visual','browser-cert'):cmd.append(str(out/(stem+'-screenshots')))
  with (out/(stem+'.log')).open('w') as f:r=subprocess.run(cmd,cwd=root,stdout=f,stderr=subprocess.STDOUT,timeout=300)
  j=json.loads(report.read_text()) if report.exists() else {};checks=j.get('checks',[]);ok=r.returncode==0 and len(checks)==count and all(c.get('result')=='PASS' for c in checks) and not j.get('errors',[])
  results.append({'suite':stem,'pass':ok,'checks':len(checks),'expected':count});print(results[-1],flush=True)
if a.suite in ('native','all'):
 if not a.release:raise SystemExit('--release is required for native browser testing')
 report=out/'native-browser.json'
 with (out/'native-browser.log').open('w') as f:r=subprocess.run([sys.executable,'tests-production/native-browser.py',str(a.release.resolve()),str(report)],cwd=root,stdout=f,stderr=subprocess.STDOUT,timeout=180)
 j=json.loads(report.read_text()) if report.exists() else {};ok=r.returncode==0 and j.get('status')=='PASS' and len(j.get('checks',[]))==8 and not j.get('errors',[])
 results.append({'suite':'native-origin','pass':ok,'status':j.get('status','MISSING'),'checks':len(j.get('checks',[])),'expected':8});print(results[-1],flush=True)
(out/'summary.json').write_text(json.dumps(results,indent=2)+'\n');sys.exit(0 if results and all(x['pass'] for x in results) else 1)
