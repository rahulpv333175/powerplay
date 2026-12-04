# Flexible position system report

## Audited implementation

Flexible positions already exist in `app/rules.mjs` and `online_rules.py`. Player cards carry natural and alternate positions. The rules expose allowed slots and a position cost; open-slot calculation checks whether the remaining squad can still meet bowler and keeper requirements. Specialist bowlers are restricted to bowling places and Impact; auction lineups intentionally retain their separate eligibility behavior.

Lineup screens rate players at their assigned batting position. The selected XI's position shifts flow to `sim/engine.mjs`, which adjusts batting effectiveness once at the shared simulation layer. Bowling and keeping are not reduced by the batting-position penalty. Multiplayer API validation uses the same position rules for ordinary drafted rooms.

## Verification and caveats

The complete rule and simulation regression suites passed locally, including positional assignment, swap eligibility, and simulation checks. The ten-browser match test also confirmed that shared match results converge independently of client playback.

This task did not replace the existing suitability model or recalibrate its historical coefficients. Historical position records are an imperfect proxy for suitability, and rare positions may have thin evidence. The auction path intentionally permits its existing role-based lineup behavior; keep that distinction when making future changes.


## Expanded displacement and specialist bowling correction

Batters and all-rounders may use existing historical spots or move at most two places from their nearest natural position, within the role's batting range (batter through No. 7, all-rounder through No. 8). Specialist bowlers retain No. 8–11 and Impact. Moving up costs 3/9 batting points for one/two places; moving down costs 2/7. Opening slots share the opener position. Existing natural and historical alternate positions remain compatible.

Rated specialist bowlers count as bowling options even when their season workload is below 60 balls. Part-time options still need 60 balls. Matt Henry and Swapnil Singh 2017 are regression fixtures for legal first picks. This corrects the misleading shortage warning without removing the five-bowler lineup requirement.

The multiplayer Node simulation entry point now derives shifts for home and away orders using the same JavaScript rules as solo. Previously these shifts were omitted there. Existing cached results are retained, while newly generated fixtures apply the penalty. Every stored card's Python and JavaScript allowed positions are compared by an automated parity test.
