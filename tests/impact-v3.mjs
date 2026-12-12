import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createSim} from '../sim/engine.mjs';
import {slotDrop,isBowler} from '../app/rules.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json'));
const fixtures=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json')).fixtures;
const sim=createSim(data);
const got=new Set();
let cases=0;
for(const f of fixtures){
  const [home,away]=f.teams;
  if(!home.players.some(k=>data.cards[k].wk)||home.players.filter(k=>isBowler(data.cards[k])).length<5)continue;
  for(const key of home.players){
    const p=data.cards[key];
    const players=home.players.filter(k=>k!==key).concat(key);
    const xi=sim.sides({...home,players});
    assert(xi.bowling.some(b=>b.wk));
    assert(xi.bowling.filter(isBowler).length>=5);
    if(p.role==='bowler')assert(xi.bowling.some(b=>b.key===key));
    if(p.role==='batter'){
      const pos=xi.batting.findIndex(b=>b.key===key);
      assert(pos>=0&&pos<7,JSON.stringify([key,pos,p.spots,p.nat]));
      const loss=slotDrop(p,pos)??0;
      assert(Math.abs(xi.batting[pos].rm-p.rm*Math.exp(-.08*(loss/15)))<1e-10);
    }
    got.add(p.role);got.add(p.overseas?'overseas':'domestic');
    if(p.wk)got.add('keeper');
    if(p.role==='bowler')got.add(p.kind);
    for(const toss of ['bat','bowl']){
      const m=sim.match({home:{...home,players,toss},away:{...away,toss:toss==='bat'?'bowl':'bat'},venue:f.venue,seed:cases++});
      assert.equal(m.impacts.length,2);
      const change=m.impacts.find(x=>x.team===home.name);
      assert.notEqual(change.outKey,change.inKey);
      const after=m.innings[1];
      const records=toss==='bat'?after.bowling:after.batting;
      assert(records.every(r=>change.active.includes(r.player.key)));
    }
  }
}
for(const label of ['batter','bowler','all-rounder','pace','spin','keeper','domestic','overseas'])assert(got.has(label));
console.log(cases,[...got]);

// A draft XI with four specialists and an all-rounder. The reserve can
// replace a tailender without creating an impossible eighth batting slot.
const base=data.cards[fixtures[0].teams[0].players[0]];
const players=Array.from({length:12},(_,i)=>{
  const k='test'+i;
  const specialist=i>=7 && i<=10;
  data.cards[k]={...base,id:k,name:k,role:specialist?'bowler':i===6?'all-rounder':'batter',
    wk:i===11,bat:specialist?35:85,bowl:specialist||i===6?85:null,bowl_balls:specialist||i===6?150:0,
    overseas:i<3||i===11,nat:[Math.max(2,i+1)],spots:[Math.max(2,i+1)]};
  return k;
});
const reserve=data.cards.test11;
for(const natural of [2,4,6,7]){
  reserve.nat=reserve.spots=[natural];
  const side=sim.sides({players});
  const index=side.batting.findIndex(p=>p.id===reserve.id);
  assert.equal(slotDrop(reserve,index),0);
  assert(side.bowling.some(b=>b.id===reserve.id));
  assert(side.bowling.filter(isBowler).length>=5);
  assert(side.batting.every((b,j)=>slotDrop(b,j)!=null));
}
data.cards.test3.overseas=true;
assert.throws(()=>sim.sides({players}),/overseas/);
assert.throws(()=>sim.sides({players:['missing',...players.slice(1)]}),/unknown card/);
assert.throws(()=>sim.sides({players:players.slice(1)}),/12 players/);
console.log('PASS: natural opener, middle, finishers, sole keeper, five bowlers and invalid squads');
