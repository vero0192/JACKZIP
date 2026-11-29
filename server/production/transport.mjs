import {allowed} from '../outbound.mjs';
// Deadline remains active while consuming the body. No unbounded buffer/redirect.
export async function boundedFetch(url,options,{fetcher=fetch,max=2_000_000,timeout=12000}={}){
 const signal=AbortSignal.any([AbortSignal.timeout(timeout),...(options.signal?[options.signal]:[])]);const r=await fetcher(url,{...options,signal,redirect:'error',credentials:'omit',cache:'no-store'});
 if(r.redirected||r.status>=300&&r.status<400)throw Error('Redirect blocked');const length=Number(r.headers.get('content-length'));if(length>max){await r.body?.cancel();throw Error('Response too large')}
 const reader=r.body?.getReader();let size=0;const chunks=[];if(reader){try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>max){await reader.cancel();throw Error('Response too large')}chunks.push(value)}}finally{reader.releaseLock()}}
 return new Response(chunks.length?Buffer.concat(chunks):null,{status:r.status,headers:{'Content-Type':r.headers.get('content-type')||'application/json',...(r.headers.has('www-authenticate')?{'WWW-Authenticate':r.headers.get('www-authenticate')}:{})}})
}
export function geographicTransport(fetcher=fetch){
 return (url,options={})=>{
  if(!allowed(url)||options.method!=='GET')throw Error('Provider request denied');
  // Census Reporter requires automated clients to identify their project.
  const headers={Accept:'application/json','User-Agent':'JACKZIP (+https://vero0192.github.io/JACKZIP/)'};
  return boundedFetch(url,{method:'GET',headers,signal:options.signal},{fetcher});
 };
}
