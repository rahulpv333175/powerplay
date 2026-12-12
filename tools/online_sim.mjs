import fs from "node:fs";
import { createSim, SIMULATION_VERSION } from "../sim/engine.mjs";
import { shifts } from "../app/rules.mjs";
import { createSeason } from "../sim/league.mjs";

const input = JSON.parse(fs.readFileSync(0, "utf8"));
// New rooms already supply every selected card and the shared match tables.
const data = input.context ? {...input.context, cards:{}} : JSON.parse(fs.readFileSync(new URL("../sim/data.json", import.meta.url), "utf8"));
Object.assign(data.cards, input.cards || {});
const sim = createSim(data);
for (const team of input.teams) {
  const line = keys => keys.map(key => ({ key, ...data.cards[key] }));
  team.shift = shifts(line(team.players));
  if (team.away?.players) team.away.shift = shifts(line(team.away.players));
}

const s = createSeason(sim, input.teams, {
  seed: input.seed || 1,
  restore: input.restore || null,
  engineVersion: input.engineVersion ?? (input.restore ? (input.restore.engineVersion??1) : SIMULATION_VERSION),
});

const playedMatches = [];
if (input.action === "play") {
  if (input.all) {
    const startLeagueDone = s.leagueDone;
    while (!s.done && (startLeagueDone || !s.leagueDone || input.teams.length === 2)) {
      playedMatches.push(...s.playNext());
      if (!startLeagueDone && s.leagueDone && input.teams.length > 2) break;
    }
  } else if (!s.done) {
    playedMatches.push(...s.playNext());
  }
}

const up = s.upcoming();
process.stdout.write(
  JSON.stringify({
    restore: s.state(),
    standings: s.standings(),
    orangeCap: s.orangeCap(),
    purpleCap: s.purpleCap(),
    upcoming: up ? { stage: up.stage, fixtures: up.fixtures } : null,
    last: playedMatches,
    leagueDone: s.leagueDone,
    done: s.done,
    champion: s.champion,
  })
);
