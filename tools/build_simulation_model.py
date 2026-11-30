"""Build season/phase simulation strengths and retrospective validation fixtures."""
import hashlib,json,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from build_card_stats import empty,add_delivery

RUNS=(0,1,2,3,4,5,6)
def phase(over):return 0 if over<6 else 1 if over<15 else 2
def divide(n,d,fallback=1):return n/d if d else fallback
def bounded(v,lo,hi):return round(max(lo,min(hi,v)),5)

def profile(phases,model,role):
    priors=model['rolePriors'].get(role,model['rolePriors']['batter'])
    bat=[];out=[];econ=[];wicket=[]
    for i,ref in enumerate(model['reference']):
        r=phases[i] if phases else empty();prior=priors[i]
        # Forty batting balls / sixty bowling balls per phase prevent tiny samples becoming superstars.
        bat.append(bounded((r['runs']+40*prior['batRate'])/(r['balls']+40)/ref['batRate'],.45,1.8))
        out.append(bounded((r['outs']+40*prior['outRate'])/(r['balls']+40)/ref['outRate'],.35,2.7))
        econ.append(bounded((r['conceded']+60*prior['economy'])/(r['bowl_balls']+60)/ref['economy'],.6,1.6))
        wicket.append(bounded((r['wkts']+60*prior['wicketRate'])/(r['bowl_balls']+60)/ref['wicketRate'],.25,1.8))
    result={}
    for overall,shape,values in [('rm','pr',bat),('om','po',out),('em','pe',econ),('wm','pw',wicket)]:
        mean=sum(values)/3;result[overall]=round(mean,5);result[shape]=[round(v/mean,5) for v in values]
    return result|{'simulationModel':'season-phase-v1'}

