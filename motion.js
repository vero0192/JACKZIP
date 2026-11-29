// Presentation-only state. No authority, raw source, ZIP values or credentials.
const integer=n=>Number.isSafeInteger(n)&&n>=0;
export const initialMotionState=()=>({generation:-1,run:-1,access:'locked',phase:'idle',errorKind:null,shellReady:false,authPending:false,warning:null,role:null,preview:null,postal:0,postalTotal:0,acs:0,acsTotal:0,acsRequested:0,failed:0,ranked:0,unresolved:0,stack:false,visible:true,enabled:true});
const terminal=new Set(['ready','partial','empty','error','canceled','selection']);
export function reduceMotion(s,e){
 const next=(patch)=>({...s,...patch});
 if(e.type==='SHELL_READY')return s.shellReady?s:next({shellReady:true});
 if(e.type==='VISIBILITY_CHANGED')return next({visible:!!e.visible});
 if(e.type==='FX_PREFERENCE_CHANGED')return next({enabled:!!e.enabled});
 if(!integer(e.generation)||e.generation<s.generation)return s;
 if(e.type==='ACCESS_LOCKED'||e.type==='ACCESS_ACTIVE'||e.type==='ACCESS_CHECKING'){
  const access=e.type==='ACCESS_ACTIVE'?'active':e.type==='ACCESS_CHECKING'?'checking':'locked';
  if(e.generation===s.generation&&access===s.access)return s;
  if(e.generation===s.generation&&s.access==='locked'&&access!=='locked')return s;
  return {...initialMotionState(),generation:e.generation,run:integer(e.run)?e.run:s.run,access,role:access==='active'&&['ADMIN','VIP','GUEST'].includes(e.role)?e.role:null,shellReady:s.shellReady,visible:s.visible,enabled:s.enabled};
 }
 if(e.generation===s.generation&&e.type==='AUTH_REQUESTED'&&s.access!=='active')return s.authPending?s:next({authPending:true});
 if(e.generation===s.generation&&e.type==='AUTH_FINISHED')return s.authPending?next({authPending:false}):s;
 if(e.generation!==s.generation||s.access!=='active'||!integer(e.run)||e.run<s.run)return s;
 if(e.type==='RUN_CANCELED'&&e.run===s.run&&terminal.has(s.phase))return s;
 if(e.type==='RUN_CANCELED')return next({run:e.run,phase:'canceled',preview:null,postal:0,postalTotal:0,acs:0,acsTotal:0,acsRequested:0,failed:0,ranked:0,unresolved:0,stack:false});
 if(e.type==='RUN_BEGIN'&&e.run===s.run&&s.phase!=='idle')return s;
 if(e.type==='RUN_BEGIN')return next({run:e.run,phase:'authorizing',errorKind:null,postal:0,postalTotal:0,acs:0,acsTotal:0,acsRequested:0,failed:0,ranked:0,unresolved:0,stack:false});
 if(e.type==='SOURCE_EDITED'&&e.run===s.run&&s.phase==='canceled')return next({phase:'idle',preview:'queued'});
 if(e.type==='PARSE_BEGIN'&&e.run===s.run)return next({preview:'reading'});
 if(e.type==='PARSE_SETTLED'&&e.run===s.run&&s.preview==='reading'&&[e.unique,e.occurrences,e.review].every(integer))return next({preview:{unique:e.unique,occurrences:e.occurrences,review:e.review}});
 if(e.run!==s.run)return s;
 if(e.type==='GUEST_WARNING'&&s.role==='GUEST'&&[900,300,60].includes(e.threshold))return s.warning!==null&&s.warning<=e.threshold?s:next({warning:e.threshold});
 if(e.type==='WORKSPACE_AUTHORIZING')return s;
 if(e.type==='COMMAND_INVALID')return next({phase:'error',errorKind:'command',stack:false});
 if(e.type==='STACK_CLOSE')return s.stack?next({stack:false}):s;
 if(e.type==='STACK_OPEN')return s.ranked>0&&['ready','partial','selection'].includes(s.phase)&&!s.stack?next({stack:true}):s;
 if(terminal.has(s.phase)||s.phase==='idle')return s;
 switch(e.type){
 case 'POSTAL_BEGIN':return s.phase==='authorizing'?next({phase:'postal',postalTotal:integer(e.total)?e.total:0}):s;
 case 'POSTAL_SETTLED_BATCH':return s.phase==='postal'&&integer(e.completed)&&e.completed>s.postal&&e.completed<=s.postalTotal?next({postal:e.completed}):s;
 case 'ACS_REQUEST':return ((s.phase==='postal'&&s.postalTotal>0&&s.postal===s.postalTotal)||s.phase==='acs')&&integer(e.batch)&&integer(e.total)&&e.batch===s.acs+1&&e.batch!==s.acsRequested&&e.batch<=e.total&&(!s.acsTotal||s.acsTotal===e.total)?next({phase:'acs',acsTotal:e.total,acsRequested:e.batch}):s;
 case 'ACS_BATCH_SETTLED':return s.phase==='acs'&&e.batch===s.acs+1&&e.batch===s.acsRequested&&e.total===s.acsTotal?next({acs:e.batch}):s;
 case 'CONTEXT_RESOLVED':return s.phase==='acs'&&s.acs===s.acsTotal&&s.acsTotal>0?next({phase:'context'}):s;
 case 'RANK_BEGIN':return s.phase==='context'?next({phase:'ranking'}):s;
 case 'RESULTS_COMMITTED':return s.phase==='ranking'&&[e.ranked,e.unresolved,e.failed].every(integer)?next({phase:'committed',ranked:e.ranked,unresolved:e.unresolved,failed:e.failed}):s;
 case 'SELECTION_COMMITTED':return s.phase==='authorizing'&&[e.ranked,e.unresolved,e.failed].every(integer)?next({phase:e.failed?'partial':e.ranked?'selection':'empty',ranked:e.ranked,unresolved:e.unresolved,failed:e.failed}):s;
 case 'OUTCOME_READY':return s.phase==='committed'&&s.ranked>0&&!s.failed?next({phase:'ready'}):s;
 case 'OUTCOME_PARTIAL':return s.phase==='committed'&&s.failed>0?next({phase:'partial'}):s;
 case 'OUTCOME_EMPTY':return s.phase==='committed'&&!s.ranked&&!s.failed?next({phase:'empty'}):s;
 case 'OUTCOME_ERROR':return next({phase:'error',errorKind:'lookup'});
 default:return s;
 }
}
// Presentation copy contains only reducer-owned counters and enumerated states.
export function signalCopy(s){
 if(s.access!=='active')return {title:'ACCESS LOCKED',detail:'Verify access to continue.',phase:'locked'};
 const p=s.preview;
 if(p==='queued')return {title:'SOURCE UPDATED',detail:'Waiting to check local input.',phase:'idle'};
 if(p==='reading')return {title:'READING SOURCE',detail:'Checking local geographic input.',phase:'reading'};
 if(s.phase==='idle'||s.phase==='canceled'&&p&&typeof p==='object')return {title:p?.unique?'ZIP SIGNALS FOUND':'READY',detail:p&&typeof p==='object'?`${p.unique} ready · ${p.occurrences} occurrences · ${p.review} review`:'Paste geographic source to begin.',phase:p?.unique?'preview':'idle'};
 const labels={authorizing:['VERIFYING ACCESS','Checking authorization for this request.'],postal:['VERIFYING GEOGRAPHY',`${s.postal} of ${s.postalTotal} ZIPs processed · postal lookup`],acs:['QUERYING ACS',`Batch ${s.acsRequested} of ${s.acsTotal} · ${s.acs} settled`],context:['RESOLVING CONTEXT','Combining returned geographic and ACS evidence.'],ranking:['RANKING RESULTS','Sorting available canonical estimates.'],committed:['RESULTS COMMITTED',`${s.ranked} selected · ${s.unresolved} review`],ready:['INTELLIGENCE READY',`${s.ranked} selected · ${s.unresolved} review`],selection:['SELECTION READY',`${s.ranked} selected · ${s.unresolved} review · cached data`],partial:['PARTIAL RESULTS',`${s.ranked} selected · ${s.failed} retry · ${s.unresolved} review`],empty:['NO MATCH',`${s.unresolved} review · no ranked selection`],error:[s.errorKind==='command'?'INVALID COMMAND':'CHECK REQUEST','See the command or lookup message.'],canceled:['CANCELED','Source retained. Run again when ready.']};
 const [title,detail]=labels[s.phase]||['READY','Paste geographic source to begin.'];return {title,detail,phase:s.phase};
}
// Bounded finite effects; only animations owned by this registry are canceled.
export function createEffectScope({allowed=()=>true,limit=()=>12}={}){
 const owned=new Map();let epoch=0;
 const clear=()=>{epoch++;for(const cleanup of [...owned.values()])cleanup();owned.clear()};
 function animate(el,frames,options={},remove=false){
  if(!el||!allowed()||owned.size>=Math.max(0,Math.min(24,limit()))||typeof el.animate!=='function'){if(remove)el?.remove();return false}
  let a;try{a=el.animate(frames,{...options,iterations:1,fill:'none'})}catch{if(remove)el.remove();return false}
  const current=epoch;let disposed=false;const cleanup=()=>{if(disposed)return;disposed=true;owned.delete(a);try{a.cancel()}catch{}if(remove)el.remove()};
  owned.set(a,cleanup);Promise.resolve(a.finished).then(()=>{if(current===epoch)cleanup()},()=>{if(current===epoch)cleanup()});return true;
 }
 return {animate,clear,size:()=>owned.size};
}
const media=()=>globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
const motionPreferred=()=>typeof document!=='undefined'&&!media()?.matches&&!document.documentElement.classList.contains('no-motion');
export function motionAllowed(){return motionPreferred()&&!document.hidden}
const effects=createEffectScope({allowed:motionAllowed,limit:()=>globalThis.innerWidth<=720?12:24});
const controllers=new Set();
export function stopMotion(){effects.clear();for(const c of controllers)c()}
export function setMotionEnabled(enabled){document.documentElement.classList.toggle('no-motion',!enabled);if(!enabled)stopMotion()}
export function popSpeech(el){effects.animate(el,[{opacity:.85},{opacity:1}],{duration:120})}
// Retained explicit compatibility helpers; application processing uses semantic events instead.
export function emitJaxFx(container,count=1,color='acid'){
 if(!container||!motionAllowed())return;const colors={acid:'#dfff4f',blue:'#5965ff',coral:'#ff6657',bone:'#f1ebdd'};
 for(let i=0;i<Math.min(12,count);i++){const dot=document.createElement('i');dot.className='fx-dot';dot.style.cssText=`background:${colors[color]||colors.acid};left:${35+i*2}%;top:48%;animation:none`;dot.setAttribute('aria-hidden','true');container.append(dot);effects.animate(dot,[{opacity:.65,transform:'translateY(0)'},{opacity:0,transform:'translateY(-12px)'}],{duration:240},true)}
}
export function burstResult(container){emitJaxFx(container,1)}
export function revealResult(el){effects.animate(el,[{opacity:.85,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:320,easing:'cubic-bezier(.2,.8,.2,1)'})}
export async function countMoney(el,value,formatter){if(el)el.textContent=formatter(value)}
export function setupStackObserver(container,cards,onIndex){
 if(!container||!cards.length||typeof IntersectionObserver==='undefined')return ()=>{};
 let alive=true,last=-1;const ratios=new Map(),root=container.closest?.('.stack-overlay')||null;
 const observer=new IntersectionObserver(entries=>{if(!alive||document.hidden)return;for(const e of entries){if(e.isIntersecting&&e.intersectionRatio>0)ratios.set(e.target,e.intersectionRatio);else ratios.delete(e.target)}const best=[...ratios].sort((a,b)=>b[1]-a[1]||Number(a[0].dataset.index)-Number(b[0].dataset.index))[0];if(best){const i=Number(best[0].dataset.index)||0;if(i!==last){last=i;onIndex?.(i)}}},{root,rootMargin:'-72px 0px 0px 0px',threshold:[0,.25,.35,.55,.75,1]});cards.forEach(card=>observer.observe(card));return ()=>{alive=false;ratios.clear();observer.disconnect()};
}
export function createMotionController({stage,stageLane,compact,compactLane,compactNode,result,stack,welcome,onState=()=>{}}={}){
 let state=initialMotionState();const visible=new Set(),scopes=new Map();const mq=media();let disposed=false;
 const allowed=el=>!disposed&&state.access==='active'&&state.visible&&state.enabled&&motionAllowed()&&visible.has(el);
 for(const el of [stage,compact,result,stack,welcome])if(el)scopes.set(el,createEffectScope({allowed:()=>allowed(el),limit:()=>1}));
 const clear=()=>{for(const scope of scopes.values())scope.clear()};controllers.add(clear);
 const observer=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{if(disposed)return;for(const e of entries){if(e.isIntersecting)visible.add(e.target);else {visible.delete(e.target);scopes.get(e.target)?.clear()}}}):null;
 for(const el of scopes.keys())observer?.observe(el);
 // A newly unhidden surface may not have received its first observer entry yet.
 // Only use synchronous geometry for explicit entrance/open events, never batch polling.
 function prime(el){if(!el?.getBoundingClientRect)return;const r=el.getBoundingClientRect();if(r.width>0&&r.height>0&&r.bottom>0&&r.right>0&&r.top<globalThis.innerHeight&&r.left<globalThis.innerWidth)visible.add(el)}
 function play(el,frames,duration,target=el){if(!allowed(el)||!target)return;clear();scopes.get(el)?.animate(target,frames,{duration,easing:'cubic-bezier(.2,.8,.2,1)'})}
 function scan(){const anchor=allowed(compact)?compact:stage,lane=anchor===compact?compactLane:stageLane;play(anchor,lane?[{transform:'translateX(-110%)',opacity:0},{opacity:.8,offset:.2},{transform:'translateX(110%)',opacity:0}]:[{opacity:.94},{opacity:1}],220,lane||anchor)}
 function dispatch(event){if(disposed)return state;const previous=state;state=reduceMotion(state,event);if(previous===state)return state;
  if(state.generation!==previous.generation||state.run!==previous.run||state.access!=='active'||!state.visible||!state.enabled||state.phase!==previous.phase||event.type==='STACK_CLOSE')clear();
  // Observer/WAAPI are optional presentation capabilities, never an authority dependency.
  try{onState(state,event)}catch{clear()}
  if(event.type==='ACCESS_ACTIVE'&&event.fresh===true&&state.access==='active'&&previous.generation!==state.generation){prime(welcome);play(welcome,[{opacity:.84,transform:'translateY(3px)'},{opacity:1,transform:'none'}],state.role==='GUEST'?200:240)}
  if(['PARSE_BEGIN','POSTAL_BEGIN','ACS_REQUEST','RANK_BEGIN'].includes(event.type))scan();
  if(event.type==='PARSE_SETTLED'&&state.preview?.unique>0&&compactNode)play(compact,[{opacity:.5},{opacity:1}],140,compactNode);
  if(event.type==='OUTCOME_READY'&&state.phase==='ready'){prime(result);const anchor=allowed(result)?result:compact;play(anchor,[{opacity:.88,transform:'translateY(3px)'},{opacity:1,transform:'none'}],320)}
  if(event.type==='STACK_OPEN'&&state.stack&&!previous.stack){prime(stack);const card=stack?.querySelector?.('.stack-card');play(stack,[{opacity:.93,transform:'translateY(4px)'},{opacity:1,transform:'none'}],200,card||stack)}
  return state;
 }
 const preference=()=>{if(!motionAllowed())stopMotion();dispatch({type:'FX_PREFERENCE_CHANGED',enabled:motionPreferred()})};const visibility=()=>{if(document.hidden)stopMotion();dispatch({type:'VISIBILITY_CHANGED',visible:!document.hidden})};
 mq?.addEventListener?.('change',preference);document.addEventListener('visibilitychange',visibility);
 return {dispatch,snapshot:()=>state,ownedCount:()=>[...scopes.values()].reduce((n,s)=>n+s.size(),0),dispose(){if(disposed)return;disposed=true;observer?.disconnect();mq?.removeEventListener?.('change',preference);document.removeEventListener('visibilitychange',visibility);clear();controllers.delete(clear);visible.clear();scopes.clear()}};
}
