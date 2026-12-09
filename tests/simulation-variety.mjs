import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {createSim,rng,matchDayForm,SIMULATION_VERSION} from '../sim/engine.mjs';
import {createSeason} from '../sim/league.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const original=JSON.stringify(data);
const fixtures=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json','utf8')).fixtures;
const sim=createSim(data);
for(const fixture of JSON.parse(fs.readFileSync('tests/fixtures/simulation-legacy-replays.json','utf8'))) {
 const f=fixtures[fixture.index],match=sim.match({home:f.teams[0],away:f.teams[1],venue:f.venue,seed:fixture.seed,engineVersion:1});
 assert.equal(createHash('sha256').update(JSON.stringify(match)).digest('hex'),fixture.sha256,'An existing seeded match changed');
}
const random=rng(781);let total=0,minimum=1,maximum=1;
for(let i=0;i<100000;i++){const value=matchDayForm(random);total+=value;minimum=Math.min(minimum,value);maximum=Math.max(maximum,value);}
assert(minimum>=.7 && maximum<=1.3 && minimum<.73 && maximum>1.27);
assert(Math.abs(total/100000-1)<.002,'Form must not secretly favor either side on average');
const synthetic=structuredClone(data),source=fixtures[0].teams[0].players;
function team(prefix,rating=80,strength={rm:1,om:1,em:1,wm:1}) {
 const players=source.map((key,index)=>{
  const c=data.cards[key],id=prefix+index;
  synthetic.cards[id]={...c,key:id,id,overseas:false,overall:rating,bat:c.role==='bowler'?Math.min(c.bat??45,60):rating,bowl:c.role==='batter'?c.bowl:rating,...strength,pr:[1,1,1],po:[1,1,1],pe:[1,1,1],pw:[1,1,1],mu:{},vn:{}};
  return id;
 });
 return {name:prefix,players,venue:'Wankhede, Mumbai'};
}
const low=team('Low'),high=team('High'),opponent=team('Opponent');
Object.assign(synthetic.cards[low.players[0]],{overall:70,bat:70,rm:.96,om:1.1});
Object.assign(synthetic.cards[high.players[0]],{overall:90,bat:90,rm:1.08,om:.85});
const lowBowl=team('LowBowling'),highBowl=team('HighBowling');
const bowlingIndex=source.findIndex(key=>data.cards[key].role==='bowler');
for(const [side,rating,em,wm] of [[lowBowl,70,1.04,.9],[highBowl,90,.94,1.12]]) {
 const key=side.players[bowlingIndex];Object.assign(synthetic.cards[key],{overall:rating,bowl:rating,em,wm});side.bowl={[key]:'pp'};
}
const strong=team('Stronger',90,{rm:1.08,om:.85,em:.94,wm:1.12});
const weak=team('Weaker',70,{rm:.96,om:1.1,em:1.04,wm:.9});
const skill=createSim(synthetic),results={};
for(const engineVersion of [1,SIMULATION_VERSION]) {
 const result={batting:{},bowling:{},underdogWins:0,matches:1000,trials:2000};
 for(const side of [low,high]) {
  let runs=0,fifties=0,top=0;
  for(let i=0;i<result.trials;i++) {
   const innings=skill.innings({bat:skill.sides(side),bowl:skill.sides(opponent),rand:rng(80000+i),engineVersion});
   const row=innings.batting.find(row=>row.player.key===side.players[0]);runs+=row.runs;fifties+=Number(row.runs>=50);top=Math.max(top,row.runs);
  }
  result.batting[side.name]={meanRuns:runs/result.trials,fiftyRate:fifties/result.trials,highest:top};
 }
 for(const side of [lowBowl,highBowl]) {
  let wickets=0,balls=0,runs=0,threeFors=0;
  for(let i=0;i<result.trials;i++) {
   const innings=skill.innings({bat:skill.sides(opponent),bowl:skill.sides(side),rand:rng(90000+i),engineVersion});
   const row=innings.bowling.find(row=>row.player.key===side.players[bowlingIndex]);
   if(row){wickets+=row.wickets;balls+=row.balls;runs+=row.runs;threeFors+=Number(row.wickets>=3);}
  }
  result.bowling[side.name]={wicketsPer24Balls:24*wickets/balls,economy:6*runs/balls,threeWicketRate:threeFors/result.trials};
 }
 for(let i=0;i<result.matches;i++)if(skill.match({home:strong,away:weak,seed:20000+i,engineVersion}).winner===weak.name)result.underdogWins++;
 assert(result.batting.High.meanRuns>result.batting.Low.meanRuns,'Skill must still matter across many innings');
 assert(result.bowling.HighBowling.wicketsPer24Balls>result.bowling.LowBowling.wicketsPer24Balls);
 assert(result.bowling.HighBowling.economy<result.bowling.LowBowling.economy);
 assert(result.batting.Low.fiftyRate>.05 && result.bowling.LowBowling.threeWicketRate>.01,'Lower-rated players must have credible standout performances');
 assert(result.underdogWins>0 && result.underdogWins<350,'The better team remains favored, without guaranteed wins');
 results[engineVersion]=result;
}
assert(results[SIMULATION_VERSION].underdogWins>results[1].underdogWins*1.4,'Wider form should create measurably more upsets in the fixed sample');
const teams=[strong,weak],season=createSeason(skill,teams,{seed:591});season.playNext();const snapshot=season.state();
assert.equal(snapshot.engineVersion,SIMULATION_VERSION);
const restored=createSeason(skill,teams,{seed:591,restore:snapshot});
while(!season.done)season.playNext();while(!restored.done)restored.playNext();assert.deepEqual(restored.state(),season.state());
const legacy=createSeason(skill,teams,{seed:591,engineVersion:1});legacy.playNext();const old=legacy.state();delete old.engineVersion;
const oldRestored=createSeason(skill,teams,{seed:591,restore:old});
while(!legacy.done)legacy.playNext();while(!oldRestored.done)oldRestored.playNext();assert.deepEqual(oldRestored.state(),legacy.state());
assert.throws(()=>createSeason(skill,teams,{restore:old,engineVersion:2}),/version/);
assert.throws(()=>sim.match({home:fixtures[0].teams[0],away:fixtures[0].teams[1],engineVersion:99}),/version/);
assert.equal(JSON.stringify(data),original,'Simulation must not alter the shared catalog');
const output={form:{minimum,maximum,mean:total/100000},results};
fs.writeFileSync('docs/local-verification/simulation-variety.json',JSON.stringify(output,null,2)+'\n');
console.log(JSON.stringify(output));
console.log('PASS: six immutable legacy replays, centered form, skill ordering, underdog chances and old/new season restoration');
