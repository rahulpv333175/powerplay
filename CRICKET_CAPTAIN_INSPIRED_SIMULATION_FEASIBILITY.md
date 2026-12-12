# Powerplay: Cricket Captain Inspired Simulation Feasibility

Research date: 12 December 2026 (Asia/Calcutta). Repository inspected at `769d910c829a7bc3bf0a77c85177e9f3fe180312`. This is a research and design report, not an implementation. Application source, catalogs, settings and stored games were not changed.

## 1. Decision

**Viable, with staged delivery and multiplayer architecture work first.** Powerplay can build an original, context-aware T20 delivery simulator with substantially more tactical depth. The existing engine is already a useful statistical foundation; replacing it with a large physics simulator or an opaque machine-learning system is unnecessary. Recommend a small, regularized conditional probability model, Bayesian pooling for sparse player records, an explicit cricket state machine, and deterministic Monte Carlo sampling.

Quick Simulation and Ball-by-Ball Playback should use exactly the same authoritative event stream. Interactive Captain Mode should use the same delivery kernel but pause at durable decision boundaries. Its main difficulty is transactionality, fair information and progress semantics, rather than computational cost.

Three qualifications govern the decision:

1. Public material does not disclose Cricket Captain's proprietary probability equations, attribute weights or AI code. Similar tactical depth is a reasonable product goal; statistical equivalence to its engine is unverified and cannot be promised.
2. IPL outcomes support estimates of scoring, survival, phase skill, matchups and extras. Technique, tactical intent, confidence, variations, dew and field geometry are incompletely or entirely unobserved. Represent these as uncertain proxies or deliberately designed mechanics, not measured facts.
3. Free hosting can support a small hobby deployment, but cannot guarantee uninterrupted live captaincy. Durable recovery is achievable; an availability guarantee is not. Prove capacity with deployment-specific load tests before setting a supported room count.

The first release should improve the statistical kernel and preserve current independent playback. Introduce live captaincy only after authoritative stepping, persistence, fairness and recovery gates pass.

## 2. Evidence boundaries and research

### 2.1 Confirmed Cricket Captain information

