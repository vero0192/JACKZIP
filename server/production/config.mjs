import {X509Certificate} from 'node:crypto';
// Explicit production settings; never echo secret values in errors.
const fail=k=>{throw new Error(`Invalid production configuration: ${k}`)};
const required=(env,k)=>{const v=env[k];if(typeof v!=='string'||!v||v!==v.trim()||/[\u0000-\u001f]/.test(v))fail(k);return v};
function httpsURL(env,k,{origin=false}={}){let u;try{u=new URL(required(env,k))}catch{fail(k)}if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash||(origin&&u.origin!==u.href.slice(0,-1))||u.hostname==='localhost'||u.hostname.endsWith('.localhost'))fail(k);return origin?u.origin:u.href}
export function loadConfig(env=process.env){
 if(env.NODE_ENV!=='production'||env.JZ_ENABLE_PRODUCTION!=='yes')fail('explicit production enablement');
 if(env.NODE_TLS_REJECT_UNAUTHORIZED==='0')fail('TLS verification');
 const origin=httpsURL(env,'JZ_ORIGIN',{origin:true}),issuer=httpsURL(env,'JZ_OIDC_ISSUER');
 const authorization_endpoint=httpsURL(env,'JZ_OIDC_AUTHORIZATION'),token_endpoint=httpsURL(env,'JZ_OIDC_TOKEN'),jwks_uri=httpsURL(env,'JZ_OIDC_JWKS');
 for(const endpoint of [authorization_endpoint,token_endpoint,jwks_uri])if(new URL(endpoint).origin!==new URL(issuer).origin)fail('OIDC endpoint origin');
 const key=required(env,'JZ_CSRF_KEY_HEX');if(!/^[a-f0-9]{64}$/.test(key)||new Set(key).size<8)fail('JZ_CSRF_KEY_HEX');
 const dsn=required(env,'DATABASE_URL');let db;try{db=new URL(dsn)}catch{fail('DATABASE_URL')}if(!['postgresql:','postgres:'].includes(db.protocol)||!db.hostname||!db.username||!db.password||db.pathname.length<2||db.search||db.hash)fail('DATABASE_URL');
 const ca=required(env,'JZ_DB_CA_PEM_B64');let dbCA;try{dbCA=Buffer.from(ca,'base64').toString('utf8')}catch{fail('JZ_DB_CA_PEM_B64')}try{const cert=new X509Certificate(dbCA);if(!cert.ca||/PRIVATE KEY/.test(dbCA))fail('JZ_DB_CA_PEM_B64')}catch{fail('JZ_DB_CA_PEM_B64')}
 const edge=required(env,'JZ_EDGE_PRIVATE_BIND');if(edge!=='127.0.0.1'&&edge!=='0.0.0.0')fail('JZ_EDGE_PRIVATE_BIND');if(edge==='0.0.0.0'&&env.JZ_PRIVATE_EDGE_CONFIRMED!=='yes')fail('private edge confirmation');
 const port=Number(required(env,'PORT'));if(!Number.isInteger(port)||port<1024||port>65535)fail('PORT');
 const clientId=required(env,'JZ_OIDC_CLIENT_ID'),clientSecret=required(env,'JZ_OIDC_CLIENT_SECRET'),adminAcr=required(env,'JZ_ADMIN_ACR');if(clientSecret.length<24)fail('JZ_OIDC_CLIENT_SECRET');
 return Object.freeze({origin,issuer,authorization_endpoint,token_endpoint,jwks_uri,clientId,clientSecret,adminAcr,csrfKey:Buffer.from(key,'hex'),dsn,dbCA,bind:edge,port,redirectUri:origin+'/auth/callback'});
}
