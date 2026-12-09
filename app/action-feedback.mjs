export function bidBlockReason(room,team,lot,amount) {
  if(!lot)return 'Waiting for the next player.';
  if(room.paused)return 'Auction paused. Waiting for the host.';
  if(room.gavelCount!==0)return 'Bidding for this player is closing.';
  if(room.leadingTeam===team.code)return 'Your team already has the highest bid.';
  if(team.squad.length>=25)return 'Your squad is full.';
  if(lot.overseas && team.squad.filter(p=>p.overseas).length>=(room.maxOverseas||8))return 'Your overseas player limit is reached.';
  if(team.purse<amount)return 'Insufficient purse for this bid.';
  if(team.purse-amount<Math.max(0,18-team.squad.length-1)*.3)return 'Keep enough purse for your remaining squad places.';
  return '';
}
