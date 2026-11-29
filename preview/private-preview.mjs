// Synthetic-only private development preview. NEVER included in release allowlist.
import {randomBytes} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createProductionService} from '../server/production/service.mjs';
import {createOriginServer,loadRuntime} from '../server/production/http.mjs';
import {sqliteFixture,syntheticConfig} from '../tests-production/fixtures.mjs';
import {hashPassword,verifyPassword} from '../server/password.mjs';
import {fixtureTransport} from '../server/tests/helpers.mjs';

export function codespaceOrigin(env=process.env){
 if(env.CODESPACES!=='true'||env.JZ_PREVIEW_PRIVATE_CONFIRMED!=='yes'||env.JZ_ENABLE_PRODUCTION==='yes'||env.NODE_ENV==='production')throw Error('Private Codespaces preview confirmation required');
 const name=env.CODESPACE_NAME,domain=env.GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN;
 if(!name||!domain||!/^[a-z0-9-]+$/.test(name)||!/^([a-z0-9-]+\.)+[a-z0-9-]+$/.test(domain))throw Error('Missing verified Codespaces forwarding environment');
 return `https://${name}-4173.${domain}`;
}
export async function makePrivatePreview(release,origin){
 const manifest=JSON.parse(await readFile(join(release,'RELEASE_MANIFEST.json'),'utf8'));
 if(manifest.status!=='UNCERTIFIED')throw Error('Use an isolated uncertified development artifact only');
 const runtime=await loadRuntime(join(release,'runtime'),manifest);
 const label='<p style="padding:10px;border:1px solid #FF6657;color:#F1EBDD;background:#171A1E;font-weight:600" role="note">PRIVATE DEV PREVIEW · SYNTHETIC DATA ONLY · NOT PRODUCTION · VIP FIXTURE ONLY</p>';
 let html=runtime.get('/index.html').b.toString('utf8');
 for(const marker of ['<div class="access-panel">','<div class="access-session" id="accessSession">','id="accessAdmin"','id="accessGuest"'])if(!html.includes(marker))throw Error('Preview markup anchors changed');
 html=html.replace('<div class="access-panel">','<div class="access-panel">'+label).replace('<div class="access-session" id="accessSession">',label+'<div class="access-session" id="accessSession">').replace('id="accessAdmin"','id="accessAdmin" disabled hidden style="display:none!important" aria-disabled="true"').replace('id="accessGuest"','id="accessGuest" disabled hidden style="display:none!important" aria-disabled="true"').replace(/\s*<link rel="manifest"[^>]+>/,'');
 const index={b:Buffer.from(html),type:'text/html; charset=utf-8'};runtime.set('/index.html',index);runtime.set('/',index);
 // No service worker or install manifest on synthetic preview origin. No fixture proof endpoint.
 runtime.delete('/sw.js');runtime.delete('/manifest.webmanifest');
 const config=syntheticConfig(origin),store=sqliteFixture(':memory:',Date.now),password=randomBytes(24).toString('base64url');
 const inner=await createProductionService({config,store,oidc:{async exchange(){throw Error('OIDC disabled in preview')}},passwords:{hash:hashPassword,verify:verifyPassword},transport:fixtureTransport});
 await inner.provision({id:'preview-vip',issuer:'fixture-only',subject:'preview-vip',role:'VIP',displayName:'Synthetic Preview',username:'PreviewVIP',password});
 // Block synthetic identity start/callback/Guest activation at server, not just in UI.
 const service={ready:()=>inner.ready(),close:()=>inner.close(),handle(req){const p=new URL(req.url).pathname;if(p==='/auth/callback'||p.startsWith('/api/v1/auth/oidc/')||p.startsWith('/api/v1/auth/admin/')||p.startsWith('/api/v1/guest/'))return Promise.resolve(Response.json({code:'PREVIEW_IDENTITY_DISABLED'},{status:403,headers:{'Cache-Control':'no-store'}}));return inner.handle(req)}};
 return {service,runtime,username:'PreviewVIP',password};
}
async function main(){
 if(!process.stdout.isTTY||!process.stdin.isTTY)throw Error('Interactive private terminal required; do not run in CI or capture credentials in logs');
 const origin=codespaceOrigin(),release=resolve(process.argv[2]||'release-local');
 const f=await makePrivatePreview(release,origin),server=createOriginServer({service:f.service,origin,runtime:f.runtime,edge:true});
 await new Promise((r,j)=>{server.once('error',j);server.listen(4173,'127.0.0.1',r)});
 console.log('SYNTHETIC PREVIEW ONLY; confirm forwarded port 4173 is PRIVATE. Do not expose to the public.');
 console.log('Open the private forwarded port in the Ports tab.');
 console.log('Ephemeral fixture username:',f.username,'\nEphemeral fixture password:',f.password);
 let closing=false;const stop=()=>{if(closing)return;closing=true;server.closeAllConnections();server.close(async()=>{await f.service.close();process.exit(0)});};process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(()=>{console.error('Private preview refused. Verify Codespaces, private port confirmation, terminal and local release.');process.exitCode=1});
