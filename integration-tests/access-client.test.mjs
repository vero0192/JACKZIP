import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createAccess} from '../access.js';
import {protectedData} from '../protected-data.js';
import {setup,ORIGIN,ISSUER,START,fixtureTransport} from '../server/tests/helpers.mjs';
async function env(t,options={}){const f=await setup(t,options);let elapsed=0,online=true,wall=START;const events=[],requests=[],jar=new Map();let csrf;
 const fetcher=async(path,init)=>{requests.push({path,body:init.body?JSON.parse(init.body):null});assert.equal(init.cache,'no-store');assert.equal(init.credentials,'same-origin');const response=await f.service.handle(new Request(ORIGIN+path,{...init,headers:{...init.headers,Origin:ORIGIN,Cookie:[...jar].map(([k,v])=>k+'='+v).join('; ')}}));for(const h of response.headers.getSetCookie()){const [pair]=h.split(';');const i=pair.indexOf('=');const k=pair.slice(0,i),v=pair.slice(i+1);v?jar.set(k,v):jar.delete(k)}return response};
 const make=()=>createAccess({fetcher,mono:()=>elapsed,wall:()=>wall,online:()=>online,notify:(s,w)=>events.push({s,w})});const access=make();const proof=({role,csrfToken})=>f.identity.issue({issuer:ISSUER,subject:role==='ADMIN'?'admin-1':'guest-1',verified:true,mfa:role==='ADMIN',purpose:role,binding:csrfToken});
 const login=async(role='GUEST',a=access)=>{await a.refresh();return a.login(role,role==='VIP'?{username:'FixtureVIP',password:f.secret}:{},proof)};
 return {...f,access,requests,events,jar,login,make,proof,advance:n=>{elapsed+=n;wall+=n;f.advance(n)},monoAdvance:n=>{elapsed+=n},setWall:n=>wall=n,offline:()=>online=false,online:()=>online=true};}
