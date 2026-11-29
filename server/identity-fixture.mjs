import {randomBytes} from 'node:crypto';
// Synthetic test-only identity adapter, not an OIDC implementation. No public mint endpoint.
export function makeFixtureIdentity(clock){const tickets=new Map();return {
 issue({issuer,subject,verified=true,mfa=false,purpose,binding,ttl=60000}){const proof=randomBytes(32).toString('hex');tickets.set(proof,{issuer,subject,verified,mfa,purpose,binding,expires:clock()+ttl});return proof;},
 async verify(proof,{purpose,binding}){const row=tickets.get(proof);tickets.delete(proof);if(!row||row.expires<=clock()||row.purpose!==purpose||row.binding!==binding||!row.verified)return null;return row;}
}}
