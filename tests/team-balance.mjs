import assert from 'node:assert/strict';
import fs from 'node:fs';
import {packs} from '../app/rules.mjs';
const data=JSON.parse(fs.readFileSync('sim/data.json','utf8'));
const all=packs(data.cards);
assert.equal(all.length,166);
for(const p of all){
 assert.equal(new Set(p.cards.map(c=>c.id)).size,p.cards.length,p.id);
 assert.deepEqual(p.cards.map(c=>c.overall),p.cards.map(c=>c.overall).sort((a,b)=>b-a),p.id);
 for(const role of ['batter','bowler'])assert(p.cards.filter(c=>c.role===role&&c.overall>=80).length>=3,`${p.id}: ${role}`);
}
console.log('PASS: all 166 browser packs have six distinct strong options, three per discipline, in descending rating order');
