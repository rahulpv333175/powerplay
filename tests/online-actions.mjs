import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {randomUUID} from 'node:crypto';

const source = fs.readFileSync('app/online.js', 'utf8');
const requests = [], timers = new Set();
let resolve;
const context = vm.createContext({
  room: {version: 7}, connection: '', error: '', crypto: {randomUUID}, AbortController, TypeError,
  o: () => ({code: 'ROOM', token: 'private'}), st: () => ({screen: 'online'}), render() {},
  setTimeout(fn) { timers.add(fn); return fn; }, clearTimeout(fn) { timers.delete(fn); },
  post: async (path, body) => { requests.push(structuredClone(body)); if (requests.length === 1) throw new TypeError('response lost'); return new Promise(r => {resolve = r;}); },
  update() {}, connect() {context.connection = 'Syncing room…';},
});
vm.runInContext(source.slice(source.indexOf('  const pendingActions'), source.indexOf('  function connect()')), context);
const first = vm.runInContext('act({type:"reroll"})', context);
await new Promise(r => setImmediate(r));
assert.equal(await vm.runInContext('act({type:"reroll"})', context), false);
assert.equal(requests.length, 2);
assert.deepEqual(requests[0], requests[1], 'A lost response must retry the exact same reference and version');
resolve({ok: true}); assert.equal((await first).ok, true); assert.equal(timers.size, 0);
context.connection = 'Reconnecting';
assert.equal(await vm.runInContext('act({type:"reroll"})', context), false);
assert.equal(requests.length, 2, 'Disconnected controls must not submit actions');
context.connection = '';
context.post = async () => {throw new Error('Rejected');};
assert.equal(await vm.runInContext('act({type:"reroll"})', context), false);
assert.equal(timers.size, 0);
assert.equal(vm.runInContext('pendingActions.size', context), 0);
context.connection = '';
context.crypto = {getRandomValues: values => values.fill(3)};
context.post = async (path, body) => {assert.match(body.requestId, /^[0-9a-f]{32}$/);return {ok: true};};
assert.equal((await vm.runInContext('act({type:"ready"})', context)).ok, true, 'LAN HTTP browsers without randomUUID must still submit actions');
context.room.draft = {error: 'No legal player remains. The host can close this room.'};
context.error = 'Another warning';context.icon = () => '';context.esc = String;
const banner = source.indexOf('  const banner =');
vm.runInContext(source.slice(banner, source.indexOf('\n', banner)), context);
assert.match(vm.runInContext('banner()', context), /host can close/);
assert(!vm.runInContext('banner()', context).includes('Another warning'), 'Draft recovery must show one clear warning');
console.log('PASS: lost-response replay, rapid taps, reconnect gate, rejection cleanup and bounded request timers');
