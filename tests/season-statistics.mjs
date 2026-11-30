import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createSim} from '../sim/engine.mjs';
import {createSeason} from '../sim/league.mjs';
import {renderSeasonStatistics,statisticRows,STATISTIC_TABLES} from '../app/season-statistics.mjs';
const player=(key,name)=>({key,name,full:name,season:2026});
const shared=player('shared','Same player'),other=player('other','Other player');
const fake={match(){return {winner:'A',innings:[
  {team:'A',score:100,balls:60,wickets:1,batting:[{player:shared,runs:60,balls:30,fours:6,sixes:4,out:null},{player:other,runs:40,balls:30,fours:4,sixes:2,out:'bowled'}],bowling:[{player:shared,balls:60,runs:100,wickets:1}]},
  {team:'B',score:80,balls:60,wickets:1,batting:[{player:shared,runs:20,balls:10,fours:2,sixes:1,out:'bowled'},{player:other,runs:60,balls:50,fours:4,sixes:2,out:null}],bowling:[{player:shared,balls:60,runs:80,wickets:1}]}
]};}};
const teams=[{name:'A',venue:'x'},{name:'B',venue:'x'}],s=createSeason(fake,teams);
while(!s.done)s.playNext();
const stats=s.statistics();assert.equal(stats.batting.length,4);assert.equal(stats.bowling.length,2);
const a=stats.batting.find(r=>r.team==='A'&&r.key==='shared'),b=stats.batting.find(r=>r.team==='B'&&r.key==='shared');
assert.equal(a.runs,180);assert.equal(b.runs,60);assert.equal(a.innings,3);assert.equal(a.notOuts,3);assert.equal(a.average,null);assert.equal(b.average,20);assert.equal(a.fours,18);assert.equal(a.sixes,12);assert.equal(a.fifties,3);assert.equal(a.highest,60);assert(a.highestNotOut);assert.equal(a.strikeRate,200);
const bowler=stats.bowling.find(r=>r.team==='A');assert.equal(bowler.wickets,3);assert.equal(bowler.economy,8);assert.equal(bowler.average,80);assert.equal(bowler.strikeRate,60);assert.equal(bowler.bestWickets,1);assert.equal(bowler.bestRuns,80);
assert.deepEqual(createSeason(fake,teams,{restore:s.state()}).statistics(),stats,'Expanded tallies survive snapshots');
const legacy={...s.state(),bat:[['old',{name:'Old',team:'A',runs:30,balls:20}]],bowl:[]};
assert.equal(createSeason(fake,teams,{restore:legacy}).statistics().batting[0].average,null,'Legacy missing dismissals must not invent an average');
const many={batting:[],bowling:[]};
for(let i=0;i<15;i++){
  many.batting.push({key:'b'+i,name:'Batter '+i,team:'A',season:2026,runs:300-i,balls:100,innings:5,outs:3,average:100-i,strikeRate:300-i,sixes:30-i,fours:40-i,highest:100-i,highestNotOut:i===0,complete:true});
  many.bowling.push({key:'w'+i,name:'Bowler '+i,team:'B',wickets:20-i,runs:100+i,balls:120,economy:5+i/20,bestWickets:4,bestRuns:20,innings:5,complete:true});
}
many.batting.push({name:'Tiny sample',team:'A',runs:6,balls:1,outs:0,strikeRate:600,average:null,complete:true});
many.bowling.push({name:'Tiny sample',team:'B',wickets:1,balls:6,economy:0});
assert.equal(statisticRows(many,'strike-rate')[0].name,'Batter 0');assert.equal(statisticRows(many,'economy')[0].name,'Bowler 0');assert.equal(statisticRows(many,'average').length,15);
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const rows=(html,key)=>html.match(new RegExp(`<table id="statistics-${key}-table">([\\s\\S]*?)</table>`))[1].match(/<tr class=/g)?.length||0;
const options={esc,badge:()=>'',me:'A'},collapsed=renderSeasonStatistics(many,options),expanded=renderSeasonStatistics(many,{...options,expanded:{runs:true}});
for(const t of STATISTIC_TABLES)assert.equal(rows(collapsed,t.id),5,t.title);
assert.equal(rows(expanded,'runs'),10);assert.equal(rows(expanded,'wickets'),5);assert(expanded.includes('Show top five for Most runs'));assert(collapsed.includes('aria-expanded="false"'));assert(expanded.includes('100*'));
assert(renderSeasonStatistics({batting:[],bowling:[]},options).includes('Play matches to build this table.'));
console.log('PASS: per-team season totals, not-outs, averages, boundaries, best figures, snapshots, qualification thresholds and independent five/ten-row tables');

const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const seasonTeams=Object.entries(data.teams).slice(0,4).map(([name,players])=>({name,players,venue:Object.values(data.venues).find(v=>v.home===name).name}));
const actualSeason=createSeason(createSim(data),seasonTeams,{seed:7654});while(!actualSeason.done)actualSeason.playNext();
const scorecards=[...actualSeason.played.flat(),...actualSeason.playoffs];
for(const r of actualSeason.statistics().batting){
 const appearances=scorecards.flatMap(m=>m.innings.filter(i=>i.team===r.team).flatMap(i=>i.batting.filter(x=>x.player.key===r.key)));
 for(const field of ['runs','balls','fours','sixes'])assert.equal(r[field],appearances.reduce((sum,x)=>sum+x[field],0));
 assert.equal(r.innings,appearances.length);assert.equal(r.outs,appearances.filter(x=>x.out).length);assert.equal(r.highest,Math.max(...appearances.map(x=>x.runs)));
}
for(const r of actualSeason.statistics().bowling){
 const appearances=scorecards.flatMap(m=>m.innings.flatMap((i,n)=>m.innings[1-n].team===r.team?i.bowling.filter(x=>x.player.key===r.key):[]));
 for(const field of ['runs','balls','wickets'])assert.equal(r[field],appearances.reduce((sum,x)=>sum+x[field],0));
 const best=[...appearances].sort((a,b)=>b.wickets-a.wickets||a.runs-b.runs)[0];assert.equal(r.bestWickets,best.wickets);assert.equal(r.bestRuns,best.runs);
}
console.log('PASS: every season statistic reconciles with all league and playoff scorecards');
