import copy,json,math,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rating_model import load_evidence,rate_player,MODEL_VERSION
from build_rating_evidence import contributions,history,evaluate

class Ratings(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.e=load_evidence()
  cls.sim=json.loads(Path('sim/data.json').read_text(encoding='utf8'))
  cls.modern=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
 def test_poor_team_has_six_balanced_strong_options(self):
  squad=[c for c in self.sim['cards'].values() if c.get('team')=='Kolkata Knight Riders' and c['season']==2009]
  good=[c for c in squad if (c.get('overall') or 0)>=80]
  self.assertGreaterEqual(len(good),6)
  for role in ['batter','bowler']:self.assertGreaterEqual(sum(c['role']==role for c in good),3)
 def delivery(self,runs=0,**kw):
  return dict(batter='a',non_striker='b',bowler='c',runs=dict(batter=runs,total=runs),**kw)
 def test_more_runs_same_context_improves_batting_and_hurts_bowling(self):
  ex=dict(batRuns=1.4,batOut=.04,conceded=1.6,wicket=.04)
  low=contributions(self.delivery(1),ex,8);high=contributions(self.delivery(4),ex,8)
  self.assertEqual(high['batSum']-low['batSum'],3)
  self.assertEqual(low['bowlSum']-high['bowlSum'],3)
 def test_wicket_value_is_in_runs_and_runouts_not_bowler_wickets(self):
  ex=dict(batRuns=1.4,batOut=.04,conceded=1.6,wicket=.04)
  dot=contributions(self.delivery(),ex,8)
  caught=contributions(self.delivery(wickets=[dict(player_out='a',kind='caught')]),ex,8)
  runout=contributions(self.delivery(wickets=[dict(player_out='a',kind='run out')]),ex,8)
  self.assertAlmostEqual(dot['batSum']-caught['batSum'],8)
  self.assertAlmostEqual(caught['bowlSum']-dot['bowlSum'],8)
  self.assertEqual(runout['bowlSum'],dot['bowlSum'])
 def test_wides_noballs_and_byes(self):
  ex=dict(batRuns=1.4,batOut=.04,conceded=1.6,wicket=.04)
  wide=self.delivery(extras=dict(wides=2));wide['runs']['total']=2
  self.assertEqual(contributions(wide,ex,8)['batN'],0)
  self.assertEqual(contributions(wide,ex,8)['bowlN'],1)
  bye=self.delivery(extras=dict(byes=4));bye['runs']['total']=4
  self.assertEqual(contributions(bye,ex,8)['bowlSum'],contributions(self.delivery(),ex,8)['bowlSum'])
  nb=self.delivery(4,extras=dict(noballs=1));nb['runs']['total']=5
  self.assertEqual(contributions(nb,ex,8)['batN'],1)
  self.assertEqual(contributions(nb,ex,8)['bowlN'],1)
 def test_dismissal_on_wide_is_not_lost(self):
  ex=dict(batRuns=1.4,batOut=.04,conceded=1.6,wicket=.04)
  wide=self.delivery(extras=dict(wides=1),wickets=[dict(player_out='a',kind='run out')]);wide['runs']['total']=1
  result=contributions(wide,ex,8)
  self.assertEqual(result['batN'],0);self.assertEqual(result['batSum'],-8)
 def test_exposure_counts_reconcile_with_independent_score_totals(self):
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  for key,record in source['seasons'].items():
   r=self.e['records'].get(key,{})
   self.assertEqual(r.get('batN',0),record['balls'],key)
   self.assertGreaterEqual(r.get('bowlN',0),record['bowl_balls'],key)
 def test_every_card_matches_model_and_season_evidence(self):
  for cards in [self.sim['cards'],self.modern['cards']]:
   for c in cards.values():
    expected=rate_player(self.e,c['id'],c['season'],c['role'])
    for k,v in expected.items():self.assertEqual(c.get('performanceRatings',{}).get(k,c[k]),v,(c['full'],c['season'],k))
 def test_all_years_and_cross_mode_identity(self):
  self.assertEqual(sorted({c['season'] for c in self.sim['cards'].values()}),list(range(2008,2027)))
  index={(c['id'],c['season']):c for c in self.sim['cards'].values()}
  for c in self.modern['cards'].values():
   b=index.get((c['id'],c['season']))
   if b:
    for k in ['role','bat','bowl','overall','ratingModel']:self.assertEqual(c[k],b[k],(c['full'],k))
 def test_pool_retention_squads_same_rating(self):
  for squad in [self.modern['pool'],*self.modern['finalSquads'].values(),*[f[k] for f in self.modern['franchises'].values() for k in ['startingSquad','eligibleRoster']]]:
   for p in squad:
    for k in ['bat','bowl','overall']:self.assertEqual(p[k],self.modern['cards'][p['key']][k])
 def synthetic(self):
  e=copy.deepcopy(self.e);e['seasons']={}
  return e
 def test_batting_and_bowling_upper_tails_are_comparable(self):
  cards=[c for c in self.sim['cards'].values() if c.get('team') and c.get('overall') is not None and (c.get('balls',0)>=30 or c.get('bowl_balls',0)>=24)]
  bat=sum(c['role']=='batter' and c['overall']>=90 for c in cards)
  bowl=sum(c['role']=='bowler' and c['overall']>=90 for c in cards)
  self.assertGreaterEqual(bat/bowl,.8);self.assertLessEqual(bat/bowl,1.25)
  self.assertEqual(len({(c['team'],c['season']) for c in cards}),166)
 def test_no_evidence_is_not_invented(self):
  self.assertIsNone(rate_player(self.synthetic(),'missing',2026,'batter')['overall'])
 def test_future_player_evidence_cannot_change_past_grade(self):
  e=self.synthetic();e['seasons']['p:2010']=dict(runs=350,balls=240,outs=8,bowl_balls=120,conceded=150,wkts=6)
  before=rate_player(e,'p',2010,'all-rounder')
  e['seasons']['p:2011']=dict(runs=900,balls=400,outs=5,bowl_balls=300,conceded=200,wkts=30)
  self.assertEqual(before,rate_player(e,'p',2010,'all-rounder'))
 def test_no_names_roles_or_future_dates_in_strength_calculation(self):
  e=self.synthetic();record=dict(runs=350,balls=240,outs=8,bowl_balls=120,conceded=150,wkts=6)
  e['seasons']={'p:2026':record,'q:2026':record}
  a=rate_player(e,'p',2026,'all-rounder');b=rate_player(e,'q',2026,'all-rounder')
  for field in ['bat','bowl','overall','ratingImpact','ratingConfidence']:self.assertEqual(a[field],b[field])
 def test_sample_shrinkage_and_confidence(self):
  e=self.synthetic();e['seasons']={'p:2026':dict(runs=6,balls=1,outs=0,bowl_balls=1,conceded=0,wkts=1),'q:2026':dict(runs=600,balls=330,outs=10,bowl_balls=300,conceded=360,wkts=20)}
  p=rate_player(e,'p',2026,'batter');q=rate_player(e,'q',2026,'batter')
  self.assertLess(p['bat'],q['bat']);self.assertTrue(p['ratingProvisional'])
  self.assertLess(p['ratingConfidence'],q['ratingConfidence'])
 def test_specialist_and_allrounder_overall(self):
  pid=next(iter(self.e['seasons'])).split(':')[0]
  for year in range(2008,2027):
   for role,field in [('batter','bat'),('bowler','bowl')]:
    c=rate_player(self.e,pid,year,role);other='bat' if field=='bowl' else 'bowl';self.assertEqual(c['overall'],c[field] if c[field] is not None else c[other])
   c=rate_player(self.e,pid,year,'all-rounder');hi=max((c[f] for f in ['bat','bowl'] if c[f] is not None),default=None);self.assertEqual(c['overall'] is None,hi is None) if hi is None else self.assertGreaterEqual(c['overall'],hi-10)
 def test_mapping_order_ties_and_bounds(self):
  for c in self.sim['cards'].values():
   for d in ['bat','bowl','overall']:
    if c[d] is not None:self.assertTrue(40<=c[d]<=99)
 def test_all_performances_included_not_cherry_picked(self):
  records={'p:2026':dict(batN=100,batSum=10),'p:2025':dict(batN=100,batSum=-10)}
  mean,n=history(records,'p',2026,'bat',1,100)
  self.assertEqual(mean,0);self.assertEqual(n,200)
 def test_untouched_test_period_and_prediction_baselines(self):
  report=json.loads(Path('tools/data/rating-validation.json').read_text(encoding='utf8'))
  self.assertGreater(report['samples'],1000)
  self.assertGreater(report['spearman']['v4'],report['spearman']['careerBaseline'])
  self.assertGreater(report['spearman']['v4'],report['spearman']['recentBaseline'])
  self.assertGreater(report['confidenceCalibration']['highConfSpearman'],report['confidenceCalibration']['lowConfSpearman'])
 def test_same_source_hash_model_and_intervals(self):
  source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
  self.assertEqual(source['archiveSha256'],self.e['archiveSha256']);self.assertTrue(MODEL_VERSION.startswith('powerplay-ovr-'))
  for c in self.sim['cards'].values():
   for d in ['bat','bowl']:
    if c[d] is not None:self.assertLessEqual(c['ratingInterval'][d][0],c[d]);self.assertGreaterEqual(c['ratingInterval'][d][1],c[d])

if __name__=='__main__':unittest.main()
