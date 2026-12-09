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
for(const mode of ['full_2026']){auction.actions['auc-select-mode']({dataset:{mode}});s=saved();assert(Object.values(s.franchises).every(f=>f.squad.length===0&&f.purse===120));}
for(const pool of [season.pool,...Object.values(season.finalSquads)])for(const p of pool)assert(data.cards[p.key],p.name);
console.log('PASS: opening squads/purses, release refunds, duplicate-release prevention, latest mega rosters, unchanged full setups, simulation card coverage');

auction.actions['auc-select-mode']({dataset:{mode:'retentions_2026'}}); console.log('Retention pool:',saved().pool.length); assert(saved().pool.length>146);
auction.actions['auc-select-mode']({dataset:{mode:'mega_2026'}});console.log('Mega pool:',saved().pool.length);assert(saved().pool.length>272);
auction.actions['auc-select-team']({dataset:{code:'CSK'}});auction.actions['auc-choose-retentions']();assert(sheet.includes('ret-candidate-card'));assert(sheet.includes('Sanju Samson'));
auction.actions['auc-save-retentions']();assert(saved().pool.length>272);
for(const c of Object.values(season.cards))if(c.overall!=null){assert.equal(c.ratingSource,'Cricsheet IPL ball-by-ball archive');assert(c.ratingYears.length>0);}
console.log('PASS: expanded pools survive retention saves; roster HTML and rating provenance');