The [developer's 2026 product page](https://www.childishthings.com/) advertises match-engine changes across formats, faster score prediction/save processing, an updated match screen, improved network play, historical records and ground/team/opponent statistics. It also shows a field editor. These establish product capabilities, not their internal statistical implementation. The [2026 Steam listing](https://store.steampowered.com/app/4756480/Cricket_Captain_2026/) confirms online PvP and single-player support. Neither source documents authoritative hosting, seeds, transaction guarantees or probability formulas.

The developer-published [2010 manual, chapter 4 and tips](https://www.childishthings.com/downloads/2010/CC2010_PC_Manual_UK.pdf) documents the following **historical series mechanics**, not a verified unchanged 2026 specification: recent-performance form; selectable bowling line, length and aggression; editable fields; stamina; batting aggression with a scoring/dismissal tradeoff; batter settling; strike protection; and aggression differentiated by opposing bowler. It describes bounce, wear, weather and outfield conditions, with different benefits for pace and spin, and selectable highlights through ball-by-ball. Its tips discuss pressure, wickets remaining, bowling spells and exploiting conditions.

The [2015 manual, tips chapter](https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/351050/manuals/CC_2015_Manual.pdf?t=1738600896) describes opposition aggression responding to wickets available and restricted scoring, recommends attacking new batters and adapting fields to the situation, and states that its computer opponent does not cheat. This is a developer claim about that edition, not independent evidence about 2026 AI fairness.

The [developer's 2026 Google Play listing](https://play.google.com/store/apps/details?id=uk.co.childishthings.cricketcaptain2026) describes editable batting, bowling, fielding and aggression. It does not disclose a complete latent attribute schema or define how those ratings map to deliveries.

### 2.2 What remains inferred or unknown

| Topic | Evidence status | Implication for Powerplay |
|---|---|---|
| Aggression changes scoring and wicket risk | Historically documented series behavior | Implement explicit, visible risk/reward |
| Conditions affect different bowler types | Historically documented | Estimate IPL effects independently |
| Form, stamina and settling matter | Historically documented | Use bounded state variables, validate their size |
| Detailed technique/power/accuracy latent ratings | Full 2026 schema not established | Own attributes must have independent definitions |
| Logistic models, Markov chains, Bayesian inference inside Cricket Captain | Not disclosed by reviewed sources | These are our proposed methods, never attributed to the game |
| Exact dew, pressure, fatigue, matchup coefficients | Unknown | Estimate where observable; otherwise sensitivity-test |
| 2026 AI policy, hidden assistance or difficulty boosts | Not verified | Require shared rules and information for our AI |
| Field geometry and animation driving outcomes | Unknown | Prefer outcomes driving presentation in Powerplay |
| Network protocol and anti-cheating architecture | Not disclosed | Design and test independently |

A plausible general design is a stateful stochastic delivery process adjusted by players, tactics and conditions. That is an engineering inference compatible with the interface, not reverse-engineered knowledge. Community complaints or tactical guides can identify usability questions but cannot establish algorithms or prove cheating. No executable decompilation or proprietary asset extraction was used.

### 2.3 Independent statistical evidence

[Davis, Perera and Swartz, A Simulator for Twenty20 Cricket](https://www.sfu.ca/~tswartz/papers/t20sim.pdf) provides an independently published precedent: ball outcomes conditioned on batter, bowler, overs and wickets; hierarchical empirical Bayes pooling; target-dependent chasing adjustments; and goodness-of-fit evaluation. It supports the feasibility of statistical delivery simulation. It does not prove our proposed coefficients or tell us how Cricket Captain works. Modern IPL calibration must use our own archive and rules, rather than adopting the paper's older international baselines.

The [Cricsheet JSON specification](https://cricsheet.org/format/json/) documents identities, extras, dismissal types, non-boundary runs and replacements. Its [October 2026 licensing announcement](https://cricsheet.org/article/licensing-and-venues-registry/) states that non-XML match data is now available under the Open Data Commons Attribution License. Preserve source attribution, archive hash, license notice and provenance with future model builds.

## 3. Current engine: inspected implementation

### 3.1 Scope and execution paths

Primary sources inspected: `sim/engine.mjs`, `sim/league.mjs`, `sim/settings.mjs`, `sim/match-awards.mjs`, `sim/runtime-data.mjs`; `tools/build_simulation_model.py`, `build_card_stats.py`, `build_rating_evidence.py`, `rating_model.py`, `rate_cricsheet.py`, `team_balance.py`, `import_2026.py`, `build_runtime_assets.py`, `online_sim.mjs`; `app/rules.mjs`, `app/app.js` match/season flows, `app/online.js`, `app/why.mjs`, `app/saved-game.mjs`; `online_service.py`, `online_rules.py`, `auction_service.py`, `auction_catalog.py`, `server.py`, `db_store.py`; deployment configuration and simulation, playback, rating and concurrency tests. Large generated catalogs were parsed and summarized rather than treated as prose documentation. Existing technical reports were cross-checked against executable source; their accumulated historical sections are not uniformly current.

The active engine is a dependency-free ES module, shared between browser solo games and authoritative Node multiplayer simulation. `createSim()` exposes full-match, innings, squad conversion and bowling-plan functions. `SIMULATION_VERSION=2`; version 1 remains supported for legacy replay. There is no resumable public `stepBall(state, command)` API. Local variables inside `innings()` hold live state until the complete innings returns.

Multiplayer path: authenticated HTTP action → per-room Python condition/RLock → season advancement → `subprocess.run(node tools/online_sim.mjs)` → shared engine → room snapshot/database commit → manager-specific view/SSE. The bridge starts a new Node process and reads `sim/data.json` each invocation; it does not maintain a resident engine worker.

### 3.2 Catalog and attribute inventory

Current files contain 3,452 historical card entries, 10 venues, 126 batter entries containing 1,556 pairwise matchup records, and a separate modern auction catalog included in the browser runtime asset. `sim/data.json` is 7,379,758 bytes; `sim/runtime-data.json` is 5,342,317 bytes. Counts are file entries, not counts of distinct people.

| Data | Actual engine dependency |
|---|---|
| `rm`, `om` | Batter scoring-mean and dismissal multipliers |
| `em`, `wm` | Bowler conceded-run and credited-wicket multipliers |
| `pr`, `po`, `pe`, `pw` | Three phase multipliers for those four strengths |
| `mu[type]` | Batter scoring/dismissal ratios against bowling type |
| `h2h[batterId][bowlerId]` | Additional pair scoring/dismissal ratios, neutral if absent |
| `vn[venue]` | Batter and bowler venue adjustments |
| `hand`, `kind`, `type` | Venue hand-rate adjustment, pace/spin lean, type matchup |
| `bat`, `bowl` | Impact exclusion, bowling-pool ranking, elite condition resistance |
| `overall` | Draft/auction selection and display; not a direct per-ball multiplier |
| `nat`, `spots`, `pos`, `role`, `bowl_balls` | Position legality and shifted batting strength through caller adapters |
| `overseas`, `id` | Squad validation, duplicate identity and nationality limit |
| `wk` | Lineup keeper eligibility; no individual keeping performance |
| `team`, chemistry | Optional scoring/economy lift when caller supplies chemistry |
| `styles`, `group`, displayed statistics and rating metadata | Primarily scouting/UI/selection; do not automatically become per-ball skills |
| `ratingConfidence`, `ratingInterval` | Estimation metadata; not psychological confidence or live form |

Not modeled explicitly: batting technique, individual 4/6 shape, strike rotation skill, finishing beyond phase strengths, bowling accuracy/variation execution, fielding or keeper chances, user aggression, settling, delivery fatigue, recent-game form, psychological confidence, dew progression, shot direction, tactical field plans, no-balls/free hits, detailed dismissal type, non-striker run-outs or flexible live substitutions. Existing venue data contains descriptive fields unused by delivery equations, including some dismissal and handedness-wicket ratios.

### 3.3 Complete delivery formula ledger

Notation: `clip(x,l,h)=max(l,min(h,x))`; phase index is 0 for overs 0–5, 1 for 6–14, 2 for 15–19. Rates are per legal ball unless stated. The following reconstructs executable equations, including defaults.

**Randomness and match conditions.** Mulberry32 advances a 32-bit seed with `0x6d2b79f5`, integer XOR/multiply mixing and division by `2^32`. It is reproducible, not cryptographically secure. Version 2 form is `F=1+0.30(U1+U2-1)`, a triangular distribution on approximately [0.7,1.3], mean 1 and variance 0.015. It is cached separately for each card's batting and bowling discipline. Version 1 uses `0.97+0.06U`. This is random match-day variability, independent of observed recent form.

Box–Muller produces standard normal `Z=sqrt(-2 ln(1-U1)) cos(2πU2)`. Match pitch is `P=exp(0.08Z)` and pace/spin lean is `L=0.05Z'` from another draw pair. Therefore pitch is lognormal with median 1 and mean `exp(0.08²/2)≈1.0032`, not exactly mean-centered. The same pitch/lean applies to both normal innings. Toss winner is 50:50; the standing toss call overrides a random ground field-first rate, otherwise 0.6 at neutral venues.

**Squad conversion.** Exactly 12 distinct player IDs and at most four overseas players are required. Remove the weakest `bat` from batting; remove the weakest `bowl` among the other eleven from bowling. This automatic Impact approximation is not a full IPL substitution state machine and does not guarantee that the nominal twelfth slot is the substituted player. Keeper/bowler-count legality is mainly upstream.

For chemistry level `c`, `lift=1+0.008c`; position loss `d=shift/15`. Effective strengths become `rm'=rm×lift×exp(-0.08d)`, `om'=om×exp(0.20d)`, `em'=em/lift`; `wm` is unchanged. Chemistry level is 2 for at least five cards from one franchise, 1 for at least three, otherwise 0. Solo supplies chemistry; the inspected online bridge supplies position shifts but does not calculate chemistry. This path difference must be deliberately preserved or reconciled, not assumed absent.

**Bowling plan.** Rank by rested/off status, named phase role and bowling rating. Try pools of 5, 6, then 7, subject to named-player count; allocate at most four overs per bowler and prohibit adjacent overs. Search order is `[19,18,17,16,0,1,2,3,4,5,15,6,7,8,9,10,11,12,13,14]`, budget 20,000 search steps per pool. Phase value is:

`V(b,φ)=-ln(em_b×pe_bφ)+0.5ln(wm_b×pw_bφ)+0.8(U-0.5)+roleBonus`,

where role bonus is +3 in the named phase, -3 outside it, otherwise zero. This is randomized preplanning, not state-responsive captain AI. It may use low-rated nonspecialists if eligible pool ranking demands it; the engine itself does not filter that pool with `isBowler`.

**Extras branch.** Before each legal delivery, sample a one-run wide with phase probability `base.wide`; it consumes no legal ball, adds one bowler/team run, and can end a chase. Once four wides have occurred in an over, further wides are disabled. Current probabilities are 0.03618/0.03360/0.06032. The cap is a realism shortcut, not a cricket rule. There are no no-balls or multiple-run wides.

**Venue/type effects.** Let `T=exp(L)` for spin, `exp(-L)` for pace. Venue phase/type run multiplier is `vR=venueTypePhase.runs/T`, wicket multiplier `vW=venueTypePhase.wkts×T`, with venue phase or neutral fallbacks. Second innings additionally uses `I_R=venue.innings.second.runs/venue.overall.runs` and analogous `I_W`; first innings uses 1. No dynamic dew is generated.

**Situation.** At `l` legal balls in an innings allocated `B=6×maxOvers`:

`usual=10-6(l/B)^1.2`; `s=clip((10-wickets-usual)/3,-1,1)`.

`iR=1.03×phaseRun×P×(1+0.06s)`; `iW=1.0×phaseWicket/P×(1+(s<0?0.48:0.20)s)`.

Phase run factors are [1,0.94,1.05], except a chase in the death uses 1.06 instead. Wicket factors are [1,1.09,0.95]. In a chase `q=clip(((target-score)/(B-l)×6-10.5)/6,-0.5,1)`; multiply `iR` by `1+0.10q` and `iW` by `1+0.40q`. The fixed 10.5 par rate is not venue/lineup/state-relative.

**Elite resistance.** `Cbat=1-0.35clip((bat-85)/14,0,1)` and similarly `Cbowl`. `gR=1+(vR-1)×(vR<1?Cbat:Cbowl)`; `gW=1+(vW-1)×(vW>1?Cbat:Cbowl)`. Thus displayed discipline ratings directly influence resistance even where the main strengths are data-derived.

**Dismissals.** `muR=typeRun×pairRun`, `muW=typeOut×pairOut` (missing values 1). With run-out share `r` from the data model (fallback 0.06):

`A=base.out×om×poφ×gW×I_W×muW×iW/(version1?1:Fbat)`;

`S=wm×Fbowl×pwφ`; `D=r+(1-r)S`;

`pDismiss=clip(A×D,0.004,0.30)`; `pRunOutGivenDismiss=r/D`.

Run-outs do not credit the bowler. Without clipping their unconditional probability is `A×r`, independent of bowler wicket strength; clipping breaks that exact invariance at the bounds. Wickets always dismiss the striker, on a legal ball, with zero runs, recorded as `W` or `R`. No catches, lbw or stumping process exists despite generic `b bowler` text. Increment legal/batter/bowler balls before testing the dismissal. Replace striker from fixed batting order; stop at the wicket limit or exhausted order.

**Scoring conditional on survival.** Let `batHere=vn_bat/130`, `bowlHere=vn_bowl/130`, and `H=venue.hand[hand].runs/venue.overall.runs` (otherwise 1):

`M=rm×Fbat×prφ×(em/Fbowl)×peφ×gR×I_R×muR×(1+batHere)×(1-bowlHere)×H×iR×(version1?1:0.98)`.

For `r∈{0,1,2,3,4,5,6}`, initial weights are `w_r=base.runs[r]`, multiplied for fours/sixes by the venue's respective overall boundary ratio divided by its overall run ratio. Solve

`p(r|survive)=w_r exp(λr)/Σ_j w_j exp(λj)`

so its mean approximates `clip(M×base.mean,0.05,5.8)`. Implementation uses 14 binary-search iterations over λ∈[-8,8]. Zero base support remains zero. Current survivor means are approximately 1.4973/1.4571/1.8241; dismissal baselines 0.04212/0.04635/0.08296. All batters share the phase scoring shape except venue boundary reshaping; individual power and single-taking do not independently change that shape.

On a sampled zero, add a one-run bye/leg-bye with conditional chance `model.legBye/base.runs[0]` (fallback numerator 0.028). This uses the original zero probability rather than the tilted zero probability and has no explicit clamp. Consequently unconditional bye rates vary with tilt and survival. A bye adds no bowler/batter runs, but rotates strike. Odd total running runs swap ends; completed overs swap ends again. Stop at target, balls or wicket limit. Logs encode `[batterIndex,bowlerIndex,code]`, with codes 0–6, `w`, `b`, `W`, `R`.

**Results.** Chase target is first score+1; regulation ties trigger repeated one-over/two-wicket eliminators until unequal scores. Each eliminator calls the same innings routine with phase 0 and default pitch=1/lean=0, still builds a full 20-over plan, reuses batting order/forms, and only retains the last pair of super-over scores. It does not preserve full eliminator delivery logs or model unavailable previously dismissed batters. Infinite repeated ties are not operationally bounded.

### 3.4 Ratings, data estimation and hidden dependencies

Simulation strengths are **not simply functions of OVR**. `build_simulation_model.py` estimates four rates by phase, with batting 40-ball and bowling 60-ball pseudocounts from role priors. For example:

`Rφ=clip(((runsφ+40×roleBatRateφ)/(ballsφ+40))/leagueBatRateφ,0.45,1.8)`.

Dismissal ratios use bounds [0.35,2.7], economy [0.6,1.6], wicket rate [0.25,1.8], with corresponding priors/denominators. Overall strength is the unweighted mean of the three phase ratios; phase shape is ratio/mean. Therefore `rm×prφ` reconstructs the phase ratio, rather than weighting a player by phase exposure. Baselines aggregate 2022 onward; survivor run probabilities exclude legal deliveries with dismissals. Dismissal baseline includes all non-retired-hurt dismissals per legal ball; bowler credited wickets use a narrower set. Byes model numerator sums bye runs, not event counts. No-ball treatment differs between batter balls-faced and legal-ball baselines.

`tools/rating_model.py` is `powerplay-ovr-v7`, a separate rating pipeline:

- Auction-context season weights: [0.50,0.25,0.15,0.06,0.04]. Historical weights: [0.90,0.07,0.03] at ≥180 current balls; [0.80,0.14,0.06] at ≥80; otherwise [0.55,0.25,0.12,0.08]. These are actual thresholds; the metadata claim of “85%+ at 100 balls” does not match the code.
- Weighted batting SR: `100(R+45×eraSR/100)/(N+45)`; average `(R+72)/(outs+3)`; boundary percentage `100(boundaries+7.2)/(N+45)`. Runs per season equivalent `R/max(0.25,sumAvailableWeights)`.
- Batting statistical score is `57+clip((avg-21)×0.45,-10,22)+clip((SR-eraSR+10)×0.34,-10,20)+clip((boundaryPct-15)×0.45,-4,8)+min(14,runsEquivalent/58)`.
- Bowling economy `6(C+45×eraEconomy/6)/(N+45)`; strike rate `(N+45)/(W+2.2)`; wickets equivalent `W/max(0.25,sumAvailableWeights)`. Statistical score `62+clip((eraEconomy+0.8-econ)×8,-10,22)+clip((23-strikeRate)×1.4,-6,18)+min(15,wicketsEquivalent×0.62)`.
- If impact evidence exists, blend statistical score 50:50 with an impact percentile score. Impact estimate is `sumImpact/(Nimpact+90)`. Percentile `p=bisect_left(reference,impact)/len(reference)` maps to `44+55(0.65p+0.35t)`, where `t=p^1.35` above 0.5, otherwise `p`.
- Batting peak bonus at runsEquivalent≥700, avg≥45, SR≥eraSR+10: `min(5.5,(runsEquivalent-700)/70+(avg-45)/15)`. Bowling peak bonus at wicketsEquivalent≥24 and econ≤eraEconomy−0.5: `min(4,(wicketsEquivalent-24)×0.35+eraEconomy-econ)`.
- Reliability is `N/(N+50)`; shrink score toward 66. Historical batting with ≥150 runs and ≥100 balls gets a contribution floor `min(87,70+min(12,max(0,avgSeason-20)×0.4)+min(5,max(0,relativeSR-0.9)×20))`. Then add `min(5,max(0,(score-65)×0.2))`; round/clamp discipline ratings to [40,99].
- Approximate interval half-width is `max(1,round(7(1-reliability)+1.5))`, clipped [40,99]; these are heuristic uncertainty bands, not calibrated posterior intervals. All-rounder overall uses the higher discipline plus up to five points when both evidence counts≥60 and lower rating≥70: `min(5,(lower-68)×0.22)`. Role otherwise selects the corresponding discipline. Provisional if unrated or total raw discipline exposure<60.

`build_rating_evidence.py` estimates phase wicket run-values using negative within-year/over covariance of wickets lost with runs remaining divided by wicket variance, trained through 2020. Expected state/venue rates use leave-one-match-out counts, pooling strengths 300 and 600; combined expectation is `max(0,stateRate+venueRate-leagueRate)`. Batting contribution is actual minus expected batting runs plus wicket-value times expected-minus-actual striker dismissals; bowling contribution is expected-minus-actual conceded runs plus wicket-value times actual-minus-expected credited wickets. Non-striker dismissals debit that player's batting impact. Decay candidates [.5,.65,.8,.9,1] and prior counts [30,60,120,240,480] are compared on development years after training; this build logic is more sophisticated than a simple average.

However, the checked-in `rating-validation.json` reports v6, not the current v7 generator's expected validation schema. Existing metadata and historical documents therefore cannot establish a fresh v7 out-of-time validation result. Global reference distributions and priors also require cutoff audits before claiming strict no-future-data prediction for early cards.

Gameplay balancing in `team_balance.py` imposes discipline floors 84/82/80 on the top three eligible specialist batters and bowlers per franchise-season, retaining original ratings and strengths as `performanceRatings`/`performanceStrengths`. It alters strengths as well as display ratings. Admin changes use the same family of transforms. For rating deltas `db=Δbat/15`, `dw=Δbowl/15`:

`rm'=clip(rm exp(.08db),.6,1.6)`, `om'=clip(om exp(-.20db),.5,1.3)`, `em'=clip(em exp(-.06dw),.75,1.35)`, `wm'=clip(wm exp(.16dw),.4,1.4)`.

Admin ratings are limited [20,99]; OVR adjusts by the change in the larger discipline, clipped [20,99]. Supported tuning ranges include runs [.8,1.25], wickets [.7,1.4], chemistry [0,.05], elite resistance [0,1], pitch variation [0,.3]. Global `TUNE` is mutable. Browser applies admin settings; the inspected `online_sim.mjs` does not call `applySettings`. Match creation must snapshot the **effective** policy and strengths rather than assuming browser/server configuration parity.

The checked-in builder for phase strengths is present. Complete original generation logic for venue ratios, type-matchup ratios and `h2h` is not established by that builder; the settings file references `scripts/export_sim.py`, absent from this checkout. Treat those existing generated values as requiring a reproducible provenance rebuild, not as fully audited learned coefficients.

### 3.5 Season state, playback and persistence

`sim/league.mjs` shuffles a round-robin schedule using the season RNG. Match seeds are `floor(U×2^31)` with a persisted draw count. Two sides play best-of-five, stopping at three wins. Larger even leagues cap at 14 games per side; odd counts use the code's full return-half branch and must retain their existing scheduling semantics. Below six teams the top two reach a final; six or more use Qualifier 1, Eliminator, Qualifier 2 and Final. A stale direct-run demo assertion still expects 90 matches/18 games for ten teams, inconsistent with the active 14-game cap.

Win=2 points. NRR=`6(runsFor/ballsFor-runsAgainst/ballsAgainst)`; all-out innings consume 120 balls for NRR. League standings freeze at playoffs. Individual season tallies retain team/card identity, batting average `runs/outs`, SR `100runs/balls`, bowling economy `6conceded/balls`, average `conceded/wickets`, strike rate `balls/wickets`; undefined denominators yield null. Player-of-match points are batting `1.5runs−0.5balls` plus bowling `25wickets−0.7(conceded−1.35balls)`, multiplied 1.15 for a winner's player, with stable key tie-breaking.

Season restore stores table, statistics, seed draw count, played-round count, minimal playoff results and engine version. It is not an in-progress innings snapshot. Full match results live in the room match cache. Engine tagging preserves v1/v2 behavior but does not freeze future catalog/admin changes.

Playback in `app/app.js` reconstructs the completed match from compact logs. It has 1×/2×/4×/8× speeds, pause/skip, local checkpoints and reduced-motion behavior. Watching does not simulate. `app/why.mjs` runs 300 trials at the venue plus 300 neutral trials to produce explanatory odds; it must eventually use frozen model inputs and cannot safely offer access to live future outcomes.

`OnlineService` keeps immutable match ranges in `seasonSteps`, plus each manager's private `seasonStep`. A faster manager can generate future shared results without moving another manager's visible cursor. `expectedStep` prevents duplicate progression from retries/stale tabs. Receipts use player/request ID, canonical action and bounded version acceptance; 128 receipts are retained. Per-room condition locks serialize one process. `_save_room` batches room/session writes, then notifies; failure restores the last saved in-memory room.

SQLite uses WAL and locks; PostgreSQL uses JSONB snapshots and connection pools with min 1/max 5. SQL upserts overwrite complete room bodies; there is no database match-version compare-and-swap, event uniqueness or cross-process simulation ownership. This is appropriate to the current single-writer process, not proof of safe multi-instance operation. Both room state and saved JSON copies are held in memory, increasing memory cost as match history grows. SSE snapshots support reconnect, but a durable delivery event cursor is not yet part of the engine contract.

Auction-to-league transfer authenticates auction participants, requires completed auction/eligible manager count and freezes auction rating overrides into room `auctionCards`. Preserve that snapshot, purse, overseas/keeper metadata, all squads and the existing host launch rule. Draft trades require unlocked team sheets and expire at season start. The unused `_sim_season_py` random-score implementation remains in source but the active Node-missing path returns 503; it is not a valid fallback to extend.

## 4. Fresh baseline verification

Read-only checks executed for this study; no live service or production database was contacted:

| Check | Observed result |
|---|---|
| `node tests/simulation.mjs` | Pass: 300 invariant matches, tilt checks, deterministic replay; synthetic strong side 277/300 wins |
| `node tests/simulation-calibration.mjs --check` | Pass: 164 historical fixtures, five seeds each = 820 simulated matches |
| `node tests/simulation-variety.mjs` | Pass: six immutable legacy replays, form, skill ordering, upset opportunities, version restoration |
| `python -B -X utf8 tests/test_parallel_simulation.py`, `DATABASE_URL=''` | 16 tests pass in 33.609 seconds, disposable SQLite |
| Additional inline 10,000-match experiment | Seeds 700000–709999, cycling the 164 fixture lineups/venues; zero sampled invariant failures |

The 10,000-match experiment processed 2,388,774 delivery events in 5.477 seconds under local Node v22.23.4; process RSS at completion was 151.9 MiB. Mean first-innings score 195.9449, wickets 6.2936, chase wins 52.38%, score p10/median/p90 146/194/248. Checks covered innings ball/wicket limits, over-total reconciliation, bowler quotas, and repeated exact replay every 1,000 matches. This is not an exhaustive law check, peak-memory measurement, production throughput measurement or benchmark of the proposed engine.

Existing calibration comparison:

| Metric | Historical 164 | Simulated 820 |
|---|---:|---:|
| First innings runs | 193.463 | 196.815 |
| Wickets | 6.262 | 6.435 |
| Chase wins | 51.829% | 52.561% |
| Score p10 / median / p90 | 153 / 196 / 235 | 146 / 195 / 252 |
| Phase runs PP / middle / death | 57.293 / 81.085 / 55.085 | 59.962 / 81.906 / 54.946 |

The current engine is reasonably calibrated in aggregate for that selected recent subset, with a wider upper score tail. These fixtures overlap the seasons used to estimate player profiles/baselines, require twelve covered players, exclude unsupported venues and incomplete/method-adjusted matches, and are not an independent predictive holdout. They validate retrospective reproduction, not future forecasting. The repeated fixture draws do not create 10,000 independent historical observations.

Full browser, PostgreSQL outage, end-to-end auction and complete regression suites were **not rerun** for this documentation task. Existing logs are historical evidence, not new results.

## 5. Data feasibility and attribute construction

### 5.1 Available evidence

The supplied `D:/DOWNLOADS/ipl_json.zip` exists and matches the stored SHA-256 `46ff2f5e41147510a55502e52ea8761b216a319974cad907d6ff2d8c2d4be495`. Direct inspection found 1,243 matches from 2008–2026, through 31 May 2026, and 295,732 deliveries including super overs. The aggregate card-stat file contains 3,354 player-season records. The delivery schema actually present contains batter, non-striker, bowler, runs, extras, wickets, actual delivery number, occasional reviews and replacements.

Observed extras events: 9,876 wides, 1,226 no-balls, 4,406 leg-byes, 745 byes and 2 penalties. These are counts of deliveries carrying each extra key, not numbers of extra runs. Dismissals include 9,321 caught, 2,460 bowled, 1,194 run-outs, 883 lbw, 410 caught-and-bowled, 388 stumped, 20 hit-wicket, plus retirements/other rare events. Distinguish retired hurt, retired out and credited wickets rather than equating every wicket-array item with the same event.

No line/length, speed, variation labels, intended aggression, complete field coordinates, shot trajectories, dew or psychological state occur as delivery fields in this archive. Catches recorded do not supply the denominator of catchable chances; economy does not directly measure accuracy. Venue second-innings advantage also contains target, lineup and selection effects, not only dew.

### 5.2 Recommended attribute definitions

Keep stable player ID and season card key. Add versioned `simulationProfile` independently of existing UI ratings. For current players, use a documented as-of-date ability profile; for historical cards, use a season-conditioned profile. Never merge a player's different season cards into one undifferentiated ability.

| Attribute | Construction | Confidence/limitation |
|---|---|---|
| Technique/survival | Context-adjusted non-run-out dismissal propensity | Outcome proxy; does not measure biomechanics |
| Power | Shrunk 6 rate and 6:4 share conditional on context/survival | Boundary dimensions and opposition confound raw figures |
| Strike rotation | Adjusted 1/2/3 probabilities and dot avoidance | Intent and refused singles unobserved |
| Consistency | Between-innings residual variation after exposure/context | Separate uncertainty from true volatility |
| Finishing | Residual death/chase effectiveness pooled toward general batting | Pressure/phase selection confounding; no separate bonus if already explained |
| Pace/spin and hand matchup | Pooled conditional residuals | Pair-specific effects only with sufficient evidence |
| Wicket-taking | Credited dismissal hazard by phase and opponent quality | Run-outs excluded |
| Economy | Conditional run distribution plus illegal-ball cost | Separate wicket censoring and extras |
| Accuracy/control | Illegal-ball propensity plus conservative run-control proxy | Legal-ball line/length accuracy not observable |
| Variation execution | Bowler-type/role prior initially | Designed mechanic until labeled data exists |
| Natural batting positions | Season/career position distribution, reliability and flexible eligibility | Exposure and collapse-driven selection bias |
| Fielding/keeping | Conservative pooled priors, role metadata | Cannot infer chance conversion from catches alone |
| Form | Recent in-game residual performance, separate from ability | Bounded, mean-reverting; avoid double-counting current-player recency |
| Confidence | Small match-state mechanic | Not a factual psychological diagnosis |

Use three phase profiles and a compact set of 6–10 identifiable components per discipline rather than dozens of highly correlated ratings. Display 0–100 values as monotone summaries, with provisional indicators; compute using rates/logits. Retain original batting/bowling/OVR values for catalogs, auctions and saved games. If administrators deliberately change strength, apply one documented transformation to the profile; do not also apply an OVR multiplier to the same evidence.

Historical pack floors are a gameplay policy. Preserve them for compatibility, but report calibration both with and without their effects. Do not silently remove them or disguise them as historical ability. The same applies to chemistry: retain as an explicit rules-policy input, not an empirical conclusion.

### 5.3 Reproducible offline pipeline

1. Parse all deliveries into canonical attempts with legal-ball counters, innings/phase, striker/non-striker, runs/extras, dismissal recipient/credit, replacements, venue ID, player ID, pre-ball score and target. Preserve source corrections and archive version.
2. Normalize venue aliases; keep Mullanpur and Mohali distinguishable where evidence supports it. Do not rely only on city mappings that collapse grounds. Track missing metadata explicitly.
3. Exclude/label rain-reduced matches, super overs and replacements appropriately for each fit; retain them for law tests. Never fill future innings state into pre-delivery features.
4. Fit global/era/phase baselines, then player/role effects and a small interaction set jointly or on cross-fitted residuals. Rebuild venue/type/pair evidence reproducibly rather than stacking raw correlated ratios.
5. Fit sparse profiles with empirical Bayes pooling; store sample size, posterior variance, cutoff and fallback chain. Restrict highly sparse hand/type/pair cells.
6. Publish compact model parameters and profile artifacts with engine/rules/profile versions, hashes, training dates, hyperparameters and calibration metrics. Raw archive stays offline.

Use rolling season cutoffs, for example train ≤2022, tune 2023, evaluate 2024, then roll forward. Tune priors and coefficient choices only within training/development folds. Historical card recreation may use the target season but must be labeled retrospective. Predictive evaluation must build attributes only from data before the held-out match. Latest-season data cannot calibrate a purported 2010 forecast.

## 6. Recommended mathematical model

### 6.1 Choice among alternatives

| Model | Strength | Weakness | Recommendation |
|---|---|---|---|
| Conditional frequency tables | Fast, auditable, stable fallback | Sparse combinatorial cells | Baselines and fallback |
| Multinomial logistic | Positive normalized probabilities, interpretable context terms | Needs regularization and interaction discipline | Primary scoring model |
| Binary logistic hazards | Clear illegality/dismissal modeling | Ordering/conditioning must be consistent | Primary structured-event branches |
| Markov process | Explicit state transitions, replay and incremental decisions | State explosion if fully tabulated | State representation, not giant transition matrix |
| Hierarchical Bayes | Pools sparse players and matchups | Full posterior fitting can be expensive | Empirical Bayes/MAP offline; optional uncertainty draws |
| Monte Carlo | Samples realistic seasons and evaluates policies | Cost rises with nested rollouts | Delivery sampling; offline calibration and limited AI rollouts |
| Deep networks/physical simulation | Potential expressive detail | Missing labels, complexity, difficult explanations | Not justified initially |

These methods are complementary. The chosen model is an augmented Markov simulator whose transition kernel uses pooled logistic/categorical probabilities; Monte Carlo executes trajectories. Bayesian fitting does not imply running MCMC during a match.

### 6.2 State and immutable inputs

`S_t={innings,attemptIndex,legalBalls,score,wickets,target,striker,nonStriker,nextEligibleBatters,bowler,overProgress,quotas,lastOverBowler,freeHit,ends,settling,fatigue,confidence,conditions,tactics,decisionEpoch,status}`.

Immutable match inputs include lineup/bench IDs and profiles, venue, competition rules, Impact policy, settings, engine/model/catalog hashes and initial secret randomness. A typed delivery event records runs off bat, each extra, legal flag, wicket kind/recipient/credit, end changes and state revision. A pure reducer computes `S_(t+1)=f(S_t,event)`. Presentation and standings consume that reducer's output rather than reimplementing laws from commentary codes.

### 6.3 Pooling and normalization

For categorical counts `n_pk` with prior distribution `π_rk` for role/context r:

`p̂_pk=(n_pk+κπ_rk)/(N_p+κ)`.

For binary hazards use a Beta prior: `q̂=(w+α)/(n+α+β)`, posterior variance `α'β'/[(α'+β')²(α'+β'+1)]`. Choose κ/α/β on held-out likelihood, not by inventing strong abilities from two innings. Current 40/60 pseudocounts are useful baselines to compare, not necessarily optimal.

Player scoring residuals may start as `u_pk=log(p̂_pk/π_k)` and then be centered and regularized. Jointly fit or residualize opposing player/venue effects so the same favorable venue does not inflate player, phase, matchup and venue multipliers four times.

Given observed sample n, pair residual `h_pair,k=n/(n+κ_pair)×h_raw,k`; hierarchical fallback is pair → bowler type/hand → player phase → role → league. Estimate effects from residuals after main effects, not raw pair strike rates. Choose shrinkage through validation and enforce identifiability (reference category and sum-to-zero constraints where needed).

### 6.4 Per-attempt event factorization

Use a small rules-valid event grammar, rather than one score-only categorical draw:

`P(event|S,a)=P(deliveryClass|S,a)×P(runs,extras,dismissal,endChanges | deliveryClass,S,a)`.

Delivery class is legal, wide or no-ball. Its softmax uses bowler control, fatigue, plan difficulty and conditions. A no-ball can coexist with bat runs; a wide can coexist with allowed dismissals. Build class-specific legal supports and normalized conditional tables. Ordinary legal deliveries can use survival/credited-wicket hazards followed by run outcomes, with an additional run-out branch for running events. For rare compound events use a shrunk categorical tuple table. This avoids falsely making runs, extras and wickets independent.

Apply free-hit and dismissal legality **before sampling** by masking invalid categories and renormalizing. Do not draw impossible wickets and silently cancel them afterward. Preserve free-hit state across intervening illegal deliveries according to the versioned competition rules. Count attempts separately from legal balls, and keep batter balls faced distinct from bowler legal balls. There is no four-wide rule; use operational chunk limits and save/resume rather than altering legal probabilities.

For credited legal-ball dismissal:

`logit q_t = α_φ + u_survival(batter)+v_wicket(bowler)+βᵀx_t + h_pair + g_attack(a_bat,a_bowl,S_t)`.

Fit the sign of learned effects; for engineered aggression, impose explicit constraints described below. Run-out hazard is separate, involving running choices, striker/non-striker speed proxies, field policy and match context, with recipient and completed-runs outcomes. Dismissal kind is a conditional distribution restricted by delivery class, bowling type, field opportunity and rules. Avoid a uniform 6% run-out share across all contexts.

For scoring conditional on the applicable survival/event branch:

`z_k=log π_(φ,k)+u_(batter,k)+v_(bowler,k)+β_kᵀx_t+h_(pair,k)+G_k(tactics,S_t)`;

`P(R=k|S,tactics,branch)=exp(z_k-z_max)/Σ_j exp(z_j-z_max)`.

Run support includes 0–6 with rare compound/all-run events represented explicitly. Use stable log-sum-exp; for masked support normalize only valid outcomes. This allows a power hitter and a rotator to have equal expected runs with different scoring distributions. Derive expected total runs per attempt by summing over the entire grammar, including wickets and extras, not merely the survivor mean.

### 6.5 Context features and mechanics

Use low-dimensional, bounded features: phase and over fraction, wickets remaining, target deficit, legal balls left, bowler type/hand, batter hand, venue/era, batter exposure, fatigue, conditions and plans. Avoid unrestricted interaction tensors.

**Pressure:** `RRR=6×max(0,target-score)/max(1,ballsLeft)`. Learn baseline attainable rate `r0(S,lineup,venue)` from training states or a compact offline continuation table. Let `pressure=clip(log((RRR+ε)/(r0+ε)),-1.5,1.5)`. Pressure influences AI intent; permit a separately regularized execution effect only if held-out evidence supports it. Do not apply the full RRR response both as automatic aggression and again as an identical direct risk multiplier.

**Aggression:** map five visible batting settings to `A∈{-1,-.5,0,.5,1}`. An illustrative starting logit offset vector for scoring categories [0,1,2,3,4,5,6] is `A×[-.10,-.20,0,0,.25,0,.45]`, with dismissal offset `+.35A+.10A²`. These numbers are **unfitted prototype values**, not Cricket Captain values or accepted calibration. Power modifies the 6 component, technique reduces excess dismissal risk, and rotation modifies 1/2 probabilities. Refit/rebalance jointly; require aggression to improve boundary opportunity at an observable cost, without guaranteeing a higher realized score. Extreme low aggression must also fail when the rate required is high.

Bowling aggression is a distinct risk allocation: increase wicket opportunities and boundary exposure, possibly reduce easy singles through field choice, with plan-specific tradeoffs. There is no universal “max everything” button. Define all offsets against neutral tactics so observational baselines are not accidentally treated as defensive play.

**Settling:** `settled=1-exp(-ballsFaced/τ_batter)`, initially τ in a tunable 8–20-ball range. Add `-c_s(1-settled)` to timing/boundary execution and `+d_s(1-settled)×max(A,0)` to dismissal logit. Center adjustments around the observed exposure baseline, because fitted batting already includes early-innings difficulty. Fit conditional exposure effects; do not mistake weaker lower-order batters for a settling effect.

**Fatigue:** `f_(t+1)=clip(ρf_t+c_attempt×effort+c_heat×heat-c_rest×rest,0,1)`. Count illegal attempts too. Fatigue worsens illegal-ball/control probabilities and costly variation execution; rest reduces it. Use T20-scale effects, not Test-match exhaustion assumptions. Freeze stamina priors and distinguish fatigue from a bowler's normal death-over record.

**Form:** before match m, `F_(m+1)=ρF_m+(1-ρ)clip(residualPerformance_m,-c,c)`, with ability conditioned out. Within a match, modest confidence `C_(t+1)=clip((1-δ)C_t+η×boundedResidual_t,-1,1)`. Defaults should be near zero until validated. No recursively compounding ability boosts after every boundary. Draw bounded day variation once per discipline/match; use normal/lognormal draws only with centering and calibrated variance. A lognormal multiplier with unit mean is `exp(σZ-σ²/2)`.

**Positions:** preserve existing eligibility and displayed losses [-2:9,-1:3,0:0,+1:2,+2:7]. Improve future penalties through pooled, context-adjusted position residuals, accounting for entry over and collapse state. Apply once. Live batting-order changes must use the actual next batter and actual intended position; nominal XII slots can shift after Impact exclusion, so define that semantics explicitly.

**Pitch/venue/dew:** use a shared match latent vector `(pace,turn,bounce,outfield,boundaryEase)` with small correlated normal draws around pooled venue means. A designed dew trajectory can be `D(t)=Dmax/(1+exp(-(t-t0)/s))`, affecting grip/control and outfield with separate bowler-type terms. Missing dew observations require weak priors and sensitivity ranges; second-innings advantage is not sufficient to identify Dmax. Avoid double-counting an existing innings coefficient and dew. Snapshot conditions and expose an uncertain pre-match report before toss choices.

**Fields and plans:** begin with valid templates (balanced, ring pressure, boundary protection, attacking catches) and a few line/length plans. Validate phase restrictions, bowler type and legal field composition server-side. Templates shift runs and chance conversion together. Later, with shot-zone data, use `P(R,W|S,F)=Σ_z P(zone=z|S,plan)P(R,W|z,F,skill)`. Without zone labels, call this a designed abstraction and avoid a detailed coordinate editor implying measured precision. Variations use `P(executePlan)=sigmoid(control-planDifficulty-fatigue+conditions)` and an execution/miss mixture. Do not stack this execution model over another independently fitted control penalty without calibration.

### 6.6 Estimation and calibration objective

Fit offline penalized negative log likelihood:

`L(θ)=-Σ_i w_i log P_θ(event_i|preBallState_i)+λ||β||²+Σ_p||u_p||²/(2τ_role²)+Σ_pair||h_pair||²/(2τ_pair²)`.

Weights may use `w_i=exp(-ln2×age_i/halfLife)` for current ability; select half-life on development folds. Keep era targets and historical profiles distinct. Compare against the current engine and pooled conditional-frequency baseline; retain the simpler option if logistic gains are negligible.

Evaluate held-out delivery log loss, multiclass Brier score, binary calibration and residuals, then match distributions. Optimize secondary simulation discrepancies, e.g. `J=L_holdout+Σ_j λ_j((metricSim_j-metricReal_j)/SE_j)²`, using independent seeds and match-cluster uncertainty. Do not improve mean totals by destroying individual distributions. Hold out the final evaluation period; version every tuning change. Tactical interventions lacking labels are evaluated for cricket plausibility, balance and robustness, not claimed to have empirically estimated causal effects.

## 7. Intelligent captaincy

Use a transparent policy with legal action generation, state evaluation and optional short rollouts. Candidate actions cover bowler selection, legal next batter, aggression, field template and plan. Account for remaining quotas and future death overs: the locally best bowler may need reserving. A feasible-over assignment check must reject actions leaving an impossible remainder.

First release: score actions by expected runs/wickets, residual chase need, wickets/resources, matchup, fatigue and opportunity cost of reserved overs. For a chase use a learned compact `V(S)≈P(win|S)`; first innings use continuation runs/wickets, later defending use win probability. Prefer `argmax_a E[V(S_next)|S,a]`, with shallow lookahead and opponent-policy assumptions documented. This is not solved optimal play.

Use common independent rollout seeds to compare a small finalist set, perhaps 32–128 trajectories at over boundaries only after benchmarks. AI rollout randomness must be separate from authoritative delivery randomness. No AI access to hidden future draws, opponent uncommitted tactics or secret player-day variables unavailable to humans. Difficulty should change policy quality/forecast precision, not outcome probabilities. Explain choices briefly and allow AI autopilot to make the identical types of decisions for absent managers.

Quick modes must not receive a weak policy solely to reward clicking through playback. If policies, committed decisions and seed are identical, presentation mode must have identical results. Interactive changes should create understandable tradeoffs rather than an automatic win bonus. Track action frequency and regret against a stronger offline policy to find dominant exploits.

## 8. Three modes and multiplayer-first architecture

### 8.1 Semantics

| Mode | Simulation | Manager pacing | Tactical changes |
|---|---|---|---|
| Quick Simulation | Server completes same kernel/events under standing AI plans | Independent result consumption | Before match only |
| Ball-by-Ball Playback | Completed immutable events, no resimulation | Fully independent pause/speed/replay | None after generation |
| Interactive Captain | Server advances only committed segments | Shared execution boundary, independent viewing up to committed frontier | At designated decision windows |

Independent viewing and independent authoritative live advancement are different guarantees. Two humans cannot both change future deliveries after one has already observed or simulated them. Preserve current modes exactly and make live captaincy opt-in before the match/competition begins. Do not let a host's “sim all” resolve an opponent's live decisions without the pre-agreed timeout/autopilot rules.

For leagues of more than two managers, each fixture has one batting manager and one fielding manager; spectators and other fixtures have no write authority. Different fixtures can advance independently subject to schedule dependencies. A next round for a team cannot start before its preceding fixture finalizes; standings/playoff entry use finalized results only. If true co-management of one side is later desired, use a single captain lease with explicit handover, not multiple simultaneous writers.

### 8.2 Proposed boundaries and APIs

Keep Python authentication, rooms, auctions and existing routes. Add a match coordinator and durable match/event repository, with JS as the single simulation implementation. Expose pure interfaces conceptually:

```text
createMatch(frozenInputs) -> state
legalActions(state, managerRole) -> allowedActions
validateCommand(state, command) -> acceptedIntent
advance(state, sealedDecisionBundle, randomState, stopBoundary) -> events, state
projectEvents(events) -> scorecard, result
finalizeFixture(matchId) -> exactly-once standings/statistics effects
```

A resident Node worker is recommended if measurements show repeated startup/catalog loading dominates stepping. Use a bounded JSON-lines request queue and per-task IDs; restart workers from durable snapshots. Keep a short-lived subprocess fallback per segment initially if adequate; never launch one process per animation frame. Python should not port probability formulas. No match timer or durable state should depend on a worker's survival.

### 8.3 Fair decision protocol

State machine: `CREATED → LINEUPS_LOCKED → TOSS/INNINGS_SETUP → DECISION_OPEN → DECISION_SEALED → ADVANCING → DECISION_OPEN … → RESULT_PENDING → FINALIZED`. Add recoverable suspended/error states. Persist deadline, epoch, participant roles and fallback tactics at each window.

1. Server opens epoch e at public revision v, defines legal commands, fixed deadline and roles. Defaults are already configured. Bowling choice can be a public stage followed by simultaneous private batting/fielding intents, so each side receives the same declared information.
2. Commands contain `matchId,epoch,expectedRevision,commandId,role,payload`; authenticate ownership. A unique `(matchId,managerId,commandId)` returns the prior receipt on retry. Reject stale epochs and invalid actions; receipt content cannot be reused for a different payload.
3. Store each side's private intent without exposing its contents to the opponent. On lock or deadline, freeze the bundle atomically; last submission timing must not reveal opponent tactics. User-visible intent replacement rules must be fixed in advance. Do not reopen a sealed window when a manager reconnects.
4. At deadline fill missing intent from persisted standing plan/AI. A disconnect gives no extra thinking time and no random redraw. Use a modest window, provisionally 15–25 seconds at over starts, plus wickets/innings changes; confirm pacing in user tests. Routine balls need no mandatory human acknowledgement.
5. Compute segment from the frozen snapshot; commit events, new snapshot/RNG counter, next deadline and receipt together using a DB transaction/CAS. On conflict discard computation and reload; never merge two independently generated results.
6. Publish only after commit. Clients acknowledge/display event sequence numbers and fetch gaps. SSE reconnect/poll returns committed events since cursor; local animation speed never controls deadline or cricket state.

Over-based decisions plus optional wicket boundaries balance depth and delays. Per-ball mandatory two-person approvals can create 240 waits and should not be the default. At 20 seconds for 40 over-start windows, maximum waiting alone is about 13.3 minutes; auto-ready standing plans should reduce this materially. A slower local playback cursor does not pause shared deadlines; show when decisions are due or offer autopilot.

### 8.4 Durable ownership and exactly-once effects

Recommended relational entities:

| Entity | Important constraints |
|---|---|
| Match inputs | Immutable input/model/rules/profile hashes; unique fixture identity |
| Match snapshot | `matchId`, revision, state, secret RNG state/counter, deadline, status |
| Decisions/receipts | Unique manager command ID; epoch, payload hash, result receipt |
| Delivery/events | Unique `(matchId,eventSequence)`; structured event and revision |
| Segment job/lease | Epoch/revision, owner, expiry and fencing token |
| Fixture result | Unique fixture ID; finalized only once |
| Standings/stat effects | Unique fixture-derived effect, committed with finalization |
| Notification outbox | Transactional publication marker for reconnect/broadcast recovery |
| Playback cursors | Manager/device, match, viewed event sequence; never simulation authority |

Transactions should lock the match row or `UPDATE ... WHERE revision=expected AND fence=current`; insert event range and receipt, update snapshot, and finalize result/statistics in a single atomic boundary where applicable. Database uniqueness is the final duplicate defense. SQLite can emulate with `BEGIN IMMEDIATE` and revisions locally; PostgreSQL uses row locking/CAS in staging/production. In-memory RLocks are an optimization, not durable ownership.

Avoid holding a database lock while waiting for a person or running large simulations. Claim a bounded segment with a fencing token, compute outside the transaction, then compare revision/fence in a short commit. A second worker taking over after lease expiry must fence the old worker. On an ambiguous connection failure, query the command receipt/revision before retrying. Exactly-once observable outcomes are achieved through idempotent commits, not by pretending the network delivers once.

After crash: load immutable inputs and last committed snapshot/events, reconcile any segment claim, expire overdue windows deterministically, and resume. All processes must agree on persisted UTC deadlines; clocks require reasonable synchronization. Restarting must not grant a new full decision window repeatedly. During a known platform outage, a documented match-level pause/recovery policy may suspend both sides equally; distinguish that from a single manager's disconnect.

### 8.5 Information and RNG security

Current client-visible seeds and complete playback results are appropriate for completed passive matches, but must not be sent for unfinished interactive matches. Clients submit intent, never outcomes, probabilities, scores or seed requests. Use server-generated high-entropy match randomness. A cryptographic stream or counter-based HMAC draw scheme can derive draws from `(secret,matchId,attempt,drawPurpose,index)`; keep secret material private, and reveal only after finalization if offering audit replay. A public commitment to the seed plus frozen inputs before play can support post-match verification, although it does not alone prove every timing decision was fair.

Store draw counters/purposes and algorithm versions; isolate commentary, AI rollouts and UI randomness. Quick and playback results may reveal full logs only once future human choices are no longer possible. Sanitize SSE, history, error messages, logs and analytics so hidden plans/seeds/conditions are not accidentally exposed. The current full-score playback payload cannot simply be reused as a live-match payload.

## 9. Compatibility contract

| Existing feature | Required migration behavior / regression gate |
|---|---|
| IPL auctions and multiplayer bidding | No change to bidding, budgets, lots, clocks or hidden ratings; snapshot profiles alongside rating snapshot |
| Single-player and multiplayer draft | Keep card eligibility, duplicate-person exclusion, pack floors and offers; profile version accompanies selection |
| Historical cards and current ratings | Preserve keys, statistics and UI ratings; add profiles without rerating existing saves |
| Flexible batting positions | Retain eligibility/penalties and Python/JS consistency; define actual post-Impact position |
| Squad/bench/keeper/overseas management | Validate before lock; preserve legal XII and auction bench selection |
| Trades | Atomic ownership transfer before lock; freeze profile with traded card; no mutation during active fixture |
| Head-to-Head | Best-of-five/first-to-three and individual cursors unchanged |
| Mini League | Existing small-league final qualification unchanged |
| Full League | Schedule cap, NRR, league/playoff boundary and qualification unchanged |
| Season Mode | Versioned continuation; no reseeding or recalculating past matches |
| Auction-to-league | Keep authenticated transition and existing rating snapshot; freeze all new profile inputs |
| Match playback | Legacy log decoder stays; new structured-event decoder projects identical totals |
| Independent pacing | Preserve for quick/playback; distinguish shared live execution explicitly |
| Reconnection | Snapshot plus event-gap fetch, receipt recovery, private viewer cursor |
| Persistence | Local SQLite and real PostgreSQL tests; transaction rollback and model artifact retention |
| Standings, playoffs and awards | Exactly-once result application and stable historical awards; new model policy versioned |
| Match explanation/scouting | Same frozen profiles/model as match; no live future-seed leakage or misleading causal claims |
| Admin settings | Pin per competition/match; edits apply only to future unlocked contexts under explicit policy |

Do not migrate old matches by resimulating them. Version engine, event schema, ruleset, model parameters and effective catalog separately. Preserve v1/v2 playback and continuation artifacts. Start new seasons on v3 only after gates; old seasons stay pinned. Dual-read adapters are safer than rewriting existing room JSON in place. A rollback must continue reading already-created v3 games; simply removing v3 code is not a valid rollback.

## 10. Hosting feasibility

The repository specifies a Render free Python service. PostgreSQL is selected by `DATABASE_URL`; comments identify Neon as intended production storage. This study did not inspect deployment credentials, provider dashboard, actual plan, live Node availability or production memory. `render.yaml` installs Python requirements only; the Dockerfile installs neither Node nor Python dependencies explicitly. Verify deployment packaging before any engine release.

[Render's current free-service documentation](https://render.com/docs/free) states a 15-minute idle spin-down, roughly minute-long wake-up, ephemeral local files, possible restarts and 750 workspace instance hours/month. Free services cannot scale beyond one instance or attach persistent disks. Free Render PostgreSQL expires after 30 days. Therefore SQLite on that filesystem cannot meet durable recovery requirements. External persistent storage is necessary, and a live match may still suffer platform interruption.

[Neon's plans documentation](https://neon.com/docs/introduction/plans) should be checked against the account's actual entitlements before rollout. Public documentation snapshots encountered during research disagree on free storage (0.5 versus 1 GB); use 0.5 GB as a conservative planning assumption, not a verified account limit. Public plan material describes 100 CU-hours and 5 GB public transfer per project/month, with idle scale-to-zero. Budget database wake latency, connection limits and usage suspension; do not assume a free database is always warm.

The probability arithmetic is inexpensive: a few small dot products/softmaxes per attempt. Offline fitting and thousands of validation simulations belong on development/CI machines. Rendering remains browser-side. Use no external inference service or language-model call in the delivery path.

Illustrative capacity budgets, **not measured proposed-engine benchmarks**:

- 250 attempts × 200 bytes/structured event ≈50 KB/match. Seventy league fixtures plus four playoffs ≈3.7 MB raw events per full ten-team season; indexes, snapshots, profiles, WAL and JSON overhead add to this. At a provisional ×3 overhead, 30 retained full seasons already approach 333 MB. Measure actual sizes and retention needs before promising history capacity.
- Ten live fixtures advancing one six-ball segment every 15 seconds yield about 0.67 segment commits/second. Per-ball durable stepping at one attempt/second would instead yield ten commits/second. Do not rewrite every room's entire season history on each ball.
- Broadcasting a 2 KB delta to twenty viewers every two seconds is about 20 KB/s; repeatedly sending 200 KB room histories would be roughly 2 MB/s. Reconnection should page old events, not rebroadcast them routinely.
- Current local benchmark RSS ≈152 MiB is one process at completion; Python, worker duplication, JSON parsing, profile caches and SSE threads add memory. Start with one bounded worker and measure peak RSS under load. Reusing only necessary profile fields reduces memory and payload size.

Provisional release targets: warm p95 command acknowledgement <500 ms, over-segment commit <1 second, reconnect convergence <3 seconds after service/database is warm; total peak memory below 70% of actual instance allowance. Target a full quick match under 100 ms warm kernel execution initially, but measure rather than promise this. Cold start is excluded from warm targets and must be visible/recoverable. Determine a room/viewer admission cap from mixed auction/live-match load; do not infer it from local 10,000-match timing. Backpressure heavy quick-season jobs so auctions and tactical deadlines retain priority.

Conclusion: free tier is credible for development and modest friend groups with durable external storage, small event writes and recoverable deadlines. It is unsuitable for a guarantee of uninterrupted competitive real-time play. A paid always-on service becomes necessary if that guarantee becomes a product requirement, even if raw match compute remains cheap.

## 11. Testing and acceptance strategy

### 11.1 Determinism and laws

Run at least 10,000 seeded matches per candidate build, 100,000 before release across stratified venues, skill bands and mixed historical eras, plus targeted synthetic states. Seeds and frozen model hashes must be logged. Verify all score identities, batter/non-striker attribution, credited wickets, legal balls, quotas, bowler adjacency, strike/end changes, target stop, last-ball chase, zero-legal-ball finish, all-out NRR and complete event projection. Cover wicket+run, no-ball+boundary, wide+stumping, free-hit carryover, non-striker run-out, byes, all-run boundaries, retired hurt/out, replacements and repeated eliminators under the supported ruleset.

Compare uninterrupted execution to save/reload after every delivery and every decision. Compare batched versus single-step execution and browser versus Node for fixed commands. Snapshot authoritative arithmetic/version or quantize probabilities consistently if cross-runtime floating differences arise. Rendering must never consume match RNG. Fuzz invalid/nonfinite profiles, unsupported versions, malformed actions and boundary values; probabilities remain finite, nonnegative and sum to one.

The existing compact engine supports fewer laws: add new cases to v3, do not change legacy replays to retroactively “fix” them. Validate current IPL competition laws from authoritative playing conditions at implementation time and encode a rules version rather than assuming historical seasons all use today's rules.

### 11.2 Historical calibration

Use match-block bootstrap confidence intervals and rolling chronological holdouts. Report first/second innings distributions, phase rates, wickets, dots/singles/twos/fours/sixes, extras by type, dismissal types, collapse frequency, partnerships, early all-outs, chase finish overs, margins, ties and super overs. Account for successful-chase censoring: a winning side did not face its full allocation. Report venue/era/opposition/role/exposure strata and sparse-cell uncertainty.

Predeclare illustrative tolerances for sufficiently large strata: average innings score within 5 runs, wickets within 0.4, chase rate within 5 percentage points, phase rate within 0.3 runs/over, and central quantiles within 10 runs. Use historical sampling uncertainty to decide when these are meaningful; small strata cannot support rigid percentage gates. Require held-out log loss/Brier at least as good as the chosen baseline, no material unexplained subgroup regressions, and calibration reliability curves with uncertainty. Use independent final seeds and seasons after tuning. Do not accept only one overall average or optimize until one chosen fixture winner appears.

### 11.3 Player validity and randomness

Aggregate many simulated seasons per player/profile, with fixed opportunities and realistic lineups in separate analyses. Validate survival, scoring shape, phase skill, economy/wicket tradeoff and evidence coverage; compare rates conditional on balls/opponents rather than only cap totals. Check stronger technique improves survival, stronger control reduces illegals, power shifts boundary mix, and rotators reduce dots where intended. Use paired seeds and confidence intervals for monotonicity, not one-match assertions. Preserve underdog wins and poor elite performances without forcing their frequency. Test consistency as variance at matched means, not as a second hidden skill boost.

### 11.4 Tactics and AI

Run ≥5,000 paired scenarios for each major policy comparison, with seed sets reserved before tuning. Compare low/neutral/high aggression in chases, rebuilding, powerplay and death; verify the tradeoff changes by resources. Test field-plan compatibility, pace/spin matchups, settled/new batters, fatigue/rest and next-over quota feasibility. Search for universally dominant fields, unlimited variation spam, defensive singles exploits and confidence snowball loops. Evaluate AI with identical public information against baseline and random-legal policies; record illegal-action count (must be zero), decision CPU and policy version. Human playtests must evaluate clarity, meaningful choices, wait time and perceived fairness; statistics alone cannot establish enjoyment.

### 11.5 Multiplayer, concurrency and persistence

- Two opposing managers submit simultaneously; ten managers advance separate fixtures; repeated submissions from multiple tabs and devices; spectators attempt writes. One epoch and event range commit once.
- Replay identical request IDs, reuse ID with altered payload, stale/future revisions, delayed packets, disconnect before/after acknowledgement, and retry after an ambiguous database response. Confirm identical receipts and no extra random draws.
- Race deadline closure against last-millisecond submissions; prevent leaked/private tactics and host override advantages. Reconnect cannot reset time or reopen sealed decisions.
- Kill worker/server before compute, during compute, before commit, after commit before broadcast, and during finalization. Expire leases and verify fencing rejects old workers. Inject DB outage, transaction rollback and partial notification delivery.
- Run real PostgreSQL concurrent transaction tests, not only mocked SQLite. Verify unique constraints, revision updates, deadlock retry and pool saturation. Test two coordinator processes even if initial hosting has one instance.
- Reconnect after every event with out-of-order/duplicate SSE, missing cursors and snapshots. Clients converge to the same committed score/hash. Old local playback never changes server state.
- Prove standings, caps, awards and account results update once across crash/retry. No playoffs before prerequisite final results. Slow viewers remain able to watch every past fixture.

Acceptance: zero duplicated/missing committed events or contradictory scorecards, zero unauthorized commands, no result/stat double-application, and recoverability of every acknowledged intent/segment from durable storage. Availability targets must be reported separately from correctness.

### 11.6 Browser and complete regression

Use existing Playwright journeys in Chromium, Firefox and WebKit plus two-browser opposing-manager tests, ten-user Chromium synchronization, mobile viewports, keyboard/screen-reader labels, reduced motion, background-tab throttling, refresh/back navigation, offline/online and exhausted browser storage. Verify a scorecard never reveals future live events, animation speed never grants decision time, and the public screen clearly distinguishes replay from live captaincy.

Run the complete `tools/verify_local.py` matrix in disposable stores after implementation. It covers Python auction/online/rating/catalog/position/reliability suites; Node runtime data, saved-game, playback, simulation, season stats and UI failsafes; data audits; cross-browser journeys and synchronization/soak tests. Add v3-specific suites and PostgreSQL staging separately. Preserve every existing regression, especially auctions→league, hidden ratings, drafts/trades, historical cards, retired-save handling, independent cursors, championship finalization and legacy versions. The runner writes verification artifacts; it was not run wholesale for this report.

### 11.7 Performance and operational tests

Measure CPU, p50/p95/p99 latency, startup, worker RSS peak, Python room-cache growth, DB bytes/write and per-hour usage, connection pools, network egress, SSE thread count and recovery under synthetic concurrent auctions plus matches. Run sustained soak, worker recycling, deployment restart, cold database/service wake and exhausted-quota scenarios. Freeze admission limits from these results; no forced-match resets when resource budgets are exceeded. Serve already committed results while new simulation is queued where possible.

## 12. Existing versus proposed engine

| Dimension | Existing | Proposed | Cost/risk |
|---|---|---|---|
| Outcome distribution | Survivor exponential tilt + wicket hazard | Structured event grammar + conditional logits | Moderate; event accounting is critical |
| Player skill | Four rates and phase multipliers | Independently shaped scoring/control/survival with pooling | Moderate–high offline data work |
| Conditions | Venue ratios and shared random pitch/lean | Pooled vector, optional bounded dynamic dew | Moderate; missing labels |
| Aggression and field plans | Mostly pre-match phase plans | Explicit execution/risk tradeoffs and decision epochs | High balancing effort |
| Form/settling/fatigue | Random independent discipline-day form | Separate bounded persistent/transient state | Moderate; double-counting risk |
| Matchups | Existing type × pair multipliers | Residual pooled hierarchical interactions | Moderate; sparse-data risk |
| AI | Preassigned randomized bowling schedule | Context policy, resource planning, optional rollouts | Moderate–high |
| Replay | Full completed compact logs | Structured immutable events, legacy adapter | Moderate |
| Multiplayer authority | Single-process room lock + shared cached matchdays | Durable revision/event coordinator and private intents | High; highest priority |
| Independent pace | Fully independent passive progression | Preserved passive modes; live shared frontier | Product distinction required |
| Recovery | Completed match/season snapshots | Mid-match snapshots, events, receipts, fencing | High |
| Hosting | Repeated Node subprocess/full JSON rooms | Bounded worker, small transactional event batches | Moderate operational work |

Expected improvement is richer player differentiation, visible tactical tradeoffs, understandable context changes and safer live control. It is not a guarantee that every match looks “more realistic”; uncalibrated extra variables can reduce realism. Keep a neutral-policy baseline, ablation reports and a small identifiable feature set.

## 13. Implementation roadmap and decision gates

Estimates below are planning ranges for one experienced full-time engineer familiar with the code, with review/playtesting help. They are not a commitment; scope and data quality may change them. Total approximately 12–20 engineering weeks, with advanced fields/variations beyond that. Do not begin application changes without a subsequent implementation instruction.

| Phase | Deliverables | Indicative effort | Gate |
|---|---|---|---|
| 0: Freeze contracts | Input/event schema, legacy golden records, effective settings audit, deployment Node/database check | 1–2 weeks | Current features and version pinning reproducible |
| 1: Data/model experiment | Canonical dataset, pooled baseline/logit comparison, attribute uncertainty, chronological evaluation | 2–3 weeks | Beat/match baseline out-of-time; justified attributes |
| 2: Pure incremental kernel | Delivery grammar, reducer, snapshot/restore, deterministic quick run and legacy adapters | 2–3 weeks | 100k simulations, law/property/replay gates |
| 3: Multiplayer coordinator | DB revisions/events/receipts, sealing, leases/fencing, private payloads, recovery and finalization | 3–5 weeks | Multi-client/process crash and concurrency tests pass |
| 4: Passive-mode integration | Quick/playback, catalog/auction/season adapters, cursors and explanations | 1–2 weeks | Full existing regression and cross-browser pass |
| 5: Captain beta | Over/wicket decisions, aggression/templates, AI/autopilot, timeout UX | 2–3 weeks | Fairness, tactics and human pacing tests pass |
| 6: Capacity/release | Mixed-load soak, quotas/retention, observability, feature flag/canary and recovery drill | 1–2 weeks | Supported limits and rollback proven |

Stages may overlap in design but multiplayer tests must not be deferred until the UI is complete. Build advanced shot-zone fields, individual variation repertoires, elaborate confidence and optimized AI only after the simpler version succeeds.

Release with an engine-v3 flag for new test competitions, then opt-in private rooms, then new seasons. Keep existing competitions pinned. Retain an audit record of accepted tactics, model/rules hashes and final state. Monitor calibration drift, deadline fallback frequency, disagreement recovery, latency, memory and DB usage. Roll back new creation if gates fail while continuing existing versioned matches.

## 14. Risks, limitations and go/no-go criteria

| Risk | Consequence | Mitigation |
|---|---|---|
| Unobserved tactical labels | Attractive but unsupported detail | Explicitly designed mechanics, conservative priors and ablations |
| Correlated adjustments | Inflated stars/venues and implausible totals | Joint/residual fits, one source per effect, calibration strata |
| Sparse historical profiles | Unstable specialist and matchup ratings | Hierarchical pooling, provisional indicators and neutral fallback |
| Presentation leaks future outcomes | Unfair live match | Separate live payloads, secret randomness, committed-only events |
| Repeated simulation or stale writer | Conflicting results and standings | DB uniqueness/CAS, idempotent receipts and fencing |
| Version/catalog drift | Broken recovery and explanations | Immutable effective-input snapshots and retained artifacts |
| Human waits | Long sessions and abandonment | Standing plans, over windows, autopilot, no global room barrier |
| Free-tier restarts/quotas | Delays despite correct state | Durable recovery, usage budgets and explicit availability limits |
| Catalog/auction regression | Loss of core product reliability | Adapter contracts and full unchanged regression matrix |
| Overfitting benchmark | Good averages, poor cricket | Chronological holdout, distribution/player checks and playtests |

**Go** for an offline v3 model experiment and incremental kernel once implementation is authorized. **Go** for passive modes when they retain legacy behavior and improve validated distributions. **Go** for live captaincy only when private simultaneous decisions, durable segments, recovery and exactly-once results are demonstrated under failures. **No-go** for claiming measured dew/field/psychology effects without evidence, shipping live captaincy atop the current whole-match subprocess contract, or guaranteeing always-available competitive play on free hosting.

Powerplay's existing data and shared engine make this a credible project. The strongest route is a compact statistical model with disciplined calibration and a durable multiplayer coordinator. Reliability, explainable tactics and enjoyable pacing should decide how much complexity to add.
