import { bestLineup, lineupIssues, squadReport, tradeIssue, nextCareerSeason } from './franchise-tools.mjs';
import { getNextBid } from './auction-data.js?v=stats-1';
import { cardMetrics, cardStatsLabel } from './card-stats.mjs?v=season-stats-2';
import {readEdits,writeEdits} from './edit-drafts.mjs';

export function createAuctionFeatures(ctx) {
  const {getSession, userFranchise, data, esc, openSheet, closeSheet, save, render, appState}=ctx;
  let planned=[], previousLot='', alerted='';
  const session=()=>getSession(), room=()=>session().multiplayer?.active?(session().multiplayer.room||session()):session();
  const money=n=>`₹${Number(n||0).toFixed(2)} Cr`;
  const button=(action,label,attrs='')=>`<button class="btn ghost" data-action="${action}" ${attrs}>${label}</button>`;
  const sheet=(title,html)=>openSheet(`<div class="row between"><h2>${esc(title)}</h2>${button('close-sheet','Close')}</div><div class="feature-body">${html}</div>`,title);
  const option=(p,selected='')=>`<option value="${esc(p.key)}" ${p.key===selected?'selected':''}>${esc(p.name)} · ${esc(data.cards[p.key]?.season||'')} · ${p.overall??'Unrated'}</option>`;
  const players=()=>[...new Map([...room().pool,...Object.values(room().franchises).flatMap(f=>f.squad)].map(p=>[p.key,p])).values()].sort((a,b)=>a.name.localeCompare(b.name));
  function targets(){return (session().shortlists??={})[userFranchise().code]??=[];}
  function editKey(){const s=session();if(!s.editId){s.editId=Date.now().toString(36)+Math.random().toString(36).slice(2,8);save();}return `auction:${s.multiplayer?.active?s.multiplayer.code:s.editId}:${userFranchise().code}:${s.career?.year||2026}`;}
  function keepEdits(values){const key=editKey();writeEdits(key,{...readEdits(key),...values});}
  function planner(){
    const f=userFranchise(), issues=lineupIssues(planned,f.squad,data.cards);
    keepEdits({plan:planned});
    sheet('Squad planner',`<p>${esc(f.name)} · ${planned.length}/12 selected · Impact Player included</p><p class="muted">Choose your XII from contracted players. Move players up or down to set the batting order; the twelfth player is the Impact Player.</p>
      <div class="row">${button('tools-best','Pick strongest legal XII')}${button('tools-save-lineup','Save XII',issues.length?'disabled aria-describedby="planner-reason"':'')}</div>
      <p role="status" id="planner-reason">${issues.map(esc).join(' ')||'Legal XII: keeper, five bowlers and at most four overseas players.'}</p>
      <ol class="planner-order">${planned.map((k,i)=>`<li><span class="planner-name">${esc(data.cards[k]?.name||k)}</span><span class="planner-actions">${button('tools-up','↑',`data-index="${i}" aria-label="Move player up"`)}${button('tools-down','↓',`data-index="${i}" aria-label="Move player down"`)}</span></li>`).join('')}</ol>
      <div class="feature-list">${f.squad.map(p=>`<div class="feature-row"><span><b>${esc(p.name)}</b><small>${esc(p.role)} · ${p.overseas?'Overseas':'India'} · ${['room','lobby'].includes(room().phase)?'Rating hidden':p.overall??'Unrated'}</small></span>${button('tools-pick',planned.includes(p.key)?'Remove':'Select',`data-key="${esc(p.key)}" aria-pressed="${planned.includes(p.key)}"`)}</div>`).join('')}</div>`);
  }
  function shortlist(){
    sheet('Auction shortlist',`<p>Keep personal targets and maximum budgets. These notes never place bids or get shared with other managers.</p>
      <label>Player<select id="tools-target">${players().map(p=>option(p)).join('')}</select></label><label>Maximum budget (Cr)<input id="tools-budget" type="number" min="0.05" step="0.05" value="2"></label>${button('tools-add-target','Save target')}
      <div class="feature-list">${targets().map(t=>`<div class="feature-row"><span><b>${esc(data.cards[t.key]?.name||t.key)}</b><small>Budget ${money(t.budget)}</small></span>${button('tools-remove-target','Remove',`data-key="${esc(t.key)}"`)}</div>`).join('')||'<p>Your shortlist is empty.</p>'}</div>`);
  }
  function comparison(){
    if(['room','lobby'].includes(room().phase)){sheet('Compare players','<p>Ratings are revealed when this auction is complete. Player records remain available in the public player database.</p>');return;}
    sheet('Compare players',`<p>Compare the exact card seasons and their common-scale ratings. Missing records stay unrated.</p>
      <div class="feature-grid">
        <label>Search player<input id="tools-compare-search" type="search" placeholder="Type player name..." autocomplete="off"></label>
        <label>Filter role<select id="tools-compare-role"><option value="">All roles</option><option value="batter">Batter</option><option value="bowler">Bowler</option><option value="all-rounder">All-Rounder</option></select></label>
      </div>
      <div class="feature-grid"><label>First card<select id="tools-compare-a"></select></label><label>Second card<select id="tools-compare-b"></select></label></div>
      ${button('tools-compare-show','Compare selected cards')}<div id="tools-comparison"></div>`);
    const allCards=Object.entries(data.cards).map(([key,p])=>({...p,key})).sort((a,b)=>(b.season-a.season)||a.name.localeCompare(b.name));
    const fill=()=>{
      const q=(document.getElementById('tools-compare-search')?.value||'').trim().toLowerCase();
      const role=document.getElementById('tools-compare-role')?.value||'';
      const filtered=allCards.filter(p=>(!q||p.name.toLowerCase().includes(q)||(p.full||'').toLowerCase().includes(q))&&(!role||p.role===role)).slice(0,250);
      const selA=document.getElementById('tools-compare-a'), selB=document.getElementById('tools-compare-b');
      const withSelected=(list,selectedKey)=>{
        if(!selectedKey||list.some(p=>p.key===selectedKey)) return list;
        const picked=allCards.find(p=>p.key===selectedKey);
        return picked ? [picked, ...list] : list;
      };
      if(selA) selA.innerHTML=withSelected(filtered,session().compareA).map(p=>option(p,session().compareA)).join('')||'<option value="">No matching cards</option>';
      if(selB) selB.innerHTML=withSelected(filtered,session().compareB).map(p=>option(p,session().compareB)).join('')||'<option value="">No matching cards</option>';
    };
    fill();
    document.getElementById('tools-compare-search')?.addEventListener('input',fill);
    document.getElementById('tools-compare-role')?.addEventListener('change',fill);
    document.getElementById('tools-compare-a')?.addEventListener('change',e=>{session().compareA=e.target.value;save();});
    document.getElementById('tools-compare-b')?.addEventListener('change',e=>{session().compareB=e.target.value;save();});
  }
  function report(){
    const f=userFranchise(), r=squadReport(f,data.cards,room().soldList);
    sheet('Auction report',`<h3>${esc(f.name)}</h3><div class="feature-grid"><p><b>${money(r.spent)}</b><br>Contracted spending</p><p><b>${money(f.purse)}</b><br>Remaining purse</p><p><b>${f.squad.length} / 25</b><br>Contracts · ${r.overseas}/${room().maxOverseas||8} overseas</p></div>
      <h3>Squad needs</h3><p>${r.weaknesses.map(esc).join(' ')||'A legal playing XII and an 18-player squad are available.'}</p>
      <h3>Value against comparable purchases</h3><p class="muted">Compared with at least three purchases in the same role, within three rating points. This is an auction-price comparison, not a performance guarantee.</p>
      <div class="feature-list">${r.buys.map(p=>`<div class="feature-row"><span>${esc(p.name)}<small>${p.peerAverage==null?'Not enough comparable purchases':`${p.price<=p.peerAverage?'Below':'Above'} comparable average ${money(p.peerAverage)}`}</small></span><b>${money(p.price)}</b></div>`).join('')||'<p>No auction purchases yet.</p>'}</div>`);
  }
  async function history(){
    let events=room().events||[], error='';
    if(session().multiplayer?.active){try{const mp=session().multiplayer;const res=await fetch(`/api/auction/history?code=${encodeURIComponent(mp.code)}`,{headers:{Authorization:`Bearer ${mp.sessionToken}`}});const body=await res.json();if(!res.ok)throw Error(body.error);events=body.events;}catch(e){error=e.message;}}
    sheet('Private auction history',`<p>Room members can review bids and results. Your browser also keeps solo auction history with the local save.</p>${error?`<p role="alert">${esc(error)}</p>`:''}<div class="feature-list">${[...events].reverse().map(e=>`<div class="feature-row"><span><b>${esc(e.type||'Event')}</b><small>${esc(e.text||'')} ${e.amount!=null&&!e.text?.includes('₹')?money(e.amount):''}</small></span><time>${new Date(e.time?(e.time<1e12?e.time*1000:e.time):Date.now()).toLocaleTimeString()}</time></div>`).join('')||'<p>No recorded events yet.</p>'}</div>`);
  }
  function completedSeason(){
    const s=session(),a=appState(),result=ctx.seasonResult?.();
    return result&&a.auctionTeams&&a.seasonSeed===s.lastTournamentSeed&&!s.career?.history.some(y=>y.seed===a.seasonSeed)?result:null;
  }
  function career(){
    const s=session(),f=userFranchise(), done=completedSeason();
    if(s.multiplayer?.active)return sheet('Franchise career','<p>Franchise careers currently use solo auctions. Finish or leave your multiplayer room before starting a solo career.</p>');
    sheet('Franchise career',`<p>Season ${s.career?.year||2026} · ${esc(f.name)}</p><p>Carry your contracts into the next season. Release players or negotiate one-for-one trades, then auction the available players. Future seasons use the current card performances; they are simulated seasons, not official future squads.</p>
      ${(s.career?.history||[]).map(y=>`<p>${y.year}: ${esc(y.champion)} won the title. ${button('tools-career-history','Review auction',`data-year="${y.year}"`)}</p>`).join('')}
      ${done?button('tools-next-season','Continue to next season'):''}
      ${s.career?.preseason?`<h3>Pre-season contracts</h3><p>Purse ${money(f.purse)}</p><div class="feature-list">${f.squad.map(p=>`<div class="feature-row"><span>${esc(p.name)} · ${money(p.price)}</span>${button('tools-career-release','Release',`data-key="${esc(p.key)}"`)}</div>`).join('')}</div><h3>Negotiate a trade</h3><label>Your player<select id="tools-trade-out">${f.squad.map(p=>option(p)).join('')}</select></label><label>Incoming player<select id="tools-trade-in">${Object.values(s.franchises).filter(t=>t.code!==f.code).flatMap(t=>t.squad.map(p=>`<option value="${esc(p.key)}">${esc(t.code)} · ${esc(p.name)} · ${p.overall??'Unrated'} · ${money(p.price)}</option>`)).join('')}</select></label><label>Additional cash (Cr)<input id="tools-trade-cash" type="number" min="0" step="0.05" value="0"></label>${button('tools-trade','Make trade offer')}<p class="muted">AI managers compare ratings and offered cash, subject to contract budgets and overseas limits.</p>`:'<p>Complete a tournament to unlock the next season.</p>'}`);
    const draft=readEdits(editKey())?.trade;
    for(const [id,field] of [['tools-trade-out','out'],['tools-trade-in','incoming'],['tools-trade-cash','cash']]) {
      const input=document.getElementById(id);if(!input)continue;
      if(typeof draft?.[field]==='string' && draft[field].length<=100 && (field==='cash'||Array.from(input.options||[]).some(option=>option.value===draft[field])))input.value=draft[field];
      const keep=()=>keepEdits({trade:{out:value('tools-trade-out'),incoming:value('tools-trade-in'),cash:value('tools-trade-cash')}});
      input.addEventListener?.('input',keep);input.addEventListener?.('change',keep);
    }
  }
  const value=id=>document.getElementById(id)?.value;
  const actions={
    'tools-compare'(){comparison();return false;},
    'tools-compare-show'(){const s=session();s.compareA=value('tools-compare-a');s.compareB=value('tools-compare-b');save();const a=data.cards[s.compareA],b=data.cards[s.compareB];if(!a||!b)return false;const am=cardMetrics(a),bm=cardMetrics(b);document.getElementById('tools-comparison').innerHTML=`<div class="feature-table"><table><thead><tr><th>Metric</th><th>${esc(a.name)} · ${esc(a.season)}</th><th>${esc(b.name)} · ${esc(b.season)}</th></tr></thead><tbody>${[['Record',cardStatsLabel(a),cardStatsLabel(b)],['Role',a.role,b.role],['Overall',a.overall??'Unrated',b.overall??'Unrated'],['Batting rating',a.bat??'Unrated',b.bat??'Unrated'],['Bowling rating',a.bowl??'Unrated',b.bowl??'Unrated'],...['runs','average','strikeRate','wickets','economy','bowlingAverage','bowlingStrikeRate'].map(k=>[k,am[k],bm[k]])].map(row=>`<tr>${row.map(v=>`<td>${esc(v??'–')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;return false;},
    'tools-shortlist'(){shortlist();return false;},
    'tools-add-target'(){const key=value('tools-target'),budget=Number(value('tools-budget'));if(!key||!Number.isFinite(budget)||budget<=0)return false;const list=targets(),t=list.find(t=>t.key===key);if(t)t.budget=budget;else list.push({key,budget});save();shortlist();return false;},
    'tools-remove-target'(el){const list=targets(),i=list.findIndex(t=>t.key===el.dataset.key);if(i>=0)list.splice(i,1);save();shortlist();return false;},
    'tools-planner'(){const draft=readEdits(editKey())?.plan;const owned=new Set(userFranchise().squad.map(p=>p.key));planned=Array.isArray(draft)&&draft.length<=12&&draft.every(k=>typeof k==='string')?[...new Set(draft)].filter(k=>owned.has(k)):[...(session().playingXI||bestLineup(userFranchise().squad,data.cards))];planner();return false;},
    'tools-pick'(el){const key=el.dataset.key;if(planned.includes(key))planned=planned.filter(k=>k!==key);else if(planned.length<12)planned.push(key);planner();return false;},
    'tools-best'(){planned=bestLineup(userFranchise().squad,data.cards);planner();return false;},
    'tools-up'(el){const i=+el.dataset.index;if(i>0)[planned[i-1],planned[i]]=[planned[i],planned[i-1]];planner();return false;},
    'tools-down'(el){const i=+el.dataset.index;if(i<planned.length-1)[planned[i],planned[i+1]]=[planned[i+1],planned[i]];planner();return false;},
    'tools-save-lineup'(){const issues=lineupIssues(planned,userFranchise().squad,data.cards);if(issues.length){alert(issues.join('\n'));return false;}session().playingXI=[...planned];keepEdits({plan:null});save();closeSheet();render();return false;},
    'tools-project-lot'(){const r=room(),f=userFranchise(),lot=r.pool[r.lotIndex];if(!lot)return false;const cost=r.leadingTeam?getNextBid(r.currentBid):lot.basePrice;const projected=f.squad.some(p=>p.key===lot.key)?f.squad:[...f.squad,{...lot,price:cost}];const report=squadReport({...f,squad:projected},data.cards);sheet('If you buy this player',`<h3>${esc(lot.name)}</h3><p>Next bid ${money(cost)} · Projected purse ${money(f.purse-cost)}</p><p>${f.purse<cost?'This bid exceeds your purse.':projected.length>25?'This would exceed 25 contracts.':report.overseas>8?'This would exceed eight overseas contracts.':'Contract fits the headline purse and squad limits; live bidding also reserves funds for remaining slots.'}</p><p>${report.keys.length?'A legal XII is available with this projected squad.':'This purchase alone does not create a legal playing XII.'}</p><p>${report.keys.map(k=>esc(data.cards[k]?.name||k)).join(' · ')}</p><p class="muted">This preview does not buy the player or change your saved XII.</p>`);return false;},
    'tools-report'(){report();return false;},'tools-history'(){history();return false;},'tools-career'(){career();return false;},
    'tools-career-history'(el){const y=session().career?.history.find(y=>y.year===+el.dataset.year);if(y)sheet(`Season ${y.year} auction`,y.events.map(e=>`<p>${esc(e.text||'')}</p>`).join('')||'<p>No recorded bids.</p>');return false;},
    'tools-next-season'(){const result=completedSeason(),s=session();if(!result||s.multiplayer?.active||!appState().auctionTeams)return false;const cap=s.mode==='retentions_2026'?125:120;const setup=nextCareerSeason(s.franchises,[...s.pool,...s.unsoldList],cap);s.career??={year:2026,history:[]};s.career.history.push({year:s.career.year,seed:appState().seasonSeed,champion:result.champion,sales:structuredClone(s.soldList),events:structuredClone(s.events||[])});s.career.year++;s.career.preseason=true;Object.assign(s,setup,{phase:'hub',lotIndex:0,soldList:[],unsoldList:[],history:[],events:[],gavelCount:0,currentBid:setup.pool[0]?.basePrice||.3,leadingTeam:null,playingXI:null,autoBidMax:null,userPassed:false});delete appState().auctionTeams;delete window._auctionTournamentTeams;appState().screen='auction';save();closeSheet();render();career();return false;},
    'tools-career-release'(el){const s=session(),f=userFranchise();if(!s.career?.preseason||s.multiplayer?.active||s.phase!=='hub')return false;const p=f.squad.find(p=>p.key===el.dataset.key);if(!p)return false;f.squad=f.squad.filter(q=>q!==p);f.retentions=f.retentions.filter(q=>q.key!==p.key);f.purse=+(f.purse+p.price).toFixed(2);s.pool.push({...p,retention:false});s.playingXI=null;save();career();render();return false;},
    'tools-trade'(){const s=session(),f=userFranchise();if(!s.career?.preseason||s.multiplayer?.active||s.phase!=='hub')return false;const out=value('tools-trade-out'),incoming=value('tools-trade-in'),cash=Number(value('tools-trade-cash')),other=Object.values(s.franchises).find(t=>t.code!==f.code&&t.squad.some(p=>p.key===incoming));if(!other)return false;const issue=tradeIssue(f,other,out,incoming,cash);if(issue){alert(issue);return false;}const a=f.squad.find(p=>p.key===out),b=other.squad.find(p=>p.key===incoming);f.squad=f.squad.filter(p=>p!==a).concat({...b,team:f.code});other.squad=other.squad.filter(p=>p!==b).concat({...a,team:other.code});f.purse=+(f.purse+(a.price||0)-(b.price||0)-cash).toFixed(2);other.purse=+(other.purse+(b.price||0)-(a.price||0)+cash).toFixed(2);f.retentions=structuredClone(f.squad);other.retentions=structuredClone(other.squad);s.playingXI=null;keepEdits({trade:null});save();career();render();return false;}
  };
  function toolbar(){
    const s=session(),r=room(),lot=r.pool?.[r.lotIndex],t=targets().find(t=>t.key===lot?.key);
    const id=`${s.career?.year||2026}:${r.lotIndex}:${lot?.key}`;
    if(previousLot!==id){previousLot=id;if(t&&alerted!==id){alerted=id;setTimeout(()=>ctx.notify?.(`Shortlisted: ${lot.name} · budget ${money(t.budget)}`),0);}}
    return `<nav class="feature-toolbar" aria-label="Franchise tools">${button('tools-compare','Compare')}${button('tools-shortlist','Shortlist')}${button('tools-planner','Squad planner')}${r.phase==='room'?button('tools-project-lot','Preview current lot'):''}${button('tools-report','Auction report')}${button('tools-history','History')}${button('auc-saved-rooms','Saved rooms')}${button('tools-career',`Franchise career${s.career?' · '+s.career.year:''}`)}${s.multiplayer?.active?button('auc-resume-room',s.connectionStatus||'Reconnect')+button('auc-leave-room','Leave room'):''}${s.multiplayer?.active&&r.phase==='room'&&r.hostId===s.multiplayer.playerId?button('auc-pause-room',r.paused?'Resume clock':'Pause clock'):''}</nav>${t?`<p class="target-notice" role="status">Shortlisted: <b>${esc(lot.name)}</b> · Your budget ${money(t.budget)}${r.currentBid>t.budget?' · Current bid exceeds your budget':''}</p>`:''}`;
  }
  return {actions,toolbar};
}
