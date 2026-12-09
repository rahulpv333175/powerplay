"""Large drafts improve the existing single offer without adding controls."""
import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from online_service import OnlineService
from online_rules import legal_lineup
class DraftOffers(unittest.TestCase):
 def setUp(self):
  os.environ['DATABASE_URL']='';self.temp=tempfile.TemporaryDirectory();self.service=OnlineService(Path(self.temp.name)/'offers.db')
 def tearDown(self):self.service.close();self.temp.cleanup()
 def room(self,count=6):
  ids=[self.service.create_session({'name':f'Manager {i}'}) for i in range(count)]
  code=self.service.create_room(dict(token=ids[0]['token'],mode='league'))['code']
  for i in ids[1:]:self.service.join_room(code,dict(token=i['token']))
  self.service.act(code,dict(token=ids[0]['token'],action={'type':'start'}))
  return self.service.rooms[code]
 def pack(self,name,ratings,**extra):
  cards=[]
  for n,rating in enumerate(ratings):
   key=f'{name}-{n}';c=dict(key=key,id=key,role='batter',overall=rating,bat=rating,bowl=None,spots=[3],nat=[3],wk=True,overseas=False,**extra)
   self.service.cards[key]=c;cards.append(c)
  return dict(id=name,cards=cards)
 def test_prefers_several_good_legal_choices_to_one_star_and_weak_choices(self):
  r=self.room();good=self.pack('balanced',[82,81,80]);weak=self.pack('thin',[99,50,40]);self.service.packs=[good,weak]
  for _ in range(8):self.assertEqual(self.service._deal_pack(r)[0]['id'],'balanced')
 def test_late_offer_covers_keeper_and_bowling_needs(self):
  r=self.room();player=next(p for p in r['players'] if p['id']==r['draft']['turn'])
  for n in range(8):
   key=f'filled-{n}';role='batter' if n<4 else 'all-rounder' if n<7 else 'bowler'
   self.service.cards[key]=dict(id=key,role=role,bat=75,bowl=None if n<4 else 75,bowl_balls=0 if n<4 else 120,wk=False,overseas=False,spots=[min(n+1,7)],nat=[min(n+1,7)])
   player['slots'][n]=key;player['picks'].append(key)
  keeper=self.pack('keeper',[80]);bowler=self.pack('bowler',[82]);bowler['cards'][0].update(role='bowler',bowl=82,wk=False)
  complete=dict(id='needs',cards=keeper['cards']+bowler['cards'])
  star=self.pack('star',[99]);star['cards'][0].update(role='bowler',bowl=99,wk=False)
  self.service.packs=[complete,star]
  self.assertEqual(self.service._deal_pack(r)[0]['id'],'needs')
 def test_dead_offer_is_replaced_without_spending_reroll_or_clock(self):
  r=self.room();deadline=r['draft']['deadline'];before=[p['rerolls'] for p in r['players']]
  r['draft']['avail']=[]
  self.assertTrue(self.service.refresh_draft_offer(r))
  self.assertTrue(r['draft']['avail']);self.assertEqual([p['rerolls'] for p in r['players']],before);self.assertEqual(r['draft']['deadline'],deadline)
 def test_ten_managers_finish_legal_unique_squads_with_one_offer(self):
  r=self.room(10)
  while r['phase']=='draft':
   with patch('online_service.time.time',return_value=r['draft']['deadline']):self.service.tick(r)
  picks=[k for p in r['players'] for k in p['picks']]
  self.assertEqual(len(picks),120);self.assertEqual(len({self.service.cards[k]['id'] for k in picks}),120)
  for p in r['players']:self.assertTrue(legal_lineup(p['slots'],self.service.cards))
 def test_exhausted_pool_stops_timeout_loop_and_host_can_close(self):
  r=self.room();r['draft']['avail']=[];self.service.packs=[]
  picks=[p['picks'][:] for p in r['players']]
  self.service.tick(r,now=r['draft']['deadline'])
  self.assertIn('host can close',r['draft']['error'])
  version=r['version'];self.service.tick(r,now=r['draft']['deadline']+1000)
  self.assertEqual(r['version'],version);self.assertEqual([p['picks'] for p in r['players']],picks)
  token=next(t for t,s in self.service.sessions.items() if s['id']==r['host'])
  self.service.act(r['code'],dict(token=token,action={'type':'close'}))
  self.assertTrue(r['closed']);self.assertEqual([p['picks'] for p in r['players']],picks)
if __name__=='__main__':unittest.main()
