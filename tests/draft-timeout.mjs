import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {openSlots,preferredSlot,slotDrop,emptyLineup} from '../app/rules.mjs';
const source=fs.readFileSync('app/app.js','utf8');
const section=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)));
const cards={top:{key:'top',id:'top',role:'batter',overall:95,bat:95,bowl:null,spots:[3],nat:[3],wk:true},other:{key:'other',id:'other',role:'batter',overall:85,bat:85,bowl:null,spots:[2],nat:[2],wk:true}};
let now=1000,renders=0;
const clock={textContent:'',classList:{toggle(){}}};
const ctx=vm.createContext({state:{screen:'draft',picks:[],slots:emptyLineup(),pack:'one',used:['one'],rerolls:3,draftDeadline:1000,draftPick:0},appReady:true,Date:{now:()=>now},allPacks:[{id:'one',cards:[cards.top,cards.other]},{id:'two',cards:[cards.other]}],
 document:{getElementById:()=>clock,addEventListener(){}},addEventListener(){},setInterval(){},setTimeout(){},render(){renders++;},closeSheet(){},club:{team:'Test',venue:'Ground'},SQUAD:12,card:k=>cards[k],openSlots,preferredSlot,emptyLineup,
 deal:()=>({id:'two'}),lineup:()=>ctx.state.slots.map(k=>k?cards[k]:null)});
vm.runInContext(section('const actions = {','// The squad on offer')+section('// A persisted deadline','// cards lean towards the pointer'),ctx);
now=999;vm.runInContext('draftTick()',ctx);assert.equal(ctx.state.picks.length,0);assert.equal(clock.textContent,'0:01');
now=1000;vm.runInContext('draftTick()',ctx);assert.deepEqual([...ctx.state.picks],['top']);assert.equal(ctx.state.slots[2],'top');assert.equal(ctx.state.draftDeadline,121000);
vm.runInContext('draftTick()',ctx);assert.equal(ctx.state.picks.length,1,'Same deadline must not pick twice');
now=2000;vm.runInContext('actions.reroll()',ctx);assert.equal(ctx.state.draftDeadline,121000,'Reroll keeps the original deadline');
ctx.state.screen='home';now=122000;vm.runInContext('draftTick()',ctx);assert.equal(ctx.state.picks.length,1);
ctx.state.screen='draft';vm.runInContext('actions.pick({dataset:{key:"other",slot:"0"}})',ctx);assert.equal(ctx.state.picks.length,2,'An expired manual click processes exactly one timeout');
assert.equal(preferredSlot(cards.top,[0,2,3,11]),2);
assert.equal(preferredSlot(cards.top,[0,3,11]),3);
assert.equal(preferredSlot(cards.top,[11]),11);
assert.equal(slotDrop(cards.top,2),0);
console.log('PASS: solo countdown, preferred highest-rated pick, one pick per deadline, reroll persistence, suspended-view return and late manual click');
