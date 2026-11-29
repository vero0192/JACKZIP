import {randomBytes} from 'node:crypto';
const params=Object.freeze({memoryCost:19456,timeCost:2,parallelism:1,hashLength:32,version:0x13});
const validSecret=x=>typeof x==='string'&&x.isWellFormed()&&Buffer.byteLength(x)>0&&Buffer.byteLength(x)<=1024;
// Pin one bounded PHC profile for this migration; future profile changes require review.
export function validPHC(value){if(typeof value!=='string')return false;const m=/^\$argon2id\$v=19\$m=19456,t=2,p=1\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})$/.exec(value);return !!m&&[m[1],m[2]].every(x=>Buffer.from(x,'base64').toString('base64').replace(/=+$/,'')===x)}
export function argon2Verifier(lib){if(typeof lib?.hash!=='function'||typeof lib?.verify!=='function'||lib.argon2id===undefined)throw Error('Argon2id dependency unavailable');return {
 async hash(secret){if(!validSecret(secret))throw Error('Invalid credential');const h=await lib.hash(secret,{...params,type:lib.argon2id,salt:randomBytes(16)});if(!validPHC(h))throw Error('Invalid Argon2id output');return h},
 async verify(secret,hash){if(!validSecret(secret)||!validPHC(hash))return false;return await lib.verify(hash,secret)===true}
}}