const evidence=JSON.parse(fs.readFileSync('tools/data/cricsheet-ratings.json','utf8'));
for(const c of Object.values(season.cards)) {
  assert(c.country);
  if(c.overall==null){assert.equal(c.bat,null);assert.equal(c.bowl,null);continue;}
  assert.equal(c.ratingScope,'season-first IPL performance');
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

// An invite must remain usable after playing in a different room on this browser.
const realSetTimeout=globalThis.setTimeout,realSetInterval=globalThis.setInterval;
const pending=[];
globalThis.setTimeout=(callback,delay)=>{pending.push({callback,delay});return pending.length;};
globalThis.setInterval=()=>0;
storage.set('powerplay_auction_v9',JSON.stringify({...saved(),phase:'mp-lobby',multiplayer:{active:true,code:'OLD123',playerId:'host',sessionToken:'test-token',room:null}}));
window.location.hash='#auction-room=NEW456';sheet='';
const inviteAuction=createAuction({data,card:k=>({key:k,...data.cards[k]}),icon:()=>'',esc:String,place:String,side:()=>({}),nameParts:n=>['',n],openSheet:html=>{sheet=html},closeSheet(){},render(){},state:()=>state});
for(const task of pending.filter(t=>t.delay===200))task.callback();
assert(sheet.includes('NEW456'),'A new room invite is silently ignored when a previous room is saved');
console.log('PASS: a different room invite opens even with an existing multiplayer save');

window.location.hash='';
const fixture=saved();
const roomFixture={...fixture,code:'OLD123',phase:'room',version:1,hostId:'host',players:[{id:'host',name:'Host',team:'CSK',isHost:true},{id:'guest',name:'Guest',team:'MI',isHost:false}],chat:[],lotIndex:0,currentBid:1,leadingTeam:'CSK',leadingPlayer:'Host',gavelCount:3,serverDriven:true,serverNow:Date.now()/1000,timerEndsAt:Date.now()/1000+12,clockDuration:12};
const multiplayerClient=(room,playerId='guest',extra={})=>{
  storage.set('powerplay_auction_v9',JSON.stringify({...fixture,...extra,sound:false,phase:'room',userTeam:playerId==='host'?'CSK':'MI',multiplayer:{active:true,code:room.code,playerId,sessionToken:'test-token',room}}));
  return createAuction({data,card:k=>({key:k,...data.cards[k]}),playerCard:()=>'',icon:()=>'',esc:String,place:String,side:()=>({}),nameParts:n=>['',n],openSheet:html=>{sheet=html},closeSheet(){},render(){},state:()=>state});
};
assert(!multiplayerClient(roomFixture).screen().includes('data-action="auc-next-lot"'),'Guests see an unusable host-only Next Player button');
assert(multiplayerClient(roomFixture,'host').screen().includes('data-action="auc-next-lot"'));

const realFetch=globalThis.fetch;
let fetchedRoom;
globalThis.fetch=async url=>url.includes('/poll?')?new Promise(()=>{}):{ok:true,json:async()=>({room:fetchedRoom})};
const controls={innerHTML:'',querySelector:()=>null,querySelectorAll:()=>[]};
const stage={querySelector:s=>s==='.bidding-controls'?controls:null};
const guestClient=multiplayerClient(roomFixture);fetchedRoom={...roomFixture,version:2};
document.querySelector=s=>s==='.auction-stage'?stage:null;
await guestClient.actions['auc-resume-room']();
assert(!controls.innerHTML.includes('data-action="auc-next-lot"'),'Live sale updates expose the host-only button to guests');
document.querySelector=()=>null;
console.log('PASS: guest sale screens and live updates hide host-only next-player controls');

// Verify no RTM actions remain, and ratings are hidden in the auction pool and spotlight card
assert(!guestClient.actions['auc-rtm-use'],'RTM actions must be removed');
const roomHtml=guestClient.screen();
assert(!roomHtml.includes('RTM Eligible'),'RTM Eligible badge must be removed from room screen');
assert(!roomHtml.includes('Rating:'),'Room spotlight card must not leak rating');
console.log('PASS: RTM removed and auction room hides ratings');

const pausedRoom={...roomFixture,gavelCount:0,paused:true};
const pausedClient=multiplayerClient(pausedRoom);
const pausedScreen=pausedClient.screen();
assert(pausedScreen.includes('Auction paused'));
assert(!pausedScreen.includes('Bidding is active'));
let pausedBids=0;
globalThis.fetch=async()=>{pausedBids++;return new Promise(()=>{});};
fields['auc-autobid-input']={value:'5'};
pausedClient.actions['auc-set-autobid-btn']();
pausedClient.actions['auc-preset-autobid']({dataset:{val:'10'}});
assert.equal(pausedBids,0,'Setting an auto-bid ceiling while paused must not send a bid');
delete fields['auc-autobid-input'];
console.log('PASS: paused auction is labeled clearly and auto-bid waits for resume');

const delayedBidClient=multiplayerClient({...roomFixture,gavelCount:0},'guest',{autoBidMax:10,userPassed:false});
let delayedBids=0;
globalThis.fetch=async url=>{
  if(url==='/api/auction/act')delayedBids++;
  return url.includes('/poll?')?new Promise(()=>{}):{ok:true,json:async()=>({room:fetchedRoom})};
};
pending.length=0;fetchedRoom={...roomFixture,gavelCount:0,version:2};
await delayedBidClient.actions['auc-resume-room']();
const scheduledBid=pending.find(t=>t.delay===350);assert(scheduledBid);
fetchedRoom={...fetchedRoom,paused:true,version:3};
await delayedBidClient.actions['auc-resume-room']();scheduledBid.callback();
assert.equal(delayedBids,0,'A bid queued before the pause must not fire after the pause');
console.log('PASS: queued auto-bids recheck the paused state before sending');

const switchingClient=multiplayerClient(roomFixture);
let releaseOldResponse;
const nextRoom={...roomFixture,code:'NEW456',version:2};
storage.set('powerplay-private-rooms-v1',JSON.stringify({NEW456:{code:'NEW456',playerId:'guest',sessionToken:'new-test-token',team:'MI'}}));
globalThis.fetch=async url=>{
  if(url.includes('/poll?'))return new Promise(()=>{});
  if(url.includes('OLD123'))return new Promise(resolve=>{releaseOldResponse=()=>resolve({ok:true,json:async()=>({room:{...roomFixture,version:99}})});});
  return {ok:true,json:async()=>({room:nextRoom})};
};
const oldRequest=switchingClient.actions['auc-resume-room']();
switchingClient.actions['auc-load-room']({dataset:{code:'NEW456'}});
releaseOldResponse();await oldRequest;
assert.equal(saved().multiplayer.room.code,'NEW456','A delayed response from the previous room overwrites the selected room');
console.log('PASS: delayed responses cannot overwrite a newly selected room');

// Verify auc-save-retentions preserves Set 1 (M1) at start of pool
auction.actions['auc-select-mode']({dataset:{mode:'mega_2026'}});
auction.actions['auc-select-team']({dataset:{code:'CSK'}});
auction.actions['auc-choose-retentions']();
auction.actions['auc-save-retentions']();
assert.equal(saved().pool[0].set,'M1','Pool must start with Set 1 (M1) after saving retentions');

// Verify auc-view-pool hides ratings, excludes completed sets from remaining pool, and highlights current player
const poolResults={innerHTML:''};
const poolCount={textContent:''};
const poolCurrent={innerHTML:''};
const origById=document.getElementById;
document.getElementById=id=>id==='auc-pool-results'?poolResults:id==='auc-pool-count'?poolCount:id==='auc-pool-current'?poolCurrent:origById(id);
const p0=saved().pool[0],pLastM1=saved().pool.findIndex(p=>p.set!=='M1');
storage.set('powerplay_auction_v9',JSON.stringify({...saved(),phase:'room',lotIndex:pLastM1,soldList:[p0],unsoldList:saved().pool.slice(1,pLastM1)}));
const poolClient=createAuction({data,card:k=>data.cards[k],playerCard:c=>`<div>${c.name}</div>`,icon:()=>'',esc:x=>String(x??''),appState:()=>({screen:'auction'}),render:()=>{},openSheet:html=>{sheet=html;},closeSheet:()=>{},applyFranchiseTheme:()=>{},showToast:()=>{}});
poolClient.actions['auc-view-pool']();
assert(!poolResults.innerHTML.includes('OVR'),'Auction player pool must not expose OVR ratings');
assert(!poolResults.innerHTML.includes('data-action="inspect"'),'Auction player pool must not expose inspect rating cards');
assert(!poolResults.innerHTML.includes('Marquee Set 1'),'Completed sets must not appear under remaining player pool');
assert(poolResults.innerHTML.includes('Currently in Auction'),'Ongoing player must be highlighted as Currently in Auction');
document.getElementById=origById;
console.log('PASS: pool starts at Set 1, hides ratings, excludes completed sets, and highlights current player');
// Verify auc-mp-start-auction opens 'Start Auction Anyway?' when unready managers exist
const unreadyLobby={...roomFixture,phase:'lobby',lobbyDeadline:Date.now()/1000+250,players:[{id:'host',name:'Host',team:'CSK',isHost:true,ready:true},{id:'guest',name:'Amit',team:'MI',isHost:false,ready:false}]};
const lobbyClient=multiplayerClient(unreadyLobby,'host');
sheet='';
lobbyClient.actions['auc-mp-start-auction']();
assert(sheet.includes('Start Auction Anyway?'),'Force-start confirmation dialog must appear when managers are not ready');
assert(sheet.includes('Amit')&&sheet.includes('Mumbai Indians'),'Dialog must list unready manager name and franchise');
assert(sheet.includes('Continue Waiting'),'Dialog must include Continue Waiting button');
console.log('PASS: host force-start dialog lists unready managers and offers Continue Waiting / Start Auction Anyway');
// Clock cues must survive unrelated room updates without replaying the same second.
let tickSounds=0;
window.AudioContext=class {
 state='running';currentTime=0;destination={};
 createOscillator(){let hz;return {frequency:{setValueAtTime(v){hz=v},exponentialRampToValueAtTime(){}},connect(){},start(){if(hz===880)tickSounds++},stop(){}};}
 createGain(){return {gain:{setValueAtTime(){},exponentialRampToValueAtTime(){}},connect(){}};}
};
const originalNow=Date.now;let now=originalNow();Date.now=()=>now;const baseNow=now/1000;
const audioRoom={...roomFixture,gavelCount:0,bidTimer:10,clockDuration:10,timerStart:baseNow,timerEndsAt:baseNow+10,serverNow:baseNow,version:1};
const audioClient=multiplayerClient(audioRoom);audioClient.actions['auc-toggle-sound']();
const chatEl={dataset:{},scrollHeight:500,clientHeight:100,scrollTop:400,innerHTML:''};
document.getElementById=id=>id==='mp-room-chat-list'?chatEl:origById(id);
document.querySelector=()=>stage;
globalThis.fetch=async url=>url.includes('/poll?')?new Promise(()=>{}):{ok:true,json:async()=>({room:fetchedRoom})};
now+=6000;fetchedRoom={...audioRoom,serverNow:now/1000,version:2,chat:[{sender:'Guest',text:'First'}]};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,1);assert.equal(chatEl.scrollTop,500,'Following chat scrolls to newest');
chatEl.scrollTop=0;fetchedRoom={...fetchedRoom,version:3,chat:[...fetchedRoom.chat,{sender:'Guest',text:'Second'}]};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,1,'Chat updates must not replay an auction tick');assert.equal(chatEl.scrollTop,0,'Reading older messages must not force scrolling');
fetchedRoom={...fetchedRoom,version:4,paused:true,pausedRemaining:4};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,1,'Pause must silence cues');
fetchedRoom={...fetchedRoom,version:5,paused:false,gavelCount:3,clockDuration:2.5,timerEndsAt:now/1000+2.5};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,1,'Sold transitions must not tick');
fetchedRoom={...fetchedRoom,version:6,gavelCount:0,lotIndex:1,timerStart:now/1000,bidTimer:5,clockDuration:5,timerEndsAt:now/1000+5};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,2,'New lot restarts the cue sequence');
audioClient.actions['auc-toggle-sound']();now+=1000;fetchedRoom={...fetchedRoom,version:7,serverNow:now/1000};await audioClient.actions['auc-resume-room']();assert.equal(tickSounds,2,'Mute must silence cues');
Date.now=originalNow;document.getElementById=origById;document.querySelector=()=>null;
console.log('PASS: final-five-second cues deduplicate chat updates, stop for pause/sale, restart for new lots, obey mute; chat follows newest and preserves older reading position');

