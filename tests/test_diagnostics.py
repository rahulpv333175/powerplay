import importlib,json,logging,os,re,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

class Diagnostics(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();folder=Path(cls.temp.name);cls.path=folder/'diagnostics.log'
  cls.env=patch.dict(os.environ,{'DATABASE_URL':'','POWERPLAY_DB_PATH':str(folder/'auction.db'),'POWERPLAY_ONLINE_DB_PATH':str(folder/'online.db'),'POWERPLAY_ADMIN_DB_PATH':str(folder/'admin.db'),'POWERPLAY_DIAGNOSTICS_PATH':str(cls.path)});cls.env.start()
  cls.server=importlib.import_module('server');cls.diagnostics=importlib.import_module('diagnostics')
  cls.http=cls.server.ThreadedTCPServer(('127.0.0.1',0),cls.server.Handler);cls.base=f'http://127.0.0.1:{cls.http.server_address[1]}'
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):
  cls.http.shutdown();cls.http.server_close();cls.thread.join();cls.server.AUCTION_SERVICE.close();cls.server.ONLINE_SERVICE.close();cls.server.ADMIN_STORE.close()
  for handler in cls.diagnostics.LOGGER.handlers[:]:handler.close();cls.diagnostics.LOGGER.removeHandler(handler)
  cls.env.stop();cls.temp.cleanup()
 def request(self,path,body=None):
  request=Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
  try:response=urlopen(request,timeout=5)
  except HTTPError as error:response=error
  with response:return response.status,json.loads(response.read())
 def test_unexpected_error_has_reference_without_private_values(self):
  secret='private-session-token-and-user-name'
  with patch.object(self.server.ONLINE_SERVICE,'profile',side_effect=RuntimeError(secret)):
   status,body=self.request('/api/profile?access_token='+secret,{'token':secret,'name':secret})
  self.assertEqual(status,500);self.assertRegex(body['reference'],r'^[0-9a-f]{10}$');self.assertNotIn(secret,json.dumps(body))
  logs=self.path.read_text();self.assertIn(body['reference'],logs);self.assertNotIn(secret,logs)
  entry=next(json.loads(line) for line in logs.splitlines() if body['reference'] in line)
  self.assertEqual(set(entry),{'time','reference','method','route','status','category','exception','frames'})
  self.assertEqual(entry['exception'],'RuntimeError');self.assertLessEqual(len(entry['frames']),4)
  self.assertEqual(entry['route'],'/api/profile');self.assertEqual(entry['category'],'internal')
 def test_room_ids_and_query_values_are_not_collected(self):
  status,body=self.request('/api/rooms/PRIVATE/act?token=SECRET',{'token':'SECRET','action':{'type':'start'}})
  self.assertEqual(status,404);logs=self.path.read_text();self.assertIn(body['reference'],logs)
  self.assertNotIn('PRIVATE',logs);self.assertNotIn('SECRET',logs)
  self.assertEqual(self.request('/api/config')[0],200)
 def test_file_rotation_is_bounded(self):
  handler=next(h for h in self.diagnostics.LOGGER.handlers if isinstance(h,logging.handlers.RotatingFileHandler))
  with patch.object(handler,'maxBytes',512),patch.object(self.diagnostics.LOGGER,'handlers',[handler]):
   for _ in range(30):self.diagnostics.record_failure('POST','/api/rooms/PRIVATE/act?token=SECRET',503)
  files=list(self.path.parent.glob('diagnostics.log*'));self.assertLessEqual(len(files),3)
  for path in files:self.assertLessEqual(path.stat().st_size,512)

if __name__=='__main__':unittest.main()
