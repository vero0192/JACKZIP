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
    locked();login('VIP');page.wait_for_timeout(300)
    check('Cold launch initializes network label',lambda:eq(text('#networkStatus'),'NETWORK AVAILABLE'))
    def ring(sel):return page.locator(sel).evaluate("e=>{e.focus();return [e,e.parentElement,e.closest('.input-panel')].filter(Boolean).some(x=>{let s=getComputedStyle(x);return s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2})}")
    check('ASK JAX visible focus',lambda:ok(ring('#askInput')))
    check('Source visible focus',lambda:ok(ring('#sourceInput')))
    check('Compact status announced atomically',lambda:ok(page.locator('#signalStatus').evaluate('e=>e.getAttribute("role")==="status"&&e.getAttribute("aria-atomic")==="true"')))
    check('Avoid competing bulk live regions',lambda:ok(page.evaluate('!document.querySelector("#resultsSection").hasAttribute("aria-live")&&!document.querySelector("#summaryGrid").hasAttribute("aria-live")')))
    page.locator('#sourceInput').fill('03076\n10001\n60634\nZIP 00000');page.wait_for_timeout(250)
    check('Review disclosure identifies target and collapsed state',lambda:(eq(page.locator('#reviewToggle').get_attribute('aria-expanded'),'false'),eq(page.locator('#reviewToggle').get_attribute('aria-controls'),'reviewList')))
    page.locator('#reviewToggle').click();check('Review disclosure expanded state',lambda:eq(page.locator('#reviewToggle').get_attribute('aria-expanded'),'true'));page.locator('#reviewToggle').click()
    check('Review disclosure collapsed state',lambda:eq(page.locator('#reviewToggle').get_attribute('aria-expanded'),'false'))
    page.evaluate('window.__delay=500');page.locator('#askInput').fill('rank all');page.evaluate(r'''()=>{window.__titles=[];new MutationObserver(()=>window.__titles.push(document.querySelector('#signalTitle').textContent)).observe(document.querySelector('#signalTitle'),{childList:true,subtree:true,characterData:true});let e=document.querySelector('#sourceInput');e.value=['03076','10001','60634'].join(String.fromCharCode(10));e.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#runBtn').click()}''')
    waitphase('postal');page.wait_for_timeout(250);check('Pending typing debounce does not overwrite active lookup signal',lambda:ok('READING SOURCE' not in page.evaluate('window.__titles.slice(window.__titles.indexOf("VERIFYING GEOGRAPHY")+1)')))
    waitphase('ready');page.evaluate('window.__delay=0');page.locator('#stackBtn').click();page.locator('.stack-next').first.focus();page.keyboard.press('Enter');page.wait_for_timeout(500)
    check('Keyboard next STACK moves focus to destination',lambda:ok(page.evaluate("document.activeElement.closest('.stack-card')?.dataset.index==='1'")))
    page.keyboard.press('Escape');check('STACK Escape restores opener',lambda:eq(page.evaluate('document.activeElement.id'),'stackBtn'))
    check('Initial result view exposes pressed state',lambda:eq(page.locator('[data-view="stack"]').get_attribute('aria-pressed'),'true'))
    page.locator('[data-view="chart"]').click();check('Chart view exposes pressed state',lambda:eq(page.locator('[data-view="chart"]').get_attribute('aria-pressed'),'true'));page.locator('[data-chart-limit="25"]').click();check('Chart limit exposes pressed state',lambda:eq(page.locator('[data-chart-limit="25"]').get_attribute('aria-pressed'),'true'));page.locator('[data-view="stack"]').click()
    page.locator('#sourceInput').focus();page.locator('#sourceInput').evaluate('e=>e.setSelectionRange(2,4)');page.set_viewport_size({'width':844,'height':390});check('Emulated rotation retains selection and text',lambda:ok(page.locator('#sourceInput').evaluate('e=>e.selectionStart===2&&e.selectionEnd===4&&e.value.includes("03076")')));page.set_viewport_size({'width':390,'height':844})
    page.evaluate("document.documentElement.style.zoom='2'");metrics['zoom390'] = page.evaluate("()=>({scroll:document.documentElement.scrollWidth,width:innerWidth,overflow:[...document.querySelectorAll('body *')].filter(e=>e.getClientRects().length&&e.getBoundingClientRect().right>innerWidth+1).slice(0,15).map(e=>({id:e.id,cls:String(e.className),right:e.getBoundingClientRect().right}))})");page.set_viewport_size({'width':640,'height':900});check('200% CSS zoom at 640px (320px effective) no document overflow',lambda:ok(overflow()));metrics['zoom640']=page.evaluate("()=>({scroll:document.documentElement.scrollWidth,width:innerWidth,overflow:[...document.querySelectorAll('body *')].filter(e=>e.getClientRects().length&&e.getBoundingClientRect().right>innerWidth+1).slice(0,15).map(e=>({id:e.id,cls:String(e.className),right:e.getBoundingClientRect().right}))})");page.evaluate("document.documentElement.style.zoom=''");page.set_viewport_size({'width':390,'height':844})
    metrics['contrast']=page.evaluate(r'''()=>{const sels=['#sourceInput','#askInput','#signalTitle','#signalDetail','#accessWelcome','#pageStatus','#flowLive','.lede','.quick-commands button','#motionBtn','#accessAccount','.table-zip-link'];const rgb=s=>{let a=s.match(/[\d.]+/g)?.map(Number)||[];return a.length>=3?a:null};const lum=c=>c.slice(0,3).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((a,x,i)=>a+x*[.2126,.7152,.0722][i],0);return sels.map(sel=>{let e=document.querySelector(sel),c=getComputedStyle(e),fg=rgb(c.color),p=e,bg=null,gradient=false;while(p){let s=getComputedStyle(p);if(s.backgroundImage!=='none')gradient=true;let x=rgb(s.backgroundColor);if(x&&(x[3]===undefined||x[3]===1)){bg=x;break}p=p.parentElement}if(!fg||!bg||gradient)return {sel,skipped:'gradient or non-solid background'};let a=lum(fg),b=lum(bg);return {sel,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),min:parseFloat(c.fontSize)>=24||(parseFloat(c.fontSize)>=18.66&&Number(c.fontWeight)>=700)?3:4.5}})}''')
    check('Sampled solid-background text meets WCAG AA ratio',lambda:ok(all(x.get('ratio',100)>=x.get('min',0) for x in metrics['contrast']) and any(x['sel']=='.table-zip-link' and 'ratio' in x for x in metrics['contrast'])))
    page.evaluate('''()=>{window.__perf={long:[],shift:[]};for(const type of ['longtask','layout-shift']){try{new PerformanceObserver(list=>{for(const e of list.getEntries())if(type==='longtask')window.__perf.long.push(e.duration);else if(!e.hadRecentInput)window.__perf.shift.push(e.value)}).observe({type,buffered:false})}catch{}}}''')
    metrics['frameIntervals']=page.evaluate('''async()=>{let out=[];let t=performance.now();await new Promise(resolve=>{function f(now){out.push(now-t);t=now;if(out.length<120)requestAnimationFrame(f);else resolve()}requestAnimationFrame(f)});return out.slice(1)}''')
    metrics['activeFrameIntervals']=page.evaluate('''async()=>{let out=[],t=performance.now(),last=t;await new Promise(resolve=>{function f(now){out.push(now-last);last=now;if(out.length%20===1)document.querySelector('#stackBtn').click();if(out.length%20===15)document.querySelector('#stackClose').click();if(out.length<120)requestAnimationFrame(f);else resolve()}requestAnimationFrame(f)});document.querySelector('#stackClose').click();return out.slice(1)}''');metrics['performanceObserver']=page.evaluate('window.__perf');cdp=ctx.new_cdp_session(page);cdp.send('HeapProfiler.enable')
    def heap():cdp.send('HeapProfiler.collectGarbage');return cdp.send('Runtime.getHeapUsage')
    def cycles(n):
      for i in range(n):page.locator('#stackBtn').evaluate('e=>e.click()');page.locator('#stackClose').evaluate('e=>e.click()')
      page.wait_for_timeout(400)
    cycles(10);metrics['heap']=[heap()]
    for _ in range(3):cycles(20);metrics['heap'].append(heap())
    check('60 repeated STACK cycles settle',lambda:(expect(page.locator('#stackOverlay')).to_be_hidden(),idle(),eq(page.evaluate('document.getAnimations().filter(a=>a.playState==="running").length'),0)))
    page.locator('#stackBtn').click();shots('stack-cert-mobile.png');page.keyboard.press('Escape');page.set_viewport_size({'width':1440,'height':1000});page.locator('.command-deck').screenshot(path=str(shotdir/'desktop-cert.png'));page.set_viewport_size({'width':390,'height':844})
    check('No uncaught application errors',lambda:eq(errors,[]));metrics['chromium']=b.version
    ctx.close();b.close()
finally:
 proc.stdin.close();proc.wait(timeout=10);out=Path(sys.argv[1]);out.write_text(json.dumps({'scope':'Offline DOM + real local synthetic service bridge; no real origin/PWA/device certification','checks':checks,'errors':errors,'metrics':locals().get('metrics',{})},indent=2));print('TOTAL',len(checks),'PASS',sum(x['result']=='PASS' for x in checks),flush=True)
if any(x['result']=='FAIL' for x in checks):sys.exit(1)
