"""Auction integration: identity, finance, lifecycle and durable recovery."""
import json,sys,tempfile,unittest,sqlite3
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auction_service import AuctionService,AuctionError
from auction_catalog import Catalog

class AuctionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.catalog=Catalog()
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.now=1000.;self.path=Path(self.temp.name)/'rooms.sqlite3'
  self.service=AuctionService(self.path,lambda f,p:0,lambda:self.now,self.catalog)
 def tearDown(self):self.service.close();self.temp.cleanup()
 def create(self,mode='full_2026',team='MI'):
  self.host=self.service.create(dict(mode=mode,team=team,playerName='Host',franchises={'MI':{'purse':999}},pool=[{'key':'fake'}]))
  self.room=self.service.rooms[self.host['code']];return self.host
 def act(self,action,identity=None,**values):
  identity=identity or self.host
  return self.service.act(dict(code=self.host['code'],playerId=identity['playerId'],action=action,lotKey=self.service.lot(self.room)['key'] if self.service.lot(self.room) else None,**values),identity['sessionToken'])['room']
 def start(self):self.act('start');return self.service.lot(self.room)
 def test_canonical_modes(self):
  for mode in ('full_2026','legacy'):
   self.create(mode);self.start()
   self.assertTrue(all(not f['squad'] and f['purse']==120 for f in self.room['franchises'].values()))
   self.assertFalse(any(p['key']=='fake' for p in self.room['pool']))
  self.assertGreater(len(self.catalog.setup('full_2026')[1]),272)
 def test_contract_refund_once_and_before_start(self):
  self.create('retentions_2026');p=self.room['franchises']['MI']['squad'][0];price=p['price']
  self.act('release-player',key=p['key']);self.act('release-player',key=p['key'])
  self.assertEqual(self.room['franchises']['MI']['purse'],round(2.75+price,2))
  counts={t:len(f['squad']) for t,f in self.room['franchises'].items()};self.start()
  self.assertEqual(counts,{t:len(f['squad']) for t,f in self.room['franchises'].items()})
  with self.assertRaises(AuctionError):self.act('release-player',key=p['key'])
  owned={p['key'] for f in self.room['franchises'].values() for p in f['squad']}
  self.assertFalse(owned & {p['key'] for p in self.room['pool']})
 def test_identity_not_public_id(self):
  self.create();guest=self.service.join(dict(code=self.host['code'],playerName='Guest',team='CSK'))
  with self.assertRaises(AuctionError):self.service.get(self.host['code'],self.host['playerId'])
  with self.assertRaises(AuctionError):self.service.act(dict(code=self.host['code'],playerId=self.host['playerId'],action='chat',text='fake'),guest['sessionToken'])
  with self.assertRaises(AuctionError):self.act('start',guest)
  public=json.dumps(self.service.get(self.host['code'],guest['sessionToken']))
  self.assertNotIn(self.host['sessionToken'],public);self.assertNotIn('_sessions',public)
  with self.assertRaises(AuctionError):self.act('start')
  self.act('ready',guest,ready=True);self.start()
 def test_bid_rules_and_sale(self):
  self.create();lot=self.start();amount=lot['basePrice'];f=self.room['franchises']['MI'];purse=f['purse']
  for bad in (-1,0,float('nan'),float('inf'),amount+.01):
   with self.assertRaises(AuctionError):self.act('bid',amount=bad)
  with self.assertRaises(AuctionError):self.service.act(dict(code=self.host['code'],action='bid',amount=amount,lotKey='old'),self.host['sessionToken'])
  self.act('bid',amount=amount)
  with self.assertRaises(AuctionError):self.act('bid',amount=self.service.next_bid(amount))
  self.now+=11;self.service.tick(self.room)
  self.assertEqual(f['purse'],round(purse-amount,2));self.assertEqual(self.room['soldList'][0]['key'],lot['key'])
  self.assertEqual(self.room['gavelCount'],3)
  self.now+=3;self.service.tick(self.room);self.assertEqual(self.room['lotIndex'],1)
 def test_storage_failure_restores_bid(self):
  self.create();lot=self.start();version=self.room['version']
  with patch.object(self.service.store,'save',side_effect=sqlite3.OperationalError('disk full')):
   with self.assertRaises(sqlite3.Error):self.act('bid',amount=lot['basePrice'])
  self.assertIsNone(self.room['leadingTeam']);self.assertEqual(self.room['version'],version);self.assertEqual(self.room['_events'],[])
 def test_quick_raises_follow_current_increment(self):
  self.create();lot=self.start();self.act('bid',amount=lot['basePrice']+1)
  self.assertEqual(self.room['currentBid'],lot['basePrice']+1)
 def test_limits(self):
  f={'squad':[],'purse':5};p={'key':'new','overseas':False}
  self.assertFalse(self.service.can_buy(f,p,.3))
  f['purse']=100;f['squad']=[dict(key=str(i),overseas=True) for i in range(8)]
  self.assertFalse(self.service.can_buy(f,dict(p,overseas=True),1))
  f['squad']=[dict(key=str(i)) for i in range(25)];self.assertFalse(self.service.can_buy(f,p,1))
 def test_expired_lot_rejects_late_bid(self):
  self.create();lot=self.start();self.now+=11
  with self.assertRaises(AuctionError):self.act('bid',amount=lot['basePrice'])
  self.assertEqual(self.room['gavelCount'],-1)
 def test_server_clock_pause_host_recovery(self):
  self.create();guest=self.service.join(dict(code=self.host['code'],playerName='Guest'))
  self.act('ready',guest,ready=True);self.start();self.act('pause');self.now+=100;self.service.tick(self.room)
  self.assertEqual(self.room['gavelCount'],0)
  self.service.get(self.host['code'],guest['sessionToken']);self.service.tick(self.room)
  self.assertEqual(self.room['hostId'],guest['playerId'])
  self.act('resume-clock',guest);self.now+=11;self.service.tick(self.room);self.assertEqual(self.room['gavelCount'],-1)
 def test_durable_recovery_and_private_history(self):
  self.create();lot=self.start();self.act('bid',amount=lot['basePrice']);self.now+=11;self.service.tick(self.room)
  code=self.host['code'];token=self.host['sessionToken'];self.service.close()
  self.service=AuctionService(self.path,lambda f,p:0,lambda:self.now,self.catalog)
  recovered=self.service.get(code,token,history=True)
  self.assertEqual(len(recovered['room']['soldList']),1)
  self.assertEqual([e['type'] for e in recovered['events']],['bid','sold'])
  with self.assertRaises(AuctionError):self.service.get(code,'wrong',history=True)
 def test_retention_prices_not_client_supplied(self):
  self.create('mega_2026');f=self.room['franchises']['MI'];p=f['eligibleRoster'][0]
  self.act('set-retentions',team='MI',retentions=[dict(p,price=-1000)])
  self.assertEqual(f['purse'],116 if p.get('uncapped') else 102)
  with self.assertRaises(AuctionError):self.act('set-retentions',team='CSK',retentions=[])
  with self.assertRaises(AuctionError):self.act('set-retentions',retentions=[p,p])
 def test_simultaneous_bids_have_one_winner(self):
  self.create();guest=self.service.join(dict(code=self.host['code'],playerName='Guest'));self.act('ready',guest,ready=True);lot=self.start()
  def bid(identity):
   try:self.act('bid',identity,amount=lot['basePrice']);return True
   except AuctionError:return False
  with ThreadPoolExecutor(2) as pool:results=list(pool.map(bid,[self.host,guest]))
  self.assertEqual(sum(results),1);self.assertEqual(len(self.room['_events']),1)
 def test_end_completes_owned_legal_teams_without_overspend(self):
  self.create();self.start();self.act('end-auction')
  owned=[p['key'] for f in self.room['franchises'].values() for p in f['squad']]
  self.assertEqual(len(owned),len(set(owned)))
  for f in self.room['franchises'].values():
   self.assertEqual(len(f['squad']),12);self.assertGreaterEqual(f['purse'],0)
   self.assertLessEqual(sum(p['overseas'] for p in f['squad']),4)
   self.assertTrue(any(self.catalog.cards[p['key']].get('wk') or p.get('isWK') or p.get('category')=='WK' for p in f['squad']))

if __name__=='__main__':unittest.main()
