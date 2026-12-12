import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createSim} from '../sim/engine.mjs';
import {slotDrop} from '../app/rules.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json'));
const fixtures=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json')).fixtures;
const sim=createSim(data), count=Number(process.argv[2]||10000),version=Number(process.argv[3]||3);
const start=performance.now();
let tied=0,freeHits=0,noBalls=0,chased=0;
const figures=new Map();
const totals=[0,0],wk=[0,0],codes={},kinds={},venues={},players={},scores=[];
for(let i=0;i<count;i++){
  const f=fixtures[i%fixtures.length];
  const args={home:{...f.teams[0],toss:'bat'},away:{...f.teams[1],toss:'bowl'},venue:f.venue,seed:700000+i,engineVersion:version};
  const m=sim.match(args);
  if(i%500===0)assert.deepEqual(m,sim.match(args));
  if(m.superOver)tied++;
  chased+=Number(m.winner===args.away.name);
  scores.push(m.innings[0].score);
  const v=venues[f.venue]??=[0,0];v[0]+=m.innings[0].score;v[1]++;
  for(const [j,inn] of m.innings.entries()){
    totals[j]+=inn.score;wk[j]+=inn.wickets;
    let legal=0,runs=0,outs=0,extras=0,free=false;
    const change=m.impacts?.find(x=>x.team===inn.team);
    const field=m.impacts?.find(x=>x.team!==inn.team);
    if(change){
      assert.equal(new Set(change.active).size,11);
      assert(!change.active.includes(change.outKey)&&change.active.includes(change.inKey));
      assert(inn.batting.every(b=>b.player.key!==(j?change.outKey:change.inKey)));
      assert(inn.bowling.every(b=>b.player.key!==(j?field.outKey:field.inKey)));
    }
    let striker=0,other=1,next=2,index=0;
    const bowlerRuns=inn.bowling.map(()=>0);
    const bowlerWickets=inn.bowling.map(()=>0);
    for(const [b,w,c] of inn.log){
      const note=inn.notes?.[index++];
      assert.equal(b,striker);
      if(c!=='b'&&c!=='R'&&c!=='W')bowlerRuns[w]+=c==='w'?1:c.startsWith('n')?1+Number(c.slice(1)):Number(c);
      if(c==='W')bowlerWickets[w]++;
      if(c==='R'||c==='W')striker=next++;
      else if(c==='b'||Number(c.replace(/^n/,''))%2===1)[striker,other]=[other,striker];
      if(c!=='w'&&!c.startsWith('n')&&(legal+1)%6===0)[striker,other]=[other,striker];
      assert(inn.batting[b]&&inn.bowling[w]);
      codes[c]=(codes[c]||0)+1;
      if(c==='w'){extras++;continue;}
      if(c.startsWith('n')){extras++;runs+=Number(c.slice(1));noBalls++;free=true;continue;}
      if(free){assert(note==='free hit'||note==='bye'||note==='leg bye');assert(c!=='W');freeHits++;free=false;}
      legal++;
      if(c==='b')extras++;
      else if(c==='R'||c==='W')outs++;
      else runs+=Number(c);
    }
    inn.bowling.forEach((row,k)=>{
      assert.equal(row.runs,bowlerRuns[k]);
      assert.equal(row.wickets,bowlerWickets[k]);
      if(['Jasprit Bumrah','Sunil Narine'].includes(row.player.full)){
        const x=figures.get(row.player.key)??[0,0,0];
        x[0]+=row.runs;x[1]+=row.balls;x[2]+=row.wickets;
        figures.set(row.player.key,x);
      }
    });
    for(const b of inn.batting){
      const p=players[b.player.key]??=[0,0,0];
      p[0]+=b.runs;p[1]+=b.balls;p[2]++;
      if(b.out){const kind=b.out.split(' ')[0];kinds[kind]=(kinds[kind]||0)+1;}
    }
    assert.equal(runs+extras,inn.score);
    assert.equal(inn.batting.reduce((s,b)=>s+b.runs,0),runs);
    assert.equal(inn.bowling.reduce((s,b)=>s+b.balls,0),legal);
    assert.equal(legal,inn.balls);assert.equal(outs,inn.wickets);
    assert(legal<=120&&outs<=10&&inn.batting.length<=11);
    assert(inn.bowling.every(b=>b.balls<=24));
    assert.equal(inn.byOver.reduce((s,o)=>s+o.runs,0),inn.score);
    assert(inn.byOver.every((o,n)=>!n||o.bowler!==inn.byOver[n-1].bowler));
  }
}
scores.sort((a,b)=>a-b);
console.log(JSON.stringify({figures:[...figures],count,version,seconds:(performance.now()-start)/1000,rssMiB:process.resourceUsage().maxRSS/1024,totals,wk,chased,tied,noBalls,freeHits,codes,kinds,quantiles:[.1,.5,.9].map(q=>scores[Math.floor(q*count)]),venues,examples:Object.entries(players).filter(([key])=>['Travis Head','Virat Kohli','Andre Russell'].includes(data.cards[key].full)).map(([key,x])=>[data.cards[key].full,key,x])}));
if(version===3){
  const f=fixtures.find(f=>f.teams[0].players.some(k=>data.cards[k].full==='Travis Head'));
  const players=f.teams[0].players.slice();
  const [head]=players.splice(players.findIndex(k=>data.cards[k].full==='Travis Head'),1);
  players.push(head);
  const xi=sim.sides({players});
  const pos=xi.batting.findIndex(p=>p.key===head);
  assert(pos>=0&&pos<=2);
  assert.equal(slotDrop(data.cards[head],pos),0);
  console.log('Head batting position',pos+1);
  assert.throws(()=>sim.sides({players:players.fill(head)}),/same player/);
}
