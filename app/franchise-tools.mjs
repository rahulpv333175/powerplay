import { isBowler } from './rules.mjs';

export const keeper = c => !!(c?.wk || c?.isWK || c?.category === 'WK');
export function auctionConfigurationIssue(franchises,pool,cards) {
  const players=[...new Map([...pool,...Object.values(franchises).flatMap(f=>f.squad)].map(p=>[p.key,p])).values()],count=Object.keys(franchises).length;
  const counts=[[players.length,12*count,'players'],[players.filter(p=>!p.overseas).length,8*count,'domestic players'],[players.filter(p=>keeper({...p,...cards[p.key]})).length,count,'wicketkeepers'],[players.filter(p=>isBowler(cards[p.key]||p)).length,5*count,'proven bowlers']];
  const failed=counts.find(([available,required])=>available<required);
  return failed?`This pool has ${failed[0]} ${failed[2]}; ${count} legal playing XIIs require at least ${failed[1]}. Use fewer human-only teams or another format.`:null;
}
export function lineupIssues(keys, squad, cards) {
  const owned = new Map(squad.map(p => [p.key, p]));
  const selected = keys.map(k => ({...owned.get(k), ...cards[k], overseas:owned.get(k)?.overseas ?? cards[k]?.overseas}));
  const issues = [];
  if(keys.some(k=>!cards[k]))issues.push('Some selected player records are missing from this dataset.');
  if (keys.length !== 12 || new Set(keys).size !== 12) issues.push('Select 12 different players, including your Impact Player.');
  if (keys.some(k => !owned.has(k))) issues.push('Every selected player must belong to this squad.');
  if (selected.filter(p => p.overseas).length > 4) issues.push('Maximum four overseas players.');
  if (!selected.some(keeper)) issues.push('Select a wicketkeeper.');
  if (selected.filter(isBowler).length < 5) issues.push('Select five rated specialist bowlers or bowling options with at least 60 recorded deliveries.');
  return issues;
}

// Dynamic programming finds the strongest legal XII rather than greedily filling roles.
export function bestLineup(squad, cards, completion=null) {
  let states = new Map([[completion?'0,0,0,0,0,0':'0,0,0,0', {score:0, keys:[], cost:0}]]);
  for (const p of new Map(squad.map(p => [p.key,p])).values()) {
    const c={...p,...cards[p.key],overseas:p.overseas??cards[p.key]?.overseas}, next=new Map(states);
    for (const [state, value] of states) {
      const [n,o,b,w,added=0,addedOverseas=0]=state.split(',').map(Number), no=o+!!c.overseas;
      if(n>=12 || no>4) continue;
      const incoming=!!completion&&!completion.owned.has(p.key),cost=value.cost+(incoming?(p.basePrice??.3):0);
      if(completion&&(added+incoming>completion.maxIncoming||addedOverseas+(incoming&&!!c.overseas)>completion.maxIncomingOverseas||cost>completion.budget+.001))continue;
      const key=[n+1,no,Math.min(5,b+isBowler(c)),Number(w||keeper(c)),...(completion?[added+incoming,addedOverseas+(incoming&&!!c.overseas)]:[])].join(',');
      const candidate={score:value.score+(c.overall??0),keys:[...value.keys,p.key],cost};
      if(!next.has(key) || next.get(key).score<candidate.score) next.set(key,candidate);
    }
    states=next;
  }
  const options=[...states].filter(([k])=>/^12,[0-4],5,1(?:,|$)/.test(k)).map(([,v])=>v).sort((a,b)=>b.score-a.score);
  return (options[0]?.keys||[]).sort((a,b)=>(cards[b]?.bat??0)-(cards[a]?.bat??0));
}

