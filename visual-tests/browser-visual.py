#!/usr/bin/env python3
"""Phase 005C offline Chromium visual and semantic acceptance, synthetic backend only."""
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
    b=pw.chromium.launch(executable_path=__import__('os').environ.get('JZ_CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},reduced_motion='no-preference',service_workers='block');page=ctx.new_page();page.set_default_timeout(5000);page.on('pageerror',lambda e:errors.append(str(e)));page.expose_function('__testBridge',bridge)
    def asset(name):
      p=root/name;return 'data:'+(mimetypes.guess_type(p.name)[0] or 'application/octet-stream')+';base64,'+base64.b64encode(p.read_bytes()).decode()
    html=(root/'index.html').read_text();html=re.sub(r'<script type="module" src="\./app\.js"></script>','',html);html=re.sub(r'<link[^>]+href="\./[^"]+"[^>]*>','',html);html=re.sub(r'src="\./([^\"]+)"',lambda m:'src="'+asset(m[1])+'"',html)
    page.set_content(html,wait_until='domcontentloaded');page.add_style_tag(content=(root/'jackzip.css').read_text());page.add_style_tag(content=re.sub(r"url\('\./([^']+)'\)",lambda m:"url('"+asset(m[1])+"')",(root/'release.css').read_text()));page.add_style_tag(content=(root/'access.css').read_text())
    page.evaluate('''()=>{window.__requests=[];window.__exports=[];window.__copies=[];window.__online=true;window.__time=0;window.__delay=0;window.__failZip=[];const now=Date.now.bind(Date);Date.now=()=>now()+window.__time;Object.defineProperty(navigator,'onLine',{configurable:true,get:()=>window.__online});Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>window.__copies.push(t),readText:async()=>"03076"}});window.fetch=async(path,opts={})=>{if(!String(path).startsWith('/api/v1/'))throw Error('Unexpected endpoint '+path);if(!window.__online)throw Error('offline');window.__requests.push({path:String(path),zips:opts.body&&String(path).includes('/enrichment/')?JSON.parse(opts.body).zips:[]});const r=await window.__testBridge({op:'fetch',path:String(path),method:opts.method,headers:opts.headers,body:opts.body,failZips:window.__failZip});if(window.__delay&&String(path).includes('/enrichment/'))await new Promise(r=>setTimeout(r,window.__delay));return new Response(JSON.stringify(r.data),{status:r.status})};const original=URL.createObjectURL.bind(URL),blobs=new Map();URL.createObjectURL=x=>{const u=original(x);blobs.set(u,x);return u};const click=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(this.download&&blobs.has(this.href)){blobs.get(this.href).text().then(text=>window.__exports.push({name:this.download,text}));return}return click.call(this)};}''')
    page.evaluate('''()=>{window.__fxStarts=[];const real=Element.prototype.animate;Element.prototype.animate=function(frames,opts){window.__fxStarts.push({target:this.id||String(this.className),role:document.documentElement.dataset.role||null,duration:opts?.duration||0});return real.call(this,frames,opts)}}''')
    order=['request.js','parser.js','commands.js','census.js','location.js','geo-map.js','export.js','motion.js','access.js','protected-data.js','identity-client.js','app.js'];sources={n:(root/n).read_text() for n in order};sources['identity-client.js']="export const verifiedIdentityProof=({role,csrfToken})=>window.__testBridge({op:'proof',role,csrfToken});"
    page.evaluate(r'''async ({sources,order})=>{const urls={};for(const name of order){const code=sources[name].replace(/(from\s+['"])\.\/([^'"]+)(['"])/g,(_,a,b,c)=>a+urls[b]+c);urls[name]=URL.createObjectURL(new Blob([code],{type:'text/javascript'}))}window.__modules=urls;await import(urls['app.js'])}''',{'sources':sources,'order':order});page.locator('#boot').wait_for(state='hidden',timeout=5000)
    shotdir=Path(sys.argv[2]);shotdir.mkdir(parents=True,exist_ok=True);metrics={}
    widths=[320,360,375,390,393,414,430,768,820,1024,1280,1440,1728,1920]
    def text(sel):return page.locator(sel).inner_text()
    def phase():return page.locator('#jaxStage').get_attribute('data-motion-phase')
    def waitphase(p):page.wait_for_function('(p)=>document.querySelector("#jaxStage").dataset.motionPhase===p',arg=p)
    def shots(name):page.screenshot(path=str(shotdir/name),animations='allow')
    def locked():expect(page.locator('#accessGate')).to_be_visible();expect(page.locator('#appShell')).to_be_hidden()
    def active(role):expect(page.locator('#appShell')).to_be_visible();expect(page.locator('#accessRole')).to_have_text(role)
    def fx(target):return page.evaluate('(target)=>window.__fxStarts.filter(e=>e.target===target)',target)
    def reqs():return page.evaluate('window.__requests.filter(r=>r.path.includes("/enrichment/"))')
    def overflow():return page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    def idle():page.mouse.move(1,1);page.wait_for_function('document.getAnimations().every(a=>a.playState!=="running")',timeout=2000)
    def login(role):
      if role=='VIP':page.locator('#accessVip').click();page.locator('#accessUsername').fill('FixtureVIP');page.locator('#accessPassword').fill(bridge({'op':'secret'}));page.locator('#accessVipSubmit').click()
      elif role=='ADMIN':page.locator('#accessAdmin').click()
      else:page.locator('#accessGuest').click();page.locator('#accessGuestStart').click()
      active(role)
    def logout():page.locator('#accessAccount').click();locked();page.wait_for_function('!document.querySelector("#accessRetry").disabled')
    def run(cmd,src=None):
      if src is not None:page.locator('#sourceInput').fill(src)
      page.locator('#askInput').fill(cmd);page.locator('#runBtn').click();page.wait_for_timeout(130);page.wait_for_function('!document.querySelector("#runBtn").classList.contains("cancel")');page.wait_for_timeout(100)
    def rolecheck(role,color):
      before=len(fx('accessSession'));login(role);page.wait_for_timeout(300)
      check(role+' verified welcome exactly once',lambda:(eq(len(fx('accessSession')),before+1),eq(fx('accessSession')[-1]['role'],role)))
      check(role+' recognition palette',lambda:eq(page.locator('#accessSession').evaluate('e=>getComputedStyle(e).getPropertyValue("--recognition").trim().toLowerCase()'),color))
      page.wait_for_timeout(1100);check(role+' ticks do not replay entrance',lambda:eq(len(fx('accessSession')),before+1))
    locked();check('Initial workspace locked, no welcome animation',lambda:eq(fx('accessSession'),[]))
    page.set_viewport_size({'width':390,'height':844});shots('01-access-mobile.png')
    for w in widths:
      page.set_viewport_size({'width':w,'height':900});check('Gate overflow '+str(w),lambda:ok(overflow()))
    page.set_viewport_size({'width':390,'height':844});rolecheck('ADMIN','#7fe7ff');check('Login focus avoids opening software keyboard',lambda:eq(page.evaluate('document.activeElement.id'),'heroTitle'));logout();rolecheck('GUEST','#f1ebdd');check('Guest timer remains explicit',lambda:require(':' in text('#accessCountdown'),'timer missing'));logout();rolecheck('VIP','#dfff4f')
    check('Verified welcome uses trusted role',lambda:require('VIP' in text('#accessWelcome'),'role missing'))
    before=len(fx('accessSession'));page.evaluate('window.__online=false;window.dispatchEvent(new Event("offline"))');locked();page.evaluate('window.__online=true;window.dispatchEvent(new Event("online"))');active('VIP');page.wait_for_timeout(300);check('Same identity recovery does not replay entrance',lambda:eq(len(fx('accessSession')),before))
    page.locator('#signalStatus').scroll_into_view_if_needed();page.wait_for_timeout(200)
    before=len(reqs());metrics['inputAck']=page.evaluate('''async()=>{const a=[];const input=document.querySelector('#sourceInput');for(let i=0;i<20;i++){const t=performance.now();input.value=i%2?'03076':'10001';input.dispatchEvent(new Event('input',{bubbles:true}));const status=document.querySelector('#signalTitle').textContent;const ms=await new Promise(r=>requestAnimationFrame(()=>r(performance.now()-t)));a.push({status,ms});await new Promise(r=>setTimeout(r,140))}return a}''')
    check('20 input events acknowledge immediately without fake parser activity',lambda:ok(all(x['status']=='SOURCE UPDATED' for x in metrics['inputAck'])))
    check('Local typing never initiates geographic requests',lambda:eq(len(reqs()),before))
    page.locator('#sourceInput').fill('03076\n10001\n03076');page.wait_for_function('document.querySelector("#signalTitle").textContent==="ZIP SIGNALS FOUND"');check('Local preview uses actual occurrences and distinct ready ZIPs',lambda:require('2 ready · 3 occurrences' in text('#signalDetail'),'preview count'))
    page.evaluate('window.__delay=850');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();waitphase('postal');check('Compact signal shows actual zero postal settlement',lambda:(eq(text('#signalTitle'),'VERIFYING GEOGRAPHY'),require('0 of 2 ZIPs processed' in text('#signalDetail'),'postal count')))
    check('Run feedback and run action are adjacent',lambda:ok(page.evaluate('''()=>{const a=document.querySelector('#signalStatus').getBoundingClientRect(),b=document.querySelector('#runBtn').getBoundingClientRect();return Math.abs(b.top-a.bottom)<160}''')))
    page.locator('#signalStatus').scroll_into_view_if_needed();shots('02-processing-mobile.png')
    waitphase('acs');check('ACS status distinguishes requested and settled',lambda:(eq(text('#signalTitle'),'QUERYING ACS'),eq(text('#signalDetail'),'Batch 1 of 1 · 0 settled')))
    waitphase('ready');check('Ready reflects committed canonical selection',lambda:(eq(text('#signalTitle'),'INTELLIGENCE READY'),require('2 selected' in text('#signalDetail'),'commit count'),eq(text('#heroZip'),'03076'),eq(text('#heroIncome'),'$140,000')))
    check('Grid scan uses finite owned effect',lambda:require(any(e['target'] in ['signalLane','stageScan'] and e['duration']<=220 for e in page.evaluate('window.__fxStarts')),'no bounded scan recorded'))
    idle();check('No looping idle animations',lambda:eq(page.evaluate('document.getAnimations().filter(a=>a.playState==="running").length'),0));page.evaluate('window.__delay=0')
    page.set_viewport_size({'width':1440,'height':1000});page.locator('.command-deck').screenshot(path=str(shotdir/'03-command-center-desktop.png'),animations='allow');page.set_viewport_size({'width':390,'height':844});page.locator('#signalStatus').scroll_into_view_if_needed();shots('04-ready-mobile.png')
    before=len(reqs());run('lowest');check('Cached selection does not replay network stages',lambda:(eq(len(reqs()),before),eq(text('#signalTitle'),'SELECTION READY')))
    page.locator('#stackBtn').click();expect(page.locator('#stackOverlay')).to_be_visible();check('STACK preserves canonical rank and selected position separately',lambda:require('RANK #02 · POSITION 1 / 1' in text('.stack-count'),'rank/position mismatch'));check('STACK has exact ZIP, estimate, area metric, MOE and vintage',lambda:(eq(text('.stack-zip'),'10001'),eq(text('.stack-income'),'$100,000'),require('MEDIAN HOUSEHOLD INCOME' in text('.stack-metric'),'metric absent'),require('2024 ACS' in text('.stack-foot'),'vintage absent'),require('MOE' in text('.stack-foot'),'MOE absent')))
    check('Explicit STACK animates only first result card',lambda:eq(len([x for x in page.evaluate('window.__fxStarts') if x['target']=='stack-card']),1));idle();shots('05-stack-mobile.png')
    check('STACK close button immediately focused',lambda:eq(page.evaluate('document.activeElement.id'),'stackClose'))
    page.locator('[data-stack-dossier="10001"]').click();check('STACK dossier navigates to matching authorized record',lambda:(expect(page.locator('#stackOverlay')).to_be_hidden(),expect(page.locator('#dossierDialog')).to_be_visible(),require('10001' in text('#dossierTitle'),'dossier mismatch')));page.locator('#dossierClose').click()
    run('top 0');check('Invalid command has explicit compact error',lambda:eq(text('#signalTitle'),'INVALID COMMAND'));run('above 999999999');check('Empty selection is not a success state',lambda:eq(text('#signalTitle'),'NO MATCH'))
    page.evaluate('window.__failZip=["10198"]');run('rank all','03076\n10198');check('Partial lookup has explicit compact warning',lambda:eq(text('#signalTitle'),'PARTIAL RESULTS'));page.evaluate('window.__failZip=[]')
    big='\n'.join(str(10100+i) for i in range(125));run('rank all',big);check('125 results maintain 50 per page',lambda:eq(page.locator('#leaderboard .rank-row').count(),50));page.locator('#nextPage').click();page.locator('#stackBtn').click();check('Page two begins at global canonical rank and position 51',lambda:require('RANK #51 · POSITION 51 / 125' in page.locator('.stack-count').first.inner_text(),'page rank/position mismatch'));check('Only one STACK card animates per opening',lambda:eq(len([x for x in page.evaluate('window.__fxStarts') if x['target']=='stack-card']),2));page.locator('.stack-next').first.click();page.wait_for_timeout(500);check('STACK observer follows actual selection position',lambda:require(text('#stackProgress').startswith('52 /'),text('#stackProgress')))
    for w in widths:
      page.set_viewport_size({'width':w,'height':900});check('STACK overflow '+str(w),lambda:ok(overflow()))
    page.keyboard.press('Escape');expect(page.locator('#stackOverlay')).to_be_hidden();check('STACK Escape restores focus to opener',lambda:eq(page.evaluate('document.activeElement.id'),'stackBtn'))
    for w in widths:
      page.set_viewport_size({'width':w,'height':900});check('Workspace overflow '+str(w),lambda:ok(overflow()))
    page.set_viewport_size({'width':320,'height':568});check('320px fields use 16px minimum',lambda:ok(page.evaluate('''()=>['#sourceInput','#askInput'].every(s=>parseFloat(getComputedStyle(document.querySelector(s)).fontSize)>=16)''')));check('Primary controls have 44px target height',lambda:ok(page.evaluate('''()=>['#runBtn','#accessAccount','#motionBtn','#settingsBtn'].every(s=>document.querySelector(s).getBoundingClientRect().height>=44)''')))
    page.set_viewport_size({'width':568,'height':320});check('Short landscape workspace no horizontal overflow',lambda:ok(overflow()));page.locator('#runBtn').scroll_into_view_if_needed();check('RUN remains reachable in short viewport',lambda:expect(page.locator('#runBtn')).to_be_in_viewport())
    page.set_viewport_size({'width':390,'height':844});page.emulate_media(reduced_motion='reduce');n=len(page.evaluate('window.__fxStarts'));run('rank all','03076');check('Reduced motion retains semantic ready and no new effects',lambda:(eq(text('#signalTitle'),'INTELLIGENCE READY'),eq(len(page.evaluate('window.__fxStarts')),n)));page.emulate_media(reduced_motion='no-preference');page.locator('#motionBtn').click();n=len(page.evaluate('window.__fxStarts'));run('rank all','10001');check('FX toggle off retains data and blocks effects',lambda:(eq(text('#heroZip'),'10001'),eq(len(page.evaluate('window.__fxStarts')),n)))
    page.evaluate('window.__online=false;window.dispatchEvent(new Event("offline"))');locked();check('Access lock clears visual data diagnostics',lambda:(eq(text('#signalTitle'),'ACCESS LOCKED'),eq(text('#signalDetail'),'Verify access to continue.')))
    check('All protected requests stay within API boundary',lambda:ok(page.evaluate('window.__requests.every(r=>r.path.startsWith("/api/v1/"))')));check('No uncaught application errors',lambda:eq(errors,[]))
    metrics['fxStarts']=page.evaluate('window.__fxStarts');metrics['chromium']=b.version
    ctx.close();b.close()
finally:
 proc.stdin.close();proc.wait(timeout=10);out=Path(sys.argv[1]);out.write_text(json.dumps({'scope':'Offline DOM + real local synthetic service bridge; no real origin/PWA/device certification','checks':checks,'errors':errors,'metrics':locals().get('metrics',{})},indent=2));print('TOTAL',len(checks),'PASS',sum(x['result']=='PASS' for x in checks),flush=True)
if any(x['result']=='FAIL' for x in checks):sys.exit(1)
