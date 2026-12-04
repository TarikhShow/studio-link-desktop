import unittest,tempfile,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from engine import Engine
class Tests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.e=Engine(self.p/'state');self.e.setup(str(self.p/'projects'))
 def tearDown(self):self.e.db.close();self.t.cleanup()
 def job(self,id='a',path='note.txt'):return {'id':id,'action':'write_note','path':path,'text':'test','expires':time.time()+60}
 def approve(self,decision='once'):
  j=self.e.snapshot()['jobs'][0];return self.e.decide(j['id'],j['digest'],decision)
 def test_no_write_before_consent(self):self.e.submit(self.job());self.assertFalse((self.p/'projects/note.txt').exists());self.approve();self.assertTrue((self.p/'projects/note.txt').exists())
 def test_deny(self):self.e.submit(self.job());self.approve('deny');self.assertFalse((self.p/'projects/note.txt').exists())
 def test_replay(self):
  self.e.submit(self.job())
  with self.assertRaises(ValueError):self.e.submit(self.job())
 def test_tampered_digest(self):
  self.e.submit(self.job())
  with self.assertRaises(ValueError):self.e.decide('a','bad','once')
 def test_traversal(self):
  for p in ['../outside.txt','/tmp/x.txt','C:\\x.txt','foo/../../x.txt']:
   with self.assertRaises(ValueError):self.e.submit(self.job(path=p))
 def test_no_code_action(self):
  j=self.job();j['action']='shell'
  with self.assertRaises(ValueError):self.e.submit(j)
 def test_expired(self):
  j=self.job();j['expires']=time.time()-1
  with self.assertRaises(ValueError):self.e.submit(j)
 def test_scoped_grant(self):
  self.e.submit(self.job());self.approve('always');self.e.submit(self.job('b','other.txt'));self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'awaiting_consent');self.e.revoke();self.assertFalse(self.e.snapshot()['grants'])
 def test_stop_cancels_pending(self):self.e.submit(self.job());self.e.pause(True);self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'cancelled')
 def test_no_overwrite(self):
  p=self.p/'projects/note.txt';p.write_text('original');self.e.submit(self.job());self.approve();self.assertEqual(p.read_text(),'original');self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'failed')
 def test_symlink(self):
  (self.p/'projects/link').symlink_to(self.p,target_is_directory=True)
  with self.assertRaises(ValueError):self.e.submit(self.job(path='link/outside.txt'))
 def test_persistent_grant_exact_list_folder(self):
  (self.p/'projects/sub').mkdir();j={'id':'list1','action':'list_files','path':'sub','expires':time.time()+60};self.e.submit(j);self.approve('always');j['id']='list2';self.e.submit(j);self.assertEqual(self.e.snapshot()['jobs'][0]['status'],'done')
if __name__=='__main__':unittest.main()
