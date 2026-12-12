import assert from 'node:assert/strict';
import fs from 'node:fs';
import {spawnSync} from 'node:child_process';
import {createSeason} from '../sim/league.mjs';
import { ratingAt, shifts, slotCost, slotDrop, slotsFor, openSlots, blockReason, emptyLineup } from '../app/rules.mjs';
import { createSim } from '../sim/engine.mjs';

const batter={key:'flex',id:'flex',role:'batter',overall:89,bat:92,bowl:70,spots:[3],nat:[3]};
assert.deepEqual(slotsFor(batter),[0,1,2,3,4,11]);
assert.equal(slotCost(batter,2),0);assert.equal(slotDrop(batter,2),0);assert.equal(ratingAt(batter,2),89);
assert.equal(slotCost(batter,3),1);assert.equal(slotDrop(batter,3),2);assert.equal(ratingAt(batter,3),87);
assert.equal(slotCost(batter,0),1);assert.equal(slotDrop(batter,0),3);
assert.equal(slotDrop(batter,4),7);assert.equal(slotCost(batter,5),null);
assert.equal(slotDrop(batter,11),0);
const lineup=Array(12).fill(null);lineup[3]=batter;assert.deepEqual(shifts(lineup),{flex:2});
const bowler={...batter,key:'bowler',id:'bowler',role:'bowler',bowl:91,bowl_balls:300};
assert.deepEqual(slotsFor(bowler),[7,8,9,10,11]);assert.equal(slotDrop(bowler,7),0);assert.equal(slotCost(bowler,0),null);

const data=JSON.parse(fs.readFileSync('sim/data.json','utf8')),team=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json','utf8')).fixtures[0].teams[0];
const sim=createSim(data),before=sim.sides(team,2),key=team.players[0],after=sim.sides({...team,shift:{[key]:7}},2);
const get=(side,k)=>[...side.batting,...side.bowling].find(p=>p.key===k);
assert(get(after,key).rm<get(before,key).rm,'Out-of-position shift must reach batting effectiveness');
assert.equal(get(after,key).em,get(before,key).em,'Batting position must not reduce bowling economy skill');
assert.equal(data.cards[key].rm,get(before,key).rm,'A lineup penalty must not mutate the player card');
console.log('PASS: flexible positions, suitability costs, boundaries, batting-only simulation effect and immutable cards');

for (const name of ['Matt Henry','Swapnil Singh']) {
 const entry=Object.entries(data.cards).find(([key,c])=>c.full===name&&c.season===2017);
 assert(entry, name);const card={key:entry[0],...entry[1]};
 assert.equal(blockReason(card,emptyLineup()),null, `${name} must be pickable first`);
 assert(openSlots(card,emptyLineup()).includes(7));
}

// Authoritative multiplayer must derive exactly the same shifts as solo.
const fixtures=JSON.parse(fs.readFileSync('tools/data/simulation-fixtures.json','utf8')).fixtures;
const teams=fixtures[0].teams.map(t=>({...t,away:{players:[...t.players].reverse()}}));
const prepared=teams.map(t=>({...t,shift:shifts(t.players.map(key=>({key,...data.cards[key]}))),away:{...t.away,shift:shifts(t.away.players.map(key=>({key,...data.cards[key]})))}}));
for(const engineVersion of [1,2,3]) {
 const expected=createSeason(sim,prepared,{seed:193,engineVersion});const matches=expected.playNext();
 const process=spawnSync('node',['tools/online_sim.mjs'],{input:JSON.stringify({teams,seed:193,action:'play',engineVersion}),encoding:'utf8'});
 assert.equal(process.status,0,process.stderr);assert.deepEqual(JSON.parse(process.stdout).last,matches);
}
console.log('PASS: authoritative multiplayer uses the same home/away positional penalties as solo');
