import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {validSavedGame, readPlayback, writePlayback} from '../app/saved-game.mjs';
const data = {cards: {one: {}, alias: {}}, teams: {Opponent: []}}, allPacks = [{id: 'pack'}];
const save = {screen: 'draft', picks: ['one'], slots: ['one', ...Array(11).fill(null)], used: ['pack'], pack: 'pack', rerolls: 3};
assert(validSavedGame(save, data, allPacks), 'Unversioned older saves remain compatible');
for(const engineVersion of [1,2,3])assert(validSavedGame({...save,engineVersion},data,allPacks));
for(const engineVersion of [0,4,'2'])assert.equal(validSavedGame({...save,engineVersion},data,allPacks),false);
assert(validSavedGame({...save, picks: ['alias'], slots: ['alias', ...Array(11).fill(null)]}, data, allPacks));
for (const bad of [null, [], {}, {...save, saveVersion: 2}, {...save, picks: ['missing']}, {...save, slots: []}, {...save, rerolls: -1}, {...save, used: ['missing']}, {...save, screen: 'season', played: Infinity}]) {
  assert.equal(validSavedGame(bad, data, allPacks), false);
}
const source = fs.readFileSync('app/app.js', 'utf8');
const storage = new Map(), context = vm.createContext({SAVE: 'save', localStorage: {getItem: k => storage.get(k), setItem: (k,v) => storage.set(k,v)}, validSavedGame, data, allPacks});
vm.runInContext(source.slice(source.indexOf("let saveIssue ="), source.indexOf('const card = key')), context);
for (const raw of ['{broken', JSON.stringify({...save, picks: ['missing']})]) {
  storage.set('save', raw);
  assert.equal(vm.runInContext('load()', context), null);
  assert.equal(storage.get('save'), raw); assert.equal(storage.get('save-recovery'), raw);
}
storage.set('save','{new-broken');
context.localStorage.setItem = () => {throw Error('quota');};
vm.runInContext('load()', context);
assert.equal(vm.runInContext('savePreserved', context), false, 'A failed backup must block overwriting the original');
let downloaded;
Object.assign(context,{Blob:class {constructor(parts){this.parts=parts;}},URL:{createObjectURL(blob){downloaded=blob.parts[0];return 'blob:test';},revokeObjectURL(){}},document:{createElement:()=>({click(){}})},setTimeout(){}});
const download=source.indexOf("  'download-save'()");
vm.runInContext('const recoveryActions={'+source.slice(download,source.indexOf('  home()',download))+'};recoveryActions["download-save"]();',context);
assert.equal(downloaded,'{new-broken','A failed backup must download the current damaged save, not an older recovery copy');
storage.set('save', JSON.stringify(save));
assert.equal(vm.runInContext('load().pack', context), 'pack');
console.log('PASS: older saves, aliases, invalid versions/fields/players, malformed JSON and backup quota failure');
const checkpoints=new Map(), checkpointStorage={getItem:key=>checkpoints.get(key)||null,setItem:(key,value)=>checkpoints.set(key,value)};
checkpoints.set('powerplay-playback-v1',JSON.stringify({key:'legacy',index:3,completed:false}));
assert.equal(readPlayback(checkpointStorage,'legacy',10).index,3);
for(let i=0;i<40;i++)writePlayback(checkpointStorage,{key:String(i),index:i,completed:i===39});
assert.equal(JSON.parse(checkpoints.get('powerplay-playback-v2')).length,32);
assert.equal(readPlayback(checkpointStorage,'0',100),null);
assert.equal(readPlayback(checkpointStorage,'10',100).index,10);
writePlayback(checkpointStorage,{key:'39',index:4,completed:false});
assert.equal(readPlayback(checkpointStorage,'39',100).seen,true,'Rewatching must retain the celebration receipt');
writePlayback(checkpointStorage,{key:'completed-legacy',index:2,completed:false,seen:true});
assert.equal(readPlayback(checkpointStorage,'completed-legacy',10).seen,true,'Migrated completion receipts must remain set during a rewatch');
assert.equal(readPlayback(checkpointStorage,'39',2),null);
assert.doesNotThrow(()=>writePlayback({getItem(){throw Error('unavailable');}},{key:'test',index:0}));
console.log('PASS: bounded per-match checkpoints, legacy migration, position validation, completion receipts and unavailable storage');
