import unittest,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from engine import Engine
class Tests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.e=Engine(self.p/'s');self.e.setup(str(self.p/'project'))
 def tearDown(self):self.e.db.close();self.t.cleanup()
 def job(self,path='x.txt'):return {'id':'x','path':path,'action':'write_note','text':'x','expires':time.time()+60}
 def test_reserved_windows_names(self):
  for p in ['CON.txt','NUL.txt','x.','x ','LPT1.txt']:
   with self.assertRaises(ValueError):self.e.submit(self.job(p))
 def test_nan_expiry(self):
  j=self.job();j['expires']=float('nan')
  with self.assertRaises(ValueError):self.e.submit(j)
 def test_origin_separated(self):
  a=self.e.scope(self.job(),'local_import_unverified');b=self.e.scope(self.job(),'paired_broker');self.assertNotEqual(a,b)
 def test_no_always_download(self):
  j={'id':'d','path':'x.txt','action':'download_file','url':'https://example.com/x.txt','bytes':3,'sha256':'0'*64,'expires':time.time()+60};self.e.submit(j);r=self.e.snapshot()['jobs'][0]
  with self.assertRaises(ValueError):self.e.decide('d',r['digest'],'always')
  self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'awaiting_consent')
 def test_changed_root_cancels(self):self.e.submit(self.job());self.e.setup(str(self.p/'new'));self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'cancelled')
if __name__=='__main__':unittest.main()
