import fs from "node:fs";
import { cleanSettings } from "../sim/settings.mjs";
import { SEASON_2026 } from "../app/auction-2026.mjs";
const data = JSON.parse(fs.readFileSync(new URL("../sim/data.json", import.meta.url), "utf8"));
Object.assign(data.cards, SEASON_2026.cards);
process.stdout.write(JSON.stringify(cleanSettings(JSON.parse(fs.readFileSync(0, "utf8")), data)));
