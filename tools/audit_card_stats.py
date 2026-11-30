"""Verify every card directly against the ZIP, without using the stats builder."""
import hashlib,json,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auction_catalog import exported

FIELDS=('matches','innings','balls','runs','outs','fours','sixes','bowl_innings','bowl_balls','conceded','wkts')

def recount(path):
    records=defaultdict(Counter);names={};match_ids=set();dates=[];non_boundaries=0
    with zipfile.ZipFile(path) as archive:
        for filename in archive.namelist():
            if not filename.endswith('.json'):continue
            match_id=Path(filename).stem
            if match_id in match_ids:raise ValueError(f'Duplicate match: {match_id}')
            match_ids.add(match_id)
            game=json.loads(archive.read(filename));info=game['info'];year=int(str(info['dates'][0]).split('-')[0]);dates.extend(info['dates'])
            people=info['registry']['people'];names.update(people)
            participants={people[n] for players in info['players'].values() for n in players}
            for pid in participants:records[f'{pid}:{year}']['matches']+=1
            for innings in game['innings']:
                if innings.get('super_over'):continue
                deliveries=[d for over in innings['overs'] for d in over['deliveries']]
                batting={d[n] for d in deliveries for n in ('batter','non_striker')}
                bowling={d['bowler'] for d in deliveries}
                for name in batting:records[f'{people[name]}:{year}']['innings']+=1
                for name in bowling:records[f'{people[name]}:{year}']['bowl_innings']+=1
                for d in deliveries:
                    bat=records[f"{people[d['batter']]}:{year}"];bowl=records[f"{people[d['bowler']]}:{year}"]
                    runs=d['runs'];extras=d.get('extras',{})
                    bat['runs']+=runs['batter'];bat['balls']+=not extras.get('wides',0)
                    boundary=not runs.get('non_boundary',False)
                    bat['fours']+=runs['batter']==4 and boundary;bat['sixes']+=runs['batter']==6 and boundary
                    non_boundaries+=runs['batter'] in (4,6) and not boundary
                    bowl['bowl_balls']+=not any(extras.get(e,0) for e in ('wides','noballs'))
                    bowl['conceded']+=runs['batter']+extras.get('wides',0)+extras.get('noballs',0)
                    for wicket in d.get('wickets',[]):
                        if wicket['kind']!='retired hurt':records[f"{people[wicket['player_out']]}:{year}"]['outs']+=1
                        if wicket['kind'] in ('bowled','lbw','caught','caught and bowled','stumped','hit wicket'):bowl['wkts']+=1
    return records,dict(matches=len(match_ids),fromDate=min(dates),throughDate=max(dates),nonBoundaryRunningShots=non_boundaries,archiveSha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())

def audit(path):
    records,report=recount(path);errors=[];count=0
    sources={'sim/data.json':json.loads(Path('sim/data.json').read_text(encoding='utf8'))['cards'],'app/auction-2026.mjs':exported('app/auction-2026.mjs','SEASON_2026')['cards']}
    for source,cards in sources.items():
        for key,card in cards.items():
            expected=records[f"{card['id']}:{card['season']}"];count+=1
            for field in FIELDS:
                if card.get(field)!=expected[field]:errors.append(dict(source=source,key=key,name=card.get('full',card['name']),field=field,actual=card.get(field),expected=expected[field]))
            for field,value in {'statsScope':f"IPL {card['season']}",'statsSource':'Supplied Cricsheet archive','statsThrough':report['throughDate'],'statsAvailable':bool(expected['matches'])}.items():
                if card.get(field)!=value:errors.append(dict(source=source,key=key,field=field,actual=card.get(field),expected=value))
    cached=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf8'))
    for key in records.keys()|cached['seasons'].keys():
        for field in FIELDS:
            if cached['seasons'].get(key,{}).get(field,0)!=records[key][field]:errors.append(dict(source='cached seasonal evidence',key=key,field=field,expected=records[key][field]))
    if cached['archiveSha256']!=report['archiveSha256']:errors.append(dict(source='cached evidence',field='archiveSha256'))
    report.update(cardsAudited=count,fieldsPerCard=len(FIELDS),seasonRecordsAudited=len(records),examples={name:dict(records[f'{pid}:2026']) for name,pid in [('Heinrich Klaasen','235c2bb6'),('Sai Sudharsan','d5130a30'),('Vaibhav Sooryavanshi','470f446b')]},errors=errors)
    Path('tools/data/card-stats-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return report

if __name__=='__main__':
    result=audit(sys.argv[1] if len(sys.argv)>1 else 'D:/DOWNLOADS/ipl_json.zip')
    print(json.dumps({k:v for k,v in result.items() if k!='examples'},ensure_ascii=False))
    sys.exit(bool(result['errors']))
