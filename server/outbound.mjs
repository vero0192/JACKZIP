import {AsyncLocalStorage} from 'node:async_hooks';
const ctx=new AsyncLocalStorage();
export const withTransport=(context,fn)=>ctx.run(context,fn);
export function allowed(url){
 let u;try{u=new URL(url)}catch{return false}if(u.protocol!=='https:'||u.username||u.password||u.port||u.hash)return false;
 if(u.origin==='https://api.censusreporter.org'&&u.pathname==='/1.0/data/show/acs2024_5yr'){
  const ids=(u.searchParams.get('geo_ids')||'').split(',');return [...u.searchParams.keys()].sort().join(',')==='geo_ids,table_ids'&&u.searchParams.get('table_ids')==='B19013'&&ids.length<=60&&ids.every(x=>/^86000US(?!00000)\d{5}$/.test(x));
 }
 return u.origin==='https://api.zippopotam.us'&&!u.search&&/^\/(us|pr|vi|as|gu|mp|mh)\/(?!00000)\d{5}$/.test(u.pathname);
}
export async function safeFetch(url,opts={}){
 const c=ctx.getStore();if(!c||!allowed(url))throw new Error('Outbound request blocked');await c.authorize();
 // No cookies, credentials, caller headers or redirects. Local mode supplies fixtures only.
 const r=await c.transport(url,{method:'GET',headers:{Accept:'application/json'},redirect:'error',credentials:'omit',cache:'no-store',signal:opts.signal});
 if(r.redirected||(r.status>=300&&r.status<400))throw new Error('Redirect blocked');
 const max=2_000_000, reader=r.body?.getReader();let size=0;const parts=[];
 if(reader){try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>max){await reader.cancel();throw new Error('Provider response too large')}parts.push(value)}}finally{reader.releaseLock()}}
 return new Response(parts.length?Buffer.concat(parts):null,{status:r.status,headers:{'Content-Type':'application/json'}});
}
