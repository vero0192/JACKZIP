// Server-authorized client state. No bearer tokens, account roles or raw source persisted.
export class AccessFault extends Error{
 constructor(code='ACCESS_REQUIRED',message='Sign in to continue.'){super(message);this.name='AccessFault';this.code=code;}
}
const authorityErrors=new Set(['SESSION_REQUIRED','SESSION_EXPIRED','TRIAL_EXPIRED','CSRF_DENIED','ORIGIN_DENIED','AUTH_DENIED']);
const roles=new Set(['ADMIN','VIP','GUEST']);
const clock=()=>performance.now();
const bindingPattern=/^[a-f0-9]{64}$/;
// This binding distinguishes sessions across tabs. It cannot authenticate a request.
const pendingStorage={
 get(){try{const v=globalThis.sessionStorage?.getItem('jz-signout-pending');return v==='1'||(bindingPattern.test(v)?v:false)}catch{return false}},
 set(v){try{if(v)globalThis.sessionStorage?.setItem('jz-signout-pending',v===true?'1':v);else globalThis.sessionStorage?.removeItem('jz-signout-pending')}catch{}}
};
export function createAccess({fetcher=(...a)=>fetch(...a),mono=clock,wall=Date.now,online=()=>navigator.onLine,notify=()=>{},logoutIntent=pendingStorage,navigate=url=>location.assign(url),onConfirmedSignOut=()=>{}}={}){
 let guestVerified=false,session=null,deadline=null,generation=0,phase='checking',reason='CHECKING SESSION',csrf=null,flight=null,authBusy=false,logoutPending=logoutIntent.get(),sessionChanged=false,warningSet=new Set(),warningKey='',controllers=new Set(),revokedDuringVerification=new Set();
 const snapshot=()=>({phase,reason,guestVerified,role:session?.role??null,principalId:session?.principalId??null,displayName:session?.displayName??'',generation,authBusy,remaining:session?.role==='GUEST'&&deadline?Math.max(0,Math.ceil(left()/1000)):null,trialExpiresAt:session?.trialExpiresAt??null});
 const emit=(warning=null)=>notify(snapshot(),warning);
 function pending(v){logoutPending=v;logoutIntent.set(v)}
 function left(){return deadline?deadline.duration-Math.max(0,mono()-deadline.mono,wall()-deadline.wall):0}
 function lock(code='ACCESS_REQUIRED',text='Sign in to continue.'){generation++;for(const c of controllers)c.abort();controllers.clear();session=null;guestVerified=false;deadline=null;csrf=null;phase='locked';reason=text;emit();}
 function active(){if(phase!=='active')return false;if(!online()){lock('OFFLINE','OFFLINE — reconnect to verify access.');return false}if(left()<=0){const guest=session.role==='GUEST';lock(guest?'TRIAL_EXPIRED':'SESSION_EXPIRED',guest?'TRIAL SESSION COMPLETE':'SESSION EXPIRED');return false}return true}
 function capture(){if(!active())throw new AccessFault();return generation}
 function assertCurrent(g){if(!active()||g!==generation)throw new AccessFault('STALE_ACCESS','Access changed. Sign in again.');}
 function tick(){if(!active())return;let warning=null;if(session.role==='GUEST'){const sec=Math.ceil(left()/1000);for(const [threshold,label] of [[900,'15 minutes remaining'],[300,'5 minutes remaining'],[60,'1 minute remaining']])if(sec<=threshold&&!warningSet.has(threshold)){warningSet.add(threshold);warning=label}}emit(warning)}
 async function raw(path,body,{signal,token=csrf}={}){const controller=new AbortController();controllers.add(controller);const abort=()=>controller.abort();if(signal?.aborted)abort();signal?.addEventListener('abort',abort,{once:true});const start=mono(),wallStart=wall();const timeout=setTimeout(abort,path.startsWith("/enrichment/")?65000:15000);try{const response=await fetcher('/api/v1'+path,{method:body===undefined?'GET':'POST',credentials:'same-origin',cache:'no-store',redirect:'error',signal:controller.signal,headers:body===undefined?{Accept:'application/json'}:{Accept:'application/json','Content-Type':'application/json','X-JZ-CSRF':token||''},...(body===undefined?{}:{body:JSON.stringify(body)})});const data=await response.json();if(controller.signal.aborted)throw new DOMException("Aborted","AbortError");if(!response.ok)throw new AccessFault(data.code||'SERVICE_UNAVAILABLE',data.message||'Request denied.');return {data,elapsed:Math.max(0,mono()-start,wall()-wallStart)};}catch(e){if(e instanceof AccessFault||e.name==='AbortError')throw e;throw new AccessFault('NETWORK','Access service unavailable.');}finally{clearTimeout(timeout);controllers.delete(controller);signal?.removeEventListener('abort',abort)}}
 function accept({data:d,elapsed}){if(!d||typeof d.csrfToken!=='string'||!d.csrfToken||!Number.isFinite(d.serverNow))throw new AccessFault('SESSION_SCHEMA','Invalid session response.');if(d.state!=='active'){if(!['anonymous','expired'].includes(d.state))throw new AccessFault('SESSION_SCHEMA');lock(d.code,d.state==='expired'?'TRIAL SESSION COMPLETE':'SELECT YOUR ACCESS');csrf=d.csrfToken;guestVerified=d.guestVerified===true;emit();return snapshot()}
  if(!roles.has(d.role)||typeof d.principalId!=='string'||!d.principalId||typeof d.displayName!=='string'||!Number.isFinite(d.sessionExpiresAt)||!Number.isFinite(d.issuedAt)||!['workspace','enrich','copy','export'].every(k=>d.capabilities?.[k]===true))throw new AccessFault('SESSION_SCHEMA');
  if(revokedDuringVerification.has(d.logoutBinding)){lock('SESSION_REQUIRED','SIGNED OUT IN ANOTHER TAB');return snapshot()}
  if(d.role==='GUEST'&&(!Number.isFinite(d.trialStartedAt)||!Number.isFinite(d.trialExpiresAt)||d.trialExpiresAt-d.trialStartedAt!==3600000||d.serverNow<d.trialStartedAt))throw new AccessFault('SESSION_SCHEMA');
  const until=Math.min(d.sessionExpiresAt,d.role==='GUEST'?d.trialExpiresAt:Infinity);const duration=until-d.serverNow-elapsed;if(duration<=0){lock('SESSION_EXPIRED',d.role==='GUEST'?'TRIAL SESSION COMPLETE':'SESSION EXPIRED');return snapshot()}
  if(!session||session.principalId!==d.principalId||session.role!==d.role||session.csrfToken!==d.csrfToken){generation++;for(const c of controllers)c.abort();controllers.clear()}
  const key=d.principalId+':'+d.trialExpiresAt;if(warningKey!==key){warningSet=new Set();warningKey=key}
  session=d;guestVerified=false;csrf=d.csrfToken;deadline={duration,mono:mono(),wall:wall()};phase='active';reason='ACCESS VERIFIED';tick();return snapshot();
 }
 async function refresh({explicit=false}={}){if(sessionChanged&&!explicit)return snapshot();if(explicit)sessionChanged=false;if(flight){const g=generation;await flight;if(g!==generation||phase!=="active"&&!csrf)return refresh();return snapshot()}if(authBusy)return snapshot();if(logoutPending){lock('LOGOUT_PENDING','Sign-out not confirmed. Retry sign-out.');return snapshot()}if(!online()){lock('OFFLINE','OFFLINE — reconnect to verify access.');return snapshot()}const g=generation;flight=(async()=>{try{const r=await raw('/session');if(g!==generation)return snapshot();return accept(r)}catch(e){if(g===generation)lock(e.code,'Unable to verify access. Reconnect or retry.');return snapshot()}finally{flight=null;if(!authBusy)revokedDuringVerification.clear()}})();return flight}
 async function login(role,credentials={},proofProvider){if(authBusy||logoutPending)throw new AccessFault('BUSY','Complete the current access action.');if(flight)await flight;if(authBusy||logoutPending)throw new AccessFault('BUSY');if(!online())throw new AccessFault('OFFLINE');if(!csrf){await refresh({explicit:true});if(authBusy||logoutPending)throw new AccessFault("BUSY");if(!csrf)throw new AccessFault('ACCESS_REQUIRED','Cannot verify access. Retry.')}
  authBusy=true;const g=generation,token=csrf;emit();try{let result;if(role==='VIP')result=await raw('/auth/vip',{username:credentials.username,password:credentials.password},{token});else if(role==='ADMIN'||role==='GUEST'){if(typeof proofProvider!=='function'){if(role==='GUEST'&&guestVerified){result=await raw('/guest/activate',{start:true},{token});}else{const r=await raw(role==='ADMIN'?'/auth/admin/start':'/auth/oidc/start',role==='ADMIN'?{}:{role},{token});if(g!==generation||!online())throw new AccessFault('STALE_ACCESS');let u;try{u=new URL(r.data.redirect)}catch{throw new AccessFault('IDENTITY_NOT_CONFIGURED')}if(u.protocol!=='https:'||u.username||u.password||u.hash)throw new AccessFault('SESSION_SCHEMA');navigate(u.href);return snapshot();}}else{const proof=await proofProvider({role,csrfToken:token});if(g!==generation||!online())throw new AccessFault('STALE_ACCESS');result=await raw(role==='ADMIN'?'/auth/admin/complete':'/guest/start',role==='ADMIN'?{proof}:{proof,start:true},{token});}}else throw new AccessFault('INVALID_ROLE');if(g!==generation||!online())throw new AccessFault('STALE_ACCESS');if(result.data?.state!=='active'||result.data.role!==role)throw new AccessFault('SESSION_SCHEMA');return accept(result)}catch(e){if(g===generation){if(e.code==='TRIAL_EXPIRED')lock(e.code,'TRIAL SESSION COMPLETE');else if(e.code==='CSRF_DENIED'||e.code==='NETWORK'||e.name==='AbortError'||e.code==='SESSION_SCHEMA')lock(e.code,'Access verification interrupted. Retry.');}throw e}finally{authBusy=false;if(!flight)revokedDuringVerification.clear();emit()}}
 async function logout(){
  if(authBusy)return;
  const target=logoutPending||(bindingPattern.test(session?.logoutBinding)?session.logoutBinding:false);
  const currentCsrf=logoutPending?null:session?.csrfToken;
  authBusy=true;
  pending(target||true);
  lock('LOGOUT_PENDING','Signing out…');
  try{
   if(flight)await flight;
   const {data}=await raw('/session');
   if(!['active','anonymous','expired'].includes(data.state))throw new AccessFault('SESSION_SCHEMA');
   if(data.state==='active'){
    const sameSession=typeof target==='string'?target===data.logoutBinding:currentCsrf&&currentCsrf===data.csrfToken;
    if(!sameSession){
     sessionChanged=true;
     pending(false);
     reason='The browser session changed. Check access to continue.';
     return;
    }
    await raw('/session/logout',{}, {token:data.csrfToken});
    if(bindingPattern.test(data.logoutBinding)){try{onConfirmedSignOut(data.logoutBinding)}catch{/* server already confirmed sign-out */}}
   }
   pending(false);
   reason='SIGNED OUT';
  }catch{reason='Sign-out not confirmed. Retry sign-out.'}
  finally{
   authBusy=false;
   if(!flight)revokedDuringVerification.clear();
   emit();
   if(!logoutPending&&!sessionChanged)await refresh();
  }
 }
 function acceptTabSignOut(binding){
  if(typeof binding!=='string'||!bindingPattern.test(binding))return false;
  // A response already in flight may still contain the revoked binding.
  if(flight||authBusy){
   revokedDuringVerification.add(binding);
   if(revokedDuringVerification.size>128){lock('SESSION_REQUIRED','Rechecking access after session changes.');revokedDuringVerification.clear();return true;}
  }
  if(session?.logoutBinding!==binding)return false;
  lock('SESSION_REQUIRED','SIGNED OUT IN ANOTHER TAB');
  return true;
 }
 async function protectedPost(path,body,{signal,generation:g=capture()}={}){assertCurrent(g);try{const r=await raw(path,body,{signal});assertCurrent(g);return r.data}catch(e){if(g===generation&&(authorityErrors.has(e.code)||e.code==='NETWORK'||(!signal?.aborted&&e.name==='AbortError')))lock(e.code,e.code==='TRIAL_EXPIRED'?'TRIAL SESSION COMPLETE':'Access verification interrupted. Reconnect or sign in.');throw e}}
 async function authorize(action,g=capture()){const d=await protectedPost('/session/authorize-action',{action},{generation:g});if(d.authorized!==true)throw new AccessFault('ACTION_DENIED');assertCurrent(g);return g}
 return {snapshot,active,capture,assertCurrent,tick,refresh,login,logout,lock,acceptTabSignOut,protectedPost,authorize,get logoutPending(){return Boolean(logoutPending)}};
}
