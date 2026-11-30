"""Rebuild every season's ratings; never compare career ratings to season stats."""
import json,sys
from pathlib import Path
from rating_model import reference,rate
from build_card_stats import aggregate,empty
path=Path('tools/data/cricsheet-card-stats.json')
source=aggregate(sys.argv[1]) if len(sys.argv)>1 else json.loads(path.read_text(encoding='utf-8'))
sim=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
by_year={}
for key,r in source['seasons'].items():by_year.setdefault(key.split(':')[1],[]).append(r)
common=reference(list(source['seasons'].values()))
# A 90 has the same meaning in every year: no annual re-scaling.
baselines={year:common for year in by_year}
seasons={};players={}
for key,c in sim['cards'].items():
    pid=c.get('id') if c.get('id') in source['careers'] else source['aliases'].get(c['name'])
    year=str(c['season']);r=source['seasons'].get(f'{pid}:{year}',empty())
    result=rate(r,baselines[year],c['role'])
    c.update(result,ratingSeason=c['season'],ratingModel='common-scale-v1')
    if pid:seasons[f'{pid}:{year}']={**r,**result,'ratingSeason':c['season']}
# Include archive participants who do not yet have a card in the original database.
for key,r in source['seasons'].items():
    if key not in seasons:
        role='all-rounder' if r['balls']>=60 and r['bowl_balls']>=60 else 'bowler' if r['bowl_balls']>r['balls']*2 else 'batter'
        seasons[key]={**r,**rate(r,baselines[key.split(':')[1]],role),'ratingSeason':int(key.split(':')[1])}
names={pid:name for name,pid in source['aliases'].items()}
metadata={c['id']:c for c in sorted(sim['cards'].values(),key=lambda c:c['season'])}
for key,r in seasons.items():
    pid,year=key.split(':')
    if pid not in players or int(year)>players[pid]['lastSeason']:players[pid]={**r,'id':pid,'lastSeason':int(year),'name':names.get(pid,pid),'team':metadata.get(pid,{}).get('team','')}
method='Season performance only. Batting: 45% average, 35% strike rate, 20% run volume. Bowling: 40% economy, 35% wicket strike rate, 25% wicket volume. All years share one benchmark from substantive player-season samples across the supplied archive. Identical records receive identical ratings regardless of year. Rates shrink toward that common benchmark by 3 dismissals / 60 balls. Small samples have a confidence ceiling; full samples are 300 batting balls or 180 legal bowling balls. Overall follows the named specialist role, or the stronger discipline for an all-rounder. No observations = unrated.'
Path('tools/data/cricsheet-ratings.json').write_text(json.dumps(dict(matches=source['matches'],players=players,seasons=seasons,aliases=source['aliases'],baselines=baselines,commonBenchmark=common,modelVersion='common-scale-v1',method=method),ensure_ascii=False,separators=(',',':')),encoding='utf-8')
Path('sim/data.json').write_text(json.dumps(sim,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('Re-rated',len(sim['cards']),'cards;',len(seasons),'season records; no career/season mixing')
