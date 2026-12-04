"""Loopback-only companion alpha. Browser UI is custom, not Windows notifications."""
import json,secrets,os,sys,threading,webbrowser,socket,platform,urllib.request
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
from engine import Engine
from cloud import Cloud
from github_auth import GitHubAuth
BASE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
STATE=Path(os.environ.get('STUDIO_BRIDGE_STATE',str(Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'TarikhShowBridge')))
KEY=secrets.token_urlsafe(32);engine=Engine(STATE);cloud=Cloud(STATE);github_auth=GitHubAuth(STATE)
# Interrupted operations are never silently replayed at restart.
engine.db.execute("UPDATE jobs SET status='interrupted' WHERE status='running'");engine.db.commit()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def valid_host(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
 def reply(self,obj,status=200):
  data=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if not self.valid_host():return self.reply({'error':'Invalid Host'},403)
  if self.path in ['/fonts/Vazirmatn-Regular.ttf','/fonts/Vazirmatn-Bold.ttf']:
   data=(BASE/'web'/self.path.lstrip('/')).read_bytes();self.send_response(200);self.send_header('Content-Type','font/ttf');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  if self.path=='/':
   data=(BASE/'web/index.html').read_text(encoding='utf-8').replace('__SESSION_KEY__',KEY).encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  return self.reply({'error':'Not found'},404)
 def do_POST(self):
  origin=f'http://127.0.0.1:{self.server.server_port}'
  if not self.valid_host() or self.headers.get('Origin')!=origin or not secrets.compare_digest(self.headers.get('X-Bridge-Key',''),KEY):return self.reply({'error':'Unauthorized local request'},403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if n<0 or n>100000:return self.reply({'error':'Request too large'},413)
   body=json.loads(self.rfile.read(n) or '{}')
   if self.path.startswith('/api/github/'):
    out=self.dispatch(body)
   else:
    with engine.lock:out=self.dispatch(body)
   return self.reply(out)
  except Exception as e:return self.reply({'error':str(e)},400)
 def dispatch(self,body):
   if self.path=='/api/state':out=engine.snapshot()
   elif self.path=='/api/setup':engine.setup(body['root']);out=engine.snapshot()
   elif self.path=='/api/submit':out=engine.submit(body)
   elif self.path=='/api/decide':out=engine.decide(body['id'],body['digest'],body['decision'])
   elif self.path=='/api/revoke':out=engine.revoke()
   elif self.path=='/api/pause':out=engine.pause(body['paused'])
   elif self.path=='/api/system':out={'os':platform.platform(),'cpu':platform.processor(),'logical_cpus':os.cpu_count(),'python':platform.python_version(),'app':'0.4.0-preview','default_root':str(Path.home()/'TarikhShowProjects'),'gpu':'هنوز بررسی نشده؛ شتاب‌دهی GPU ادعا نمی‌شود'}
   elif self.path=='/api/github/status':out=github_auth.status()
   elif self.path=='/api/github/config':out=github_auth.configure(body.get('client_id',''))
   elif self.path=='/api/github/device/start':out=github_auth.start()
   elif self.path=='/api/github/device/poll':out=github_auth.poll()
   elif self.path=='/api/github/disconnect':out=github_auth.disconnect()
   elif self.path=='/api/exit':
    out={'stopping':True,'note':'برنامه متوقف می‌شود؛ پس از نمایش این پیام، برگه را ببند.'}
    threading.Thread(target=self.server.shutdown,daemon=True).start()
   elif self.path=='/api/pair':out=cloud.pair(body.get('code'),body.get('name','Studio desktop'));engine.event('paired',{'device_id':out['device_id']})
   elif self.path=='/api/connection':out=cloud.status()
   elif self.path=='/api/disconnect':out=cloud.disconnect();engine.pause(True);engine.revoke();engine.event('disconnected',{})
   elif self.path=='/api/pull':
    if engine.get('paused',False):raise ValueError('دریافت کار متوقف است')
    # Explicit button sends only job IDs/status, NEVER local file listings or note content.
    for row in engine.db.execute("SELECT id,status FROM jobs WHERE origin='paired_broker' AND status IN ('done','failed','denied','cancelled','interrupted')").fetchall():
     try:cloud.ack(row['id'],row['status'])
     except ValueError:pass
    incoming=cloud.next().get('job')
    if incoming:
     old=engine.db.execute('SELECT status,body FROM jobs WHERE id=?',(incoming['id'],)).fetchone()
     if old:
      if json.loads(old['body'])!=incoming:raise ValueError('شناسهٔ تکراری با محتوای متفاوت رد شد')
      cloud.ack(incoming['id'],old['status'])
     else:engine.submit(incoming,origin='paired_broker');cloud.ack(incoming['id'],'awaiting_consent')
    out=engine.snapshot()
   elif self.path=='/api/health':
    data=cloud.health()
    out={'worker':data,'device_paired':False,'note':'سلامت Worker، نه اتصال دستگاه و انتقال فایل'}
   else:raise ValueError('Unknown endpoint')
   return out
if __name__=='__main__':
 server=HTTPServer(('127.0.0.1',int(os.environ.get('STUDIO_BRIDGE_PORT','0'))),Handler);url=f'http://127.0.0.1:{server.server_port}';print('Local companion: '+url,flush=True)
 if os.environ.get('STUDIO_BRIDGE_NO_BROWSER')!='1':threading.Timer(.5,lambda:webbrowser.open(url)).start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close();engine.db.close()
