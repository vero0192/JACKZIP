import {parentPort,workerData} from 'node:worker_threads';
import {createService} from '../service.mjs';
import {makeFixtureIdentity} from '../identity-fixture.mjs';
import {client,fixtureTransport,ORIGIN,ISSUER} from './helpers.mjs';
const clock=()=>workerData.now,identity=makeFixtureIdentity(clock);
try{const service=await createService({origin:ORIGIN,dbPath:workerData.dbPath,clock,identity,transport:fixtureTransport});const c=client(service);await c.bootstrap();const proof=identity.issue({issuer:ISSUER,subject:'guest-1',purpose:'GUEST',binding:c.csrf});parentPort.postMessage({ready:true});await new Promise(resolve=>parentPort.once('message',resolve));const r=await c.login('GUEST',proof);parentPort.postMessage({status:r.status,start:r.data.trialStartedAt,end:r.data.trialExpiresAt});service.close()}catch(e){parentPort.postMessage({error:String(e)})}
