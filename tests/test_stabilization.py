"""Local stabilization regressions; all databases are disposable."""
import ast,copy,json,os,random,sqlite3,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['DATABASE_URL']=''
from auction_service import AuctionService,AuctionError
from auction_catalog import Catalog
from online_service import OnlineService,OnlineError
from online_rules import legal_lineup,auction_lineup
from db_store import SqliteOnlineStore

class Stabilization(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.catalog=Catalog()
  tree=ast.parse(Path('server.py').read_text());fun=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='calculate_ai_valuation');scope={};exec(compile(ast.Module(body=[fun],type_ignores=[]),'server.py','exec'),scope);cls.valuation=staticmethod(scope['calculate_ai_valuation'])
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.now=1000
  self.auctions=AuctionService(Path(self.temp.name)/'auctions.db',self.valuation,lambda:self.now,self.catalog)
  self.online=OnlineService(Path(self.temp.name)/'online.db')
 def tearDown(self):self.auctions.close();self.online.store.close();self.temp.cleanup()
 def create(self,mode='full_2026',count=2,ai=False,**kw):
  host=self.auctions.create(dict(mode=mode,team='CSK',playerName='Host',aiEnabled=ai,**kw));self.ids=[host];self.room=self.auctions.rooms[host['code']]
  for i,team in enumerate(list(self.room['franchises'])[1:count]):self.ids.append(self.auctions.join(dict(code=host['code'],team=team,playerName=f'Guest {i}')))
  return self.room
 def act(self,action,identity=0,**kw):return self.auctions.act(dict(code=self.room['code'],action=action,**kw),self.ids[identity]['sessionToken'])
 def complete(self):self.act('start',force=True);self.act('end-auction')
 def bridge(self,index=0):
  while len(getattr(self,'sessions',[]))<=index:
   if not hasattr(self,'sessions'):self.sessions=[]
   self.sessions.append(self.online.create_session(dict(name=f'League manager {len(self.sessions)}')))
  return self.online.create_room_from_auction(dict(token=self.sessions[index]['token'],auctionCode=self.room['code'],franchises={'FAKE':{}}),self.auctions,self.ids[index]['sessionToken'])['code']
 def online_act(self,code,index,kind,**kw):
  if kind=='next':kw.setdefault('expectedStep',self.online.view(self.online.rooms[code],self.online.sessions[self.sessions[index]['token']]['id'])['seasonStep'])
  return self.online.act(code,dict(token=self.sessions[index]['token'],action=dict(type=kind,**kw)))
 def test_presets_validate_every_format_and_conserve_custom_purses(self):
  accepted=rejected=0
  for mode in ('full_2026','mega_2026','retentions_2026'):
   for purse in (45,80,120,150):
    for overseas in (6,8,10):
     try:result=self.auctions.create(dict(mode=mode,team='CSK',playerName='Preset',purseCap=purse,maxOverseas=overseas))
     except AuctionError as e:
      self.assertNotIn(mode,('full_2026'));self.assertRegex(str(e),'retained|Retained');rejected+=1;continue
     accepted+=1;r=self.auctions.rooms[result['code']]
     for f in r['franchises'].values():
      if purse!=120:self.assertAlmostEqual(f['purse']+sum(p['price'] for p in f['squad']),purse)
      self.assertGreaterEqual(f['purse'],0);self.assertLessEqual(sum(bool(p.get('overseas')) for p in f['squad']),overseas)
  print(f'PRESETS: {accepted} accepted, {rejected} explicitly rejected, 36 total',flush=True)
 def test_invalid_presets_and_types_do_not_create_rooms(self):
  for field,values in {'maxOverseas':[None,'8',True,4,7,100], 'aiEnabled':['false',0,None], 'purseCap':[None,'120',0,100]}.items():
   for value in values:
    with self.assertRaises(AuctionError):self.auctions.create(dict(mode='full_2026',**{field:value}))
  self.assertFalse(self.auctions.rooms)
 def test_no_bot_pruning_returns_abandoned_retentions_to_pool(self):
  self.create('mega_2026');dropped={p['key'] for t,f in self.room['franchises'].items() if t not in ('CSK','MI') for p in f['squad']}
  self.act('start',force=True);self.assertEqual(set(self.room['franchises']),{'CSK','MI'})
  self.assertTrue(dropped<={p['key'] for p in self.room['pool']});self.assertFalse(self.auctions._ai(self.room))
 def test_no_bot_team_counts_two_through_ten(self):
  for n in range(2,11):
   self.create(count=n);self.act('start',force=True);self.assertEqual(len(self.room['franchises']),n)
   lot=self.auctions.lot(self.room);self.act('bid',amount=lot['basePrice'],lotKey=lot['key']);self.now+=11;self.auctions.tick(self.room)
   self.assertEqual(len(self.room['soldList']),1);self.assertFalse(self.auctions._ai(self.room))
 def test_no_rating_or_private_token_in_any_active_player_container(self):
  self.create('mega_2026');r=self.auctions.view(self.room)
  def walk(v):
   if isinstance(v,dict):
    self.assertFalse(set(v)&{'overall','bat','bowl','ratingSnapshot','_sessions','_chatAt'})
    for q in v.values():walk(q)
   elif isinstance(v,list):
    for q in v:walk(q)
  walk(r);self.assertTrue(all(p['key'] in self.room['ratingSnapshot'] for f in self.room['franchises'].values() for p in f['squad']))
 def test_spectator_never_inherits_host(self):
  self.create();spec=self.auctions.join(dict(code=self.room['code'],spectate=True,playerName='Watcher'))
  self.now+=36;self.auctions.get(self.room['code'],spec['sessionToken']);self.auctions.tick(self.room);self.assertEqual(self.room['hostId'],self.ids[0]['playerId'])
  self.auctions.get(self.room['code'],self.ids[1]['sessionToken']);self.auctions.tick(self.room);self.assertEqual(self.room['hostId'],self.ids[1]['playerId'])
 def test_kick_leading_bid_preserves_sale_and_never_activates_bot(self):
  self.create(ai=True);self.act('start',force=True);lot=self.auctions.lot(self.room);guest_team=self.room['players'][1]['team']
  self.act('bid',1,lotKey=lot['key'],amount=lot['basePrice']);self.act('kick',targetId=self.ids[1]['playerId']);self.assertIn(guest_team,self.room['_humanTeams'])
  with self.assertRaises(AuctionError):self.act('bid',1,lotKey=lot['key'],amount=lot['basePrice']+.5)
  self.now+=11;self.auctions.tick(self.room);self.assertEqual(self.room['soldList'][0]['team'],guest_team)
 def test_waiting_poll_rechecks_revoked_session(self):
  self.create();version=self.room['version'];result=[]
  def poll():
   try:self.auctions.get(self.room['code'],self.ids[1]['sessionToken'],version)
   except AuctionError as e:result.append(e.status)
  t=threading.Thread(target=poll);t.start();time.sleep(.05);self.act('kick',targetId=self.ids[1]['playerId']);t.join(2)
  self.assertFalse(t.is_alive());self.assertEqual(result,[401])
 def test_chat_validation_rate_limit_and_isolation(self):
  self.create();self.act('chat',text='<script>test</script>')
  with self.assertRaises(AuctionError) as err:self.act('chat',text='spam')
  self.assertEqual(err.exception.status,429)
  for msg in ('',' ', 'a'*501):
   with self.assertRaises(AuctionError):self.act('chat',text=msg)
  self.now+=1;self.act('chat',1,text='one reaction');self.assertEqual(self.room['chat'][-1]['text'],'one reaction')
 def test_bridge_authorization_completion_idempotence_and_ownership(self):
  self.create();
  with self.assertRaises(OnlineError):self.bridge()
  self.complete()
  with self.assertRaises(OnlineError):self.bridge(1)
  code=self.bridge();self.assertEqual(self.bridge(),code);self.assertEqual(self.bridge(1),code)
  r=self.online.rooms[code];self.assertEqual(r['phase'],'lineup');self.assertEqual([p['team'] for p in r['players']],['CSK','MI']);self.assertEqual(set(r['auctionTeams']),{'CSK','MI'})
  self.assertEqual(r['auctionFranchises'],self.room['franchises']);self.assertEqual(len(self.online.rooms),1)
  self.assertTrue(all(legal_lineup(p['slots'],r['auctionCards'],False) for p in r['players']))
  intruder=self.online.create_session(dict(name='Intruder'))
  with self.assertRaises(OnlineError):self.online.join_room(code,intruder)
  with self.assertRaises(AuctionError):self.online.create_room_from_auction(dict(token=intruder['token'],auctionCode=self.room['code']),self.auctions,'forged')
 def test_three_team_bridge_finishes_and_survives_both_services_restart(self):
  self.create(count=3);self.complete();code=self.bridge()
  for i in (1,2):self.assertEqual(self.bridge(i),code)
  r=self.online.rooms[code]
  for i in range(3):self.online_act(code,i,'ready')
  self.online_act(code,0,'next',all=True);self.assertTrue(r['season']['leagueDone']);self.assertEqual(len(r['season']['standings']),3)
  path=self.online.db_path;self.online.store.close();self.online=OnlineService(path)
  self.online_act(code,1,'next',all=True);self.assertTrue(self.online.view(self.online.rooms[code],self.online.sessions[self.sessions[1]['token']]['id'])['season']['leagueDone'])
  self.online_act(code,1,'next',all=True);r=self.online.rooms[code];self.assertEqual(r['phase'],'done');self.assertIn(r['season']['champion'],r['auctionTeams'])
  self.assertTrue(all(m['home']!=m['away'] and m['home'] in r['auctionTeams'] and m['away'] in r['auctionTeams'] for m in r['matches']))
  self.assertEqual(self.online.profile(self.sessions[0])['rooms'],1)
  path=self.auctions.store.path;self.auctions.close();self.auctions=AuctionService(path,self.valuation,lambda:self.now,self.catalog)
  self.room=self.auctions.rooms[self.ids[0]['code']];self.assertEqual(self.bridge(),code)
 def test_conflicting_trade_atomicity_cancellation_and_unlock(self):
  self.create(count=3);self.complete();code=self.bridge()
  for i in (1,2):self.bridge(i)
  r=self.online.rooms[code];cards=r['auctionCards'];a,b=r['players'][:2]
  pair=next((give,want) for give in a['slots'] for want in b['slots'] if cards[give]['role']==cards[want]['role'] and legal_lineup([want if k==give else k for k in a['slots']],cards,False) and legal_lineup([give if k==want else k for k in b['slots']],cards,False) and abs(next(p['price'] for p in r['auctionFranchises'][a['team']]['squad'] if p['key']==give)-next(p['price'] for p in r['auctionFranchises'][b['team']]['squad'] if p['key']==want))<1)
  for _ in range(2):self.online_act(code,0,'propose-trade',to=b['id'],give=pair[0],want=pair[1])
  self.assertEqual(len(r['trades']),1)
  offer=r['trades'][0];before=sorted(p for q in r['players'] for p in q['picks'])
  with self.assertRaises(OnlineError):self.online_act(code,2,'respond-trade',id=offer['id'],accept=True)
  def accept(offer):
   try:self.online_act(code,1,'respond-trade',id=offer['id'],accept=True);return 200
   except OnlineError as error:return error.status
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(accept,[offer,offer]))
  self.assertEqual(sorted(results),[200,404])
  self.assertEqual([t['status'] for t in r['trades']],['accepted'])
  self.assertEqual(sorted(p for q in r['players'] for p in q['picks']),before)
  self.online_act(code,0,'ready');self.online_act(code,0,'unready');self.assertFalse(r['players'][0]['ready'])
  self.online_act(code,0,'propose-trade',to=b['id'],give=pair[1],want=pair[0]);offer=r['trades'][-1];self.online_act(code,0,'cancel-trade',id=offer['id']);self.assertEqual(offer['status'],'cancelled')
 def test_duplicate_trade_submission_creates_one_pending_offer(self):
  self.create();self.complete();code=self.bridge();self.bridge(1);r=self.online.rooms[code];a,b=r['players'][:2];cards=r['auctionCards']
  pair=next((give,want) for give in a['slots'] for want in b['slots'] if cards[give]['role']==cards[want]['role'] and legal_lineup([want if k==give else k for k in a['slots']],cards,False) and legal_lineup([give if k==want else k for k in b['slots']],cards,False))
  for _ in range(2):self.online_act(code,0,'propose-trade',to=b['id'],give=pair[0],want=pair[1])
  self.assertEqual(len(r['trades']),1);self.assertEqual(r['trades'][0]['status'],'pending')
 def test_online_storage_failure_rolls_back_trade(self):
  self.create();self.complete();code=self.bridge();self.bridge(1);r=self.online.rooms[code];before=json.dumps(r,sort_keys=True)
  with patch.object(self.online.store,'save_batch',side_effect=sqlite3.OperationalError('disk full')):
   with self.assertRaises(sqlite3.Error):self.online_act(code,0,'ready')
  self.assertEqual(json.dumps(r,sort_keys=True),before)
 def test_sqlite_batch_rolls_back_all_writes(self):
  store=self.online.store;store.save_session('existing','{}')
  store.db.execute("CREATE TRIGGER fail_session BEFORE INSERT ON sessions WHEN NEW.token='fail' BEGIN SELECT RAISE(ABORT,'test failure'); END;")
  with self.assertRaises(sqlite3.Error):store.save_batch({'new':'{}'},{'fail':'{}'})
  self.assertFalse(list(store.db.execute("SELECT code FROM rooms WHERE code='new'")))
 def test_completed_human_leagues_two_through_ten(self):
  for n in range(2,11):
   self.sessions=[];self.create(count=n);self.complete();code=self.bridge()
   for i in range(1,n):self.assertEqual(self.bridge(i),code)
   for i in range(n):self.online_act(code,i,'ready')
   for _ in range(4):
    if self.online.rooms[code]['phase']=='done':break
    self.online_act(code,0,'next',all=True)
   r=self.online.rooms[code];self.assertEqual(r['phase'],'done');self.assertEqual(len(r['season']['standings']),n)
 def test_missing_engine_and_guest_close_reject_without_mutation(self):
  self.create();self.complete();code=self.bridge();self.bridge(1);r=self.online.rooms[code]
  with self.assertRaises(OnlineError) as error:self.online_act(code,1,'close')
  self.assertEqual(error.exception.status,403);self.assertFalse(r['closed'])
  self.online_act(code,0,'ready');before=json.dumps(r,sort_keys=True)
  with patch('online_service.shutil.which',return_value=None):
   with self.assertRaises(OnlineError) as error:self.online_act(code,1,'ready')
  self.assertEqual(error.exception.status,503);self.assertEqual(json.dumps(r,sort_keys=True),before)
 def test_idle_presence_changes_are_broadcast(self):
  self.create();self.auctions.tick(self.room);version=self.room['version'];self.now+=36
  self.auctions.get(self.room['code'],self.ids[0]['sessionToken']);self.auctions.tick(self.room)
  self.assertGreater(self.room['version'],version);self.assertFalse(self.auctions.view(self.room)['players'][1]['online'])
 def test_league_lineup_ownership_lock_and_concurrent_bridge(self):
  self.create();self.complete();code=self.bridge();self.bridge(1)
  with ThreadPoolExecutor(max_workers=4) as pool:self.assertEqual(set(pool.map(lambda _:self.bridge(),range(4))),{code})
  r=self.online.rooms[code];keys=list(r['players'][0]['slots']);self.online_act(code,0,'select-lineup',keys=keys)
  keys[0]=r['players'][1]['slots'][0]
  with self.assertRaises(OnlineError):self.online_act(code,0,'select-lineup',keys=keys)
  self.online_act(code,0,'ready')
  with self.assertRaises(OnlineError):self.online_act(code,0,'select-lineup',keys=r['players'][0]['slots'])
  with self.assertRaises(AuctionError):self.act('kick',targetId=self.ids[1]['playerId'])
 def test_malformed_actions_and_taken_franchise_reject_safely(self):
  self.create()
  with self.assertRaises(AuctionError):self.auctions.join(dict(code=self.room['code'],playerName=123,spectate=True))
  with self.assertRaises(AuctionError) as error:self.auctions.join(dict(code=self.room['code'],playerName='Duplicate seat',team='CSK'))
  self.assertEqual(error.exception.status,409)
  self.complete();code=self.bridge()
  with self.assertRaises(OnlineError):self.online.act(code,dict(token=self.sessions[0]['token'],action=['invalid']))
 def test_removed_legacy_mode_rejects_new_and_preserves_old_rooms(self):
  with self.assertRaises(AuctionError):self.create('legacy',ai=True)
  self.create();self.room['mode']='legacy';version=self.room['version']
  with self.assertRaises(AuctionError) as error:self.auctions.get(self.room['code'],self.ids[0]['sessionToken'])
  self.assertEqual(error.exception.status,410);self.auctions.tick(self.room);self.assertEqual(self.room['version'],version)
 def test_all_ten_personalities_apply_to_canonical_set_ids(self):
  profiles=[('PBKS','BA1',80,80),('CSK','SP1',80,80),('MI','UFA1',80,80),('SRH','M1',80,90),('RCB','M2',90,80),('KKR','AL1',80,80),('RR','UBA1',80,80),('DC','UWK1',80,80),('GT','FA1',80,80),('LSG','UAL1',80,80)]
  for code,category,overall,bat in profiles:
   lot=dict(category=category,overall=overall,bat=bat,basePrice=.3,role='batter',styles=[],uncapped=category.startswith('U'))
   neutral=self.valuation(dict(code='',purse=120,squad=[]),lot)
   self.assertGreater(self.valuation(dict(code=code,purse=120,squad=[]),lot),neutral,code)
 def test_missing_saved_player_record_returns_clear_error(self):
  self.create();key=self.room['pool'][0]['key']
  with patch.dict(self.catalog.cards):
   del self.catalog.cards[key]
   with self.assertRaisesRegex(AuctionError,'records are missing'):self.act('start',force=True)
  self.assertEqual(self.room['phase'],'lobby')
 def test_simultaneous_finished_rooms_preserve_both_profile_records(self):
  codes=[]
  for _ in range(2):
   self.create();self.complete();code=self.bridge();self.bridge(1)
   for i in (0,1):self.online_act(code,i,'ready')
   codes.append(code)
  with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda code:self.online_act(code,0,'next',all=True),codes))
  for identity in self.sessions:
   profile=self.online.profile(identity);self.assertEqual(profile['rooms'],2);self.assertEqual({r['code'] for r in profile['recent']},set(codes));self.assertEqual(profile['friends'][0]['rooms'],2)
 def test_seeded_ai_auctions_finish_with_legal_purses_and_unique_ownership(self):
  for seed,purse,limit in ((11,45,6),(19,80,8),(29,150,10)):
   random.seed(seed);self.create(ai=True,purseCap=purse,maxOverseas=limit)
   with patch('auction_service.secrets.choice',side_effect=random.choice):
    self.act('start',force=True)
    for step in range(18000):
     if self.room['phase']=='summary':break
     self.now+=2;self.auctions.tick(self.room)
    else:self.fail('AI auction stalled')
   owned=[p['key'] for f in self.room['franchises'].values() for p in f['squad']]
   self.assertEqual(len(owned),len(set(owned)))
   for f in self.room['franchises'].values():
    self.assertGreaterEqual(f['purse'],0);self.assertLessEqual(len(f['squad']),25);self.assertLessEqual(sum(bool(p.get('overseas')) for p in f['squad']),limit)
   for code,f in self.room['franchises'].items():
    if code not in self.room['_humanTeams']:self.assertTrue(auction_lineup(f['squad'],{p['key']:dict(self.catalog.cards[p['key']],wk=bool(self.catalog.cards[p['key']].get('wk') or p.get('isWK'))) for p in f['squad']}),code+' AI needs a legal XII')
   print('AI seed',seed,'steps',step,'squad sizes',[len(f['squad']) for f in self.room['franchises'].values()],flush=True)

if __name__=='__main__':unittest.main()
