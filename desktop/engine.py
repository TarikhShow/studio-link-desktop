"""Local consent enforcement. Only two non-destructive adapters in this release."""
import hashlib,json,secrets,time,sqlite3,os,threading,math
from transfer import validate_manifest,download,parse_url
from pathlib import Path
ACTIONS={'write_note','list_files','download_file'}
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
class Engine:
 def __init__(self,state):
  self.lock=threading.RLock();self.transfers={};self.cancels={};self.state=Path(state);self.state.mkdir(parents=True,exist_ok=True)
  self.db=sqlite3.connect(self.state/'state.sqlite',check_same_thread=False);self.db.row_factory=sqlite3.Row
  self.db.executescript('''CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,body TEXT,digest TEXT,status TEXT,result TEXT);
CREATE TABLE IF NOT EXISTS grants(scope TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY,ts REAL,kind TEXT,detail TEXT);''');self.db.commit()
  if 'origin' not in [r[1] for r in self.db.execute('PRAGMA table_info(jobs)')]:self.db.execute("ALTER TABLE jobs ADD COLUMN origin TEXT NOT NULL DEFAULT 'local_import_unverified'");self.db.commit()
 def event(self,kind,detail):self.db.execute('INSERT INTO events(ts,kind,detail) VALUES(?,?,?)',(time.time(),kind,canonical(detail)));self.db.commit()
 def get(self,k,default=None):
  r=self.db.execute('SELECT v FROM config WHERE k=?',(k,)).fetchone();return json.loads(r[0]) if r else default
 def set(self,k,v):self.db.execute('INSERT OR REPLACE INTO config VALUES(?,?)',(k,canonical(v)));self.db.commit()
 def setup(self,root):
  p=Path(root).expanduser()
  if not p.is_absolute():raise ValueError('مسیر پوشه باید کامل باشد')
  if p.is_symlink():raise ValueError('پوشهٔ پیوندی مجاز نیست')
  p.mkdir(parents=True,exist_ok=True);p=p.resolve()
  if p==Path(p.anchor) or p==Path.home().resolve():raise ValueError('یک زیرپوشهٔ اختصاصی انتخاب کن، نه کل دیسک یا پوشهٔ کاربر')

  if any(not e.is_set() for e in self.cancels.values()):raise ValueError('ابتدا منتظر پایان دریافت فعال بمان')
  self.set('root',str(p));self.db.execute('DELETE FROM grants');self.db.execute("UPDATE jobs SET status='cancelled' WHERE status='awaiting_consent'");self.db.commit();self.event('setup',{'root':str(p)})
 def target(self,rel):
  root=self.get('root')
  if not root:raise ValueError('ابتدا پوشهٔ کاری را انتخاب کن')
  p=Path(rel)
  if not rel or p.is_absolute() or '..' in p.parts or '\\' in rel or ':' in rel:raise ValueError('مسیر نامعتبر')
  for segment in p.parts:
   stem=segment.split('.')[0].upper()
   if segment.rstrip(' .')!=segment or stem in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:raise ValueError('نام فایل در ویندوز رزروشده یا مبهم است')
  base=Path(root);t=base/p
  for part in [t,*t.parents]:
   if part==base:break
   if part.is_symlink() or (hasattr(part,'is_junction') and part.is_junction()):raise ValueError('پیوند یا junction مجاز نیست')
  t.resolve().relative_to(base.resolve());return t
 def scope(self,j,origin='local_import_unverified'):return canonical({'adapter':'local-v1','action':j['action'],'path':j['path'],'root':self.get('root'),'origin':origin,'download_url':j.get('url'),'sha256':j.get('sha256'),'bytes':j.get('bytes')})
 def validate(self,j):
  if set(j)-{'id','action','path','text','expires','url','sha256','bytes'}:raise ValueError('فیلد ناشناخته؛ درخواست اجرا نمی‌شود')
  if j.get('action') not in ACTIONS:raise ValueError('این عملیات در نسخهٔ فعلی پشتیبانی نمی‌شود')
  if not isinstance(j.get('id'),str) or not 1<=len(j['id'])<=100:raise ValueError('شناسه نامعتبر')
  if type(j.get('expires')) not in (float,int) or not math.isfinite(j['expires']) or j['expires']<=time.time() or j['expires']>time.time()+86400:raise ValueError('مهلت درخواست نامعتبر یا تمام شده')
  if not isinstance(j.get('path'),str):raise ValueError('مسیر نامعتبر')
  self.target(j['path'])
  if j['action']=='write_note' and (not isinstance(j.get('text'),str) or len(j['text'].encode())>65536 or Path(j['path']).suffix.lower()!='.txt'):raise ValueError('فقط متن .txt حداکثر۶۴کیلوبایت مجاز است')
  if j['action']=='list_files' and 'text' in j:raise ValueError('پارامتر اضافی')
  if j['action']=='download_file':validate_manifest(j)
  elif set(j)&{'url','sha256','bytes'}:raise ValueError('پارامتر انتقال در عملیات دیگر مجاز نیست')
 def submit(self,j,origin='local_import_unverified'):
  if origin not in ['local_import_unverified','paired_broker']:raise ValueError('Unknown origin')
  self.validate(j)
  if self.get('paused',False):raise ValueError('برنامه در حالت توقف است')
  raw=canonical(j);h=hashlib.sha256(raw.encode()).hexdigest()
  if self.db.execute('SELECT id FROM jobs WHERE id=?',(j['id'],)).fetchone():raise ValueError('شناسه تکراری؛ درخواست دوباره اجرا نمی‌شود')
  self.db.execute('INSERT INTO jobs(id,body,digest,status,result,origin) VALUES(?,?,?,?,?,?)',(j['id'],raw,h,'awaiting_consent',None,origin));self.db.commit();self.event('received',{'id':j['id'],'digest':h,'origin':origin,'download_url':j.get('url'),'sha256':j.get('sha256'),'bytes':j.get('bytes')})
  if self.db.execute('SELECT scope FROM grants WHERE scope=?',(self.scope(j,origin),)).fetchone():self.decide(j['id'],h,'once',automatic=True)
  return self.snapshot()
 def decide(self,id,digest,decision,automatic=False):
  r=self.db.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone()
  if not r or r['status']!='awaiting_consent' or digest!=r['digest']:raise ValueError('درخواست تغییر کرده، ناشناخته است یا قبلاً رسیدگی شده')
  if decision not in ['once','always','deny']:raise ValueError('تصمیم نامعتبر')
  if decision=='deny':self.db.execute("UPDATE jobs SET status='denied' WHERE id=?",(id,));self.db.commit();self.event('denied',{'id':id});return self.snapshot()
  if self.get('paused',False):raise ValueError('ابتدا از حالت توقف خارج شو')
  j=json.loads(r['body']);self.validate(j)
  if j['action']=='download_file' and decision=='always':raise ValueError('دریافت شبکه فعلاً فقط اجازهٔ یک‌باره دارد')
  self.db.execute("UPDATE jobs SET status='running' WHERE id=?",(id,));self.db.commit()
  try:
   p=self.target(j['path'])
   if j['action']=='download_file':
    event=threading.Event();self.cancels[id]=event;self.transfers[id]={'received':0,'total':j['bytes']}
    threading.Thread(target=self._download,args=(id,j,p,event),daemon=True).start();return self.snapshot()
   if j['action']=='write_note':
    # Refuse overwrite; no downloaded code execution.
    if not p.parent.is_dir():raise ValueError('پوشهٔ مقصد باید از قبل موجود باشد')
    with p.open('x',encoding='utf-8') as f:f.write(j['text'])
    result={'created':j['path'],'bytes':p.stat().st_size}
   else:
    if not p.is_dir():raise ValueError('مسیر پوشه نیست')
    result={'files':[{'name':x.name,'directory':x.is_dir()} for x in sorted(p.iterdir())[:200] if not x.is_symlink()],'sent_to_cloud':False,'limit':200}
   if decision=='always':self.db.execute('INSERT OR IGNORE INTO grants VALUES(?)',(self.scope(j,r['origin']),))
   self.db.execute("UPDATE jobs SET status='done',result=? WHERE id=?",(canonical(result),id));self.db.commit();self.event('completed',{'id':id,'automatic_by_scoped_grant':automatic})
  except Exception as e:
   self.db.execute("UPDATE jobs SET status='failed',result=? WHERE id=?",(canonical({'error':str(e)}),id));self.db.commit();self.event('failed',{'id':id,'reason':str(e)})
  return self.snapshot()
 def _download(self,id,j,p,event):
  def progress(n,total):
   with self.lock:self.transfers[id]={'received':n,'total':total}
  try:result=download(j,p,progress=progress,cancelled=event.is_set);status='done'
  except Exception as e:result={'error':str(e)};status='cancelled' if event.is_set() else 'failed'
  with self.lock:
   self.db.execute('UPDATE jobs SET status=?,result=? WHERE id=?',(status,canonical(result),id));self.db.commit();self.cancels.pop(id,None);self.event('transfer_'+status,{'id':id})
 def revoke(self):self.db.execute('DELETE FROM grants');self.db.commit();self.event('grants_revoked',{});return self.snapshot()
 def pause(self,value):
  self.set('paused',bool(value))
  if value:
   for e in self.cancels.values():e.set()
  if value:self.db.execute("UPDATE jobs SET status='cancelled' WHERE status='awaiting_consent'");self.db.commit()
  self.event('paused' if value else 'resumed',{});return self.snapshot()
 def snapshot(self):
  jobs=[]
  for r in self.db.execute('SELECT * FROM jobs ORDER BY rowid DESC LIMIT 40'):
   x=dict(r);x['body']=json.loads(x['body']);x['result']=json.loads(x['result']) if x['result'] else None;jobs.append(x)
  return {'root':self.get('root'),'paused':self.get('paused',False),'jobs':jobs,'grants':[json.loads(r[0]) for r in self.db.execute('SELECT scope FROM grants')],'events':[dict(r) for r in self.db.execute('SELECT * FROM events ORDER BY n DESC LIMIT 40')],'cloud_connected':False,'transfers':self.transfers,'version':'0.4.0-preview'}
