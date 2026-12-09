import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

// Exercise the real action/render/save code without loading the browser or game data.
const source=fs.readFileSync(new URL('../app/app.js',import.meta.url),'utf8');
const section=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
const storage=new Map(),match={home:'My XI',away:'Other XI'};
const classList={toggle(){}};
const document={body:{classList},querySelector:()=>null,querySelectorAll:()=>[]};
const context=vm.createContext({
  document,localStorage:{setItem:(key,value)=>storage.set(key,value)},
  $app:{classList,querySelector:()=>null,querySelectorAll:()=>[],innerHTML:''},$where:{textContent:''},
  state:{screen:'season',name:'My XI',played:0,logged:false},
  live:{done:false,champion:'My XI',playNext(){this.done=true;return [match];},standings:()=>[{team:'My XI'}]},
  screens:{match:()=>'',season:()=>''},online:{active:false,where:''},auction:null,admin:null,
  SAVE:'powerplay-game-v2',KEEP:'floodlit-v3',BRAND:'Powerplay',savePreserved:true,storageWarning:false,savePlayback(){},
  cabinet:()=>JSON.parse(storage.get('floodlit-v3-cabinet')??'{}'),
  load:()=>JSON.parse(storage.get('powerplay-game-v2')),
  applyFranchiseTheme(){},franchiseCode:()=>null,rememberedFranchise:()=>null,
  clearInterval(){},playback(){},alive:()=>true,isMine:()=>true,
  ensureAuction:()=>Promise.resolve({actions:{auction(){}}}),auctionLoadError:"",buildSeason(){},ticker:null,shown:'',shownPack:null,
});
vm.runInContext(section('function playOne() {','const actions = {')+
  section('const actions = {','// The squad on offer')+
  section('function render() {','document.addEventListener("click"'),context);
vm.runInContext('render(); actions.play(); render();',context);
const saved=JSON.parse(storage.get('powerplay-game-v2')??'null');
assert(saved,'A watched match must save the newly completed round');
assert.equal(saved.played,1);
assert.equal(saved.logged,true,'A completed season must remember that the trophy cabinet was counted');
assert.equal(saved.watch,null,'Full scorecards are still reconstructed from the season seed');
vm.runInContext('actions.resume(); actions.quick();',context);
assert.equal(vm.runInContext('state.screen',context),'season');
assert.equal(JSON.parse(storage.get('floodlit-v3-cabinet')).seasons,1,'Reloading a watched final must not count the season twice');
assert.equal(JSON.parse(storage.get('floodlit-v3-cabinet')).titles,1);
console.log('PASS: watched matches persist progress and final-season awards survive refresh without duplicate trophies');

let calls=0;
const neutral={home:'Other XI',away:'Third XI'};
context.state={screen:'season',name:'My XI',played:0,logged:false};
context.alive=()=>false;context.isMine=()=>false;
context.live={done:false,playNext(){calls++;this.done=calls===4;return [neutral];},standings:()=>[{team:'Other XI'},{team:'My XI'}]};
vm.runInContext('actions.play();',context);
assert.equal(calls,1,'Elimination must not silently simulate the remaining rounds');
assert.equal(context.state.played,1);
assert.equal(context.state.screen,'match','A manager can watch the next fixture even after elimination or during a bye');
assert.equal(context.state.watch,neutral);
console.log('PASS: elimination never auto-skips rounds; Play can watch a fixture without your own team');

let detached=0;
context.online.actions={'o-exit'(){detached++;delete context.state.o.code;}};
Object.assign(context,{emptyLineup:()=>Array(12).fill(null),REROLLS:3,allPacks:[],lineup:()=>[],deal:()=>({id:'test-pack'})});
for(const action of ['resume','new','auction']) {
  context.state.o={token:'local-session',code:'ROOM'};
  vm.runInContext(`actions.${action}();`,context);
  assert.equal(context.state.o.code,undefined,`${action} must detach room updates before changing solo state`);
  assert.equal(context.state.o.token,'local-session','Switching modes preserves the local session');
}
assert.equal(detached,3);
console.log('PASS: new draft, saved solo season and auction detach background room updates without losing the session');
