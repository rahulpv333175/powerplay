// The backend reads this JSON definition too; set order is shared by every mode.
export const AUCTION_SET_DEFINITIONS = [{"id":"M1","name":"Marquee Set 1"},{"id":"M2","name":"Marquee Set 2"},{"id":"BA1","name":"Capped Batters"},{"id":"WK1","name":"Capped Wicketkeepers"},{"id":"AL1","name":"Capped All-Rounders"},{"id":"FA1","name":"Capped Fast Bowlers"},{"id":"SP1","name":"Capped Spinners"},{"id":"UBA1","name":"Uncapped Batters"},{"id":"UWK1","name":"Uncapped Wicketkeepers"},{"id":"UAL1","name":"Uncapped All-Rounders"},{"id":"UFA1","name":"Uncapped Fast Bowlers"},{"id":"USP1","name":"Uncapped Spinners"},{"id":"ACC","name":"Accelerated"},{"id":"OTHER","name":"Other Players"}];

export function setId(player, card = {}, mode = "") {
  const supplied = String(player.set || player.category || '').trim();
  if (/^(ACC|Accelerated)$/i.test(supplied)) return 'ACC';
  if (/^(M1|M2)$/i.test(supplied)) return supplied.toUpperCase();
  if (['mega_2026','full_2026','mega','full'].includes(mode) && card.marqueeSet) return card.marqueeSet;
  const role = player.role || card.role;
  let base;
  if (player.isWK || card.wk) base = 'WK1';
  else if (role === 'all-rounder') base = 'AL1';
  else if (role === 'batter') base = 'BA1';
  else if (role === 'bowler') base = card.kind === 'spin' || /spin|orthodox|break/i.test(card.type || card.style || '') || /^(U?SP1)$/i.test(supplied) ? 'SP1' : 'FA1';
  else return AUCTION_SET_DEFINITIONS.some(s => s.id === supplied) ? supplied : 'OTHER';
  return (player.uncapped ?? card.uncapped ?? /^U/.test(supplied)) ? 'U' + base : base;
}

export function setCards(cards, seeds = []) {
  const byId = new Map();
  for (const c of Object.values(cards)) {
    if (c.kind && (!byId.has(c.id) || (c.bowl_balls || 0) > (byId.get(c.id).bowl_balls || 0))) byId.set(c.id, c);
  }
  const marquees=new Map(seeds.filter(p=>['M1','M2'].includes(p.category)).map(p=>[cards[p.key]?.id || p.key.split(':')[0],p.category]));
  return Object.fromEntries(Object.entries(cards).map(([key,c]) => [key, {...c, marqueeSet:marquees.get(c.id), kind:byId.get(c.id)?.kind || c.kind, type:byId.get(c.id)?.type || c.type}]));
}

export function preparePool(pool, cards, start = 0, mode = "") {
  const completed = pool.slice(0, start);
  const pending = pool.slice(start).map(p => ({...p, set:setId(p, cards[p.key], mode), category:setId(p, cards[p.key], mode)}));
  pending.sort((a,b) => AUCTION_SET_DEFINITIONS.findIndex(s=>s.id===a.set) - AUCTION_SET_DEFINITIONS.findIndex(s=>s.id===b.set));
  return [...completed,...pending];
}

export function setProgress(room, cards) {
  const sold = new Map((room.soldList || []).map(p=>[p.key,p]));
  const unsold = new Set((room.unsoldList || []).map(p=>p.key));
  const current = room.pool?.[room.lotIndex];
  const rows = [...new Map((room.pool || []).map(p=>[p.key,p])).values()].map(p=>{
    const sale=sold.get(p.key);
    const status=sale?'sold':unsold.has(p.key)?'unsold':room.phase==='room' && current?.key===p.key?'active':(room.phase==='summary' || room.auctionEnded)?'not-offered':'upcoming';
    return {player:p,set:setId(p,cards[p.key],room.mode),status,sale};
  });
  return AUCTION_SET_DEFINITIONS.map(s=>{
    const players=rows.filter(p=>p.set===s.id);
    return {...s,players,total:players.length,sold:players.filter(p=>p.status==='sold').length,unsold:players.filter(p=>p.status==='unsold').length,remaining:players.filter(p=>['active','upcoming'].includes(p.status)).length,current:room.phase==='room' && current && setId(current,cards[current.key],room.mode)===s.id};
  });
}
