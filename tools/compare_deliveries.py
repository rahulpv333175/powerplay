"""Compare the same recent IPL fixtures and five seeds under both engines."""
import collections, json, subprocess, sys, zipfile

fixtures = json.load(open('tools/data/simulation-fixtures.json'))['fixtures']
program = """
import fs from 'node:fs';
import {createSim} from './sim/engine.mjs';
const sim=createSim(JSON.parse(fs.readFileSync('sim/data.json')));
for(const f of JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json')).fixtures)
 for(let i=0;i<5;i++){
   const m=sim.match({home:{...f.teams[0],toss:'bat'},away:{...f.teams[1],toss:'bowl'},venue:f.venue,seed:Number(f.id)*7+i,engineVersion:Number(process.argv[1])});
   console.log(JSON.stringify(m.innings.map(x=>x.log.map(([b,w,c])=>[Number(c.startsWith('n')?c.slice(1):c)||0,Number(['w','b'].includes(c)||c.startsWith('n')),Number(c!=='w'&&!c.startsWith('n')),Number(['R','W'].includes(c)),Number(c==='W'),Number(c==='b'),Number(c!=='w'&&c!=='n')]))));
 }
"""
def actual(game):
    for inn in game['innings'][:2]:
        events=[]
        for over in inn['overs']:
            for d in over['deliveries']:
                e=d.get('extras',{})
                w=[q['kind'] for q in d.get('wickets',[]) if q['kind']!='retired hurt']
                events.append((d['runs']['batter'],d['runs']['extras'],not(e.get('wides') or e.get('noballs')),len(w),sum(k in ('caught','lbw','bowled','hit wicket','caught and bowled','stumped') for k in w),sum(e.get(k,0) for k in ('byes','legbyes','penalty')),not e.get('wides')))
        yield events

def summarize(matches):
    n=balls=runs=extra=byes=wk=credit=faces=dots=bounds=stands=collapse=second=margin=wins=0
    for pair in matches:
        values=[]
        for inn in pair:
            score=legal=0
            falls=[]
            for r,e,l,w,c,b,f in inn:
                score+=r+e
                legal+=l
                balls+=l
                runs+=r
                extra+=e
                byes+=b
                wk+=w
                credit+=c
                faces+=f
                dots+=l and r+e==0
                bounds+=r in (4,6)
                if w:
                    falls.append(legal)
            collapse+=any(y-x<12 for x,y in zip(falls,falls[2:]))
            stands+=min(11,len(falls)+1)
            values.append(score)
        n+=1
        second+=values[1]
        if values[0]>values[1]:
            wins+=1
            margin+=values[0]-values[1]
    print([round(v,3) for v in (second/n,100*dots/balls,100*bounds/faces,100*runs/faces,runs/wk,6*(runs+extra-byes)/balls,balls/credit,extra/(2*n),margin/wins,100*collapse/(2*n),(runs+extra)/stands)])
print('second dot% boundary% SR avg economy bowlSR extras defendMargin collapse% runsPerStand')
with zipfile.ZipFile(sys.argv[1]) as archive:
    summarize(actual(json.loads(archive.read(str(f['id'])+'.json'))) for f in fixtures)
for version in (2,3):
    proc=subprocess.Popen(['node','--input-type=module','-e',program,str(version)],stdout=subprocess.PIPE)
    summarize(json.loads(line) for line in proc.stdout)
    assert proc.wait()==0
