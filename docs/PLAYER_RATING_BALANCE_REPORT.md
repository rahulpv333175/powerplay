# Team-season gameplay balance

[Final local verification results](TEAM_BALANCE_VERIFICATION.md) cover data, gameplay and browser checks.

The latest policy is `team-season-six-v1` (8 December 2026), applied after the v7 performance model. Every one of the 166 playable franchise-season packs now has at least six distinct 80+ players: three specialist batters and three specialist bowlers. The top three evidenced specialists in each discipline receive minimums of 84, 82 and 80. Stronger existing ratings stay unchanged. This explicitly meets the requested minimum even for poor seasons; it is a gameplay floor, not a claim about real performance. No unplayed season or missing delivery evidence is invented.

Adjusted cards retain `performanceRatings` and `performanceStrengths`; their details show the original and gameplay OVR separately. Match strengths receive the same bounded rating-to-strength translation used by admin settings, so the change affects gameplay as well as display. Rebuilding restores the baseline first, preventing compounded boosts. Card keys, source statistics, preferred positions and saved-game references are preserved.

KXIP 2016 now offers Sandeep Sharma 89, Murali Vijay 84, Axar Patel 82, Shaun Marsh 82, Glenn Maxwell 80 and Mohit Sharma 80.

Membership is checked against the supplied Cricsheet match archive for historical seasons and supplied final/starting contracts for 2026. Historical franchise names are normalized. Kulwant Khejroliya 2025 is corrected to Gujarat Titans; current contracted players use their supplied 2026 franchise, and unassigned players without 2026 appearances have no invented team. Alias keys remain available for saves but appear only once in draft offers. Draft cards sort by descending gameplay OVR; all-time XIIs keep batting order, six batters, one all-rounder, five bowlers, a keeper and at most four overseas players.

[Complete machine-readable audit](TEAM_SEASON_AUDIT.json) and [all 166 packs](TEAM_SEASON_RATING_BALANCE.csv) include the source hash, original/adjusted strong-player counts and membership/order errors. Zero errors were found across 3,859 cards and ten all-time XII teams. The 820-match calibration passes: first-innings mean 196.84 versus archive 193.46, chase wins 48.29% versus 51.83%. The supplied archive/roster is the verification boundary, not a live external roster feed.

Regenerate with `python tools/rate_cricsheet.py`, then run `python tools/audit_ratings.py`, `python tools/audit_team_seasons.py`, `python tests/test_team_balance.py`, and `node tests/team-balance.mjs`. Admin overrides can deliberately change the generated defaults. Existing local gameplay saves adopt the new catalog after reloading; completed results are retained.

## Earlier performance-model changes

# Player rating balance report

## Finding

The current update uses `powerplay-ovr-v7`: the existing v6 contribution floor plus a monotonic batting-scale calibration. It derives season-aware batting and bowling contribution from Cricsheet ball-by-ball evidence, shrinks sparse samples toward league expectations, maps disciplines to a bounded display scale, and records uncertainty/provenance. Do not inflate ratings globally to solve draft depth.

The held-out validation has 1,536 samples. The separate predictive evaluation remains at Spearman correlation 0.1474, 0.1444 for the career baseline, and 0.1152 for the recent-season baseline. High-confidence samples score 0.199; low-confidence samples score 0.0102. This is a modest ranking signal, not a precise forecast. Full data and methodology are in `docs/rating-model.md` and `tools/data/rating-validation.json`.

The current audit checks both base and 2026 cards against the rating model and archived season statistics, cross-mode identity consistency, rating bounds, and evidence years. `tools/audit_ratings.py` passed in the local baseline. The retrospective batting contribution floor described below is the rating change in this update.

## Comparison file

`PLAYER_RATING_COMPARISON.csv` compares the eight archived v3 benchmark examples with their current card values. The repository does not retain a complete v3 card export, so that sample must not be read as a whole-pool before/after estimate. Current complete model validation is the stronger evidence source.


## Earlier v6 batting contribution floor

Historical batting cards (season evaluation context only) now have a transparent contribution floor when the target season has at least 150 runs and 100 balls. The floor rewards batting average above 20 (up to 12 points) and strike rate relative to that year's league scoring rate (up to 5 points), starting at 70 and capped at 87. Existing stronger ratings remain intact. This is a gameplay calibration choice, not a newly fitted predictive model. It never uses team wins, franchise identity or future seasons. No good card is invented for a team without sufficient evidence.

KKR 2009 examples: Brad Hodge 78 â†’ 80; Morne van Wyk 77 â†’ 86. Rating audit covers all 3,859 base and modern cards, including mirrored auction pool and retention entries. Calibration after the adjustment: 820 matches, mean first innings 197.02 versus archive 193.46; chase win rate 49.76% versus archive 51.83%. All existing calibration gates pass. Predictive superiority of this floor over the previous rating model has not been established.


## Current v7 performance based calibration

On 8 December 2026, the batting display score receives `min(5, max(0, (score - 65) * 0.2))` before rounding and the existing 99-point cap. Bowling scores remain unchanged. This is applied in the shared model to every season and the auction evaluation context, not as per-name or per-franchise overrides. It preserves the ordering of unrounded batting performance scores; rounding/capping can create ties. No missing evidence is invented, role labels and archive statistics are unchanged, and existing uncertainty intervals are rebuilt around the new display value.

Among draft-eligible cards in actual team-season packs:

| Specialist role | 80+ before | 80+ after | 85+ before | 85+ after | 90+ before | 90+ after |
| --- | --- | --- | --- | --- | --- | --- |
| Batter | 292 | 403 | 139 | 233 | 37 | 119 |
| Bowler | 382 | 382 | 255 | 255 | 117 | 117 |

At the v7 stage, historical squads were not forced to meet a strong-player quota. The latest gameplay policy above adds the requested minimum; the current CSV reports original and gameplay 80+ counts. These counts are card-seasons, not distinct people; multiplayer exclusivity still applies across seasons.

`python tools/rate_cricsheet.py` regenerates historical and modern cards, pool/retention copies, rating metadata, and all-time XIs; `python tools/audit_ratings.py` checks all 3,859 cards against that model and source archive. The 820-match calibration gate passes after rebuilding (first-innings mean 197.22, chase win rate 49.15%). Match scoring strengths remain derived from archived performance; the rating change is not an arbitrary run-scoring multiplier. Improved predictive accuracy has not been established for this display calibration.
