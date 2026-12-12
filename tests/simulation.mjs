import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createSim,runWeights,dismissalChances} from '../sim/engine.mjs';
import {REROLLS} from '../app/rules.mjs';
import {DEFAULTS} from '../sim/settings.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const fixtures=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json','utf8')).fixtures;
const sim=createSim(data);
assert.equal(REROLLS,3);assert.equal(DEFAULTS.rules.rerolls,3);
const weakDismissal=dismissalChances(.05,.5,.06),strongDismissal=dismissalChances(.05,2,.06);
assert(Math.abs(weakDismissal.total*weakDismissal.runOutGivenDismissal-.003)<1e-10);
assert(Math.abs(strongDismissal.total*strongDismissal.runOutGivenDismissal-.003)<1e-10);
assert(strongDismissal.total>weakDismissal.total,'Bowling strength raises credited dismissals without raising run-out risk');
for(const base of data.base)for(const target of [.5,1,1.5,2,3]){
  const weights=runWeights([0,1,2,3,4,5,6].map(n=>base.runs[n]??0),target),sum=weights.reduce((a,b)=>a+b,0);
  const mean=weights.reduce((s,w,n)=>s+n*w,0)/sum;
  assert(Math.abs(mean-target)<.005,`Run-distribution mean ${mean} versus ${target}`);
}
const signatures=[];
for(let i=0;i<300;i++){
  const f=fixtures[i%fixtures.length],args={home:f.teams[0],away:f.teams[1],venue:f.venue,seed:10000+i};
  const result=sim.match(args);if(i===0)assert.deepEqual(result,sim.match(args),'Same seed must replay exactly');
  signatures.push(result.innings.map(x=>x.score).join(':'));
  for(const innings of result.innings){
    assert(innings.balls<=120&&innings.wickets<=10);
    assert.equal(innings.byOver.reduce((s,o)=>s+o.runs,0),innings.score,'Every over, including the last partial over, is recorded');
    assert.equal(innings.byOver.at(-1).score,innings.score);
    assert.equal(innings.bowling.reduce((s,b)=>s+b.balls,0),innings.balls);
    const illegal=innings.log.filter(row=>row[2].startsWith('n'));
    assert.equal(innings.batting.reduce((s,b)=>s+b.balls,0),innings.balls+illegal.filter(row=>row[2].length>1).length);
    assert.equal(innings.log.filter(row=>row[2]!=='w'&&!row[2].startsWith('n')).length,innings.balls);
    assert.equal(innings.log.filter(row=>['R','W'].includes(row[2])).length,innings.wickets);
    const extras=illegal.length+innings.log.filter(row=>['w','b'].includes(row[2])).length;
    assert.equal(innings.batting.reduce((s,b)=>s+b.runs,0)+extras,innings.score);
    const byes=innings.log.filter(row=>row[2]==='b').length;
    assert.equal(innings.bowling.reduce((s,b)=>s+b.runs,0)+byes,innings.score);
    assert(innings.bowling.every(b=>b.balls<=24));
    assert(innings.log.every(([b,w])=>b>=0&&w>=0));
    for(let n=1;n<innings.byOver.length;n++)assert.notEqual(innings.byOver[n].bowler,innings.byOver[n-1].bowler);
  }
}
assert(new Set(signatures).size>250,'Matches retain natural variation');
// A one-run chase can finish on a wide before a legal delivery is bowled.
const a=sim.sides(fixtures[0].teams[0]),b=sim.sides(fixtures[0].teams[1]);
const wideFinish=sim.innings({bat:a,bowl:b,rand:()=>0,target:1});
assert.equal(wideFinish.score,1);assert.equal(wideFinish.balls,0);assert.equal(wideFinish.byOver.length,1);assert(wideFinish.log.every(([b,w])=>b>=0&&w>=0));
assert.equal(wideFinish.batting.length,2,'Both batters at the crease record an innings, including the non-striker on zero balls');
// Stronger performance factors must help on average, while upsets remain possible.
const synthetic=structuredClone(data),keys=fixtures[0].teams[0].players;
for(const [index,key] of keys.entries()){
  const c=synthetic.cards[key];
  synthetic.cards['strong'+index]={...c,id:'strong'+index,overseas:false,rm:1.08,om:.85,em:.94,wm:1.12,pr:[1,1,1],po:[1,1,1],pe:[1,1,1],pw:[1,1,1],mu:{},vn:{}};
  synthetic.cards['weak'+index]={...c,id:'weak'+index,overseas:false,rm:.96,om:1.1,em:1.04,wm:.9,pr:[1,1,1],po:[1,1,1],pe:[1,1,1],pw:[1,1,1],mu:{},vn:{}};
}
const skillSim=createSim(synthetic);let wins=0;
for(let i=0;i<300;i++)if(skillSim.match({home:{name:'Stronger',players:keys.map((_,i)=>'strong'+i)},away:{name:'Weaker',players:keys.map((_,i)=>'weak'+i)},seed:20000+i}).winner==='Stronger')wins++;
assert(wins>195&&wins<300,`Stronger side won ${wins}/300`);
const b25=Object.values(data.cards).find(c=>c.full==='Jasprit Bumrah'&&c.season===2025),b26=Object.values(data.cards).find(c=>c.full==='Jasprit Bumrah'&&c.season===2026);
assert(b25.em<b26.em&&b25.wm>b26.wm,'Season strengths must follow the observed economy and wicket records');
const model=data.simulation;
assert.equal(model.version,'season-phase-v1');
for(const c of Object.values(data.cards)){
  assert.equal(c.simulationModel,model.version);
  for(const key of ['rm','om','em','wm'])assert(Number.isFinite(c[key])&&c[key]>0);
  for(const key of ['pr','po','pe','pw'])assert(c[key].length===3&&c[key].every(n=>Number.isFinite(n)&&n>0));
}
console.log(`PASS: 300 match invariants, deterministic replay, final-over accounting, wide-only finish, exact scoring tilt, 3 rerolls, all seasonal profiles; stronger side won ${wins}/300`);
