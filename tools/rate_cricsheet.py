"""Rebuild every season's ratings; never compare career ratings to season stats."""
import json,sys,re
from pathlib import Path
from rating_model import rate_player,load_evidence,MODEL_VERSION,RATING_METHOD
from build_card_stats import aggregate,empty
from team_balance import apply_team_balance,clear_team_balance
from team_rosters import align_teams
path=Path('tools/data/cricsheet-card-stats.json')
source=aggregate(sys.argv[1]) if len(sys.argv)>1 else json.loads(path.read_text(encoding='utf-8'))
sim=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
modern_path=Path('app/auction-2026.mjs')
prefix,body=modern_path.read_text(encoding='utf8').split('export const SEASON_2026 = ',1)
modern=json.loads(body.rstrip(';\n'))
clear_team_balance(sim['cards']);clear_team_balance(modern['cards'])
membership=json.loads(Path('tools/data/team-membership.json').read_text(encoding='utf8'))
assert membership['archiveSha256']==source['archiveSha256'],'Membership evidence must match the statistics archive'
fixes=align_teams([sim['cards'],modern['cards']],membership,modern)
print('Corrected',len(fixes),'card team labels from archive/contract evidence')

# Supplied 2026 roster roles take precedence for that year in every mode.
roster=json.loads(Path('tools/data/ipl_2026_auction_squads.json').read_text(encoding='utf8'))
norm=lambda n:re.sub('[^a-z0-9]','',n.lower())
roles={norm(p['name']):{'Batter':'batter','Wicket-Keeper':'batter','All-Rounder':'all-rounder','Bowler':'bowler'}[p['role']] for p in roster['squads'] if p.get('role')}
for c in sim['cards'].values():
    if c['season']==2026 and norm(c['full']) in roles:c['role']=roles[norm(c['full'])]
# Aliases of the same Cricsheet identity must not have different specialist roles.
canonical={}
for c in sim['cards'].values():
    identity=(c['id'],c['season'])
    official=roles.get(norm(c['full'])) if c['season']==2026 else None
    if identity not in canonical or official:canonical[identity]=official or c['role']
for c in sim['cards'].values():c['role']=canonical[(c['id'],c['season'])]
rating_evidence=load_evidence()
assert rating_evidence['archiveSha256']==source['archiveSha256'],'Rebuild tools/build_rating_evidence.py for this archive'
seasons={};players={}
for key,c in sim['cards'].items():
    pid=c.get('id') if c.get('id') in source['careers'] else source['aliases'].get(c['name'])
    year=str(c['season']);r=source['seasons'].get(f'{pid}:{year}',empty())
    result=rate_player(rating_evidence,pid,int(year),c['role'])
    c.update(result,ratingSeason=c['season'],ratingModel=MODEL_VERSION)
    if pid:seasons[f'{pid}:{year}']={**r,**result,'ratingSeason':c['season']}
# Include archive participants who do not yet have a card in the original database.
for key,r in source['seasons'].items():
    if key not in seasons:
        role='all-rounder' if r['balls']>=60 and r['bowl_balls']>=60 else 'bowler' if r['bowl_balls']>r['balls']*2 else 'batter'
        seasons[key]={**r,**rate_player(rating_evidence,key.split(':')[0],int(key.split(':')[1]),role),'ratingSeason':int(key.split(':')[1])}
for c in modern['cards'].values():
    c['role'] = canonical.get((c['id'], c['season']), c['role'])
    c.update(rate_player(rating_evidence, c['id'], c['season'], c['role']), ratingModel=MODEL_VERSION)

apply_team_balance(sim['cards'],modern['cards'],levels=sim['levels'])
for c in [*sim['cards'].values(),*modern['cards'].values()]:
 key=f"{c['id']}:{c['season']}"
 if key in seasons:
  for field in ['bat','bowl','overall','ratingInterval','performanceRatings','balanceVersion','teamBalance']:
   if field in c:seasons[key][field]=c[field]

names={pid:name for name,pid in source['aliases'].items()}
metadata={c['id']:c for c in sorted(sim['cards'].values(),key=lambda c:c['season'])}
for key,r in seasons.items():
    pid,year=key.split(':')
    if pid not in players or int(year)>players[pid]['lastSeason']:players[pid]={**r,'id':pid,'lastSeason':int(year),'name':names.get(pid,pid),'team':metadata.get(pid,{}).get('team','')}
method=RATING_METHOD
Path('tools/data/cricsheet-ratings.json').write_text(json.dumps(dict(matches=source['matches'],players=players,seasons=seasons,aliases=source['aliases'],modelVersion=MODEL_VERSION,method=method),ensure_ascii=False,separators=(',',':')),encoding='utf-8')
# Each all-time XII needs a real batting order and enough specialist bowlers.
for team in sim['teams']:
    pool = [dict(c, key=key) for key, c in sim['cards'].items() if c.get('team') == team]
    chosen = []
    identities = set()
    def take(role, count, keeper=False):
        eligible = sorted((c for c in pool if c['role'] == role and (not keeper or c.get('wk'))),
                          key=lambda c: c.get('bat' if role == 'batter' else 'bowl' if role == 'bowler' else 'overall') or 0, reverse=True)
        for c in eligible:
            if len([k for k in chosen if sim['cards'][k]['role'] == role]) >= count:break
            if c['id'] not in identities and (not c.get('overseas') or sum(sim['cards'][k].get('overseas', False) for k in chosen) < 4):
                chosen.append(c['key']);identities.add(c['id'])
    take('batter', 1, keeper=True)
    take('batter', 6)
    take('all-rounder', 1)
    take('bowler', 5)
    assert len(chosen) == 12 and any(sim['cards'][k].get('wk') for k in chosen), team
    sim['teams'][team] = sorted(chosen, key=lambda key: (
        {'batter': 0, 'all-rounder': 1, 'bowler': 2}[sim['cards'][key]['role']],
        (sim['cards'][key].get('spots') or [7])[0] if sim['cards'][key]['role'] == 'batter' else 0,
        -(sim['cards'][key].get('bat') or 0),
    ))
Path('sim/data.json').write_text(json.dumps(sim,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('Re-rated',len(sim['cards']),'cards;',len(seasons),'season records; no career/season mixing')

def sync_copies(value):
    if isinstance(value, dict):
        if value.get('key') in modern['cards']:
            card = modern['cards'][value['key']]
            for field in ('bat', 'bowl', 'overall'):value[field] = card[field]
        for child in value.values():sync_copies(child)
    elif isinstance(value, list):
        for child in value:sync_copies(child)
sync_copies(modern)
modern.update(ratingModel=MODEL_VERSION, ratingMethod=RATING_METHOD)
modern_path.write_text(prefix + 'export const SEASON_2026 = ' + json.dumps(modern, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf8')
print('Synchronized', len(modern['cards']), 'auction cards and their pool/retention copies')

import subprocess
for audit in ('audit_team_seasons.py', 'audit_ratings.py'):
    subprocess.run([sys.executable, '-B', '-X', 'utf8', str(Path(__file__).with_name(audit))], check=True)

from build_runtime_assets import build
build()
