import assert from 'node:assert/strict';
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
import {AUCTION_SET_DEFINITIONS, preparePool, setCards, setId, setProgress} from '../app/auction-sets.mjs';
import {ALL_PLAYERS_2026,getQuickBid,getNextBid} from '../app/auction-data.js';
import {SEASON_2026} from '../app/auction-2026.mjs';
import {packs,deal,emptyLineup,blockReason} from '../app/rules.mjs';

const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const cards=setCards({...data.cards,...SEASON_2026.cards},ALL_PLAYERS_2026);
const original=structuredClone(SEASON_2026.pool);
const pool=preparePool(original,cards,0,'full_2026');
assert.equal(pool.length,original.length);
assert.deepEqual(original,SEASON_2026.pool,'set preparation must not mutate generated contracts');
const rank=p=>AUCTION_SET_DEFINITIONS.findIndex(s=>s.id===p.set);
assert.deepEqual(pool.map(rank),pool.map(rank).toSorted((a,b)=>a-b));
assert.equal(new Set(pool.map(p=>p.key)).size,pool.length);
assert(pool.some(p=>p.set==='M1'));assert(pool.some(p=>p.set==='M2'));
const rashid=Object.entries(cards).find(([,c])=>c.full==='Rashid Khan'&&c.season===2026);
assert.equal(setId({role:'bowler',uncapped:false,set:'FA1'},rashid[1]),'SP1');
assert.equal(setId({role:'bowler',uncapped:true,set:'FA1'},rashid[1]),'USP1');
assert.equal(setId({role:'batter',isWK:true,uncapped:true}), 'UWK1');
assert.equal(setId({role:'all-rounder',uncapped:false}), 'AL1');
assert.equal(setId({set:'M2',role:'batter'}), 'M2');
assert.equal(setId({set:'Accelerated',role:'batter'}), 'ACC');
assert.equal(setId({set:'unrecognised'}), 'OTHER');
assert.equal(preparePool(pool,cards,3)[0].key,pool[0].key,'an in-flight completed prefix must stay fixed');

const room={mode:'full_2026',phase:'room',pool,lotIndex:0,soldList:[{...pool[0],team:'MI',price:4.2}],unsoldList:[pool[1]]};
const progress=setProgress(room,cards);
const first=progress.find(s=>s.id===pool[0].set);
assert.equal(first.players.find(p=>p.player.key===pool[0].key).status,'sold','sold status wins over current podium');
assert.equal(first.players.find(p=>p.player.key===pool[0].key).sale.price,4.2);
assert.equal(progress.reduce((n,s)=>n+s.total,0),pool.length);
assert.equal(progress.reduce((n,s)=>n+s.sold,0),1);
assert.equal(progress.reduce((n,s)=>n+s.unsold,0),1);

// Match the real server's classification for every modern/legacy identity.
const server=JSON.parse(execFileSync('python',['-c',"import json;from auction_catalog import Catalog;c=Catalog();print(json.dumps({m:c.setup(m)[1] for m in ['retentions_2026','mega_2026','full_2026','legacy']}))"],{encoding:'utf8'}));
for(const [mode,players] of Object.entries(server)) {
  assert.deepEqual(players.map(rank),players.map(rank).toSorted((a,b)=>a-b),mode);
  for(const p of players)assert.equal(setId(p,cards[p.key],mode),p.set,`${mode}: ${p.name}`);
}

for(const current of [.3,.95,1,1.9,2,4.2,4.9,5,18])for(const increment of [.2,.5,1])for(const leading of [false,true]) {
  const minimum=leading?getNextBid(current):current,step=+(getNextBid(current)-current).toFixed(2);
  const amount=getQuickBid(current,current,leading,increment);
  assert(amount>=minimum);assert(Math.abs((amount-minimum)/step-Math.round((amount-minimum)/step))<.0001);
}
assert.equal(getQuickBid(4.2,2,true,.5),4.8,'quick bid must follow the 20 lakh ladder');

const draft=packs(data.cards);
assert(draft.every(p=>p.team&&p.cards.every(c=>Array.isArray(c.styles))));
const available=draft.find(p=>p.cards.some(c=>!blockReason(c,emptyLineup())));
assert.equal(deal([available],[],emptyLineup(),()=>0).id,available.id);
assert.throws(()=>deal([available],[available.id],emptyLineup()),/No remaining squad/);
console.log('PASS: all set order, marquee preservation, role/uncapped/spin classification, sale counts, server parity, bid ladders and valid draft packs');
