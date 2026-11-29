#!/usr/bin/env python3
"""Offline DOM integration with the real synthetic backend via stdio. No origin/cookie/PWA certification."""
from pathlib import Path
import subprocess, json, re, base64, mimetypes, csv, io, sys
from playwright.sync_api import sync_playwright, expect
root=Path(__file__).resolve().parents[1]
proc=subprocess.Popen(['node',str(root/'integration-tests/browser-service.mjs'),'--prior'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
def bridge(q):
    proc.stdin.write(json.dumps(q)+'\n');proc.stdin.flush();r=json.loads(proc.stdout.readline());assert r['ok'],r.get('error');return r['result']
checks=[];errors=[]
page_errors=errors
def check(name,fn,kind="regression"):
    try:fn();checks.append({'name':name,'result':'PASS'});print('PASS',name,flush=True)
    except Exception as e:checks.append({'name':name,'result':'FAIL','detail':str(e)[:800]});print('FAIL',name,str(e)[:200],flush=True)
def eq(a,b):assert a==b,(a,b)
def ok(x):assert x
def require(x,msg):assert x,msg
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=__import__('os').environ.get('JZ_CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);ctx=b.new_context(viewport={'width':1440,'height':1000},reduced_motion='no-preference',service_workers='block');page=ctx.new_page();page.set_default_timeout(5000);page.on('pageerror',lambda e:errors.append(str(e)));page.expose_function('__testBridge',bridge)
    def asset(name):
      p=root/name;return 'data:'+(mimetypes.guess_type(p.name)[0] or 'application/octet-stream')+';base64,'+base64.b64encode(p.read_bytes()).decode()
    html=(root/'index.html').read_text();html=re.sub(r'<script type="module" src="\./app\.js"></script>','',html);html=re.sub(r'<link[^>]+href="\./[^"]+"[^>]*>','',html);html=re.sub(r'src="\./([^\"]+)"',lambda m:'src="'+asset(m[1])+'"',html)
    page.set_content(html,wait_until='domcontentloaded');page.add_style_tag(content=(root/'jackzip.css').read_text());page.add_style_tag(content=re.sub(r"url\('\./([^']+)'\)",lambda m:"url('"+asset(m[1])+"')",(root/'release.css').read_text()));page.add_style_tag(content=(root/'access.css').read_text())
    page.evaluate('''()=>{window.__requests=[];window.__exports=[];window.__copies=[];window.__online=true;window.__time=0;window.__delay=0;window.__failZip=[];const now=Date.now.bind(Date);Date.now=()=>now()+window.__time;Object.defineProperty(navigator,'onLine',{configurable:true,get:()=>window.__online});Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>window.__copies.push(t),readText:async()=>"03076"}});window.fetch=async(path,opts={})=>{if(!String(path).startsWith('/api/v1/'))throw Error('Unexpected endpoint '+path);if(!window.__online)throw Error('offline');window.__requests.push({path:String(path),zips:opts.body&&String(path).includes('/enrichment/')?JSON.parse(opts.body).zips:[]});const r=await window.__testBridge({op:'fetch',path:String(path),method:opts.method,headers:opts.headers,body:opts.body,failZips:window.__failZip});if(window.__delay&&String(path).includes('/enrichment/'))await new Promise(r=>setTimeout(r,window.__delay));return new Response(JSON.stringify(r.data),{status:r.status})};const original=URL.createObjectURL.bind(URL),blobs=new Map();URL.createObjectURL=x=>{const u=original(x);blobs.set(u,x);return u};const click=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(this.download&&blobs.has(this.href)){blobs.get(this.href).text().then(text=>window.__exports.push({name:this.download,text}));return}return click.call(this)};}''')
    order=['request.js','parser.js','commands.js','census.js','location.js','geo-map.js','export.js','motion.js','access.js','protected-data.js','identity-client.js','app.js'];sources={n:(root/n).read_text() for n in order};sources['identity-client.js']="export const verifiedIdentityProof=({role,csrfToken})=>window.__testBridge({op:'proof',role,csrfToken});"
    page.evaluate(r'''async ({sources,order})=>{const urls={};for(const name of order){const code=sources[name].replace(/(from\s+['"])\.\/([^'"]+)(['"])/g,(_,a,b,c)=>a+urls[b]+c);urls[name]=URL.createObjectURL(new Blob([code],{type:'text/javascript'}))}window.__modules=urls;await import(urls['app.js'])}''',{'sources':sources,'order':order});page.locator('#boot').wait_for(state='hidden',timeout=5000)
    page.locator('#accessVip').click();page.locator('#accessUsername').fill('FixtureVIP');page.locator('#accessPassword').fill(bridge({'op':'secret'}));page.locator('#accessVipSubmit').click();expect(page.locator('#appShell')).to_be_visible();expect(page.locator('#accessRole')).to_have_text('VIP')
    def reqs():return page.evaluate('window.__requests.filter(r=>r.path.includes("/enrichment/"))')
    def capture(sel):
     n=page.evaluate('window.__exports.length');page.locator(sel).click();page.wait_for_function('(n)=>window.__exports.length>n',arg=n);return page.evaluate('window.__exports.at(-1).text')
    def text(sel):return page.locator(sel).inner_text()
    def rows():return page.locator('#leaderboard .rank-row').evaluate_all('(els)=>els.map(e=>e.dataset.zip)')
    def table():return page.locator('#tableBody tr[data-zip]').evaluate_all('(els)=>els.map(e=>e.dataset.zip)')
    def chart():return page.locator('#chartList [data-chart-dossier]').evaluate_all('(els)=>els.map(e=>e.dataset.chartDossier)')
    def run(cmd,src=None):
     if src is not None:page.locator('#sourceInput').fill(src)
     page.locator('#askInput').fill(cmd);page.locator('#runBtn').click();page.wait_for_timeout(100);page.wait_for_function('!document.querySelector("#runBtn").classList.contains("cancel")');page.wait_for_timeout(100)
    def get_csv():return list(csv.DictReader(io.StringIO(capture('#csvBtn'))))
    def get_txt():return capture('#txtBtn')
    def phase():return page.locator('#jaxStage').get_attribute('data-motion-phase')
    def settled():return page.locator('#jaxStage').get_attribute('data-acs-settled')
    def waitphase(p):page.wait_for_function('(p)=>document.querySelector("#jaxStage").dataset.motionPhase===p',arg=p)
    def motioncount():return page.evaluate('document.getAnimations().filter(a=>a.playState==="running").length')
    check('Verified workspace begins idle',lambda:eq(phase(),'idle'))
    page.evaluate('window.__delay=400');page.locator('#sourceInput').fill('03076\n10001');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();waitphase('postal')
    check('Postal stage does not claim ACS settlement',lambda:eq(settled(),'0'))
    waitphase('acs');check('Actual ACS request precedes settlement',lambda:eq(settled(),'0'))
    waitphase('ready');check('Ready after actual canonical commit',lambda:(eq(settled(),'1'),eq(rows(),['03076','10001']),require('$' in text('#heroIncome'),'missing final value')))
    page.mouse.move(1,1);page.wait_for_function('document.getAnimations().every(a=>a.playState!=="running")',timeout=1500);check('Terminal finite effects settle after pointer leaves interactive row',lambda:eq(motioncount(),0))
    before=len(reqs());run('lowest');check('Cached command uses selection state without provider requests',lambda:(eq(phase(),'selection'),eq(len(reqs()),before),eq(rows(),['10001'])))
    run('top 0');check('Invalid command ends in error without lookup',lambda:(eq(phase(),'error'),eq(len(reqs()),before),eq(rows(),[])))
    run('above 999999999');check('Valid empty selection has no success state',lambda:(eq(phase(),'empty'),eq(rows(),[]),require(text('#jaxStateText')!='DONE','false success')))
    page.evaluate('window.__delay=0;window.__failZip=["10198"]');run('rank all','03076\n10198');check('Partial result has distinct state and real failure warning',lambda:(eq(phase(),'partial'),require('PARTIAL' in text('#flowLive'),'partial missing'),require(text('#jaxStateText')!='DONE','false success')))
    page.evaluate('window.__failZip=[];window.__delay=600');page.locator('#sourceInput').fill('10001');page.locator('#runBtn').click();waitphase('postal');page.locator('#runBtn').click();waitphase('canceled');page.wait_for_timeout(850)
    check('Canceled delayed result cannot resurrect motion',lambda:(eq(phase(),'canceled'),eq(settled(),'0'),eq(motioncount(),0)))
    page.evaluate('window.__delay=0');run('rank all','03076');check('New run succeeds after cancel',lambda:eq(phase(),'ready'))
    page.emulate_media(reduced_motion='reduce');page.wait_for_timeout(50);check('OS reduced motion disables animations',lambda:eq(motioncount(),0))
    run('rank all','10001');check('Reduced motion keeps actual result semantics',lambda:(eq(phase(),'ready'),eq(rows(),['10001']),eq(motioncount(),0)))
    page.emulate_media(reduced_motion='no-preference');page.locator('#motionBtn').click();run('rank all','03076');check('FX off preserves results without animation',lambda:(eq(phase(),'ready'),eq(rows(),['03076']),eq(motioncount(),0)))
    page.evaluate('window.__online=false;window.dispatchEvent(new Event("offline"))');check('Offline lock clears diagnostics and owned effects',lambda:(expect(page.locator('#appShell')).to_be_hidden(),eq(settled(),'0'),eq(phase(),'idle'),eq(motioncount(),0)))
    check('No uncaught application errors',lambda:eq(errors,[]))
    ctx.close();b.close()
finally:
 proc.stdin.close();proc.wait(timeout=10);out=Path(sys.argv[1]);out.write_text(json.dumps({'scope':'Phase 005B actual offline DOM, real local synthetic service','checks':checks,'errors':errors},indent=2));print('TOTAL',len(checks),'PASS',sum(x['result']=='PASS' for x in checks),flush=True)
if any(x['result']=='FAIL' for x in checks):sys.exit(1)
