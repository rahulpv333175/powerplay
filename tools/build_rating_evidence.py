"""Reproducible context-adjusted run contributions and out-of-time model selection.

Run from the repository root. No player names, price tags or desired OVRs enter fitting.
"""
import hashlib
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from build_card_stats import BOWLER_WICKETS


def contributions(delivery, expected, cost):
    """Batting excludes wides; bowling charges all attempts, including illegal balls."""
    ex=delivery.get('extras', {})
    faced=not ex.get('wides')
    wickets=delivery.get('wickets', [])
    striker_out=sum(w['player_out']==delivery['batter'] and w['kind']!='retired hurt' for w in wickets)
    credited=sum(w['kind'] in BOWLER_WICKETS for w in wickets)
    conceded=delivery['runs']['total']-sum(ex.get(k,0) for k in ('byes','legbyes','penalty'))
    bat=(delivery['runs']['batter']-expected['batRuns']+cost*expected['batOut']) if faced else 0
    bat-=cost*striker_out
    bowl=expected['conceded']-conceded+cost*(credited-expected['wicket'])
    return dict(batN=int(faced),batSum=bat,bowlN=1,bowlSum=bowl)


def history(records,pid,year,discipline,decay,prior):
    n=total=0.
    for age in range(6):
        r=records.get(f'{pid}:{year-age}')
        if r:
            weight=decay**age
            n+=weight*r[discipline+'N'];total+=weight*r[discipline+'Sum']
    return (total/(n+prior) if n else None),n


def evaluate(records,discipline,decay,prior,years):
    error=weight=zero=raw=0.;count=0
    for key,r in records.items():
        pid,ys=key.split(':');year=int(ys);n=r[discipline+'N']
        if year not in years or n<30:continue
        prediction,sample=history(records,pid,year-1,discipline,decay,prior)
        if prediction is None:continue
        target=r[discipline+'Sum']/n
        # Equal player-season weight: a full IPL schedule must not erase part-time players.
        error+=(prediction-target)**2;zero+=target**2
        previous=records.get(f'{pid}:{year-1}')
        unshrunk=previous[discipline+'Sum']/previous[discipline+'N'] if previous and previous[discipline+'N'] else 0
        raw+=(unshrunk-target)**2;weight+=1;count+=1
    return dict(mse=error/max(1,weight),leagueMeanMse=zero/max(1,weight),lastSeasonRawMse=raw/max(1,weight),playerSeasons=count)


