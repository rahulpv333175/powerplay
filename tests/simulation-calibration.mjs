import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createSim} from '../sim/engine.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const reference=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json','utf8'));
const sim=createSim(data),real=[],simulated=[];
for(const f of reference.fixtures){
  real.push({score:f.actual[0].score,wickets:f.actual[0].wickets,chased:f.chased,phases:f.actual[0].phases});
  for(let i=0;i<5;i++){
    const home={...f.teams[0],toss:'bat'},away={...f.teams[1],toss:'bowl'};
    const match=sim.match({home,away,venue:f.venue,seed:Number(f.id)*7+i});
    const phases=Array.from({length:3},()=>({runs:0,wickets:0,balls:0}));let previousWickets=0;
    for(const over of match.innings[0].byOver){const ph=over.over<=6?0:over.over<=15?1:2;phases[ph].runs+=over.runs;phases[ph].wickets+=over.wickets-previousWickets;previousWickets=over.wickets;}
    simulated.push({phases,score:match.innings[0].score,wickets:match.innings[0].wickets,chased:match.winner===match.innings[1].team});
  }
}
const describe=rows=>{const scores=rows.map(r=>r.score).sort((a,b)=>a-b);return {matches:rows.length,firstInningsMean:rows.reduce((s,r)=>s+r.score,0)/rows.length,firstInningsWickets:rows.reduce((s,r)=>s+r.wickets,0)/rows.length,chaseWinRate:rows.filter(r=>r.chased).length/rows.length,p10:scores[Math.floor(scores.length*.1)],median:scores[Math.floor(scores.length*.5)],p90:scores[Math.floor(scores.length*.9)],phaseRuns:[0,1,2].map(i=>rows.reduce((sum,r)=>sum+r.phases[i].runs,0)/rows.length),phaseWickets:[0,1,2].map(i=>rows.reduce((sum,r)=>sum+r.phases[i].wickets,0)/rows.length)};};
const result={real:describe(real),simulated:describe(simulated)};
const save=process.argv.indexOf('--save');if(save>=0)fs.writeFileSync(process.argv[save+1],JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));

if(process.argv.includes('--check')){assert(real.length>=100);assert(Math.abs(result.simulated.firstInningsMean-result.real.firstInningsMean)<7);assert(Math.abs(result.simulated.firstInningsWickets-result.real.firstInningsWickets)<.6);assert(Math.abs(result.simulated.chaseWinRate-result.real.chaseWinRate)<.08);assert(Math.abs(result.simulated.p10-result.real.p10)<20);assert(Math.abs(result.simulated.p90-result.real.p90)<20);for(let i=0;i<3;i++)assert(Math.abs(result.simulated.phaseRuns[i]-result.real.phaseRuns[i])<9);console.log('PASS: scoring, wickets, chase balance, score spread and phase totals against archive fixtures');}
