import assert from 'node:assert/strict';
import {readEdits,writeEdits} from '../app/edit-drafts.mjs';
import {bidBlockReason} from '../app/action-feedback.mjs';
const storage=new Map();globalThis.localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
writeEdits('room:alice',{plan:['a'],trade:{give:'a',want:'b'}});
assert.deepEqual(readEdits('room:alice'),{plan:['a'],trade:{give:'a',want:'b'}});
assert.equal(readEdits('room:bob'),null);
for(let i=0;i<20;i++)writeEdits(String(i),{plan:[String(i)]});
assert.equal(JSON.parse(storage.get('powerplay-edits-v1')).length,16);
assert.equal(readEdits('room:alice'),null);
storage.set('powerplay-edits-v1','{broken');assert.equal(readEdits('test'),null);
assert.doesNotThrow(()=>writeEdits('test',{plan:[]}));
localStorage.setItem=()=>{throw Error('quota');};assert.doesNotThrow(()=>writeEdits('test',{}));
const room={gavelCount:0,leadingTeam:null,maxOverseas:8},team={code:'A',purse:120,squad:[]},lot={overseas:false};
assert.equal(bidBlockReason(room,team,lot,2),'');
for(const [r,t,l,amount,reason] of [
 [{...room,paused:true},team,lot,2,/paused/],
 [{...room,gavelCount:1},team,lot,2,/closing/],
 [{...room,leadingTeam:'A'},team,lot,2,/highest bid/],
 [room,{...team,purse:1},lot,2,/Insufficient purse/],
 [room,{...team,purse:2},lot,1,/remaining squad/],
 [room,{...team,squad:Array(25).fill({})},lot,2,/full/],
 [room,{...team,squad:Array(8).fill({overseas:true})},{overseas:true},2,/overseas/],
])assert.match(bidBlockReason(r,t,l,amount),reason);
console.log('PASS: private bounded edit recovery, malformed/unavailable storage and precise bid-block reasons');
