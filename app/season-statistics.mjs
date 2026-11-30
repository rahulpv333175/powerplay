const number=value=>value==null?'–':Number(value).toFixed(2);
const overs=balls=>`${Math.floor(balls/6)}.${balls%6}`;
const columns={
  runs:['Runs',r=>r.runs],innings:['Inn',r=>r.complete?r.innings:'–'],average:['Avg',r=>number(r.average)],
  strikeRate:['SR',r=>number(r.strikeRate)],wickets:['Wkts',r=>r.wickets],economy:['Econ',r=>number(r.economy)],
  overs:['Overs',r=>overs(r.balls)],sixes:['6s',r=>r.sixes],fours:['4s',r=>r.fours],
  highest:['HS',r=>`${r.highest}${r.highestNotOut?'*':''}`],
  best:['Best',r=>r.complete?`${r.bestWickets}/${r.bestRuns}`:'–']
};
export const STATISTIC_TABLES=[
  {id:'runs',title:'Most runs',source:'batting',field:'runs',columns:['runs','innings','average','strikeRate'],eligible:r=>r.balls>0||r.runs>0},
  {id:'wickets',title:'Most wickets',source:'bowling',field:'wickets',columns:['wickets','overs','economy','best'],eligible:r=>r.wickets>0},
  {id:'average',title:'Batting average',source:'batting',field:'average',columns:['average','runs','innings'],note:'Minimum 50 balls and 3 dismissals.',eligible:r=>r.complete&&r.balls>=50&&r.outs>=3},
  {id:'strike-rate',title:'Batting strike rate',source:'batting',field:'strikeRate',columns:['strikeRate','runs','innings'],note:'Minimum 50 balls faced.',eligible:r=>r.balls>=50},
  {id:'economy',title:'Bowling economy',source:'bowling',field:'economy',ascending:true,columns:['economy','overs','wickets'],note:'Minimum 10 overs bowled.',eligible:r=>r.balls>=60},
  {id:'sixes',title:'Most sixes',source:'batting',field:'sixes',columns:['sixes','runs','innings'],eligible:r=>r.complete&&r.sixes>0},
  {id:'fours',title:'Most fours',source:'batting',field:'fours',columns:['fours','runs','innings'],eligible:r=>r.complete&&r.fours>0},
  {id:'highest',title:'Highest scores',source:'batting',field:'highest',columns:['highest','runs','innings'],note:'Best individual innings for each player. * = not out.',eligible:r=>r.complete&&r.highest>0}
];
export function statisticRows(statistics,id){
  const table=STATISTIC_TABLES.find(t=>t.id===id);if(!table)return [];
  return [...(statistics[table.source]||[])].filter(table.eligible).sort((a,b)=>
    (table.ascending?1:-1)*(a[table.field]-b[table.field])||
    (table.id==='highest'?Number(b.highestNotOut)-Number(a.highestNotOut):0)||
    (table.source==='bowling'?b.wickets-a.wickets||a.economy-b.economy:b.runs-a.runs||a.balls-b.balls)||
    a.name.localeCompare(b.name)||a.team.localeCompare(b.team));
}
export function renderSeasonStatistics(statistics,{expanded={},esc,badge,me}){
  return `<section class="season-statistics"><div><h2>Statistics</h2><p class="muted">This simulated season · league matches and playoffs. Each table shows five players; More expands it to the top ten.</p></div><div class="statistics-grid">${STATISTIC_TABLES.map(table=>{
    const all=statisticRows(statistics,table.id),open=!!expanded[table.id],rows=all.slice(0,open?10:5),id=`statistics-${table.id}`;
    return `<section class="panel statistic-panel" aria-labelledby="${id}-heading"><div class="row between"><h3 id="${id}-heading">${esc(table.title)}</h3>${all.length>5?`<button class="btn ${open?'primary':'ghost'} small" data-action="statistics-toggle" data-stat="${table.id}" aria-expanded="${open}" aria-controls="${id}-table" aria-label="${open?'Show top five':'Show top ten'} for ${esc(table.title)}">${open?'Less':'More'}</button>`:''}</div>${table.note?`<p class="muted statistic-note">${esc(table.note)}</p>`:''}<div class="statistic-scroll"><table id="${id}-table"><caption class="sr-only">${esc(table.title)} · ${rows.length} players</caption><thead><tr><th scope="col">#</th><th scope="col" class="l">Player</th>${table.columns.map(key=>`<th scope="col">${columns[key][0]}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${r.team===me?'me':''}"><td>${i+1}</td><th scope="row" class="l statistic-player"><div class="statistic-player-identity">${badge(r.team)}<span>${esc(r.name)}<small>${esc(r.team)}${r.season?' · '+esc(r.season)+' card':''}</small></span></div></th>${table.columns.map((key,n)=>`<td>${n===0?'<b>':''}${esc(columns[key][1](r))}${n===0?'</b>':''}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${table.columns.length+2}" class="muted">${table.note?'No players meet the minimum yet.':'Play matches to build this table.'}</td></tr>`}</tbody></table></div><p class="muted statistic-note">Showing ${rows.length} of ${Math.min(10,all.length)}${all.length>10?' top players':''}.</p></section>`;
  }).join('')}</div></section>`;
}
