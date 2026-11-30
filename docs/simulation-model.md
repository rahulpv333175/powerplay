# Single-player controls and match model

Selected chips now use a solid franchise accent, contrasting dark text and a checkmark. The same state applies to home/away XIs, toss calls, bowling plans and matchday results. Selected-toggle text contrast is checked for all ten franchise palettes. New single-player drafts receive three rerolls; existing saved drafts retain their remaining count.

## Match strengths

`tools/build_simulation_model.py` reads the supplied Cricsheet ZIP and produces batting and bowling factors for each player-season in the powerplay, middle overs and death overs. The phase reference distributions and role priors use the archive's 2022–2026 deliveries. Match strengths use runs per ball, dismissal frequency, conceded runs per legal ball and credited wickets per legal ball. A forty-ball batting prior and sixty-ball bowling prior in each phase keep small samples from producing extreme strengths. Missing samples use role priors and remain unrated on the visible cards.

The engine no longer gives a special scoring floor, wicket protection or breakout bonus to players merely because their rating is below 82. A small match-day variation applies equally to all players. Run probabilities are tilted to the desired mean with a numerical solve, replacing the old linear approximation. Final partial overs and chases won on a wide are included in the result accounting. Credited dismissals and run-outs now have separate probability components, so increasing bowling strength does not also increase the underlying run-out risk. Both batters at the crease record an innings, including a non-striker who finishes on zero balls.

Venue, handedness, matchups, home/away team sheets, toss calls, bowling plans, batting position, chemistry and match situation continue to affect play. The same seed and model replay the same match. An older saved season is rebuilt using the updated engine on resume, so its recalculated results can differ from the old model.

## Retrospective checks

The fixture set includes 164 complete supported-ground matches from 2024–2026 where twelve covered player cards are available for each team. The checked run uses five fixed seeds per fixture: 820 simulations. The reference is a calibration check using the supplied archive, not an independent forecast test.

| Metric | Actual matches | Previous engine | Updated engine |
| --- | ---: | ---: | ---: |
| First innings mean | 193.46 | 203.12 | 195.17 |
| First innings wickets | 6.26 | 6.26 | 6.45 |
| Chase wins | 51.83% | 56.59% | 50.49% |
| First innings 10th percentile | 153 | 162 | 151 |
| First innings median | 196 | 199 | 194 |
| First innings 90th percentile | 235 | 252 | 242 |

The updated first-innings phase means are 59.87 / 80.68 / 54.63 runs, versus 57.29 / 81.09 / 55.09 in the actual fixtures. Forty-seven otherwise recent matches were excluded for unsupported grounds, missing twelve-card coverage or incomplete first innings. Full details are in `tools/data/simulation-fixtures.json`; before/after results are in the corresponding JSON reports.

Additional tests check 300 matches for legal ball/wicket limits, score reconciliation, bowling quotas, consecutive overs, final-over coverage, valid playback indexes and exact seeded replay. A separate 300-match comparison verifies that better performance factors help without eliminating upsets. Player-card statistics and displayed ratings are unchanged by the simulation model build.

The engine remains a probabilistic T20 game. It does not model injuries, weather interruptions, individual dismissal types or full no-ball/free-hit rules. Player-type and venue matchup evidence can span seasons; individual batting/bowling strength now follows the selected card season.

## Rebuilding and verifying

From the repository root, after rebuilding the statistics and ratings for a changed archive:

```text
python -B -X utf8 tools/build_simulation_model.py D:/DOWNLOADS/ipl_json.zip --apply
python -B -X utf8 tools/import_2026.py
node tests/simulation.mjs
node tests/simulation-calibration.mjs --check
node tests/card-stats.mjs
node tests/franchise-theme.mjs
```

The import rejects simulation evidence from a different archive hash. The generated model and validation fixtures are repository assets; no extra runtime package or archive download is required to play.


## Season statistics

The former Caps tab is now Statistics. Runs, wickets, batting average, strike rate, economy, sixes, fours and highest scores each show five rows initially, with an independent More/Less control for the top ten. Batting-rate tables require 50 balls; the average table also requires three dismissals. Economy requires ten overs. These thresholds are shown beside the tables and empty tables explain when nobody qualifies.

Tallies include league and playoff matches and exclude super overs. The same fantasy card used for different teams is counted separately for each team. Batting averages use dismissals, not innings; no dismissals produces a dash. Highest scores preserve not-out stars. Bowler tables include best figures. Stored snapshots preserve the expanded tallies; old snapshots without enough dismissal data do not invent batting averages. Ordinary local saves reconstruct the full season from its seed, so their statistics are rebuilt from the scorecards.

Run `node tests/season-statistics.mjs` to verify totals, rate calculations, not-outs, qualifications, snapshot recovery and independent five/ten-row rendering.
