"""Complete multiplayer drafts and seasons, with identity and record regressions."""
import json,random,sys,tempfile,unittest,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from online_service import OnlineService,OnlineError
from online_rules import open_slots,legal_lineup

class OnlineLifecycle(unittest.TestCase):
 def setUp(self):
  os.environ["DATABASE_URL"]=""
  self.temp=tempfile.TemporaryDirectory();self.service=OnlineService(Path(self.temp.name)/'online.sqlite3');random.seed(19)
 def tearDown(self):self.service.db.close();self.temp.cleanup()
 def create(self,mode='h2h',count=2):
  self.identities=[self.service.create_session({'name':f'Manager {i}'}) for i in range(count)]
  self.code=self.service.create_room({'token':self.identities[0]['token'],'mode':mode})['code']
  for identity in self.identities[1:]:self.service.join_room(self.code,identity)
  self.room=self.service.rooms[self.code]
 def act(self,identity,kind,**values):
  if kind=='next':values.setdefault('expectedStep',self.service.view(self.room,self.service.sessions[identity['token']]['id'])['seasonStep'])
  return self.service.act(self.code,{'token':identity['token'],'action':{'type':kind,**values}})
 def test_action_receipt_survives_restart_and_rejects_stale_retries(self):
  self.create();self.act(self.identities[0],'start')
  player=next(p for p in self.room['players'] if p['id']==self.room['draft']['turn'])
  identity=next(s for s in self.identities if self.service.sessions[s['token']]['id']==player['id'])
  body=dict(token=identity['token'],requestId='lost-reroll',expectedVersion=self.room['version'],action={'type':'reroll'})
  self.service.act(self.code,body);version=self.room['version'];pack=self.room['draft']['pack'];deadline=self.room['draft']['deadline']
  from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=10) as pool:
   replies=list(pool.map(lambda _:self.service.act(self.code,body),range(10)))
  self.assertTrue(all(r['replayed'] for r in replies));self.assertEqual(player['rerolls'],2);self.assertEqual(self.room['version'],version)
  self.service.db.close();self.service=OnlineService(Path(self.temp.name)/'online.sqlite3');self.room=self.service.rooms[self.code]
  self.assertTrue(self.service.act(self.code,body)['replayed']);self.assertEqual(self.room['draft']['pack'],pack);self.assertEqual(self.room['draft']['deadline'],deadline)
  for changed in ({'requestId':'delayed-new-action'},{'action':{'type':'pick','key':'bad','slot':0}},{'expectedVersion':True,'requestId':'invalid-version'}):
   with self.assertRaises(OnlineError):self.service.act(self.code,body|changed)
  self.assertEqual(self.room['version'],version)
  for i in range(130):
   self.service.act(self.code,dict(token=identity['token'],requestId=f'chat-{i}',expectedVersion=self.room['version'],action={'type':'say','text':str(i)}))
  self.assertEqual(len(self.room['_actions']),128)
  with self.assertRaises(OnlineError):self.service.act(self.code,body)
 def test_failed_action_does_not_consume_receipt(self):
  self.create()
  body=dict(token=self.identities[0]['token'],requestId='retry',expectedVersion=self.room['version'],action={'type':'reroll'})
  with self.assertRaises(OnlineError):self.service.act(self.code,body)
  self.assertFalse(self.room.get('_actions'))
  for action in ([], {'type':'say','text':float('nan')}):
   with self.assertRaises(OnlineError):self.service.act(self.code,body|{'action':action})
  body['action']={'type':'start'}
  self.service.act(self.code,body)
  self.assertTrue(self.service.act(self.code,body)['replayed'])
 def test_independent_managers_and_rematch_action_versions(self):
  self.create();version=self.room['version']
  for i,identity in enumerate(self.identities):
   self.service.act(self.code,dict(token=identity['token'],requestId='shared-reference',expectedVersion=version,action={'type':'say','text':'hello'}))
  self.draft()
  for identity in self.identities:self.act(identity,'ready')
  self.act(self.identities[0],'next',all=True)
  body=dict(token=self.identities[0]['token'],requestId='rematch',expectedVersion=self.room['version'],action={'type':'rematch'})
  result=self.service.act(self.code,body);new_code=result['code']
  self.assertEqual(self.service.act(self.code,body)['code'],new_code)
  new_room=self.service.rooms[new_code]
  self.service.act(new_code,dict(token=body['token'],requestId='start-rematch',expectedVersion=new_room['version'],action={'type':'start'}))
  self.assertEqual(new_room['phase'],'draft')
 def draft(self):
  self.act(self.identities[0],'start')
  while self.room['phase']=='draft':
   player=next(p for p in self.room['players'] if p['id']==self.room['draft']['turn'])
   identity=next(s for s in self.identities if self.service.sessions[s['token']]['id']==player['id'])
   pick=next((key,slots[0]) for key in self.room['draft']['avail'] if (slots:=open_slots(self.service.cards[key],player['slots'],self.service.cards)))
   self.act(identity,'pick',key=pick[0],slot=pick[1])
  keys=[k for p in self.room['players'] for k in p['picks']]
  self.assertEqual(len(keys),len({self.service.cards[k]['id'] for k in keys}))
  self.assertTrue(all(legal_lineup(p['slots'],self.service.cards) for p in self.room['players']))
 def test_draft_rejects_illegal_slot_and_preserves_turn(self):
  self.create();self.act(self.identities[0],'start');d=self.room['draft'];p=next(p for p in self.room['players'] if p['id']==d['turn']);identity=next(s for s in self.identities if self.service.sessions[s['token']]['id']==p['id'])
  key=d['avail'][0];bad=next((n for n in range(12) if n not in open_slots(self.service.cards[key],p['slots'],self.service.cards)),None)
  if bad is not None:
   with self.assertRaises(OnlineError):self.act(identity,'pick',key=key,slot=bad)
   self.assertFalse(p['picks'])
 def test_complete_h2h_records_are_saved_once_and_survive_restart(self):
  self.create();self.draft()
  for identity in self.identities:self.act(identity,'ready')
  self.assertEqual(self.room['phase'],'season');self.act(self.identities[0],'next',all=True);self.assertEqual(self.room['phase'],'done')
  for identity in self.identities:
   profile=self.service.profile(identity);self.assertEqual(profile['rooms'],1);self.assertEqual(len(profile['recent']),1);self.assertEqual(len(profile['friends']),1)
   self.assertEqual(profile['won']+profile['lost'],len(self.room['matches']))
  self.service._record_results(self.room)
  self.assertEqual(self.service.profile(self.identities[0])['rooms'],1)
  with self.assertRaises(OnlineError):self.act(self.identities[0],'next')
  path=self.service.db_path;self.service.db.close();self.service=OnlineService(path)
  self.assertEqual(self.service.profile(self.identities[0])['rooms'],1)
 def test_mini_league_and_playoffs_finish_with_legal_unique_squads(self):
  self.create('mini',3);self.draft()
  for identity in self.identities:self.act(identity,'ready')
  for i in range(5):
   if self.room['phase']=='done':break
   self.act(self.identities[0],'next',all=True)
  self.assertEqual(self.room['phase'],'done');self.assertEqual(len(self.room['season']['standings']),4)
  self.assertTrue(all(self.service.profile(identity)['rooms']==1 for identity in self.identities))
 def test_lineup_rejects_duplicate_team_name_and_locked_changes(self):
  self.create();self.draft()
  with self.assertRaises(OnlineError):self.act(self.identities[0],'team',name=self.room['players'][1]['team'])
  with self.assertRaises(OnlineError):self.act(self.identities[0],'venue',name=self.room['players'][1]['venue'])
  self.act(self.identities[0],'ready')
  with self.assertRaises(OnlineError):self.act(self.identities[0],'toss',where='home',call='bat')
 def test_host_can_opt_in_to_ai_for_away_drafter_and_manager_can_reclaim(self):
  self.create();self.act(self.identities[0],'start')
  host,target=self.room['players'];target['lastSeen']=0
  draft=self.room['draft'];draft.update(round=1,rounds=1,order=[target['id'],host['id']],queue=[target['id'],host['id']],turn=target['id'])
  self.act(self.identities[0],'takeover',id=target['id'])
  self.assertTrue(target['aiControl']);self.assertEqual(len(target['picks']),1);self.assertTrue(draft['taken'][0]['auto']);self.assertEqual(draft['turn'],host['id'])
  with self.assertRaises(OnlineError):self.act(self.identities[0],'reclaim',id=target['id'])
  self.act(self.identities[1],'reclaim',id=target['id']);self.assertFalse(next(p for p in self.room['players'] if p['id']==target['id'])['aiControl'])
 def test_connected_manager_recovers_host_after_forty_second_timeout(self):
  self.create();old,new=self.room['players'];old['lastSeen']=0;new['lastSeen']=__import__('time').time()
  self.assertTrue(self.service.recover_host(self.room,new['id']));self.assertEqual(self.room['host'],new['id'])
  self.assertFalse(self.service.recover_host(self.room,old['id']))

 def test_ai_finishes_draft_and_readies_lineup_without_blocking_human(self):
  self.create();self.act(self.identities[0],'start');host,target=self.room['players']
  with self.assertRaises(OnlineError):self.act(self.identities[0],'takeover',id=target['id'])
  target=next(p for p in self.room['players'] if p['id']!=self.room['host']);target['lastSeen']=0
  self.act(self.identities[0],'takeover',id=target['id'])
  before=list(target['picks']);self.act(self.identities[0],'takeover',id=target['id']);self.assertEqual(target['picks'],before)
  while self.room['phase']=='draft':
   player=next(p for p in self.room['players'] if p['id']==self.room['draft']['turn'])
   self.assertFalse(player.get('aiControl'))
   pick=next((key,slots[0]) for key in self.room['draft']['avail'] if (slots:=open_slots(self.service.cards[key],player['slots'],self.service.cards)))
   self.act(self.identities[0],'pick',key=pick[0],slot=pick[1])
  self.assertTrue(all(legal_lineup(p['slots'],self.service.cards) for p in self.room['players']))
  self.assertTrue(target['ready']);self.assertEqual(len(target['picks']),12)
  self.act(self.identities[0],'ready');self.assertEqual(self.room['phase'],'season')
 def test_reclaim_lineup_unlocks_manager_and_ai_cannot_change_it(self):
  self.create();self.draft();target=self.room['players'][1];target['lastSeen']=0
  self.act(self.identities[0],'takeover',id=target['id'])
  with self.assertRaises(OnlineError):self.act(self.identities[1],'unready')
  self.act(self.identities[1],'reclaim',id=target['id'])
  target=self.room['players'][1];self.assertFalse(target['ready']);self.assertFalse(target['aiControl'])
 def test_host_kicks_current_and_waiting_drafters_without_losing_room_progress(self):
  self.create('mini',3);self.act(self.identities[0],'start')
  host=self.room['players'][0];d=self.room['draft']
  current=next(p for p in self.room['players'] if p['id']==d['turn'])
  if current['id']==host['id']:
   key=next(k for k in d['avail'] if open_slots(self.service.cards[k],host['slots'],self.service.cards))
   self.act(self.identities[0],'pick',key=key,slot=open_slots(self.service.cards[key],host['slots'],self.service.cards)[0])
   current=next(p for p in self.room['players'] if p['id']==d['turn'])
  target_id=current['id'];target=next(i for i in self.identities if self.service.sessions[i['token']]['id']==target_id)
  with self.assertRaises(OnlineError):self.act(target,'kick',id=host['id'])
  d=self.room['draft'];host=next(p for p in self.room['players'] if p['id']==self.room['host'])
  self.act(self.identities[0],'kick',id=target_id)
  self.assertNotIn(target_id,[p['id'] for p in self.room['players']])
  self.assertNotIn(target_id,d['order']);self.assertNotIn(target_id,d['queue'])
  with self.assertRaises(OnlineError):self.act(target,'reroll')
  d=self.room['draft'];host=next(p for p in self.room['players'] if p['id']==self.room['host'])
  waiting=next(p for p in self.room['players'] if p['id']!=host['id'])
  self.act(self.identities[0],'kick',id=waiting['id'])
  self.assertEqual(d['order'],[host['id']]);self.assertEqual(d['queue'],[host['id']])
  while self.room['phase']=='draft':
   key=next(k for k in d['avail'] if open_slots(self.service.cards[k],host['slots'],self.service.cards))
   self.act(self.identities[0],'pick',key=key,slot=open_slots(self.service.cards[key],host['slots'],self.service.cards)[0])
  self.assertTrue(legal_lineup(host['slots'],self.service.cards))

if __name__=='__main__':unittest.main()
