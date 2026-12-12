// Ball-by-ball T20 match engine. No dependencies; runs in Node and in the browser.
//
//   import { createSim } from "./engine.mjs";
//   const sim = createSim(data);                       // data = sim/data.json
//   const match = sim.match({ home, away, venue, seed });
//
// A team is { name, players: [12 card keys in batting order] }. The 12th man works as the Impact Player:
// v3 nominates a starting XI after the toss and exchanges one player at the break.
//
// Every ball starts from the league-average ball for that phase and is adjusted, in order, by:
// batter (level, style, phase shape) -> bowler (same) -> ground (phase, bowler type, batter hand, innings,
// sixes and fours; the best players are affected less by conditions that are against them) -> batter-v-bowler-type match-up -> each player's record at the ground -> match situation.
// The same seed always replays the same match.

import {playerOfMatch} from './match-awards.mjs';
const PHASES = ["powerplay", "middle", "death"];
const RUNS = [0, 1, 2, 3, 4, 5, 6];
const phaseOf = over => (over < 6 ? 0 : over < 15 ? 1 : 2);
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
import profiles from './profiles-v3.mjs';
import {nominate} from './impact.mjs';
import {slotDrop} from '../app/rules.mjs';
export const SIMULATION_VERSION = 3;
const style=p=>profiles[p.id+':'+p.season]??[1,1,1,1,1,1,1];

// Centered, rating-independent form: most days are ordinary; both tails remain possible.
export function matchDayForm(rand, version=SIMULATION_VERSION) {
  return version===1 ? .97+rand()*.06 : 1+.30*(rand()+rand()-1);
}

// Checked against archive fixtures by tests/simulation-calibration.mjs.
export const TUNE = {
  runOut: 0.06,            // share of dismissals that are run-outs (not credited to the bowler)
  legBye: 0.028,           // chance a legal ball also yields a bye or leg-bye (about 3 runs an innings, as in real matches)
  venueAdj: 130,           // a player's ground record is in runs per 100 balls; divide by this to get a multiplier
  runs: 1.03, wickets: 1.0, // final calibration of scoring and dismissals against real matches
  // the shape of an innings: powerplay / middle (overs 7-15) / death (16-20) scoring and wickets, set so simulated
  // phase totals match real ones (the match-situation rules below otherwise make the middle too quick and the death too slow)
  phaseRuns: [1, 0.94, 1.05], phaseWkts: [1, 1.09, 0.95],
  class: 0.35,             // share of a ground's hostile conditions that the very best players shrug off (none below 85, all of it at 99)
  chaseDeath: 1.06,        // death-overs scoring when chasing: the chase rules set most of the pace there; this keeps chases winning about half
  pitchOfTheDay: 0.08,     // match-to-match variation in how the surface plays (real grounds are not the same every night)
  pitchLean: 0.05,         // and in whom it helps: on a given night the same square turns a little more, or carries a little more for the quicks
  wicketsInHand: [0.06, 0.20],   // scoring / risk change when a side has more wickets in hand than usual
  rebuild: 0.48,           // how much risk a side cuts out when it has fewer wickets in hand than usual
  chase: [0.10, 0.40],     // scoring / risk change per unit of required-rate pressure
  rotation: 0.8,           // how much a captain's bowling plan varies from match to match (0 = the same plan every night, which
                           // handed two bowlers a side every death over and produced 40-wicket seasons)
  parRate: 10.5, chemistry: 0.008,           // required rate (runs an over) at which a chase feels neutral
};

// Exponential tilting preserves the observed run distribution while matching the requested mean.
export function runWeights(weights,target) {
  const goal=clamp(target,.05,5.8);let lo=-8,hi=8;
  for(let n=0;n<14;n++){
    const tilt=(lo+hi)/2;let sum=0,runs=0;
    for(let i=0;i<RUNS.length;i++){const w=weights[i]*Math.exp(tilt*RUNS[i]);sum+=w;runs+=RUNS[i]*w;}
    if(runs/sum<goal)lo=tilt;else hi=tilt;
  }
  return weights.map((w,i)=>w*Math.exp((lo+hi)/2*RUNS[i]));
}

// Bowling skill changes credited dismissals, not the batter's separate run-out risk.
export function dismissalChances(batterRisk,bowlerStrength,runOutShare){
  const weight=runOutShare+(1-runOutShare)*bowlerStrength;
  return {total:clamp(batterRisk*weight,.004,.3),runOutGivenDismissal:runOutShare/weight};
}

