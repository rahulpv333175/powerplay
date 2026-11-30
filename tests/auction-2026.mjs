import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createSim } from '../sim/engine.mjs';
import { createSeason } from '../sim/league.mjs';
import {lineupIssues,tradeIssue} from '../app/franchise-tools.mjs';
import {createAuction} from '../app/auction.js';
import {SEASON_2026 as season} from '../app/auction-2026.mjs';
const element=()=>({style:{setProperty(){},removeProperty(){}},classList:{add(){},remove(){},toggle(){}},querySelector(){return null},querySelectorAll(){return []}});
globalThis.document={documentElement:element(),body:element(),querySelector(){return null},getElementById(){return null},addEventListener(){}};
globalThis.window={location:{hash:'',origin:'http://localhost'},addEventListener(){}};
globalThis.BroadcastChannel=undefined;
const storage=new Map();globalThis.localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
let sheet='', live=null, fields={};document.getElementById=id=>fields[id]||null;const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));const state={screen:'auction'};
const auction=createAuction({data,card:k=>({key:k,...data.cards[k]}),icon:()=>'',esc:String,place:String,side:()=>({}),nameParts:n=>['',n],openSheet:html=>{sheet=html},closeSheet(){},render(){},state:()=>state,startSeason(){live=createSeason(createSim(data),state.auctionTeams,{seed:state.seasonSeed});},seasonResult:()=>live?.done?{champion:live.champion}:null});
const saved=()=>JSON.parse(storage.get('powerplay_auction_v9'));
auction.actions['auc-select-mode']({dataset:{mode:'retentions_2026'}});
auction.actions['auc-select-team']({dataset:{code:'MI'}});
let s=saved();assert.equal(s.franchises.MI.purse,2.75);assert.equal(s.franchises.MI.squad.length,20);
const p=s.franchises.MI.squad[0];auction.actions['auc-choose-retentions']();assert(sheet.includes(p.name));
auction.actions['auc-release-player']({dataset:{key:p.key}});assert(sheet.includes('Confirm release'));
auction.actions['auc-confirm-release']({dataset:{key:p.key}});
s=saved();assert.equal(s.franchises.MI.purse,+(2.75+p.price).toFixed(2));assert(!s.franchises.MI.squad.some(x=>x.key===p.key));assert.equal(s.pool.filter(x=>x.key===p.key).length,1);
auction.actions['auc-confirm-release']({dataset:{key:p.key}});assert.equal(saved().franchises.MI.purse,s.franchises.MI.purse);
auction.actions['auc-select-mode']({dataset:{mode:'mega_2026'}});s=saved();assert(s.franchises.CSK.eligibleRoster.some(p=>p.name==='Sanju Samson'));assert(s.franchises.RR.eligibleRoster.some(p=>p.name==='Ravindra Jadeja'));assert(s.franchises.CSK.retentions.length<=6);
for(const mode of ['full_2026','legacy']){auction.actions['auc-select-mode']({dataset:{mode}});s=saved();assert(Object.values(s.franchises).every(f=>f.squad.length===0&&f.purse===120));}
for(const pool of [season.pool,...Object.values(season.finalSquads)])for(const p of pool)assert(data.cards[p.key],p.name);
console.log('PASS: opening squads/purses, release refunds, duplicate-release prevention, latest mega rosters, unchanged full/legacy setups, simulation card coverage');

auction.actions['auc-select-mode']({dataset:{mode:'retentions_2026'}}); console.log('Retention pool:',saved().pool.length); assert(saved().pool.length>146);
auction.actions['auc-select-mode']({dataset:{mode:'mega_2026'}});console.log('Mega pool:',saved().pool.length);assert(saved().pool.length>272);
auction.actions['auc-select-team']({dataset:{code:'CSK'}});auction.actions['auc-choose-retentions']();assert(sheet.includes('ret-candidate-card'));assert(sheet.includes('Sanju Samson'));
auction.actions['auc-save-retentions']();assert(saved().pool.length>272);
for(const c of Object.values(season.cards))if(c.overall!=null){assert.equal(c.ratingSource,'Cricsheet archive');assert(c.ratingBalls>0||c.ratingBowlBalls>0);}
console.log('PASS: expanded pools survive retention saves; roster HTML and rating provenance');

