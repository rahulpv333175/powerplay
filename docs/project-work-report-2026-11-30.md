# Powerplay Project Work Report

Prepared for Rahul on 30 November 2026, Asia/Kolkata.

This report covers the work completed during this project conversation: the UI
overhaul, franchise themes, auction modes, player data, rating revisions,
simulation improvements, statistics, franchise tools, multiplayer reliability,
testing, GitHub pushes and Render investigation. It describes the current
implementation at commit **b602fd0**, explains superseded approaches, and records
what remains unverified or incomplete.

The application changes through that commit have been pushed to
[rahulpv333175/powerplay](https://github.com/rahulpv333175/powerplay). This report
is a new local documentation file; it was not part of that application commit.

## 1. Original requirements and how the scope developed

The project started as an existing functional website hosted on Render. Your
working process was to make changes locally, push them to GitHub, then deploy on
Render. The initial requirement was to understand the project before changing it.

Your main product requirements subsequently became:

1. Replace the Superover-like presentation with a unique, clean, responsive UI.
2. Preserve existing functionality except where you explicitly requested changes.
3. Give every IPL franchise its own immersive visual theme and original team logo.
4. Make 2026 Retentions behave like the supplied 2026 auction situation, including
   existing contracts, starting purses, player releases and contract refunds.
5. Keep official 2026 squads separate from historical/all-time selections.
6. Expand the available auction pools and fix the missing Mega retention list.
7. Correct player-card runs, wickets, averages, strike rates, economy and boundaries.
8. Build consistent ratings across players and seasons, ultimately replacing the
   early rating logic completely.
9. Fix overflowing card values and unclear selected-state controls.
10. Improve the simulation and give new single-player drafts three rerolls.
11. Rename Caps to Statistics and add independent top-five/top-ten leaderboards.
12. Add the subsequently authorised auction, franchise-career and reliability tools.
13. Push changes to GitHub and investigate why Render appeared to show an old version.

The final scope therefore includes both presentation work and the specific
functional additions you later authorised. The project was not migrated to a
different frontend framework or hosting platform.

## 2. Current architecture and main files

The workspace is `E:\Projects\Cricket_Auction`. Paths below are relative to that
workspace.

| Area | Current implementation | Main files |
| --- | --- | --- |
| Frontend | HTML, CSS and JavaScript ES modules | `app/index.html`, `app/app.js` |
| Visual system | Dark clubhouse styling and franchise palettes | `app/clubhouse.css`, `app/franchise-theme.mjs` |
| Auction client | Solo and multiplayer auction flows | `app/auction.js`, `app/auction-data.js` |
| Current squads | Generated supplied-2026 roster and contract data | `app/auction-2026.mjs` |
| Card statistics | Season-specific formatting and availability checks | `app/card-stats.mjs` |
| Franchise tools | Comparison, shortlists, planner, reports and career controls | `app/auction-features.mjs`, `app/franchise-tools.mjs` |
| Match simulation | Seeded T20 engine and season scheduling | `sim/engine.mjs`, `sim/league.mjs`, `sim/settings.mjs` |
| Player database | Historical player-season cards | `sim/data.json` |
| Season leaderboards | Aggregation, qualification and table rendering | `app/season-statistics.mjs` |
| Backend | Python standard-library HTTP service | `server.py` |
| Auction authority | Canonical rules, room lifecycle, transactions and storage | `auction_catalog.py`, `auction_service.py` |
| Data generation | Cricsheet statistics, ratings, simulation evidence and imports | `tools/` |
| Regression checks | Python and Node tests; separate browser-flow script | `tests/` |
| Deployment | Render service definition, Procfile and Dockerfile | `render.yaml`, `Procfile`, `Dockerfile` |

SQLite is part of Python's standard library. The rating model is built offline;
the deployed website does not need to download the ZIP or call a live statistics
provider to display cards. Playwright is a development/testing dependency, not
a production runtime dependency.

Optional Supabase authentication configuration already exists in the project.
This work did not establish a new production OAuth integration or verify that
Google sign-in is configured for the live domain.

## 3. UI overhaul and franchise immersion

### Overall presentation

The UI was changed to a dark slate/navy clubhouse presentation, replacing the
green-dominant direction you disliked. The implementation uses consistent cards,
panels, spacing, borders, buttons and responsive layouts rather than introducing
a new frontend framework.

The interface was updated across the auction, squad, team-sheet, matchday,
statistics and related tool surfaces. Existing game flows were retained while
their presentation was changed.

### Team-specific appearance

The selected franchise controls the theme throughout the supported game screens,
including the transition from auction into the tournament. For example, SRH uses
orange and dark accents; MI uses blue and gold; CSK uses yellow and blue; KKR uses
purple and gold. All ten current franchises have theme definitions.

`app/franchise-theme.mjs` supplies shared theme values. Theme propagation and
selected-control text contrast are covered by automated checks for all ten teams.
This makes the selected franchise visible beyond the initial team-selection card.

### Original logos

The ten current IPL team logos are stored as SVG assets under `app/icons/teams/`.
Their source URLs are recorded in `app/icons/teams/sources.json` and point to the
official IPL team-asset endpoints on `iplt20.com`.

### Card and control fixes

- Adjusted card layouts so long numbers and metric values fit their containers.
- Corrected mobile identity/table layout to prevent names and values overlapping.
- Made selected controls use a solid franchise accent, contrasting text and a
  checkmark, rather than only darkening the selected option.
- Applied clearer states to home/away selections, toss choices, bowling plans and
  matchday result selectors such as MD 1 and MD 2.
- Added rating explanations that identify the evidence window, limited evidence,
  model uncertainty and the distinction between ability OVR and season statistics.

Earlier manual browser checks exercised mobile layouts and leaderboard controls.
The latest rating rebuild passed JavaScript syntax checks, but its full browser
flow script was not run locally because Playwright is not installed.

## 4. Auction formats, squads and purse rules

### 2026 Retentions Replay

This format now starts with the supplied retained players already contracted to
their franchises at their supplied prices. Teams begin with the corresponding
remaining purse, rather than behaving like a fresh Mega auction.

You can release a contracted player before the auction. A valid release removes
that player from the squad, refunds the contract amount and returns the player to
the available pool. Duplicate releases do not create duplicate refunds or pool
entries. Server-side checks enforce the rule in multiplayer.

The supplied data gives MI a starting purse of **₹2.75 Cr**. Your original ₹2.2 Cr
example described the intended behaviour; it was not used as a hard-coded amount
overriding the supplied contract data. Replay uses the supplied ₹125 Cr annual cap.

### Mega 2026

The eligible roster lists were updated to the supplied latest 2026 squads. The
retention-selection list is rendered again, addressing the missing-player-list
problem you reported after the UI changes.

Mega retains its own ₹120 Cr setup and retention deduction rules. Its configured
capped retention deductions are ₹18/14/11/18/14 Cr, with ₹4 Cr for an uncapped
retention. These mechanics are distinct from refunding an existing Replay contract.

### Full and Legacy formats

Full 2026 remains a fresh modern auction format. Legacy/all-time selections remain
separate from the official current squads. Historical player cards retain their
specific card year; they are not relabelled as an official 2026 performance.

### Pool expansion

| Pool measure | Earlier reported count | Implemented count |
| --- | ---: | ---: |
| Replay available pool | 146 | 230 |
| Mega available pool in tested setup | 272 | 360 |
| Modern generated card coverage | — | 410 |

Pool sizes differ by format because retained/owned players are removed from the
available auction pool. The 410-card coverage figure is not a promise that all 410
players are simultaneously available for bidding in every mode.

Ownership, duplicate entries, overseas limits, purses and canonical format data
are checked by the server rather than trusted from a client's request.

## 5. Player-statistics reconstruction and corrections

### Performance sources

The work uses your supplied files:

- `D:/DOWNLOADS/ipl_json.zip` for Cricsheet match deliveries.
- `D:/DOWNLOADS/ipl_2026_auction_squads.json` for supplied squad/contract information;
  the working source is also retained under `tools/data/`.

The audited ZIP contains **1,243 matches**, covering **18 April 2008 through
31 May 2026**. That is the performance-data cutoff, not a claim of live statistics
through the report date in November.

The source archive SHA-256 is:

```text
46ff2f5e41147510a55502e52ea8761b216a319974cad907d6ff2d8c2d4be495
```

### What was rebuilt

Statistics were reconstructed by player registry identity and season, including
matches, batting innings, balls faced, runs, dismissals, fours, sixes, bowling
innings, legal bowling balls, conceded runs and credited wickets.

Derived figures use the corresponding season totals: batting average uses
dismissals, strike rate uses balls faced, and economy uses legal balls bowled.
Overs are displayed in cricket notation rather than interpreted as decimal overs.
Missing records and zero denominators use appropriate empty/dash states.

The fixes distinguish career totals from season totals. Card labels identify the
season being shown; rolling ability evidence is not inserted into those numbers.

### Examples you raised

| Card | Incorrect value reported during the conversation | Audited 2026 runs |
| --- | ---: | ---: |
| Heinrich Klaasen | 2,104 | 624 |
| Sai Sudharsan | 2,515 | 722 |
| Vaibhav Sooryavanshi | 1,028 | 776 |

The incorrect examples corresponded to career-total presentation instead of the
intended season sample. The investigation also established an earlier local stale
browser build, so correcting the data and verifying the loaded asset version were
both necessary.

### Delivery edge cases

- Wides do not count as balls faced.
- No-balls count as balls faced but not as legal bowling balls.
- Byes, leg-byes and penalty runs are excluded from bowler-conceded runs.
- Run-outs are not credited as bowler wickets.
- Retired-hurt events are not counted as dismissals.
- Non-boundary running fours/sixes are not recorded as boundary hits; the independent
  ZIP audit identified 29 such shots.
- Super overs are excluded consistently from the displayed season records.

### Audit coverage

The current database contains **3,452 base cards plus 410 modern cards**, or
**3,862 stored card records**. There are **3,564 unique player-season identities**
after overlap and aliases are accounted for. These figures describe cards and
player-seasons, not 3,862 different people.

The independent ZIP-based audit checked all 3,862 cards, 11 fields per card and
3,564 season records, with **zero recorded errors**. The generated rating audit
also verifies that rating generation has not changed the displayed season totals.

## 6. Rating revisions and why earlier approaches were replaced

The rating system required several revisions. The earlier formulas should not be
treated as the current implementation.

| Stage | Approach | Problem and disposition |
| --- | --- | --- |
| Initial common scale | Single-season weighted averages of batting average, strike rate, volume, economy and wicket measures | Used one shared scale across years, but double-counted aspects of wicket-taking and confused season form with auction ability. Replaced. |
| First auction ability revision | Best recent season combined with recent form | Moved Bumrah from 48 to 81, but still rested on chosen weights rather than predictive validation. Replaced. |
| Further calibration | Economy received more weight; best two supported seasons dominated form | Raised sustained specialists and removed some clipping, but retained selected-peak logic. Replaced. |
| All-year unification | Same ability calculation applied throughout 2008–2026 | Fixed historical/modern inconsistency and some role mismatches, but retained the underlying heuristic. Replaced. |
| Current model | Context-adjusted run contribution, sample shrinkage and recency selected on earlier seasons | Current implementation: `context-runs-v1`. |

Bumrah's reported path of 48 → 81 → 92 → 96 reflects those different model versions.
It is not a series of current player-specific overrides. The current model contains
no name-based Bumrah adjustment or desired-rating input.

An important correction to earlier assurances: matching every card to a formula
proved internal consistency, but did not prove that the formula itself was a good
measure of ability. The current approach adds explicit out-of-time evaluation and
documents the remaining modelling assumptions.

## 7. Current rating methodology

### Research used

The implementation was informed by:

- [ESPNcricinfo's Smart Stats explanation](https://www.cricinfo.com/story/explainer-how-smart-stats-works-1178326):
  match context matters and wickets can be expressed in run units.
- [ICC's explanation of its rankings](https://www.icc-cricket.com/rankings/about):
  performance averages evolve rather than selecting only peak performances.
- [Lawrence D. Brown's empirical-Bayes study](https://arxiv.org/pdf/0803.3697):
  small-sample estimates should be evaluated against later observations. This is
  baseball research supporting the estimation principle, not an IPL rating formula.
- [Cricsheet's JSON specification](https://cricsheet.org/format/json/):
  delivery, extras, identity and dismissal semantics.

No proprietary Smart Stats or ICC formula is claimed to have been reproduced.
External player-ranking numbers were not imported or mixed with IPL card statistics.

### Common contribution unit

Every delivery is compared with expectations for its season, innings, phase,
wickets lost and venue. Context expectations exclude the match being evaluated;
sparse contexts are pooled toward broader league expectations.

Batting contribution rewards runs above expectation and wicket preservation.
Bowling contribution rewards runs saved and credited wickets. Wickets receive a
run value estimated from first-innings runs remaining, using complete first
innings through 2020 and controlling for year and over.

The estimated wicket values are approximately **9.13 runs in the powerplay,
6.90 in the middle overs and 2.49 at the death**. These are observational model
estimates, not universal or causal prices for every wicket.

The resulting contributions share one unit, avoiding separate overlapping bonuses
for wickets, bowling strike rate and wicket volume.

### Ability history and small samples

All performances in the six-season window ending at the card's season contribute.
Poor performances are not discarded. Later individual player performances do not
enter an earlier card.

Observed contribution is shrunk toward league-average contribution when the sample
is small. The selected annual decay is **0.9 for batting** and **0.5 for bowling**;
the selected prior strength is **480 attempts for each discipline**. These values
were selected using earlier performance, rather than set to reach a particular
player's preferred OVR.

Cards show the evidence years, a limited-evidence flag when applicable, and an
approximate uncertainty range. The range is a model precision indicator, not a
guaranteed or empirically calibrated future-performance interval.

### Display scale and OVR

Batting and bowling contribution rates are compared with fixed discipline-specific
reference distributions through 2022 and mapped to the same 35–99 display scale.
For example, the reference median maps to 78, the 90th percentile to 90 and the
99th percentile to 97. This mapping is a transparent game presentation choice.

Batters and wicketkeepers use batting OVR; specialist bowlers use bowling OVR;
all-rounders use their stronger discipline. This preserves separate batting and
bowling strengths, but it is not a calculation of total all-round match value.

Identical evidence histories use identical rules. Better raw season totals alone
do not guarantee higher ability OVR because conditions and prior history differ.
The historical scale is retrospective: common calibration can use later reference
seasons, while an individual's future performances remain excluded.

### Coverage and current example

All 3,862 card records were processed and audited. Bumrah's current 2026 OVR is
**96**, obtained from the same model as every other player.

There are **79 modern players without usable evidence in the six-season IPL window**.
They remain visibly unrated. Supplying invented values or importing incomparable
international/domestic rankings would not make those ratings reliable.

Wicketkeeping and fielding skill, opponent quality, batting position, required run
rate, injuries, tracking data and non-IPL performances are not modelled in this
rating version. These limits are also stated in `docs/rating-model.md`.

## 8. Rating validation and reliability evidence

The development process separates the data periods:

| Purpose | Years |
| --- | --- |
| Training candidate settings | 2011–2020 |
| Development selection | 2021–2022 |
| Held-out evaluation | 2023–2026 |

The candidate grid tests annual decay of 0.5/0.65/0.8/0.9/1.0 and prior strengths
of 30/60/120/240/480 attempts. The five best training candidates proceed to
development selection. The held-out period does not select the settings.

| Held-out measure | Batting | Bowling |
| --- | ---: | ---: |
| Evaluated player-seasons | 348 | 334 |
| New model mean squared error | 0.101240 | 0.080603 |
| League-average baseline error | 0.101737 | 0.083000 |
| Unshrunk last-season baseline error | 0.642510 | 0.164235 |
| Error reduction versus league-average baseline | 0.49% | 2.89% |

The model beats these two baselines in this evaluation. Its improvement over the
league-average baseline is modest, especially for batting. This is not evidence
that every player ordering is objectively correct, and no perfect-accuracy claim
is warranted. The MSE compares context-adjusted contribution rates, not OVR points.

The report is stored in `tools/data/rating-validation.json`. The complete card audit
is in `tools/data/rating-audit.json`. Tests cover extras, run-outs, sample shrinkage,
mapping order, role-based OVR, future-player-data exclusion, cross-mode identity,
pool consistency and reproduction of the held-out results.

## 9. Simulation engine improvements

The simulation was improved separately from displayed card statistics and OVR.
The generation process derives player-season factors from deliveries for the
powerplay, middle overs and death overs. Individual strength uses scoring rate,
dismissal frequency, conceded runs per legal ball and credited wickets per legal
ball, with sample priors for sparse phase records.

The implemented changes include:

- Removed scoring floors, wicket protection and breakout boosts granted merely
  because a player had a low rating.
- Applied modest matchday variation equally rather than selectively favouring
  weak-rated players.
- Replaced a linear scoring approximation with a numerical probability adjustment
  that reaches the intended mean more accurately.
- Separated credited dismissal probability from run-out probability.
- Corrected final partial-over accounting and chases completed by a wide.
- Recorded both batters' innings, including a non-striker who faces zero balls.
- Preserved seeded replay and the existing effects of venue, handedness, matchups,
  batting position, chemistry, team sheets, toss and bowling plans.
- Rebuilt saved-season reconstruction around the correct owned team sheets and seed.

The engine remains probabilistic. It does not implement injuries, weather
interruptions, detailed dismissal types or complete no-ball/free-hit rules.

### Calibration results and their dates within the work

The fixture set contains 164 complete supported matches from 2024–2026, with five
fixed seeds per fixture: **820 simulations**. It excludes fixtures without suitable
ground/card coverage or complete first innings. This is retrospective calibration
against the same archive, not an independent future-match prediction test.

| Metric | Actual fixture reference | Earlier engine | Initial improved engine snapshot | Current model, rerun for this report |
| --- | ---: | ---: | ---: | ---: |
| First innings mean | 193.46 | 203.12 | 195.17 | 198.85 |
| First innings wickets | 6.26 | 6.26 | 6.45 | 6.23 |
| Chase win percentage | 51.83% | 56.59% | 50.49% | 51.95% |
| First innings 10th percentile | 153 | 162 | 151 | 152 |
| First innings median | 196 | 199 | 194 | 198 |
| First innings 90th percentile | 235 | 252 | 242 | 246 |

The initial improved snapshot is retained in `tools/data/simulation-after.json`;
it predates the latest rating model. The current rerun differs because the engine
also uses player data affected by rating updates. It passed the committed score,
wicket, chase, distribution and phase calibration thresholds. The current first
innings mean is 5.39 runs above the fixture reference, so calibration is still an
approximation, not a claim of exact realism.

The latest invariant suite checked 300 matches. In a separate 300-match strength
comparison, the stronger side won 285 matches; the test demonstrates sensitivity
to skill while still allowing upsets, not real-world prediction accuracy.

Older saved seasons can reconstruct different results after a model update even
with the same stored seed. Determinism means the same seed **and model**, not that
all future engine versions must reproduce an old engine's results.

## 10. Single-player controls and Statistics section

New single-player drafts receive **three rerolls**. Existing saved drafts retain
their remaining count rather than being reset automatically.

The former Caps section is now **Statistics**. It contains eight leaderboards:

1. Runs.
2. Wickets.
3. Batting average.
4. Batting strike rate.
5. Bowling economy.
6. Sixes.
7. Fours.
8. Highest score.

Each table initially shows five entries. Its own More/Less control expands to ten
or collapses to five independently of the other tables.

Rate tables use visible qualification thresholds: 50 batting balls, an additional
three dismissals for batting average, and ten overs for economy. Empty states
explain when nobody qualifies. Averages use dismissals rather than innings; a
player with no dismissals does not receive an invented numeric average.

Totals include league and playoff matches and exclude super overs. Not-out highest
scores retain their marker, bowling tables include best figures, and the same
fantasy card used by different teams is counted separately for each team. Snapshot
compatibility avoids inventing averages when old saves lack dismissal information.

## 11. Auction preparation and franchise tools

### Player comparison

Compare exact card seasons and their statistics side by side. Missing records stay
empty rather than silently receiving career totals. Ratings now come from the same
current model used elsewhere.

### Private shortlist and budgets

Maintain personal targets with a maximum planned price. Shortlist alerts identify
when a target reaches the lot. Notes do not submit bids and are not shared with
other managers.

### Owned playing XII planner

Choose and reorder twelve contracted players, including the Impact Player. The
planner can pick a strong legal XII and validates ownership, unique selections,
at most four overseas players, a wicketkeeper and five qualifying bowlers. Bowling
eligibility requires at least 60 recorded legal deliveries for the selected card.

The old fallback of filling an incomplete side with unowned players was removed.
Auction completion can purchase affordable available players at base price when
that permits a legal side. It explains incomplete teams when purse/availability
constraints prevent completion.

### Lot previews and auction reports

Current-lot previews help assess squad fit. Reports show contracted spending,
remaining purse, squad size, overseas contracts and squad needs.

Value comparisons use actual comparable purchases: the same role, within three
rating points, with at least three peer purchases. They are auction-price
comparisons, not guaranteed market valuations or performance predictions.

### History and saved rooms

Room members can review private auction events, bids and sales. Solo history stays
with the local save. Saved-room entries preserve the private credential needed to
resume that browser's seat.

## 12. Multi-season franchise career

After completing a solo tournament, the next-franchise-season flow carries the
contracted squad forward. It provides:

- Contract carry-over at current prices.
- A new annual purse calculation: ₹125 Cr in Replay and ₹120 Cr in other formats.
- Player releases with contract refunds.
- One-player-for-one-player trades with optional cash.
- Budget and overseas-contract checks.
- An explicit rating/cash threshold for AI trade decisions.
- A next auction after roster decisions.
- Previous champions and solo auction-history continuity.

Careers currently operate in solo mode. They reuse existing player cards: later
simulated seasons are not official future squads, new real-life match data or
forecasts of future player development.

## 13. Multiplayer authority, recovery and privacy

### Server-side rules

The server loads canonical auction formats and validates retained ownership,
releases, bid increments, deadlines, funds, squad limits and host permissions.
A client cannot make itself rich or replace the auction pool by submitting edited
franchise data.

### Manager identity

Create/join produces a private session token. Public player IDs alone cannot
authorise actions. Tokens are sent in the Authorization header, stored hashed on
the server and omitted from public room state and history.

### Room continuity

The server owns AI turns, clocks, sales and lot advancement. An auction is no longer
dependent on the host browser remaining open. An active manager can become host
after the previous host is absent for 35 seconds. Host pause/resume permissions
are enforced.

The client reconnects on refresh/focus, stops superseded polling loops, aligns its
timer to server timestamps and clears an auto-bid ceiling when the lot changes.

### Persistence

Room state and complete history are written transactionally to SQLite. The default
database is `.data/auctions.sqlite3`. Server restart restores rooms and refreshes
active clocks. Storage errors do not leave successful-looking in-memory purchases.

The `.data` directory is excluded from Git, Docker build context and public HTTP
access. Private project/storage directories are not exposed as static website
assets. Static responses use cache revalidation; API responses use no-store
behaviour. MIME mappings support JavaScript modules and SVG assets.

### Limits to recovery

Browser local storage holds the manager's private room credential. Clearing that
storage loses the credential for that seat. An invitation code does not grant an
existing manager's identity. Old pre-token rooms do not gain compatible credentials
retroactively.

SQLite room service currently assumes one server process/instance. Multiple
replicas need shared transactional storage and coordinated auction clocks.

## 14. Tests and verification status

Checks were run at different stages as the implementation evolved. The following
distinction avoids treating a test file's existence as a successful run.

| Check | Latest relevant result |
| --- | --- |
| `tests/test_ratings.py` | 17 tests passed for the current context-run model |
| `tools/audit_ratings.py` | All 3,862 cards checked; zero audit errors |
| `tools/audit_card_stats.py` | Independent ZIP recount passed; 3,862 cards and 11 fields per card |
| `tests/card-stats.mjs` | Full historical/modern card formatting and data checks passed |
| `tests/auction-2026.mjs` | Auction formats, refunds, pools, planner, ownership and two full 74-match seasons passed |
| `tests/simulation.mjs` | 300 invariant matches, deterministic replay, strength and accounting checks passed |
| `tests/simulation-calibration.mjs --check` | 820 simulations passed; rerun for this report |
| `tests/auction_2026_server.py` | 13 backend integration tests passed after the latest rebuild |
| `node --check app/app.js` | Current frontend JavaScript syntax passed |
| `git diff --check` | Passed before the current application commit |
| `tests/test_card_stats.py` | Delivery/statistics edge cases passed during earlier data work |
| `tests/test_auction_http.py` | HTTP privacy/integration checks passed earlier; not rerun after the latest rating-only rebuild |
| `tests/franchise-theme.mjs` | All-ten-franchise theme checks passed earlier |
| `tests/season-statistics.mjs` | Statistics aggregation, qualifications and five/ten-row behaviour passed earlier |
| Manual browser checks | Earlier mobile/statistics controls and related flows were exercised |
| `tests/browser_flows.py` | Authored, but latest local attempt stopped with missing Playwright; not claimed as passed |
| GitHub Actions | Workflow configured; latest remote run result not inspected |

The GitHub workflow runs Python, Node, the exhaustive rating audit, calibration and
browser flows. It installs Playwright and Chromium in CI. This configuration does
not prove that a particular remote workflow execution completed successfully.

## 15. GitHub history and delivery

All listed commits are dated 30 November 2026 in the local repository history.

| Commit | Scope |
| --- | --- |
| `5c2e544` | Bundled UI/data work, SQLite room persistence, franchise tools, calibrated simulation and tests |
| `c42d1f3` | First sustained recent-IPL auction OVR correction |
| `d9c7954` | Economy and sustained-performance calibration |
| `c0ba4e9` | Unified the then-current ability calculation across 2008–2026 |
| `b602fd0` | Replaced heuristic OVR with context-adjusted run contributions, evidence and validation reports |

The earlier push request initially returned “Everything up-to-date”; a remote-ref
check confirmed the local and GitHub main branch both pointed to `5c2e544` then.
Subsequent rating commits were created and pushed successfully. The latest observed
successful push is **b602fd0 on main**.

Before creating this report, `git status` showed a clean working tree with
`main...origin/main`. The report itself is an additional local documentation file.

## 16. Render investigation and current deployment boundary

The live URL you provided is:

[https://powerplay-62mk.onrender.com/app/](https://powerplay-62mk.onrender.com/app/)

When you reported an old version after manual deployment, the public website was
read directly and compared with local files. At that point:

- `/health` responded successfully and identified the app and SQLite storage.
- The served app page, `app.js`, statistics module, CSS and simulation engine matched
  the local files after normalising Windows/Unix line endings.
- The page used the then-current `season-statistics-1` asset versions.

That established that Render was serving the then-current implementation. It did
**not** prove later commits were deployed. The newer rating revisions through
**b602fd0 have not been verified on the live service**.

Native Firefox inspection stopped because the computer-use tool could not enforce
its URL policy for that Windows browser. The successful live-file comparison was
performed through direct HTTP reads instead.

### Current hosting configuration

`render.yaml` defines a Python web service named `powerplay-ipl-auction`, a free
plan, a no-build-step build command, `python server.py` as the start command and
port 10000. The YAML is repository configuration; it does not prove the dashboard
service currently uses every setting in that file.

The current Render definition does **not** provision a persistent volume. A
deployment or container replacement may discard the SQLite file unless
`POWERPLAY_DB_PATH` points to provisioned persistent storage. No storage plan was
purchased or configured during this work.

The deployment sequence is therefore: latest GitHub main commit, successful Render
deployment of that commit, then a live-file/feature check. A local pass or successful
push is not equivalent to a verified production deployment.

## 17. Important remaining limitations

1. **Latest live version:** deployment of b602fd0 is not verified.
2. **Persistent hosted rooms:** durable storage across Render redeployments is not
   provisioned by the current service definition.
3. **Missing player evidence:** 79 modern players remain unrated in the current
   evidence window; no fabricated OVR is assigned.
4. **Rating uncertainty:** held-out improvement over league-average prediction is
   modest. There is no objectively perfect ranking or guaranteed future accuracy.
5. **Unmodelled rating factors:** fielding, keeping, opponent quality, batting
   position, required run rate, injury and non-IPL performance are outside this model.
6. **Model updates and saves:** historical seeded seasons may reconstruct different
   scores under a newer engine/data version.
7. **Browser verification:** Playwright is missing locally; the current full browser
   flow and latest GitHub Actions result remain unverified.
8. **Multiplayer scale:** the SQLite auction architecture assumes one server instance.
9. **Career scope:** franchise careers are solo simulations using existing cards,
   not official future-season data.
10. **Simulation scope:** weather interruptions and full no-ball/free-hit behaviour
    are not implemented.

These are boundaries of the delivered implementation, not claims that additional
work has already been done.

## 18. Documentation and evidence index

| File | Purpose |
| --- | --- |
| `docs/auction-features.md` | Franchise tools, private rooms, persistence and career behaviour |
| `docs/simulation-model.md` | Controls, match-model changes, earlier calibration snapshot and Statistics |
| `docs/rating-model.md` | Current formulas, sources, data split, scale, assumptions and limits |
| `DEPLOYMENT_GUIDE.md` | Hosting instructions and persistence note |
| `tools/data/cricsheet-card-stats.json` | Reconstructed season/career source totals |
| `tools/data/card-stats-audit.json` | Independent raw-ZIP statistics audit |
| `tools/data/cricsheet-ratings.json` | Generated rating records and lookup metadata |
| `tools/data/rating-evidence.json` | Context contribution records, fitted settings and reference distributions |
| `tools/data/rating-validation.json` | Training/development/test comparisons |
| `tools/data/rating-audit.json` | Current full-card audit and rating rows |
| `tools/data/simulation-evidence.json` | Phase model and source evidence |
| `tools/data/simulation-fixtures.json` | Supported calibration fixtures and exclusions |
| `tools/data/simulation-before.json` | Earlier engine calibration baseline |
| `tools/data/simulation-after.json` | Initial improved-engine snapshot, before later rating changes |
| `app/icons/teams/sources.json` | Official IPL logo-source URLs |
| `.github/workflows/checks.yml` | Automated regression and browser-flow workflow |

The current calibration rerun used to prepare this report was saved to
`scratch/report-current-simulation.json`. `scratch/` is intentionally Git-ignored;
the relevant results are reproduced in section 9 above.

## 19. Current delivery position

The application work is pushed through **b602fd0**. The UI, team themes, corrected
season statistics, auction formats, larger pools, franchise tools, room persistence,
Statistics tables and current rating model are present in the repository. Current
data/model and application checks listed above passed within their stated scope.

The immediate operational follow-up is to deploy that commit on Render, verify
the live asset/feature version, and provision persistent storage if auction rooms
must survive deployments. Missing-data players and the documented model limits
should remain visible rather than being hidden behind claims of perfect accuracy.