export function squadReport(franchise, cards, sales=[]) {
  const squad=franchise.squad, keys=bestLineup(squad,cards);
  const weaknesses=[];
  if(squad.length<18)weaknesses.push(`${18-squad.length} more players needed for an 18-player squad.`);
  if(!squad.some(p=>keeper({...p,...cards[p.key]})))weaknesses.push('No wicketkeeper in the squad.');
  if(squad.filter(p=>isBowler({...p,...cards[p.key]})).length<5)weaknesses.push('Fewer than five proven bowling options.');
  if(!keys.length)weaknesses.push('A legal playing XII cannot yet be selected.');
  return {spent:squad.reduce((s,p)=>s+(p.price||0),0),overseas:squad.filter(p=>p.overseas).length,weaknesses,keys,
    buys:sales.filter(p=>p.team===franchise.code).map(p=>{
      const peers=sales.filter(q=>q.key!==p.key && q.role===p.role && q.overall!=null && p.overall!=null && Math.abs(q.overall-p.overall)<=3);
      const average=peers.length>=3?peers.reduce((s,q)=>s+q.price,0)/peers.length:null;
      return {...p,peerAverage:average};
    })};
}

export function tradeIssue(own, other, outgoing, incoming, cash=0) {
  const a=own.squad.find(p=>p.key===outgoing),b=other.squad.find(p=>p.key===incoming);
  if(!a||!b)return 'Choose one contracted player from each squad.';
  if(!Number.isFinite(cash)||cash<0||cash>own.purse)return 'Cash must fit within your available purse.';
  if((a.overall??0)+cash*2 < (b.overall??0)-2)return 'The other franchise declined: improve the player or cash offer.';
  const nextA=own.squad.filter(p=>p!==a).concat(b),nextB=other.squad.filter(p=>p!==b).concat(a);
  if([nextA,nextB].some(s=>s.filter(p=>p.overseas).length>8))return 'This trade would exceed eight overseas contracts.';
  const capA=own.purse+own.squad.reduce((s,p)=>s+(p.price||0),0),capB=other.purse+other.squad.reduce((s,p)=>s+(p.price||0),0);
  if(nextA.reduce((s,p)=>s+(p.price||0),0)+cash>capA || nextB.reduce((s,p)=>s+(p.price||0),0)-cash>capB)return 'The incoming contract exceeds a franchise salary budget.';
  return null;
}

export function nextCareerSeason(franchises, pool, cap) {
  const teams=structuredClone(franchises);
  for(const f of Object.values(teams)) {
    f.purse=+(cap-f.squad.reduce((s,p)=>s+(p.price||0),0)).toFixed(2);
    if(f.purse<0)throw new Error(`${f.code} has contracts above the salary cap.`);
    f.retentions=structuredClone(f.squad);
  }
  const owned=new Set(Object.values(teams).flatMap(f=>f.squad.map(p=>p.key)));
  return {franchises:teams,pool:[...new Map(pool.filter(p=>!owned.has(p.key)).map(p=>[p.key,p])).values()].map(p=>({...p,price:undefined,retention:false}))};
}

export function completeSquads(franchises, available, cards) {
  const owned=new Set(Object.values(franchises).flatMap(f=>f.squad.map(p=>p.key))), purchases=[];
  for(const f of Object.values(franchises)) {
    if(bestLineup(f.squad,cards).length)continue;
    const candidates=[...f.squad,...available.filter(p=>!owned.has(p.key)&&p.basePrice<=f.purse)];
    const scoring={};
    for(const p of candidates)scoring[p.key]={...cards[p.key],overall:owned.has(p.key)?100000:-(p.basePrice||.3)*100};
    const chosen=bestLineup(candidates,scoring,{owned,maxIncoming:25-f.squad.length,maxIncomingOverseas:8-f.squad.filter(p=>p.overseas).length,budget:f.purse}),needed=chosen.filter(k=>!owned.has(k)).map(k=>candidates.find(p=>p.key===k));
    if(!chosen.length||f.squad.length+needed.length>25||[...f.squad,...needed].filter(p=>p.overseas).length>8||needed.reduce((s,p)=>s+p.basePrice,0)>f.purse+.001)continue;
    for(const p of needed){const bought={...p,price:p.basePrice,team:f.code,retention:false};f.squad.push(bought);f.purse=+(f.purse-p.basePrice).toFixed(2);owned.add(p.key);purchases.push(bought);}
  }
  return purchases;
}