export function rng(seed) {   // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function createSim(data, tuning=TUNE) {
  const TUNE=tuning;
  const card = key => {
    const c = data.cards[key];
    if (!c) throw new Error(`unknown card ${key}`);
    return { key, id: c.id || key.split(':')[0], ...c };
  };

  // 12 named players -> who bats (11) and who bowls (11), by the Impact Player rule
  function sides(team,version=SIMULATION_VERSION) {
    // team.chem (optional): { key: level } from the draft's chemistry rule; each level lifts scoring and tightens bowling a little
    // team.shift (optional): { key: rating points } a batter gives up for batting away from his usual place
    const L = data.levels;
    const squad = team.players.map(card).map(p => {
      const lift = 1 + TUNE.chemistry * (team.chem?.[p.key] ?? 0), drop = version===3?0:(team.shift?.[p.key] ?? 0) / (L?.spread ?? 15);
      const rm = p.rm * lift * Math.exp(-(L?.bat[0] ?? 0.08) * drop);
      const om = p.om * Math.exp((L?.bat[1] ?? 0.2) * drop);
      const em = p.em / lift;
      const wm = p.wm ?? 1.0;

      return { ...p, rm, om, em, wm };
    });
    if (squad.length !== 12) throw new Error(`${team.name}: a squad is 12 players, got ${squad.length}`);
    if (new Set(squad.map(p => p.id)).size !== 12) throw new Error(`${team.name}: the same player appears twice`);
    if (squad.filter(p => p.overseas).length > 4) throw new Error(`${team.name}: more than 4 overseas players`);
    if(version===3){
      const xi=nominate(squad,team.bowl);
      xi.batting=xi.batting.map((p,i)=>{
        const d=(slotDrop(p,i)??0)/15;
        return {...p,rm:p.rm*Math.exp(-.08*d),om:p.om*Math.exp(.2*d)};
      });
      return {name:team.name,toss:team.toss,roles:team.bowl,...xi};
    }
    const weakestBat = [...squad].sort((a, b) => (a.bat ?? 0) - (b.bat ?? 0))[0];
    const weakestBowl = [...squad].filter(p => p !== weakestBat).sort((a, b) => (a.bowl ?? 0) - (b.bowl ?? 0))[0];
    return { name: team.name, toss: team.toss, roles: team.bowl, batting: squad.filter(p => p !== weakestBat), bowling: squad.filter(p => p !== weakestBowl) };
  }

  // Who bowls each over. The five best bowlers share all 20 overs (four each, never two in a row), each used
  // where he is strongest: death overs are assigned first, then the powerplay, then the middle.
  // A sixth or seventh bowler is only brought in when five cannot cover the innings.
  //
  // roles (optional): the manager's own plan, { cardKey: "pp" | "mid" | "death" | "off" }. A bowler given a phase bowls
  // there first and is kept out of the other phases as far as the overs allow (he still has four overs, and a phase
  // may need more hands than were named for it). "off" rests him unless the side cannot find 20 overs without him.
  function bowlingPlan(bowlers, rand = () => 0.5, roles = {}) {   // no random source: the plan with no wobble
    const want = p => ({ pp: 0, mid: 1, death: 2 })[roles?.[p.key]], off = p => roles?.[p.key] === "off";
    const ranked = [...bowlers].sort((a, b) => off(a) - off(b) || (want(b) != null) - (want(a) != null) || (b.bowl ?? 0) - (a.bowl ?? 0));
    const named = ranked.filter(p => want(p) != null).length;
    // captains do not use the same plan every night: each bowler's worth in each phase wobbles a little from match to match,
    // so the death overs (where wickets are cheapest) are shared around instead of going to the same two men all season
    const mood = new Map(bowlers.map(p => [p, [0, 1, 2].map(() => TUNE.rotation * (rand() - 0.5))]));
    const value = (p, ph) => -Math.log((p.em ?? 1.0) * (p.pe?.[ph] ?? 1.0)) + 0.5 * Math.log((p.wm ?? 1.0) * (p.pw?.[ph] ?? 1.0)) + mood.get(p)[ph] + (want(p) == null ? 0 : want(p) === ph ? 3 : -3);
    const order = [19, 18, 17, 16, 0, 1, 2, 3, 4, 5, 15, 6, 7, 8, 9, 10, 11, 12, 13, 14];
    for (const size of [5, 6, 7].filter(n => n >= Math.min(7, named))) {   // everyone the manager named a phase for is in the attack
      const pool = ranked.slice(0, size), quota = new Map(pool.map(p => [p, 4])), plan = new Array(20).fill(null);
      let budget = 20000;   // search steps before giving up on this pool
      const fill = i => {
        if (i === order.length) return true;
        if (--budget < 0) return false;
        const over = order[i], ph = phaseOf(over);
        const ok = pool.filter(p => quota.get(p) > 0 && plan[over - 1] !== p && plan[over + 1] !== p).sort((a, b) => value(b, ph) - value(a, ph));
        for (const p of ok) {
          plan[over] = p; quota.set(p, quota.get(p) - 1);
          if (fill(i + 1)) return true;
          plan[over] = null; quota.set(p, quota.get(p) + 1);
        }
        return false;
      };
      if (pool.length >= 5 && fill(0)) return plan;
    }
    throw new Error("could not fill 20 overs: the side needs at least five bowlers");
  }

  function innings({ bat, bowl, venue, rand, target = null, second = false, maxOvers = 20, maxWickets = 10, pitch = 1, lean = 0, engineVersion=SIMULATION_VERSION, forms }) {
    const modern=engineVersion===3;
    const attack=modern?bowl.bowling.filter(b=>b.bowl!=null && (b.role==='bowler'||b.bowl_balls>=60||bowl.roles?.[b.key])):bowl.bowling;
    const plan = maxOvers===1 && modern ? [bowl.bowling[0]] : bowlingPlan(attack.length>=5?attack:bowl.bowling, rand, bowl.roles);
    let free=false, lastFall=-20;
    const notes={};
    const order = bat.batting;
    const B = order.map(p => ({ player: p, runs: 0, balls: 0, fours: 0, sixes: 0, out: null }));
    const W = new Map();
    const figures = p => W.get(p) ?? W.set(p, { player: p, balls: 0, runs: 0, wickets: 0 }).get(p);
    let score = 0, wickets = 0, legal = 0, striker = 0, other = 1, next = 2;
    const fall = [], overs = [], log = [];   // log: every ball as [batter, bowler, code] for the match centre
    const v = venue;
    const innF = second && v ? [v.innings.second.runs / v.overall.runs, v.innings.second.wkts / v.overall.wkts] : [1, 1];
    const form=key=>{
      if(!forms)return matchDayForm(rand,engineVersion);
      if(!forms.has(key)){
        const daily=matchDayForm(rand,engineVersion);
        forms.set(key,modern?1+.85*(daily-1):daily);
      }
      return forms.get(key);
    };

    for (let over = 0; over < maxOvers; over++) {
      if(modern && maxOvers>1){
        // Exchange future overs only within a phase, preserving quotas and reservations.
        const p=B[striker].player;
        const value=b=>Math.log((b.em??1)*(b.pe?.[phaseOf(over)]??1)*(p.mu?.[b.type]?.[0]??1))-
          .4*Math.log((b.wm??1)*(b.pw?.[phaseOf(over)]??1))+(plan[over-2]===b ?0.04:0)
          +(b.kind==='spin'?-lean:lean);
        let best=over;
        for(let j=over+2;j<20 && phaseOf(j)===phaseOf(over);j++){
          if([plan[over-1],plan[over+1]].includes(plan[j]) || [plan[j-1],plan[j+1]].includes(plan[over]))continue;
          if(value(plan[j])+.04<value(plan[best]))best=j;
        }
        [plan[over],plan[best]]=[plan[best],plan[over]];
      }
      const bowler = plan[over], fig = figures(bowler), ph = phaseOf(over), base = data.base[ph];
      const vk = v?.[bowler.kind]?.[PHASES[ph]] ?? {}, today = Math.exp(bowler.kind === "spin" ? lean : -lean);   // the day's lean, for or against this kind of bowling
      const vRuns = (vk.runs ?? v?.phase[PHASES[ph]].runs ?? 1) / today, vWkts = (vk.wkts ?? v?.phase[PHASES[ph]].wkts ?? 1) * today;
      let ballsThisOver = 0, runsThisOver = 0, extras = 0;
      while (ballsThisOver < 6) {
        const bs=modern?style(bowler):null, fatigue=modern?fig.balls/24:0;
        const draw=extras<4?rand():1, wide=base.wide*(modern?bs[5]*(.96+.1*fatigue):1);
        if (extras < 4 && draw < wide) { score++; fig.runs++; runsThisOver++; extras++; log.push([B[striker], fig, "w"]); if (target !== null && score >= target) break; continue; }
        const b = B[striker], p = b.player;
        const nb=modern && extras<4 && draw<wide+.0042*bs[6];
        const protectedBall=free||nb;
        if(nb){
          free=true; extras++; score++; fig.runs++; runsThisOver++;
          notes[log.length]='no-ball';
          if(target!==null && score>=target){log.push([b,fig,'n']);break;}
        }else if(free){notes[log.length]='free hit';free=false;}
        // match-ups: his record against this type of bowling, and on top of it his own record against this very bowler (data.h2h), where the two have met enough for it to mean something
        const bType = bowler.type || (bowler.kind === "spin" ? "off spin" : "right-arm pace");
        const type = (p.mu && p.mu[bType]) ? p.mu[bType] : [1, 1], pair = data.h2h?.[p.id]?.[bowler.id], muRun = type[0] * (pair?.[0] ?? 1), muOut = type[1] * (pair?.[1] ?? 1);
        const batHere = (p.vn?.[v?.name]?.[0] ?? 0) / TUNE.venueAdj, bowlHere = (bowler.vn?.[v?.name]?.[1] ?? 0) / TUNE.venueAdj;
        // match situation: wickets in hand against the usual, and required rate when chasing
        const usual = 10 - 6 * Math.pow(legal / (maxOvers * 6), 1.2);
        const spare = clamp((10 - wickets - usual) / 3, -1, 1);
        let iRun = TUNE.runs * (target !== null && ph === 2 ? TUNE.chaseDeath : TUNE.phaseRuns[ph]) * pitch * (1 + TUNE.wicketsInHand[0] * spare), iOut = TUNE.wickets * TUNE.phaseWkts[ph] / pitch * (1 + (spare < 0 ? TUNE.rebuild : TUNE.wicketsInHand[1]) * spare);
        if (target !== null) {
          const left = maxOvers * 6 - legal, need = target - score;
          const pressure = clamp((need / left * 6 - TUNE.parRate) / 6, -0.5, 1);
          iRun *= 1 + TUNE.chase[0] * pressure; iOut *= 1 + TUNE.chase[1] * pressure;
        }
        if(modern){
          const settled=1-Math.exp(-b.balls/10);
          const rebuild=legal-lastFall<6 && ph!==2 && spare<0;
          const urgency=target===null?0:clamp(((target-score)*6/(maxOvers*6-legal)-9)/6,-1,1);
          const intent=.5*spare+.35*urgency+(ph===2?.25:0)-(rebuild?.35:0);
          iRun*=(second?1.023:1)*clamp(.942+.055*settled+.045*intent+.025*fatigue,.9,1.1);
          iOut*=(rebuild?.87:1)*clamp(1.065-.10*settled+.12*intent-.025*fatigue,.85,1.2);
        }
        // class tells: a top batter is hurt less by a bowler-friendly ground, a top bowler less by a flat one
        const batClass = 1 - TUNE.class * clamp(((p.bat ?? 0) - 85) / 14, 0, 1), bowlClass = 1 - TUNE.class * clamp(((bowler.bowl ?? 0) - 85) / 14, 0, 1);
        const gRuns = 1 + (vRuns - 1) * (vRuns < 1 ? batClass : bowlClass), gWkts = 1 + (vWkts - 1) * (vWkts > 1 ? batClass : bowlClass);

        b.formMultiplier ??= form(`bat:${p.key}`);
        fig.formMultiplier ??= form(`bowl:${bowler.key}`);

        const batterRisk=base.out*(p.om??1)*(p.po?.[ph]??1)*gWkts*innF[1]*muOut*iOut/(engineVersion===1?1:b.formMultiplier);
        const bowlerStrength=(bowler.wm??1)*fig.formMultiplier*(bowler.pw?.[ph]??1);
        const dismissal=dismissalChances(batterRisk,bowlerStrength,data.simulation?.extras.runOut??TUNE.runOut);
        if(!nb){ballsThisOver++;legal++;fig.balls++;}
        b.balls++;
        if (!nb && rand() < dismissal.total*(protectedBall?dismissal.runOutGivenDismissal:1)) {
          wickets++;
          const runOut = protectedBall || rand() < dismissal.runOutGivenDismissal;
          if (!runOut) fig.wickets++;
          lastFall=legal;
          const kind=modern&&!runOut?rand():1;
          b.out = kind<.68?'caught b '+bowler.name:kind<.75?'lbw b '+bowler.name:kind<.82&&bowler.kind==='spin'?'st b '+bowler.name:runOut ? "run out" : `b ${bowler.name}`;
          log.push([b, fig, runOut ? "R" : "W"]);
          fall.push({ wicket: wickets, score, over: `${over}.${ballsThisOver}`, batter: p.name });
          if (wickets >= maxWickets || next >= order.length) break;
          striker = next++;
          continue;
        }
        // scoring: tilt the phase's run distribution so its average moves by the combined multiplier
        const handRate = v && p.hand && v.hand?.[p.hand] ? v.hand[p.hand].runs / v.overall.runs : 1;
        const M = (p.rm ?? 1.0) * b.formMultiplier * (p.pr?.[ph] ?? 1.0) * ((bowler.em ?? 1.0) / fig.formMultiplier) * (bowler.pe?.[ph] ?? 1.0) * gRuns * innF[0] * muRun * (1 + batHere) * (1 - bowlHere)
          * handRate * iRun * (engineVersion===1?1:.98); // keep aggregate scoring calibrated with the wider form distribution
        // the ground first reshapes how runs come (more sixes at Chinnaswamy, more fours at Mohali) ...
        const w0 = RUNS.map(r => {
          const x = (base.runs[r] ?? 0) * (v && r === 4 ? v.overall.fours / v.overall.runs : v && r === 6 ? v.overall.sixes / v.overall.runs : 1);
          return x;
        });
        // Solve the tilted distribution's mean instead of using a linear approximation.
        if(modern){
          const a=style(p);
          w0[1]*=a[0]**.8;
          w0[4]*=(a[1]*bs[3])**.75;
          w0[6]*=(a[2]*bs[4])**.85;
        }
        const w=runWeights(w0,M*base.mean);
        const total=w.reduce((sum,x)=>sum+x,0);
        let pick = rand() * total, runs = 6;
        for (let i = 0; i < RUNS.length; i++) { pick -= w[i]; if (pick <= 0) { runs = RUNS[i]; break; } }
        const bye = !nb && runs === 0 && rand() < (data.simulation?.extras.legBye ?? TUNE.legBye) / base.runs[0] ? 1 : 0;   // only off a ball the batter did not score from
        if(bye && modern)notes[log.length]=rand()<.15?'bye':'leg bye';
        log.push([b, fig, nb?'n'+runs:bye ? "b" : String(runs)]);
        score += runs + bye; b.runs += runs; fig.runs += runs; runsThisOver += runs + bye;
        if (runs === 4) b.fours++; if (runs === 6) b.sixes++;
        if ((runs + bye) % 2) [striker, other] = [other, striker];
        if (target !== null && score >= target) break;
      }
      overs.push({ over: over + 1, bowler: bowler.name, runs: runsThisOver, score, wickets });
      if(wickets>=maxWickets || wickets>=order.length-1 || (target!==null && score>=target))break;
      [striker, other] = [other, striker];
    }
    const batting = B.filter((b,index) => b.balls || b.out || index===striker || index===other || log.some(row=>row[0]===b)), bowling = [...W.values()];
    // codes: "0".."6" runs off the bat, "w" wide, "b" leg bye, "W" wicket, "R" run out; batter and bowler are indexes into the lists below
    return { team: bat.name, score, wickets, balls: legal, overs: `${Math.floor(legal / 6)}.${legal % 6}`,
             ...(modern?{notes}:{}), batting, bowling, fall, byOver: overs, log: log.map(([b, f, c]) => [batting.indexOf(b), bowling.indexOf(f), c]) };
  }

  function match({ home, away, venue, seed = 1, engineVersion=SIMULATION_VERSION }) {
    if(![1,2,SIMULATION_VERSION].includes(engineVersion))throw new Error('Unsupported simulation version.');
    const rand = rng(seed);
    const forms=engineVersion===1?undefined:new Map();
    const v = venue ? data.venues[venue] : null;
    if (venue && !v) throw new Error(`unknown venue ${venue}`);
    const a = sides(home,engineVersion), b = sides(away,engineVersion);
    const tossWinner = rand() < 0.5 ? a : b;
    // team.toss: "bat" or "bowl" is that side's standing call if it wins the toss; without one the captain goes by the ground's history
    const byGround = rand() < (v ? v.scores.toss_field_first_pct / 100 : 0.6), fieldFirst = tossWinner.toss ? tossWinner.toss === "bowl" : byGround;
    const first = (tossWinner === a) === fieldFirst ? b : a, chasing = first === a ? b : a;
    // the surface on the day: above 1 is a flat pitch (more runs, fewer wickets), below 1 helps the bowlers
    const pitch = Math.exp((engineVersion===3?Math.min(.055,TUNE.pitchOfTheDay):TUNE.pitchOfTheDay) * Math.sqrt(-2 * Math.log(1 - rand())) * Math.cos(2 * Math.PI * rand()));
    // above 0 the surface is drier and helps spin (spinners cheaper and more dangerous, quicks the opposite); below 0 it has more in it for pace
    const lean = TUNE.pitchLean * Math.sqrt(-2 * Math.log(1 - rand())) * Math.cos(2 * Math.PI * rand());
    const pitchReport = (pitch > 1.05 ? "a flat pitch, full of runs" : pitch < 0.95 ? "a pitch with plenty for the bowlers" : "a typical pitch for this ground")
      + (lean > 0.04 ? ", drier than usual and turning" : lean < -0.04 ? ", with a tinge of green for the quicks" : "");
    const one = innings({ bat: first, bowl: chasing, venue: v, rand, pitch, lean, engineVersion, forms });
    const two = innings({ bat: chasing, bowl: first, venue: v, rand, target: one.score + 1, second: true, pitch, lean, engineVersion, forms });
    const impacts=engineVersion===3?[first,chasing].map(t=>{
      const battingFirst=t===first;
      const active=battingFirst?t.batting:t.bowling, after=battingFirst?t.bowling:t.batting;
      const diff=(x,y)=>x.find(p=>!y.some(q=>q.key===p.key));
      const out=diff(active,after),incoming=diff(after,active);
      return {team:t.name,out:out.name,in:incoming.name,outKey:out.key,inKey:incoming.key,active:after.map(p=>p.key)};
    }):null;
    let winner, result, superOver = null;
    if (two.score > one.score) { winner = chasing.name; result = `${winner} won by ${10 - two.wickets} wicket${10 - two.wickets === 1 ? "" : "s"} with ${120 - two.balls} ball${120 - two.balls === 1 ? "" : "s"} left`; }
    else if (two.score < one.score) { winner = first.name; result = `${winner} won by ${one.score - two.score} run${one.score - two.score === 1 ? "" : "s"}`; }
    else {   // tie: one-over eliminators until someone wins
      let left=chasing,right=first;
      const excluded=new Set(), previous=new Map();
      const decider=t=>{
        if(engineVersion!==3)return t;
        const active=t===first?t.bowling:t.batting;
        return {...t,batting:active.filter(p=>!excluded.has(p)).sort((a,b)=>b.rm*b.pr[2]-a.rm*a.pr[2]),
          bowling:active.filter(p=>previous.get(t)!==p).sort((a,b)=>(b.bowl??0)-(a.bowl??0))};
      };
      for (;;) {
        const x=decider(left),y=decider(right);
        if(x.batting.length<2||y.batting.length<2)throw Error('Super Over batting exhausted');
        const s1 = innings({ bat: x, bowl: y, venue: v, rand, maxOvers: 1, maxWickets: 2, engineVersion, forms });
        const s2 = innings({ bat: y, bowl: x, venue: v, rand, maxOvers: 1, maxWickets: 2, target: s1.score + 1, engineVersion, forms });
        superOver = { [left.name]: s1.score, [right.name]: s2.score };
        if (s1.score !== s2.score) { winner = s2.score > s1.score ? right.name : left.name; break; }
        if(engineVersion===3){
          for(const inn of [s1,s2])for(const b of inn.batting)if(b.out)excluded.add(b.player);
          previous.set(left,x.bowling[0]);previous.set(right,y.bowling[0]);
          [left,right]=[right,left];
        }
      }
      result = `Match tied; ${winner} won the Super Over`;
    }
    const best=playerOfMatch({innings:[one,two],winner});
    return { ...(impacts?{impacts}:{}), venue: venue ?? "neutral", seed, pitch: pitchReport, toss: `${tossWinner.name} won the toss and chose to ${fieldFirst ? "field" : "bat"}`,
             innings: [one, two], winner, result, superOver, playerOfMatch: { name: best.name, team: best.team }, ...(engineVersion===1?{}:{engineVersion}) };
  }

  return { match, innings, sides, bowlingPlan };
}