test('anonymous bootstrap never opens workspace',async t=>{const e=await env(t);assert.equal(e.access.active(),false);await e.access.refresh();assert.equal(e.access.snapshot().phase,'locked');await assert.rejects(async()=>e.access.authorize('workspace'));assert.equal(e.calls.length,0)});
test('ADMIN verified proof only; no product countdown',async t=>{const e=await env(t);await e.login('ADMIN');assert.equal(e.access.snapshot().role,'ADMIN');assert.equal(e.access.snapshot().remaining,null);await e.access.authorize('workspace')});
test('ADMIN unavailable without real identity seam',async t=>{const e=await env(t);await e.access.refresh();await assert.rejects(e.access.login('ADMIN'),x=>x.code==='OWNER_IDP_NOT_CONFIGURED');assert.equal(e.access.active(),false)});
test('VIP exact credentials and generic denial; role unlimited',async t=>{const e=await env(t);await e.access.refresh();await assert.rejects(e.access.login('VIP',{username:'FixtureVIP ',password:e.secret}),x=>x.code==='AUTH_DENIED');await e.login('VIP');assert.equal(e.access.snapshot().role,'VIP');assert.equal(e.access.snapshot().remaining,null)});
test('Guest only starts via explicit verified start; exact deadline',async t=>{const e=await env(t);await e.access.refresh();assert.equal(e.service.store.get('SELECT count(*) AS n FROM trials').n,0);await e.login();assert.equal(e.access.snapshot().remaining,3600);assert.equal(e.service.store.get('SELECT count(*) AS n FROM trials').n,1)});
test('one warning per 15/5/1 threshold, countdown and expiry',async t=>{const e=await env(t);await e.login();for(const n of [2700000,600000,240000]){e.advance(n);e.access.tick();e.access.tick()}assert.deepEqual(e.events.filter(x=>x.w).map(x=>x.w),['15 minutes remaining','5 minutes remaining','1 minute remaining']);e.advance(60000);e.access.tick();assert.equal(e.access.active(),false);assert.match(e.access.snapshot().reason,/COMPLETE/)});
test('same cookie reload restores original remaining time',async t=>{const e=await env(t);await e.login();e.advance(120000);const reload=e.make();await reload.refresh();assert.equal(reload.snapshot().remaining,3480);assert.equal(reload.snapshot().trialExpiresAt,e.access.snapshot().trialExpiresAt)});
test('clock rollback cannot extend monotonic countdown',async t=>{const e=await env(t);await e.login();e.setWall(START-100000000);e.monoAdvance(3600000);assert.equal(e.access.active(),false)});
test('background sleep conservative wall deadline locks',async t=>{const e=await env(t);await e.login();e.setWall(START+3600000);assert.equal(e.access.active(),false)});
test('offline lock aborts, online requires server refresh and new generation',async t=>{const e=await env(t);await e.login();const g=e.access.capture();e.offline();assert.equal(e.access.active(),false);e.online();assert.equal(e.access.active(),false);await e.access.refresh();assert.equal(e.access.active(),true);assert.throws(()=>e.access.assertCurrent(g))});
test('server revoke invalidates client action',async t=>{const e=await env(t);await e.login();e.service.revokePrincipal('guest-1');await assert.rejects(e.access.authorize('copy'));assert.equal(e.access.active(),false)});
test('logout invalidates session and denies recheck',async t=>{const e=await env(t);await e.login();await e.access.logout();assert.equal(e.access.active(),false);assert.equal(e.jar.has('__Host-jz_session'),false);await e.access.refresh();assert.equal(e.access.active(),false)});
test('trial cannot restart after expiry with same account',async t=>{const e=await env(t);await e.login();e.advance(3600000);e.access.tick();await e.access.refresh();await assert.rejects(e.access.login('GUEST',{},e.proof),x=>x.code==='TRIAL_EXPIRED');assert.equal(e.access.active(),false)});
test('protected hydration preserves ZIP, ACS missing estimate/MOE and postal missing',async t=>{const e=await env(t);await e.login();const api=protectedData(e.access);const acs=await api.fetchIncomeRows({zips:['03076','60634','99999']});assert.equal(acs.map.get('03076').estimate,142000);assert.equal(acs.map.get('60634').estimate,null);assert.equal(acs.map.get('60634').moe,null);assert.deepEqual(acs.missing,['99999']);const loc=await api.fetchPostalLocations({zips:['03076','99999']});assert.equal(loc.map.get('03076').state,'NH');assert.deepEqual(loc.missing,['99999'])});
test('all 125 ZIPs batch in 60/60/5 without truncation',async t=>{const e=await env(t);await e.login();const zips=Array.from({length:125},(_,i)=>String(30000+i));const acs=await protectedData(e.access).fetchIncomeRows({zips});assert.equal(acs.map.size,125);assert.deepEqual(e.requests.filter(r=>r.path.endsWith('/acs')).map(r=>r.body.zips.length),[60,60,5])});
test('release drift is not missing geography',async t=>{const e=await env(t);await e.login();await assert.rejects(protectedData(e.access).fetchIncomeRows({zips:['99997']}),x=>x.code==='RELEASE_DRIFT');assert.equal(e.access.active(),true)});
test('provider failures preserved for retry; not fabricated estimates',async t=>{const e=await env(t);await e.login();const r=await protectedData(e.access).fetchIncomeRows({zips:['99998']});assert.equal(r.map.size,0);assert.deepEqual(r.failed[0].zips,['99998']);assert.equal(e.access.active(),true)});
test('generation rejects delayed response after explicit lock',async t=>{let release;let started;const ready=new Promise(r=>started=r);const e=await env(t,{transport:async(url,opts)=>{started();await new Promise(r=>release=r);return fixtureTransport(url,opts)}});await e.login();const work=protectedData(e.access).fetchIncomeRows({zips:['03076']});const result=assert.rejects(work);await ready;e.access.lock('OFFLINE');release();await result;assert.equal(e.access.active(),false)});
test('identical authorized role data, unchanged canonical contract',async t=>{const e=await env(t);const rows=[];for(const role of ['ADMIN','VIP','GUEST']){await e.login(role);const r=await protectedData(e.access).fetchIncomeRows({zips:['03076','10001']});rows.push([...r.map]);await e.access.logout()}assert.deepEqual(rows[0],rows[1]);assert.deepEqual(rows[1],rows[2])});
test('Failed sign-out intent survives controller recreation; retry confirms server logout',async t=>{const e=await env(t);const c=e.client();await c.bootstrap();const login=await c.login('GUEST',e.proof({role:'GUEST',csrfToken:c.csrf}));assert.equal(login.status,200);let pending=false,online=true;const logoutIntent={get:()=>pending,set:v=>pending=v};const fetcher=async(path,opts)=>{if(!online)throw Error('offline');const r=await c.request(path.replace('/api/v1',''),{method:opts.method,body:opts.body?JSON.parse(opts.body):{},csrfOverride:opts.headers['X-JZ-CSRF']});return new Response(JSON.stringify(r.data),{status:r.status})};const make=()=>createAccess({fetcher,online:()=>online,logoutIntent});const a=make();await a.refresh();assert.equal(a.active(),true);online=false;await a.logout();assert.match(pending,/^[a-f0-9]{64}$/);assert.notEqual(pending,c.csrf);online=true;const reload=make();await reload.refresh();assert.equal(reload.active(),false);assert.equal(reload.logoutPending,true);await reload.logout();assert.equal(pending,false);await reload.refresh();assert.equal(reload.active(),false)});
test('Pending request resolving after local abort cannot publish results',async t=>{const e=await env(t);await e.login();const parent=new AbortController();let release;const a=createAccess({online:()=>true,fetcher:async(path,opts)=>{if(path==='/api/v1/session')return new Response(JSON.stringify({state:'active',role:'ADMIN',principalId:'fixture',displayName:'Synthetic',issuedAt:START,serverNow:START,sessionExpiresAt:START+100000,capabilities:{workspace:true,enrich:true,copy:true,export:true},csrfToken:'synthetic'}));await new Promise(r=>release=r);return new Response(JSON.stringify({authorized:true}))}});await a.refresh();const work=a.protectedPost('/session/authorize-action',{action:'copy'},{signal:parent.signal});const result=assert.rejects(work,x=>x.name==='AbortError');parent.abort();release();await result;assert.equal(a.active(),true)});

