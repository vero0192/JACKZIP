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
    b=pw.chromium.launch(executable_path=__import__('os').environ.get('JZ_CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},reduced_motion='reduce',service_workers='block');page=ctx.new_page();page.set_default_timeout(5000);page.on('pageerror',lambda e:errors.append(str(e)));page.expose_function('__testBridge',bridge)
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
    check('Actual app loads and parser summary initialized',lambda:eq(text('#readyCount'),'0 ready'))
    src='Invoice 10001-1234\nNH ZIP 03076 | Invoice 3076\nNY 10001\nCA 90008\nNH 03076\nMA ZIP $1500\n00000-1234\nZIP: 03076 NH | Phone: 603-555-0123'
    run('highest to lowest',src)
    check('Mixed input retains exactly three ranked ZIPs',lambda:eq(rows(),['03076','10001','90008']))
    check('STACK and TABLE canonical rows agree',lambda:eq(table(),rows()))
    check('CHART rows agree',lambda:eq(chart(),rows()))
    check('Completion stops active processing indicator',lambda:eq(page.locator('#flowSteps article.active').count(),0))
    check('MAP shows three postal points',lambda:eq(page.locator('#mapView circle').count(),3))
    check('No non-geographic token transmitted to providers',lambda:eq(set(z for r in reqs() for z in r['zips']),{'03076','10001','90008'}))
    check('Leading-zero ZIP and exact occurrence count in TABLE',lambda:eq(page.locator('#tableBody tr[data-zip="03076"] td').nth(5).inner_text(),'3'))
    check('Null MOE stays unavailable',lambda:require('MOE unavailable' in page.locator('#leaderboard [data-zip="90008"]').inner_text(),'MOE unavailable not visible'))
    def exports():
     c=get_csv();t=get_txt();eq([r['ZIP'] for r in c],rows());eq(c[0]['Occurrences'],'3');require('03076' in t and '[3 occurrences]' in t,'TXT missing lineage');eq(c[0]['ACS Vintage'],'2024')
    check('CSV/TXT generated bytes match ranked data and lineage',exports)
    def dossier():
     page.locator('[data-dossier="03076"]').click();expect(page.locator('#dossierDialog')).to_be_visible();require('03076' in text('#dossierTitle'),'wrong dossier');require('SOURCE OCCURRENCE IDS' in text('#dossierBody'),'lineage not exposed');page.locator('#dossierClose').click()
    check('Dossier opens and exposes occurrence IDs',dossier)
    def map_dossier():
     page.locator('[data-view="map"]').click();page.locator('#mapView button').first.click();expect(page.locator('#dossierDialog')).to_be_visible();require('03076' in text('#dossierTitle'),'wrong map dossier');page.locator('#dossierClose').click();page.locator('[data-view="stack"]').click()
    check('Map point opens matching Dossier',map_dossier)
    def bar_widths():
     page.locator('[data-view="chart"]').click();page.wait_for_timeout(500);widths=page.locator('#chartList .chart-bar').evaluate_all('(els)=>els.map(e=>e.getBoundingClientRect().width)');require(len(widths)==3 and widths[0]>widths[1]>widths[2]>0,f'chart widths {widths}');page.locator('[data-view="stack"]').click()
    check('Chart bars preserve proportional order',bar_widths)
    def settings_vip():
     page.locator('#settingsBtn').click();expect(page.locator('#settingsDialog')).to_be_visible();require('2024' in text('#dataReleaseValue'),'missing data vintage');page.locator('#saveSettingsBtn').click();require(page.locator('html').evaluate('(e)=>e.classList.contains("vip-mode")'),'Verified VIP not applied');eq(rows(),['03076','10001','90008']);require(page.locator('#vipDialog').count()==0,'Old cosmetic bypass retained')
    check('Settings and trusted VIP preserve canonical results; old cosmetic bypass absent',settings_vip)
    def reduced_motion():require(page.locator('#jaxHero').evaluate('(e)=>getComputedStyle(e).animationName')=='none','reduced motion fails')
    check('Reduced motion disables hero animation',reduced_motion)
    def motion_cleanup():
     page.emulate_media(reduced_motion='no-preference');n=page.evaluate("async()=>{const m=await import(window.__modules['motion.js']);m.setMotionEnabled(true);m.emitJaxFx(document.querySelector('#jaxFx'),10);const n=document.querySelectorAll('.fx-dot').length;m.setMotionEnabled(false);return n}");require(n>0,'effect not initiated');eq(page.locator('.fx-dot,.spark').count(),0);page.evaluate("async()=>{(await import(window.__modules['motion.js'])).setMotionEnabled(true)}");page.emulate_media(reduced_motion='reduce')
    check('Turning FX off removes interrupted decorative particles',motion_cleanup)
    def stack():
     page.locator('#stackBtn').click();expect(page.locator('#stackOverlay')).to_be_visible();eq(page.locator('#stackCards .stack-card').count(),3);eq(page.locator('#stackClose').evaluate('(el)=>el===document.activeElement'),True);page.keyboard.press('Escape');expect(page.locator('#stackOverlay')).to_be_hidden()
    check('Immersive STACK opens, focuses and closes',stack)
    before=len(reqs());run('top 0')
    check('Cached invalid command shows explicit INVALID COMMAND label',lambda:require('INVALID COMMAND' in text('#resultKicker'),'missing invalid label'))
    check('Cached invalid command displays zero ranked rows',lambda:eq(rows(),[]))
    check('Cached invalid command triggers no new provider calls',lambda:eq(len(reqs()),before))
    run('rank all');check('Corrected command restores canonical rows without refetch',lambda:(eq(rows(),['03076','10001','90008']),eq(len(reqs()),before)))
    run('above 1,2,3');check('Malformed income threshold does not produce ranked rows',lambda:(eq(rows(),[]),require('INVALID COMMAND' in text('#resultKicker'),'invalid label absent')))
    # Fresh analysis with an invalid command: inspect rather than silently treat it as accepted.
    before=len(reqs());run('top 0','03076\n10001')
    check('Fresh invalid command should not initiate geographic enrichment',lambda:eq(len(reqs()),before),'new release gate')
    check('Fresh invalid command should not signal JAX success',lambda:require(text('#jaxStateText')!='DONE',f'JAX status: {text("#jaxStateText")}'),'new release gate')
    check('Fresh invalid command visibly rejects the selection',lambda:(eq(rows(),[]),require('INVALID COMMAND' in text('#resultKicker'),'invalid label absent')))
    run('rank all','NH 03076\nNY 03076\n99999')
    check('Source conflict survives enrichment and unresolved queue',lambda:(eq(text('#metricConflicts'),'1'),require('conflicts' in page.locator('#unresolvedList').text_content().lower(),'conflict missing')))
    check('Missing ACS remains unresolved, never ranked zero',lambda:(eq(rows(),['03076']),require('99999' in page.locator('#unresolvedList').text_content(),'unresolved ZIP missing')))
    check('Canonical unresolved record included in export',lambda:eq([r['ZIP'] for r in get_csv()],['03076','99999']))
    run('top 0')
    def invalid_export():
     if page.locator('#csvBtn').is_disabled():return
     exported=get_csv();require(not exported,f'Invalid command exported ZIPs: {[r["ZIP"] for r in exported]}')
    check('Invalid command should prevent CSV export of unresolved rows',invalid_export,'new release gate')
    for cmd in ['top','compare 03076']:
     run(cmd);check(f'Incomplete command {cmd!r} should explicitly reject',lambda:require('INVALID COMMAND' in text('#resultKicker') and not rows(),f'Kicker={text("#resultKicker")}; rows={rows()}'),'new release gate')
    run('rank all');before=len(reqs());run('rank all','password: synthetic-secret\n03076')
    check('Sensitive evidence stops provider requests',lambda:(eq(len(reqs()),before),require('Stopped' in text('#toast'),'stop message missing')))
    run('rank all','03076\n10001');page.locator('#sourceInput').fill('90008')
    check('Editing source invalidates stale result UI immediately',lambda:expect(page.locator('#resultsSection')).to_be_hidden())
    n=page.evaluate('window.__exports.length');page.locator('#navExport').click();page.wait_for_timeout(100);check('Edited source prevents stale export',lambda:eq(page.evaluate('window.__exports.length'),n))
    page.locator('#clearBtn').click();check('Clear resets source, command and result state',lambda:(eq(page.locator('#sourceInput').input_value(),''),eq(page.locator('#askInput').input_value(),''),expect(page.locator('#resultsSection')).to_be_hidden()))
    # Actual file-input handling (no user data).
    page.locator('#fileInput').set_input_files({'name':'synthetic.txt','mimeType':'text/plain','buffer':b'03076\n10001'});page.wait_for_function('document.querySelector("#readyCount").textContent==="2 ready"');check('TXT upload populates actual source and parser',lambda:eq(page.locator('#sourceInput').input_value(),'03076\n10001'))
    csv_source='city,state,zip,order\nPelham,NH,03076,12345\nNew York,NY,10001,67890';page.locator('#fileInput').set_input_files({'name':'synthetic.csv','mimeType':'text/csv','buffer':csv_source.encode()});page.wait_for_function('(s)=>document.querySelector("#sourceInput").value===s',arg=csv_source);run('rank all');check('CSV upload isolates unrelated numeric columns and separate states',lambda:(eq(rows(),['03076','10001']),eq(text('#metricConflicts'),'0')))
    page.locator('#fileInput').set_input_files({'name':'synthetic.pdf','mimeType':'application/pdf','buffer':b'03076'});check('Unsupported PDF upload rejected without replacing source',lambda:(require('Choose a TXT or CSV' in text('#toast'),'rejection absent'),eq(page.locator('#sourceInput').input_value(),csv_source)))
    # Test cancellation and retries without real provider access.
    page.evaluate('window.__delay=600');page.locator('#sourceInput').fill('10199');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();page.wait_for_timeout(100);page.wait_for_function('document.querySelector("#runBtn").classList.contains("cancel")');page.locator('#runBtn').click();page.wait_for_timeout(750);page.evaluate('window.__delay=0');
    check('Cancellation preserves source, hides stale results and stops busy state',lambda:(eq(page.locator('#sourceInput').input_value(),'10199'),eq(text('#jaxStateText'),'CANCELED'),expect(page.locator('#resultsSection')).to_be_hidden(),require(not page.locator('#runBtn').evaluate('(e)=>e.classList.contains("cancel")'),'still busy')))
    page.evaluate("window.__failZip=['10299']");run('rank all','10299');check('Provider failure preserves source and exposes retry',lambda:(eq(page.locator('#sourceInput').input_value(),'10299'),expect(page.locator('#retryBtn')).to_be_visible(),require('10299' in page.locator('#unresolvedList').text_content(),'failure not retained')))
    page.evaluate('window.__failZip=[]');page.locator('#retryBtn').click();page.wait_for_timeout(100);page.wait_for_function('!document.querySelector("#runBtn").classList.contains("cancel")');page.wait_for_timeout(100);check('Retry restores successful ranked row',lambda:(eq(rows(),['10299']),expect(page.locator('#retryBtn')).to_be_hidden()))
    # Larger run and pagination.
    big=[str(10100+i) for i in range(125)];run('rank all','\n'.join(big))
    check('125 fixture rows are paginated at 50',lambda:(eq(len(rows()),50),require('1 / 3' in text('#pageStatus'),'page status mismatch')))
    check('Export retains all 125 selected rows',lambda:eq(len(get_csv()),125))
    def nextpage():page.locator('#nextPage').click();eq(len(rows()),50);require('2 / 3' in text('#pageStatus'),'page two not shown');page.locator('#nextPage').click();eq(len(rows()),25)
    check('Next pages retain complete canonical result set',nextpage)
    # Phase 003C supplemental acceptance checks (all 54 prior checks retained).
    page.evaluate("""()=>{window.__copies=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.__copies.push(t)}}});}""")
    run('rank all','03076\n10001\n99999')
    before=len(reqs());check('003C: valid command retains unresolved CSV rows',lambda:eq([r['ZIP'] for r in get_csv()],['03076','10001','99999']),'003C supplemental')
    run('copy top 1');page.wait_for_timeout(150);check('003C: valid automatic copy retains selected and unresolved rows',lambda:require(('03076' in page.evaluate('window.__copies.at(-1)') and '99999' in page.evaluate('window.__copies.at(-1)') and '10001' not in page.evaluate('window.__copies.at(-1)')),'copy selection mismatch'),'003C supplemental')
    run('export all');page.wait_for_timeout(150);check('003C: valid automatic export preserves complete selection',lambda:eq([r['ZIP'] for r in csv.DictReader(io.StringIO(page.evaluate('window.__exports.at(-1).text')))],['03076','10001','99999']),'003C supplemental')
    page.locator('#askInput').fill('compare 03076 03076')
    def locked_controls():
     for sel in ['#copyBtn','#csvBtn','#txtBtn','#navExport','#stackBtn','#retryBtn']:require(page.locator(sel).is_disabled(),sel+' not disabled')
     eq(page.locator('#askInput').get_attribute('aria-invalid'),'true')
    check('003C: invalid draft immediately locks all command actions',locked_controls,'003C supplemental')
    def bypass_actions():
     n=page.evaluate('window.__exports.length');c=page.evaluate('window.__copies.length')
     page.evaluate("()=>['#copyBtn','#csvBtn','#txtBtn','#navExport','#stackBtn'].forEach(s=>document.querySelector(s).dispatchEvent(new MouseEvent('click',{bubbles:true})))")
     page.wait_for_timeout(100);eq(page.evaluate('window.__exports.length'),n);eq(page.evaluate('window.__copies.length'),c);expect(page.locator('#stackOverlay')).to_be_hidden()
    check('003C: event-dispatch bypass cannot copy, export or open STACK',bypass_actions,'003C supplemental')
    run('compare 03076 03076');check('003C: duplicate-only comparison rejected with no provider request',lambda:(eq(rows(),[]),eq(text('#jaxStateText'),'ERROR'),eq(len(reqs()),before),locked_controls()),'003C supplemental')
    check('003C: invalid submission clears success status and all active/done flow stages',lambda:(eq(text('#flowLive'),'INVALID COMMAND'),eq(page.locator('#flowSteps article.active,#flowSteps article.done').count(),0),eq(text('#heroIncome'),'INVALID')),'003C supplemental')
    page.locator('#askInput').fill('rank all');check('003C: corrected draft alone does not authorize rejected selection',lambda:(require(page.locator('#csvBtn').is_disabled(),'export reenabled before run'),eq(page.locator('#askInput').get_attribute('aria-invalid'),'false')),'003C supplemental')
    run('rank all');check('003C: corrected run restores cached results, success and valid actions',lambda:(eq(rows(),['03076','10001']),eq(len(reqs()),before),eq(text('#jaxStateText'),'DONE'),require(not page.locator('#csvBtn').is_disabled(),'export not restored'),eq([r['ZIP'] for r in get_csv()],['03076','10001','99999'])),'003C supplemental')
    run('copy top');check('003C: incomplete copy-top produces no clipboard output',lambda:(eq(rows(),[]),eq(text('#jaxStateText'),'ERROR'),locked_controls()),'003C supplemental')
    page.evaluate('window.__delay=300');page.locator('#sourceInput').fill('10198');page.locator('#askInput').fill('rank all');page.locator('#runBtn').click();page.wait_for_timeout(100);page.wait_for_function('document.querySelector("#runBtn").classList.contains("cancel")');page.locator('#askInput').fill('top 0');page.wait_for_function('!document.querySelector("#runBtn").classList.contains("cancel")');page.evaluate('window.__delay=0');page.wait_for_timeout(100)
    check('003C: command edited invalid during valid lookup cannot produce success or selected results',lambda:(eq(rows(),[]),eq(text('#jaxStateText'),'ERROR'),locked_controls()),'003C supplemental')
    before=len(reqs());run('rank all');check('003C: valid correction after in-flight rejection reuses completed canonical data',lambda:(eq(rows(),['10198']),eq(len(reqs()),before),eq(text('#jaxStateText'),'DONE')),'003C supplemental')
    before=len(reqs());run('top','10197');check('003C: fresh incomplete top has no postal or ACS requests',lambda:(eq(len(reqs()),before),eq(text('#jaxStateText'),'ERROR'),eq(rows(),[])),'003C supplemental')
    # Restore valid content for unchanged responsive checks.
    run('rank all','\n'.join(big))
    # Responsive check with exact original assets embedded in memory, not origin-based loading.
    for width in [320,360,375,390,393,414,430,768,1440]:
     page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(50)
     check(f'Original-asset DOM layout: document width {width}px',lambda w=width:require(page.evaluate('document.documentElement.scrollWidth')<=w+1,f'overflow {page.evaluate("document.documentElement.scrollWidth")} > {w}'),'original-asset DOM visual')
    check('Original PNG and SVG image elements decode',lambda:require(page.locator('img').evaluate_all('(els)=>els.every(i=>i.complete&&i.naturalWidth>0)'), 'Image failed to decode'),'asset')
    for family,weight in [('Space Grotesk',400),('Space Grotesk',600),('Space Grotesk',700),('IBM Plex Mono',400),('IBM Plex Mono',600)]:
     check(f'Bundled font decode: {family} {weight}',lambda f=family,w=weight:require(page.evaluate('(x)=>document.fonts.load(x[0]+" 16px "+JSON.stringify(x[1])).then(a=>a.length>0&&a.every(f=>f.status==="loaded"))',[w,f]),'font face not loaded'),'asset')
    check('No uncaught application errors' ,lambda:eq(page_errors,[]))
    ctx.close();b.close()
finally:
 proc.stdin.close();proc.wait(timeout=10);out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'integration-tests/browser-prior-evidence.json';out.write_text(json.dumps({'scope':'Phase 003E 73-check adapted offline harness; actual local service with synthetic fixtures; one cosmetic VIP assertion replaced by trusted VIP assertion','checks':checks,'errors':errors},indent=2));print('TOTAL',len(checks),'PASS',sum(x['result']=='PASS' for x in checks),flush=True)
if any(x['result']=='FAIL' for x in checks):sys.exit(1)
