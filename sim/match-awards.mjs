// Run/ball impact and wicket/economy impact, with the engine's 15% winner bonus.
export function playerOfMatch(match) {
  if(!match?.winner||match.innings?.length!==2)return null;
  const scores=new Map();
  const add=(row,team,points,active)=>{
    if(!active)return;
    const name=row.player?.name||row.player?.full||row.name;
    if(!name)return;
    const key=team+'|'+(row.player?.key||row.player?.id||name);
    const value=scores.get(key)||{key,name,team,points:0};value.points+=points;scores.set(key,value);
  };
  for(const [i,inn] of match.innings.entries()) {
    for(const b of inn.batting||[])add(b,inn.team,(b.runs||0)+.5*((b.runs||0)-(b.balls||0)),b.balls>0||b.runs>0);
    for(const b of inn.bowling||[])add(b,match.innings[1-i].team,(b.wickets||0)*25-.7*((b.runs||0)-1.35*(b.balls||0)),b.balls>0||b.wickets>0);
  }
  return [...scores.values()].map(p=>({...p,points:p.points*(p.team===match.winner?1.15:1)})).sort((a,b)=>b.points-a.points||a.key.localeCompare(b.key))[0]||null;
}
