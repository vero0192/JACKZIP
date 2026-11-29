import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {AccessError} from './access-error.mjs';
export {AccessError};
export function openStore(path,clock=Date.now){
 const db=new DatabaseSync(path);db.exec('PRAGMA busy_timeout=5000; PRAGMA journal_mode=WAL; PRAGMA recursive_triggers=ON;');db.exec(readFileSync(new URL('./migrations/001-local.sql',import.meta.url),'utf8'));
 const run=(sql,...args)=>db.prepare(sql).run(...args), get=(sql,...args)=>db.prepare(sql).get(...args);
 function tx(fn){db.exec('BEGIN IMMEDIATE');try{const v=fn();db.exec('COMMIT');return v}catch(e){db.exec('ROLLBACK');throw e}}
 function now(){const n=clock();if(!Number.isSafeInteger(n)||n<0||!run('UPDATE clock_guard SET highwater=? WHERE id=1 AND highwater<=?',n,n).changes)throw new AccessError(503,'CLOCK_UNAVAILABLE');return n;}
 const audit=(at,event,principal=null,reason=null)=>run('INSERT INTO audit(at,event,principal_id,reason) VALUES(?,?,?,?)',at,event,principal,reason);
 return {db,run,get,tx,now,audit,close:()=>db.close()};
}
