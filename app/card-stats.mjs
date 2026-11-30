// Raw record totals remain integers. Rates use their own ball/dismissal counts.
export const cricketOvers = balls => `${Math.floor(balls / 6)}.${balls % 6}`;
const verifiedSeason = c => c.statsSource === 'Supplied Cricsheet archive' && c.statsScope === `IPL ${c.season}`;
export function cardMetrics(c) {
  const available=verifiedSeason(c) && c.statsAvailable===true;
  const rate=(n,d,digits=2)=>available&&d>0?(n/d).toFixed(digits):"–";
  return {runs:available?c.runs:"–",wickets:available?c.wkts:"–",average:rate(c.runs,c.outs),strikeRate:rate(100*c.runs,c.balls),economy:rate(6*c.conceded,c.bowl_balls),bowlingAverage:rate(c.conceded,c.wkts),bowlingStrikeRate:rate(c.bowl_balls,c.wkts),overs:available&&c.bowl_balls?cricketOvers(c.bowl_balls):"–"};
}
export function cardStatRows(c) {
  const m=cardMetrics(c);
  if(c.role==="all-rounder")return [["Runs",m.runs],["SR",m.strikeRate],["Wkts",m.wickets],["Econ",m.economy]];
  if(c.role==="bowler")return [["Wkts",m.wickets],["Econ",m.economy],["Avg",m.bowlingAverage]];
  return [["Runs",m.runs],["Avg",m.average],["SR",m.strikeRate]];
}
export const cardStatsLabel=c=>!verifiedSeason(c)?`Season statistics unavailable · IPL ${c.season}`:c.statsAvailable===false?`No ${c.season} IPL appearances in supplied archive`:c.statsScope;
