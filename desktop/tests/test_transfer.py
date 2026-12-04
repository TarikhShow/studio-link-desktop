import unittest,tempfile,sys,hashlib,io,socket
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from transfer import download,parse_url,connect,validate_manifest
class Fake:
 def __init__(self,data,header=None):self.io=io.BytesIO(data);self.header=header
 def read(self,n):return self.io.read(n)
 def getheader(self,k):return self.header
 def close(self):pass
class Tests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory();self.path=Path(self.t.name)/'asset.txt';self.data=b'approved content';self.j={'path':'asset.txt','url':'https://example.com/asset.txt','bytes':len(self.data),'sha256':hashlib.sha256(self.data).hexdigest()}
 def tearDown(self):self.t.cleanup()
 def opener(self,data):return lambda u:(Fake(b''),Fake(data))
 def test_hash_verified_file(self):r=download(self.j,self.path,self.opener(self.data));self.assertEqual(self.path.read_bytes(),self.data);self.assertFalse(r['opened_or_executed'])
 def test_hash_mismatch_cleanup(self):
  self.j['sha256']='0'*64
  with self.assertRaises(ValueError):download(self.j,self.path,self.opener(self.data))
  self.assertEqual(list(self.path.parent.iterdir()),[])
 def test_oversize_cleanup(self):
  with self.assertRaises(ValueError):download(self.j,self.path,self.opener(self.data+b'X'))
  self.assertFalse(self.path.exists())
 def test_cancel(self):
  with self.assertRaises(ValueError):download(self.j,self.path,self.opener(self.data),cancelled=lambda:True)
  self.assertEqual(list(self.path.parent.iterdir()),[])
 def test_existing_not_replaced(self):
  self.path.write_text('old')
  with self.assertRaises(ValueError):download(self.j,self.path,self.opener(self.data))
  self.assertEqual(self.path.read_text(),'old')
 def test_private_dns(self):
  with patch('socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]):
   with self.assertRaises(ValueError):connect(self.j['url'])
 def test_bad_urls(self):
  for u in ['http://example.com/a','https://localhost/a','https://127.0.0.1/a','https://10.1.1.1/a','https://example.com:8443/a','https://a:b@example.com/a','https://example.com/a?token=secret','https://example.com/a#f']:
   with self.assertRaises(ValueError,msg=u):parse_url(u)
 def test_executable_rejected(self):
  self.j['path']='danger.exe'
  with self.assertRaises(ValueError):validate_manifest(self.j)
 def test_missing_size_rejected(self):
  self.j['bytes']=0
  with self.assertRaises(ValueError):validate_manifest(self.j)
if __name__=='__main__':unittest.main()
