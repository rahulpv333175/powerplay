# Powerplay simulation v3 and Impact Player implementation

12 December 2026 · Local workspace · No deployment

## Release scope

New seasons select v3. The controls and manager workflow are unchanged. Both teams use the same automatic policy. No captain mode, additional decision timers, paid APIs, model service, or GPU are involved. The [feasibility study](CRICKET_CAPTAIN_INSPIRED_SIMULATION_FEASIBILITY.md) documents the original formulas and the public series sources. The concepts borrowed from historical Cricket Captain documentation are settling, stamina, conditions, pressure and tradeoffs between scoring and survival. All equations here are Powerplay's own.

## Model and files

The old engine tilted a common phase run distribution to an estimated mean. It combined four phase-adjusted player strengths with matchups, venue, match-day form and wickets in hand. This represented ability but allowed little differentiation between players with the same expected scoring rate. Its independent batting and bowling exclusions could put a reserve opener at eleven. Existing logs represented only single wides, one generic bye, two wicket codes and runs off the bat.

[sim/engine.mjs](sim/engine.mjs) keeps the existing seeded generator, phase model, balancing, auction adjustments, chemistry when supplied, class resistance, venue and matchup effects and 14-step exponential tilt. Sections 3.3 and 3.4 of the feasibility study specify the unchanged baseline. The following adjustments fully specify the v3 differences for normal innings.

* [tools/build_delivery_profiles.py](tools/build_delivery_profiles.py) verifies the existing IPL archive digest and generates [sim/profiles-v3.mjs](sim/profiles-v3.mjs) offline. It excludes super overs. Each player-season has seven ratios, batting singles, fours and sixes, bowling fours and sixes conceded, wides and no-balls. Exposure counts all attempts. For season rate r, player event count x and exposure n, the ratio is clamp((x/r + k)/(n+k), .45, 1.9), rounded to three decimals. k is 90 for batting, 120 for bowling boundaries and wides, 300 for no-balls. A missing profile contributes ones. The prior sizes are engineering choices. The generator aggregates phase counts to season totals. The original 40/60-ball pooled profiles still supply phase strengths. Regenerate with `python tools/build_delivery_profiles.py D:/DOWNLOADS/ipl_json.zip`. Preserve this artifact for v3 saves.
* Let a be the batting ratios and b the bowling ratios. Multiply the baseline weights for a single by a1^.8, four by (a4 b4)^.75 and six by (a6 b6)^.85. Then normalize weights proportional to w(r) exp(λr) where λ matches the existing conditional target mean. This changes the shape while keeping scoring ability separate. Existing balance floors are already in the card strengths and never reapplied. No player names enter inference.
* Daily discipline form is 1 + .255(U+V−1) with independent uniforms, cached within a match. Log pitch standard deviation is capped at .055. Existing phase, pace/spin lean, hand, venue boundary, and second innings effects remain. Dew is represented only indirectly through historical second-innings effects. The data do not identify independent weather or psychological effects.
* Start from the existing constrained over allocation. Prefer rated specialists, players with 60 bowling balls or a manager role when at least five qualify. At over i, search later same-phase overs from i+2. Swap only when both positions keep legal neighbors and cost improves by more than .04. Cost is log(em × pe × striker type run ratio) − .4 log(wm × pw) + .04 for bowling two overs earlier, plus lean for pace or minus lean for spin. This preserves phase quotas and reserved death overs. If fewer than five qualify the legacy pool remains available for historical squads.
* Set S = 1−exp(−ballsFaced/10), F = prior legal balls bowled/24, R = 1 for fewer than six balls since a wicket with negative spare wickets outside the death, else 0. U = clamp((requiredRate−9)/6,−1,1) in chases, else zero. Intent I = .5 spare + .35 U + .25 death − .35 R. Spare is the existing clipped difference between actual and typical remaining wickets divided by three. Thus eight and two wickets left have different incentives at the same rate. These offsets supplement the inherited pressure terms and were tuned jointly against outcomes. They are heuristic, with no forced comeback or winner selection.
* Multiply inherited scoring by clamp(.942 + .055 S + .045 I + .025 F,.9,1.1) and by 1.023 in innings two. Multiply wicket risk by clamp(1.065−.10 S+.12 I−.025 F,.85,1.2) and by .87 while rebuilding. The inherited dismissal clamp remains [.004,.30].
* One uniform partitions wides with probability phaseWide × wideRatio × (.96+.1 F), no-balls with probability .0042 × noBallRatio, and the remainder legal. Both illegals cost one run and consume no legal ball. The inherited safety cap now limits combined illegals to four per over. A no-ball can also score off the bat. A winning penalty ends play immediately. The next legal ball permits only the run-out hazard and the protection survives wides and further no-balls. Byes use the existing one-run zero-shot branch, labeled bye 15% of the time and leg bye otherwise. Conditional on credited dismissal a uniform below .68 yields caught, .68–.75 lbw, .75–.82 stumped for spin, and all remaining mass bowled. Dismissal shares are approximations. Run-outs remain striker-only with zero completed runs. Compound run-outs and multi-run extras remain outside this implementation.
* Regulation ties use the active post-change XI, favor death scoring and the best available bowling grade, reverse batting order between eliminators, exclude previously dismissed batters and prohibit the preceding bowler. Existing scorecard retains only the final eliminator totals. The simulator lacks a real-time abandonment rule and throws on batting exhaustion after exceptionally many ties. It still uses opening-phase delivery baselines in eliminators.

