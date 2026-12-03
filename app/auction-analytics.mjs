import {bestLineup,squadReport} from './franchise-tools.mjs';

export function auctionAnalytics(franchises,cards,sales) {
  const teams=Object.values(franchises).sort((a,b)=>a.code.localeCompare(b.code));
  const comparable=teams.flatMap(f=>squadReport(f,cards,sales).buys).filter(p=>p.peerAverage!=null&&p.price>0&&p.peerAverage>p.price);
  comparable.sort((a,b)=>(b.peerAverage-b.price)-(a.peerAverage-a.price)||a.key.localeCompare(b.key));
  const legal=teams.map(f=>{
    const keys=bestLineup(f.squad,cards),ratings=keys.map(k=>cards[k]?.overall).filter(Number.isFinite);
    return {name:f.name,code:f.code,avg:ratings.length===12?ratings.reduce((a,b)=>a+b,0)/12:null};
  }).filter(f=>f.avg!=null).sort((a,b)=>b.avg-a.avg||a.code.localeCompare(b.code));
  const efficiency=teams.map(f=>{
    const spent=f.squad.reduce((s,p)=>s+(p.price||0),0),rated=f.squad.map(p=>cards[p.key]?.overall).filter(Number.isFinite);
    return {name:f.name,code:f.code,score:spent>0&&rated.length===f.squad.length?rated.reduce((a,b)=>a+b,0)/spent:null};
  }).filter(f=>f.score!=null).sort((a,b)=>b.score-a.score||a.code.localeCompare(b.code));
  return {bestValue:comparable[0],topSquad:legal[0],efficiency:efficiency[0]};
}
