import importlib,json,os,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

class HttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();os.environ['POWERPLAY_DB_PATH']=str(Path(cls.temp.name)/'http.sqlite3')
  cls.module=importlib.import_module('server')
  cls.server=cls.module.ThreadedTCPServer(('127.0.0.1',0),cls.module.Handler)
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
  cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.module.AUCTION_SERVICE.close();cls.temp.cleanup();os.environ.pop('POWERPLAY_DB_PATH',None)
 def call(self,path,body=None,token=''):
  headers={'Content-Type':'application/json','Authorization':f'Bearer {token}'}
  req=Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
  try:
   with urlopen(req,timeout=5) as res:return res.status,json.loads(res.read())
  except HTTPError as error:
   content=error.read()
   try:content=json.loads(content)
   except ValueError:content=content.decode()
   return error.code,content
 def test_http_room_flow_and_private_paths(self):
  status,host=self.call('/api/auction/create',dict(mode='full_2026',team='SRH',playerName='Host'))
  self.assertEqual(status,200);code=host['code'];token=host['sessionToken']
  self.assertEqual(self.call(f'/api/auction/room?code={code}')[0],401)
  status,guest=self.call('/api/auction/join',dict(code=code,team='MI',playerName='Guest'));self.assertEqual(status,200)
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='start'),guest['sessionToken'])[0],403)
  self.call('/api/auction/act',dict(code=code,action='ready',ready=True),guest['sessionToken'])
  status,body=self.call('/api/auction/act',dict(code=code,action='start'),token);self.assertEqual(status,200)
  lot=body['room']['pool'][body['room']['lotIndex']]
  status,body=self.call('/api/auction/act',dict(code=code,action='bid',lotKey=lot['key'],amount=lot['basePrice']),token)
  self.assertEqual(status,200);self.assertEqual(body['room']['leadingTeam'],'SRH')
  status,body=self.call(f'/api/auction/poll?code={code}&version=-1',token=guest['sessionToken']);self.assertEqual(status,200);self.assertTrue(body['room']['serverDriven'])
  status,body=self.call(f'/api/auction/history?code={code}',token=token);self.assertEqual(status,200);self.assertEqual(body['events'][0]['type'],'bid')
  for path in ('/.data/auctions.sqlite3','/.git/config','/tools/data/player-aliases.json','/app/../.data/auctions.sqlite3','/app/%2e%2e/.git/config','/api/no-such-endpoint'):
   self.assertEqual(self.call(path)[0],404,path)
  self.assertEqual(self.call('/api/auction/create',[])[0],400)
  self.assertEqual(self.call('/api/auction/create',dict(mode='invalid'))[0],400)
  with urlopen(self.base+'/app/auction-features.mjs') as res:
   self.assertEqual(res.status,200);self.assertEqual(res.headers.get('Cache-Control'),'no-cache')
  with urlopen(self.base+'/sim/data.json?v=season-stats-2') as res:
   self.assertEqual(res.headers.get('Cache-Control'),'no-cache');cards=json.loads(res.read())['cards'];self.assertEqual(cards['235c2bb6:2026']['runs'],624)

if __name__=='__main__':unittest.main()
