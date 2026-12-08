"""Authoritative two-minute draft deadlines and safe automatic selection."""
import os,sys,tempfile,unittest,sqlite3
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from online_service import OnlineService,OnlineError,DRAFT_SECONDS
from online_rules import open_slots,preferred_slot,legal_lineup
class DraftTimeout(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'draft.db'
  self.service=OnlineService(self.path)
  self.ids=[self.service.create_session({'name':name}) for name in ['Host','Guest']]
  code=self.service.create_room(dict(token=self.ids[0]['token'],mode='h2h'))['code']
  self.service.join_room(code,dict(token=self.ids[1]['token']))
  self.service.act(code,dict(token=self.ids[0]['token'],action={'type':'start'}))
  self.room=self.service.rooms[code]
 def tearDown(self):self.service.close();self.temp.cleanup()
 def expire(self):
  with patch('online_service.time.time',return_value=self.room['draft']['deadline']):self.service.tick(self.room)
 def test_full_two_minutes_and_highest_legal_preferred_pick(self):
  r=self.room;d=r['draft'];p=next(p for p in r['players'] if p['id']==d['turn'])
  choices=[(k,open_slots(self.service.cards[k],p['slots'],self.service.cards)) for k in d['avail']]
  k,slots=max((x for x in choices if x[1]),key=lambda x:self.service.cards[x[0]]['overall'])
  expected=preferred_slot(self.service.cards[k],slots)
  self.service.tick(r,now=d['deadline']-.01);self.assertFalse(p['picks'])
  self.expire();self.assertEqual(p['picks'],[k]);self.assertEqual(p['slots'][expected],k)
  self.assertTrue(d['taken'][-1]['auto']);self.assertEqual(DRAFT_SECONDS,120)
  self.service.tick(r);self.assertEqual(sum(len(p['picks']) for p in r['players']),1)
 def test_reroll_does_not_restart_deadline(self):
  deadline=self.room['draft']['deadline'];pid=self.room['draft']['turn']
  identity=next(i for i in self.ids if self.service.sessions[i['token']]['id']==pid)
  self.service.act(self.room['code'],dict(token=identity['token'],action={'type':'reroll'}))
  self.assertEqual(self.room['draft']['deadline'],deadline)
 def test_late_manual_pick_cannot_double_pick(self):
  r=self.room;pid=r['draft']['turn'];identity=next(i for i in self.ids if self.service.sessions[i['token']]['id']==pid)
  key=r['draft']['avail'][0]
  with patch('online_service.time.time',return_value=r['draft']['deadline']):
   with self.assertRaisesRegex(OnlineError,'Time expired'):
    self.service.act(r['code'],dict(token=identity['token'],action={'type':'pick','key':key,'slot':0}))
  self.assertEqual(sum(len(p['picks']) for p in r['players']),1)
 def test_restart_keeps_deadline_and_legacy_rooms_get_one(self):
  code=self.room['code'];deadline=self.room['draft']['deadline']
  self.service.close();self.service=OnlineService(self.path);self.room=self.service.rooms[code]
  self.assertEqual(self.room['draft']['deadline'],deadline);self.expire()
  self.assertEqual(sum(len(p['picks']) for p in self.room['players']),1)
  self.room['draft'].pop('deadline');self.service.tick(self.room,now=1000)
  self.assertEqual(self.room['draft']['deadline'],1120)
 def test_entire_inactive_room_finishes_with_legal_unique_squads(self):
  while self.room['phase']=='draft':self.expire()
  self.assertEqual(self.room['phase'],'lineup')
  for p in self.room['players']:self.assertTrue(legal_lineup(p['slots'],self.service.cards))
  keys=[k for p in self.room['players'] for k in p['picks']]
  self.assertEqual(len(keys),24);self.assertEqual(len({self.service.cards[k]['id'] for k in keys}),24)
 def test_storage_failure_rolls_back_the_automatic_pick(self):
  before=sum(len(p['picks']) for p in self.room['players'])
  with patch.object(self.service.store,'save_batch',side_effect=sqlite3.OperationalError('test')):
   with self.assertRaises(sqlite3.Error):self.expire()
  self.assertEqual(sum(len(p['picks']) for p in self.room['players']),before)
  self.expire();self.assertEqual(sum(len(p['picks']) for p in self.room['players']),before+1)
 def test_worker_advances_without_any_connected_browser(self):
  self.room['draft']['deadline']=0.001
  self.service.start()
  with self.service.conds[self.room['code']]:
   self.assertTrue(self.service.conds[self.room['code']].wait_for(lambda:sum(len(p['picks']) for p in self.room['players'])==1,timeout=4))
 def test_preferred_position_before_impact_and_fallback(self):
  c={'role':'batter','spots':[3],'nat':[3]}
  self.assertEqual(preferred_slot(c,[0,2,3,11]),2)
  self.assertEqual(preferred_slot(c,[0,3,11]),3)
  self.assertEqual(preferred_slot(c,[11]),11)
if __name__=='__main__':
 os.environ['DATABASE_URL']='';unittest.main()
