#!/usr/bin/env python3
"""Offline DOM integration with the real synthetic backend via stdio. No origin/cookie/PWA certification."""
from pathlib import Path
import subprocess, json, re, base64, mimetypes, csv, io, sys
from playwright.sync_api import sync_playwright, expect
root=Path(__file__).resolve().parents[1]
proc=subprocess.Popen(['node',str(root/'integration-tests/browser-service.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
def bridge(q):
    proc.stdin.write(json.dumps(q)+'\n');proc.stdin.flush();r=json.loads(proc.stdout.readline());assert r['ok'],r.get('error');return r['result']
checks=[];errors=[]
def check(name,fn):
    try:fn();checks.append({'name':name,'result':'PASS'});print('PASS',name,flush=True)
    except Exception as e:checks.append({'name':name,'result':'FAIL','detail':str(e)[:800]});print('FAIL',name,str(e)[:200],flush=True)
def eq(a,b):assert a==b,(a,b)
def ok(x):assert x
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=__import__('os').environ.get('JZ_CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},reduced_motion='reduce',service_workers='block');page=ctx.new_page();page.set_default_timeout(5000);page.on('pageerror',lambda e:errors.append(str(e)));page.expose_function('__testBridge',bridge)
    def asset(name):
      p=root/name;return 'data:'+(mimetypes.guess_type(p.name)[0] or 'application/octet-stream')+';base64,'+base64.b64encode(p.read_bytes()).decode()
    html=(root/'index.html').read_text();html=re.sub(r'<script type="module" src="\./app\.js"></script>','',html);html=re.sub(r'<link[^>]+href="\./[^"]+"[^>]*>','',html);html=re.sub(r'src="\./([^\"]+)"',lambda m:'src="'+asset(m[1])+'"',html)
    page.set_content(html,wait_until='domcontentloaded');page.add_style_tag(content=(root/'jackzip.css').read_text());page.add_style_tag(content=re.sub(r"url\('\./([^']+)'\)",lambda m:"url('"+asset(m[1])+"')",(root/'release.css').read_text()));page.add_style_tag(content=(root/'access.css').read_text())
    page.evaluate('''()=>{window.__requests=[];window.__exports=[];window.__copies=[];window.__online=true;window.__time=0;window.__delay=0;const now=Date.now.bind(Date);Date.now=()=>now()+window.__time;Object.defineProperty(navigator,'onLine',{configurable:true,get:()=>window.__online});Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>window.__copies.push(t),readText:async()=>"03076"}});window.fetch=async(path,opts={})=>{if(!String(path).startsWith('/api/v1/'))throw Error('Unexpected endpoint '+path);if(!window.__online)throw Error('offline');window.__requests.push({path:String(path),zips:opts.body&&String(path).includes('/enrichment/')?JSON.parse(opts.body).zips:[]});const r=await window.__testBridge({op:'fetch',path:String(path),method:opts.method,headers:opts.headers,body:opts.body});if(window.__delay&&String(path).includes('/enrichment/'))await new Promise(r=>setTimeout(r,window.__delay));return new Response(JSON.stringify(r.data),{status:r.status})};const original=URL.createObjectURL.bind(URL),blobs=new Map();URL.createObjectURL=x=>{const u=original(x);blobs.set(u,x);return u};const click=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(this.download&&blobs.has(this.href)){blobs.get(this.href).text().then(text=>window.__exports.push(text));return}return click.call(this)};}''')
    order=['request.js','parser.js','commands.js','census.js','location.js','geo-map.js','export.js','motion.js','access.js','protected-data.js','identity-client.js','app.js'];sources={n:(root/n).read_text() for n in order};sources['identity-client.js']="export const verifiedIdentityProof=({role,csrfToken})=>window.__testBridge({op:'proof',role,csrfToken});"
    page.evaluate(r'''async ({sources,order})=>{const urls={};for(const name of order){const code=sources[name].replace(/(from\s+['"])\.\/([^'"]+)(['"])/g,(_,a,b,c)=>a+urls[b]+c);urls[name]=URL.createObjectURL(new Blob([code],{type:'text/javascript'}))}await import(urls['app.js'])}''',{'sources':sources,'order':order});page.locator('#boot').wait_for(state='hidden',timeout=5000)
    def text(sel):return page.locator(sel).inner_text()
    def locked():expect(page.locator('#accessGate')).to_be_visible();expect(page.locator('#appShell')).to_be_hidden()
    def active(role):expect(page.locator('#appShell')).to_be_visible();expect(page.locator('#accessRole')).to_have_text(role)
    def rows():return page.locator('#leaderboard .rank-row').evaluate_all('(els)=>els.map(e=>e.dataset.zip)')
    def run(cmd,src=None):
      if src is not None:page.locator('#sourceInput').fill(src)
      page.locator('#askInput').fill(cmd);page.locator('#runBtn').click();page.wait_for_timeout(150);page.wait_for_function('!document.querySelector("#runBtn").classList.contains("cancel")');page.wait_for_timeout(150)
    def action_count():return page.evaluate('window.__requests.filter(r=>r.path.includes("/enrichment/")).length')
    def count(arr):return page.evaluate('window.'+arr+'.length')
    def export(sel):
      n=count('__exports');page.locator(sel).click();page.wait_for_function('(n)=>window.__exports.length>n',arg=n);return page.evaluate('window.__exports.at(-1)')
    def login(role):
      if role=='VIP':page.locator('#accessVip').click();page.locator('#accessUsername').fill('FixtureVIP');page.locator('#accessPassword').fill(bridge({'op':'secret'}));page.locator('#accessVipSubmit').click()
      elif role=='ADMIN':page.locator('#accessAdmin').click()
      else:page.locator('#accessGuest').click();page.locator('#accessGuestStart').click()
      active(role)
    def logout():page.locator('#accessAccount').click();locked();page.wait_for_function('!document.querySelector("#accessRetry").disabled')
    def advance(ms):bridge({'op':'advance','ms':ms});page.evaluate('(ms)=>window.__time+=ms',ms);page.wait_for_timeout(1200)
    def online(v):page.evaluate('(v)=>{window.__online=v;window.dispatchEvent(new Event(v?"online":"offline"))}',v)
    check('Fresh anonymous UI locked; shell inert',lambda:(locked(),ok(page.locator('#appShell').evaluate('e=>e.inert'))))
    page.keyboard.press('Escape');check('Escape cannot bypass gate',locked)
    before=action_count();page.evaluate('document.querySelector("#runBtn").dispatchEvent(new MouseEvent("click",{bubbles:true}))');check('Locked synthetic run cannot enrich',lambda:eq(action_count(),before))
    page.locator('#accessGuest').click();check('Selecting Guest does not start trial',lambda:eq(bridge({'op':'trialCount'}),0));page.locator('#accessGuestStart').click();active('GUEST');check('Verified Guest starts one authoritative trial',lambda:(eq(bridge({'op':'trialCount'}),1),ok(re.match(r'00:59:5\d|01:00:00',text('#accessCountdown')))))
    check('Guest role-specific welcome',lambda:ok('Synthetic Guest' in text('#accessWelcome')))
    run('rank all','03076\n10001\n03076\n60634\n99999');check('Canonical ranks, leading zero and missing ACS preserved',lambda:(eq(rows(),['03076','10001']),ok('60634' in text('#unresolvedList')),ok('99999' in text('#unresolvedList'))))
    check('Table and chart agree',lambda:(eq(page.locator('#tableBody tr[data-zip]').count(),2),eq(page.locator('#chartList .chart-row').count(),2)))
    check('Canonical export keeps unresolved and duplicate lineage',lambda:(eq([r['ZIP'] for r in csv.DictReader(io.StringIO(export('#csvBtn')))],['03076','10001','60634','99999']),ok('[2 occurrences]' in export('#txtBtn'))))
    n=count('__copies');page.locator('#copyBtn').click();page.wait_for_function('(n)=>window.__copies.length>n',arg=n);check('Authorized copy generated',lambda:ok('03076' in page.evaluate('window.__copies.at(-1)')))
    page.evaluate('''()=>{window.__fallbackCopies=0;window.__clipboardReject=null;const original=navigator.clipboard.writeText;navigator.clipboard.writeText=()=>new Promise((_,reject)=>window.__clipboardReject=reject);window.__restoreClipboard=()=>navigator.clipboard.writeText=original;document.execCommand=()=>{window.__fallbackCopies++;return true}}''')
    page.locator('#copyBtn').click();page.wait_for_function('window.__clipboardReject!==null');page.locator('#askInput').fill('top 0');page.evaluate('window.__clipboardReject(new Error("synthetic clipboard denial"))');page.wait_for_timeout(150)
    check('SEC-005: clipboard fallback rejects changed command after asynchronous denial',lambda:eq(page.evaluate('window.__fallbackCopies'),0));page.evaluate('window.__restoreClipboard()');page.locator('#askInput').fill('rank all');run('rank all')
    before=action_count();run('top 0');check('Invalid command no lookup and no success',lambda:(eq(action_count(),before),ok('INVALID COMMAND' in text('#resultKicker')),ok(text('#jaxStateText')!='DONE')))
    n=count('__exports');page.evaluate('document.querySelector("#navExport").dispatchEvent(new MouseEvent("click",{bubbles:true}))');page.wait_for_timeout(100);check('Invalid command blocks export event',lambda:eq(count('__exports'),n))
    run('rank all');check('Corrected command reuses canonical rows',lambda:(eq(rows(),['03076','10001']),eq(action_count(),before)))
    page.locator('#stackBtn').click();expect(page.locator('#stackOverlay')).to_be_visible();online(False);check('Offline closes STACK and locks workspace',lambda:(locked(),expect(page.locator('#stackOverlay')).to_be_hidden(),ok(page.locator('#appShell').evaluate('e=>e.inert'))))
    n=count('__exports');page.evaluate('document.querySelector("#csvBtn").dispatchEvent(new MouseEvent("click",{bubbles:true}))');check('Locked export event produces no download',lambda:eq(count('__exports'),n));online(True);active('GUEST');check('Same-account recovery preserves source and canonical rows',lambda:(eq(page.locator('#sourceInput').input_value(),'03076\n10001\n03076\n60634\n99999'),eq(rows(),['03076','10001'])))
    # Actual backend time and local display clock advanced only in harness.
    advance(2700100);check('15-minute warning',lambda:ok('15 minutes' in text('#accessWarning')));advance(600000);check('5-minute warning',lambda:ok('5 minutes' in text('#accessWarning')));advance(240000);check('1-minute warning',lambda:ok('1 minute' in text('#accessWarning')))
    page.locator('[data-dossier="03076"]').click();expect(page.locator('#dossierDialog')).to_be_visible();advance(60000);check('Expiry closes dossier, locks and hides result data',lambda:(locked(),expect(page.locator('#dossierDialog')).to_be_hidden()));
    page.locator('#accessGuest').click();page.locator('#accessGuestStart').click();page.wait_for_function('document.querySelector("#accessStatus").textContent.includes("COMPLETE")');check('Expired Guest cannot restart',lambda:(locked(),eq(bridge({'op':'trialCount'}),1)))
    login('VIP');check('Different identity receives no prior source or results',lambda:(eq(page.locator('#sourceInput').input_value(),''),eq(rows(),[]),ok('UNLIMITED' in text('#accessCountdown'))));check('VIP styling derives from authoritative role',lambda:ok(page.locator('html').evaluate('e=>e.classList.contains("vip-mode")')))
    check('SEC-006A: cross-identity transition clears stale dossier heading',lambda:ok('03076' not in page.locator('#dossierTitle').text_content()));check('SEC-006B: accepted VIP login clears identifier field',lambda:eq(page.locator('#accessUsername').input_value(),''))
    run('rank all','03076\n10001');check('VIP retains same intelligence',lambda:eq(rows(),['03076','10001']));logout();login('ADMIN');check('ADMIN server role has no trial and no VIP styling',lambda:(ok('UNLIMITED' in text('#accessCountdown')),ok(not page.locator('html').evaluate('e=>e.classList.contains("vip-mode")')),eq(page.locator('#sourceInput').input_value(),'')))
    # In-flight client generation guard despite fixture transport ignoring AbortSignal.
    page.evaluate('window.__delay=700');page.locator('#sourceInput').fill('03076');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();page.wait_for_function('document.querySelector("#runBtn").classList.contains("cancel")');page.wait_for_timeout(100);online(False);page.wait_for_timeout(900);check('Late lookup cannot signal DONE or render after lock',lambda:(locked(),ok(page.locator('#jaxStateText').text_content()!='DONE')));page.evaluate('window.__delay=0');online(True);active('ADMIN')
    for width in [320,360,375,390,393,414,430,768,1440]:
      page.set_viewport_size({'width':width,'height':844});check('Active workspace overflow '+str(width),lambda:ok(page.evaluate('document.documentElement.scrollWidth<=innerWidth')))
    logout()
    for width in [320,360,375,390,393,414,430,768,1440]:
      page.set_viewport_size({'width':width,'height':844});check('Locked gate overflow '+str(width),lambda:ok(page.evaluate('document.documentElement.scrollWidth<=innerWidth')))
    check('No uncaught application errors',lambda:eq(errors,[]));check('Only same-origin protected API requests',lambda:ok(page.evaluate('window.__requests.every(r=>r.path.startsWith("/api/v1/"))')));b.close()
finally:
 proc.stdin.close();proc.wait(timeout=10);out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'integration-tests/browser-evidence.json';out.write_text(json.dumps({'scope':'Offline Chromium DOM + real local synthetic service via test-only bridge; cookie jar simulated, no origin/PWA/native download certification','checks':checks,'errors':errors},indent=2));print('TOTAL',len(checks),'PASS',sum(x['result']=='PASS' for x in checks),flush=True)

if any(x["result"]=="FAIL" for x in checks):sys.exit(1)
