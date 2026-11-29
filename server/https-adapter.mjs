import {createServer} from 'node:https';
import {Readable} from 'node:stream';
// TLS termination for a local isolated API only. Caller owns certificate and loopback bind.
export function createHttpsAdapter({service,origin,tls}){
 const expected=new URL(origin).host;
 const server=createServer({...tls,minVersion:'TLSv1.2',maxHeaderSize:16384},async(req,res)=>{
  const c=new AbortController();res.once('close',()=>{if(!res.writableFinished)c.abort()});
  try{
   if(req.headers.host!==expected||!req.url?.startsWith('/')||req.url.startsWith('//')){res.writeHead(400,{'Cache-Control':'no-store'}).end();return;}
   const request=new Request(origin+req.url,{method:req.method,headers:req.headers,signal:c.signal,...(['GET','HEAD'].includes(req.method)?{}:{body:Readable.toWeb(req),duplex:'half'})});
   const response=await service.handle(request,{clientKey:req.socket.remoteAddress||'loopback'});
   for(const [k,v] of response.headers)if(k!=='set-cookie')res.setHeader(k,v);const cookies=response.headers.getSetCookie();if(cookies.length)res.setHeader('Set-Cookie',cookies);res.statusCode=response.status;res.end(Buffer.from(await response.arrayBuffer()));
  }catch{if(!res.headersSent)res.writeHead(503,{'Cache-Control':'no-store'});res.end();}
 });server.requestTimeout=15000;server.headersTimeout=10000;server.keepAliveTimeout=5000;return server;
}
