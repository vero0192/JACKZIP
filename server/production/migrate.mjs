import {loadConfig} from './config.mjs';import {migrate} from './postgres.mjs';
async function main(){const c=loadConfig();if(process.env.JZ_ALLOW_MIGRATION!=='yes')throw Error('Migration not authorized');const pg=await import('pg');const pool=new pg.Pool({connectionString:c.dsn,ssl:{ca:c.dbCA,rejectUnauthorized:true},max:1,connectionTimeoutMillis:3000});try{await migrate(pool);console.log('Migration verified')}finally{await pool.end()}}
main().catch(()=>{console.error('Migration refused or failed');process.exitCode=1});
