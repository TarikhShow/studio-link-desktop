import {test} from 'node:test';import assert from 'node:assert/strict';import {Miniflare} from 'miniflare';import fs from 'node:fs';import {execFileSync} from 'node:child_process';
test('actual Worker+D1: auth, one-use pairing, queue leases, consent state, isolated devices, revocation',async()=>{
 const mf=new Miniflare({modules:true,scriptPath:new URL('./index.mjs',import.meta.url).pathname,d1Databases:['DB'],bindings:{ADMIN_API_KEY:'test-only-not-a-deployment-secret'},compatibilityDate:'2025-01-01'});
 try{
 const db=await mf.getD1Database('DB');for(const stmt of fs.readFileSync(new URL('./schema.sql',import.meta.url),'utf8').split(';').filter(s=>s.trim()))await db.prepare(stmt).run();
 const call=async(path,data,token)=>{let r=await mf.dispatchFetch('https://test.invalid'+path,{method:data===undefined?'GET':'POST',headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:data===undefined?undefined:JSON.stringify(data)});return {status:r.status,data:await r.json()}};
 const admin='test-only-not-a-deployment-secret';assert.equal((await call('/health')).data.pairing_enabled,true);assert.equal((await call('/v1/admin/pairing',{})).status,401);
 const code=(await call('/v1/admin/pairing',{},admin)).data.code;assert.equal(code.length,48);const pair=await call('/v1/pair/claim',{code,name:'test'});assert.equal(pair.status,200);assert.equal((await call('/v1/pair/claim',{code})).status,403);
 const key=pair.data.device_token,device=pair.data.device_id;assert.equal((await call('/v1/device/status',undefined,key)).data.paired,true);
 const j={id:'task1',action:'write_note',path:'test.txt',text:'test',expires:Date.now()/1000+600};assert.equal((await call('/v1/admin/jobs',{device,job:j},admin)).status,201);assert.equal((await call('/v1/admin/jobs',{device,job:j},admin)).status,409);
 const [a,b]=await Promise.all([call('/v1/device/next',{},key),call('/v1/device/next',{},key)]);assert.equal([a,b].filter(r=>r.data.job).length,1);
 const payload=[a,b].find(r=>r.data.job).data.job;
 const py=`import sys,json,tempfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from engine import Engine
with tempfile.TemporaryDirectory() as d:
 e=Engine(Path(d)/'state');e.setup(str(Path(d)/'projects'));j=json.load(sys.stdin);e.submit(j,origin='paired_broker');r=e.snapshot()['jobs'][0];assert r['status']=='awaiting_consent';assert not (Path(d)/'projects/test.txt').exists();e.decide(r['id'],r['digest'],'once');assert (Path(d)/'projects/test.txt').read_text()=='test';assert e.snapshot()['jobs'][0]['status']=='done';e.db.close();print('local consent enforced')`;
 const checked=execFileSync('python',['-c',py,new URL('../desktop/',import.meta.url).pathname],{input:JSON.stringify(payload),encoding:'utf8'});assert.ok(checked.includes('local consent enforced'));
 assert.equal((await call('/v1/device/ack',{id:'task1',status:'awaiting_consent'},key)).status,200);assert.equal((await call('/v1/device/next',{},key)).data.job,null);
 const code2=(await call('/v1/admin/pairing',{},admin)).data.code;const other=(await call('/v1/pair/claim',{code:code2,name:'other'})).data;assert.equal((await call('/v1/device/ack',{id:'task1',status:'done'},other.device_token)).status,409);
 assert.equal((await call('/v1/device/ack',{id:'task1',status:'done'},key)).status,200);assert.equal((await call('/v1/device/ack',{id:'task1',status:'denied'},key)).status,409);
 assert.equal((await call('/v1/admin/revoke',{device},admin)).data.revoked,true);assert.equal((await call('/v1/device/next',{},key)).status,401);
 const code3=(await call('/v1/admin/pairing',{},admin)).data.code;await db.prepare('UPDATE pairing SET expires=0').run();assert.equal((await call('/v1/pair/claim',{code:code3})).status,403);
 }finally{await mf.dispose()}
});
