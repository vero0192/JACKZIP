import {randomBytes,scrypt,timingSafeEqual} from 'node:crypto';
import {promisify} from 'node:util';
const derive=promisify(scrypt), options={N:32768,r:8,p:3,maxmem:64*1024*1024};
// Local audited primitive; production Argon2id adapter remains a release gate.
export async function hashPassword(secret){const salt=randomBytes(16);const key=await derive(secret,salt,32,options);return `scrypt-v1$${salt.toString('hex')}$${key.toString('hex')}`;}
export async function verifyPassword(secret,encoded){const parts=encoded.split('$');if(parts.length!==3||parts[0]!=='scrypt-v1'||!(/^[0-9a-f]{32}$/).test(parts[1])||!(/^[0-9a-f]{64}$/).test(parts[2]))throw new Error('Invalid stored verifier');const key=await derive(secret,Buffer.from(parts[1],'hex'),32,options);return timingSafeEqual(key,Buffer.from(parts[2],'hex'));}
