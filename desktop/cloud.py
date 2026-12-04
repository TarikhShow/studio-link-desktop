"""Device client: fixed broker, token never sent to arbitrary origin, DPAPI at rest on Windows."""
import json,os,ctypes
from pathlib import Path
from transfer import connect
BASE='https://tarikhshow-desktop-bridge.srroot.workers.dev'
class Blob(ctypes.Structure):_fields_=[('cbData',ctypes.c_ulong),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
def protect(data,decrypt=False):
 if os.name!='nt':raise RuntimeError('ذخیرهٔ کلید دستگاه فعلاً فقط با DPAPI ویندوز فعال است')
 buf=ctypes.create_string_buffer(data);src=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)));out=Blob()
 fn=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
 fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(Blob)];fn.restype=ctypes.c_int
 ok=fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(out))
 if not ok:raise OSError('Windows credential protection failed')
 try:return ctypes.string_at(out.pbData,out.cbData)
 finally:
  free=ctypes.windll.kernel32.LocalFree;free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p;free(ctypes.cast(out.pbData,ctypes.c_void_p))
class Cloud:
 def __init__(self,state):self.path=Path(state)/'device.dpapi'
 def request(self,path,data=None,token=None):
  headers={'Content-Type':'application/json'}
  if token:headers['Authorization']='Bearer '+token
  try:
   c,r=connect(BASE+path,'POST' if data is not None else 'GET',json.dumps(data).encode() if data is not None else None,headers)
   try:
    raw=r.read(100001)
    if len(raw)>100000:raise ValueError('پاسخ سرویس بزرگ‌تر از حد مجاز است')
    return json.loads(raw)
   finally:c.close()
  except Exception:raise ValueError('ارتباط با نسخهٔ لازم Worker برقرار نشد؛ ممکن است هنوز مستقر نشده باشد یا کلید لغو شده باشد') from None
 def health(self):return self.request('/health')
 def pair(self,code,name):
  if os.name!='nt':raise ValueError('جفت‌سازی واقعی در این نسخه فقط روی ویندوز با DPAPI مجاز است')
  if self.path.exists():raise ValueError('دستگاه از قبل کلید دارد؛ ابتدا اتصال محلی را پاک کن')
  if not isinstance(code,str) or len(code)!=48 or any(c not in '0123456789abcdef' for c in code):raise ValueError('کد یک‌بارمصرف معتبر لازم است')
  health=self.health()
  if not health.get('pairing_enabled'):raise ValueError('Worker فعلی فقط bootstrap است؛ نسخهٔ اتصال دستگاه هنوز مستقر نشده')
  record=self.request('/v1/pair/claim',{'code':code,'name':str(name)[:60]})
  if not record.get('device_id') or not record.get('device_token'):raise ValueError('پاسخ جفت‌سازی نامعتبر')
  data=protect(json.dumps(record).encode());self.path.write_bytes(data);return {'device_id':record['device_id'],'paired':True,'storage':'Windows DPAPI'}
 def credentials(self):return json.loads(protect(self.path.read_bytes(),True))
 def next(self):return self.request('/v1/device/next',{},self.credentials()['device_token'])
 def ack(self,id,status):return self.request('/v1/device/ack',{'id':id,'status':status},self.credentials()['device_token'])
 def status(self):
  if not self.path.exists():return {'paired':False,'credentials_saved':False}
  c=self.credentials();return {**self.request('/v1/device/status',token=c['device_token']),'credentials_saved':True}
 def disconnect(self):
  if self.path.exists():self.path.unlink()
  return {'paired':False,'note':'کلید محلی پاک شد؛ لغو کلید سمت سرور نیازمند اقدام مدیر است'}
