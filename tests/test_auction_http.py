import importlib,json,os,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

class HttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();os.environ['POWERPLAY_DB_PATH']=str(Path(cls.temp.name)/'http.sqlite3')
  os.environ['POWERPLAY_ONLINE_DB_PATH']=str(Path(cls.temp.name)/'online.sqlite3');os.environ['DATABASE_URL']=''
  cls.module=importlib.import_module('server')
  cls.server=cls.module.ThreadedTCPServer(('127.0.0.1',0),cls.module.Handler)
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
  cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.module.AUCTION_SERVICE.close();cls.module.ONLINE_SERVICE.store.close();cls.temp.cleanup();os.environ.pop('POWERPLAY_DB_PATH',None);os.environ.pop('POWERPLAY_ONLINE_DB_PATH',None)
 def call(self,path,body=None,token=''):
  if path=='/api/auction/act' and isinstance(body,dict):
   import secrets
   body=dict(body,requestId=secrets.token_hex(16),expectedVersion=self.module.AUCTION_SERVICE.rooms.get(body.get('code'),{}).get('version',0))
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
 def test_multi_client_concurrent_auction(self):
  status,host=self.call('/api/auction/create',dict(mode='mega_2026',team='CSK',playerName='Host'))
  self.assertEqual(status,200);code=host['code']
  # Ratings must be hidden in lobby and room views
  self.assertNotIn('ratingSnapshot',host['room'])
  self.assertNotIn('overall',host['room']['pool'][0])
  self.assertEqual(host['room']['pool'][0]['set'],'M1')
  _,g1=self.call('/api/auction/join',dict(code=code,team='MI',playerName='Guest1'))
  _,g2=self.call('/api/auction/join',dict(code=code,team='RCB',playerName='Guest2'))
  # Duplicate team switch must be rejected
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='switch-team',team='MI'),g2['sessionToken'])[0],400)
  self.call('/api/auction/act',dict(code=code,action='ready',ready=True),g1['sessionToken'])
  self.call('/api/auction/act',dict(code=code,action='ready',ready=True),g2['sessionToken'])
  status,started=self.call('/api/auction/act',dict(code=code,action='start'),host['sessionToken'])
  self.assertEqual(status,200)
  lot=started['room']['pool'][0]
  # Concurrent simultaneous opening bids from 3 clients: exactly 1 succeeds, others get 409
  results=[]
  def place(tok):
   results.append(self.call('/api/auction/act',dict(code=code,action='bid',lotKey=lot['key'],amount=lot['basePrice']),tok)[0])
  threads=[threading.Thread(target=place,args=(tok,)) for tok in (host['sessionToken'],g1['sessionToken'],g2['sessionToken'])]
  for t in threads:t.start()
  for t in threads:t.join()
  self.assertEqual(results.count(200),1)
  self.assertEqual(results.count(409),2)
  # Over-budget bid rejected
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='bid',lotKey=lot['key'],amount=500.0),g1['sessionToken'])[0],409)
  # Reconnect via /api/auction/room restores synchronized state
  _,reconn=self.call(f'/api/auction/room?code={code}',token=g2['sessionToken'])
  self.assertEqual(reconn['room']['pool'][0]['key'],lot['key'])
  self.assertNotIn('overall',reconn['room']['pool'][0])
  # End auction reveals ratingSnapshot
  status,ended=self.call('/api/auction/act',dict(code=code,action='end-auction',lotKey=lot['key']),host['sessionToken'])
  self.assertEqual(status,200)
  self.assertEqual(ended['room']['phase'],'summary')
  self.assertIn('ratingSnapshot',ended['room'])

 def test_custom_preset_spectator_and_league_bridge(self):
  status,created=self.call('/api/auction/create',dict(playerName='Host',team='CSK',mode='mega_2026',bidTimer=5,purseCap=80,maxOverseas=6))
  self.assertEqual(status,200)
  code=created['code']
  self.assertEqual(created['room']['purseCap'],80)
  self.assertEqual(created['room']['maxOverseas'],6)
  self.assertLessEqual(created['room']['franchises']['CSK']['purse'],80)
  status,guest=self.call('/api/auction/join',dict(code=code,playerName='Guest',team='MI'));self.assertEqual(status,200)
  self.call('/api/auction/act',dict(code=code,action='ready',ready=True),guest['sessionToken'])
  status,spec=self.call('/api/auction/join',dict(code=code,playerName='Watcher',spectate=True))
  self.assertEqual(status,200)
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='start'),created['sessionToken'])[0],200)
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='chat',text='Nice pick!'),spec['sessionToken'])[0],200)
  self.assertEqual(self.call('/api/auction/act',dict(code=code,action='bid',amount=2.0),spec['sessionToken'])[0],403)
  status,sess=self.call('/api/session',dict(name='LeagueHost'))
  self.assertEqual(status,200)
  payload=dict(token=sess['token'],auctionCode=code,franchises={'FAKE':{}})
  self.assertEqual(self.call('/api/rooms/from-auction',payload)[0],401)
  self.assertEqual(self.call('/api/rooms/from-auction',payload,created['sessionToken'])[0],400)
  self.call('/api/auction/act',dict(code=code,action='end-auction'),created['sessionToken'])
  status,league=self.call('/api/rooms/from-auction',payload,created['sessionToken'])
  self.assertEqual(status,200)
  self.assertTrue(len(league['code'])>=5)

 def test_no_bot_mode_prunes_empty_teams(self):
  status,created=self.call('/api/auction/create',dict(playerName='Host',team='CSK',mode='mega_2026',bidTimer=5,aiEnabled=False))
  self.assertEqual(status,200)
  code=created['code']
  self.assertFalse(created['room']['aiEnabled'])
  status,guest=self.call('/api/auction/join',dict(code=code,playerName='Guest1',team='MI'))
  self.assertEqual(status,200)
  status,started=self.call('/api/auction/act',dict(code=code,action='start',force=True),created['sessionToken'])
  self.assertEqual(status,200)
  self.assertEqual(set(started['room']['franchises'].keys()),{'CSK','MI'})

if __name__=='__main__':unittest.main()