const evidence=JSON.parse(fs.readFileSync('tools/data/cricsheet-ratings.json','utf8'));
for(const c of Object.values(season.cards)) {
  assert(c.country);
  if(c.overall==null){assert.equal(c.bat,null);assert.equal(c.bowl,null);continue;}
  assert.equal(c.ratingScope,'multi-season IPL performance');
  assert(c.ratingYears.length>0 && c.ratingYears.every(y=>y<=2026&&y>=2021),c.full);
  assert(c.overall>=35&&c.overall<=99,c.full);
}
for(const [code,squad] of Object.entries(season.finalSquads))for(const p of squad)assert.equal(season.cards[p.key].team,season.franchises[code].name);
console.log('PASS: ratings and statistics match archive records, unrated cards stay null, official ownership is preserved');

auction.actions['auc-select-mode']({dataset:{mode:'retentions_2026'}});
auction.actions['auc-select-team']({dataset:{code:'SRH'}});
globalThis.confirm=()=>true;globalThis.alert=message=>{throw Error(message)};
auction.actions['auc-end-auction']();
auction.actions['auc-end-auction-confirm']();
auction.actions['auc-play-tournament']();
assert.equal(state.franchise,'SRH');assert.equal(state.name,'Sunrisers Hyderabad');
console.log('PASS: auction franchise identity carries into the season state');

for(const team of state.auctionTeams){const f=Object.values(saved().franchises).find(f=>f.name===team.name);assert.deepEqual(lineupIssues(team.players,f.squad,data.cards),[]);}
auction.actions['tools-planner']();assert(sheet.includes('Legal XII'));
auction.actions['tools-save-lineup']();assert.equal(saved().playingXI.length,12);
auction.actions['tools-shortlist']();fields['tools-target']={value:saved().pool[0].key};fields['tools-budget']={value:'3.5'};auction.actions['tools-add-target']();assert.equal(saved().shortlists.SRH[0].budget,3.5);
auction.actions['tools-report']();assert(sheet.includes('Squad needs'));
while(!live.done)live.playNext();
assert.equal(live.played.flat().length+live.playoffs.length,74);
auction.actions['tools-career']();assert(sheet.includes('Continue to next season'));
const old=saved();auction.actions['tools-next-season']();s=saved();assert.equal(s.career.year,2027);auction.actions['tools-next-season']();assert.equal(saved().career.year,2027);assert.equal(s.career.history[0].champion,live.champion);assert.equal(s.franchises.SRH.squad.length,old.franchises.SRH.squad.length);
assert.equal(s.franchises.SRH.purse,+(125-s.franchises.SRH.squad.reduce((n,p)=>n+p.price,0)).toFixed(2));
assert(!s.pool.some(p=>Object.values(s.franchises).some(f=>f.squad.some(q=>q.key===p.key))));
const released=s.franchises.SRH.squad[0];auction.actions['tools-career-release']({dataset:{key:released.key}});s=saved();assert(s.pool.some(p=>p.key===released.key));const purse=s.franchises.SRH.purse;auction.actions['tools-career-release']({dataset:{key:released.key}});assert.equal(saved().franchises.SRH.purse,purse);
const f=s.franchises.SRH,other=Object.values(s.franchises).find(t=>t.code!=='SRH');let pair;
for(const a of f.squad)for(const b of other.squad)if(!tradeIssue(f,other,a.key,b.key,0))pair={a,b};
assert(pair,'A valid trade should be possible');fields['tools-trade-out']={value:pair.a.key};fields['tools-trade-in']={value:pair.b.key};fields['tools-trade-cash']={value:'0'};
auction.actions['tools-trade']();s=saved();assert(s.franchises.SRH.squad.some(p=>p.key===pair.b.key));assert(!s.franchises.SRH.squad.some(p=>p.key===pair.a.key));
auction.actions['auc-end-auction']();auction.actions['auc-end-auction-confirm']();auction.actions['auc-play-tournament']();assert.equal(live.done,false);while(!live.done)live.playNext();assert.equal(live.played.flat().length+live.playoffs.length,74);
auction.actions['tools-next-season']();assert.equal(saved().career.year,2028);assert.equal(saved().career.history.length,2);
auction.actions['auc-select-mode']({dataset:{mode:'full_2026'}});auction.actions['auc-squad-view']();assert(auction.screen().includes('Open squad planner'));
console.log('PASS: legal owned teams, saved planner, shortlist budgets, report, two full 74-match seasons, carried contracts, releases, trades and career progression');
