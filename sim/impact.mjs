import {slotDrop,isBowler} from '../app/rules.mjs';

// Minimum-cost assignment. Some auction and vintage XIs cannot satisfy draft
// slots, so minimize exceptions first, then preserve the submitted order.
export function orderXI(players) {
  const cost = players.map((p,i)=>players.map((_,j)=>{
    const drop=slotDrop(p,j);
    return (drop==null ? (i===10?20000:10000) : drop*(i===10?20:2)) +
      Math.abs(i-j)*(i===10?0:3) + (p.role==='bowler'?Math.max(0,7-j)*50:0);
  }));
  const u=Array(12).fill(0),v=u.slice(),assigned=u.slice(),prev=u.slice();
  for(let i=1;i<=11;i++){
    assigned[0]=i;
    const min=Array(12).fill(Infinity), used=[];
    let j=0;
    do {
      used[j]=true;
      const row=assigned[j];
      let delta=Infinity,next;
      for(let k=1;k<=11;k++)if(!used[k]){
        const x=cost[row-1][k-1]-u[row]-v[k];
        if(x<min[k]){min[k]=x;prev[k]=j;}
        if(min[k]<delta){delta=min[k];next=k;}
      }
      for(let k=0;k<=11;k++){
        if(used[k]){u[assigned[k]]+=delta;v[k]-=delta;}
        else min[k]-=delta;
      }
      j=next;
    }while(assigned[j]);
    do {const k=prev[j];assigned[j]=assigned[k];j=k;}while(j);
  }
  return assigned.slice(1).map(i=>players[i-1]);
}

export function nominate(squad,roles){
  const impact=squad[11], starters=squad.slice(0,11);
  const bowlingImpact=impact.role!=='batter' && isBowler(impact) && (impact.role==='bowler' ||
    starters.filter(isBowler).length<5 || impact.bowl>impact.bat);
  const replaceable=starters.filter(p=>!p.wk || squad.some(q=>q!==p && q.wk));
  const fieldCost=p=> (p.bowl??0)+(roles?.[p.key] && roles[p.key]!=='off'?100:0);
  const weakest=(pool,cost)=>pool.slice().sort((a,b)=>cost(a)-cost(b))[0];
  const outBat=bowlingImpact?impact:weakest(replaceable,p=>(p.bat??0)+(p.role==='bowler'?0:30));
  const outField=bowlingImpact?weakest(replaceable,fieldCost):impact;
  // A sole keeper or fifth bowler must start in the field.
  const spare=squad.filter(p=>p!==outBat && (!p.wk || squad.some(q=>q!==p && q.wk)) &&
    (!isBowler(p)||squad.filter(isBowler).length>5));
  const bench=spare.includes(outField)?outField:weakest(spare,fieldCost)??outField;
  return {batting:orderXI(squad.filter(p=>p!==outBat)),bowling:squad.filter(p=>p!==bench)};
}
