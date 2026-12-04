// v0.3 source; NOT deployed. D1 required; no R2 or financial activation here.
const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'content-type':'application/json','cache-control':'no-store','x-content-type-options':'nosniff'}});
const now=()=>Math.floor(Date.now()/1000);
const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(24)),v=>v.toString(16).padStart(2,'0')).join('');
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),v=>v.toString(16).padStart(2,'0')).join('');
async function read(req){if(Number(req.headers.get('Content-Length'))>90000)throw Error('body_too_large');if(!req.body)return {};const reader=req.body.getReader();let size=0,parts=[];for(;;){let {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>90000){await reader.cancel();throw Error('body_too_large')}parts.push(value)}const bytes=new Uint8Array(size);let pos=0;for(const p of parts){bytes.set(p,pos);pos+=p.length}const raw=new TextDecoder().decode(bytes);return raw?JSON.parse(raw):{}}
export default {async fetch(req,env){
 const path=new URL(req.url).pathname;
 if(path==='/health' && req.method==='GET')return json({service:'studio-desktop-bridge',version:'0.3.0',pairing_enabled:true,job_queue_enabled:true,remote_execution_enabled:false,r2_enabled:false});
 if(!env.DB || !env.ADMIN_API_KEY)return json({error:'not_configured'},503);
 try{
 const bearer=req.headers.get('Authorization')||'';
 if(path.startsWith('/v1/admin/')){
  if(!env.ADMIN_API_KEY || bearer!==`Bearer ${env.ADMIN_API_KEY}`)return json({error:'unauthorized'},401);
  if(req.method!=='POST')return json({error:'method_not_allowed'},405);
  const b=await read(req);
  if(path==='/v1/admin/pairing'){
   const code=token();await env.DB.prepare('DELETE FROM pairing WHERE expires < ?').bind(now()).run();await env.DB.prepare('INSERT INTO pairing VALUES(?,?)').bind(await hash(code),now()+300).run();return json({code,expires:now()+300});
  }
  if(path==='/v1/admin/revoke'){
   const r=await env.DB.prepare('UPDATE devices SET revoked=1 WHERE id=?').bind(b.device||'').run();return json({revoked:r.meta.changes===1});
  }
  if(path==='/v1/admin/jobs'){
   if(!b.job || !['write_note','list_files','download_file'].includes(b.job.action) || typeof b.job.id!=='string' || b.job.id.length>100 || !Number.isFinite(b.job.expires) || b.job.expires<=now() || b.job.expires>now()+86400)return json({error:'invalid_job'},400);
   const dev=await env.DB.prepare('SELECT id FROM devices WHERE id=? AND revoked=0').bind(b.device||'').first();if(!dev)return json({error:'unknown_device'},404);
   const r=await env.DB.prepare("INSERT OR IGNORE INTO jobs VALUES(?,?,?,'queued',NULL,?)").bind(b.job.id,b.device,JSON.stringify(b.job),now()).run();return json({queued:r.meta.changes===1},r.meta.changes===1?201:409);
  }
  return json({error:'not_found'},404);
 }
 if(path==='/v1/pair/claim' && req.method==='POST'){
  const b=await read(req);if(typeof b.code!=='string'||!/^[a-f0-9]{48}$/.test(b.code))return json({error:'invalid_pair_code'},400);
  // DELETE RETURNING consumes exactly once; failures require a fresh code, never token replay.
  const claim=await env.DB.prepare('DELETE FROM pairing WHERE code_hash=? AND expires>=? RETURNING code_hash').bind(await hash(b.code),now()).first();if(!claim)return json({error:'expired_or_used_code'},403);
  const id=crypto.randomUUID(),secret=token();await env.DB.prepare('INSERT INTO devices VALUES(?,?,?,?,0)').bind(id,String(b.name||'Desktop').slice(0,60),await hash(secret),now()).run();return json({device_id:id,device_token:secret});
 }
 if(!bearer.startsWith('Bearer '))return json({error:'unauthorized'},401);
 const dev=await env.DB.prepare('SELECT id FROM devices WHERE token_hash=? AND revoked=0').bind(await hash(bearer.slice(7))).first();if(!dev)return json({error:'unauthorized'},401);
 if(path==='/v1/device/status' && req.method==='GET')return json({device_id:dev.id,paired:true});
 if(path==='/v1/device/next' && req.method==='POST'){
  const job=await env.DB.prepare("UPDATE jobs SET status='delivered',lease=?,updated=? WHERE id=(SELECT id FROM jobs WHERE device=? AND (status='queued' OR (status='delivered' AND lease<?)) ORDER BY updated LIMIT 1) RETURNING id,payload").bind(now()+300,now(),dev.id,now()).first();return json({job:job?JSON.parse(job.payload):null});
 }
 if(path==='/v1/device/ack' && req.method==='POST'){
  const b=await read(req);if(!['awaiting_consent','done','failed','denied','cancelled','interrupted'].includes(b.status))return json({error:'invalid_state'},400);
  const r=await env.DB.prepare("UPDATE jobs SET status=?,updated=? WHERE id=? AND device=? AND status IN ('delivered','awaiting_consent')").bind(b.status,now(),b.id||'',dev.id).run();return json({updated:r.meta.changes===1},r.meta.changes===1?200:409);
 }
 return json({error:'not_found'},404);
 }catch(e){return json({error:'request_failed'},400)}
}};
