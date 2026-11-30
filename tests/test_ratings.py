import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rating_model import rate,reference,auction_ability,ability_season,MODEL_VERSION
class Ratings(unittest.TestCase):
 baseline=dict(average=30,strikeRate=140,runs=400,economy=8,bowlingStrikeRate=22,wickets=16)
 def record(self,**values):return dict(dict(runs=0,balls=0,outs=0,bowl_balls=0,conceded=0,wkts=0),**values)
 def test_stronger_complete_batting_record(self):
  better=self.record(runs=600,balls=400,outs=12);worse=self.record(runs=400,balls=300,outs=10)
  self.assertGreaterEqual(rate(better,self.baseline,'batter')['bat'],rate(worse,self.baseline,'batter')['bat'])
 def test_more_wickets_better_economy_and_strike_rate(self):
  better=self.record(bowl_balls=300,conceded=300,wkts=25);worse=self.record(bowl_balls=300,conceded=400,wkts=15)
  self.assertGreater(rate(better,self.baseline,'bowler')['bowl'],rate(worse,self.baseline,'bowler')['bowl'])
 def test_tiny_samples_cannot_be_elite(self):
  r=rate(self.record(runs=18,balls=3,outs=0,bowl_balls=6,conceded=0,wkts=3),self.baseline,'all-rounder')
  self.assertLess(r['overall'],65);self.assertTrue(r['ratingProvisional'])
 def test_no_appearances_do_not_inherit_career_rating(self):
  self.assertIsNone(rate(self.record(),self.baseline,'batter')['overall'])
 def test_specialist_overall_uses_its_discipline(self):
  r=rate(self.record(runs=24,balls=12,outs=0,bowl_balls=300,conceded=500,wkts=2),self.baseline,'bowler')
  self.assertEqual(r['overall'],r['bowl'])
 def test_real_2026_rankings_and_dominance(self):
  data=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf-8').split('export const SEASON_2026 = ',1)[1].rstrip(';\n'))
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  evidence=json.loads(Path('tools/data/cricsheet-ratings.json').read_text(encoding='utf8'))
  named={c['full']:{**c,**rate(source['seasons'].get(f"{c['id']}:2026",self.record()),evidence['commonBenchmark'],c['role'])} for c in json.loads(Path('sim/data.json').read_text(encoding='utf8'))['cards'].values() if c['season']==2026}
  self.assertGreater(named['Virat Kohli']['bat'],named['Ramandeep Singh']['bat'])
  self.assertGreaterEqual(named['Shubman Gill']['bat'],named['Sai Sudharsan']['bat'])
  cards=[c for c in named.values() if c['role']=='batter' and c['balls']>=300 and c['outs']]
  for a in cards:
   for b in cards:
    if a['runs']>=b['runs'] and a['runs']/a['outs']>=b['runs']/b['outs'] and a['runs']/a['balls']>=b['runs']/b['balls']:
     self.assertGreaterEqual(a['bat'],b['bat'],(a['full'],b['full']))
 def test_all_auction_abilities_and_preserved_stats(self):
  modern=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  baseline=reference(list(source['seasons'].values()))
  for c in modern['cards'].values():
   expected=auction_ability(source['seasons'],c['id'],2026,baseline,c['role'])
   for field in ['bat','bowl','overall']:self.assertEqual(c[field],expected[field],(c['full'],field))
  bumrah=next(c for c in modern['cards'].values() if c['full']=='Jasprit Bumrah')
  self.assertGreaterEqual(bumrah['overall'],90)
  for squad in [modern['pool'],*modern['finalSquads'].values(),*[f[k] for f in modern['franchises'].values() for k in ['startingSquad','eligibleRoster']]]:
   for p in squad:self.assertEqual(p['overall'],modern['cards'][p['key']]['overall'])
 def test_ability_rewards_economy_without_extra_wickets(self):
  low=self.record(bowl_balls=300,conceded=300,wkts=5)
  high=self.record(bowl_balls=300,conceded=450,wkts=5)
  self.assertGreater(ability_season(low,self.baseline)['bowl'],ability_season(high,self.baseline)['bowl'])
 def test_ability_samples_and_future_evidence(self):
  cameo=self.record(bowl_balls=6,conceded=0,wkts=3,runs=30,balls=6)
  self.assertLess(auction_ability({'p:2026':cameo},'p',2026,self.baseline,'bowler')['overall'],65)
  self.assertIsNone(auction_ability({'p:2027':cameo},'p',2026,self.baseline,'bowler')['overall'])
 def test_ability_dominance_for_entire_archive(self):
  records=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))['seasons']
  bowling=[(r,ability_season(r,self.baseline)['bowl']) for r in records.values() if r['bowl_balls']>=180]
  for a,ar in bowling:
   for b,br in bowling:
    if a['bowl_balls']==b['bowl_balls'] and a['conceded']<=b['conceded'] and a['wkts']>=b['wkts']:self.assertGreaterEqual(ar,br)
 def test_every_base_card_matches_its_season_model(self):
  data=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
  evidence=json.loads(Path('tools/data/cricsheet-ratings.json').read_text(encoding='utf-8'))
  records=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf-8'))
  for c in data['cards'].values():
   record=records['seasons'].get(f"{c['id']}:{c['season']}",self.record())
   expected=auction_ability(records['seasons'],c['id'],c['season'],evidence['commonBenchmark'],c['role'])
   for field in ['bat','bowl','overall']:self.assertEqual(c[field],expected[field],(c['full'],c['season'],field))
 def test_identical_modern_and_historical_cards(self):
  sim=json.loads(Path('sim/data.json').read_text(encoding='utf8'))
  modern=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
  indexed={(c['id'],c['season']):c for c in sim['cards'].values()}
  for c in modern['cards'].values():
   base=indexed.get((c['id'],c['season']))
   if base:
    for field in ['role','bat','bowl','overall','ratingModel']:self.assertEqual(c[field],base[field],(c['full'],field))
 def test_identical_histories_identical_ratings(self):
  record=self.record(runs=500,balls=320,outs=12,bowl_balls=240,conceded=290,wkts=17)
  a=auction_ability({'p:2010':record,'p:2009':record},'p',2010,self.baseline,'all-rounder')
  b=auction_ability({'q:2026':record,'q:2025':record},'q',2026,self.baseline,'all-rounder')
  for field in ['bat','bowl','overall']:self.assertEqual(a[field],b[field])
 def test_one_benchmark_for_every_year(self):
  e=json.loads(Path('tools/data/cricsheet-ratings.json').read_text(encoding='utf-8'))
  self.assertEqual(e['modelVersion'],MODEL_VERSION)
  for value in e['baselines'].values():self.assertEqual(value,e['commonBenchmark'])
 def test_gill_cross_year_comparison(self):
  data=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
  gills={c['season']:c for c in data['cards'].values() if c['full']=='Shubman Gill'}
  self.assertEqual(gills[2025]['runs'],650);self.assertEqual(gills[2026]['runs'],732)
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  benchmark=reference(list(source['seasons'].values()))
  scores={year:ability_season(source['seasons'][f"{c['id']}:{year}"],benchmark)['bat'] for year,c in gills.items()}
  self.assertGreaterEqual(scores[2026],scores[2025])
  for year,c in gills.items():self.assertEqual(c['bat'],auction_ability(source['seasons'],c['id'],year,benchmark,c['role'])['bat'])
 def test_full_sample_dominance_across_all_seasons(self):
  data=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  baseline=reference(list(source['seasons'].values()))
  cards=[{**c,**ability_season(source['seasons'][f"{c['id']}:{c['season']}"],baseline)} for c in data['cards'].values() if c['balls']>=300 and c['outs'] and c['bat'] is not None]
  for a in cards:
   for b in cards:
    if a['runs']>=b['runs'] and a['runs']/a['outs']>=b['runs']/b['outs'] and a['runs']/a['balls']>=b['runs']/b['balls']:
     self.assertGreaterEqual(a['bat'],b['bat'],(a['season'],a['full'],b['season'],b['full']))
if __name__=='__main__':unittest.main()
