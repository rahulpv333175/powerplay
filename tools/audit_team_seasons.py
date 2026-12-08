"""Check every playable pack against source membership and the six-player policy."""
import csv,json,sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tools'))
from online_service import OnlineService
from team_rosters import official_owners
from team_balance import BALANCE_VERSION

def audit():
 sim=json.loads((ROOT/'sim/data.json').read_text(encoding='utf8'))
 modern=json.loads((ROOT/'app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ')[1].rstrip(';\n'))
 source=json.loads((ROOT/'tools/data/team-membership.json').read_text(encoding='utf8'))
 owners=official_owners(modern);errors=[];rows=[]
 def check(ok,kind,**details):
  if not ok:errors.append(dict(type=kind,**details))
 identities={(c['id'],c['season']) for c in sim['cards'].values()}
 for group,players in source['teams'].items():
  team,year=group.rsplit('|',1)
  for pid in players:check((pid,int(year)) in identities,'missing_archive_player',team=team,season=year,id=pid)
 for label,cards in [('base',sim['cards']),('modern',modern['cards'])]:
  for key,c in cards.items():
   if c['season']==2026 and c['id'] in owners:
    check(c['team']==owners[c['id']],'current_contract',catalog=label,key=key)
   elif c.get('team'):
    check(c['id'] in source['teams'].get(f"{c['team']}|{c['season']}",{}),'archive_membership',catalog=label,key=key)
   check(c.get('balanceVersion')==BALANCE_VERSION,'policy_version',key=key)
   if c.get('teamBalance'):
    check(bool(c.get('performanceRatings')),'missing_performance_baseline',key=key)
    check(c['overall']>=c['performanceRatings']['overall'],'rating_reduced',key=key)
 packs=OnlineService._build_packs(type('Catalog',(),{'cards':sim['cards']})())
 check(len(packs)==len(source['teams'])==166,'pack_coverage',packs=len(packs))
 for pack in sorted(packs,key=lambda p:(p['season'],p['team'])):
  cards=pack['cards'];good=[c for c in cards if c['overall']>=80]
  counts=Counter(c['role'] for c in good)
  check(len({c['id'] for c in cards})==len(cards),'duplicate_pack_player',pack=pack['id'])
  check(len(good)>=6 and counts['batter']>=3 and counts['bowler']>=3,'insufficient_balance',pack=pack['id'])
  check([c['overall'] for c in cards]==sorted((c['overall'] for c in cards),reverse=True),'draft_order',pack=pack['id'])
  rows.append(dict(team=pack['team'],season=pack['season'],players=len(cards),performance80=sum(c.get('performanceRatings',c)['overall']>=80 for c in cards),gameplay80=len(good),batters80=counts['batter'],bowlers80=counts['bowler'],allRounders80=counts['all-rounder']))
 for team,keys in sim['teams'].items():
  cards=[sim['cards'][k] for k in keys]
  check(len(cards)==len({c['id'] for c in cards})==12,'alltime_size',team=team)
  check(sum(bool(c.get('overseas')) for c in cards)<=4 and any(c.get('wk') for c in cards),'alltime_rules',team=team)
  check([c['role'] for c in cards]==['batter']*6+['all-rounder']+['bowler']*5,'alltime_roles',team=team)
  positions=[(c.get('spots') or [7])[0] for c in cards[:6]]
  check(positions==sorted(positions),'alltime_batting_order',team=team)
 return dict(policy=BALANCE_VERSION,goodRating=80,sourceArchiveSha256=source['archiveSha256'],packsAudited=len(packs),cardsAudited=len(sim['cards'])+len(modern['cards']),alltimeTeamsAudited=len(sim['teams']),errors=errors,teams=rows)

if __name__=='__main__':
 report=audit()
 (ROOT/'docs/TEAM_SEASON_AUDIT.json').write_text(json.dumps(report,indent=2),encoding='utf8')
 with (ROOT/'docs/TEAM_SEASON_RATING_BALANCE.csv').open('w',newline='',encoding='utf8') as out:
  writer=csv.DictWriter(out,fieldnames=list(report['teams'][0]));writer.writeheader();writer.writerows(report['teams'])
 print(json.dumps({k:v for k,v in report.items() if k!='teams'}))
 sys.exit(bool(report['errors']))
