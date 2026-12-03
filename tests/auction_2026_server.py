"""Auction integration: identity, finance, lifecycle and durable recovery."""
import json,sys,tempfile,unittest,sqlite3,os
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
  os.environ["DATABASE_URL"]=""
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
  self.create('full_2026');self.start()
  self.assertTrue(all(not f['squad'] and f['purse']==120 for f in self.room['franchises'].values()))
  self.assertFalse(any(p['key']=='fake' for p in self.room['pool']))
  with self.assertRaises(AuctionError):self.create('legacy')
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
 def test_custom_overseas_limit_applies_to_bids_and_sales(self):
  for limit,count,allowed in ((6,6,False),(10,8,True)):
   self.create();self.start();self.room['maxOverseas']=limit
   lot=dict(self.service.lot(self.room),overseas=True);self.room['pool'][self.room['lotIndex']]=lot
   self.room['franchises']['MI']['squad']=[dict(key=f'owned-{i}',overseas=True) for i in range(count)]
   if allowed:
    self.act('bid',amount=lot['basePrice']);self.now+=11;self.service.tick(self.room)
    self.assertEqual(self.room['soldList'][-1]['key'],lot['key'])
   else:
    with self.assertRaises(AuctionError):self.act('bid',amount=lot['basePrice'])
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