## Impact and batting order

[IPL 2026 playing conditions, clauses 1.2 and Appendix F](https://documents.iplt20.com/bcci/documents/1774265031558_TATA_IPL_2026_Match_Playing_Conditions.pdf) cover nomination after the toss, overseas limits and repeat eliminators. The public PDF search did not expose a complete Impact circular. [Cricbuzz's account of BCCI instructions](https://www.cricbuzz.com/cricket-news/126036/impact-player-toss-broader-drs-ambit-whats-new-in-ipl-2023-cricbuzzcom) supports the innings-break window, overseas eligibility and prohibition on return. This is a constrained XII implementation.

[sim/impact.mjs](sim/impact.mjs) treats slot twelve as the tactical option. A batting specialist joins the batting XI, a bowling specialist the fielding XI. A qualified all-rounder favors bowling if the starters lack five options or his bowling grade exceeds his batting grade. The batting exclusion favors a low batting grade with a 30-point retention preference for non-bowlers. The fielding exclusion favors low bowling grades while protecting assigned roles (+100), sole keepers and required fifth bowlers. Existing upstream squad legality is required. A sole keeper can play both innings.

Whichever XI plays first starts. Exactly one exchange at the break yields the other XI. The named twelfth can therefore start when its specialty comes first. For example a batting reserve can start as opener and leave for a bowler, or enter at the break and open a chase. A bowling reserve can defend after the break or bowl first and leave for a batter. The persisted change records names, keys, team and post-change active keys. No later changes are possible. Existing XII maximum four overseas guarantees an overseas entrant starts on the bench with at most three overseas active. The engine uses predetermined break timing and personnel selected from roles and team needs. Pitch and current score influence bowling use and batting intent, not a separate mid-innings substitution optimizer.

The Hungarian assignment minimizes displacement plus existing slot penalties. For zero-based input i and output j, ordinary displacement costs 3|i−j| and drop costs twice the points. The last candidate has zero displacement cost and 20× drop priority. Ineligible slots cost 10,000 or 20,000 for the last candidate. Specialists incur 50 per place above eight. On flexible auction lineups where no perfect draft assignment exists this minimizes violations. Such slots have no defined drop and use zero. Eligible final positions apply rm × exp(−.08 drop/15) and om × exp(.20 drop/15) once. A forced Head reserve opened in the seeded test.

## Integration and rollback

[app/app.js](app/app.js) shows the substitution in scorecards and projects no-ball codes n, n0–n6 plus indexed notes for byes and free hits. [app/scout.mjs](app/scout.mjs) reads bat runs separately from the penalty. [app/auction.js](app/auction.js) clears prior season inputs on launch. [app/saved-game.mjs](app/saved-game.mjs) and [sim/league.mjs](sim/league.mjs) accept versions 1–3. [online_service.py](online_service.py) pins the playing cards on v3 initialization including auction overrides. Solo stores cards and tuning with the save. The versioned profile module, venues, pair tables and server defaults must remain stable across deployments. Existing solo seed reconstruction still depends on those artifacts. Multiplayer keeps committed match history, per-room locking, step receipts, independent views and the existing database transaction boundary. No additional handshake or simulation per viewer was introduced. Multi-process write coordination remains outside this single-process architecture.

For rollback switch new creation to v2 while retaining all three readers, the v3 profile artifact and v3 continuation code. Do not install an older binary over v3 saves. No SQL migration or ratings rebuild was performed.

## Calibration and validation

[tools/compare_deliveries.py](tools/compare_deliveries.py) accepts the archive path. It compares the same 164 selected fixtures with five draws per fixture (7 × fixture ID + 0 through 4), forcing the original batting side to bat first. [tests/simulation-calibration.mjs](tests/simulation-calibration.mjs) supplies the complementary quantiles and phases. The initial v3 trial averaged 199.00 runs. The fitted intercept, smaller day variation and chase/rebuild adjustments improved several measures. These are retrospective results. Season-specific cards contain information about the evaluation season. No independent predictive holdout is claimed.

| Measure | IPL | v2 | v3 |
|---|---:|---:|---:|
| First innings |193.46|196.81|193.05|
| Second innings |178.95|178.08|176.74|
| First wickets |6.26|6.44|6.31|
| Chase win % |51.83|52.56|53.05|
| First p10 / median / p90 |153 / 196 / 235|146 / 195 / 252|147 / 192 / 241|
| Powerplay runs |57.29|59.96|58.21|
| Middle runs |81.09|81.91|79.74|
| Death runs |55.09|54.95|55.10|
| Dot % of legal balls |32.53|32.73|32.92|
| Four or six % of balls faced |21.56|22.72|21.93|
| Batting strike rate |152.93|157.14|153.72|
| Runs off bat per dismissal |28.87|29.45|29.02|
| Economy |9.55|9.68|9.54|
| Balls per credited wicket |19.86|19.81|19.80|
| Extras per innings |8.88|7.33|7.70|
| Mean defending win margin |33.33|42.15|38.02|
| Three wickets within 12 legal balls, innings % |35.37|41.04|40.06|
| Runs per estimated partnership |26.07|26.34|26.02|

The comparison counts a partnership as an initial stand plus one per wicket up to eleven, including possible empty stands. Boundary counts include rare all-run fours. Chase success, median, dot rate and second-innings mean moved farther from the selected sample. The model still undercounts extras and overproduces collapses. It improves several important distributions without establishing uniform superiority.

A chronological diagnostic found 1,089 no-balls over 260,759 attempts through 2024 (.418%), 69/17,275 in 2025 (.399%) and 63/17,523 in 2026 (.360%), excluding super overs. The pooled .42% baseline is plausible but high for 2026. Historical wides rose from 3.21% to 4.05% and 4.54%. A truly prospective test would require rebuilding the earlier venue, matchup, balance and rating artifacts at each cutoff. The full-model tuning used 58 fixtures from 2024, 57 from 2025 and 49 from 2026.

### Seeded checks and practical limits

[tests/engine-v3.mjs](tests/engine-v3.mjs) cycles the same fixtures with seeds 700000–799999. The 100,000-match run produced 192.94 and 177.83 runs per innings, 6.33 and 5.82 wickets, 54.799% chasing wins, 994 regulation ties, 92,377 no-balls and 91,581 legal free-hit deliveries. There were 782,797 catches, 258,764 bowled, 80,886 lbw, 63,314 run-outs and 28,847 stumpings. In 2026 archive records the caught and caught-and-bowled total was 677 versus 114 bowled, 30 lbw, 41 run-outs and 12 stumpings. The model still has too many bowled dismissals relative to that year. First-innings p10/median/p90 were 148/191/240. Repeated seeded simulations estimate model behavior, while the number of distinct historical matches remains 164.

Venue first innings, historical → v3, rounded to whole runs

| Venue | IPL | v3 |
|---|---:|---:|
| Chennai |182|179|
| Mohali |170|196|
| Kolkata |202|198|
| Jaipur |199|199|
| Ahmedabad |192|186|
| Bengaluru |194|196|
| Hyderabad |208|209|
| Lucknow |182|180|
| Mumbai |197|197|
| Delhi |200|195|

Mohali stands out and only has nine selected matches. Ground aliasing in the original fixture builder and sparse coverage warrant investigation before further ground-specific tuning.

Batting strike rates from the 100,000 matches compared with full-season card rates

| Player-season | Card | Simulated |
|---|---:|---:|
| Head 2024 |191.6|192.0|
| Head 2025 |162.6|163.2|
| Kohli 2024 |154.7|160.7|
| Russell 2024 |185.0|199.3|

The synthetic stronger side won 269/300 matches. In the separate variety test v3 underdogs won 79/1,000 against v1's 39. High versus low synthetic batter mean runs were 37.51 versus 26.28. High versus low bowling economy was 8.18 versus 9.17. Those tests check direction and variation, with no universal upset target.

### Execution and performance

Ten thousand matched seeds with invariant checks took 6.03 seconds for v2 and 10.98 seconds for v3 with peak RSS 163.6 and 166.5 MiB respectively. Concurrent browser work varied, so the timing difference includes machine load. The 100,000 v3 run took 115.51 seconds and peaked at 173.2 MiB. Three concurrent Node bridge processes each completing a 70-game league in one call took .734 seconds combined on v2 and .844 seconds on v3. These are local measurements and exclude production database and network latency. The additional static profile file is 186,484 bytes uncompressed. Per-room frozen cards add snapshot storage and serialization cost. Capacity on the hosted free service has not been measured.

The ten-client Chromium synchronization run completed 74 fixtures, recovered an intentionally lost committed response, ignored duplicate taps and converged on one table and champion with profile records counted once. Observed click-to-playback was .282–1.183 seconds and batch advancement 1.182–4.761 seconds. All 16 SQLite parallel simulation tests passed again with restart coverage across versions 1, 2 and 3. No PostgreSQL test database was configured for this run. The production database and hosting environment were untouched.

### Additional checks and corrections

The stronger second 100,000-match pass took 86.18 seconds and 173.8 MiB peak, with identical aggregate counts for the same seeds. It checked striker identity on each delivery, legal counts, free-hit protection, individual bowling runs and wickets, score reconciliation, over quotas and adjacency, substitution membership, and exact replay every 500 seeds. These are repeated checks of the same sample. Bumrah 2024 conceded 8.09 per six simulated balls versus 6.48 on his card, taking a wicket every 15.60 versus 15.55. Narine 2024 conceded 8.17 versus 6.69 with a wicket every 17.47 versus 19.41. Elite economy is still compressed toward the league mean.

[tests/impact-v3.mjs](tests/impact-v3.mjs) ran 3,864 cases by rotating each reserve in eligible archive home squads and forcing both toss directions. It also verified natural positions 2, 4, 6 and 7 for a sole overseas keeper, minimum five bowling resources, invalid identity, short squads and fifth-overseas rejection. This exposed and corrected an issue where a batter with sufficient bowling history could miss the batting XI. Another correction prioritizes the last candidate's eligibility when vintage slots conflict.

[tests/simulation.mjs](tests/simulation.mjs) reconciles faced no-balls separately from legal balls. [tests/positions.mjs](tests/positions.mjs) retains the injected shift assertion for v2 and compares browser/bridge inputs in all three versions. V3 uses actual positions checked independently by the Impact tests. [tests/saved-game.mjs](tests/saved-game.mjs) checks the expanded version range and rejection of unknown versions. [tests/test_parallel_simulation.py](tests/test_parallel_simulation.py) checks all three persisted versions. Six legacy replay goldens and the existing probability-tilt tests passed.

The original `python -B -X utf8 tools/verify_local.py` invocation completed with 37 of 43 command groups passing. One legacy position assertion targeted the new default and five Playwright groups initially missed the installed browser cache. The position group passed after correcting its version scope. Browser groups were rerun individually using the installed cache, with Firefox outside the sandbox because of Windows registry initialization. Chromium, WebKit, Firefox and the ten-client synchronization run passed. Browser journeys covered solo seasons, draft, mobile layouts, auction transfers, private match histories, recovery and playoffs. The full runner overlapped development. Affected engine, positions, concurrency and browser checks were run separately after changes. No all-green single invocation is claimed.

Remaining test gaps include a targeted forced repeated Super Over, exhaustive invalid numerical profiles, all combinations of compound extras, full prospective statistical evaluation, PostgreSQL failure injection and real free-tier capacity. The version remains a local candidate. No deployment, paid dependency, shared tactical window or change to player card ratings was made.

The remaining Chromium navigation soak passed 200 cycles in 431 seconds. DOM nodes stayed at 6,580, listeners at 31 and retained heap grew from 13.88 to 14.14 MB from cycle 20 to 200. One catalog fetch and one auction module fetch were verified. All six initially failing groups therefore passed on individual reruns.
