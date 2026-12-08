"""Audit all generated ratings, provenance, shared identities and seasonal statistics."""
import json,math,copy
from collections import Counter
from pathlib import Path
from rating_model import load_evidence,rate_player,MODEL_VERSION
from build_card_stats import empty
from team_balance import apply_team_balance,clear_team_balance

sim=json.loads(Path('sim/data.json').read_text(encoding='utf8'))
modern=json.loads(Path('app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
source=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
evidence=load_evidence();errors=[];rows=[];identities={}
if source['archiveSha256']!=evidence['archiveSha256']:errors.append(dict(type='archive_mismatch'))
expected_catalogs=[copy.deepcopy(sim['cards']),copy.deepcopy(modern['cards'])]
for catalog in expected_catalogs:
 clear_team_balance(catalog)
 for c in catalog.values():c.update(rate_player(evidence,c['id'],c['season'],c['role']))
apply_team_balance(*expected_catalogs,levels=sim['levels'])
for index,(group,cards) in enumerate([('base',sim['cards']),('modern',modern['cards'])]):
 for key,c in cards.items():
  fields=list(rate_player(evidence,c['id'],c['season'],c['role']))+['performanceRatings','performanceStrengths','teamBalance','balanceVersion','rm','om','em','wm']
  expected={field:expected_catalogs[index][key].get(field) for field in fields}
  for field,value in expected.items():
   if c.get(field)!=value:errors.append(dict(group=group,key=key,field=field,expected=value,actual=c.get(field)))
  record=source['seasons'].get(f"{c['id']}:{c['season']}",empty())
  for field in record:
   if c.get(field)!=record[field]:errors.append(dict(group=group,key=key,field=field,type='season_statistic'))
  ident=(c['id'],c['season']);signature=(c['role'],c['bat'],c['bowl'],c['overall'])
  if ident in identities and identities[ident]!=signature:errors.append(dict(group=group,key=key,type='cross_mode_mismatch'))
  identities[ident]=signature
  if any(y>c['season'] or y<c['season']-5 for y in c['ratingYears']):errors.append(dict(key=key,type='future_or_stale_evidence'))
  for field in ['bat','bowl','overall']:
   if c[field] is not None and (not isinstance(c[field],int) or not 35<=c[field]<=99):errors.append(dict(key=key,field=field,type='invalid_grade'))
  rows.append(dict(group=group,key=key,name=c['full'],season=c['season'],role=c['role'],bat=c['bat'],bowl=c['bowl'],overall=c['overall'],impact=c['ratingImpact'],confidence=c['ratingConfidence'],interval=c['ratingInterval']))
report=dict(model=MODEL_VERSION,sourceArchiveSha256=source['archiveSha256'],cardsAudited=len(rows),uniquePlayerSeasons=len(identities),cardsByYear=dict(sorted(Counter(r['season'] for r in rows).items())),errors=errors,cards=rows)
Path('tools/data/rating-audit.json').write_text(json.dumps(report,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print(json.dumps({k:v for k,v in report.items() if k!='cards'}))
if errors:raise SystemExit(1)