class AuctionLiveRegressionTests(AuctionTests):
 def test_skip_player_marks_only_current_lot_and_requires_host(self):
  self.create('full_2026');guest=self.service.join(dict(code=self.host['code'],playerName='Guest'))
  self.act('ready',guest,ready=True);p=self.start()
  with self.assertRaises(AuctionError):self.act('skip-player',guest)
  self.act('skip-player')
  self.assertEqual(self.room['lotIndex'],1)
  self.assertEqual([x['key'] for x in self.room['unsoldList']],[p['key']])
  next_player=self.service.lot(self.room);self.act('bid',amount=next_player['basePrice']);self.act('skip-player')
  self.assertEqual(self.room['lotIndex'],2)
  self.assertEqual([x['key'] for x in self.room['soldList']],[next_player['key']])
 def test_direct_sale_without_rtm_completes_immediately(self):
  self.create('mega_2026','MI')
  available={p['key']:p for p in self.room['pool']}
  p=next(available[p['key']] for p in self.room['franchises']['MI']['eligibleRoster'] if p['key'] in available)
  other=next(x for x in self.room['pool'] if x['key']!=p['key'])
  self.room['pool']=[p,other];self.room['lotIndex']=0;self.room['phase']='room';self.room['currentBid']=p['basePrice']
  self.service._bid(self.room,'CSK',p['basePrice'],'AI')
  self.service._finish(self.room)
  self.assertNotIn('rtmPending',self.room)
  self.assertEqual(self.room['gavelCount'],3)
  self.assertEqual(self.room['soldList'][0]['key'],p['key'])
  self.assertEqual(self.room['soldList'][0]['team'],'CSK')
  with self.assertRaises(AuctionError):self.act('rtm',use=True)
 def test_view_hides_pool_ratings_during_lobby_and_room(self):
  self.create('mega_2026','CSK')
  lobby_view=self.service.view(self.room)
  self.assertTrue(lobby_view['pool'])
  for p in lobby_view['pool'][:10]:
   self.assertNotIn('overall',p);self.assertNotIn('bat',p);self.assertNotIn('bowl',p)
  self.start()
  room_view=self.service.view(self.room)
  for p in room_view['pool'][:10]:
   self.assertNotIn('overall',p);self.assertNotIn('bat',p);self.assertNotIn('bowl',p)
 def test_set_retentions_keeps_pool_in_sequential_set_order(self):
  from auction_sets import ORDER
  self.create('mega_2026','CSK')
  chosen=self.room['franchises']['CSK']['eligibleRoster'][:2]
  self.act('set-retentions',team='CSK',retentions=[{'key':x['key']} for x in chosen])
  orders=[ORDER[p['set']] for p in self.room['pool']]
  self.assertEqual(orders,sorted(orders))
  self.assertEqual(self.room['pool'][0]['set'],'M1')
 def test_lobby_display_name_validation_rename_and_5min_countdown_auto_start(self):
  with self.assertRaises(AuctionError):self.service.create(dict(mode='full_2026',team='CSK',playerName='   '))
  self.create('full_2026','CSK')
  deadline=self.room['lobbyDeadline']
  self.assertAlmostEqual(deadline,self.now+300)
  guest=self.service.join(dict(code=self.host['code'],team='MI',playerName='Rahul'))
  with self.assertRaises(AuctionError):self.service.join(dict(code=self.host['code'],team='RCB',playerName='rahul'))
  self.service.act(dict(code=self.host['code'],action='rename',name='Rahul M'),guest['sessionToken'])
  self.assertEqual(next(p['name'] for p in self.room['players'] if p['id']==guest['playerId']),'Rahul M')
  # Unready guest does not block auto-launch when 5-minute countdown expires
  self.now=deadline+1;self.service.tick(self.room)
  self.assertEqual(self.room['phase'],'room')
  self.assertTrue(all(p['ready'] for p in self.room['players']))
 def test_host_force_start_and_unauthorized_guest_blocked(self):
  self.create('full_2026','CSK')
  guest=self.service.join(dict(code=self.host['code'],team='MI',playerName='Amit'))
  # Guest cannot force-start (403)
  with self.assertRaises(AuctionError) as ctx:
   self.service.act(dict(code=self.host['code'],action='start',force=True),guest['sessionToken'])
  self.assertEqual(ctx.exception.status,403)
  # Unconfirmed host start fails when guest is not ready
  with self.assertRaises(AuctionError):
   self.service.act(dict(code=self.host['code'],action='start'),self.host['sessionToken'])
  # Host force-start succeeds and preserves guest franchise
  res=self.service.act(dict(code=self.host['code'],action='start',force=True),self.host['sessionToken'])
  self.assertEqual(res['room']['phase'],'room')
  self.assertEqual(res['room']['lotIndex'],0)
  self.assertEqual(res['room']['lobbyRemaining'],0)
  # Subsequent tick after deadline does not re-initialize lotIndex
  self.now+=400;self.service.tick(self.room)
  self.assertEqual(self.room['lotIndex'],0)
 def test_multiple_rooms_have_independent_lobby_deadlines(self):
  r1=self.service.create(dict(mode='full_2026',team='CSK',playerName='HostA'))
  self.now+=45
  r2=self.service.create(dict(mode='full_2026',team='MI',playerName='HostB'))
  self.assertAlmostEqual(r2['room']['lobbyDeadline']-r1['room']['lobbyDeadline'],45)
 def test_host_can_kick_guest_and_free_franchise(self):
  self.create('full_2026','CSK')
  guest=self.service.join(dict(code=self.host['code'],team='MI',playerName='GuestKick'))
  with self.assertRaises(AuctionError) as ctx:
   self.service.act(dict(code=self.host['code'],action='kick',targetId=self.host['playerId']),guest['sessionToken'])
  self.assertEqual(ctx.exception.status,403)
  with self.assertRaises(AuctionError):
   self.service.act(dict(code=self.host['code'],action='kick',targetId=self.host['playerId']),self.host['sessionToken'])
  res=self.service.act(dict(code=self.host['code'],action='kick',targetId=guest['playerId']),self.host['sessionToken'])
  self.assertEqual(len(res['room']['players']),1)
  with self.assertRaises(AuctionError) as ctx2:
   self.service.get(self.host['code'],guest['sessionToken'])
  self.assertEqual(ctx2.exception.status,401)
  # Freed franchise MI can be joined by a new player
  rejoined=self.service.join(dict(code=self.host['code'],team='MI',playerName='NewGuest'))
  self.assertEqual(len(rejoined['room']['players']),2)
 def test_spectator_mode_accelerated_round_and_custom_settings(self):
  res=self.service.create(dict(mode='full_2026',team='CSK',playerName='HostSpec',maxOverseas=6,aiEnabled=False))
  code=res['code'];self.room=self.service.rooms[code]
  self.assertEqual(res['room']['maxOverseas'],6);self.assertFalse(res['room']['aiEnabled'])
  self.service.act(dict(code=code,action='start'),res['sessionToken'])
  spec=self.service.join(dict(code=code,playerName='Watcher',spectate=True))
  with self.assertRaises(AuctionError) as ctx:
   self.service.act(dict(code=code,action='bid',lotKey=self.room['pool'][0]['key'],amount=self.room['pool'][0]['basePrice']),spec['sessionToken'])
  self.assertEqual(ctx.exception.status,403)
  # Skip first player (goes unsold), end auction, then run accelerated round
  self.service.act(dict(code=code,action='skip-player',lotKey=self.room['pool'][0]['key']),res['sessionToken'])
  self.service.act(dict(code=code,action='end-auction',lotKey=self.room['pool'][1]['key']),res['sessionToken'])
  self.assertEqual(self.room['phase'],'summary')
  acc=self.service.act(dict(code=code,action='accelerated-round'),res['sessionToken'])
  self.assertEqual(acc['room']['phase'],'room')
  self.assertEqual(acc['room']['pool'][acc['room']['lotIndex']]['set'],'ACC')
 def test_skip_preserves_current_sale_and_marks_every_skipped_player(self):
  self.create('full_2026');pool=self.room['pool'];group=pool[0]['set'];expected={p['key'] for p in pool if p['set']==group};p=self.start()
  self.act('bid',amount=p['basePrice']);self.act('skip-set')
  self.assertEqual(len(self.room['soldList']),1);self.assertEqual(self.room['soldList'][0]['key'],p['key'])
  self.assertEqual({x['key'] for x in self.room['unsoldList']},expected-{p['key']})
  self.assertNotEqual(self.service.lot(self.room)['set'],group)
  self.assertTrue(any(e['type']=='sold' and e['key']==p['key'] for e in self.room['history']))
 def test_all_sets_contiguous_until_the_entire_pool_is_resolved(self):
  from auction_sets import ORDER
  self.create('full_2026');self.start();seen=[];keys=[]
  while self.service.lot(self.room):
   p=self.service.lot(self.room);seen.append(ORDER[p['set']]);keys.append(p['key']);self.service._finish(self.room);self.service._next(self.room)
  self.assertEqual(seen,sorted(seen));self.assertEqual(len(keys),len(set(keys)));self.assertEqual(self.room['phase'],'summary')
  resolved=[p['key'] for p in self.room['unsoldList']+self.room['soldList']]
  self.assertEqual(set(resolved),set(keys));self.assertEqual(len(resolved),len(keys))
 def test_end_preserves_live_bid_and_history_after_next_player(self):
  self.create('full_2026');p=self.start();self.act('bid',amount=p['basePrice']);self.now+=11;self.service.tick(self.room);self.act('next-lot')
  self.assertTrue(any(e['type']=='sold' and e['key']==p['key'] for e in self.room['history']))
  next_player=self.service.lot(self.room);self.act('bid',amount=next_player['basePrice']);self.act('end-auction')
  self.assertEqual(self.room['phase'],'summary');self.assertEqual(sum(p['key']==next_player['key'] for p in self.room['soldList']),1)

if __name__=='__main__':unittest.main()
