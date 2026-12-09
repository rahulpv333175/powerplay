"""Receipt, corrupt-save and database-outage regressions using disposable state."""
import copy,json,os,sqlite3,sys,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auction_service import AuctionService,AuctionError
from online_service import OnlineService,OnlineError
from db_store import PostgresOnlineStore,saved_records

class RemainingReliability(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'DATABASE_URL':''});self.env.start()
  self.auction=AuctionService(Path(self.temp.name)/'auction.db',lambda f,p:0,lambda:1000)
  self.online=OnlineService(Path(self.temp.name)/'online.db')
 def tearDown(self):self.auction.close();self.online.close();self.env.stop();self.temp.cleanup()
 def room(self):
  self.host=self.auction.create(dict(mode='full_2026',team='MI',playerName='Host'))
  self.room=self.auction.rooms[self.host['code']]
 def request(self,action,reference,**values):
  return dict(code=self.host['code'],action=action,requestId=reference,expectedVersion=self.room['version'],**values)
 def test_auction_concurrent_replay_and_restart(self):
  self.room();body=self.request('start','start')
  self.auction.act(body,self.host['sessionToken'],True)
  lot=self.auction.lot(self.room);body=self.request('bid','lost-bid',lotKey=lot['key'],amount=lot['basePrice'])
  with ThreadPoolExecutor(max_workers=10) as pool:
   responses=list(pool.map(lambda _:self.auction.act(body,self.host['sessionToken'],True),range(10)))
  self.assertEqual(sum(bool(r.get('replayed')) for r in responses),9)
  version=self.room['version'];events=copy.deepcopy(self.room['history'])
  self.auction.close();self.auction=AuctionService(Path(self.temp.name)/'auction.db',lambda f,p:0,lambda:1000)
  self.room=self.auction.rooms[self.host['code']]
  self.assertTrue(self.auction.act(body,self.host['sessionToken'],True)['replayed'])
  self.assertEqual(self.room['version'],version);self.assertEqual(self.room['history'],events)
  for changes in ({'amount':99},{'requestId':'old-delayed'}):
   with self.assertRaises(AuctionError):self.auction.act(body|changes,self.host['sessionToken'],True)
  self.assertFalse(any(k.startswith('_') for p in responses[0]['room']['players'] for k in p))
 def test_auction_failed_commit_rolls_back_receipt(self):
  self.room();body=self.request('ready','ready',ready=True);before=json.loads(self.auction._saved[self.room['code']])
  with patch.object(self.auction.store,'save',side_effect=sqlite3.OperationalError('offline')):
   with self.assertRaises(sqlite3.Error):self.auction.act(body,self.host['sessionToken'],True)
  self.assertEqual({k:v for k,v in self.room.items() if k!='cond'},before)
  self.assertTrue(self.auction.act(body,self.host['sessionToken'],True)['ok'])
 def test_public_actions_require_receipts_and_leave_can_replay(self):
  self.room()
  with self.assertRaises(AuctionError):self.auction.act(dict(code=self.host['code'],action='ready',ready=True),self.host['sessionToken'],True)
  identity=self.online.create_session({'name':'Host'});guest=self.online.create_session({'name':'Guest'})
  code=self.online.create_room(dict(identity,mode='h2h'))['code'];self.online.join_room(code,guest)
  with self.assertRaises(OnlineError):self.online.act(code,dict(identity,action={'type':'start'}),True)
  room=self.online.rooms[code];body=dict(guest,requestId='leave',expectedVersion=room['version'],action={'type':'leave'})
  self.online.act(code,body,True);self.assertTrue(self.online.act(code,body,True)['replayed'])
 def test_corrupt_rows_do_not_block_other_rooms_or_get_deleted(self):
  self.room();identity=self.online.create_session({'name':'Host'});code=self.online.create_room(dict(identity,mode='h2h'))['code']
  for service in (self.auction,self.online):
   db=service.store.db
   for key,body in [('BROKEN','{invalid'),('FIELDS','{}'),('ARRAY','[]')]:db.execute('INSERT INTO rooms VALUES (?,?)',(key,body))
   db.commit()
  self.auction.close();self.online.close()
  with self.assertLogs(level='WARNING'):
   self.auction=AuctionService(Path(self.temp.name)/'auction.db',lambda f,p:0,lambda:1000)
   self.online=OnlineService(Path(self.temp.name)/'online.db')
  self.assertIn(self.host['code'],self.auction.rooms);self.assertIn(code,self.online.rooms)
  for service,error in ((self.auction,AuctionError),(self.online,OnlineError)):
   self.assertEqual(service.store.db.execute('SELECT body FROM rooms WHERE code=?',('BROKEN',)).fetchone()[0],'{invalid')
   with self.assertRaisesRegex(error,'original data is preserved'):service._room('BROKEN')
 def test_postgres_load_and_transaction_failure_contract(self):
  store=object.__new__(PostgresOnlineStore);store.pool=MagicMock();store.recovery_rooms=set()
  conn=store.pool.connection.return_value.__enter__.return_value
  session={'id':'id','name':'Name'}
  conn.execute.side_effect=lambda sql,*args:MagicMock(fetchall=lambda:[('private-token',session)] if 'online_sessions' in sql else [('BROKEN','{invalid')])
  with self.assertLogs(level='WARNING') as logs:sessions,rooms=store.load_all()
  self.assertEqual(sessions,{'private-token':session});self.assertEqual(rooms,[]);self.assertEqual(store.recovery_rooms,{'BROKEN'})
  self.assertNotIn('private-token',' '.join(logs.output))
  conn.execute.side_effect=[MagicMock(),sqlite3.OperationalError('connection lost')]
  with self.assertRaises(sqlite3.Error):store.save_batch({'room':'{}'},{'token':'{}'})
  conn.commit.assert_not_called()
  self.assertIs(store.pool.connection.return_value.__exit__.call_args.args[0],sqlite3.OperationalError)
 def test_unknown_saved_player_preserves_room_for_catalog_recovery(self):
  identity=self.online.create_session({'name':'Host'});code=self.online.create_room(dict(identity,mode='h2h'))['code']
  body=json.loads(self.online._saved_rooms[code]);body['players'][0]['slots'][0]='missing-player';body['players'][0]['picks']=['missing-player']
  raw=json.dumps(body);self.online.store.save_room(code,raw);self.online.close()
  with self.assertLogs(level='WARNING'):self.online=OnlineService(Path(self.temp.name)/'online.db')
  self.assertNotIn(code,self.online.rooms)
  self.assertEqual(self.online.store.db.execute('SELECT body FROM rooms WHERE code=?',(code,)).fetchone()[0],raw)
  with self.assertRaisesRegex(OnlineError,'original data is preserved'):self.online._room(code)

if __name__=='__main__':unittest.main()
