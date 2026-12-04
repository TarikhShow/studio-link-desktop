"""Consent adapter's HTTPS transport. Public-IP pinned TLS, no proxies/redirects, hash check, no overwrite."""
import hashlib,http.client,socket,ssl,ipaddress,os,shutil,tempfile,time
from urllib.parse import urlsplit
from pathlib import Path
MAX_BYTES=256*1024*1024
ALLOWED_EXT={'.png','.jpg','.jpeg','.webp','.mp4','.mp3','.wav','.pdf','.txt'}
def parse_url(url):
 if not isinstance(url,str) or len(url)>4096:raise ValueError('نشانی فایل نامعتبر است')
 u=urlsplit(url)
 if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443):raise ValueError('فقط HTTPS عمومی روی پورت۴۴۳ مجاز است')
 if u.query:raise ValueError('در این نسخه نشانی دارای query/token پذیرفته نمی‌شود؛ لینک امضاشده در مرحلهٔ بعد اضافه می‌شود')
 host=u.hostname.encode('idna').decode('ascii')
 if any(c in url for c in ['\r','\n','\\']) or host.endswith(('.local','.localhost')) or host=='localhost':raise ValueError('نشانی محلی مجاز نیست')
 try:
  if not ipaddress.ip_address(host).is_global:raise ValueError('IPخصوصی یا رزروشده مجاز نیست')
 except ValueError as e:
  if 'مجاز' in str(e):raise
 return u,host
class PinnedHTTPS(http.client.HTTPSConnection):
 def __init__(self,host,ip,timeout):super().__init__(host,timeout=timeout,context=ssl.create_default_context());self.ip=ip
 def connect(self):
  raw=socket.create_connection((self.ip,443),self.timeout)
  try:self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
  except BaseException:raw.close();raise

def connect(url,method='GET',body=None,headers=None):
 u,host=parse_url(url);rows=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM);ips=list(dict.fromkeys(r[4][0] for r in rows))
 if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):raise ValueError('DNS به شبکهٔ خصوصی/رزروشده اشاره می‌کند')
 conn=PinnedHTTPS(host,ips[0],15)
 try:
  conn.request(method,u.path or '/',body=body,headers={'User-Agent':'StudioLink/0.4.0','Accept-Encoding':'identity',**(headers or {})});response=conn.getresponse()
  if response.status>=300:raise ValueError('پاسخ سرویس پذیرفته نشد (HTTP %d)؛ redirect دنبال نمی‌شود'%response.status)
  return conn,response
 except BaseException:conn.close();raise

def validate_manifest(j):
 parse_url(j.get('url'))
 if not isinstance(j.get('sha256'),str) or len(j['sha256'])!=64 or any(c not in '0123456789abcdef' for c in j['sha256']):raise ValueError('SHA256 دقیق با حروف کوچک لازم است')
 n=j.get('bytes')
 if type(n)!=int or not 0<n<=MAX_BYTES:raise ValueError('حجم باید مشخص و حداکثر۲۵۶مگابایت باشد')
 if Path(j['path']).suffix.lower() not in ALLOWED_EXT:raise ValueError('این نوع فایل برای دریافت مجاز نیست')

def download(j,target,opener=connect,progress=None,cancelled=None):
 validate_manifest(j);target=Path(target)
 if target.exists() or target.is_symlink():raise ValueError('فایل مقصد از قبل وجود دارد؛ بازنویسی ممنوع')
 if not target.parent.is_dir():raise ValueError('پوشهٔ مقصد وجود ندارد')
 if shutil.disk_usage(target.parent).free<j['bytes']+256*1024*1024:raise ValueError('فضای ذخیره‌سازی کافی نیست')
 temp=None;conn=None;count=0;begin=time.monotonic();digest=hashlib.sha256()
 try:
  conn,response=opener(j['url']);cl=response.getheader('Content-Length')
  if cl is not None and int(cl)!=j['bytes']:raise ValueError('اندازهٔ اعلام‌شدهٔ سرور با درخواست یکسان نیست')
  fd,temp=tempfile.mkstemp(prefix='.studio-download-',suffix='.partial',dir=target.parent)
  with os.fdopen(fd,'wb') as f:
   while True:
    if cancelled and cancelled():raise ValueError('دریافت به درخواست کاربر متوقف شد')
    if time.monotonic()-begin>600:raise ValueError('مهلت۶۰۰ثانیه‌ای دریافت تمام شد')
    data=response.read(min(65536,j['bytes']-count+1))
    if not data:break
    count+=len(data)
    if count>j['bytes']:raise ValueError('حجم دریافتی بیشتر از مقدار تأییدشده است')
    f.write(data);digest.update(data)
    if progress:progress(count,j['bytes'])
   f.flush();os.fsync(f.fileno())
  if count!=j['bytes'] or digest.hexdigest()!=j['sha256']:raise ValueError('فایل ناقص یا SHA256 نامعتبر؛ خروجی تحویل داده نشد')
  if cancelled and cancelled():raise ValueError('دریافت لغو شد')
  # Hard-link commit is atomic create-if-absent on NTFS/POSIX; never replace existing file.
  os.link(temp,target);os.unlink(temp);temp=None
  return {'created':j['path'],'bytes':count,'sha256':digest.hexdigest(),'opened_or_executed':False,'sent_personal_files':False}
 finally:
  if conn:conn.close()
  if temp:
   try:os.unlink(temp)
   except FileNotFoundError:pass