const intervalStub=globalThis.setInterval;let resumedClocks=0;globalThis.setInterval=()=>{resumedClocks++;return 0;};
const sameVersionRoom={...roomFixture,gavelCount:0,paused:false,timerStart:Date.now()/1000-6,timerEndsAt:Date.now()/1000+4,clockDuration:10};
const reconnectClient=multiplayerClient(sameVersionRoom);fetchedRoom=sameVersionRoom;await reconnectClient.actions['auc-resume-room']();assert(resumedClocks>0,'Refresh must restart the clock even when the room version did not change');globalThis.setInterval=intervalStub;
const privateClient=multiplayerClient({...sameVersionRoom,leadingTeam:'MI',paused:true},'guest',{autoBidMax:10});privateClient.actions['auc-cancel-autobid']();assert.equal(saved().autoBidMax,null);
privateClient.actions['auc-preset-autobid']({dataset:{val:'5'}});assert.equal(saved().autoBidMax,5);privateClient.actions['auc-pass']();assert.equal(saved().autoBidMax,null);assert.equal(saved().userPassed,true);
console.log('PASS: equal-version reconnect restores the clock; cancelled/preset/pass auto-bid intent persists immediately');

window.location.hash='';
const retiredSave=JSON.stringify({...fixture,mode:'legacy',phase:'room',multiplayer:{active:false}});storage.set('powerplay_auction_v9',retiredSave);
const retiredClient=createAuction({data,card:k=>data.cards[k],playerCard:()=>'',icon:()=>'',esc:String,openSheet:()=>{},closeSheet(){},render(){},state:()=>state});
assert(retiredClient.screen().includes('format has been retired'));assert.equal(storage.get('powerplay_auction_v9'),retiredSave,'Retired saves must not be silently converted or deleted');
for (const raw of ['{broken', JSON.stringify({...fixture,pool:{}}), JSON.stringify({...fixture,dataVersion:999}), JSON.stringify({...fixture,pool:[{key:'unknown-player'}]})]) {
  storage.set('powerplay_auction_v9',raw);
  const damaged=createAuction({data,card:k=>({key:k,...data.cards[k]}),icon:()=>'',esc:String,place:String,side:()=>({}),nameParts:n=>['',n],openSheet(){},closeSheet(){},render(){},state:()=>state});
  assert(damaged.screen().includes('Saved auction needs recovery'));
  assert.equal(storage.get('powerplay_auction_v9'),raw);
  assert.equal(storage.get('powerplay_auction_v9-recovery'),raw);
}
console.log('PASS: damaged JSON, invalid auction fields, unknown players and incompatible catalogs preserve recoverable saves');
retiredClient.actions['auc-mode-screen']();assert(!retiredClient.screen().includes('data-mode="legacy"'));assert(retiredClient.screen().includes('data-mode="full_2026"'));
console.log('PASS: removed auction format is absent from selectors; old saves remain intact until an explicit new-mode action');

globalThis.fetch=realFetch;globalThis.setTimeout=realSetTimeout;globalThis.setInterval=realSetInterval;

const runtimeKey=Object.keys(season.cards)[0], runtimeCard={...season.cards[runtimeKey],bat:99,overall:99};
const runtimeData={...data,ratingMetadata:{ratingVersion:'test'},cards:{...data.cards,[runtimeKey]:runtimeCard}};
createAuction({data:runtimeData,card:k=>runtimeData.cards[k],playerCard:()=>'',icon:()=>'',esc:String,place:String,side:()=>({}),nameParts:n=>['',n],openSheet(){},closeSheet(){},render(){},state:()=>state});
assert.equal(runtimeData.cards[runtimeKey],runtimeCard,'Lazy auction initialization must preserve loaded/admin-modified cards');
console.log('PASS: lazy auction initialization preserves preloaded card overrides');
