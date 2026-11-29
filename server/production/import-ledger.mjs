// Import of an explicitly selected, audited offline ledger snapshot into an empty target.
// No passwords, sessions, bootstrap values, tokens or rate-limit history are copied.
// Empty-target migration and restored-target reconciliation are separate operations.
function validateLedger(snapshot){
 if(!snapshot||!Array.isArray(snapshot.principals)||!Array.isArray(snapshot.trials)||!Number.isSafeInteger(snapshot.highwater)||snapshot.highwater<0)throw Error('Invalid ledger snapshot');
 const string=v=>typeof v==='string'&&v.isWellFormed()&&v.length>0&&Buffer.byteLength(v)<=256;
 const ids=new Map(),identity=new Set(),trials=new Set();for(const p of snapshot.principals){if(!p||![p.id,p.issuer,p.subject,p.display_name].every(string)||!['ADMIN','VIP','GUEST'].includes(p.role)||!['active','revoked'].includes(p.status)||ids.has(p.id)||identity.has(JSON.stringify([p.issuer,p.subject])))throw Error('Invalid principal ledger');ids.set(p.id,p);identity.add(JSON.stringify([p.issuer,p.subject]));}
 for(const t of snapshot.trials){if(!t||ids.get(t.principal_id)?.role!=='GUEST'||trials.has(t.principal_id)||!Number.isSafeInteger(t.started_at)||!Number.isSafeInteger(t.expires_at)||t.started_at<0||t.started_at>snapshot.highwater||t.expires_at!==t.started_at+3600000||t.policy_version!==1)throw Error('Invalid trial ledger');trials.add(t.principal_id)}
 return {ids,trials};
}
export async function importLedger(store,snapshot,{confirmedEmpty=false}={}){
 if(!confirmedEmpty)throw Error('Explicit empty-target migration required');
 const {ids,trials}=validateLedger(snapshot);
 return store.transact(async d=>{if(d.now<snapshot.highwater)throw Error('Target clock predates ledger');for(const table of ['principals','trials','credentials','sessions','bootstrap','oidc_pending','oidc_verified','rate_limits','audit']){if(await d.get(`SELECT 1 AS present FROM ${table} LIMIT 1`))throw Error('Target is not empty')}
 for(const p of ids.values())await d.run('INSERT INTO principals VALUES(?,?,?,?,?,?)',p.id,p.issuer,p.subject,p.role,p.display_name,p.status);
 for(const t of snapshot.trials)await d.run('INSERT INTO trials(principal_id,started_at,expires_at,policy_version) VALUES(?,?,?,?)',t.principal_id,t.started_at,t.expires_at,t.policy_version);
 await d.run('INSERT INTO audit(at,event,principal_id,reason) VALUES(?,?,?,?)',d.now,'ledger_import',null,'verified_empty_target');return {principals:ids.size,trials:trials.size,credentialsImported:0,sessionsImported:0};});
}

// Offline operator-only helper. Never call on a serving database. The caller must
// independently authenticate a complete final ledger from the fenced source.
// Flags acknowledge operational prerequisites; they do not prove authenticity.
// Missing/conflicting history is a hard stop, not permission to reset trials.
export async function reconcileRestoredLedger(store,snapshot,{isolatedTarget=false,sourceFenced=false,verifiedCompleteSnapshot=false,backupHighwater}={}){
 if(!isolatedTarget||!sourceFenced||!verifiedCompleteSnapshot||!Number.isSafeInteger(backupHighwater)||backupHighwater<0)throw Error('Explicit isolated recovery prerequisites required');
 const {ids}=validateLedger(snapshot);
 if(snapshot.highwater<backupHighwater)throw Error('Ledger predates backup');
 const incomingTrials=new Map(snapshot.trials.map(t=>[t.principal_id,t]));
 // Production creates a Guest principal and its trial atomically. Refuse a
 // recovery ledger that could accidentally grant a fresh trial to a known Guest.
 for(const p of ids.values())if(p.role==='GUEST'&&!incomingTrials.has(p.id))throw Error('Missing Guest trial history');
 return store.transact(async d=>{
  if(d.now<snapshot.highwater)throw Error('Target clock predates ledger');
  const prior=await d.all('SELECT id,issuer,subject,role,display_name,status FROM principals');
  const priorTrials=await d.all('SELECT principal_id,started_at,expires_at,policy_version FROM trials');
  const priorById=new Map(prior.map(p=>[p.id,p])),priorIds=new Set(priorById.keys()),priorTrialIds=new Set(priorTrials.map(t=>t.principal_id));
  for(const old of prior){const next=ids.get(old.id);if(!next||old.issuer!==next.issuer||old.subject!==next.subject||old.role!==next.role||(old.status==='revoked'&&next.status!=='revoked'))throw Error('Conflicting or incomplete principal ledger');}
  for(const old of priorTrials){const next=incomingTrials.get(old.principal_id);if(!next||old.started_at!==next.started_at||old.expires_at!==next.expires_at||old.policy_version!==next.policy_version)throw Error('Conflicting or incomplete trial ledger');}
  let added=0,revoked=0,trialsAdded=0;
  for(const p of ids.values()){if(!priorIds.has(p.id)){await d.run('INSERT INTO principals VALUES(?,?,?,?,?,?)',p.id,p.issuer,p.subject,p.role,p.display_name,p.status);added++;}else{const old=priorById.get(p.id);if(old.status==='active'&&p.status==='revoked'){await d.run('UPDATE principals SET status=? WHERE id=?','revoked',p.id);revoked++;}}}
  for(const t of snapshot.trials){if(!priorTrialIds.has(t.principal_id)){await d.run('INSERT INTO trials(principal_id,started_at,expires_at,policy_version) VALUES(?,?,?,?)',t.principal_id,t.started_at,t.expires_at,t.policy_version);trialsAdded++;}}
  // A restored credential or browser binding could have been revoked/rotated
  // after the backup. Never resume those secrets. Keep existing rate limits.
  for(const table of ['sessions','credentials','oidc_pending','oidc_verified','bootstrap'])await d.run(`DELETE FROM ${table}`);
  await d.run('INSERT INTO audit(at,event,principal_id,reason) VALUES(?,?,?,?)',d.now,'ledger_recovery',null,'isolated_reconciliation_requires_reissue');
  return {principalsAdded:added,principalsRevoked:revoked,trialsAdded,sessionsInvalidated:true,credentialsInvalidated:true,requiresCredentialReissue:true};
 });
}
