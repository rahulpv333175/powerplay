// Older saves have no version; catalog aliases remain valid keys.
export function readPlayback(storage, key, length) {
  try {
    const entries=JSON.parse(storage.getItem('powerplay-playback-v2'));
    const saved=(Array.isArray(entries)?entries.find(entry=>entry?.key===key):null) ?? JSON.parse(storage.getItem('powerplay-playback-v1'));
    if(saved?.key===key && Number.isInteger(saved.index) && saved.index>=0 && saved.index<=length)return saved;
  } catch {}
  return null;
}

export function writePlayback(storage, checkpoint) {
  try {
    const entries=JSON.parse(storage.getItem('powerplay-playback-v2'));
    const previous=Array.isArray(entries)?entries.filter(entry=>entry && typeof entry.key==='string'):[];
    const seen=checkpoint.seen || checkpoint.completed || previous.find(entry=>entry.key===checkpoint.key)?.seen;
    storage.setItem('powerplay-playback-v2',JSON.stringify([...previous.filter(entry=>entry.key!==checkpoint.key),{...checkpoint,seen:!!seen}].slice(-32)));
  } catch {}
}

export function validSavedGame(s, data, packs) {
  if (!s || typeof s !== 'object' || Array.isArray(s) || (s.saveVersion != null && s.saveVersion !== 1)) return false;
  if(s.engineVersion!=null && ![1,2,3].includes(s.engineVersion))return false;
  if (!['draft', 'squad', 'season', 'match'].includes(s.screen)) return false;
  const keys = xs => Array.isArray(xs) && xs.every(k => typeof k === 'string' && data.cards[k]);
  if (s.auctionTeams) {
    if (!Array.isArray(s.auctionTeams) || s.auctionTeams.length < 2 || s.auctionTeams.length > 10 ||
      !s.auctionTeams.every(t => t && typeof t.name === 'string' && keys(t.players) && t.players.length === 12)) return false;
  } else {
    if (!keys(s.picks) || s.picks.length > 12 || !Array.isArray(s.slots) || s.slots.length !== 12 ||
      !s.slots.every(k => k === null || (typeof k === 'string' && s.picks.includes(k)))) return false;
    if (new Set(s.picks).size !== s.picks.length || new Set(s.slots.filter(Boolean)).size !== s.slots.filter(Boolean).length) return false;
    if (!Array.isArray(s.used) || !s.used.every(id => packs.some(p => p.id === id))) return false;
    if (s.screen === 'draft' && (!packs.some(p => p.id === s.pack) || !Number.isInteger(s.rerolls) || s.rerolls < 0)) return false;
    if (s.screen !== 'draft' && (!keys(s.order) || s.order.length !== 12 || new Set(s.order).size !== 12 || !s.order.every(k => s.picks.includes(k)))) return false;
    if (s.awaySlots != null && (!keys(s.awaySlots) || s.awaySlots.length !== 12 || new Set(s.awaySlots).size !== 12 || !s.awaySlots.every(k => s.picks.includes(k)))) return false;
    if (['season', 'match'].includes(s.screen) && (!Array.isArray(s.opponents) || !s.opponents.length || !s.opponents.every(t => data.teams[t]))) return false;
  }
  if (['season', 'match'].includes(s.screen) &&
    (!Number.isInteger(s.seasonSeed) || !Number.isInteger(s.played) || s.played < 0 || s.played > 100 || typeof s.name !== 'string')) return false;
  return true;
}

export function validAuctionSave(s, cards) {
  const player = p => p && typeof p.key === 'string' && cards[p.key];
  return !!(s && typeof s === 'object' && !Array.isArray(s) &&
    Array.isArray(s.pool) && s.pool.every(player) &&
    ['history', 'soldList', 'unsoldList'].every(field => Array.isArray(s[field])) &&
    Number.isInteger(s.lotIndex) && s.lotIndex >= 0 && s.lotIndex <= s.pool.length &&
    s.franchises && s.franchises[s.userTeam] && Object.values(s.franchises).every(f =>
      f && typeof f.name === 'string' && Number.isFinite(f.purse) && Array.isArray(f.squad) && f.squad.every(player)));
}
