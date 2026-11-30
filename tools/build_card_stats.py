"""Rebuild displayed IPL statistics from Cricsheet, independently of game ratings."""
import json,zipfile,sys,hashlib
from pathlib import Path
FIELDS=('matches','innings','balls','runs','outs','fours','sixes','bowl_innings','bowl_balls','conceded','wkts')
BOWLER_WICKETS={'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
def empty():return dict.fromkeys(FIELDS,0)
def add_delivery(record,delivery,*,bat=False,bowl=False):
    extras=delivery.get('extras',{})
    if bat:
        record['balls']+=int(not extras.get('wides'))
        record['runs']+=delivery['runs']['batter']
        boundary=not delivery['runs'].get('non_boundary',False)
        record['fours']+=int(delivery['runs']['batter']==4 and boundary)
        record['sixes']+=int(delivery['runs']['batter']==6 and boundary)
    if bowl:
        record['bowl_balls']+=int(not(extras.get('wides') or extras.get('noballs')))
        record['conceded']+=delivery['runs']['total']-extras.get('byes',0)-extras.get('legbyes',0)-extras.get('penalty',0)
        record['wkts']+=sum(w['kind'] in BOWLER_WICKETS for w in delivery.get('wickets',[]))
def aggregate(path):
    seasons={};aliases={};dates=[];matches=0
    with zipfile.ZipFile(path) as archive:
        for filename in archive.namelist():
            if not filename.endswith('.json'):continue
            match=json.loads(archive.read(filename));info=match['info'];year=int(str(info['dates'][0])[:4]);matches+=1;dates+=info['dates'];registry=info.get('registry',{}).get('people',{})
            def record(name):
                pid=registry.get(name)
                if not pid:return None
                aliases[name]=pid
                return seasons.setdefault(f'{pid}:{year}',empty())
            appeared=set()
            for names in info['players'].values():
                for name in names:
                    pid=registry.get(name)
                    if pid and pid not in appeared:record(name)['matches']+=1;appeared.add(pid)
            for innings in match['innings']:
                if innings.get('super_over'):continue
                batters=set();bowlers=set()
                for over in innings['overs']:
                    for d in over['deliveries']:
                        for name in [d['batter'],d['non_striker']]:
                            r=record(name)
                            if r is not None and name not in batters:r['innings']+=1;batters.add(name)
                        r=record(d['batter'])
                        if r is not None:add_delivery(r,d,bat=True)
                        r=record(d['bowler'])
                        if r is not None:
                            if d['bowler'] not in bowlers:r['bowl_innings']+=1;bowlers.add(d['bowler'])
                            add_delivery(r,d,bowl=True)
                        for wicket in d.get('wickets',[]):
                            r=record(wicket['player_out'])
                            if r is not None and wicket['kind']!='retired hurt':r['outs']+=1
    for name,alias in json.loads(Path('tools/data/player-aliases.json').read_text(encoding='utf-8')).items():
        if alias in aliases:aliases[name]=aliases[alias]
    careers={}
    for key,r in seasons.items():
        career=careers.setdefault(key.split(':')[0],empty())
        for field in FIELDS:career[field]+=r[field]
    return dict(matches=matches,fromDate=min(dates),throughDate=max(dates),archiveSha256=hashlib.file_digest(open(path,'rb'),'sha256').hexdigest(),seasons=seasons,careers=careers,aliases=aliases)
if __name__=='__main__':
    archive=sys.argv[1] if len(sys.argv)>1 else 'D:/DOWNLOADS/ipl_json.zip'
    result=aggregate(archive)
    Path('tools/data/cricsheet-card-stats.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    data=json.loads(Path('sim/data.json').read_text(encoding='utf-8'));changed=0;unmatched=[]
    for key,card in data['cards'].items():
        pid=card.get('id')
        if pid not in result['careers']:pid=result['aliases'].get(card['name'])
        if pid:card['id']=pid
        r=result['seasons'].get(f"{pid}:{card['season']}",empty())
        if any(card.get(f)!=r[f] for f in FIELDS):changed+=1
        card.update(r,statsSource='Supplied Cricsheet archive',statsScope=f"IPL {card['season']}",statsThrough=result['throughDate'],statsAvailable=bool(r['matches']))
        if not pid:unmatched.append(key)
    Path('sim/data.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Rebuilt',len(data['cards']),'cards;',changed,'corrected;',len(unmatched),'unmatched identities;',result['matches'],'matches')
