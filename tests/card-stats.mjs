import assert from 'node:assert/strict';
import fs from 'node:fs';
import {cardMetrics,cardStatRows,cricketOvers,cardStatsLabel} from '../app/card-stats.mjs';
import {SEASON_2026} from '../app/auction-2026.mjs';
const source=JSON.parse(fs.readFileSync('tools/data/cricsheet-card-stats.json','utf8'));
const sim=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const fields=['runs','balls','outs','wkts','bowl_balls','conceded','matches','innings','bowl_innings','fours','sixes'];
let count=0;
for(const c of [...Object.values(sim.cards),...Object.values(SEASON_2026.cards)]){
 const pid=source.careers[c.id]?c.id:source.aliases[c.name];
 const record=source.seasons[`${pid}:${c.season}`];
 for(const f of fields)assert.equal(c[f],record?.[f]??0,`${c.full} ${c.season} ${f}`);
 assert.equal(c.statsScope,`IPL ${c.season}`);
 const available=!!record?.matches, rate=(n,d)=>available&&d>0?(n/d).toFixed(2):'–';
 const expected={runs:available?record.runs:'–',wickets:available?record.wkts:'–',average:rate(record?.runs,record?.outs),strikeRate:rate(100*record?.runs,record?.balls),economy:rate(6*record?.conceded,record?.bowl_balls),bowlingAverage:rate(record?.conceded,record?.wkts),bowlingStrikeRate:rate(record?.bowl_balls,record?.wkts),overs:available&&record?.bowl_balls?`${Math.floor(record.bowl_balls/6)}.${record.bowl_balls%6}`:'–'};
 assert.deepEqual(cardMetrics(c),expected,`${c.full} ${c.season}: all displayed metrics`);
 const rows=c.role==='all-rounder'?[['Runs',expected.runs],['SR',expected.strikeRate],['Wkts',expected.wickets],['Econ',expected.economy]]:c.role==='bowler'?[['Wkts',expected.wickets],['Econ',expected.economy],['Avg',expected.bowlingAverage]]:[['Runs',expected.runs],['Avg',expected.average],['SR',expected.strikeRate]];
 assert.deepEqual(cardStatRows(c),rows,`${c.full} ${c.season}: displayed card rows`);count++;
}
const kohli=Object.values(sim.cards).find(c=>c.full==='Virat Kohli'&&c.season===2016);
const kumble=Object.values(sim.cards).find(c=>c.full==='Anil Kumble'&&c.season===2008);assert.equal(kumble.wkts,7);assert.equal(kumble.runs,13);
assert.equal(kohli.runs,973);assert.equal(kohli.balls,640);assert.equal(cardMetrics(kohli).strikeRate,'152.03');assert.equal(cardMetrics(kohli).average,'81.08');
assert.equal(cricketOvers(71),'11.5');assert.equal(cricketOvers(120),'20.0');
const verified={season:2026,statsSource:'Supplied Cricsheet archive',statsScope:'IPL 2026',statsAvailable:true};
assert.equal(cardMetrics({...verified,runs:6,balls:1,outs:0,wkts:0,bowl_balls:1,conceded:1}).economy,'6.00');
assert.equal(cardMetrics({runs:6,balls:1,outs:0}).average,'–');
assert.equal(cardMetrics({statsAvailable:false}).runs,'–');assert(cardStatsLabel({...verified,statsAvailable:false}).includes('No 2026'));
assert.equal(cardMetrics({runs:2104,balls:1258,outs:50,season:2026}).runs,'–');
assert.equal(cardMetrics({...verified,statsScope:'IPL career',runs:2104}).runs,'–');
for(const [name,runs] of [['Heinrich Klaasen',624],['Sai Sudharsan',722],['Vaibhav Sooryavanshi',776]]){const c=Object.values(SEASON_2026.cards).find(c=>c.full===name);assert.equal(cardMetrics(c).runs,runs);}
console.log(`PASS: audited all ${count} historical/modern cards against seasonal records, known 2016 Kohli totals, cricket overs, zero denominators and missing-data labels`);
