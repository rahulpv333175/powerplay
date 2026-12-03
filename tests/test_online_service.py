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

if __name__=='__main__':unittest.main()
