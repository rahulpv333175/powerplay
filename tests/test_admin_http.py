"""Disposable HTTP regressions for local admin persistence."""
import json,os,subprocess,sys,tempfile,time,unittest,socket
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
class AdminHttp(unittest.TestCase):
 def test_save_reload_reset_and_origin(self):
  with tempfile.TemporaryDirectory() as folder:
   with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
   env=os.environ|{'DATABASE_URL':'','ADMIN_KEY':'local-test','PORT':str(port),'POWERPLAY_DB_PATH':folder+'/auction.db','POWERPLAY_ONLINE_DB_PATH':folder+'/online.db','POWERPLAY_ADMIN_DB_PATH':folder+'/admin.db'}
   base=f'http://127.0.0.1:{port}'
   def call(body=None,path='/api/admin',**headers):
    req=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json',**headers})
    with urlopen(req,timeout=20) as r:return json.loads(r.read())
   def start():
    p=subprocess.Popen([sys.executable,'server.py'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(100):
     try:call(path='/api/health');return p
     except OSError:time.sleep(.1)
    p.terminate();p.wait();self.fail('Server did not start')
   p=start()
   try:
    with self.assertRaises(HTTPError) as e:call({'key':'bad'})
    self.assertEqual(e.exception.code,403)
    with self.assertRaises(HTTPError) as e:call({'key':'local-test','settings':{}},Origin='https://example.com')
    self.assertEqual(e.exception.code,403)
    saved=call({'key':'local-test','settings':{'rules':{'rerolls':99},'engine':{'runs':1.1},'ratings':{},'junk':1}})['settings']
    self.assertEqual(saved['rules']['rerolls'],10);self.assertNotIn('junk',saved)
    self.assertEqual(call(path='/api/config')['settings'],saved)
   finally:p.terminate();p.wait()
   p=start()
   try:
    self.assertEqual(call({'key':'local-test'})['settings'],saved)
    self.assertEqual(call({'key':'local-test','settings':{}})['settings'],{'rules':{},'clocks':{},'engine':{},'ratings':{}})
    with self.assertRaises(HTTPError) as e:call({'key':'local-test','settings':[]})
    self.assertEqual(e.exception.code,400)
   finally:p.terminate();p.wait()
if __name__=='__main__':unittest.main()
