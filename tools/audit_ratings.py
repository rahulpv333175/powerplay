"""Exhaustive audit: displayed records, formula outputs and cross-year ordering."""
import json
from collections import Counter
from pathlib import Path
from rating_model import rate,auction_ability,ability_season
from build_card_stats import empty
sim=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
modern=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf-8').split('export const SEASON_2026 = ',1)[1].rstrip(';\n'))
evidence=json.loads(Path('tools/data/cricsheet-ratings.json').read_text(encoding='utf-8'))
source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf-8'))
benchmark=evidence['commonBenchmark']; errors=[];rows=[]
for group,cards in [('base',sim['cards']),('modern',modern['cards'])]:
 for key,c in cards.items():
  record=source['seasons'].get(f"{c['id']}:{c['season']}",empty());expected=auction_ability(source['seasons'],c['id'],c['season'],benchmark,c['role'])
  for field in ['bat','bowl','overall']:
   if c[field]!=expected[field]:errors.append(dict(card=key,group=group,field=field,actual=c[field],expected=expected[field]))
  for field in ['runs','balls','outs','wkts','bowl_balls','conceded']:
   if c[field]!=record[field]:errors.append(dict(card=key,group=group,field=field))
  rows.append(dict(group=group,key=key,recordKey=f"{c['id']}:{c['season']}",name=c['full'],season=c['season'],role=c['role'],runs=c['runs'],average=c['runs']/c['outs'] if c['outs'] else None,strikeRate=100*c['runs']/c['balls'] if c['balls'] else None,wickets=c['wkts'],economy=6*c['conceded']/c['bowl_balls'] if c['bowl_balls'] else None,bowlingStrikeRate=c['bowl_balls']/c['wkts'] if c['wkts'] else None,bat=c['bat'],bowl=c['bowl'],overall=c['overall'],provisional=c['ratingProvisional'],battingFullSample=c['balls']>=300,bowlingFullSample=c['bowl_balls']>=180))
# Compare all fully supported records across years, independent of player identity.
bats=[r for r in rows if r['group']=='base' and r['battingFullSample'] and r['average'] is not None and r['bat'] is not None]
bowls=[r for r in rows if r['group']=='base' and r['bowlingFullSample'] and r['bowlingStrikeRate'] is not None and r['bowl'] is not None]
# Dominance applies to identical-season evidence, not different three-year histories.
for r in bats + bowls:
 record=source['seasons'][r['recordKey']]
 scores=ability_season(record,benchmark)
 r['seasonBat']=scores['bat'];r['seasonBowl']=scores['bowl']
for a in bats:
 for b in bats:
  if a['runs']>=b['runs'] and a['average']>=b['average'] and a['strikeRate']>=b['strikeRate'] and a['seasonBat']<b['seasonBat']:errors.append(dict(type='batting_dominance',better=a['key'],worse=b['key']))
for a in bowls:
 for b in bowls:
  if a['wickets']>=b['wickets'] and a['economy']<=b['economy'] and a['bowlingStrikeRate']<=b['bowlingStrikeRate'] and a['seasonBowl']<b['seasonBowl']:errors.append(dict(type='bowling_dominance',better=a['key'],worse=b['key']))
report=dict(model=evidence['modelVersion'],sourceArchiveSha256=source['archiveSha256'],cardsAudited=len(rows),cardsByYear=dict(sorted(Counter(r['season'] for r in rows).items())),battingComparisons=len(bats)**2,bowlingComparisons=len(bowls)**2,errors=errors,commonBenchmark=benchmark,cards=rows)
Path('tools/data/rating-audit.json').write_text(json.dumps(report,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('cards','commonBenchmark')},ensure_ascii=False))
if errors:raise SystemExit(1)