def build(path,apply=False):
    data=json.loads(Path('sim/data.json').read_text(encoding='utf8'));cards=data['cards']
    records=defaultdict(lambda:[empty() for _ in range(3)]);league=[Counter() for _ in range(3)];roles={k:c['role'] for k,c in cards.items()}
    cities={'Mumbai':'Wankhede, Mumbai','Bengaluru':'Chinnaswamy, Bengaluru','Bangalore':'Chinnaswamy, Bengaluru','Chennai':'Chepauk, Chennai','Kolkata':'Eden Gardens, Kolkata','Hyderabad':'Uppal, Hyderabad','Jaipur':'Sawai Mansingh, Jaipur','Delhi':'Kotla, Delhi','New Delhi':'Kotla, Delhi','Mohali':'Mohali, Chandigarh','Chandigarh':'Mohali, Chandigarh','Mullanpur':'Mohali, Chandigarh','Ahmedabad':'Motera, Ahmedabad','Lucknow':'Ekana, Lucknow'}
    fixtures=[];skipped=Counter();run_outs=0;dismissals=0
    with zipfile.ZipFile(path) as archive:
        for filename in archive.namelist():
            if not filename.endswith('.json'):continue
            game=json.loads(archive.read(filename));info=game['info'];year=int(str(info['dates'][0])[:4]);people=info['registry']['people']
            for innings in game['innings']:
                if innings.get('super_over'):continue
                for over in innings['overs']:
                    ph=phase(over['over'])
                    for d in over['deliveries']:
                        add_delivery(records[f"{people[d['batter']]}:{year}"][ph],d,bat=True)
                        add_delivery(records[f"{people[d['bowler']]}:{year}"][ph],d,bowl=True)
                        for w in d.get('wickets',[]):
                            if w['kind']!='retired hurt':records[f"{people[w['player_out']]}:{year}"][ph]['outs']+=1
                        if year<2022:continue
                        g=league[ph];ex=d.get('extras',{});g['deliveries']+=1;g['wide']+=bool(ex.get('wides'));g['wideRuns']+=ex.get('wides',0)
                        legal=not(ex.get('wides') or ex.get('noballs'));g['legal']+=legal;g['byes']+=ex.get('byes',0)+ex.get('legbyes',0)
                        outs=sum(w['kind']!='retired hurt' for w in d.get('wickets',[]));g['outs']+=outs
                        run_outs+=sum(w['kind']=='run out' for w in d.get('wickets',[]));dismissals+=outs
                        if legal and not outs:g[f"run{min(6,d['runs']['batter'])}"]+=1
            normal=[i for i in game['innings'] if not i.get('super_over')]
            if year<2024 or len(normal)!=2 or info.get('overs',20)!=20 or info.get('outcome',{}).get('method') or not info.get('outcome',{}).get('winner'):continue
            venue=cities.get(info.get('city'))
            if venue not in data['venues']:
                # The archive and game use different venue spellings; match the known city.
                venue=next((v for v in data['venues'] if info.get('city','~').lower() in v.lower()),None)
            if not venue:skipped['venue outside supported grounds']+=1;continue
            teams=[];actual=[];valid=True
            for inn in normal:
                seen=[];score=0;wkts=0;legal=0;phases=[dict(runs=0,wickets=0,balls=0) for _ in range(3)]
                for over in inn['overs']:
                    ph=phase(over['over'])
                    for d in over['deliveries']:
                        for n in (d['batter'],d['non_striker']):
                            if n not in seen:seen.append(n)
                        ex=d.get('extras',{});is_legal=not(ex.get('wides') or ex.get('noballs'));outs=sum(w['kind']!='retired hurt' for w in d.get('wickets',[]))
                        score+=d['runs']['total'];wkts+=outs;legal+=is_legal;phases[ph]['runs']+=d['runs']['total'];phases[ph]['wickets']+=outs;phases[ph]['balls']+=is_legal
                roster=seen+[n for n in info['players'][inn['team']] if n not in seen];keys=[f'{people[n]}:{year}' for n in roster]
                if len(keys)!=12 or any(k not in cards for k in keys) or sum(cards[k]['overseas'] for k in keys)>4:valid=False;break
                teams.append(dict(name=inn['team'],players=keys));actual.append(dict(score=score,wickets=wkts,balls=legal,phases=phases))
            if not valid:skipped['requires twelve covered player cards']+=1;continue
            if actual[0]['balls']!=120 and actual[0]['wickets']!=10:skipped['incomplete first innings']+=1;continue
            fixtures.append(dict(id=Path(filename).stem,venue=venue,teams=teams,actual=actual,chased=info['outcome']['winner']==normal[1]['team']))
    ref=[];priors={role:[] for role in ('batter','bowler','all-rounder')}
    for ph in range(3):
        total=Counter();byrole=defaultdict(Counter)
        for key,rows in records.items():
            if int(key.rsplit(':',1)[1])<2022:continue
            total.update(rows[ph]);role=roles.get(key)
            if role:byrole[role].update(rows[ph])
        r=dict(batRate=divide(total['runs'],total['balls']),outRate=divide(total['outs'],total['balls']),economy=divide(total['conceded'],total['bowl_balls']),wicketRate=divide(total['wkts'],total['bowl_balls']))
        ref.append(r)
        for role in priors:
            counts=byrole[role];bat_rate=divide(counts['runs'],counts['balls'],r['batRate']);out_rate=divide(counts['outs'],counts['balls'],r['outRate'])
            priors[role].append(dict(batRate=bat_rate,outRate=out_rate,economy=r['economy']*(1.12 if role=='batter' else 1),wicketRate=r['wicketRate']*(.7 if role=='batter' else 1)))
    model=dict(version='season-phase-v1',referenceSeasons=[2022,2026],reference=ref,rolePriors=priors,archiveSha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
    base=[]
    for g in league:
        n=sum(g[f'run{r}'] for r in RUNS);prob={str(r):g[f'run{r}']/n for r in RUNS};mean=sum(r*prob[str(r)] for r in RUNS)
        base.append(dict(wide=g['wide']/g['deliveries'],out=g['outs']/g['legal'],runs=prob,mean=mean,var=sum((r-mean)**2*prob[str(r)] for r in RUNS)))
    model['extras']=dict(runOut=run_outs/dismissals,legBye=sum(g['byes'] for g in league)/sum(g['legal'] for g in league))
    evidence=dict(model=model,base=base,phaseRecords=dict(records))
    Path('tools/data/simulation-evidence.json').write_text(json.dumps(evidence,separators=(',',':')),encoding='utf8')
    Path('tools/data/simulation-fixtures.json').write_text(json.dumps(dict(source=model['archiveSha256'],period=[2024,2026],skipped=dict(skipped),fixtures=fixtures),separators=(',',':')),encoding='utf8')
    if apply:
        data['simulation']=model;data['base']=base
        for key,c in cards.items():c.update(profile(records.get(f"{c['id']}:{c['season']}"),model,c['role']))
        Path('sim/data.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    print(json.dumps(dict(fixtures=len(fixtures),skipped=dict(skipped),applied=apply,base=base)))

if __name__=='__main__':build(next((x for x in sys.argv[1:] if not x.startswith('--')),'D:/DOWNLOADS/ipl_json.zip'),'--apply' in sys.argv)
