import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {AccessError} from '../access-error.mjs';
const sqlFile=new URL('./001-postgres.sql',import.meta.url);
export async function migrationInfo(){const sql=await readFile(sqlFile,'utf8');return {sql,version:1,sha:createHash('sha256').update(sql).digest('hex')}}
// Dedicated migration credentials, never automatically run DDL on startup.
export async function migrate(pool){const c=await pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(71016428)');await c.query('CREATE TABLE IF NOT EXISTS jz_schema(version integer PRIMARY KEY, sha text NOT NULL)');const m=await migrationInfo(),r=await c.query('SELECT version,sha FROM jz_schema ORDER BY version');if(r.rows.length){if(r.rows.length!==1||r.rows[0].version!==m.version||r.rows[0].sha!==m.sha)throw Error('Migration revision mismatch');}else{await c.query(m.sql);await c.query('INSERT INTO jz_schema VALUES($1,$2)',[m.version,m.sha]);}await c.query('COMMIT')}catch(e){await c.query('ROLLBACK').catch(()=>{});throw e}finally{c.release()}}
function translate(sql,args){let i=0;const text=sql.replace(/\?/g,()=>`$${++i}`);if(i!==args.length)throw Error('SQL parameter mismatch');return text}
function normalize(result){return result.rows.map(r=>Object.fromEntries(Object.entries(r).map(([k,v])=>{const f=result.fields?.find(f=>f.name===k);if(f?.dataTypeID===20&&v!==null){const n=Number(v);if(!Number.isSafeInteger(n))throw Error('Unsafe database integer');return [k,n]}return [k,v]})))}
function repo(c,n){return {now:n,async get(sql,...args){return normalize(await c.query(translate(sql,args),args))[0]},async all(sql,...args){return normalize(await c.query(translate(sql,args),args))},async run(sql,...args){return {changes:(await c.query(translate(sql,args),args)).rowCount}}};}
export function postgresStore(pool){return {
 async ready(){const m=await migrationInfo();const r=await pool.query('SELECT version,sha FROM jz_schema ORDER BY version');if(r.rows.length!==1||r.rows[0].version!==m.version||r.rows[0].sha!==m.sha)throw Error('Schema not certified');await this.transact(async()=>true);return true;},
 async transact(fn){const c=await pool.connect();try{await c.query('BEGIN');await c.query("SET LOCAL lock_timeout = '3s'");await c.query("SET LOCAL statement_timeout = '5s'");const guard=normalize(await c.query('SELECT highwater FROM clock_guard WHERE id=1 FOR UPDATE'))[0];const {n}=normalize(await c.query('SELECT floor(extract(epoch from clock_timestamp())*1000)::bigint AS n'))[0];if(!guard||!Number.isSafeInteger(n)||n<guard.highwater)throw new AccessError(503,'CLOCK_UNAVAILABLE');await c.query('UPDATE clock_guard SET highwater=$1 WHERE id=1',[n]);const result=await fn(repo(c,n));await c.query('COMMIT');return result}catch(e){await c.query('ROLLBACK').catch(()=>{});throw e}finally{c.release()}},
 async close(){await pool.end()}
}}
