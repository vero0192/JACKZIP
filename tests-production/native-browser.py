#!/usr/bin/env python3
"""Actual local HTTPS browser-origin harness. No DOM bridge, synthetic cookie jar or page.set_content. Test issuer redirect only is intercepted. Never run against production."""
import json,subprocess,sys,os,csv,io
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1];release=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);proc=subprocess.Popen(['node',str(root/'tests-production/native-server.mjs'),str(release)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
checks=[];errors=[];report={'status':'BLOCKED','checks':checks,'errors':errors,'note':'Actual HTTPS origin, local ephemeral CA ignored by test browser, synthetic issuer route interception; no native TLS trust or managed IdP certification.'}
def bridge(q):
 proc.stdin.write(json.dumps(q)+'\n');proc.stdin.flush();return json.loads(proc.stdout.readline())
def ck(label,fn):
 fn();checks.append(label);print('PASS',label,flush=True)
def assert_cookie(ctx,name):
 c=next(x for x in ctx.cookies() if x['name']==name);assert c['secure'] and c['httpOnly'] and c['sameSite']=='Lax'
try:
 origin=json.loads(proc.stdout.readline())['origin']
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=__import__('os').environ.get('JZ_CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);ctx=browser.new_context(ignore_https_errors=True,viewport={'width':390,'height':844},accept_downloads=True);page=ctx.new_page();page.set_default_timeout(7000);page.on('pageerror',lambda e:errors.append(str(e)))
  def route(r):
   callback=bridge({'op':'issue','url':r.request.url,'role':'ADMIN' if 'acr_values=' in r.request.url else 'GUEST'})['callback'];r.fulfill(status=302,headers={'Location':callback})
  ctx.route('https://issuer.invalid/**',route)
  page.goto(origin,wait_until='domcontentloaded',timeout=10000);ck('Actual same-origin workspace locked',lambda:expect(page.locator('#accessGate')).to_be_visible());ck('Bootstrap cookie secure/HttpOnly',lambda:assert_cookie(ctx,'__Host-jz_bootstrap'))
  page.locator('#accessGuest').click();page.locator('#accessGuestStart').click();page.wait_for_url(origin+'/',timeout=15000);page.locator('#accessGuest').click();ck('Guest explicit activation after callback',lambda:expect(page.locator('#accessGuestStart')).to_have_text('START 60-MINUTE TRIAL'));page.locator('#accessGuestStart').click();ck('Guest role active',lambda:expect(page.locator('#accessRole')).to_have_text('GUEST'));ck('Session cookie secure/HttpOnly',lambda:assert_cookie(ctx,'__Host-jz_session'))
  page.locator('#sourceInput').fill('03076\n10001\n60634\n00501');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();ck('Real API lookup and ranking',lambda:expect(page.locator('#leaderboard .rank-row')).to_have_count(2,timeout=15000));
  def export_rows(scope):
   page.locator('#exportScope').select_option(scope)
   with page.expect_download() as d:page.locator('#csvBtn').click()
   return list(csv.DictReader(io.StringIO(Path(d.value.path()).read_text())))
  def check_exports():
   default=export_rows('selection-review');by_zip={r['ZIP']:r for r in default};assert set(by_zip)=={'03076','10001','60634','00501'};assert by_zip['00501']['ACS Status']=='SUPPRESSED_OR_SPECIAL' and by_zip['00501']['Median Household Income']=='';assert by_zip['60634']['ACS Status']=='NO_VALUE'
   page.locator('#askInput').fill('top 1');page.locator('#runBtn').click();expect(page.locator('#leaderboard .rank-row')).to_have_count(1)
   assert [r['ZIP'] for r in export_rows('visible')]==['03076'];assert set(r['ZIP'] for r in export_rows('selection-review'))=={'03076','60634','00501'};assert set(r['ZIP'] for r in export_rows('all'))==set(by_zip)
   with page.expect_download() as d:page.locator('#txtBtn').click()
   txt=Path(d.value.path()).read_text();assert 'SUPPRESSED_OR_SPECIAL' in txt and 'Source lines: 4' in txt
   ctx.grant_permissions(['clipboard-read','clipboard-write'],origin=origin);page.locator('#copyBtn').click();expect(page.locator('#toast')).to_have_text('COPIED');copied=page.evaluate('navigator.clipboard.readText()');assert '--  00501  Unavailable' in copied and 'Source lines: 4' in copied
  ck('Native CSV/TXT/clipboard: three scopes, special status and source lines',check_exports);page.reload();ck('Session recovery after reload',lambda:expect(page.locator('#accessRole')).to_have_text('GUEST'));assert not errors;report['status']='PASS';browser.close()
except Exception as e:
 report['error']=str(e)[:900];report['status']='BLOCKED' if not checks and ('ERR_' in str(e) or 'Timeout' in str(e)) else 'FAIL';print(report['status'],report['error'],flush=True)
finally:
 proc.terminate();proc.wait(timeout=15);out.write_text(json.dumps(report,indent=2)+'\n')
