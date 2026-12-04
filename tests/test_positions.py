"""Browser/server parity and regression checks for draft position rules."""
import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from online_rules import positions, open_slots, is_bowler

class Positions(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.cards=json.loads(Path('sim/data.json').read_text(encoding='utf8'))['cards']
 def test_browser_server_positions_match_for_every_card(self):
  script="import fs from 'node:fs';import {slotsFor} from './app/rules.mjs';const cards=JSON.parse(fs.readFileSync('sim/data.json','utf8')).cards;console.log(JSON.stringify(Object.fromEntries(Object.entries(cards).map(([key,c])=>[key,slotsFor(c)]))));"
  browser=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],text=True))
  for key,c in self.cards.items():self.assertEqual(positions(c),browser[key],key)
 def test_screenshot_bowlers_are_legal_first_picks(self):
  for name in ('Matt Henry','Swapnil Singh'):
   c=next(c for c in self.cards.values() if c['full']==name and c['season']==2017)
   self.assertTrue(is_bowler(c));self.assertEqual(open_slots(c,[None]*12,self.cards),[7,8,9,10,11])
 def test_two_position_moves_and_limits(self):
  c=dict(id='batter',role='batter',spots=[4],nat=[4])
  self.assertEqual(positions(c),[0,1,2,3,4,5,11])
  self.assertNotIn(6,positions(c))
 def test_all_draft_packs_have_a_good_card(self):
  packs={}
  for c in self.cards.values():
   if c.get('team') and c.get('overall') is not None and (c.get('balls',0)>=30 or c.get('bowl_balls',0)>=24):packs.setdefault((c['team'],c['season']),[]).append(c)
  self.assertEqual(len(packs),166)
  for pack,cards in packs.items():self.assertGreaterEqual(max(c['overall'] for c in cards),80,str(pack))
 def test_all_time_xiis_have_a_cricket_batting_order(self):
  teams=json.loads(Path('sim/data.json').read_text(encoding='utf8'))['teams']
  self.assertEqual(len(teams),10)
  for name,keys in teams.items():
   cards=[self.cards[k] for k in keys]
   self.assertEqual(len(cards),12,name)
   self.assertEqual(len({c['id'] for c in cards}),12,name)
   self.assertEqual([c['role'] for c in cards],['batter']*6+['all-rounder']+['bowler']*5,name)
   self.assertTrue(all(2 in c.get('spots',[]) for c in cards[:2]),name)
   self.assertTrue(any(c.get('wk') for c in cards),name)
   self.assertLessEqual(sum(bool(c.get('overseas')) for c in cards),4,name)

if __name__=='__main__':unittest.main()