test('Sign-out from an older tab cannot revoke a replacement session', async t => {
 const e = await env(t);
 await e.login('GUEST');
 const other = e.client();
 await other.bootstrap();
 const login = await other.request('/auth/vip', {body: {username: 'FixtureVIP', password: e.secret}});
 assert.equal(login.status, 200);
 for (const [name, value] of other.jar) e.jar.set(name, value);

 await e.access.logout();
 assert.equal(e.access.active(), false);
 assert.equal(e.access.logoutPending, false);
 assert.match(e.access.snapshot().reason, /browser session changed/);
 assert.equal((await other.bootstrap()).data.role, 'VIP');
 assert.equal(e.requests.some(({path}) => path.endsWith('/session/logout')), false);
 await e.access.refresh();
 assert.equal(e.access.active(), false);
 await e.access.refresh({explicit: true});
 assert.equal(e.access.snapshot().role, 'VIP');
});

test('Reloaded sign-out retry checks the original binding and preserves a newer session', async t => {
 const e = await env(t);
 const original = e.client();
 const other = e.client();
 await original.bootstrap();
 await other.bootstrap();
 const old = await original.login('GUEST', e.proof({role: 'GUEST', csrfToken: original.csrf}));
 const replacement = await other.request('/auth/vip', {body: {username: 'FixtureVIP', password: e.secret}});
 assert.equal(old.status, 200);
 assert.equal(replacement.status, 200);
 assert.notEqual(old.data.logoutBinding, replacement.data.logoutBinding);
 assert.notEqual(old.data.logoutBinding, old.data.csrfToken);

 let pending = old.data.logoutBinding;
 const access = createAccess({online: () => true, logoutIntent: {get: () => pending, set: value => { pending = value; }},
  fetcher: async (path, init) => {
   assert.equal(path, '/api/v1/session');
   const {data, status} = await other.request('/session', {method: init.method});
   return Response.json(data, {status});
  }});
 await access.logout();
 assert.equal(pending, false);
 assert.equal(access.active(), false);
 assert.equal((await other.bootstrap()).data.role, 'VIP');
});

// A tab without an accepted session must not accept an already-revoked delayed response.
for(const matching of [true,false]) test(`Cross-tab sign-out during initial hydration: ${matching?'matching response stays locked':'unrelated response stays authorized'}`,async()=>{
 const binding='a'.repeat(64), other='b'.repeat(64), now=START; let release;
 const d={state:'active',role:'ADMIN',principalId:'fixture',displayName:'Synthetic',issuedAt:now,serverNow:now,sessionExpiresAt:now+60000,capabilities:{workspace:true,enrich:true,copy:true,export:true},csrfToken:'synthetic',logoutBinding:binding};
 const a=createAccess({online:()=>true,logoutIntent:{get:()=>false,set:()=>{}},fetcher:async()=>{await new Promise(r=>release=r);return Response.json(d)}});
 const flight=a.refresh(); a.acceptTabSignOut(matching?binding:other); release(); await flight;
 assert.equal(a.active(),!matching);
});
