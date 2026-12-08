import copy,json,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from team_balance import apply_team_balance,clear_team_balance
from audit_team_seasons import audit
from build_team_membership import build
from online_service import OnlineService

class TeamBalance(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.sim=json.loads((ROOT/'sim/data.json').read_text(encoding='utf8'))
  cls.modern=json.loads((ROOT/'app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
 def test_every_pack_membership_and_order(self):
  report=audit();self.assertEqual(report['errors'],[]);self.assertEqual(report['packsAudited'],166)
 def test_browser_server_pack_membership_and_order_match(self):
  script="import fs from 'node:fs';import {packs} from './app/rules.mjs';console.log(JSON.stringify(Object.fromEntries(packs(JSON.parse(fs.readFileSync('sim/data.json','utf8')).cards).map(p=>[p.id,p.cards.map(c=>c.key)]))));"
  browser=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],cwd=ROOT,text=True))
  server=OnlineService._build_packs(type('Catalog',(),{'cards':self.sim['cards']})())
  self.assertEqual(browser,{p['id']:[c['key'] for c in p['cards']] for p in server})
 def test_alias_keys_remain_for_saved_games_but_not_duplicate_offers(self):
  alias=self.sim['cards']['varunchakara:2026'];key=f"{alias['id']}:2026"
  self.assertIn(key,self.sim['cards'])
  packs=OnlineService._build_packs(type('Catalog',(),{'cards':self.sim['cards']})())
  offered=[c['key'] for p in packs for c in p['cards']]
  self.assertIn(key,offered);self.assertNotIn('varunchakara:2026',offered)
 def test_kxip_2016_balanced_without_losing_performance(self):
  cards=[c for c in self.sim['cards'].values() if c['team']=='Punjab Kings' and c['season']==2016]
  good=[c for c in cards if c['overall']>=80]
  self.assertGreaterEqual(len(good),6)
  for role in ['batter','bowler']:self.assertGreaterEqual(sum(c['role']==role for c in good),3)
  vijay=next(c for c in cards if c['full']=='Murali Vijay')
  self.assertEqual(vijay['overall'],84);self.assertEqual(vijay['performanceRatings']['overall'],79)
 def test_rebuild_is_idempotent_and_preserves_keys_and_statistics(self):
  base=copy.deepcopy(self.sim['cards']);modern=copy.deepcopy(self.modern['cards'])
  apply_team_balance(base,modern,levels=self.sim['levels'])
  self.assertEqual(base,self.sim['cards']);self.assertEqual(modern,self.modern['cards'])
  apply_team_balance(base,modern,levels=self.sim['levels'])
  self.assertEqual(base,self.sim['cards']);self.assertEqual(modern,self.modern['cards'])
 def test_boosts_strengths_only_in_adjusted_discipline(self):
  for c in self.sim['cards'].values():
   if not c.get('teamBalance'):continue
   old=c['performanceStrengths'];floors=c['teamBalance']['floors']
   if 'bat' in floors:
    self.assertGreaterEqual(c['rm'],old['rm']);self.assertLessEqual(c['om'],old['om'])
    self.assertEqual((c['em'],c['wm']),(old['em'],old['wm']))
   if 'bowl' in floors:
    self.assertLessEqual(c['em'],old['em']);self.assertGreaterEqual(c['wm'],old['wm'])
    self.assertEqual((c['rm'],c['om']),(old['rm'],old['om']))
 def test_clear_restores_baseline_and_missing_evidence_stays_missing(self):
  cards=copy.deepcopy(self.sim['cards']);clear_team_balance(cards)
  for key,c in cards.items():
   original=self.sim['cards'][key]
   self.assertNotIn('teamBalance',c)
   for field,value in original.get('performanceRatings',{}).items():self.assertEqual(c[field],value)
   if original['overall'] is None:self.assertIsNone(c['overall'])
 def test_cached_membership_matches_raw_archive_when_available(self):
  archive=Path('D:/DOWNLOADS/ipl_json.zip')
  if not archive.exists():self.skipTest('Raw source archive not available; cached evidence checked by audit')
  self.assertEqual(build(archive),json.loads((ROOT/'tools/data/team-membership.json').read_text(encoding='utf8')))

if __name__=='__main__':unittest.main()