def build(archive_path):
    games=[];seen=set();observations=[]
    with zipfile.ZipFile(archive_path) as archive:
        for filename in sorted(archive.namelist()):
            if not filename.endswith('.json'):continue
            mid=Path(filename).stem
            if mid in seen:raise ValueError('Duplicate match '+mid)
            seen.add(mid);g=json.loads(archive.read(filename));info=g['info']
            year=int(str(info['dates'][0])[:4]);people=info['registry']['people']
            for innings_no,inn in enumerate(i for i in g['innings'] if not i.get('super_over')):
                wickets=score=0;starts=[];rows=[]
                for over in inn['overs']:
                    ph=0 if over['over']<6 else 1 if over['over']<15 else 2
                    if innings_no==0:starts.append((year,over['over'],wickets,score,ph))
                    for d in over['deliveries']:
                        rows.append((d,ph,min(2,wickets//3)))
                        wickets+=sum(w['kind']!='retired hurt' for w in d.get('wickets',[]))
                        score+=d['runs']['total']
                # First-innings future runs avoid the target censoring in successful chases.
                legal=sum(not(d.get('extras',{}).get('wides') or d.get('extras',{}).get('noballs')) for d,ph,w in rows)
                if info.get('overs',20)==20 and (legal>=120 or wickets>=10):
                    for y,over,w,at,ph in starts:observations.append((y,over,w,score-at,ph))
                games.append((mid,year,innings_no,info['venue'],people,rows))
    # Within year and over: partial regression of runs remaining on wickets already lost.
    # Fit only 2008–2020. Later seasons are not used to learn wicket prices.
    cells=defaultdict(list)
    for y,over,w,future,ph in observations:
        if y<=2020:cells[(y,over,ph)].append((w,future))
    covariance=[0.]*3;variance=[0.]*3
    for (y,over,ph),rs in cells.items():
        mw=sum(w for w,f in rs)/len(rs);mf=sum(f for w,f in rs)/len(rs)
        covariance[ph]+=sum((w-mw)*(f-mf) for w,f in rs)
        variance[ph]+=sum((w-mw)**2 for w,f in rs)
    costs=[max(0,-c/max(1,v)) for c,v in zip(covariance,variance)]
    # Context expectations are leave-one-match-out to remove own-match self-normalisation.
    broad=defaultdict(Counter);state=defaultdict(Counter);ground=defaultdict(Counter)
    own_broad=defaultdict(Counter);own_state=defaultdict(Counter);own_ground=defaultdict(Counter)
    fields=('batN','batRuns','batOut','bowlN','conceded','wicket')
    for mid,y,inn,venue,people,rows in games:
        for d,ph,w in rows:
            ex=d.get('extras',{});faced=not ex.get('wides')
            r=dict(batN=int(faced),batRuns=d['runs']['batter'] if faced else 0,
                   batOut=sum(v['kind']!='retired hurt' for v in d.get('wickets',[])) if faced else 0,
                   bowlN=1,conceded=d['runs']['total']-sum(ex.get(k,0) for k in ('byes','legbyes','penalty')),
                   wicket=sum(v['kind'] in BOWLER_WICKETS for v in d.get('wickets',[])))
            for table,own,key in [(broad,own_broad,(y,ph,inn)),(state,own_state,(y,ph,inn,w)),(ground,own_ground,(y,ph,inn,venue))]:
                table[key].update(r);own[(mid,key)].update(r)
    records=defaultdict(Counter);variance_sum=Counter();exposure=Counter()
    for mid,y,inn,venue,people,rows in games:
        for d,ph,w in rows:
            keys=[(y,ph,inn),(y,ph,inn,w),(y,ph,inn,venue)]
            counts=[]
            for table,own,key in zip((broad,state,ground),(own_broad,own_state,own_ground),keys):
                counts.append({f:table[key][f]-own[(mid,key)][f] for f in fields})
            expected={}
            for f,denom in [('batRuns','batN'),('batOut','batN'),('conceded','bowlN'),('wicket','bowlN')]:
                b,s,g=counts;league=b[f]/max(1,b[denom])
                # Partial pooling prevents a handful of matches at a ground defining ability.
                state_rate=(s[f]+300*league)/(s[denom]+300)
                venue_rate=(g[f]+600*league)/(g[denom]+600)
                expected[f]=max(0,state_rate+venue_rate-league)
            impact=contributions(d,expected,costs[ph])
            for discipline,name in [('bat',d['batter']),('bowl',d['bowler'])]:
                n=impact[discipline+'N'];value=impact[discipline+'Sum']
                if not n and not value:continue
                record=records[f'{people[name]}:{y}'];record[discipline+'N']+=n;record[discipline+'Sum']+=value
                if n and y<=2020:variance_sum[discipline]+=value*value;exposure[discipline]+=n
            # Non-striker run-outs are a batting dismissal, never the bowler's wicket.
            for wicket in d.get('wickets',[]):
                if wicket['player_out']!=d['batter'] and wicket['kind']!='retired hurt':
                    records[f"{people[wicket['player_out']]}:{y}"]['batSum']-=costs[ph]
    records={k:{f:r[f] for f in ('batN','batSum','bowlN','bowlSum')} for k,r in records.items()}
    model={};validation={}
    for discipline in ('bat','bowl'):
        candidates=[]
        for decay in (.5,.65,.8,.9,1.):
            for prior in (30,60,120,240,480):
                train=evaluate(records,discipline,decay,prior,range(2011,2021))
                candidates.append(dict(decay=decay,prior=prior,training=train))
        # Select by development years only; 2023–2026 remain an untouched test period.
        finalists=sorted(candidates,key=lambda x:x['training']['mse'])[:5]
        for c in finalists:c['development']=evaluate(records,discipline,c['decay'],c['prior'],range(2021,2023))
        best=min(finalists,key=lambda x:x['development']['mse'])
        ref=[]
        for key,r in records.items():
            pid,y=key.split(':')
            if int(y)>2022 or r[discipline+'N']<(120 if discipline=='bat' else 60):continue
            mean,n=history(records,pid,int(y),discipline,best['decay'],best['prior'])
            if mean is not None:ref.append(mean)
        ref.sort()
        model[discipline]=dict(decay=best['decay'],prior=best['prior'],reference=ref,
                               deliveryVariance=variance_sum[discipline]/exposure[discipline])
        validation[discipline]=dict(selected=best,finalists=finalists,test=evaluate(records,discipline,best['decay'],best['prior'],range(2023,2027)))
    source=Path(archive_path)
    result=dict(version='context-runs-v1',archiveSha256=hashlib.sha256(source.read_bytes()).hexdigest(),matches=len(seen),
                contexts=['season','innings','phase','wickets lost','venue'],wicketRunValues=costs,model=model,records=records)
    Path('tools/data/rating-evidence.json').write_text(json.dumps(result,separators=(',',':')),encoding='utf8')
    report=dict(model=result['version'],archiveSha256=result['archiveSha256'],matches=result['matches'],wicketRunValues=costs,
                trainYears=[2011,2020],developmentYears=[2021,2022],testYears=[2023,2026],validation=validation)
    Path('tools/data/rating-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='validation'}))
    for discipline,v in validation.items():print(discipline,json.dumps(dict(decay=v['selected']['decay'],prior=v['selected']['prior'],test=v['test'])))
    return result


if __name__=='__main__':build(sys.argv[1] if len(sys.argv)>1 else 'D:/DOWNLOADS/ipl_json.zip')
