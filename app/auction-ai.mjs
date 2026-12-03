import {isBowler} from './rules.mjs';
import {keeper} from './franchise-tools.mjs';

// Keep domestic role coverage affordable even when four overseas starters are used.
export function aiCompletionReserve(room,franchise,lot,cards) {
  const squad=[...franchise.squad,lot],domestic=squad.filter(p=>!p.overseas);
  const bowler=p=>isBowler(cards[p.key]||p),wk=p=>keeper({...p,...cards[p.key]});
  const missingBowl=Math.max(0,5-domestic.filter(bowler).length),missingWK=!domestic.some(wk);
  if(squad.length+missingBowl+missingWK>25)return Infinity;
  const owned=new Set(Object.values(room.franchises).flatMap(f=>f.squad.map(p=>p.key)));owned.add(lot.key);
  const available=[...room.pool.slice(room.lotIndex+1),...room.unsoldList].filter(p=>!owned.has(p.key)&&!p.overseas);
  const bowlPrices=available.filter(bowler).map(p=>p.basePrice??.3).sort((a,b)=>a-b).slice(0,missingBowl);
  const keeperPrices=available.filter(wk).map(p=>p.basePrice??.3);
  if(bowlPrices.length<missingBowl||(missingWK&&!keeperPrices.length))return Infinity;
  return bowlPrices.reduce((a,b)=>a+b,0)+(missingWK?Math.min(...keeperPrices):0)+Math.max(0,18-squad.length-missingBowl-missingWK)*.3;
}
