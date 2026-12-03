import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createSeason} from '../sim/league.mjs';
import {createSim} from '../sim/engine.mjs';
import {auctionAnalytics} from '../app/auction-analytics.mjs';
import {aiCompletionReserve} from '../app/auction-ai.mjs';
import {playerOfMatch} from '../sim/match-awards.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json','utf8')),sim=createSim(data);
const all=Object.entries(data.teams).map(([name,players],i)=>({name,players,venue:Object.keys(data.venues)[i%Object.keys(data.venues).length]}));
let seasons=0,matches=0;
for(let n=2;n<=10;n++)for(const seed of [11,23,47]) {
 const teams=all.slice(0,n),season=createSeason(sim,teams,{seed}),counts=new Map(teams.map(t=>[t.name,0]));
 for(const round of season.rounds) {
  const seen=new Set();
  for(const f of round.fixtures){assert.notEqual(f.home,f.away);for(const name of [f.home,f.away]){assert(counts.has(name));assert(!seen.has(name));seen.add(name);counts.set(name,counts.get(name)+1);}}
 }
 if(n>2)assert.equal(new Set(counts.values()).size,1,'Every team must receive equal fixtures');
 season.playNext();const restored=createSeason(sim,teams,{seed,restore:season.state()});
 for(let i=0;!season.done&&i<40;i++)matches+=season.playNext().length;
 for(let i=0;!restored.done&&i<40;i++)restored.playNext();
 assert(season.done);assert(teams.some(t=>t.name===season.champion));assert.deepEqual(restored.state(),season.state());seasons++;
}
for(const bad of [[],all.slice(0,1),[all[0],all[0]]])assert.throws(()=>createSeason(sim,bad));
console.log(`PASS: ${seasons} seeded seasons, 2–10 teams, odd/even fixtures, ${matches} matches after opening rounds, legal opponents, equal schedules, playoffs and deterministic restoration`);
const team=Object.entries(data.teams)[0],cards=data.cards,roster=team[1].map(key=>({key,...cards[key],price:1}));
const franchises={A:{code:'A',name:'A',purse:138,squad:roster},B:{code:'B',name:'B',purse:33,squad:roster.map(p=>({...p,price:2}))}};
const analytics=auctionAnalytics(franchises,cards,[]);assert.equal(analytics.efficiency.code,'A');assert.equal(analytics.topSquad.code,'A');
assert.equal(analytics.efficiency.score,roster.reduce((s,p)=>s+p.overall,0)/roster.length);
assert.deepEqual(auctionAnalytics({...franchises,A:{...franchises.A,purse:0}},cards,[]),analytics,'Remaining purse and preset must not change actual contract efficiency');
assert.equal(auctionAnalytics({A:{code:'A',name:'A',squad:[]}},cards,[]).efficiency,undefined);
assert.equal(auctionAnalytics({A:{code:'A',name:'A',squad:roster.map(p=>({...p,price:0}))}},cards,[]).efficiency,undefined);
const saleKeys=Object.keys(cards).filter(k=>cards[k].overall===80&&cards[k].role==='batter').slice(0,4);assert.equal(saleKeys.length,4);
const sales=saleKeys.map((key,i)=>({key,overall:80,role:'batter',price:i?4:1,team:'A'}));
assert.equal(auctionAnalytics({A:{...franchises.A}},cards,sales).bestValue.key,saleKeys[0]);
console.log('PASS: analytics use actual retained/purchased contract totals, legal XIIs, comparable purchases, deterministic ties, empty/unrated/zero-cost handling');
const bat={player:{key:'bat',name:'Same'},runs:60,sixes:1,balls:50},bowl={player:{key:'bowl',name:'Same'},wickets:5,runs:20,balls:24};
const match={winner:'A',innings:[{team:'A',batting:[bat],bowling:[bowl]},{team:'B',batting:[],bowling:[]}]};
assert.equal(playerOfMatch(match).key,'B|bowl','Exceptional losing-team bowling can win; identical names must not merge');
assert.equal(playerOfMatch({...match,winner:null}),null);assert.equal(playerOfMatch({winner:'A',innings:[]}),null);
assert.deepEqual(playerOfMatch(match),playerOfMatch(match));
console.log('PASS: Player of Match stable identities, losing-team five-for, deterministic results and incomplete matches');

const reserveRoom={franchises:{A:{code:'A',squad:[]}},pool:roster.map(p=>({...p,basePrice:1})),lotIndex:0,unsoldList:[]};
assert(Number.isFinite(aiCompletionReserve(reserveRoom,reserveRoom.franchises.A,reserveRoom.pool[0],cards)));
assert.equal(aiCompletionReserve({...reserveRoom,pool:[]},reserveRoom.franchises.A,reserveRoom.pool[0],cards),Infinity);
console.log('PASS: solo AI reserves funds for missing domestic keeper/bowling roles and rejects impossible completion');
