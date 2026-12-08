# Player rating model: context-runs-v1

Every card from 2008â€“2026 uses this model. It replaces weighted averages of runs,
average, strike rate and wicket totals, and removes selection of a player's best
seasons. Ratings are game estimates of IPL contribution, not official ICC ratings.

## Research basis

- [ESPNcricinfo: how Smart Stats works](https://www.cricinfo.com/story/explainer-how-smart-stats-works-1178326)
  explains why runs and wickets need match context, and why converting wickets to
  runs permits a common contribution scale. Its proprietary pressure index is
  **not** reproduced here.
- [ICC: about rankings](https://www.icc-cricket.com/rankings/about) describes a moving
  performance average and situation-sensitive calculations. We do not import
  international rankings into an IPL database or claim to implement ICC's algorithm.
- [Lawrence D. Brown, 2008](https://arxiv.org/pdf/0803.3697), *In-season prediction of
  batting averages: a field test of empirical Bayes and Bayes methodologies*, tests
  shrinkage against later observations. This is baseball research supporting the
  estimation principle, not validation of our cricket implementation.
- [Cricsheet JSON specification](https://cricsheet.org/format/json/) defines the
  delivery, extras, registry and dismissal data used by our implementation.

## Contribution rather than arbitrary statistic weights

The supplied 1,243-match archive is the performance source. A baseline is estimated
for season, innings, phase (overs 1â€“6, 7â€“15, 16â€“20), wickets lost (0â€“2, 3â€“5, 6+),
and venue. Expectations exclude the entire match being scored, so a player's own
match cannot establish its own benchmark. Sparse wicket-state groups pool toward
the season/innings/phase baseline with 300 deliveries; sparse venue groups use
600 deliveries. Those pooling constants are transparent modelling choices, not
parameters copied from the cited systems.

For each phase, the cost of losing a wicket is estimated by regressing first-innings
runs remaining on wickets lost, within the same year and over. Only complete
first innings through 2020 are used. This is an observational estimate, not proof
of a wicket's causal value. It naturally gives less value to a wicket near the end
of an innings than an early wicket.

For each delivery:

```text
batting contribution = batter runs âˆ’ expected batter runs
                     + wicket run value Ã— (expected dismissal âˆ’ actual dismissal)

bowling contribution = expected runs conceded âˆ’ actual runs conceded
                     + wicket run value Ã— (credited wickets âˆ’ expected wickets)
```

Non-striker run-outs debit the dismissed batter, never the bowler. Retired-hurt
events are not dismissals. Wides do not count as balls faced. No-balls do count as
balls faced; both no-balls and wides remain bowling attempts and their runs are
charged to the bowler. Byes, leg-byes and penalty runs are not charged to bowling.
Super overs are excluded consistently with displayed statistics.

Scoring, survival, economy and wickets therefore share one unit: runs above the
expected IPL performance in those conditions. Runs and wickets are not counted
twice through multiple overlapping headline statistics. Pure volume is evidence
for precision, not an extra automatic quality bonus.

## Ability and uncertainty

All performances in the six-season window ending at the card's season count.
For each discipline, contribution and exposure are weighted by `decay ** age`.
The posterior rate is `weighted contribution / (weighted exposure + prior)`.
The prior is league-average contribution (zero), not a default invented player
score. Sparse observations therefore move toward the league norm. Nobody receives
a name-, reputation- or price-specific adjustment.

Separate batting and bowling decay/prior parameters are selected using training
years 2011â€“2020 and development years 2021â€“2022. The finite search grid is decay
0.5/0.65/0.8/0.9/1.0 and prior 30/60/120/240/480 deliveries. The five best training
candidates advance to development selection. Test years 2023â€“2026 are evaluated
once after selection. Equal player-season error is used, including part-time
players with at least 30 target-season attempts. The committed report contains
the parameters, candidate results, errors, and cohort sizes.

The displayed uncertainty range uses an approximate normal posterior with
delivery variance estimated through 2020. Deliveries are not truly independent,
so these ranges are precision indicators, not empirically calibrated coverage
guarantees. `Limited evidence` means less than half of the posterior information
comes from the weighted observed sample.

## One display scale

Posterior contribution is mapped to a fixed reference distribution of supported
player-seasons through 2022 (120 batting attempts or 60 bowling attempts). Batting
and bowling have separate reference distributions but the same percentile-to-OVR
mapping. Historical cards are retrospective comparisons on this fixed scale;
the league calibration can use later reference seasons, but the individual
player's later performances never enter their historical card.

| Reference percentile | OVR |
| --- | --- |
| 0 / 1 / 10 | 35 / 45 / 60 |
| 25 / 50 / 75 | 70 / 78 / 85 |
| 90 / 95 / 99 / 100 | 90 / 94 / 97 / 99 |

Interpolation is linear; equal contributions have equal scores. This display
mapping is a game presentation choice, not another learned cricket statistic.

Batters and wicketkeepers use batting OVR; bowlers use bowling OVR; all-rounders
use their stronger discipline. The separate batting and bowling ratings remain
available. OVR is not an estimate of total all-round match value. Aliases of a
Cricsheet identity share roles and ratings across modes. Supplied 2026 roster roles
take precedence; other roles retain the database's metadata.

## Validation and boundaries

`tools/data/rating-validation.json` contains the 2023â€“2026 held-out comparisons
against zero-contribution league expectation and unshrunk last-season contribution.
The improvement over league expectation is modest: T20 performance is noisy.
Passing these checks does not establish that every pair of players is ranked
correctly or that the model predicts future performance precisely.

`tools/data/rating-audit.json` checks every stored rating and its provenance,
cross-mode identity consistency, finite bounds and season statistics. The ZIP-based
card-statistics audit separately checks displayed records. The tests also exercise
run-outs, extras, monotonic scoring in identical conditions, sparse samples,
future-player-data exclusion and regeneration of the validation results.

Opponent quality, required run rate, batting position, tracking data, fielding,
wicketkeeping skill, injuries and non-IPL performances are not modelled. Context
normalisation means better raw totals alone do not necessarily imply higher OVR.
Unknown players without IPL delivery evidence remain visibly unrated rather than
receiving fabricated numbers. Existing season statistics are never replaced by
career or rolling-window totals.

Rebuild from the repository root:

```text
python -B tools/build_rating_evidence.py D:/DOWNLOADS/ipl_json.zip
python -B tools/rate_cricsheet.py
python -B tools/import_2026.py
python -B tests/test_ratings.py
python -B tools/audit_ratings.py
python -B tools/audit_card_stats.py D:/DOWNLOADS/ipl_json.zip
```

The evidence and reports include the source archive SHA-256. No runtime third-party
dependencies or external stats services are needed.


## Previous model version: powerplay-ovr-v6

The current implementation is `tools/rating_model.py`. Version 6 adds a retrospective season-only batting contribution floor for at least 150 runs and 100 balls, based on season average and era-relative scoring rate, capped at 87. Team wins, names and franchise identity are not inputs. The separate predictive/auction evaluation context does not apply this floor: backtesting all 1,536 samples retains Spearman 0.1474 versus career 0.1444 and recent-season 0.1152. This is a gameplay presentation adjustment, not evidence of improved prediction. `tools/rate_cricsheet.py` regenerates base and auction cards plus their pool/retention copies together. The versioned audit checks all 3,859 cards.


## Current model version: powerplay-ovr-v7

Version 7 retains the source evidence, shrinkage, confidence, and v6 season contribution floor. It adds a monotonic batting display calibration of `min(5, max(0, (score - 65) * 0.2))` points before rounding/capping. Bowling is unchanged. Historical squads keep their real role composition; no team/year-specific player or rating is invented. Base/2026 cards and mirrored pool/retention entries are regenerated together. See [the current balance report](PLAYER_RATING_BALANCE_REPORT.md#current-v7-performance-based-calibration) and [every draft pack](TEAM_SEASON_RATING_BALANCE.csv) for the measured distributions. This is a gameplay scale calibration, not a claim of newly improved predictive accuracy.


## Team-season gameplay floor

The performance model remains v7. A separate `team-season-six-v1` layer guarantees three specialist batters and three specialist bowlers rated 80+ per playable pack, with minimums 84/82/80 for the top three in each discipline. It retains original ratings and match strengths, applies the existing bounded rating-strength translation, and restores originals before rebuilding. It does not alter source statistics, roles, preferred positions or card identities. [Policy, source boundaries and verification](PLAYER_RATING_BALANCE_REPORT.md) describe the distinction.
