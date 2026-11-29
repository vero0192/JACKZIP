// Import of an explicitly selected, audited offline ledger snapshot into an empty target.
// No passwords, sessions, bootstrap values, tokens or rate-limit history are copied.
// This is NOT a backup-recovery algorithm: post-snapshot reconciliation is a separate gate.
export async function importLedger(store,snapshot,{confirmedEmpty=false}={}){
 if(!confirmedEmpty||!snapshot||!Array.isArray(snapshot.principals)||!Array.isArray(snapshot.trials)||!Number.isSafeInteger(snapshot.highwater)||snapshot.highwater<0)throw Error('Explicit empty-target migration required');
 const string=v=>typeof v==='string'&&v.isWellFormed()&&v.length>0&&Buffer.byteLength(v)<=256;
 const ids=new Map(),identity=new Set(),trials=new Set();for(const p of snapshot.principals){if(!p||![p.id,p.issuer,p.subject,p.display_name].every(string)||!['ADMIN','VIP','GUEST'].includes(p.role)||!['active','revoked'].includes(p.status)||ids.has(p.id)||identity.has(JSON.stringify([p.issuer,p.subject])))throw Error('Invalid principal ledger');ids.set(p.id,p);identity.add(JSON.stringify([p.issuer,p.subject]));}
 for(const t of snapshot.trials){if(!t||ids.get(t.principal_id)?.role!=='GUEST'||trials.has(t.principal_id)||!Number.isSafeInteger(t.started_at)||!Number.isSafeInteger(t.expires_at)||t.started_at<0||t.started_at>snapshot.highwater||t.expires_at!==t.started_at+3600000||t.policy_version!==1)throw Error('Invalid trial ledger');trials.add(t.principal_id)}
 return store.transact(async d=>{if(d.now<snapshot.highwater)throw Error('Target clock predates ledger');for(const table of ['principals','trials','credentials','sessions','bootstrap','oidc_pending','oidc_verified','rate_limits','audit']){if(await d.get(`SELECT 1 AS present FROM ${table} LIMIT 1`))throw Error('Target is not empty')}
 for(const p of ids.values())await d.run('INSERT INTO principals VALUES(?,?,?,?,?,?)',p.id,p.issuer,p.subject,p.role,p.display_name,p.status);
 for(const t of snapshot.trials)await d.run('INSERT INTO trials(principal_id,started_at,expires_at,policy_version) VALUES(?,?,?,?)',t.principal_id,t.started_at,t.expires_at,t.policy_version);
 await d.run('INSERT INTO audit(at,event,principal_id,reason) VALUES(?,?,?,?)',d.now,'ledger_import',null,'verified_empty_target');return {principals:ids.size,trials:trials.size,credentialsImported:0,sessionsImported:0};});
}
