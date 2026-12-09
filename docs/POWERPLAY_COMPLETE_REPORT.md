# Powerplay complete project report

Powerplay is a browser-based IPL auction and franchise cricket simulator. You manage a franchise, build a legal squad, set your lineup and bowling plans, and compete through simulated T20 matches and seasons. You can play alone against AI or create a private room and play with friends.

This report explains the product first, then how its features are implemented and verified. Development records, imported documents and commit history are collected at the end. It remains the single detailed report for the repository; the README is only a short entry point.

## Reading order

- [Part I — Project overview, features and user journeys](#project-overview)
- [Part II — Technical design and feature implementation](#technical-implementation)
- [Software and tools](#source-docs-powerplay_engineering_guide-2-software-and-tools)
- [Architecture and source ownership](#source-docs-powerplay_engineering_guide-3-architecture-and-ownership)
- [Data, identities and rating mathematics](#source-docs-powerplay_engineering_guide-4-data-identity-and-rating-mathematics)
- [Drafts, lineups and auctions](#source-docs-powerplay_engineering_guide-5-draft-lineup-and-auction-rules)
- [Match simulation and form mathematics](#source-docs-powerplay_engineering_guide-13-simulation-delivery-by-delivery)
- [Server protocols and reliability](#source-docs-powerplay_engineering_guide-6-http-realtime-and-trust-boundaries)
- [Verification and measured results](#source-docs-powerplay_engineering_guide-18-verification-and-evidence)
- [Setup, operation and deployment](#source-docs-powerplay_engineering_guide-19-setup-operation-and-deployment)
- [Detailed source and test reference](#source-docs-engineering_reference)
- [Part III — Development history and imported records](#historical-material)
- [Automatically maintained commit history](#version-history)

<a id="project-overview"></a>
## Part I — Project overview

### What the project is about

The game brings together two cricket decisions: choosing players within constraints and using those players in a match. Auctions test purse management and squad construction. Drafts let you select historical season cards. The shared simulation then turns player evidence, batting order, bowling plans, matchups, pitch and seeded variation into delivery-by-delivery results.

Powerplay is a management simulator rather than a manual batting/bowling action game. Users make franchise and tactical decisions; the engine generates the match. A rating represents underlying ability, not a guaranteed performance in every match.

### Main goals

- Make cricket management playable directly in a browser with a simple interface.
- Support both solo play and private multiplayer rooms.
- Ground player abilities and season cards in supplied cricket evidence.
- Keep squad, positional, purse and ownership rules consistent.
- Generate varied, reproducible matches while preserving the advantage of better skill over many games.
- Recover safely from refreshes, disconnects, retries and damaged saves.
- Keep technical complexity in the implementation rather than adding overwhelming controls.

### Who uses it

A solo manager drafts or bids against AI and manages a season. Multiplayer managers join a shared room and control their own franchise. The host has specific room-management permissions, such as starting or closing supported phases. AI fills eligible unclaimed teams when the room is configured to use bots. Optional sign-in and local administration are supporting capabilities; they do not replace server membership/permission checks.

<a id="feature-implementation-map"></a>
### Features and how they are implemented

| Feature | What the user does | Technical implementation and detailed reading |
| --- | --- | --- |
| Auction formats and retentions | Choose a supported 2026 auction mode, manage retained contracts and select a franchise | Catalog/contract data, prepared player sets, purses and mode rules in auction_catalog.py, auction_sets.py, auction_service.py and app/auction.js; [rules](#source-docs-powerplay_engineering_guide-5-draft-lineup-and-auction-rules) |
| Live bidding | Bid under a 5/10-second clock, use a ceiling and compete with human/AI managers | Server-owned deadlines/lot transitions, resource validation, lot references, AI valuation and pending-action protection; [transactions](#source-docs-powerplay_engineering_guide-7-duplicate-action-protocol-and-transactions) |
| Private multiplayer rooms | Create/join a room, choose a team, ready up and chat | Authenticated room membership, host rules, versioned long polling for auctions and personalized SSE for drafts/leagues; [protocols](#source-docs-powerplay_engineering_guide-6-http-realtime-and-trust-boundaries) |
| Historical pack draft | Pick season cards from one pack, reroll or let the timeout choose legally | Evidence-backed packs, legal slot checks, a persisted two-minute turn deadline, automatic picks and exhausted-offer recovery; [draft rules](#source-docs-powerplay_engineering_guide-5-draft-lineup-and-auction-rules) |
| Playing XII and tactics | Choose keeper/bowlers, batting order, Impact player and phase plans | Shared browser/server legality, stable-identity uniqueness, positional penalties, home/away orders and opponent bowling plans; [rules](#source-docs-powerplay_engineering_guide-5-draft-lineup-and-auction-rules) |
| Scouting, comparison and shortlist | Compare cards, inspect strengths and maintain targets/budgets | Existing tools in app/auction-features.mjs, scouting modules and catalog statistics; [source reference](#source-docs-engineering_reference) |
| Player ratings | Assess batting/bowling ability and season evidence | Era-aware, role-aware statistical model, shrinkage, uncertainty and explicit pack floors kept separate from original performance; [rating mathematics](#source-docs-powerplay_engineering_guide-4-data-identity-and-rating-mathematics) |
| T20 match simulation | Watch or obtain a quick result after setting the team | Shared seeded JS engine, legal bowling plans, delivery probabilities, extras, wickets, pitch, matchups and Super Overs; [engine](#source-docs-powerplay_engineering_guide-13-simulation-delivery-by-delivery) |
| Match-day variety | See lower-rated players occasionally excel while skill still matters | Rating-independent triangular form, scoring/survival effects and fixture calibration in engine version 2; [mathematics](#source-docs-powerplay_engineering_guide-14-version-2-mathematics-and-calibration) |
| Leagues, series and playoffs | Advance matchdays and compete for the trophy | Seeded scheduling, standings/NRR, best-of-five series, playoff stages and cap tallies; [seasons](#source-docs-powerplay_engineering_guide-16-seasons-statistics-and-results) |
| Playback and scorecards | Pause, change speed, skip or replay a completed game | Immutable result/log, derived playback state, bounded checkpoints and one-time completion receipts; [playback](#source-docs-powerplay_engineering_guide-10-playback-and-completion) |
| Independent online progress | Play at your own pace while others simulate ahead | Generate each matchday once, cache results and track each manager's expectedStep/seasonStep; [progress](#source-docs-powerplay_engineering_guide-8-reconnect-and-independent-progress) |
| Trades and franchise career | Prepare offers, accept valid trades and continue supported career seasons | Explicit action handlers, ownership/resource validation, career state/history and scoped unsaved form recovery; [edit recovery](#source-docs-powerplay_engineering_guide-11-unfinished-edits-and-simple-ui) |
| Refresh and reconnect recovery | Return to saved progress after interruption | Persistent room snapshots/receipts, guarded synchronization, validated browser saves and engine-version pinning; [saved data](#source-docs-powerplay_engineering_guide-9-saved-data-and-recovery) and [compatibility](#source-docs-powerplay_engineering_guide-15-compatibility-and-deterministic-replay) |
| Clear, accessible controls | Understand unavailable actions and use dialogs on smaller screens | Short reasons, pending states, semantic dialogs, focus restoration, responsive layout and reduced-motion handling; [UX](#source-docs-powerplay_engineering_guide-11-unfinished-edits-and-simple-ui) |
| Diagnostics and local settings | Recover from errors or intentionally tune local configuration | Sanitized error references/rotation, separate validated local admin store and loopback restrictions; [diagnostics](#source-docs-powerplay_engineering_guide-12-diagnostics-and-privacy) and [setup](#source-docs-powerplay_engineering_guide-19-setup-operation-and-deployment) |

### Typical user journeys

**Solo auction:** choose a mode and franchise, review retained players, enter the auction, bid/build a squad, choose a legal XII and launch a tournament. Follow standings, scorecards and playback; use supported franchise-career actions after completion.

**Solo draft:** start a draft, choose historical cards for legal positions, use limited rerolls when useful, finalize the team/tactics and enter the season. The same seed and compatible engine/data allow completed rounds to be reconstructed after refresh.

**Multiplayer:** host or join a private room, identify your manager/team, ready up and complete the auction/draft. After lineup preparation, advance through cached matchdays at your own pace. Reconnect first obtains authoritative state before controls become active.

### How we built the project, logically

The implementation can be understood in layers, even though the actual commit chronology is recorded later:

1. Prepare player identities, season statistics, memberships and modern contracts. Compute statistical ratings while retaining evidence and distinguish generated gameplay floors.
2. Express squad/position/purse rules so both frontend hints and server decisions agree. Reject illegal teams before simulation.
3. Build a seeded delivery engine whose scoring and dismissal probabilities depend on players, phases, conditions, plans and match situations.
4. Add season scheduling, standings and player tallies over immutable match results.
5. Connect the browser interface to solo state and authoritative multiplayer services, using the same engine through a Node bridge.
6. Persist results and actions, recover from failures and keep each manager's viewing/navigation separate from shared game state.
7. Test helpers, services, full browser journeys, concurrency, catalog rebuilds and aggregate simulation behavior before treating the implementation as verified.

The following chapters explain these layers in detail. Technical limits and measured results belong with the implementation; imported records and our working history are kept afterward.

<a id="technical-implementation"></a>
<a id="source-docs-powerplay_engineering_guide"></a>
## Part II — Technical design and implementation

These are the current engineering chapters. Their order follows the system from software and architecture through data/gameplay, simulation, server reliability, user experience, verification and operation. Existing anchor names are retained so links and automatic history updates remain compatible.


<a id="source-docs-powerplay_engineering_guide-2-software-and-tools"></a>
## Software and tools

| Software/tool | Actual role | Version/configuration |
| --- | --- | --- |
| Python | HTTP server, services, data processing and tests | Local 3.12.10; CI selects 3.12 |
| Python standard library | HTTP/socket server, threads, JSON, SQLite, logging, hashes, subprocesses, temporary files, unittest | Included with Python |
| Native JavaScript ES modules | Browser app and reusable simulation | No frontend bundler required |
| Node.js | Shared simulation for authoritative multiplayer and Node assertion tests | Local v22.23.4; CI selects 22 |
| HTML/CSS | Screens, dialogs, disclosure, responsive layouts and team palettes | app/ |
| SQLite | Local/CI room/session snapshots and admin settings | Python sqlite3; WAL mode |
| PostgreSQL | Optional persistent server backend | Selected by DATABASE_URL; real outage test skipped |
| psycopg / psycopg-pool | PostgreSQL driver and bounded pools | Local 3.3.9 / 3.3.3; requirements >=3.2 |
| Playwright for Python | Browser actions, failures, screenshots and layout assertions | Local 1.65.2 |
| Chromium / Firefox / WebKit | Compatibility test engines | Recorded 159.0.8154.6 / 159.0 / 27.2 |
| Git | Diffs, commits, history and remote updates | Local 2.56.0.windows.3 |
| GitHub Actions | Automated gameplay checks and version-guide maintenance | .github/workflows/ |
| PowerShell | Windows shell/environment setup | Development tool |
| ripgrep (rg) | Fast source/caller discovery | Development tool |
| Codex desktop | Coding assistance, source inspection, patches, commands and evidence review | Development tool, not shipped in gameplay |
| Render | Existing hosting definition | render.yaml; local verification did not deploy |
| Docker | Existing container file; attempted disposable database setup | Engine failed to start; no container/outage evidence |

There is no npm install step for native engine tests. Playwright is installed separately from the production requirements. Versions describe the measured environment, not a promise that unpinned packages stay unchanged. No third-party monitoring or browser analytics service was added.



<a id="source-docs-powerplay_engineering_guide-3-architecture-and-ownership"></a>
## Architecture and ownership

```mermaid
flowchart TD
  B[Browser actions] -->|Solo| E[Shared JavaScript engine]
  B -->|HTTP mutations| H[Python HTTP handler]
  H --> A[AuctionService]
  H --> O[OnlineService]
  A --> D[SQLite or PostgreSQL]
  O --> D
  O -->|JSON subprocess bridge| N[Node online_sim.mjs]
  N --> E
  A -->|Long poll| B
  O -->|SSE snapshots| B
  E --> R[Result and delivery log]
  R --> V[Scorecards, standings, playback and explanations]
```

Solo uses browser storage and seeded reconstruction. Multiplayer validates and persists on the server before returning an authorized room view. Browser hints never authorize spending or ownership.

There are two existing multiplayer products: live auction and historical draft/league. Both were strengthened rather than replaced with a third generic service. Browser and Node run the same cricket engine, preventing language-specific rule drift. Missing Node causes a clear service error rather than silently substituting a weaker engine.

| Source | Responsibility |
| --- | --- |
| [server.py](../server.py) | Routes, static delivery, HTTP boundaries, SSE, admin and startup |
| [auction_service.py](../auction_service.py) | Auction clock, bids, permissions, receipts and rollback |
| [online_service.py](../online_service.py) | Sessions, draft/lineup/league, trades, shared results and personal progress |
| [db_store.py](../db_store.py) | Database adapters, transactions and safe loading |
| [diagnostics.py](../diagnostics.py) | Sanitized references and bounded logs |
| [auction_catalog.py](../auction_catalog.py), [auction_sets.py](../auction_sets.py) | Auction cards/contracts and set preparation |
| [online_rules.py](../online_rules.py) | Server lineup legality |
| [app/app.js](../app/app.js) | Main UI, solo saves, recovery, dialogs, playback and seasons |
| [app/auction.js](../app/auction.js) | Auction UI/networking, pending bids and tournament launch |
| [app/online.js](../app/online.js) | Online actions, SSE, trades and playback handoff |
| [app/auction-features.mjs](../app/auction-features.mjs) | Compare, shortlist, planner, reports, history and career |
| [app/action-feedback.mjs](../app/action-feedback.mjs) | Shared blocked-bid explanations |
| [app/edit-drafts.mjs](../app/edit-drafts.mjs) | Bounded unsaved-edit recovery |
| [app/saved-game.mjs](../app/saved-game.mjs) | Game/auction save validation and playback schemas |
| [app/rules.mjs](../app/rules.mjs) | Browser lineup rules and position penalties |
| [app/why.mjs](../app/why.mjs) | Seeded match explanations and review |
| [app/clubhouse.css](../app/clubhouse.css) | Calm visual system and mobile/action polish |
| [sim/engine.mjs](../sim/engine.mjs) | Seeded delivery engine, form and engine versions |
| [sim/league.mjs](../sim/league.mjs) | Fixtures, table, playoffs, tallies and restoration |
| [sim/settings.mjs](../sim/settings.mjs) | Defaults and intentional validated overrides |
| [tools/online_sim.mjs](../tools/online_sim.mjs) | Python-to-JS JSON bridge |
| [tools/rating_model.py](../tools/rating_model.py) | Statistical player rating computation |
| [tools/team_balance.py](../tools/team_balance.py) | Gameplay floors over preserved performance ratings |
| [tools/rate_cricsheet.py](../tools/rate_cricsheet.py) | Rebuild orchestration and mandatory audits |
| [tools/build_runtime_assets.py](../tools/build_runtime_assets.py) | Compact catalog and gzip sidecars |
| [tools/verify_local.py](../tools/verify_local.py) | Disposable full regression matrix |



<a id="embedded-diagrams"></a>
## Embedded architecture diagrams

<a id="source-docs-project_report-diagrams-multiplayer_bidding_sequence"></a>
### multiplayer bidding sequence

Original source: `docs/project_report/diagrams/multiplayer_bidding_sequence.mmd`.

```mermaid
sequenceDiagram
  participant H as Host Browser
  participant G as Guest Browser
  participant S as server.py / AuctionService
  participant DB as db_store (SQLite / Neon Postgres)

  H->>S: POST /api/auction/create (mode, team, playerName, bidTimer)
  S->>DB: Save room + frozen ratingSnapshot + lobbyDeadline (+300s)
  S-->>H: code, playerId, sessionToken, view(room)
  G->>S: POST /api/auction/join (code, team, playerName)
  S-->>G: playerId, sessionToken, view(room)
  G->>S: GET /api/auction/poll?code=...&version=V (15s long-poll)
  H->>S: POST /api/auction/act (start / force=true)
  S->>DB: Commit phase='room', lotIndex=0
  S-->>G: Long-poll wakes with updated room
  H->>S: POST /api/auction/act (bid, lotKey, amount)
  S->>S: Acquire r['cond'], validate lotKey, increment, purse reserve
  S->>DB: Persist before ack
  S-->>H: 200 OK (version V+1)
  S-->>G: Long-poll wakes with version V+1
```

<a id="source-docs-project_report-diagrams-rating_and_etl_pipeline"></a>
### rating and etl pipeline

Original source: `docs/project_report/diagrams/rating_and_etl_pipeline.mmd`.

```mermaid
flowchart LR
  A["Cricsheet IPL Ball-by-Ball Archive"] --> B["cricsheet-card-stats.json & rating-evidence.json"]
  C["ipl_2026_auction_squads.json & ALL_PLAYERS_2026"] --> D["tools/build_canonical_names.py -> canonical-names.json"]
  B & D --> E["tools/rating_model.py (powerplay-ovr-v5)"]
  E --> F["sim/data.json (3,452 cards + 10 All-Time XIs)"]
  C & D & E --> G["tools/import_2026.py -> app/auction-2026.mjs (407 cards, 397 pool)"]
  E & F & G --> H["tools/audit_ratings.py (3,859 cards, 0 errors)"]
```

<a id="source-docs-project_report-diagrams-system_architecture"></a>
### system architecture

Original source: `docs/project_report/diagrams/system_architecture.mmd`.

```mermaid
flowchart TB
  subgraph Client["Browser Client (ES Modules, Vanilla JS/CSS)"]
    UI["app/index.html + app/app.js"]
    AUC["app/auction.js (Solo & MP Auction)"]
    ONL["app/online.js (Draft & League MP)"]
    DATA["app/auction-data.js + app/auction-2026.mjs + sim/data.json"]
    LS["localStorage (powerplay_auction_v9, powerplay-private-rooms-v1)"]
  end

  subgraph Server["Python 3.12 ThreadedTCPServer (server.py)"]
    AS["AuctionService (auction_service.py)"]
    CAT["Catalog (auction_catalog.py)"]
    OS["OnlineService (online_service.py)"]
    DB["db_store.py (Dual-Backend Adapter)"]
  end

  subgraph Storage["Persistence"]
    SQL["SQLite WAL (.data/auctions.sqlite3, online.sqlite3)"]
    PG["Neon PostgreSQL (DATABASE_URL, JSONB)"]
  end

  UI --> AUC & ONL & DATA
  AUC <-->|"REST + 15s Long-Poll"| AS
  ONL <-->|"REST + SSE"| OS
  AUC <--> LS
  AS --> CAT & DB
  OS --> DB
  DB -->|"Local/CI"| SQL
  DB -->|"Production"| PG
```



<a id="source-docs-powerplay_engineering_guide-4-data-identity-and-rating-mathematics"></a>
## Data, identity and rating mathematics

<a id="source-docs-powerplay_engineering_guide-canonical-data-and-independent-versions"></a>
### Canonical data and independent versions

The project uses supplied Cricsheet statistics, membership evidence and the supplied modern roster. Historical cards are in [sim/data.json](../sim/data.json), modern auction cards/contracts in [app/auction-2026.mjs](../app/auction-2026.mjs), and compact browser output in [sim/runtime-data.json](../sim/runtime-data.json). Shared metadata is expanded by [sim/runtime-data.mjs](../sim/runtime-data.mjs).

Stable human identity differs from a season card key. Multiple season cards or aliases can represent one player. Duplicate rules use identity where appropriate rather than assuming different key strings mean different humans. Membership audits compare evidence, not reputation.

| Version | Meaning |
| --- | --- |
| powerplay-ovr-v7 | Statistical rating model |
| team-season-six-v1 | Explicit pack balance policy |
| season-phase-v1 | Data-driven simulation profile metadata |
| SIMULATION_VERSION=2 | Runtime match engine |
| saveVersion=1 | Browser game save envelope |
| powerplay-edits-v1 | Local unfinished edits |
| powerplay-playback-v2 | Viewing checkpoints; old v1 reads retained |

Changing one does not automatically migrate all others. The recent simulation work did not rerate players.

<a id="source-docs-powerplay_engineering_guide-existing-rating-model"></a>
### Existing rating model

The role/era-aware model combines observed rates with context-adjusted impact, shrinking low samples toward priors. Historical cards use target/prior seasons; auction evaluation uses weights 50/25/15/6/4 over current and four previous years. The loop never reads future years.

The actual historical weighting branches in `_season_weights` are 90/7/3 for 180+ target-discipline balls, 80/14/6 for 80+, otherwise 55/25/12/8. These exact branches are more precise than older model-description prose.

Let weighted batting runs, balls, outs and boundary counts be R, B, O, Q; weightSum includes used seasons:

```text
SR = 100 * (R + 45 * eraSR / 100) / (B + 45)
AVG = (R + 3 * 24) / (O + 3)
boundaryPercent = 100 * (Q + 45 * 0.16) / (B + 45)
equivalentRuns = R / max(0.25, weightSum)
statScore = 57
          + clamp((AVG-21)*0.45, -10, 22)
          + clamp((SR-eraSR+10)*0.34, -10, 20)
          + clamp((boundaryPercent-15)*0.45, -4, 8)
          + min(14, equivalentRuns/58)
```

When impact exists, its sum is shrunk by impact count+90, mapped through an empirical percentile reference and blended 50/50 with statScore. Otherwise use statScore. Exceptional 700+ equivalent-run seasons meeting average/strike-rate thresholds receive a bounded bonus. Reliability=B/(B+50); score=66+reliability*(rawScore-66).

The existing v7 target-season contribution floor requires 150 runs and 100 balls. It uses individual average/era-relative strike rate, capped at 87 before a monotonic batting adjustment up to five points. It is independent of team wins and separate from new form randomness.

For weighted bowling conceded runs C, balls B and wickets W:

```text
economy = 6 * (C + 45*eraEconomy/6) / (B+45)
bowlingStrikeRate = (B+45)/(W+2.2)
equivalentWickets = W/max(0.25, weightSum)
statScore = 62
          + clamp((eraEconomy+0.8-economy)*8, -10, 22)
          + clamp((23-bowlingStrikeRate)*1.4, -6, 18)
          + min(15, equivalentWickets*0.62)
```

Bowling uses the same impact/reliability approach and a bounded high-volume/low-economy bonus. Grades round to 40..99. Uncertainty widens with low reliability. Missing evidence returns no grade rather than invented performance. Specialist overall follows its discipline with evidence fallback. All-rounders use the higher discipline plus a bounded bonus only when both disciplines have enough evidence and the weaker grade is at least 70. Exact fallback/confidence metadata is in rate_player.

<a id="source-docs-powerplay_engineering_guide-explicit-pack-floors-and-rebuild-safety"></a>
### Explicit pack floors and rebuild safety

Each playable pack must have three distinct specialist batters and three specialist bowlers at 80+. Eligible top-three specialists have minimums 84/82/80 only if below them. Existing stronger values remain. Eligibility requires a rated team/season and 30 batting or 24 bowling balls.

Original values remain in performanceRatings, affected engine values in performanceStrengths, and teamBalance records floors. clear_team_balance restores originals before rebuilding so boosts never compound. The new engine adds no permanent card bonus.

The rebuild checks archive hashes, aligns membership, rates season/auction contexts, applies explicit floors, synchronizes modern pool/retention copies and runs both audits before runtime generation. Canonical outputs are written during the pipeline; this is not one atomic transaction across every file. Run it in a clean/recoverable checkout. Individual runtime writes use temporary files plus os.replace and avoid rewriting unchanged files.

The rebuild integration test executes the real pipeline twice in a disposable copy and checks stable membership, statistics and ratings. Audits establish supplied-evidence consistency, not independent resolution of uncertain identities.



<a id="source-docs-powerplay_engineering_guide-5-draft-lineup-and-auction-rules"></a>
## Draft, lineup and auction rules

Existing drafts keep one pack visible. Large-room offers prefer useful legal choices, fill missing roles late and replace dead offers without charging rerolls. Rerolls never reset a turn deadline.

Each turn has a persisted two-minute deadline. Multiplayer's worker enforces it without browsers. Solo executes an overdue auto-pick when browser code runs again; a closed browser is not a background server. Old drafts without deadlines receive one fresh window, not repeated reconnect extensions.

Manual/timeout picks share the room lock/current-turn checks. Auto-selection picks the strongest legal available card in a preferred slot, with Impact as fallback. Both cannot win one turn. Keeper, bowling, overseas, identity and positional rules remain enforced.

Flexible batting positions retain drops: two places higher 9, one higher 3, natural 0, one lower 2, two lower 7. Openers share the opener mapping; specialist bowlers use late slots; Impact is separate. Batting-position penalties affect batting strengths, not bowling economy. Tests compare browser/server home/away shifts and opponent plans.

An impossible draft now persists draft.error, displays one recovery explanation and stops repeated automatic attempts. Picks remain preserved. Host Close, Leave and chat remain available. Legality rules are not silently relaxed to force progress.

The auction already supports sequential sets, retained contracts, 5/10-second clocks, server-owned lot completion, purses and AI. The current lot/lotKey prevents delayed actions applying to the next player. Tokens establish membership; a supplied playerId must match. Host actions require server authorization.

New bidBlockReason explains, in order: no lot, paused auction, closing lot, already leading, full squad, overseas cap, insufficient purse and insufficient reserve. It uses capacity 25 and reserves 0.30 Cr per remaining minimum place up to 18 contracts. Example: with 16 contracts, the current bid must leave one minimum contract's reserve after signing this player. This helper explains the UI; server financial checks remain authoritative.



<a id="source-docs-powerplay_engineering_guide-13-simulation-delivery-by-delivery"></a>
## Simulation delivery by delivery

<a id="source-docs-powerplay_engineering_guide-preparing-the-match"></a>
### Preparing the match

createSim returns match, innings, sides and bowlingPlan. match validates engineVersion, seeds Mulberry32, resolves venue and prepares sides. sides requires 12 distinct identities and at most four overseas players. It copies cards, applies chemistry and batting-position shifts, then derives elevens using the existing Impact rule: weakest batter excluded from batting and a different weakest bowler excluded from bowling.

The seed determines toss and the manager's call/ground tendency. Pitch quality uses a lognormal factor from seeded Box-Muller normal draws; pitch lean changes spin/pace help. These existing factors remain.

bowlingPlan builds legal 20 overs with four-over quotas and no consecutive overs per bowler. It uses phase effectiveness, named phase/off preferences and seeded mood. Bounded backtracking tries pools of five to seven bowlers, with a 20,000-step budget for a candidate pool. Impossible attacks throw rather than making illegal allocations.

<a id="source-docs-powerplay_engineering_guide-each-balls-context"></a>
### Each ball's context

Phases are overs 1..6, 7..15 and 16..20. A bounded wide branch adds an extra without consuming a legal delivery; a chase can finish on a wide. Otherwise the engine combines batter/bowler phase strength, bowling-type/head-to-head matchup, venue history, handedness, innings tendency and match situation.

The situation model compares wickets remaining to an expected curve. More wickets allow aggression; collapse encourages rebuilding. Required rate changes scoring/risk during a chase within bounded extremes. Elite class cushions hostile conditions. Existing skill still matters even with wider form.

<a id="source-docs-powerplay_engineering_guide-dismissal-probability"></a>
### Dismissal probability

Abbreviating other venue/situation/matchup terms as G:

```text
batterRisk = phaseBaseOut * batter.om * batter.po[phase] * G / battingForm
bowlerStrength = bowler.wm * bowlingForm * bowler.pw[phase]
weight = runOutShare + (1-runOutShare) * bowlerStrength
P(dismissal) = clamp(batterRisk*weight, 0.004, 0.3)
P(runOut | dismissal) = runOutShare/weight
```

Dividing by battingForm is version-2-only. Bowler wicket credit remains separate from run-outs. The innings ends at wicket/over limits or the target; score, balls and figures update from the same event.

<a id="source-docs-powerplay_engineering_guide-scoring-distribution"></a>
### Scoring distribution

The combined mean multiplier includes batter rm/form/pr, bowler em divided by form, bowling pe, venue/innings factors, type/pair matchups, personal ground history, handedness, pitch/situation and version normalization. Boundary tendencies reshape baseline weights first.

runWeights uses exponential tilting rather than an approximate linear multiplier:

```text
weight(r) = baselineWeight(r) * exp(lambda*r), r in [0,1,2,3,4,5,6]
choose lambda so sum(r*weight(r))/sum(weight(r)) approaches targetMean
```

It performs 14 bisection steps over -8..8 and bounds targetMean to 0.05..5.8. Seeded weighted sampling selects runs. A zero can become a bye/leg-bye through the existing extras branch. Strike changes according to runs/extras and the over boundary.

<a id="source-docs-powerplay_engineering_guide-full-result"></a>
### Full result

First innings sets target=score+1. Ties use existing Super Overs; abandonment/DLS/no-result simulation was not added. Results include both scorecards, falls, over totals, compact logs, winner/result, toss/pitch and player of the match. Playback and tables consume that result, not independent winner calculations.



<a id="source-docs-powerplay_engineering_guide-14-version-2-mathematics-and-calibration"></a>
## Version 2 mathematics and calibration

<a id="source-docs-powerplay_engineering_guide-why-change-form"></a>
### Why change form

The old form was uniform 0.97..1.03, directly affecting batter scoring but not their survival. Such narrow day-to-day variation limited departures from underlying skill. We wanted credible good/bad days for every card, not a hidden low-rating bonus.

For independent seeded uniform U,V:

```text
F = 1 + 0.30 * (U + V - 1)
```

F is triangular, effectively 0.70..1.30, centered at 1. Expected value is exactly 1 because E[U+V-1]=0. Standard deviation=0.30/sqrt(6), about 0.1225; the old uniform standard deviation was 0.06/sqrt(12), about 0.0173. Ordinary days are more common than extremes.

Every rating uses the same distribution. A weaker batter on good form can beat a stronger one on poor form in a match. Underlying rm/om/phase strength remains, so repeated matches favor skill. Better players can also have exceptional days. There is no scripted comeback or forced underdog win.

Batting form multiplies scoring and divides dismissal risk. At F=1.20, pre-clamp scoring strength multiplies by 1.20 and the relevant dismissal component by about 0.833. At F=0.80, scoring drops while that component rises to 1.25. Bowling form multiplies wicket strength and divides the scoring/economy factor against it. These are probability inputs, not promises of exactly 20% more match runs/wickets.

A match-scoped Map holds bat:cardKey and bowl:cardKey. Batting/bowling form are separate disciplines, each constant through that match and Super Overs. Each new match starts a new map. Catalog cards and long-term progression do not mutate.

<a id="source-docs-powerplay_engineering_guide-failed-candidate-and-normalization"></a>
### Failed candidate and normalization

Centered form does not guarantee centered aggregate cricket output: division by random factors and nonlinear survival/distribution rules change expectation. The first unnormalized candidate produced mean 200.67 and p90=255, failing existing gates. We kept the gates unchanged.

Version-2-only scoring normalization 0.98 restored mean runs near the prior engine while preserving wider form. Version 1 keeps factor 1 and old draws/formulas. This is empirical calibration for the supplied fixtures, not a universal cricket law or proof of out-of-sample accuracy.

<a id="source-docs-powerplay_engineering_guide-controlled-skill-experiment"></a>
### Controlled skill experiment

[tests/simulation-variety.mjs](../tests/simulation-variety.mjs) builds matched synthetic roles from a real fixture, removes unrelated matchup advantages and supplies distinct skill profiles. It runs 1,000 team matches per engine and 2,000 trials per compared batting/bowling profile. These are controlled benchmarks, not named-team predictions.

| Metric | Engine 1 | Engine 2 |
| --- | ---: | ---: |
| Weaker team wins / 1,000 | 39 (3.9%) | 88 (8.8%) |
| Lower-rated opener average | 26.0635 | 26.4675 |
| Higher-rated opener average | 36.6150 | 37.2280 |
| Lower-rated opener fifty rate | 15.85% | 16.35% |
| Lower-rated bowler three-wicket rate | 4.70% | 5.45% |
| Higher-rated bowler three-wicket rate | 8.25% | 9.05% |

Tests assert increased upset frequency, stronger team still favored, long-run skill ordering and credible low-skill milestones. Small individual milestone differences are not claimed as statistically established improvements. The deliberately large team skill gap still strongly favors the better team.

100,000 form draws had mean 1.000066, min 0.700947, max 1.298460. A separate 300-match invariant benchmark favored the stronger side 277 times versus 286 previously. These benchmarks differ; do not merge their percentages.



<a id="source-docs-powerplay_engineering_guide-16-seasons-statistics-and-results"></a>
## Seasons, statistics and results

The existing season builder accepts 2..10 distinct teams and uses seeded shuffled circle scheduling with home/away fixtures. Two sides play best-of-five, ending at three wins. Larger leagues retain the existing schedule, with 10-team seasons capped at 14 games per side.

Small leagues go directly to a top-two final; six or more use Qualifier 1, Eliminator, Qualifier 2, Final. League standings freeze at playoffs. Wins give two points. Net run rate tracks runs/balls for/against, charging an all-out side its full innings allocation. Cap tallies retain player/team identity, rates and evidence completeness.

Restore state stores table rows, batting/bowling maps, drawn-seed count, played count, playoffs, champion and completion. Restore reconstructs scheduling and advances seeded match draws to the saved count. Multiplayer separately keeps committed scorecards/logs; the restore summary is not falsely treated as a complete delivery archive.



<a id="source-docs-powerplay_engineering_guide-6-http-realtime-and-trust-boundaries"></a>
## HTTP, realtime and trust boundaries

server.py owns the external boundary. POST bodies must be JSON objects of 1..2,000,000 bytes. Validation failures retain useful short messages; storage failures return temporary-storage errors; unexpected failures return safe generic messages plus references.

| Route family | Purpose |
| --- | --- |
| GET /health, /api/health | Health/storage summary |
| GET /api/config | Browser configuration |
| POST /api/session, /api/profile | Session/profile operations |
| POST /api/rooms, /api/rooms/mine, /api/rooms/from-auction | Create/list/bridge rooms |
| POST /api/rooms/{code}/join, /act, /matches | Join, mutate, authorized personal match history |
| GET /api/rooms/{code}/events | Personalized SSE snapshots |
| POST /api/auction/create, /join, /act | Auction creation, membership and mutations |
| GET /api/auction/room, /poll, /history | Auction snapshot, long poll and history |
| POST /api/admin | Local-only validated settings |

Use the handler for exact fields/response variants. Online uses Server-Sent Events (SSE), a one-way server stream; mutations still use POST. Auction uses versioned long polling and existing cross-tab broadcast. Receiving realtime state never authorizes a mutation.

Static delivery resolves approved app/sim/public paths inside the repository, rejects private dot paths/directory listing, and supports gzip/ETags. It does not expose .data or Git. Local admin checks loopback client, localhost Host, same-origin requests and ADMIN_KEY when configured. Blank passcode is existing local-development behavior.

Identity, permission, turn, phase, lot and purse are server trust boundaries. Names/chat are escaped. Body sizes and saved references are validated. Browser button disabling cannot replace those checks.

An existing limitation remains: native EventSource cannot set Authorization headers, so online SSE uses a token in its URL. Query redaction reduces log exposure but is not a cookie/session redesign. Current room locks coordinate threads in one Python process; multiple independent replicas require separate distributed coordination.



<a id="source-docs-powerplay_engineering_guide-7-duplicate-action-protocol-and-transactions"></a>
## Duplicate-action protocol and transactions

A successful mutation can lose its response. Blind retry can spend twice. Disabled buttons alone cannot protect other tabs, delayed packets or restarts. The browser therefore sends a unique requestId and observed expectedVersion, using crypto.randomUUID or cryptographic bytes. Transport retries reuse the exact reference/body.

Conceptual online request, private token/code omitted:

```json
{"requestId":"one-reference-for-this-action","expectedVersion":42,"action":{"type":"ready"}}
```

Auction action is a string with top-level fields, not the nested online object. Under a room's reentrant condition lock:

1. Authenticate and validate the reference string (1..100 characters).
2. Canonicalize action with sorted JSON and reject invalid/non-finite values.
3. Look up manager/reference in persisted _actions.
4. Same reference/payload returns replay success without executing again.
5. Same reference/changed payload returns conflict.
6. An unseen action must satisfy manager._actionVersion <= expectedVersion <= room.version.
7. Add receipt, raise manager floor, apply normal action rules/mutation and persist.
8. On failure, restore last committed state and do not retain a failed receipt.

The freshness inequality is not exact equality to room.version. Other managers' changes need not invalidate every action; the manager's own floor makes their earlier packets stale. Normal turn/lot/resource checks still apply.

The journal retains the latest 128 receipts per room. Eviction does not permit an old packet to execute because its original expectedVersion is below its manager's floor. Retained duplicate gets friendly replay; evicted duplicate gets stale rejection. This bounds memory without repeating effects.

Online Leave has a minimal replay response after membership ends, without disclosing the room. Rematches reset copied action floors. Public HTTP requires receipt metadata, with existing expectedStep match advancement and harmless auction tick/presence exceptions. Trusted internal service calls retain compatibility.

Receipts and room mutations persist together. SQLite transactions and online save_batch keep room/session writes atomic; PostgreSQL uses connection transactions. _saved/_saved_rooms restore memory after errors so the live process agrees with committed storage. Tests inject write failures rather than assuming rollback works.



<a id="source-docs-powerplay_engineering_guide-8-reconnect-and-independent-progress"></a>
## Reconnect and independent progress

Auction bidPending and online pending sets disable gameplay immediately. Online uses a disabled fieldset, aria-busy and one status message. Cached state can stay visible but remains disabled until authoritative sync.

Auction sends have 20-second AbortController deadlines; online sends use 70 seconds for simulation. Timeout handles clear in finally. Abort/transport failures retry once with the same reference. Validation rejection is not blindly retried. Unresolved actions enter reconnect/sync before another action is allowed.

Room identity/version guards reject old snapshots and callbacks after navigation. Auction same-version resync is explicit; older versions are ignored. Streams close before replacement; obsolete requests abort; callbacks verify current session. Auto-bid rechecks latest state after pending completion.

Each multiplayer matchday generates once into cached matches and seasonSteps. Every manager has a personal seasonStep. A fast manager can generate ahead; slower managers receive identical cached scores when they catch up. next includes expectedStep, preventing duplicate advancement. Personal progress never pushes someone past their own playback.

```mermaid
sequenceDiagram
  participant A as Manager A
  participant S as OnlineService
  participant D as Store
  participant B as Manager B
  A->>S: next expectedStep=0
  S->>S: Generate once
  S->>D: Save scores and A step 1
  S-->>A: Cached result
  B->>S: next expectedStep=0
  S->>D: Save B step 1
  S-->>B: Identical scores
  A->>S: Retry expectedStep=0
  S-->>A: Existing progress; no second generation
```

Profile completion is protected against repeated counting. The ten-manager test loses/delays a response and checks final scores, standings and champion converge.



<a id="source-docs-powerplay_engineering_guide-9-saved-data-and-recovery"></a>
## Saved data and recovery

SQLite stores JSON snapshots in rooms/sessions tables with WAL and connection locks. WAL improves reader/writer behavior, not unlimited concurrent writers. Nonempty DATABASE_URL selects PostgreSQL pools (min 1/max 5, connect timeout 10 seconds). Local admin settings keep their separate SQLite store.

New saved_records decodes rows separately, rejects non-finite JSON and validates session/auction/online/settings shapes. One damaged room cannot prevent healthy rooms loading. Bad codes enter recovery_rooms and cannot be reused. Original rows remain untouched. Catalog compatibility checks saved keys, including bridged auction cards. Missing references require a matching catalog/backup, not guessed repair.

Admin settings have a distinct settings shape. Intermediate regression checks caught that they cannot use auction-room validation; the typed store preserves settings restart behavior.

Browser validSavedGame checks supported versions, screens, player/pack references, lineup length/uniqueness, rerolls and season fields. validAuctionSave checks its different shape. Compatible untagged older saves remain readable.

Malformed/unknown-key saves retain raw text and attempt a recovery copy. Failed backup sets savePreserved=false, blocking ordinary autosave from replacing the original. Download prioritizes the current damaged raw text over older recovery entries. A quota failure must not erase progress or download the wrong save. This preserves data; it does not automatically repair it.



<a id="source-docs-powerplay_engineering_guide-10-playback-and-completion"></a>
## Playback and completion

A match is simulated before viewing. Playback reads an immutable delivery log instead of rerolling outcomes with speed changes. Compact events reference batter/bowler indexes; codes include 0..6 runs, w wide, b bye/leg-bye, W bowler wicket and R run-out.

Pause stops progression, navigation cancels obsolete callbacks, and completion clears timers. Hidden tabs save/suspend viewing without extending authoritative draft deadlines.

Checkpoint identity combines room/season seed, stage, sides and innings totals. powerplay-playback-v2 retains 32 entries; v1 remains readable. Index must be an integer within the event count. Writes happen every six deliveries and on pause/redraw/exit/visibility changes.

A checkpoint includes index, paused, completed and seen. seen is a completion receipt: rewatching may reset current completed state but must not erase the previous celebration. Resume re-applies preceding events deterministically. Completed refreshes do not repeatedly animate results.

Committed season progress differs from visual position. Losing a recent checkpoint cannot erase a committed result. Old viewing positions can intentionally expire from bounded storage.



<a id="source-docs-powerplay_engineering_guide-11-unfinished-edits-and-simple-ui"></a>
## Unfinished edits and simple UI

app/edit-drafts.mjs uses powerplay-edits-v1. Rows contain a context key/object value. Malformed reads return null; writes replace the context and keep 16 newest contexts. Exceptions cannot crash gameplay.

Auction context includes game editId/room, franchise and career year. Online includes room/manager. Solo editId is created lazily and persisted, so refresh returns to the same context. Drafts cannot bleed into another team/season.

Planner recovery deduplicates selected keys and removes players no longer owned. It restores order without saving the lineup. Existing validation explains invalid selections. Explicit Save XII commits and clears that draft. Solo career trades restore selection/cash; online restores trade choices, scout and home/away tab. Recovery never spends purse, proposes/accepts a trade or changes ownership. Existing immediately committed lineup changes keep their original persistence.

No navigation-blocking popup was added. Recovery is local: clearing browser storage or moving devices does not transfer edits.

Disabled controls use nearby concise reasons. Bid hints share one helper; pending actions use one status; Save XII links to existing validation with aria-describedby. Larger overlapping warnings were avoided.

Visual polish keeps auction entry dominant and Play with Friends secondary. Mobile main entry occupies a full content row with minimum 44px target. Native details/summary hides optional player-pool technical text until requested. Existing palettes, tools and typography remain. No new settings, dashboards or decorative effects were introduced.

Dialogs contain Tab focus and restore the actual opener. WebKit did not reliably focus clicked buttons first, so dispatch explicitly captures the action opener instead of relying only on document.activeElement. Removed openers are not focused. Existing labels, visible focus, reduced motion, scrollable sheets and keyboard-height layouts remain covered.



<a id="source-docs-powerplay_engineering_guide-12-diagnostics-and-privacy"></a>
## Diagnostics and privacy

record_failure creates a reference with secrets.token_hex(5): ten hexadecimal characters. It records time, reference, allowlisted method, normalized route, status/category. Unexpected errors add exception class and at most four basename/line/function frames.

Dynamic online room codes become :room; unknown routes become /other; query strings disappear. New diagnostic entries exclude bodies, headers, tokens, names, player/room identifiers, exception messages and local variables. HTTP access logs also strip entire query strings.

Fictional example:

```json
{"time":1796774400,"reference":"0a1b2c3d4e","method":"POST","route":"/api/rooms/:room/act","status":500,"category":"internal","exception":"RuntimeError","frames":[{"file":"online_service.py","line":123,"function":"example"}]}
```

HTTP replies return that reference. Clients append it to unexpected errors in the existing message surface; ordinary validation remains concise. Operators correlate it with .data/diagnostics.log or stderr without requesting session credentials.

Files rotate at 262,144 bytes (256 KiB), with two backups. Approximate file budget is three files; host stderr retention is external. POWERPLAY_DIAGNOSTICS_PATH changes the path. If file setup fails, stderr remains; diagnostic failure must not break gameplay.

This records HTTP failures, not offline browser errors that never reach the server. No external analytics collector was added. These privacy guarantees apply to new diagnostic records/access-query redaction, not every possible existing platform log.



<a id="source-docs-powerplay_engineering_guide-15-compatibility-and-deterministic-replay"></a>
## Compatibility and deterministic replay

Changing a default engine without versioning would regenerate old solo matches differently after refresh. Seed alone is insufficient: replay depends on engine logic, input cards, lineups, plans and settings.

| Caller | Migration behavior |
| --- | --- |
| sim/engine.mjs | Default 2, accepts 1/2, rejects unsupported versions |
| sim/league.mjs | New season 2; untagged restore 1; explicit mismatch rejected |
| app/app.js | New solo season writes 2; saved untagged season rebuilds with 1 |
| app/auction.js | New auction tournament writes 2 |
| tools/online_sim.mjs | Carries explicit/current/legacy version into JS season |
| online_service.py | Persists selected engine; existing untagged season selects 1 |
| app/saved-game.mjs | Rejects unsupported/non-numeric engine tags |
| app/why.mjs | Explanations/reviews use original match version, or legacy 1 |

Version 1 preserves original formulas, form draws, random draw order and match output shape. Old results intentionally omit the new engineVersion match property for exact output compatibility. New results include it.

Before editing, six full seeded match JSON SHA-256 digests were captured: three archived fixtures and two seeds. [Legacy replay fixtures](../tests/fixtures/simulation-legacy-replays.json) now assert exact complete outputs, not merely winners. They are catalog-specific regression fixtures, not a proof for every possible match.

Tests compare resumed/uninterrupted seasons for both versions; create legacy/current multiplayer rooms, restart from database, preserve cached cards and continue on the same engine; verify browser/server parity; reject unknown tags; assert catalog immutability.

Engine tagging does not freeze every future data/admin override. Appropriate inputs must remain available. Keep version 1 while compatible existing seasons need it; do not remove it merely because 2 is default.



<a id="source-docs-powerplay_engineering_guide-17-startup-performance-and-cleanup"></a>
## Startup, performance and cleanup

Existing runtime compression hoists common metadata, includes modern auction cards and defers mode-specific auction code. It avoids repeated large catalog fetching/parsing and unchanged match-panel rebuilds. Gzip sidecars/ETags keep delivery light without a framework.

Startup/config/session/poll waits are bounded. Failure offers a working Retry, not endless loading/technical stack traces. Actual storage failure gives a short warning while in-memory play can continue.

Navigation closes/replaces obsolete streams, aborts requests, clears timers, cleans temporary listeners and checks current room/screen identities. Receipts, histories, edit contexts and checkpoints use bounded retention. Hidden decorative playback stops without altering authoritative server clocks.

Earlier 200-cycle soak measurements: DOM nodes stayed 6,580 and listeners 31; garbage-collected heap changed 13.20 to 13.46 MB; catalog/auction module each fetched once. A separate before/after desktop sample measured startup 0.346/0.347 seconds and retained heap about 13.11/13.14 MB. Twenty trade-form reopenings kept 37 listeners, nodes changed 8,087 to 8,080.

These are local samples, not proof of no leaks or low-end-phone speed. The latest small UI/engine pass did not repeat the prior 200-cycle soak; current browser journeys and ten-manager checks did run.



<a id="source-docs-powerplay_engineering_guide-18-verification-and-evidence"></a>
## Verification and evidence

<a id="source-docs-powerplay_engineering_guide-latest-local-matrix"></a>
### Latest local matrix

41/41 command groups passed: 17 Python suites with 159 unittest cases, 18 Node suites, two data audits, three browser groups and a separate ten-manager Chromium group. Node assertions/browser scenarios are additional to the Python case count. A command group is not a count of unique features.

Chromium ran the full journey. Firefox/WebKit ran affected solo, multiplayer, edit-recovery, control, accessibility and visual checks. Zero unexpected console/network errors were reported; deliberate failures and expected unauthorized responses were tracked separately. Ten managers converged on identical cached results, standings and champion with profile records counted once.

The first new visual assertion compared a content button to the viewport rather than its padded container. It failed; the assertion was corrected and all three browsers rerun. No product fix was needed for that test error. Previous attempt metadata remains in final results.

<a id="source-docs-powerplay_engineering_guide-archive-calibration"></a>
### Archive calibration

164 archived fixtures, five seeds each: 820 simulated matches. Existing gates require mean runs within 7, wickets within 0.6, chase fraction within 0.08, p10/p90 within 20 runs, each phase mean runs within 9, and at least 100 real fixtures.

| Measure | Archive | Engine 1 | Engine 2 |
| --- | ---: | ---: | ---: |
| First innings mean | 193.46 | 196.84 | 196.81 |
| First innings wickets | 6.26 | 6.33 | 6.44 |
| Chase win percentage | 51.83% | 48.29% | 52.56% |
| p10 | 153 | 152 | 146 |
| Median | 196 | 195 | 195 |
| p90 | 235 | 245 | 252 |

The wider upper tail passes existing tolerance but remains a balance consideration. In-sample calibration is not out-of-sample predictive proof.

<a id="source-docs-powerplay_engineering_guide-what-was-checked"></a>
### What was checked

- Pure helpers: blocked reasons, malformed/quota-limited storage, context isolation/limits.
- Services: lost/duplicate/stale requests, concurrent actions, rollback, corrupt rows, restarts, eviction, permissions.
- Engine: accounting, deterministic replay, old/new restoration, skill ordering, milestones and calibration.
- Browsers: actual button flows, refresh, dialogs, failed requests, keyboard/mobile geometry and cleanup.
- Data: 166 packs and 3,859 cards checked against supplied roster/rating evidence.
- Rebuild: real pipeline twice in a disposable copy, no compounding floors.

Evidence:

- [Commands, exit codes, durations, log paths](local-verification/simulation-ui-results.json)
- [Browser rechecks](local-verification/simulation-ui-browser-rechecks.json)
- [Controlled variety results](local-verification/simulation-variety.json)
- [Before calibration](local-verification/simulation-variety-before.json) / [after](local-verification/simulation-variety-after.json)
- [Earlier reliability snapshot](#source-docs-gameplay_reliability_report): 42 groups/155 Python cases, including additional historical checks.
- [Earlier UX snapshot](#source-docs-simple_ux_failsafes): 40 groups/158 cases.
- [Latest simulation/UI report](#source-docs-simulation_variety_and_ui_report).

Historical case counts overlap; do not add them. The full tools/verify_local.py now has 43 groups, including the newer variety test, navigation soak and documentation-generator test. The latter was added after the 41-group gameplay run and has its own recorded check. Latest 41-group evidence skipped that already-run soak. Scratch orchestration ran independent groups with up to three workers; the committed full runner is the reproducible entry point. Isolated databases/servers prevented tests mutating production game data.



<a id="source-docs-powerplay_engineering_guide-19-setup-operation-and-deployment"></a>
## Setup, operation and deployment

From repository root, use Python 3.12+ and Node 22+. Production data is unnecessary.

```powershell
python --version
node --version
git --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install playwright
python -m playwright install chromium firefox webkit
python server.py
```

Open http://localhost:3000/app/. Production requirements are optional for SQLite-only runtime but required for PostgreSQL. On Linux, browser dependencies may need `python -m playwright install --with-deps chromium`. If activation is blocked, use the environment's Python directly rather than changing system policy. Review Git status before staging a local virtual environment.

| Environment variable | Meaning/default |
| --- | --- |
| PORT | HTTP port, default 3000 |
| DATABASE_URL | PostgreSQL DSN; empty selects SQLite |
| POWERPLAY_DB_PATH | Auction SQLite, default .data/auctions.sqlite3 |
| POWERPLAY_ONLINE_DB_PATH | Online SQLite, default .data/online.sqlite3 |
| POWERPLAY_ADMIN_DB_PATH | Local admin SQLite, default .data/admin.sqlite3 |
| POWERPLAY_DIAGNOSTICS_PATH | Diagnostics, default .data/diagnostics.log |
| ADMIN_KEY | Optional local admin passcode |
| SUPABASE_URL / SUPABASE_ANON_KEY | Existing optional sign-in configuration |
| EMAIL_SIGNIN | Existing flag; inspect current parsing before assigning string values |
| PLAYWRIGHT_BROWSERS_PATH | Optional test-browser installation directory |
| POWERPLAY_BROWSER | chromium, firefox or webkit in harnesses |
| POWERPLAY_SYNC_USERS | Synchronization harness manager count |

Never commit credentials, database URLs or session tokens. .data/ and scratch/ are ignored.

Full regression:

```powershell
python -B -X utf8 tools/verify_local.py
```

The runner creates temporary SQLite databases, clears external database/sign-in configuration for children, records outputs and tears down test servers. It does not deploy. Windows Firefox may require an ordinary process environment when an app sandbox blocks launching.

Focused examples:

```powershell
python -B -X utf8 tests/test_remaining_reliability.py
python -B -X utf8 tests/test_parallel_simulation.py
python -B -X utf8 tests/test_catalog_rebuild.py
python -B -X utf8 tests/test_diagnostics.py
node tests/saved-game.mjs
node tests/online-actions.mjs
node tests/ux-failsafes.mjs
node tests/positions.mjs
node tests/simulation.mjs
node tests/simulation-variety.mjs
node tests/simulation-calibration.mjs --check
python -B -X utf8 tests/browser_flows.py --visual-polish --simple-ux --controls --accessibility
python -B -X utf8 tests/browser_flows.py --perf
```

After intentional canonical data changes:

```powershell
python tools/build_runtime_assets.py
python tools/audit_team_seasons.py
python tools/audit_ratings.py
```

Full rating regeneration is `python tools/rate_cricsheet.py` with supplied aggregated evidence, or its explicit archive-path argument when rebuilding from an archive. It mutates canonical outputs and runs both audits before runtime output. Use a clean/recoverable checkout.

<a id="source-docs-powerplay_engineering_guide-hosting-and-operations"></a>
### Hosting and operations

render.yaml specifies pip install -r requirements.txt and python server.py. Node must also exist for complete multiplayer simulation; Python availability alone is insufficient. Existing Dockerfile starts Python but does not install Node or production requirements, so it is not evidence of a complete PostgreSQL/multiplayer image. Docker deployment was not changed or validated here.

Gameplay CI installs Python 3.12/Node 22, runs required Python/Node/audit commands and Playwright Chromium journeys. Documentation work also adds newer local-only regression commands to CI: saved-game, online-action, corrupt-record and actual rebuild checks.

A GitHub push updates source/triggers workflows; it is not proof production deployed. The checks workflow does not call a Render deploy hook. Inspect hosting configuration separately before saying the live app changed. No production outage/deployment validation was performed during local implementation verification.

Recovery procedure:

1. Correlate user-visible reference with sanitized diagnostics.
2. Preserve original database/save before repair.
3. Restore matching catalog or known backup for quarantined rooms, then restart/reload appropriately.
4. Restore database connectivity and resync unresolved actions instead of sending new references blindly.
5. Respect the current single-process room-ownership model.
6. Keep host backups and session credentials private.

The local tests do not certify the hosting provider's backup/retention setup.



<a id="source-docs-powerplay_engineering_guide-21-troubleshooting-learning-exercises-and-limits"></a>
## Troubleshooting, learning exercises and limits

| Symptom | Inspect first | Explanation |
| --- | --- | --- |
| Bid disabled | action-feedback.mjs and authoritative room | Purse/reserve/phase restrictions may be correct |
| Reload/sync conflict | expectedVersion and manager action floor | Old tab/client may already have mutated |
| Response disappeared | Original requestId and authoritative sync | Server may have committed |
| One room missing | recovery_rooms/catalog_compatible | Damaged rows are preserved, excluded from loading |
| Save replacement blocked | savePreserved and backup error | Prevents overwrite after quota failure |
| Wrong recovered player | Context key and current ownership filtering | A draft is valid only for its current roster |
| Refresh changes score | Engine, seed, data, settings and teams | Seed is not the entire deterministic input |
| Others advance your match | seasonSteps/expectedStep | Personal navigation must stay separate |
| Celebration repeats | seen/completed receipt | Rewatching must retain completion history |
| League fails without Node | tools/online_sim.mjs subprocess | Shared JS engine is required |
| New form inflates scores | Nonlinear mean effects and calibration | Centered inputs alone do not preserve output mean |
| Version guide stale | Actions permissions, history and push | Automation can fail and must be checked |

Learning experiments using disposable local state:

- Deep-compare repeated seeded results, then change only engineVersion.
- Histogram form draws to see triangular center/tails.
- Compare skill over ten matches versus 1,000; distinguish one result from a distribution.
- Abort a committed response and confirm same-reference replay does not spend twice.
- Load malformed save JSON with quota failures and confirm original download remains.
- Restore trade fields and confirm no proposal before explicit submission.
- Restart after a matchday and compare entire cached scorecards, not just winner.
- Change a test-only calibration parameter and observe the unchanged gate fail.

<a id="source-docs-powerplay_engineering_guide-limits"></a>
### Limits

Real PostgreSQL outage and physical Android/iPhone checks were explicitly skipped at the user's request. Docker startup failed and was stopped. Mocked adapters are not a live outage; browser resizing is not handset certification. No production deployment, human screen-reader certification, distributed-server validation or zero-bug guarantee is claimed.

Storage/history is bounded and can expire. Browser storage can be cleared/unavailable. Engine compatibility still depends on appropriate input catalog/settings. Audits establish consistency with supplied evidence, not independent verification of every disputed identity. Fixed seeds/scenarios cannot cover every future timing pattern or data change.

<a id="source-docs-powerplay_engineering_guide-glossary"></a>
### Glossary

| Term | Meaning here |
| --- | --- |
| Authoritative | Allowed to decide real multiplayer state: server |
| Idempotency | Same operation repeated without repeated side effects |
| Receipt | Persisted manager/reference commit evidence |
| Stale | Older than currently accepted state/version |
| Transaction | Writes commit together or roll back |
| WAL | SQLite write-ahead logging |
| SSE | One-way server-to-browser event stream |
| Seed | Initial deterministic pseudo-random state |
| Calibration | Compare simulated aggregate behavior with reference data |
| Tail | Less common high/low outcomes |
| Shrinkage | Low-evidence estimates pulled toward prior baseline |
| Alias | Compatible alternate card key |
| Quarantine | Preserve damaged data outside normal loading |
| Checkpoint | Viewing position separate from committed result |
| CI | Automated repository checks |
| Bookkeeping commit | Generated version-guide refresh excluded from its own inventory |



<a id="source-docs-engineering_reference"></a>
## Engineering reference

Original source: `docs/ENGINEERING_REFERENCE.md`. Current implementation guidance.

<a id="source-docs-engineering_reference-engineering-reference"></a>
### Engineering reference

Current source ownership and regression commands for the reliability, UX, simulation and documentation work. Read the [learning guide](#source-docs-powerplay_engineering_guide) for reasoning and the [version guide](#version-history) for commit history. This inventory identifies symbols; it is not a claim that every function was newly implemented.

<a id="source-docs-engineering_reference-changed-python-modules-and-definitions"></a>
#### Changed Python modules and definitions

<a id="source-docs-engineering_reference-auction_servicepy"></a>
##### [auction_service.py](../auction_service.py)

Top-level: `AuctionError`, `AuctionService`.

Methods: `AuctionError.__init__`, `AuctionService.__init__`, `AuctionService.start`, `AuctionService.close`, `AuctionService.hash_token`, `AuctionService._commit`, `AuctionService._event`, `AuctionService._chat`, `AuctionService._room`, `AuctionService._member`, `AuctionService.view`, `AuctionService._identity`, `AuctionService.create`, `AuctionService.join`, `AuctionService.get`, `AuctionService.next_bid`, `AuctionService.lot`, `AuctionService.can_buy`, `AuctionService.valid_jump`, `AuctionService._bid`, `AuctionService._complete_sale`, `AuctionService._finish`, `AuctionService._next`, `AuctionService._request_control`, `AuctionService._apply_control`, `AuctionService._complete_squads`, `AuctionService._ai_can_complete`, `AuctionService._ai`, `AuctionService._start_auction`, `AuctionService.tick`, `AuctionService.act`, `AuctionService._act`.

<a id="source-docs-engineering_reference-db_storepy"></a>
##### [db_store.py](../db_store.py)

Top-level: `saved_records`, `catalog_compatible`, `SqliteRoomStore`, `PostgresRoomStore`, `SqliteOnlineStore`, `PostgresOnlineStore`, `open_auction_store`, `open_online_store`.

Methods: `SqliteRoomStore.__init__`, `SqliteRoomStore.save`, `SqliteRoomStore.load`, `SqliteRoomStore.close`, `PostgresRoomStore.__init__`, `PostgresRoomStore.save`, `PostgresRoomStore.load`, `PostgresRoomStore.close`, `SqliteOnlineStore.__init__`, `SqliteOnlineStore.load_all`, `SqliteOnlineStore.save_session`, `SqliteOnlineStore.save_room`, `SqliteOnlineStore.save_batch`, `SqliteOnlineStore.close`, `PostgresOnlineStore.__init__`, `PostgresOnlineStore.load_all`, `PostgresOnlineStore.save_session`, `PostgresOnlineStore.save_room`, `PostgresOnlineStore.save_batch`, `PostgresOnlineStore.close`.

<a id="source-docs-engineering_reference-diagnosticspy"></a>
##### [diagnostics.py](../diagnostics.py)

Top-level: `safe_route`, `record_failure`.

Methods: None.

<a id="source-docs-engineering_reference-online_servicepy"></a>
##### [online_service.py](../online_service.py)

Top-level: `OnlineError`, `OnlineService`.

Methods: `OnlineError.__init__`, `OnlineService.__init__`, `OnlineService.start`, `OnlineService.close`, `OnlineService.tick`, `OnlineService.db`, `OnlineService._build_packs`, `OnlineService._save_session`, `OnlineService._restore_room`, `OnlineService._save_room`, `OnlineService._session`, `OnlineService._room`, `OnlineService._player`, `OnlineService.recover_host`, `OnlineService.create_session`, `OnlineService.profile`, `OnlineService.my_rooms`, `OnlineService._new_player`, `OnlineService.create_room`, `OnlineService.create_room_from_auction`, `OnlineService._new_room`, `OnlineService.join_room`, `OnlineService._deal_pack`, `OnlineService.refresh_draft_offer`, `OnlineService._start_draft`, `OnlineService._advance_draft`, `OnlineService._ai_draft_pick`, `OnlineService._sim_season`, `OnlineService._remember_season_step`, `OnlineService._player_season`, `OnlineService._next_season`, `OnlineService._record_results`, `OnlineService._sim_season_py`, `OnlineService.act`, `OnlineService._act`, `OnlineService.matches`, `OnlineService.view`.

<a id="source-docs-engineering_reference-serverpy"></a>
##### [server.py](../server.py)

Top-level: `get_next_bid`, `calculate_ai_valuation`, `Handler`, `ThreadedTCPServer`.

Methods: `Handler.__init__`, `Handler.log_message`, `Handler.end_headers`, `Handler.reply`, `Handler.token`, `Handler._sse_room`, `Handler.do_GET`, `Handler.do_HEAD`, `Handler.list_directory`, `Handler.do_POST`.

<a id="source-docs-engineering_reference-toolsbuild_version_guidepy"></a>
##### [tools/build_version_guide.py](../tools/build_version_guide.py)

Top-level: `git`, `render`, `main`.

Methods: None.

<a id="source-docs-engineering_reference-toolsrate_cricsheetpy"></a>
##### [tools/rate_cricsheet.py](../tools/rate_cricsheet.py)

Top-level: `sync_copies`.

Methods: None.

<a id="source-docs-engineering_reference-toolsverify_localpy"></a>
##### [tools/verify_local.py](../tools/verify_local.py)

Top-level: .

Methods: None.

<a id="source-docs-engineering_reference-changed-javascript-modules-and-named-functions"></a>
#### Changed JavaScript modules and named functions

Nested functions are included where named; action-map entries and anonymous callbacks remain in linked source.

<a id="source-docs-engineering_reference-appaction-feedbackmjs"></a>
##### [app/action-feedback.mjs](../app/action-feedback.mjs)

Exports: `bidBlockReason`.

Named functions: `bidBlockReason`.

<a id="source-docs-engineering_reference-appappjs"></a>
##### [app/app.js](../app/app.js)

Exports: No named exports.

Named functions: `setNeutral`, `side`, `chemLine`, `balanceReport`, `styleNudge`, `nameParts`, `homeSpot`, `playerCard`, `playerGrid`, `resultRow`, `post`, `badge`, `saveClub`, `clubSheet`, `readClub`, `referenceRoster`, `roster`, `whySheet`, `summary`, `reviewSheet`, `scorecard`, `inspect`, `openSheet`, `playback`, `apply`, `prob`, `paint`, `finish`, `ensureAuction`, `buildSeason`, `playOne`, `rollPack`, `render`, `draftTick`.

<a id="source-docs-engineering_reference-appauction-featuresmjs"></a>
##### [app/auction-features.mjs](../app/auction-features.mjs)

Exports: `createAuctionFeatures`.

Named functions: `createAuctionFeatures`, `targets`, `editKey`, `keepEdits`, `planner`, `shortlist`, `comparison`, `report`, `history`, `completedSeason`, `career`, `toolbar`.

<a id="source-docs-engineering_reference-appauctionjs"></a>
##### [app/auction.js](../app/auction.js)

Exports: `createAuction`.

Named functions: `createAuction`, `playSound`, `showToast`, `launchConfetti`, `draw`, `buildModeSetup`, `initSession`, `refreshRatings`, `normalizePool`, `savedDisplayName`, `saveDisplayName`, `roomSessions`, `rememberRoom`, `save`, `currentLot`, `userFranchise`, `stopTimer`, `updateBidTimerDOM`, `resetBidTimer`, `scheduleAiCounterBid`, `scheduleAutoAdvance`, `advanceGavelOnTimeout`, `updateChatDOM`, `updateAuctionRoomDOM`, `renderSetProgress`, `renderAuctionFeed`, `updatePoolDOM`, `renderRatingBadge`, `calculateValuation`, `scheduleNextTick`, `auctionTick`, `placeBid`, `completeSale`, `resumeSoloClock`, `skipSoloSet`, `finishSoloAuction`, `afterCurrentLot`, `finalizeSale`, `randomizeNextLot`, `randomizeFirstLot`, `nextLot`, `buildPlayingXI`, `mpAct`, `onRoomUpdated`, `startMpLongPoll`, `checkUrlInvite`.

<a id="source-docs-engineering_reference-appedit-draftsmjs"></a>
##### [app/edit-drafts.mjs](../app/edit-drafts.mjs)

Exports: `readEdits`, `writeEdits`.

Named functions: `readEdits`, `writeEdits`.

<a id="source-docs-engineering_reference-apponlinejs"></a>
##### [app/online.js](../app/online.js)

Exports: `createOnline`.

Named functions: `createOnline`, `post`, `session`, `clubChanged`, `loadProfile`, `records`, `saveFormEdits`, `connect`, `leave`, `update`, `playNext`, `chat`, `enter`, `accountSheet`, `carryOver`, `arrive`, `screen`, `filterHistory`.

<a id="source-docs-engineering_reference-appsaved-gamemjs"></a>
##### [app/saved-game.mjs](../app/saved-game.mjs)

Exports: `readPlayback`, `writePlayback`, `validSavedGame`, `validAuctionSave`.

Named functions: `readPlayback`, `writePlayback`, `validSavedGame`, `validAuctionSave`.

<a id="source-docs-engineering_reference-appwhymjs"></a>
##### [app/why.mjs](../app/why.mjs)

Exports: `explain`, `review`.

Named functions: `explain`, `review`.

<a id="source-docs-engineering_reference-simenginemjs"></a>
##### [sim/engine.mjs](../sim/engine.mjs)

Exports: `SIMULATION_VERSION`, `matchDayForm`, `TUNE`, `runWeights`, `dismissalChances`, `rng`, `createSim`.

Named functions: `matchDayForm`, `runWeights`, `dismissalChances`, `rng`, `createSim`, `sides`, `bowlingPlan`, `innings`, `match`.

<a id="source-docs-engineering_reference-simleaguemjs"></a>
##### [sim/league.mjs](../sim/league.mjs)

Exports: `versus`, `createSeason`, `season`.

Named functions: `createSeason`, `record`, `season`.

<a id="source-docs-engineering_reference-toolsonline_simmjs"></a>
##### [tools/online_sim.mjs](../tools/online_sim.mjs)

Exports: No named exports.

Named functions: See linked action/module definitions.

<a id="source-docs-engineering_reference-full-local-check-inventory"></a>
#### Full local check inventory

The runner uses disposable state. The latest 41-group gameplay evidence predates the extra documentation test and excludes the previously completed soak. The current full runner contains 43 groups.

| Group | Command | Extra environment |
| --- | --- | --- |
| test_team_balance.py | `python -B -X utf8 tests/test_team_balance.py` | None |
| test_static_assets.py | `python -B -X utf8 tests/test_static_assets.py` | None |
| test_draft_offers.py | `python -B -X utf8 tests/test_draft_offers.py` | None |
| test_draft_timeout.py | `python -B -X utf8 tests/test_draft_timeout.py` | None |
| test_admin_http.py | `python -B -X utf8 tests/test_admin_http.py` | None |
| test_positions.py | `python -B -X utf8 tests/test_positions.py` | None |
| auction_2026_server.py | `python -B -X utf8 tests/auction_2026_server.py` | None |
| test_auction_http.py | `python -B -X utf8 tests/test_auction_http.py` | None |
| test_online_http.py | `python -B -X utf8 tests/test_online_http.py` | None |
| test_online_service.py | `python -B -X utf8 tests/test_online_service.py` | None |
| test_parallel_simulation.py | `python -B -X utf8 tests/test_parallel_simulation.py` | None |
| test_ratings.py | `python -B -X utf8 tests/test_ratings.py` | None |
| test_card_stats.py | `python -B -X utf8 tests/test_card_stats.py` | None |
| test_stabilization.py | `python -B -X utf8 tests/test_stabilization.py` | None |
| test_remaining_reliability.py | `python -B -X utf8 tests/test_remaining_reliability.py` | None |
| test_catalog_rebuild.py | `python -B -X utf8 tests/test_catalog_rebuild.py` | None |
| test_diagnostics.py | `python -B -X utf8 tests/test_diagnostics.py` | None |
| test_version_guide.py | `python -B -X utf8 tests/test_version_guide.py` | None |
| team-season-audit | `python -B -X utf8 tools/audit_team_seasons.py` | None |
| rating-audit | `python -B -X utf8 tools/audit_ratings.py` | None |
| team-balance.mjs | `node tests/team-balance.mjs` | None |
| playback-render.mjs | `node tests/playback-render.mjs` | None |
| runtime-data.mjs | `node tests/runtime-data.mjs` | None |
| draft-timeout.mjs | `node tests/draft-timeout.mjs` | None |
| auction-2026.mjs | `node tests/auction-2026.mjs` | None |
| auction-sets.mjs | `node tests/auction-sets.mjs` | None |
| card-stats.mjs | `node tests/card-stats.mjs` | None |
| franchise-theme.mjs | `node tests/franchise-theme.mjs` | None |
| positions.mjs | `node tests/positions.mjs` | None |
| simulation.mjs | `node tests/simulation.mjs` | None |
| season-statistics.mjs | `node tests/season-statistics.mjs` | None |
| solo-save.mjs | `node tests/solo-save.mjs` | None |
| simulation-calibration.mjs | `node tests/simulation-calibration.mjs --check` | None |
| stabilization.mjs | `node tests/stabilization.mjs` | None |
| online-actions.mjs | `node tests/online-actions.mjs` | None |
| saved-game.mjs | `node tests/saved-game.mjs` | None |
| ux-failsafes.mjs | `node tests/ux-failsafes.mjs` | None |
| simulation-variety.mjs | `node tests/simulation-variety.mjs` | None |
| browser-chromium | `python -B -X utf8 tests/browser_flows.py` | POWERPLAY_BROWSER=chromium |
| browser-firefox | `python -B -X utf8 tests/browser_flows.py` | POWERPLAY_BROWSER=firefox |
| browser-webkit | `python -B -X utf8 tests/browser_flows.py` | POWERPLAY_BROWSER=webkit |
| browser-sync-chromium | `python -B -X utf8 tests/browser_sync.py` | POWERPLAY_BROWSER=chromium; POWERPLAY_SYNC_USERS=10 |
| browser-navigation-soak | `python -B -X utf8 tests/browser_flows.py --soak` | POWERPLAY_BROWSER=chromium |

<a id="source-docs-engineering_reference-important-numerical-bounds"></a>
#### Important numerical bounds

| Bound | Implementation purpose |
| --- | --- |
| 128 receipts per room | Persistent duplicate-action journal |
| 32 match checkpoints | Bounded viewing recovery |
| 16 edit contexts | Bounded unfinished forms |
| 120 seconds | Draft turn deadline |
| 20 seconds | Auction mutation send timeout |
| 70 seconds | Online mutation send timeout |
| 60 seconds | Node multiplayer simulation subprocess timeout |
| 256 KiB + two backups | Local diagnostics rotation |
| Four code frames | Unexpected diagnostic trace locations |
| 2,000,000 bytes | Maximum POST body |
| 1..100 characters | Action reference length |
| Versions 1 and 2 | Supported match engines |

<a id="source-docs-engineering_reference-evidence-and-maintenance"></a>
#### Evidence and maintenance

Gameplay evidence is under [local-verification](local-verification). Version-guide generation/tests and documentation validation have separate records in documentation-checks.json. This symbol inventory is a documentation snapshot, while the version-history section in this same report is regenerated after future commits. Update this reference when ownership or the verification matrix changes.


<a id="historical-material"></a>
## Part III — Development history and imported records

This part explains the work we carried out and preserves the earlier documents. It follows the product and implementation chapters so the reader understands Powerplay before reading the development record.

### Working history at a glance

| Stage | Work recorded | Where to read the details |
| --- | --- | --- |
| Original product and earlier iterations | Auctions, historical drafts, ratings, multiplayer, simulation and supporting features | Imported project reports and dated source notes below |
| Reliability improvements | Persistent receipts, recovery, draft safeguards, playback stability and verification | Development scope below and imported reliability report |
| Simple UX safeguards | Disabled-control explanations, unfinished edits and sanitized diagnostics | Imported UX report and current technical chapters |
| Simulation and visual polish | Wider match-day form, engine-version compatibility, calibration and clear main actions | Imported simulation/UI report and current engine chapters |
| Documentation maintenance | Detailed learning material, automatic commit records, consolidation and project-first ordering | Maintenance notes, provenance inventory and final commit-history section |

Older records can contain superseded versions, proposals or intermediate failures. They are retained as evidence, not current requirements or proof of production deployment. The current implementation and recorded test results take precedence when descriptions differ.

### Development scope and decisions


<a id="source-docs-powerplay_engineering_guide-1-requirements-and-decisions"></a>
## Requirements and decisions

The initial request was to inspect and strengthen existing safeguards, not create competing implementations. Later requests selected disabled-control explanations, lightweight failure references and unfinished lineup/trade-edit recovery. The latest request asked for restrained visual polish and lower-rated cards having credible good games while stronger players remain better on average.

The acceptance conditions were:

- Duplicate taps, retries and delayed packets cannot repeat committed mutations.
- Identity, authority, phase, turn, deadlines, squad and purse checks remain authoritative.
- Delayed responses cannot replace newer state or affect a different room.
- Refresh/restart preserves committed results and each manager's personal progress.
- Damaged saves remain recoverable rather than being silently deleted.
- Existing timers and legal automatic picks continue working.
- Recovered form values never silently submit a lineup or trade.
- Failure feedback remains concise and relevant.
- More match variation does not force underdog wins or erase skill differences.
- Old saved seasons keep their original simulation engine.
- Existing regression thresholds remain unchanged and pass.

We reused existing Python services, room stores, JS engine, browser handlers and CSS. No framework, monitoring vendor, product dependency, gameplay settings, new dashboard or weather simulation was added. Unknown player data is never repaired by guessing.



<a id="source-docs-powerplay_engineering_guide-20-versions-and-future-commits"></a>
## Versions and future commits

[the version-history section of this report](#version-history) is generated from full Git history by [tools/build_version_guide.py](../tools/build_version_guide.py). Each source commit records full hash, date, subject/body, parents, file statuses, added/deleted line totals, and exact GitHub commit/check links. The [engineering reference](#source-docs-engineering_reference) maps current implementation symbols and checks.

Commit bodies carry why/how/verification/compatibility. Historical title-only commits are marked as lacking extra rationale; the generator never invents test results. [.gitmessage](../.gitmessage) suggests a future commit structure. Optionally configure `git config commit.template .gitmessage`; agents/clients can write equivalent bodies directly.

The [version-guide workflow](../.github/workflows/version-guide.yml) runs on main pushes and manual dispatch, fetches complete history, validates generation, and commits only changed guide output. Generated bookkeeping commits are excluded from their own source-change inventory, avoiding recursive self-documentation. Complete raw history still exists on GitHub. A file cannot contain the final hash of the commit containing itself without changing that hash; a post-push guide update solves this self-reference problem.

The guide links CI checks, but a commit is not evidence that tests passed. Measured evidence is linked only where it exists. If repository policy blocks Actions writes, the workflow fails visibly; generate locally and commit through the normal process. No force push is used. Documentation updates do not automatically deploy the application.

For every future change:

1. Implement the smallest complete code/test change.
2. Update the learning guide if contracts/behavior change.
3. Write a descriptive title/body including checks and limits.
4. Run relevant checks and `python -B -X utf8 tests/test_version_guide.py`.
5. Commit/push normally; Actions refreshes the per-commit inventory.
6. Inspect checks and generated guide; resolve failures instead of claiming success in prose.



## Consolidation and Actions naming

The earlier separate documents accumulated through feature-specific work. Their content is now in this file; standalone copies were removed to avoid conflicting entry points. The history generator replaces only its marked section, preserving technical chapters and historical evidence.

Future Actions runs are named from the change description in the commit message or pull-request title. The documentation workflow is called Update complete report. Generated report commits also name the source change they document. Existing published commit messages/hashes and past Actions run names are not rewritten.

Historical titles with little explanation cannot be retroactively made accurate by inventing intent. Exact commits/diffs and authored notes are retained in the version history.


<a id="historical-reference-limits"></a>
### Historical reference limits

Some imported reports already linked files absent from the checked-out project. Those unavailable local links now lead here instead of leaving broken paths. Original details remain available in Git history; current source and measured evidence take precedence.



<a id="imported-document-inventory"></a>
## Imported document inventory

The table records each original document and its pre-consolidation SHA-256. The sections preserve its content with normalized heading levels and rebased links. The old version guide is replaced by the live generated history at the end.

| Original source | Consolidated section | Original SHA-256 |
| --- | --- | --- |
| DEPLOYMENT_GUIDE.md | [Open section](#source-deployment_guide) | `2584cbc2a493f963c7bc3a886ce7136d7d48b862c01f60b98186eb335e108e40` |
| FEATURE_HEALTH_REPORT.md | [Open section](#source-feature_health_report) | `3d79817f89a6feb627bfd475cc0b8721cb23579c173730f5cf92a7e651936471` |
| IMPROVEMENT_ROADMAP.md | [Open section](#source-improvement_roadmap) | `19e6883410373532b1ac5492d0fabd5e189c94b17d5c0113cbc2f91d4d67668e` |
| MULTIPLAYER_EXPERIENCE_REVIEW.md | [Open section](#source-multiplayer_experience_review) | `15ed83f16d5e6726f2c3a5b05b479dbd3178dd2a74ea9e4a420dae00387c15e5` |
| POWERPLAY_BUG_FIX_REPORT.md | [Open section](#source-powerplay_bug_fix_report) | `b3b123bf0a02bc048109ed27aff3c9b49e148fe4579bc3d0fb60320005a99bac` |
| POWERPLAY_COMPLETE_AUDIT.md | [Open section](#source-powerplay_complete_audit) | `938a3ffbd00a40e82d9bf220a1bad94b08a1cc210383fdbe170f60d118be939d` |
| POWERPLAY_E2E_TEST_REPORT.md | [Open section](#source-powerplay_e2e_test_report) | `33cb36e16d2ae5e09adb71e4de4cc62b9b849fa6c478a76e725261d136e44736` |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | [Open section](#source-powerplay_full_verification_report) | `d8fb390fa9b6cc0b2f226eafd484dfd1748b8645918758dfe5a0afb1af67963c` |
| POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md | [Open section](#source-powerplay_multiplayer_stability_report) | `bded6a2a4521bd8cff45a54b46e4bbcd9ebdf3f65cb47cf028145c86d9e794cc` |
| PROJECT_CONTEXT.md | [Open section](#source-project_context) | `0d14112e9cc6d7caead9229f0eb830fa19c765f6ee27309598cf263c068c0b5d` |
| QA_TEST_REPORT.md | [Open section](#source-qa_test_report) | `c2a15f258b4d41a95960c1622054ebf7ce4c031fdabf8dd29441c2027f9d62e4` |
| README.md | [Open section](#source-readme) | `976431feb0de0157f3aa8230b2d1a177b09596002a7b86e45d5708ffb1c19c86` |
| app/icons/teams/README.md | [Open section](#source-app-icons-teams-readme) | `a91905a3266487753d4a503ff3bdcb9211464bf84c0fc8956e73267b7d45e9dd` |
| docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md | [Open section](#source-docs-comprehensive_regression_test_report) | `e5a6098057694b1f0eb5fe7c8533401e94f6de7a1784202955537445e80ed29e` |
| docs/DRAFT_BALANCE_ANALYSIS.md | [Open section](#source-docs-draft_balance_analysis) | `c8822254ec4c6c205f0d2a9bf31a9daea2f12dd47635db9ac694f4955c3f8da6` |
| docs/ENGINEERING_REFERENCE.md | [Open section](#source-docs-engineering_reference) | `c2a37ef34d41b06db694327c1fb8edf5d5c13747f55479597135ccac4205988c` |
| docs/FLEXIBLE_POSITION_SYSTEM_REPORT.md | [Open section](#source-docs-flexible_position_system_report) | `f5ce2899d32d8ea7495762870dfbddc2642cf97e9ed68a57c967b77c7cfffe50` |
| docs/GAMEPLAY_RELIABILITY_REPORT.md | [Open section](#source-docs-gameplay_reliability_report) | `4c367764d87641884abbc47581116aae65638d675c9c5c778f8e4433ae4a9bf0` |
| docs/LIGHTWEIGHT_DRAFT_NOTES.md | [Open section](#source-docs-lightweight_draft_notes) | `1e8d40f80360fa86390005ab2caca76da1be71564cd937c2eaee62eeb7d15267` |
| docs/LOCAL_GAMEPLAY_RELEASE_NOTES.md | [Open section](#source-docs-local_gameplay_release_notes) | `3dae110600a73409ad8227af613c3cd5215d566f98710df087ca43a0def87bd9` |
| docs/MULTIPLAYER_EXPERIENCE_IMPROVEMENT_REPORT.md | [Open section](#source-docs-multiplayer_experience_improvement_report) | `d904ccae6e6f6304cb04042d8f7709722f1d5b5c4621a62132d71dcf01ae5e52` |
| docs/PLAYER_RATING_BALANCE_REPORT.md | [Open section](#source-docs-player_rating_balance_report) | `71eba863b1a815322890c168a84feb61d62e3140a1a3bd1480068ff92912c73e` |
| docs/POWERPLAY_ENGINEERING_GUIDE.md | [Open section](#source-docs-powerplay_engineering_guide) | `ceb1f6ee2951d18c56b9f50f47133831d37c403c6b2d788cffa85df0f73dcabb` |
| docs/SIMPLE_UX_FAILSAFES.md | [Open section](#source-docs-simple_ux_failsafes) | `9af4df584f3cbea0833ba054897f4587a0ab5b62cde887a609c2235aa9fbddaf` |
| docs/SIMULATION_VARIETY_AND_UI_REPORT.md | [Open section](#source-docs-simulation_variety_and_ui_report) | `f2fb03acfb302909e6afb1fc832177a891fe127b826353f97745b26123962e2a` |
| docs/TEAM_BALANCE_VERIFICATION.md | [Open section](#source-docs-team_balance_verification) | `c54ad2dec3a6055341c32f3581593f8d7ec5fb24c3920c34bce0a831c846b0a5` |
| docs/VERSION_GUIDE.md | [Open section](#version-history) | `cb4b3880bdb1607a645c955d1d01f57c36f065db2501751331d1e2e8fe4227a1` |
| docs/auction-features.md | [Open section](#source-docs-auction-features) | `eb9c31303d78a9ae7ea5b12ae6389552aaaca97ba9883bb39cbe61c6178852f2` |
| docs/local-verification/PARALLEL_SIMULATION_FIX.md | [Open section](#source-docs-local-verification-parallel_simulation_fix) | `3b63c557121620fd7d516a84eed4dcff44bf9b5d961c667ec7834d7d7d9f9f53` |
| docs/local-verification/RECHECK.md | [Open section](#source-docs-local-verification-recheck) | `3aac086976bbc0e4b83549d943047efcaa21a66d6772de5f962d92c76b69c278` |
| docs/multiplayer-investigation-2026-12-01.md | [Open section](#source-docs-multiplayer-investigation-2026-12-01) | `70cc1357dcc20afffdebcd9fc5caa9b679ebed2bc7900e9df8da3856d616bea1` |
| docs/project-work-report-2026-11-30.md | [Open section](#source-docs-project-work-report-2026-11-30) | `2d047efdb475dadec4f685479d3f5779b71ddd198a01786482845aa051d955d7` |
| docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md | [Open section](#source-docs-project_report-powerplay_complete_project_report) | `a51f69bf2cef581d9ba5293ead1c23e33a802d52d72500b6cbb83bceb66d433a` |
| docs/project_report/diagrams/multiplayer_bidding_sequence.mmd | [Open section](#source-docs-project_report-diagrams-multiplayer_bidding_sequence) | `6577aa3daf670ff14a11f6051c9e94cb3a04576c56a60413c72cbff810766c48` |
| docs/project_report/diagrams/rating_and_etl_pipeline.mmd | [Open section](#source-docs-project_report-diagrams-rating_and_etl_pipeline) | `d4a4fd9e5fda321181143484e7d0eac95056a14f07bce35fe1ff80777c3ab3c2` |
| docs/project_report/diagrams/system_architecture.mmd | [Open section](#source-docs-project_report-diagrams-system_architecture) | `aa6a95d268f81826149eba27098b564698a76de59ebfcef11933dc3d9e4e5d29` |
| docs/rating-model.md | [Open section](#source-docs-rating-model) | `32ba5829535976bec87e37a8b748fabe029288b06a6f311daf82450c62dc402e` |
| docs/simulation-model.md | [Open section](#source-docs-simulation-model) | `9cbe64e61bfa1ddd09d4b0af6cd831bc8d1708a4dd637bd6b9f5b3e7962833a4` |



### Original engineering-guide context and chapter inventory


## Powerplay: implementation and learning guide

Original source: `docs/POWERPLAY_ENGINEERING_GUIDE.md`. Current implementation guidance.

<a id="source-docs-powerplay_engineering_guide-powerplay-implementation-and-learning-guide"></a>
### Powerplay: implementation and learning guide

Written on 9 December 2026 from the source and recorded local verification. This guide explains the architecture, technical logic, reliability improvements, quiet UX safeguards, simulation update, tools and workflow. Existing features are distinguished from changes made during this work. Linked source modules are the executable specification, including every branch not duplicated as prose.

The older [complete project report](#source-docs-project_report-powerplay_complete_project_report) covers the original project. Its dated model/deployment statements are historical. Use this guide, the [engineering reference](#source-docs-engineering_reference) and [per-commit version guide](#version-history) for the current implementation.

<a id="source-docs-powerplay_engineering_guide-contents"></a>
#### Contents

1. Requirements and decisions
2. Software and tools
3. Architecture and ownership
4. Data, identity and rating mathematics
5. Draft, lineup and auction rules
6. HTTP, realtime and trust boundaries
7. Duplicate-action protocol and transactions
8. Reconnect and independent progress
9. Saved data and recovery
10. Playback and completion
11. Unfinished edits and simple UI
12. Diagnostics and privacy
13. Simulation delivery by delivery
14. Version 2 mathematics and calibration
15. Compatibility and deterministic replay
16. Seasons, statistics and results
17. Startup, performance and cleanup
18. Verification and evidence
19. Setup, operation and deployment
20. Versions and future commits
21. Troubleshooting, learning exercises and limits



<a id="source-docs-project_report-powerplay_complete_project_report"></a>
## POWERPLAY — IPL MEGA AUCTION & FRANCHISE CRICKET SIMULATOR

Original source: `docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-project_report-powerplay_complete_project_report-powerplay--ipl-mega-auction--franchise-cricket-simulator"></a>
### POWERPLAY — IPL MEGA AUCTION & FRANCHISE CRICKET SIMULATOR

> Historical report: this document describes an earlier project snapshot. For the current implementation, newer engine/rating versions, reliability safeguards and recorded checks, read the [engineering and learning guide](#source-docs-powerplay_engineering_guide) and [per-commit version guide](#version-history).

**Complete Project Documentation, Technical Report, and Development History**

- **Project**: Powerplay (`https://powerplay-62mk.onrender.com/app/`)
- **Repository**: `https://github.com/rahulpv333175/powerplay`
- **Latest Verified Commit**: `8a99812`
- **Author / Team**: `[Student / Team Name Placeholder]`
- **Institution / Guide**: `[Institution / Guide Name Placeholder]`
- **Date**: `December 1, 2026`

> *Note on PDF/DOCX Conversion*: `pandoc` and `wkhtmltopdf` are not installed in this local environment. To export this report to PDF or Word, run:
> `pandoc docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md -o docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.docx`
> `pandoc docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md -o docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.pdf`

---

<a id="source-docs-project_report-powerplay_complete_project_report-table-of-contents"></a>
#### Table of Contents

- **Chapter 1** — Abstract
- **Chapter 2** — Introduction
- **Chapter 3** — Problem Statement
- **Chapter 4** — Project Objectives and Scope
- **Chapter 5** — Requirement Analysis (SRS)
- **Chapter 6** — Technology Stack
- **Chapter 7** — Complete System Architecture
- **Chapter 8** — Complete Development History
- **Chapter 9** — Complete Project Directory and File Structure
- **Chapter 10** — Frontend Development
- **Chapter 11** — Backend Development
- **Chapter 12** — Database Design and Persistence
- **Chapter 13** — Cricket Data Collection and Processing
- **Chapter 14** — Player Identity and Name Standardization
- **Chapter 15** — Complete Player Rating System (`powerplay-ovr-v5`)
- **Chapter 16** — Complete IPL Auction Engine
- **Chapter 17** — Multiplayer Auction System
- **Chapter 18** — Single-Player Draft and Season Mode
- **Chapter 19** — Draft and League Multiplayer
- **Chapter 20** — Match Simulation Engine
- **Chapter 21** — Tournament Simulation
- **Chapter 22** — Complete API Documentation
- **Chapter 23** — Data Structures and Algorithms
- **Chapter 24** — User Interface and User Experience
- **Chapter 25** — Security and Data Integrity
- **Chapter 26** — Testing and Quality Assurance
- **Chapter 27** — Bugs, Challenges and Solutions
- **Chapter 28** — Deployment and CI/CD
- **Chapter 29** — Complete User Manual
- **Chapter 30** — Results and Project Outcomes
- **Chapter 31** — Limitations and Current Project Status
- **Chapter 32** — Future Scope
- **Chapter 33** — Conclusion
- **Chapter 34** — References and Bibliography
- **Appendices A–K**

---

<a id="source-docs-project_report-powerplay_complete_project_report-list-of-figures--abbreviations"></a>
#### List of Figures & Abbreviations

- **Figure 7.1**: Overall System Architecture (`diagrams/system_architecture.mmd`)
- **Figure 7.2**: Multiplayer Bidding Sequence (`diagrams/multiplayer_bidding_sequence.mmd`)
- **Figure 7.3**: Player Data & Rating ETL Pipeline (`diagrams/rating_and_etl_pipeline.mmd`)
- **Abbreviations**: **IPL** (Indian Premier League), **OVR** (Overall Rating), **RTM** (Right to Match — removed), **SSE** (Server-Sent Events), **CDF** (Cumulative Distribution Function), **WAL** (Write-Ahead Logging), **NRR** (Net Run Rate), **CI/CD** (Continuous Integration / Continuous Deployment).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-1--abstract"></a>
#### Chapter 1 — Abstract

Powerplay is a full-stack web-based IPL Mega Auction and Franchise Cricket Simulator designed around real-time multiplayer competition. Built with a zero-build vanilla ES Module frontend (`app/`) and a Python 3.12 `ThreadedTCPServer` backend (`server.py`), Powerplay enables friends to host and join private 6-character auction rooms, manage franchise retentions, bid against human and AI managers under 5s/10s shot clocks, assemble legal Playing XIIs, and simulate full 14-match IPL seasons and playoffs. Player abilities are computed deterministically from Cricsheet ball-by-ball IPL archives (`2008–2026`, `3,859` audited cards) using the `powerplay-ovr-v5` engine, while multiplayer state is persisted via a dual-backend adapter (`db_store.py`) supporting SQLite locally/in CI and Neon PostgreSQL in production.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-2--introduction"></a>
#### Chapter 2 — Introduction

Real IPL auctions combine salary-cap strategy, sequential player sets (Marquee, Capped, Uncapped), retention slabs, and high-pressure bidding wars. Powerplay brings this experience to the browser with **multiplayer as its core**: friends can create a room, share a `#auction-room=CODE` invite link, customize retentions, and compete in real time with AI bots filling unclaimed franchises.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-3--problem-statement"></a>
#### Chapter 3 — Problem Statement

Powerplay addresses five key gaps in casual cricket auction games:
1. **Unreliable Multiplayer Sync**: Solved via server-authoritative `AuctionService` with per-room `threading.Condition(RLock)` and 15s long-polling.
2. **Inconsistent/Reputation-Biased Ratings**: Solved via `powerplay-ovr-v5` using Cricsheet ball-by-ball expected impact + era-relative statistical rates.
3. **Abbreviated Statistical Names & Flat Base Prices**: Solved via `canonical-names.json` and `import_2026.py` base-price resolution.
4. **Disconnected Auction vs. Gameplay**: Solved by carrying auctioned squads directly into `sim/engine.mjs` and `sim/league.mjs` for full tournament simulation.
5. **Ephemeral Cloud Storage**: Solved via `db_store.py` supporting Neon PostgreSQL (`DATABASE_URL`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-4--project-objectives-and-scope"></a>
#### Chapter 4 — Project Objectives and Scope

- **Completed Objectives**: 4 auction formats (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`), sequential set progression (`M1` -> `OTHER`), RTM removal, hidden auction ratings with frozen `ratingSnapshot`, 5-minute server-authoritative lobby countdown + host force-start, `powerplay-ovr-v5` rating engine, canonical player names, Single-Player Draft & Season Mode (All-Time XIs), Draft/League Multiplayer (`online_service.py`), dual-backend SQLite/Neon PostgreSQL persistence, and full Playwright + Python + Node CI (`checks.yml`).
- **Partially Completed / Future**: Non-IPL T20 archive integration (86/407 2026 cards remain unrated), `app/admin.js` backend persistence, and shared post-auction multiplayer tournament brackets.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-5--requirement-analysis-srs"></a>
#### Chapter 5 — Requirement Analysis (SRS)

- **Functional Requirements**: Navigation (`app/index.html`), Player Database & Alias Search (`app/app.js`), Compare & Squad Planner (`app/auction-features.mjs`), 4 Auction Modes (`auction_catalog.py`), Multiplayer Create/Join/Rename/Lobby/5m Countdown/Force-Start (`auction_service.py`, `app/auction.js`), Bidding/Auto-Bid/Shot Clock, Playing XII & Tournament Sim (`sim/engine.mjs`, `sim/league.mjs`), Single-Player Draft, and Head-to-Head/Mini/Full League (`app/online.js`, `online_service.py`).
- **Non-Functional Requirements**: Server-authoritative state, SHA-256 hashed bearer tokens, `r['cond']` lock concurrency, `allow_nan=False` JSON serialization, responsive mobile (`390x844`) and desktop (`1280x900`) layouts.
- **Software Requirements**: Python 3.12, `psycopg[binary,pool]>=3.2` (for PostgreSQL), Node.js 22 (for JS tests/sim), Chromium/Playwright (for E2E tests).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-6--technology-stack"></a>
#### Chapter 6 — Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla ES Modules | Zero-build SPA (`app/app.js`, `app/auction.js`, `app/online.js`) |
| **Backend** | Python 3.12 `http.server` + `ThreadingMixIn` | REST API, 15s long-poll, SSE (`/api/rooms/<code>/events`), 0.25s clock worker |
| **Database** | SQLite WAL (local/CI) / Neon PostgreSQL (`psycopg_pool`) | Persistent JSONB room & session storage (`db_store.py`) |
| **Data & Ratings** | Python ETL (`tools/*.py`) + Cricsheet JSON | `powerplay-ovr-v5` ratings, canonical names, 2026 squads |
| **CI/CD & Hosting** | GitHub Actions (`checks.yml`), Render (`render.yaml`), Docker | Automated testing & continuous deployment |

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-7--complete-system-architecture"></a>
#### Chapter 7 — Complete System Architecture

```mermaid
flowchart TB
  UI["app/index.html + app/app.js"] --> AUC["app/auction.js"] & ONL["app/online.js"]
  AUC <-->|"REST + 15s Long-Poll"| AS["AuctionService (auction_service.py)"]
  ONL <-->|"REST + SSE"| OS["OnlineService (online_service.py)"]
  AS --> DB["db_store.py"]
  OS --> DB
  DB -->|"Local/CI"| SQL["SQLite WAL"]
  DB -->|"Render Prod"| PG["Neon PostgreSQL"]
```

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-8--complete-development-history"></a>
#### Chapter 8 — Complete Development History

Reconstructed from `git log --reverse`:
1. `4c1b0e1` -> `62ace76` (**Initial & v1.0 Production**): Core single-player draft, ball-by-ball sim, and initial IPL auction.
2. `5c2e544`: Added SQLite `RoomStore`, franchise career tools, calibrated sim, and automated tests.
3. `c42d1f3` -> `b602fd0`: Replaced heuristic OVR with context-adjusted ball-by-ball run contributions.
4. `cc3ec7e` -> `3c362b0`: Added OVR v3, RTM, Compare search, Planner contrast, red wickets, legacy logos, capped/uncapped fixes (`5930218`), and restored Draft/League multiplayer (`online_service.py`).
5. `a6f77c9`: Fixed live auction sets, lot controls, and online draft flows.
6. `5cbf20b`: Overhauled multiplayer lobby/5-minute countdown & host force-start, rebuilt OVR to `powerplay-ovr-v5`, standardized canonical player names, fixed base prices, removed RTM, restored All-Time XIs in `sim/data.json`, and updated `tests/browser_flows.py`.
7. `112168c`: Fixed Playwright Chromium installation on Ubuntu 24.04 in `.github/workflows/checks.yml` (all CI steps green).
8. `8a99812`: Implemented dual-backend Neon PostgreSQL persistence (`db_store.py`, `requirements.txt`, `render.yaml`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-9--complete-project-directory-and-file-structure"></a>
#### Chapter 9 — Complete Project Directory and File Structure

- `server.py` — HTTP server, static file handler, `/api/auction/*`, `/api/rooms/*`, `/api/health`.
- `auction_service.py` — Authoritative multiplayer auction engine, 0.25s `tick()` worker, `_start_auction()`, `_bid()`, `_finish()`, `view()`.
- `auction_catalog.py` — `Catalog.setup(mode)` and `Catalog.completion()`.
- `auction_sets.py` / `app/auction-sets.mjs` — Shared `AUCTION_SET_DEFINITIONS` (`M1`..`OTHER`) and `preparePool`/`setProgress`.
- `online_service.py` — Draft & League multiplayer backend (`h2h`, `mini`, `league`).
- `db_store.py` — Dual-backend SQLite / PostgreSQL (`DATABASE_URL`) persistence adapter.
- `app/app.js`, `app/auction.js`, `app/online.js`, `app/auction-features.mjs`, `app/auction-data.js`, `app/auction-2026.mjs`.
- `tools/rating_model.py`, `tools/backtest_ratings.py`, `tools/audit_ratings.py`, `tools/build_canonical_names.py`, `tools/import_2026.py`.
- `tests/` — `auction_2026_server.py`, `test_auction_http.py`, `test_online_http.py`, `test_online_service.py`, `test_ratings.py`, `test_card_stats.py`, `browser_flows.py`, `auction-2026.mjs`, `auction-sets.mjs`, `card-stats.mjs`, `franchise-theme.mjs`, `simulation.mjs`, `season-statistics.mjs`, `simulation-calibration.mjs`.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-10--frontend-development"></a>
#### Chapter 10 — Frontend Development

Vanilla ES Modules with `app/app.js` managing top-level navigation (`.dock`), `#sheet` modal dialogs, and delegating auction routes to `createAuction(ctx)` in `app/auction.js` and Draft/League routes to `createOnline(ctx)` in `app/online.js`. State is persisted in `localStorage` (`powerplay_auction_v9`, `powerplay-private-rooms-v1`, `powerplay_display_name_v1`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-11--backend-development"></a>
#### Chapter 11 — Backend Development

`server.py` runs `ThreadedTCPServer` with `daemon_threads=True`. `AuctionService` maintains an in-memory `rooms` dict protected by per-room `threading.Condition(RLock)`, persists synchronously on `_commit(r)`, and wakes waiting `/api/auction/poll` threads via `r['cond'].notify_all()`.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-12--database-design-and-persistence"></a>
#### Chapter 12 — Database Design and Persistence

`db_store.py` provides `SqliteRoomStore` / `SqliteOnlineStore` for local/CI and `PostgresRoomStore` / `PostgresOnlineStore` (using `psycopg_pool.ConnectionPool(min_size=1, max_size=5)`) when `DATABASE_URL` is set. Tables: `auction_rooms(code, body JSONB, updated_at)`, `online_rooms(code, body JSONB, updated_at)`, `online_sessions(token, body JSONB, updated_at)`.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-13--cricket-data-collection-and-processing"></a>
#### Chapter 13 — Cricket Data Collection and Processing

Cricsheet IPL ball-by-ball archives (`tools/data/cricsheet-card-stats.json`, `tools/data/rating-evidence.json`, `archiveSha256: 46ff2f5e...`) + `ipl_2026_auction_squads.json` feed `tools/build_canonical_names.py`, `tools/rating_model.py`, and `tools/import_2026.py` to produce `sim/data.json` (`3,452` cards, `10` All-Time XIs) and `app/auction-2026.mjs` (`407` 2026 cards, `397` pool players).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-14--player-identity-and-name-standardization"></a>
#### Chapter 14 — Player Identity and Name Standardization

`tools/data/canonical-names.json` maps `822` unique player IDs to verified canonical display names and `aliases` (e.g. `RK Singh` -> `Rinku Singh`, `MA Starc` -> `Mitchell Starc`, `AR Patel` -> `Axar Patel`, `JC Buttler` -> `Jos Buttler`, `SV Samson` -> `Sanju Samson`), while `21` obscure domestic/legacy IDs are flagged `unresolved`. `updatePoolDOM()` and `playerGrid()` search across `name`, `full`, and `aliases`.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-15--complete-player-rating-system-powerplay-ovr-v5"></a>
#### Chapter 15 — Complete Player Rating System (`powerplay-ovr-v5`)

- **Contexts**: `season` (90%/7%/3% weights for `>=180` balls, era-relative `era_sr` & `era_econ`, peak-season bonus) and `auction` (50%/25%/15%/6%/4% recency decay).
- **Blend**: `50%` context-adjusted ball-by-ball expected impact (`_percentile_score` with convex tail) + `50%` Bayesian-shrunk statistical rates, shrunk toward `66.0` by `reliability = w_balls / (w_balls + 50.0)`.
- **Benchmarks**: V Kohli 2016 = `99`, CH Gayle 2011 = `99`, SP Narine 2012 = `99`, SL Malinga 2011 = `99`, JJ Bumrah 2024 = `97`, JC Buttler 2022 = `96`, Shubman Gill 2023 = `96`.
- **Walk-Forward Backtest (`2012–2025`, `n=1,536`)**: Spearman `0.1474` (v5) vs `0.1444` (career) vs `0.1152` (recent); High-confidence `0.1990` vs Low-confidence `0.0102`.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-16--complete-ipl-auction-engine"></a>
#### Chapter 16 — Complete IPL Auction Engine

Supports 4 modes (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`), 14 sequential sets (`M1` -> `OTHER`), bid increments (`0.05`, `0.10`, `0.20`, `0.50` Cr), purse reserve (`max(0, 18 - squad - 1) * 0.30` Cr), 5s/10s shot clocks, AI valuation (`calculate_ai_valuation`), and direct sale without RTM.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-17--multiplayer-auction-system"></a>
#### Chapter 17 — Multiplayer Auction System

Covers room creation/joining, 6-char codes, `#auction-room=CODE` links, required display names + `rename`, 5-minute server-authoritative `lobbyDeadline` countdown, host force-start (`Start Auction Anyway?`), 15s long-polling, `lotKey` + `version` anti-race checks, host migration (`lastSeen > 35s`), frozen `ratingSnapshot`, and backend rating stripping.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-1821--single-player-draft-online-league-match--tournament-simulation"></a>
#### Chapter 18–21 — Single-Player Draft, Online League, Match & Tournament Simulation

- **Single-Player Draft & Season**: 12-pick historical packs, Playing XII planner, 14-match league vs. All-Time XIs, playoffs, ball-by-ball playback, Career `2027+`.
- **Draft & League Multiplayer**: `app/online.js` + `online_service.py` with SSE `/api/rooms/<code>/events`.
- **Match & Tournament Sim**: `sim/engine.mjs` + `sim/league.mjs`, calibrated against 164 real IPL matches (`simulation-calibration.mjs --check`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-2225--api-data-structures-uiux-and-security"></a>
#### Chapter 22–25 — API, Data Structures, UI/UX, and Security

- **APIs**: `/api/auction/{create,join,room,poll,history,act}`, `/api/rooms/*`, `/api/session`, `/api/profile`, `/api/health`, `/api/config`.
- **Security**: SHA-256 hashed bearer tokens, `r['cond']` locking, server-side purse/squad/increment validation, host-only `403` guards, and `lobby`/`room` rating stripping.

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-2628--testing-bug-history-and-cicd"></a>
#### Chapter 26–28 — Testing, Bug History, and CI/CD

- **GitHub Actions (`.github/workflows/checks.yml`)**: Run `46552621245` (`112168c`) **passed all 21+ steps**, including `tests/browser_flows.py` on Ubuntu 24.04.
- **Render**: Auto-deploys `main` via `render.yaml` (`pip install -r requirements.txt` -> `python server.py`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-chapter-2934--user-manual-outcomes-limitations-future-scope-conclusion--references"></a>
#### Chapter 29–34 — User Manual, Outcomes, Limitations, Future Scope, Conclusion & References

- **Outcomes**: `3,859` audited cards, `0` audit errors, 100% passing Python/Node/Playwright suites.
- **Limitations**: `86` unrated 2026 cards (no non-IPL T20 archive), `21` unresolved domestic names, `app/admin.js` lacks backend persistence.
- **References**: Cricsheet (`https://cricsheet.org`), Python 3.12 docs, Neon (`https://neon.tech/docs`), Render (`https://render.com/docs`), Playwright (`https://playwright.dev`).

---

<a id="source-docs-project_report-powerplay_complete_project_report-appendices-ak"></a>
#### Appendices A–K

- **Appendix A**: Root + `app/` + `sim/` + `tools/` + `tests/` + `docs/` tree.
- **Appendix B–E**: Core modules (`server.py`, `auction_service.py`, `db_store.py`, `tools/rating_model.py`), formulas, APIs, and `JSONB`/`SQLite` schemas.
- **Appendix F–K**: Test catalogue (`tests/*`), `canonical-names.json` & `rating-audit.json` stats, Git timeline (`4c1b0e1`..`8a99812`), Glossary, Local Setup (`python server.py`), and `POWERPLAY_FEATURE_TRACEABILITY.csv`.

<a id="source-deployment_guide"></a>
## 🚀 Powerplay · Online Hosting & Deployment Guide

Original source: `DEPLOYMENT_GUIDE.md`. Historical/source material retained in this consolidated report.

<a id="source-deployment_guide--powerplay--online-hosting--deployment-guide"></a>
### 🚀 Powerplay · Online Hosting & Deployment Guide

Saved auction rooms now use SQLite. Before deploying, read [room persistence and storage setup](#source-docs-auction-features-persistence-and-hosting). The existing Render configuration does not provision persistent storage.

This guide provides simple, step-by-step instructions to host **Powerplay: IPL Mega Auction & Franchise Strategy** online so you and your friends can play together on laptops, tablets, and mobile phones from anywhere.

---

<a id="source-deployment_guide--key-highlights"></a>
#### ⚡ Key Highlights
- **Zero Third-Party Dependencies**: The backend (`server.py`) is built purely on Python's standard library. No complex package installations needed.
- **Full Responsive Design**: Optimized for desktop laptops, iPads/tablets, and mobile phones (iOS Safari & Android Chrome).
- **Independent & Private**: All third-party redirects have been completely removed. Your room codes, bids, chat, and tournament saves run privately.

---

<a id="source-deployment_guide--method-1-rendercom-free--recommended"></a>
#### 🌐 Method 1: Render.com (Free & Recommended)
*Render offers free cloud hosting that keeps your app online 24/7 with automatic free SSL (HTTPS).*

<a id="source-deployment_guide-steps"></a>
##### Steps:
1. **Push your code to GitHub**:
   - If not already on GitHub, create a repository (e.g. `powerplay-cricket`) and push this project folder to it.
2. **Sign up on Render**:
   - Go to [render.com](https://render.com) and create a free account.
3. **Create a New Web Service**:
   - Click the **New +** button in the dashboard and select **Web Service**.
   - Connect your GitHub account and choose your `powerplay-cricket` repository.
4. **Configure the Service**:
   - **Name**: `powerplay-cricket` (or any name you like)
   - **Region**: Choose the closest region (e.g., Singapore, Frankfurt, or Oregon)
   - **Environment**: `Python 3`
   - **Build Command**: `echo 'Ready'`
   - **Start Command**: `python server.py`
   - **Plan Type**: `Free`
5. **Deploy**:
   - Click **Create Web Service**.
   - In 1 to 2 minutes, Render will build and deploy your app.
   - You will get a live link such as: `https://powerplay-cricket.onrender.com`!

---

<a id="source-deployment_guide--method-2-railwayapp-instant-1-click"></a>
#### 🚂 Method 2: Railway.app (Instant 1-Click)
*Railway automatically detects the provided `Procfile` and `Dockerfile`.*

1. Go to [railway.app](https://railway.app) and sign in with GitHub.
2. Click **New Project** → **Deploy from GitHub repo**.
3. Select your repository. Railway will detect `python server.py` and deploy automatically.
4. Go to **Settings** → **Networking** → Click **Generate Domain**.
5. Your app is live!

---

<a id="source-deployment_guide--method-3-instant-play-right-now-no-hosting-setup-needed"></a>
#### ⚡ Method 3: Instant Play Right Now (No Hosting Setup Needed)
*If you want to play with friends immediately without setting up GitHub/Render:*

1. Keep `server.py` running on your laptop (`python server.py`).
2. In a new terminal window, run either:
   ```bash
   # Using free Cloudflare Tunnel (no account required):
   npx cloudflared tunnel --url http://localhost:3000
   ```
   *OR*
   ```bash
   # Using Ngrok:
   ngrok http 3000
   ```
3. Copy the public `https://...` link generated in your terminal and send it to your friends. They can join your room directly from their phones!

---

<a id="source-deployment_guide--mobile-play--pwa-installation"></a>
#### 📱 Mobile Play & PWA Installation
Powerplay is designed to look and feel like a native mobile app:
- **iPhone / iPad**: Open the link in **Safari**, tap the **Share** button (box with up arrow), and select **"Add to Home Screen"**.
- **Android**: Open the link in **Chrome**, tap the three dots in the top right, and select **"Install app"** or **"Add to Home Screen"**.
- When launched from your home screen, Powerplay opens full-screen without browser address bars!

---

<a id="source-deployment_guide--custom-google-sign-in-optional"></a>
#### 🔑 Custom Google Sign-In (Optional)
If you wish to enable Google accounts for your hosted site:
1. Create a free project on [supabase.com](https://supabase.com).
2. Under **Authentication** → **URL Configuration**, set your site URL (e.g. `https://powerplay-cricket.onrender.com`).
3. Under **Authentication** → **Providers**, turn on Google and enter your Google OAuth Client ID and Secret.
4. In your hosting dashboard (Render or Railway), add two Environment Variables:
   - `SUPABASE_URL`: `https://your-project.supabase.co`
   - `SUPABASE_ANON_KEY`: `your-anon-public-key`
Powerplay will automatically activate Google Sign-In for your domain!
*(If left empty, players play smoothly with local profiles and real-time display names with zero external setup).*

<a id="source-feature_health_report"></a>
## Powerplay — Feature Health Report

Original source: `FEATURE_HEALTH_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-feature_health_report-powerplay--feature-health-report"></a>
### Powerplay — Feature Health Report

> **Classification Standard**: Features are marked `Fully Working` only when verified by automated or real-browser tests. Features failing local Playwright checks or lacking E2E verification are marked accordingly.

<a id="source-feature_health_report-1-ipl-auction-solo--multiplayer"></a>
#### 1. IPL Auction (Solo & Multiplayer)
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 4 Auction Formats (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`) | **Fully Working** | None | `tests/auction-2026.mjs`, `tests/auction_2026_server.py` | Maintain | — |
| Sequential Set Progression (`M1` -> `M2` -> `BA1` -> ...) | **Fully Working** | `tests/browser_flows.py --pool` expects `360` vs `357` | `tests/auction_2026_server.py`, `tests/auction-2026.mjs` | Update `browser_flows.py` count to `357` | P1 |
| Auction Player Pool UI (Ongoing + Upcoming, Completed excluded) | **Partially Working** | Local Playwright `--pool` failed on `360` vs `357` assertion | `tests/auction-2026.mjs` passed; `browser_flows.py --pool` failed on count | Update `browser_flows.py` | P1 |
| Hidden Ratings in Auction Pool & Room | **Fully Working** | Public `Players` tab still accessible in separate tab | `tests/auction_2026_server.py`, `tests/test_auction_http.py`, `tests/auction-2026.mjs` | Documented design trade-off | P3 |
| RTM Removal | **Fully Working** | None | `tests/auction_2026_server.py`, `tests/auction-2026.mjs` | Maintain | — |
| Base Price System | **Fully Working** | 21 obscure players still have abbreviated names | `tools/import_2026.py`, `SEASON_2026.pool` check | Maintain | P2 |
| Canonical Player Names & Alias Search | **Fully Working** | 21 obscure domestic/legacy IDs flagged unresolved | `tools/build_canonical_names.py`, `tools/data/canonical-names.json` | Manually verify remaining 21 IDs | P2 |
| Multiplayer Room Create / Join / Rename | **Partially Working** | Uses `alert()` on validation; `browser_flows.py` needs `#mp-host-name` | `tests/auction_2026_server.py`, `tests/test_auction_http.py` | Replace `alert()`, update `browser_flows.py` | P1 |
| 5-Min Lobby Countdown & Host Force-Start | **Unverified (Browser)** | Backend & JS unit tests pass; no multi-browser Playwright run yet | `tests/auction_2026_server.py` (36/36), `tests/auction-2026.mjs` | Add Playwright test for 5m expiry & force-start | P1 |
| Concurrent Bidding, Timers, Pause/Resume, Host Migration | **Fully Working** | None in server/HTTP tests | `tests/auction_2026_server.py`, `tests/test_auction_http.py` | Add Playwright multi-context bid test | P1 |
| Solo Saved Auction Resume / New / Discard | **Fully Working** | None | `app/auction.js`, `tests/auction-2026.mjs` | Maintain | — |

<a id="source-feature_health_report-2-single-player-draft-season--simulation"></a>
#### 2. Single-Player Draft, Season & Simulation
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Single-Player 12-Pick Draft & Rerolls | **Fully Working** | None | `tests/browser_flows.py --solo` passed | Maintain | — |
| All-Time Franchise XIs (`sim/data.json` `teams`) | **Fully Working** | Previously overwritten by 2026 squads; now restored | `tests/simulation.mjs`, `tests/season-statistics.mjs` | Guard `import_2026.py` from touching `teams` | P2 |
| Ball-by-Ball Match Simulation & Calibration | **Fully Working** | None | `tests/simulation.mjs` (300 matches), `simulation-calibration.mjs --check` | Maintain | — |
| Solo Career Mode (`2027+` progression) | **Fully Working** | None | `tests/browser_flows.py --solo`, `tests/auction-2026.mjs` | Maintain | — |

<a id="source-feature_health_report-3-draft--league-multiplayer-onlinejs--online_servicepy"></a>
#### 3. Draft & League Multiplayer (`online.js` + `online_service.py`)
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Head-to-Head / Mini League / Full League | **Fully Working** | None | `tests/browser_flows.py --online` passed, `tests/test_online_http.py` passed | Maintain | — |

<a id="source-feature_health_report-4-player-database-ratings--general-website"></a>
#### 4. Player Database, Ratings & General Website
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `powerplay-ovr-v5` Rating Engine | **Fully Working** | 86/407 2026 cards unrated (no IPL deliveries) | `tools/audit_ratings.py` (3,859 cards, 0 errors), `tests/test_ratings.py` (17/17) | Optional: import T20I/domestic stats later | P2 |
| Player Database, Compare, Official/All-Time Squads | **Fully Working** | None | `tests/browser_flows.py --online`, `tests/card-stats.mjs` | Maintain | — |
| Admin Settings (`app/admin.js`) | **Incomplete** | UI exists, no backend persistence endpoint | `server.py` `CONFIG_DATA.settings` | Either wire persistence or hide in production | P2 |
| Initial Load Performance | **Needs Improvement** | `~7.46 MB` uncompressed (`sim/data.json` + `auction-2026.mjs`) | File size audit | Enable `gzip` in `server.py` | P1 |
| Render Production Persistence | **Needs Improvement** | Free-tier ephemeral disk wipes `.data/*.sqlite3` on restart | `render.yaml` | Document or upgrade to persistent disk | P1 |

<a id="source-improvement_roadmap"></a>
## Powerplay — Prioritized Improvement Roadmap

Original source: `IMPROVEMENT_ROADMAP.md`. Historical/source material retained in this consolidated report.

<a id="source-improvement_roadmap-powerplay--prioritized-improvement-roadmap"></a>
### Powerplay — Prioritized Improvement Roadmap

<a id="source-improvement_roadmap-phase-1--critical-stability--deployment-immediate"></a>
#### Phase 1 — Critical Stability & Deployment (Immediate)
1. **Update & Pass Full `tests/browser_flows.py` Locally**
   - Update `pool_and_sets()` (`357` pool count) and `multiplayer()` (`#mp-host-name` input) in `tests/browser_flows.py`.
   - Add Playwright assertions for 5-minute lobby countdown, host force-start (`Start Auction Anyway?`), and simultaneous bidding.
   - **Acceptance Criteria**: `python -B -X utf8 tests/browser_flows.py` exits `0` with zero console/page errors.
2. **Commit & Deploy Verified Local Changes to GitHub / Render**
   - Commit all verified changes (`powerplay-ovr-v5`, canonical names, base prices, RTM removal, 5-minute countdown, host force-start, All-Time XIs) and push to `main`.
   - Verify `https://powerplay-62mk.onrender.com/api/health` and live UI.

<a id="source-improvement_roadmap-phase-2--feature-completion-short-term"></a>
#### Phase 2 — Feature Completion (Short-Term)
1. **Replace `alert()` Dialogs with Inline Validation** (`app/auction.js`) — Clean inline errors for Create/Join display name and room code validation.
2. **Resolve or Clean Up `app/admin.js` & `/api/merge` Stub** — Either persist admin overrides or gate/remove unused stub UI.
3. **Verify Remaining 21 Unresolved Domestic/Legacy Player Names** (`tools/data/canonical-names.json`).

<a id="source-improvement_roadmap-phase-3--multiplayer-experience-short-term--medium-term"></a>
#### Phase 3 — Multiplayer Experience (Short-Term / Medium-Term)
1. **Host "Kick Manager" in Waiting Lobby** (`auction_service.py`, `app/auction.js`) — Allow host to remove AFK managers and free their franchise before auction start.
2. **Enhanced Reconnection Banner** — Show clear `"Reconnecting…"` / `"Restoring room state…"` toast/banner during transient drops.
3. **Shared Multiplayer Post-Auction Tournament** (Longer-Term) — Bridge completed `AuctionService` squads into `OnlineService` league fixtures.

<a id="source-improvement_roadmap-phase-4--uiux-polish"></a>
#### Phase 4 — UI/UX Polish
- Improve mobile touch targets and empty-state guidance in `mp-hub` and `mp-lobby`.
- Add sound/visual pulse cues for final 5 seconds of Bid Shot Clock and final 60 seconds of Lobby Countdown.

<a id="source-improvement_roadmap-phase-5--performance--infrastructure"></a>
#### Phase 5 — Performance & Infrastructure
1. **Gzip Compression in `server.py`** (Free, High Impact) — Reduce `~7.46 MB` (`sim/data.json` + `auction-2026.mjs`) transfer by ~75–80% on mobile.
2. **Persistent Storage for Render** (Paid Render Disk or external DB) — Required if rooms must survive Render container restarts/redeploys.

<a id="source-improvement_roadmap-phase-6--optional-enhancements"></a>
#### Phase 6 — Optional Enhancements
- Spectator mode for late joiners in live multiplayer auctions.
- Non-IPL T20 dataset integration (T20I/BBL/PSL/SMAT) to rate the 86 currently unrated 2026 cards.

<a id="source-multiplayer_experience_review"></a>
## Powerplay — Multiplayer Experience Review

Original source: `MULTIPLAYER_EXPERIENCE_REVIEW.md`. Historical/source material retained in this consolidated report.

<a id="source-multiplayer_experience_review-powerplay--multiplayer-experience-review"></a>
### Powerplay — Multiplayer Experience Review

<a id="source-multiplayer_experience_review-1-architecture-overview"></a>
#### 1. Architecture Overview
Powerplay has **two** independent multiplayer systems:
1. **IPL Auction Multiplayer** (`app/auction.js` + `auction_service.py` + `server.py`):
   - **Transport**: REST `POST /api/auction/*` + 15-second HTTP Long-Polling (`GET /api/auction/poll?code=...&version=...`) + `BroadcastChannel` for same-browser tabs.
   - **Concurrency**: Per-room `threading.Condition(threading.RLock())` (`r['cond']`) serializes `bid`, `tick`, `start`, `join`, `pause`, `skip-set`, `end-auction`.
   - **Clock**: Background daemon thread (`AuctionService.start()`) calls `tick(r)` every `0.25s`.
   - **Auth**: Per-member `sessionToken` (`secrets.token_urlsafe(32)`), stored as SHA-256 hash in `r['_sessions']`.
2. **Draft & League Multiplayer** (`app/online.js` + `online_service.py` + `server.py`):
   - **Transport**: REST `POST /api/rooms/*` + Server-Sent Events (`GET /api/rooms/<code>/events?token=...`).
   - **Verified Status**: Passed full 2-context Playwright E2E test (`tests/browser_flows.py --online`) including 24-pick draft, simulation, and rematch.

---

<a id="source-multiplayer_experience_review-2-detailed-evaluation-of-ipl-auction-multiplayer"></a>
#### 2. Detailed Evaluation of IPL Auction Multiplayer

<a id="source-multiplayer_experience_review-room-creation--joining"></a>
##### Room Creation & Joining
- **Strengths**:
  - Prominent `Your Display Name (Required)` on Create (`mp-host-name`) and Join (`mp-join-name`), remembered in `powerplay_display_name_v1`.
  - Case-insensitive duplicate display-name prevention in `_identity()` and `act('rename')`.
  - Format selector (`mp-host-mode`), franchise picker, and 10s/5s bid clock selector.
  - `#auction-room=CODE` invite hash auto-opens Join modal or resumes saved session.
- **Issues Found**:
  - Validation errors use `alert()` instead of inline form feedback.
  - `tests/browser_flows.py --multiplayer` was not updated for required `#mp-host-name`.

<a id="source-multiplayer_experience_review-waiting-lobby-mp-lobby"></a>
##### Waiting Lobby (`mp-lobby`)
- **Strengths**:
  - Server-authoritative 5-minute countdown (`lobbyDeadline = now + 300`), preserved across refreshes, reconnects, and host migration, highlighted red when `< 60s`.
  - Host force-start (`Start Auction Anyway?`) lists unready managers + franchises and offers `Continue Waiting` / `Start Auction Anyway`.
  - Live `Edit Name` (`auc-mp-rename`), franchise switching with real-time conflict blocking, retention modal, `X Ready / Y Not Ready` badges, `Disconnected` indicator (`online: false` when `lastSeen >= 35s`), and Room Live Chat.
- **Issues Found**:
  - Host cannot kick an AFK/unwanted manager in the lobby.
  - No explicit "Lobby full / All 10 franchises taken" capacity indicator before joining.

<a id="source-multiplayer_experience_review-live-auction-room--security"></a>
##### Live Auction Room & Security
- **Strengths**:
  - Frozen `ratingSnapshot` created on `create()` and omitted from `view()` during `lobby`/`room`.
  - `overall`, `bat`, `bowl`, `ratingInterval`, `ratingConfidence`, `ratingImpact` stripped from `pool` and `unsoldList` in `view()` during `lobby`/`room`.
  - Simultaneous bid race conditions prevented by `r['cond']` lock + `lotKey` check + exact `expected` increment check (`409` on stale bid, tested with 3 concurrent threads in `tests/test_auction_http.py`).
  - Host-only actions (`start`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `set-bid-timer`, `pause`, `resume-clock`) enforce `p['id'] == r['hostId']` (`403` otherwise).
  - Auto-host migration in `tick()` transfers `hostId` if host `lastSeen > 35s` to an active player (`lastSeen < 20s`).
  - Client `onRoomUpdated()` ignores `room.version <= currentVersion` to eliminate duplicate renders.
- **Issues Found**:
  - If all humans disconnect for >35s and reconnect together, host migration only triggers once someone's `lastSeen < 20s` (works, but UI could show a clearer `"Reconnecting to room…"` banner during network drops).
  - Public Player Database (`Players` tab) exposes `2008–2026` card ratings to anyone opening a second tab (inherent to having a public reference database alongside a hidden-rating auction).

---

<a id="source-multiplayer_experience_review-3-recommended-multiplayer-improvements-prioritized"></a>
#### 3. Recommended Multiplayer Improvements (Prioritized)

1. **Replace `alert()` with Inline Form Validation** (Complexity: Low, Implement Now)
   - *Problem*: Native `alert()` blocks the thread and feels dated on mobile.
   - *Solution*: Render inline `.field-error` text inside Create/Join modals.
2. **Host "Kick Manager" in Waiting Lobby** (Complexity: Low, Implement Now)
   - *Problem*: If a random/duplicate user joins and goes AFK, the host cannot free that franchise before start.
   - *Solution*: Add `kick` host action in `auction_service.py` (lobby-only) to remove a non-host player and free their franchise.
3. **Gzip Compression in `server.py`** (Complexity: Low, Implement Now)
   - *Problem*: `~7.46 MB` initial payload slows mobile friends joining via invite links.
   - *Solution*: Compress JSON/JS/CSS responses when `Accept-Encoding: gzip` is present.
4. **Shared Multiplayer Post-Auction Tournament Bracket** (Complexity: High, Implement Later)
   - *Problem*: After a multiplayer IPL auction finishes, each player runs `Play IPL Tournament` locally against AI rather than playing a shared multiplayer league against their friends' auctioned squads.
   - *Solution*: Bridge `AuctionService` completed squads into `OnlineService` league rooms.
5. **Spectator Mode for Late Joiners** (Complexity: Medium, Implement Later)
   - *Problem*: Friends arriving after `phase === 'room'` starts cannot watch the live auction.
   - *Solution*: Allow read-only `spectate` token in `AuctionService.join()` when `phase == 'room'`.

<a id="source-powerplay_bug_fix_report"></a>
## Powerplay bug fix report

Original source: `POWERPLAY_BUG_FIX_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-powerplay_bug_fix_report-powerplay-bug-fix-report"></a>
### Powerplay bug fix report

Report finalized: 2026-12-03, Asia/Calcutta. All executable reproductions use disposable local data. The initial checkout already had the selected-overseas-limit bid/sale correction and its test; those changes were preserved and verified. No tests were disabled to obtain success.

There are 39 tracked findings: 35 corrected bug groups, the explicit user-requested removal of Legacy Auction, two pre-existing incomplete admin/account features, and one unverified deployment risk. Fixed-and-verified labels refer to the named local regression evidence; they do not imply physical-device, PostgreSQL or production verification.

Reproduce a finding with its named test file (python -B -X utf8 tests/FILE.py or node tests/FILE.mjs), or the named browser journey. The root-cause paragraph records the original actual behavior. Expected behavior is the corrected behavior described below, including rejection without partial state mutation. The health matrix distinguishes narrower patch verification from broader feature coverage.

<a id="source-powerplay_bug_fix_report-b01--forgedunauthorized-auction-league-creation"></a>
#### B01 — Forged/unauthorized auction league creation

Severity: **Critical**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Client squads and an unrelated online token were trusted.

**Expected behavior/fix:** Authenticate the auction bearer, host, phase and eligible ownership; ignore client franchises.

**Affected files:** server.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_bridge_authorization_completion_idempotence_and_ownership; test_auction_http.py.

<a id="source-powerplay_bug_fix_report-b02--empty-league-bridge-and-invalid-browser-handoff"></a>
#### B02 — Empty league bridge and invalid browser handoff

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Transferred squads were unused; the client used a nonexistent token key and unsupported route.

**Expected behavior/fix:** Populate authoritative squads, managers, snapshots and rules and enter through the existing online client.

**Affected files:** online_service.py; app/auction.js; app/online.js; app/app.js; tools/online_sim.mjs.

**Reproduction/regression:** tests/browser_flows.py::stabilization.

<a id="source-powerplay_bug_fix_report-b03--duplicate-league-rooms-on-retry"></a>
#### B03 — Duplicate league rooms on retry

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Each launch allocated another room.

**Expected behavior/fix:** Recover the persisted auctionCode under the service lock and rebind eligible managers to the same room.

**Affected files:** online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_league_lineup_ownership_lock_and_concurrent_bridge.

<a id="source-powerplay_bug_fix_report-b04--unrelated-ai-teams-padded-into-auction-leagues"></a>
#### B04 — Unrelated AI teams padded into auction leagues

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Draft league padding ignored the actual auction participants.

**Expected behavior/fix:** Use actual auction teams and preserve the human-only/AI-enabled policy.

**Affected files:** online_service.py; tools/online_sim.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_completed_human_leagues_two_through_ten.

<a id="source-powerplay_bug_fix_report-b05--odd-team-leagues-could-not-generate-fixtures"></a>
#### B05 — Odd-team leagues could not generate fixtures

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Circle scheduling required even team counts.

**Expected behavior/fix:** Add byes, distinct-team validation and complete odd-team home/away fixtures.

**Affected files:** sim/league.mjs.

**Reproduction/regression:** tests/stabilization.mjs: 27 seeded 2-10-team seasons.

<a id="source-powerplay_bug_fix_report-b06--season-snapshots-aliased-live-standings"></a>
#### B06 — Season snapshots aliased live standings

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** state() and restore reused mutable row objects.

**Expected behavior/fix:** Clone exported state and restore inputs.

**Affected files:** sim/league.mjs.

**Reproduction/regression:** tests/stabilization.mjs: restored and uninterrupted final states.

<a id="source-powerplay_bug_fix_report-b07--unjoined-franchises-stranded-retained-players"></a>
#### B07 — Unjoined franchises stranded retained players

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** No-bot pruning deleted teams without returning their contracts to the pool.

**Expected behavior/fix:** Return retained players before pruning and keep canonical set order.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_no_bot_pruning_returns_abandoned_retentions_to_pool.

<a id="source-powerplay_bug_fix_report-b08--custom-purse-settings-could-mint-money"></a>
#### B08 — Custom purse settings could mint money

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Over-budget contracts were clamped to a positive purse and retention costs were misleading.

**Expected behavior/fix:** Deduct actual contracts, reject impossible budgets/retentions before mutation and explicitly label official replay budgets.

**Affected files:** auction_service.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_presets_validate_every_format_and_conserve_custom_purses.

<a id="source-powerplay_bug_fix_report-b09--overseas-caps-were-inconsistently-enforced"></a>
#### B09 — Overseas caps were inconsistently enforced

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Arbitrary settings were coerced; completion and in-place UI controls assumed eight.

**Expected behavior/fix:** Validate 6/8/10 and use the selected squad cap throughout. Preserve the starting uncommitted bid/sale cap fix.

**Affected files:** auction_service.py; auction_catalog.py; app/auction.js.

**Reproduction/regression:** tests/auction_2026_server.py::test_custom_overseas_limit_applies_to_bids_and_sales.

<a id="source-powerplay_bug_fix_report-b10--kick-could-turn-a-human-franchise-into-a-bot"></a>
#### B10 — Kick could turn a human franchise into a bot

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** AI control was inferred only from current room members.

**Expected behavior/fix:** Freeze human-controlled franchises, revoke tokens, preserve contracts and honour a leading bid; confirm removal and lock ownership after league launch.

**Affected files:** auction_service.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_kick_leading_bid_preserves_sale_and_never_activates_bot; browser_flows.py::stabilization.

<a id="source-powerplay_bug_fix_report-b11--spectators-could-inherit-host-authority"></a>
#### B11 — Spectators could inherit host authority

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Migration selected any active participant.

**Expected behavior/fix:** Select only active managers.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_spectator_never_inherits_host.

<a id="source-powerplay_bug_fix_report-b12--revokedleft-members-could-receive-waiting-updates"></a>
#### B12 — Revoked/left members could receive waiting updates

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Long-poll/SSE authorization was performed before the wait or only at stream creation.

**Expected behavior/fix:** Revalidate membership after waits and before deliveries and stop removed clients' cues/auto-bids.

**Affected files:** auction_service.py; server.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_waiting_poll_rechecks_revoked_session; browser_flows.py::stabilization.

<a id="source-powerplay_bug_fix_report-b13--active-auctions-leaked-nested-player-ratings"></a>
#### B13 — Active auctions leaked nested player ratings

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Only pool and unsold entries were stripped; retained/purchased/eligible rosters remained rated.

**Expected behavior/fix:** Recursively strip active views and guard auction-specific local rating displays/rehydration.

**Affected files:** auction_service.py; app/auction.js; app/auction-features.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container.

<a id="source-powerplay_bug_fix_report-b14--retained-players-lacked-frozen-snapshots"></a>
#### B14 — Retained players lacked frozen snapshots

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Snapshots only covered available pool players.

**Expected behavior/fix:** Include retained contracts and transfer snapshot values to leagues.

**Affected files:** auction_service.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container.

<a id="source-powerplay_bug_fix_report-b15--countdown-audio-replayed-on-unrelated-updates"></a>
#### B15 — Countdown audio replayed on unrelated updates

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Each update reset cue tracking and the initial DOM redraw reset remaining seconds.

**Expected behavior/fix:** Track clock identity, initialize remaining seconds correctly, silence pause/sold/unsold and catch audio resume rejection.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/auction-2026.mjs: final-five-second cue regression.

<a id="source-powerplay_bug_fix_report-b16--chat-history-reading-position-and-typed-drafts-were-lost"></a>
#### B16 — Chat history, reading position and typed drafts were lost

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Incremental chat kept twelve entries; full renders discarded scroll and input state.

**Expected behavior/fix:** Render bounded full history, skip unchanged messages and preserve follow/scroll/draft focus across renders.

**Affected files:** app/auction.js; app/app.js.

**Reproduction/regression:** tests/auction-2026.mjs: chat regression; browser_flows.py::stabilization.

<a id="source-powerplay_bug_fix_report-b17--chat-spam-lacked-a-per-manager-interval"></a>
#### B17 — Chat spam lacked a per-manager interval

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Length bounds existed but repeated messages were immediately accepted.

**Expected behavior/fix:** Enforce a 500 ms server interval and 429 response with existing length/room checks.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_chat_validation_rate_limit_and_isolation.

<a id="source-powerplay_bug_fix_report-b18--private-watchlists-carried-across-room-identities"></a>
#### B18 — Private watchlists carried across room identities

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Watchlists/ceilings were global session state and nonfinite/excessive values were accepted.

**Expected behavior/fix:** Persist per private room, clear on new joins, validate finite affordable values and clear removed ceilings.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/browser_flows.py::stabilization; auction-2026.mjs.

<a id="source-powerplay_bug_fix_report-b19--queued-auto-bids-could-send-stale-or-duplicate-requests"></a>
#### B19 — Queued auto-bids could send stale or duplicate requests

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Callbacks did not consistently recheck lot/pass state and no client in-flight guard existed.

**Expected behavior/fix:** Recheck lot/phase/pause/pass/ceiling and serialize in-flight bid requests; retain authoritative server validation.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/auction-2026.mjs: delayed/paused callbacks; test_auction_http.py: concurrent bids.

<a id="source-powerplay_bug_fix_report-b20--ai-personalities-missed-servercanonical-categories"></a>
#### B20 — AI personalities missed server/canonical categories

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Server profiles were incomplete; old FA/SP/WK/AL category names did not match FA1/UFA1 and similar sets.

**Expected behavior/fix:** Apply all ten profiles, normalize category IDs, resolve marquee roles and add per-slot budgets.

**Affected files:** server.py; auction_service.py; app/auction.js; app/auction-ai.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_all_ten_personalities_apply_to_canonical_set_ids.

<a id="source-powerplay_bug_fix_report-b21--ai-auctions-could-finish-without-legal-xiis"></a>
#### B21 — AI auctions could finish without legal XIIs

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Generic reserves did not protect keeper/bowling coverage and natural completion differed from End Auction.

**Expected behavior/fix:** Reserve affordable domestic role coverage and fill affordable legal-XII gaps from unsold players at natural server completion.

**Affected files:** auction_service.py; auction_catalog.py; app/auction-ai.mjs; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_seeded_ai_auctions_finish_with_legal_purses_and_unique_ownership.

<a id="source-powerplay_bug_fix_report-b22--multiplayer-post-auction-trades-changed-only-one-browser"></a>
#### B22 — Multiplayer post-auction trades changed only one browser

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The local swap implementation was exposed in multiplayer.

**Expected behavior/fix:** Use the shared authenticated league trade window; constrain and validate the solo swap path.

**Affected files:** app/auction.js; app/online.js; online_service.py.

**Reproduction/regression:** tests/browser_flows.py::stabilization; test_stabilization.py trade regressions.

<a id="source-powerplay_bug_fix_report-b23--trade-lifecycle-lacked-unlockcancelconflict-expiry"></a>
#### B23 — Trade lifecycle lacked unlock/cancel/conflict expiry

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Ready was one-way and competing offers remained pending.

**Expected behavior/fix:** Add unready/cancel, expire conflicting/season-start offers, validate owned XIIs and serialize acceptance.

**Affected files:** online_service.py; app/online.js.

**Reproduction/regression:** tests/test_stabilization.py::test_conflicting_trade_atomicity_cancellation_and_unlock.

<a id="source-powerplay_bug_fix_report-b24--trades-left-stale-bowlingaway-plans"></a>
#### B24 — Trades left stale bowling/away plans

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Per-opponent plans were not cleared after player ownership changed.

**Expected behavior/fix:** Reset affected away/per-opponent plans, remove generic references and preserve contract/purse ownership.

**Affected files:** online_service.py.

**Reproduction/regression:** tests/test_stabilization.py trade regressions.

<a id="source-powerplay_bug_fix_report-b25--league-roomresultsprofile-writes-could-partially-commit"></a>
#### B25 — League room/results/profile writes could partially commit

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Rooms and sessions used separate transactions, including nested result persistence.

**Expected behavior/fix:** Add atomic SQLite/Postgres batches, commit results with the enclosing mutation and restore memory after failures.

**Affected files:** db_store.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_sqlite_batch_rolls_back_all_writes; test_online_storage_failure_rolls_back_trade.

<a id="source-powerplay_bug_fix_report-b26--analytics-misrepresented-budgets-and-squad-balance"></a>
#### B26 — Analytics misrepresented budgets and squad balance

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Efficiency assumed 120 minus purse; average squad ratings were labelled balanced and fallback/zero-price values distorted ratios.

**Expected behavior/fix:** Use actual contracts including retentions, strongest legal rated XII, comparable buys, deterministic ties and metric explanations.

**Affected files:** app/auction-analytics.mjs; app/auction.js.

**Reproduction/regression:** tests/stabilization.mjs: analytics regressions.

<a id="source-powerplay_bug_fix_report-b27--player-of-the-match-differed-between-ui-and-engine"></a>
#### B27 — Player of the Match differed between UI and engine

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Two formulas and name/object-based tallies split all-rounder contributions or merged names.

**Expected behavior/fix:** Use one engine-owned stable-identity function with deterministic ties and existing run/ball/wicket/economy scoring.

**Affected files:** sim/match-awards.mjs; sim/engine.mjs; app/app.js.

**Reproduction/regression:** tests/stabilization.mjs: awards; browser_flows.py::single_player_draft.

<a id="source-powerplay_bug_fix_report-b28--sticky-mobile-controls-targeted-nonexistent-classes"></a>
#### B28 — Sticky mobile controls targeted nonexistent classes

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** CSS selected paddle-controls/bid-controls instead of bidding-controls.

**Expected behavior/fix:** Use actual markup, fixed safe-area controls below modals, content spacing and bounded portrait/landscape layouts.

**Affected files:** app/auction.css.

**Reproduction/regression:** tests/browser_flows.py::stabilization: 320x568, 390x844, 720x1024, 844x390.

<a id="source-powerplay_bug_fix_report-b29--automatic-summary-overwrote-a-manually-opened-scorecard"></a>
#### B29 — Automatic summary overwrote a manually opened scorecard

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The delayed post-match popup was not cancelled by scorecard/analysis actions.

**Expected behavior/fix:** Cancel that pending popup when users open either view.

**Affected files:** app/app.js.

**Reproduction/regression:** tests/browser_flows.py::single_player_draft; initial-failures logs.

<a id="source-powerplay_bug_fix_report-b30--non-host-managers-could-close-a-draft-room"></a>
#### B30 — Non-host managers could close a draft room

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The server close action lacked a host guard.

**Expected behavior/fix:** Authorize host-only room closure and show its button only to the host.

**Affected files:** online_service.py; app/online.js.

**Reproduction/regression:** tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation.

<a id="source-powerplay_bug_fix_report-b31--idle-onlinedisconnected-indicators-could-remain-stale"></a>
#### B31 — Idle online/disconnected indicators could remain stale

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Presence changes did not advance room versions and SSE did not refresh active presence.

**Expected behavior/fix:** Publish auction presence transitions and refresh validated SSE presence on delivery.

**Affected files:** auction_service.py; server.py.

**Reproduction/regression:** tests/test_stabilization.py::test_idle_presence_changes_are_broadcast.

<a id="source-powerplay_bug_fix_report-b32--sse-tokens-appeared-in-access-logs"></a>
#### B32 — SSE tokens appeared in access logs

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Default request logging printed token query strings.

**Expected behavior/fix:** Redact query tokens and finish disconnected SSE handlers cleanly.

**Affected files:** server.py.

**Reproduction/regression:** tests/test_online_http.py; local server logs.

<a id="source-powerplay_bug_fix_report-b33--malformed-input-could-crash-handlers-or-silently-choose-another-team"></a>
#### B33 — Malformed input could crash handlers or silently choose another team

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Untrusted names/actions used string/dict operations without shape validation; occupied joins fell back silently.

**Expected behavior/fix:** Validate shapes, return readable 400/409 errors and explain missing saved player records.

**Affected files:** auction_service.py; online_service.py; auction_catalog.py.

**Reproduction/regression:** tests/test_stabilization.py::test_malformed_actions_and_taken_franchise_reject_safely; test_missing_saved_player_record_returns_clear_error.

<a id="source-powerplay_bug_fix_report-b34--missing-node-produced-unrelated-random-scorecards"></a>
#### B34 — Missing Node produced unrelated random scorecards

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Fallback simulation did not use real engine squads or fixtures.

**Expected behavior/fix:** Return a reversible 503 and document Node 22+ as required instead of inventing results.

**Affected files:** online_service.py; README.md.

**Reproduction/regression:** tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation.

<a id="source-powerplay_bug_fix_report-b35--tests-could-inherit-external-databasessign-in"></a>
#### B35 — Tests could inherit external databases/sign-in

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Some tests imported the server before isolating both stores and inherited DATABASE_URL.

**Expected behavior/fix:** Use disposable paths, disable external credentials and provide one isolated local runner. Back up and remove only the one timestamp-identified room/session created by the initial unsafe baseline; preserve earlier rooms.

**Affected files:** tests; tools/verify_local.py.

**Reproduction/regression:** tests/tools/verify_local.py: complete local matrix.

<a id="source-powerplay_bug_fix_report-b36--legacy-auction-pool-could-not-support-ten-legal-teams"></a>
#### B36 — Legacy Auction pool could not support ten legal teams

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** 75 domestic players could not supply the required 80 domestic XII places.

**Expected behavior/fix:** User explicitly requested complete removal: delete UI/mode/pool/importer support, reject new rooms and retain old saves with retired-format feedback.

**Affected files:** app/auction-data.js; app/auction.js; auction_catalog.py; auction_service.py; tools/import_2026.py.

**Reproduction/regression:** tests/test_stabilization.py::test_removed_legacy_mode_rejects_new_and_preserves_old_rooms; auction-2026.mjs; browser_flows.py::pool_and_sets.

<a id="source-powerplay_bug_fix_report-b37--admin-settings-backend-is-incomplete"></a>
#### B37 — Admin settings backend is incomplete

Severity: **Medium**. Final status: **Incomplete**.

**Original behavior/root cause:** app/admin.js calls absent /api/admin.

**Expected behavior/fix:** No external admin identity/authorization design invented in this local stabilization task.

**Affected files:** app/admin.js; server.py.

**Reproduction/regression:** Source review only.

<a id="source-powerplay_bug_fix_report-b38--account-merge-is-a-placeholder"></a>
#### B38 — Account merge is a placeholder

Severity: **Medium**. Final status: **Incomplete**.

**Original behavior/root cause:** /api/merge returns games:0 and external account binding is not implemented.

**Expected behavior/fix:** Local guest flows tested; external authenticated migration remains incomplete and no sign-in attempted.

**Affected files:** app/auth.js; app/online.js; server.py; online_service.py.

**Reproduction/regression:** Source review only.

<a id="source-powerplay_bug_fix_report-b39--exact-tested-commit-deployment-is-not-proven"></a>
#### B39 — Exact-tested-commit deployment is not proven

Severity: **High**. Final status: **Unverified**.

**Original behavior/root cause:** Deploy hook does not pin the tested SHA and Render independent auto-deploy settings are external.

**Expected behavior/fix:** Add local regressions to CI; do not claim remote workflow/Render settings were verified.

**Affected files:** .github/workflows/checks.yml; render.yaml.

**Reproduction/regression:** Local YAML review only.

<a id="source-powerplay_bug_fix_report-browser-failure-evidence"></a>
#### Browser failure evidence

The expanded full solo draft/season test reproduced the automatic-summary/scorecard race in Chromium and Firefox. Initial failing logs are retained in docs/local-verification/initial-failures/. The test still opens the scorecard immediately; the fix cancels the pending popup. Full local reruns, rather than source inspection alone, establish the final result. Normal cancelled polling connections and deliberate removed-session 401 responses are distinguished from unexpected browser errors.

<a id="source-powerplay_bug_fix_report-remaining-work"></a>
#### Remaining work

Admin authorization/settings persistence and authenticated account merge are incomplete. Actual GitHub/Render deployment and real PostgreSQL behavior are not verified in this local-only task. Legacy is removed rather than expanded, as explicitly requested by the user. Existing retired saves/rooms are preserved with a clear retired-format response, not silently converted.


<a id="source-powerplay_complete_audit"></a>
## Powerplay — Complete Product & Technical Audit

Original source: `POWERPLAY_COMPLETE_AUDIT.md`. Historical/source material retained in this consolidated report.

<a id="source-powerplay_complete_audit-powerplay--complete-product--technical-audit"></a>
### Powerplay — Complete Product & Technical Audit

<a id="source-powerplay_complete_audit-executive-summary"></a>
#### Executive Summary

- **Biggest Problems Currently Affecting Powerplay**:
  1. **Large Initial Payload**: `sim/data.json` (`6,468.8 KB`) and `app/auction-2026.mjs` (`990.6 KB`) total `~7.46 MB` of uncompressed JSON/JS loaded on startup, slowing first-load on mobile networks.
  2. **Ephemeral Render Free-Tier Storage**: `.data/auctions.sqlite3` and `.data/online.sqlite3` reside on ephemeral container disk in `render.yaml` (`plan: free`), meaning active rooms are lost on Render container restarts/redeploys.
  3. **Browser E2E Test Drift**: `tests/browser_flows.py` failed locally on `--pool` (expected `360`, actual `357` after canonical-name deduplication) and `--multiplayer` (did not fill required `#mp-host-name`), leaving the 2-context live browser auction flow unverified end-to-end after the latest UI changes.
  4. **21 Unresolved Abbreviated Player Names & 86 Unrated 2026 Cards**: 21 obscure domestic/legacy IDs in `tools/data/canonical-names.json` remain abbreviated, and 86 of 407 2026 cards have no IPL deliveries in the Cricsheet archive (`overall: null`).
  5. **Local Uncommitted Working Tree vs. Production**: Recent fixes (`powerplay-ovr-v5`, canonical names, base-price fixes, 5-minute lobby countdown, host force-start, RTM removal) exist locally and are not yet deployed to `https://powerplay-62mk.onrender.com/app/`.
- **What Prevents an Excellent Multiplayer Experience**:
  - No host kick/remove-inactive-player control in the Waiting Lobby.
  - No spectator mode or post-auction multiplayer tournament bracket directly linked from the Auction Summary.
  - `alert()` / `prompt()` native browser dialogs are still used in a few error/validation paths (`auc-create-room`, `auc-join-submit`, `auc-copy-link` fallback) instead of consistent themed inline/toast/sheet feedback.
  - Uncommitted local changes mean production still has older bugs until deployed.
- **Half-Baked / Incomplete Features**:
  - `app/admin.js`: Client-side admin overrides (`CONFIG_DATA.settings`) exist as UI scaffolding, but `server.py` returns static empty dicts (`rules: {}, clocks: {}, engine: {}, ratings: {}`) with no persistence endpoint.
  - `POST /api/merge`: Stub endpoint in `server.py` returning `{"games": 0}`.
  - Non-IPL T20 competitions: `rating_model.py` supports only the Cricsheet IPL archive; T20I/BBL/PSL/SMAT data is absent.
- **What Should Be Fixed First**:
  1. Update `tests/browser_flows.py` (`357` pool count, `#mp-host-name` fill, force-start + 5m countdown E2E checks) and verify all 4 Playwright suites pass.
  2. Commit and deploy the verified working tree to GitHub/Render.
  3. Replace native `alert()` calls in `app/auction.js` with inline/toast validation, and add HTTP gzip compression in `server.py` for `sim/data.json` and `app/auction-2026.mjs`.
- **What Should Not Be Changed**:
  - Pure Python `ThreadedTCPServer` + `AuctionService` per-room `threading.Condition` lock architecture (already prevents bid race conditions cleanly).
  - Server-authoritative `ratingSnapshot` freezing and backend rating stripping during `lobby`/`room`.
  - Removal of RTM (cleanly removed across frontend/backend).
  - `powerplay-ovr-v5` dual-context (`season` vs `auction`) rating engine.
- **Ready for Regular Use by Friends?**: **Locally: Nearly ready** (pending E2E update in `tests/browser_flows.py` and `alert()` cleanup). **Production (`onrender.com`): Not yet**, because recent fixes are uncommitted locally and Render free-tier storage is ephemeral.

---

<a id="source-powerplay_complete_audit-confirmed-issues--technical-findings"></a>
#### Confirmed Issues & Technical Findings

<a id="source-powerplay_complete_audit-p0--critical"></a>
##### P0 — Critical
- **P0-1: Uncommitted Local Fixes Not Deployed to Production**
  - **Problem**: `git status` shows 20+ modified files locally; `https://powerplay-62mk.onrender.com/app/` still runs commit `a6f77c9`.
  - **Affected**: All recent fixes (RTM removal, `powerplay-ovr-v5`, canonical names, base prices, 5-minute lobby countdown, host force-start).
  - **Acceptance Criteria**: Clean `git status`, pushed to `main`, Render health check `/api/health` verified.

<a id="source-powerplay_complete_audit-p1--high"></a>
##### P1 — High
- **P1-1: `tests/browser_flows.py` Fails on `--pool` and `--multiplayer`**
  - **Reproduction**: Run `python -B -X utf8 tests/browser_flows.py`.
  - **Actual Behaviour**: `--pool` fails expecting `'360'` (actual `'357'`); `--multiplayer` fails waiting for `Lobby` because `#mp-host-name` is required and left empty.
  - **Root Cause**: Canonical deduplication reduced `mega_2026` pool from `360` to `357`, and `#mp-host-name` was changed from default `"Host"` to required empty input.
  - **Affected Files**: `tests/browser_flows.py` lines 58, 60, 97.
- **P1-2: Ephemeral SQLite Storage on Render Free Tier**
  - **Problem**: `.data/auctions.sqlite3` and `.data/online.sqlite3` are stored on ephemeral container filesystem (`render.yaml` `plan: free`).
  - **Impact**: Server restarts or idle spin-downs wipe active multiplayer rooms.
  - **Recommended Solution**: Documented warning for free tier, or mount persistent disk (paid Render plan) / external Turso/Postgres adapter if permanent persistence is required.
- **P1-3: Uncompressed `~7.46 MB` Static Payload on Load**
  - **Measurements**: `sim/data.json` (`6,468.8 KB`), `app/auction-2026.mjs` (`990.6 KB`), `app/auction-data.js` (`278.3 KB`), `app/auction.js` (`162.9 KB`).
  - **Root Cause**: `server.py` (`SimpleHTTPRequestHandler`) serves raw uncompressed JSON/JS without `gzip` `Content-Encoding`.
  - **Recommended Solution**: Add `gzip` response compression in `server.py` (free, ~75–80% bandwidth reduction) and lazy-load `sim/data.json` historical cards if not on home/players.

<a id="source-powerplay_complete_audit-p2--medium"></a>
##### P2 — Medium
- **P2-1: Native `alert()` Dialogs in Multiplayer Create/Join & Retention Flows** (`app/auction.js` lines 1690, 1770, 1775, 1789, 1882).
- **P2-2: 21 Unresolved Abbreviated Domestic/Legacy Player Identities** (`tools/data/canonical-names.json`: `MA Khote`, `MD Choudhary`, `RA Shaikh`, `SU Parakh`, `DV Malewar`, `T Dahiya`, `M Tiwari`, `RS Ambrish`, `VS Yeligati`, `TP Sudhindra`, `BR Sharath`, etc.).
- **P2-3: 86 Unrated 2026 Cards Due to Missing Non-IPL T20 Archive** (`overall: null`, `ratingProvisional: true`).
- **P2-4: `app/admin.js` Settings Have No Backend Persistence** (`CONFIG_DATA.settings` is static in `server.py`).
- **P2-5: `POST /api/merge` Stub Endpoint** (`server.py` line 196 returns `{"games": 0}`).

<a id="source-powerplay_complete_audit-p3--low"></a>
##### P3 — Low
- **P3-1: Minor Naming/UX Polish**: Add inline validation messages instead of `alert()`, add `Kick/Remove` host action in `mp-lobby`, and add post-auction multiplayer tournament launch directly from `summary` for all human managers.

<a id="source-powerplay_e2e_test_report"></a>
## Powerplay local end-to-end test report

Original source: `POWERPLAY_E2E_TEST_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-powerplay_e2e_test_report-powerplay-local-end-to-end-test-report"></a>
### Powerplay local end-to-end test report

Later work: see [the parallel simulation correction](#source-docs-local-verification-parallel_simulation_fix) for current test evidence and limitations. The all-pass figures below describe the earlier audit.

Report finalized: **2026-12-03**, Asia/Calcutta. Environment: Windows, Python 3.12.10, Node v22.23.4, Playwright 1.65.1. Local browser binaries: **Chromium 159.0.8154.6**, **Firefox 159.0**, **WebKit 27.2**.

All browser journeys use localhost on disposable ports with temporary SQLite room/session databases. The local runner disables external database and sign-in configuration. No Render sign-in, deployment, production request or external account operation was performed.

<a id="source-powerplay_e2e_test_report-actual-recorded-results"></a>
#### Actual recorded results

20 passed / 0 failed command groups; 0 intentionally skipped executed groups; 92 Python unittest cases. Browser and Node suites use journey/assertion counts, not Python-style case counts.

| Check | Exit | Seconds | Python cases | Log |
| --- | --- | --- | --- | --- |
| auction_2026_server.py |  | 6.225 | 40 | docs/local-verification/auction_2026_server.py.log |
| test_auction_http.py |  | 3.549 | 4 | docs/local-verification/test_auction_http.py.log |
| test_online_http.py |  | 1.409 | 1 | docs/local-verification/test_online_http.py.log |
| test_online_service.py |  | 1.774 | 4 | docs/local-verification/test_online_service.py.log |
| test_ratings.py |  | 0.427 | 17 | docs/local-verification/test_ratings.py.log |
| test_card_stats.py |  | 0.119 | 2 | docs/local-verification/test_card_stats.py.log |
| test_stabilization.py |  | 83.031 | 24 | docs/local-verification/test_stabilization.py.log |
| rating-audit |  | 0.335 | assertions/journeys | docs/local-verification/rating-audit.log |
| auction-2026.mjs |  | 2.333 | assertions/journeys | docs/local-verification/auction-2026.mjs.log |
| auction-sets.mjs |  | 0.425 | assertions/journeys | docs/local-verification/auction-sets.mjs.log |
| card-stats.mjs |  | 0.192 | assertions/journeys | docs/local-verification/card-stats.mjs.log |
| franchise-theme.mjs |  | 0.066 | assertions/journeys | docs/local-verification/franchise-theme.mjs.log |
| simulation.mjs |  | 0.66 | assertions/journeys | docs/local-verification/simulation.mjs.log |
| season-statistics.mjs |  | 0.172 | assertions/journeys | docs/local-verification/season-statistics.mjs.log |
| solo-save.mjs |  | 0.077 | assertions/journeys | docs/local-verification/solo-save.mjs.log |
| simulation-calibration.mjs |  | 0.707 | assertions/journeys | docs/local-verification/simulation-calibration.mjs.log |
| stabilization.mjs |  | 1.424 | assertions/journeys | docs/local-verification/stabilization.mjs.log |
| browser-chromium |  | 117.066 | assertions/journeys | docs/local-verification/browser-chromium.log |
| browser-firefox |  | 199.471 | assertions/journeys | docs/local-verification/browser-firefox.log |
| browser-webkit |  | 141.541 | assertions/journeys | docs/local-verification/browser-webkit.log |


The Python case total is not combined with Node assertions, simulated matches or browser journeys. The three browser command groups each execute six complete journey groups below. Exact outputs are retained in the linked logs and results.json.

<a id="source-powerplay_e2e_test_report-browser-journey-inventory"></a>
#### Browser journey inventory

1. **Solo auction/career:** comparison, shortlist, planner, completed auction, legal tournament, results/statistics, mobile table layout and next franchise season.
2. **Complete solo draft:** twelve legal historical picks, playing squad, match playback/skip, scorecard and Player of Match, league/playoffs/champion and saved-season restoration.
3. **Player pool/modes:** exact deduplicated count, search/empty/reset states, set filter, mobile width and removal of Legacy mode. A seeded old-format save shows retired feedback without silent conversion, and selectors contain only the three supported modes.
4. **Two-manager live auction:** create/join/ready, host-only controls, lot progression, bids, pause, refresh, private history, summary and squad completion.
5. **Draft multiplayer/reference:** account/profile modal, player/reference squads, full two-manager 24-pick draft, series simulation, rematch and records.
6. **Stabilization journey:** three independent managers, 45 Cr/6-overseas human-only rules, rename, escaped and long chat, follow versus old-reading scroll, one reaction per click, unready force-start, private watchlists, mobile fixed controls/modals, kick/revocation, completed auction, authenticated host/guest league entry, proposed/accepted trade, ready/unlock, final results and refresh.

Desktop viewport: **1280×900**. Auction viewport assertions: **320×568, 390×844, 720×1024, 844×390**. The actual mobile screenshot is docs/local-verification/mobile-auction.png. This is viewport emulation, not physical-device certification.

Browser monitoring rejects unexpected console/network failures and server 5xx responses. Deliberate unauthorized responses after removal, favicon requests and normal cancelled polling requests are distinguished from unhandled errors. Each command's log reports the observed result.

<a id="source-powerplay_e2e_test_report-regressionfailure-evidence"></a>
#### Regression/failure evidence

The added solo draft/season journey reproduced a real automatic-summary/scorecard race in Chromium and Firefox: the scheduled popup replaced a manually opened scorecard before the close click. Initial failing logs are retained under docs/local-verification/initial-failures/. The correction cancels the pending popup; the test still opens the scorecard immediately. The retired-save browser check additionally caught a route handler resetting retired state to the hub; the route is corrected. The draft test waits for the visible pack-deal reels to stop before selecting, preserving the twelve-pick assertions rather than racing an unfinished animation. No assertion was removed or weakened to hide this problem.

Initial loopback failures were Windows sandbox restrictions; the local HTTP/browser suites were rerun with local network access. An early WebKit test race was corrected by waiting for the authoritative pause response before the next test click. Actual application defects found afterward were fixed at their responsible layer.

<a id="source-powerplay_e2e_test_report-automated-integrationsimulation-coverage"></a>
#### Automated integration/simulation coverage

- Supported creation presets: **36 combinations**, **25 accepted / 11 explicitly rejected**. The earlier 48-combination result included Legacy before its requested removal. Every full auction/browser/preset permutation was not run.
- Human-only rooms and completed auction-to-league seasons for **2–10 managers**.
- **27 seeded seasons** across 2–10 teams, including byes, equal fixture counts, legal opponents, final results and deterministic restoration.
- Three complete seeded AI auctions sampling 45/80/150 Cr and 6/8/10 caps, with purse, squad size, overseas, uniqueness and legal-XII assertions.
- **300 match invariants** and **820 calibration matches** against **164** local reference fixtures.
- Rating/card audit: **3,859 cards / 3,561 unique player-seasons**. Eight manual local benchmark entries are recorded in rating-benchmarks.json.
- Concurrent opening bids, revoked waiting polls, conflicting trade acceptance, duplicate league creation, ownership validation, SQLite failed-write rollback and service reconstruction.

<a id="source-powerplay_e2e_test_report-not-executed--not-claimed"></a>
#### Not executed / not claimed

Real PostgreSQL integration; actual GitHub Actions or Render behavior; authenticated admin/account-merge workflows; physical mobile keyboards, audio or screen readers; every slow-network interruption; full real five-minute lobby expiry and every host-loss browser timing; long-duration production-scale load. These are not counted as passing simply because source or SQLite tests exist.

<a id="source-powerplay_e2e_test_report-reproduction"></a>
#### Reproduction

Install Playwright and its Chromium/Firefox/WebKit binaries; ensure Node 22+ is on PATH. Run:

    python -B -X utf8 tools/verify_local.py

Focused browser flags are --solo, --draft, --pool, --multiplayer, --online and --stability. POWERPLAY_BROWSER selects chromium, firefox or webkit. All test room/session data is temporary. The source-discovered control list is docs/local-verification/action-inventory.csv; individual exhaustive testing of every control is not implied by a source inventory.

<a id="source-powerplay_full_verification_report"></a>
## Powerplay full local verification report

Original source: `POWERPLAY_FULL_VERIFICATION_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-powerplay_full_verification_report-powerplay-full-local-verification-report"></a>
### Powerplay full local verification report

Later work: the parallel simulation defect and a remaining timed-summary popup race were reproduced and corrected. See [the simulation correction and current evidence](#source-docs-local-verification-parallel_simulation_fix). The counts below describe the earlier audit; the separate intermittent auction-invite startup timeout remains unresolved.

Report finalized: **2026-12-03**, Asia/Calcutta. The supplied prompt, PROJECT_CONTEXT.md, earlier reports, recent commits through 40a1d22 and the starting uncommitted auction fix were reviewed. Current local source is authoritative. No Render sign-in, production comparison, deployment, push or external account operation was performed.

<a id="source-powerplay_full_verification_report-inventory-and-actual-evidence"></a>
#### Inventory and actual evidence

110 grouped feature capabilities, 39 separately tracked regression/findings rows, and 176 source-discovered action handlers. These categories overlap and are not added together as distinct product features.

20/20 recorded local command groups pass; 92 Python unittest cases are recorded. Node assertions and browser journeys are reported separately rather than added to that case count.

The machine-readable matrix is POWERPLAY_FEATURE_HEALTH_MATRIX.csv. The source control inventory is docs/local-verification/action-inventory.csv. Exact commands, exit codes, durations and logs are in docs/local-verification/results.json. A source-inventoried control is not automatically counted as browser tested.

The local browser harness uses independent contexts and disposable SQLite databases in Chromium, Firefox and WebKit. It covers solo auction/career; a complete twelve-pick historical solo draft and season; pool/sets; live auction reconnect; a complete two-manager draft/series; and the custom human-only auction → removal → shared trade → league → final results → refresh journey. It now monitors console/network errors and unexpected server 5xx responses.

The final supported preset matrix has **36** combinations: three 2026 formats × four purse presets × three overseas caps. **25** room configurations are accepted and **11** explicitly rejected because the supplied retained contracts cannot satisfy the chosen purse/overseas restrictions. This is creation/rule validation, not 36 complete browser auctions. The earlier four-format 48-combination audit preceded the user's explicit removal of Legacy Auction.

Automated tests cover human-only manager counts **2–10**, completed auction-to-league seasons at every count **2–10**, **27 seeded seasons** across 2–10 teams, **300 match invariants**, and **820 calibration matches** against **164** local reference matches. Three complete seeded AI auctions sample ₹45/80/150 Cr and 6/8/10 overseas limits. These do not prove every seed/preset/mode permutation.

The rating audit checks **3,859 cards / 3,561 unique player-seasons** with zero generated-data audit errors. Eight benchmark cards were inspected locally; Kohli 2016 has **973 runs / 99 OVR**. The canonical-name registry still flags **21 unresolved identities**. There was no external research or invented identity/rating adjustment. Missing non-IPL evidence remains missing, rather than fabricated.

<a id="source-powerplay_full_verification_report-corrections-and-completed-workflows"></a>
#### Corrections and completed workflows

The findings ledger contains **35 corrected bug groups**, **one explicit user-requested format removal**, **two pre-existing incomplete features**, and **one unverified deployment risk**. Principal corrections include:

- Server-authoritative, authenticated and idempotent auction-to-league transfer using actual franchises, contracts, managers and frozen rating values.
- Odd-team fixtures, byes, legal small-league finals/playoffs and independent season snapshots.
- Exact purse deductions, supported overseas caps, safe preset rejection and ordered return of unjoined franchises' retained players.
- Safe kick/revocation, frozen human control, preserved leading bids, spectator host exclusion, presence updates and post-wait authorization.
- Nested rating redaction, private room watchlists, delayed/in-flight bid guards, deduplicated countdown cues, chat scroll/history/drafts and spam validation.
- All ten AI profiles applied to canonical set IDs; role-aware purse reserves and legal-XII completion.
- Shared multiplayer trades, cancellation/unlock/conflict expiry, plan cleanup, owned-lineup validation and atomic room/session persistence.
- Actual-contract analytics, one engine-owned Player of the Match function, a scorecard popup-race correction and working mobile bid controls.

The bug report records original behavior, root causes, files, corrected behavior and regression references for each finding. Fixed-and-verified findings refer to the named local checks; the broader feature row may remain partial where additional hardware or permutations were not exercised.

<a id="source-powerplay_full_verification_report-user-requested-legacy-removal"></a>
#### User-requested Legacy removal

Legacy Auction was completely removed from mode selectors, room creation, auction-specific pool exports and the data importer. The user chose removal after the audit found that its 75 domestic players could not provide the 80 domestic places required by ten legal playing XIIs.

The supported modes are now 2026 Retentions, 2026 Mega and 2026 Full Auction. Historical cards remain in the single-player draft/reference database. Existing retired local saves and persisted rooms are retained; the client shows a retired-format message and the server returns a clear 410 instead of silently converting teams or deleting data. New-mode selection is an explicit user action. Removal is tested in Node, server tests and the browser pool/mode journey.

<a id="source-powerplay_full_verification_report-explicit-gameplay-and-persistence-policies"></a>
#### Explicit gameplay and persistence policies

- A removed manager's token is revoked. Their contracts, purse and existing highest bid remain valid. The highest bid is honoured and their human franchise does not become a new automated auction bidder. Ownership/accelerated rounds lock after shared league launch.
- Human-only leagues contain current eligible human managers. AI-enabled leagues preserve actual auction franchises/AI squads; they do not insert unrelated all-time teams. At least two eligible auction managers and a legal XII for each participating franchise are required to launch.
- A league is created once per auction. Only the auction host creates it; each manager enters using their private auction session and online profile session. Ordinary code-only joins cannot steal an auction seat. Managers can select their owned XII, unlock their sheet and trade before everyone is ready.
- Squad overseas caps are 6/8/10; the playing XII cap stays four. Twelve players, a keeper and five proven bowlers form the playable minimum. Eighteen is the existing budget-reserve target, not an enforced final roster minimum.
- Standard 2026 Retentions explicitly preserves supplied official opening purses. Other purse presets deduct actual retained contracts. Impossible choices are rejected before mutations; existing contracts are not silently removed to force a lower cap.
- Odd-team leagues use byes and complete home/away schedules. Even leagues preserve the existing 14-game cap where applicable. Two teams use the existing best-of-five series behavior.
- Full multiplayer simulation requires Node 22+. Its absence returns a reversible 503 rather than unrelated random scorecards.

<a id="source-powerplay_full_verification_report-analytics-and-award-definitions"></a>
#### Analytics and award definitions

Biggest Steal compares a positive-price auction purchase with at least three other same-role purchases within three rating points. Strongest Legal XII replaces the misleading Best Balanced Squad label and reports the strongest fully rated legal XII average. Purse Efficiency is total rated squad points divided by actual contracted spending, including retentions; unrateable squads and zero-cost denominators are excluded. Ties are deterministic. These are descriptive auction metrics, not predictions or guarantees.

Player of the Match uses the same function in the engine and scorecard: batting points = runs + 0.5 × (runs − balls); bowling points = 25 × wickets − 0.7 × (runs conceded − 1.35 × legal balls). Contributions aggregate by stable team/player identity, and the engine's existing 15% winning-side multiplier remains. Exceptional losing-side performances can still win. Inactive/incomplete match inputs do not receive a fabricated award. Existing stored awards on completed older matches remain the displayed source of truth.

<a id="source-powerplay_full_verification_report-remaining-incomplete-and-unverified-work"></a>
#### Remaining incomplete and unverified work

1. **Admin settings:** app/admin.js calls an absent /api/admin endpoint. An authenticated authorization/settings design was not invented as part of local gameplay stabilization.
2. **Account migration:** /api/merge returns a placeholder and external identity binding is incomplete. Local guest play was tested; Google/email sign-in was deliberately not used.
3. **Real PostgreSQL:** no local postgres/initdb/pg_ctl service or test DSN was available. Docker CLI exists but its daemon is unavailable. Atomic adapter code was reviewed/updated, but real PostgreSQL integration and restart behavior are not claimed. DATABASE_URL does not silently fall back to SQLite, and production credentials were not used for tests.
4. **Production/CI:** source YAML was reviewed and regressions added to gameplay checks. Actual GitHub results, Render independent auto-deploy, exact tested SHA deployment and hosting recovery remain outside the explicit local-only scope. The deploy hook does not itself demonstrate tested-commit pinning.
5. **Physical/scale coverage:** headless viewport/engine checks are not physical keyboard, touchscreen, screen-reader or audible-output certification. Every slow-network interruption permutation, large-room load and long-duration soak was not executed.
6. **Data evidence:** 21 unresolved names and missing non-IPL evidence remain disclosed. Automated consistency with local evidence is not independent manual verification of every published historical record.

No completely bug-free or production-ready claim is made. Users can complete the recorded local auction-to-tournament workflows; the limits above remain real.

<a id="source-powerplay_full_verification_report-measured-performance"></a>
#### Measured performance

docs/local-verification/performance.json records one local Windows process: ten SQLite room creations, 100 active-view copy/redaction calls, and raw/gzip asset sizes/timings. These are local microbenchmarks, not browser WAN latency or infrastructure capacity measurements. The dataset remains large; existing gzip behavior is retained and no unrelated loading architecture rewrite was introduced.

<a id="source-powerplay_full_verification_report-how-to-reproduce"></a>
#### How to reproduce

Run python -B -X utf8 tools/verify_local.py with Node 22+ and Playwright Chromium/Firefox/WebKit installed. The runner uses disposable databases, blanks external database/sign-in configuration and never deploys. See POWERPLAY_E2E_TEST_REPORT.md for browser/version/scenario details and POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md for concurrency/recovery evidence.

<a id="source-powerplay_full_verification_report-recent-feature-verification-map"></a>
#### Recent-feature verification map

| Requested feature | Local evidence and remaining boundary |
| --- | --- |
| Host kick | Server authority/revocation and leading-bid tests; browser confirmation/removal journey. |
| Five-second audio cue | Instrumented cue/clock/pause/sale/mute regression; physical audible output unverified. |
| Purse/overseas presets | All 36 remaining format/preset combinations checked; 25 accepted, 11 clear rejections. |
| No-bot/dynamic teams | 2–10 manager service workflows and odd/even complete tournaments; three-context browser case. |
| Chat/reactions/scroll | Browser long/escaped messages, exactly-one reaction and following/older-reading assertions. |
| Watchlist/auto-bid | Independent-context privacy, room persistence/ceiling handling and stale/delayed callback regressions. |
| AI personalities | All ten profiles tested against canonical set IDs and three complete seeded budget/role-invariant auctions. |
| Auction-to-league bridge | Authorized authoritative transfer, idempotency, manager recovery, trade, final and refresh. |
| Analytics | Actual spending, rated legal XII, comparable-purchase, zero-cost/unrated and deterministic tie assertions. |
| Trade windows | Shared browser acceptance; concurrent service conflicts/cancel/unlock/expiry and ownership/purse checks. |
| Player of Match | One shared formula, stable identities, losing-team five-for and actual scorecard journey. |
| Mobile bid controls | Actual fixed panel at portrait/small landscape widths; modal stacking and no horizontal overflow. |
| CI/Render | YAML reviewed and local regressions added; actual remote workflow/deployment deliberately unverified. |

The initial pre-fix HTTP baseline created one test room and unused test session in the local default online database. That exact timestamp-identified artifact was removed after a SQLite backup, preserving all older rooms. Final tests isolate both databases and disable external database/sign-in configuration. No existing user game or production data was deleted.

<a id="source-powerplay_full_verification_report-grouped-feature-status-counts"></a>
#### Grouped feature status counts

| Status | Count |
| --- | --- |
| Blocked by External Dependency | 2 |
| Fixed and Verified | 12 |
| Fully Working and Verified | 49 |
| Incomplete | 2 |
| Partially Working | 39 |
| Unverified | 6 |

<a id="source-powerplay_full_verification_report-complete-verification-matrix"></a>
#### Complete verification matrix

| Feature | Previous Status | Issue Found | Root Cause | Fix Implemented | Automated Test | Browser Test | Final Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Admin settings persistence | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review only | See named journey and limitations in E2E report; not every permutation individually exercised | Incomplete |
| Guest/account identity merge | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review only | See named journey and limitations in E2E report; not every permutation individually exercised | Incomplete |
| Home navigation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Menu navigation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Auction invite deep links | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Draft room invite deep links | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Local guest profile | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Official 2026 squads | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| All-time squads | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Player search and inspection | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Records and recent rooms | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Club name/colours/crest editor | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review; browser modal/reference checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Privacy page and manifest | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review; browser modal/reference checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Loading/error/empty states | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review; browser modal/reference checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Keyboard and modal accessibility | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review; browser modal/reference checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Native sharing and downloads | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review only | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| Physical devices/keyboards/audio | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review only | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| Screen-reader certification | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review only | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| 3859-card rating integrity | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Historical-modern stats reconciliation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Capped/uncapped classifications | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Player-specific base prices | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Canonical sets and marquee assignments | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Player-season uniqueness | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Kohli 2016 benchmark | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Unrated missing-data handling | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Future-data leakage prevention | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Canonical-name completeness | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Eight-card manual benchmark review | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_ratings.py; tests/test_card_stats.py; tests/card-stats.mjs; tools/audit_ratings.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| 2026 Retentions format | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| 2026 Full Auction format | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Franchise selection and themes | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Retention slabs and limits | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Contract release/refund | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Sequential auction sets | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Ongoing/upcoming player pool | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Pool search/filter/reset | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Current player highlight | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Sold/unsold history | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Bid ladder and reserves | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Quick bid | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Pass and cancel auto-bid | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Sale/unsold auto advance | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Skip Player/Set and End Auction | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Squad planner and legal XII | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Solo auction-to-tournament | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Franchise career continuation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Saved solo resume/new/discard | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs; tests/test_auction_http.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Mega 2026 complete format journey | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Accelerated unsold round | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| All supported preset combinations | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Audible countdown and autoplay on devices | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Solo completed-auction trade browser journey | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/auction-2026.mjs | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Private room create/join | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Display-name validation/rename | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Franchise conflicts | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Ready/unready managers | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Host force-start confirmation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Host-only controls | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Server authoritative lot/bid | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Concurrent and stale bids | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Pause/resume | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| 5s/10s clock settings | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Refresh/reconnection | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Saved private rooms | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Independent rooms and sessions | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_auction_http.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Five-minute auto-launch real-time browser wait | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Host migration real network timing | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Spectator-specific complete browser journey | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/auction_2026_server.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| League authorization | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| League ownership/roster/rating transfer | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Idempotent/concurrent league launch | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Human-only participating teams | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Owned playing XII selection | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| League ready/unlock | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Trade propose/accept/reject/cancel/expire | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Concurrent conflicting trades | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Trade purse/contract conservation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Room/profile atomic persistence | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Auction-to-league final results | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| SQLite service restart recovery | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; tests/test_online_service.py; tests/test_auction_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fixed and Verified |
| Complete AI-enabled multi-human browser league | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_stabilization.py; source review | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Twelve-pick historical draft | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Rerolls and legal offers | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Keeper/bowler/overseas XII rules | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Home/away batting order | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Bowling/toss/venue plans | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| League matchdays/table/NRR | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Quick results and full league simulation | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Playoffs/final/champion | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Ball playback/skip | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Season statistics and row toggles | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Saved season and award deduplication | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/simulation.mjs; tests/season-statistics.mjs; tests/solo-save.mjs; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Match explanation/scouting/review | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | app/why.mjs; app/scout.mjs; adjacent browser checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Share squad/match images | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | app/why.mjs; app/scout.mjs; adjacent browser checks | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Head-to-Head | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_online_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Draft turn management | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_online_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Unique physical-player picks | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_online_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| SSE delivery/recovery | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_online_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Recent room and friendship records | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_online_http.py; tests/browser_flows.py | See named journey and limitations in E2E report; not every permutation individually exercised | Fully Working and Verified |
| Mini League independent browser journey | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Full League ten-manager independent draft browser journey | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | tests/test_online_service.py; tests/test_stabilization.py | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Static gzip and initial payload | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review and local measurements | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| CI gameplay command parity | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review and local measurements | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| API route/static-file boundaries | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Source review and local measurements | See named journey and limitations in E2E report; not every permutation individually exercised | Partially Working |
| Real PostgreSQL integration/restart | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | No external services used | See named journey and limitations in E2E report; not every permutation individually exercised | Blocked by External Dependency |
| External Google/email account sign-in | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | No external services used | See named journey and limitations in E2E report; not every permutation individually exercised | Blocked by External Dependency |
| Actual GitHub workflow results | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Not executed in local-only scope | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| Render deployment/auto-deploy/exact commit | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Not executed in local-only scope | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| Long-duration large-room load/soak | Present; not independently verified at audit start | No new issue observed within the cited scope |  |  | Not executed in local-only scope | See named journey and limitations in E2E report; not every permutation individually exercised | Unverified |
| Regression: Forged/unauthorized auction league creation | Source-confirmed defect or incomplete implementation | B01: Forged/unauthorized auction league creation | Client squads and an unrelated online token were trusted. | Authenticate the auction bearer, host, phase and eligible ownership; ignore client franchises. | tests/test_stabilization.py::test_bridge_authorization_completion_idempotence_and_ownership; test_auction_http.py | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Empty league bridge and invalid browser handoff | Source-confirmed defect or incomplete implementation | B02: Empty league bridge and invalid browser handoff | Transferred squads were unused; the client used a nonexistent token key and unsupported route. | Populate authoritative squads, managers, snapshots and rules and enter through the existing online client. | tests/browser_flows.py::stabilization | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Duplicate league rooms on retry | Source-confirmed defect or incomplete implementation | B03: Duplicate league rooms on retry | Each launch allocated another room. | Recover the persisted auctionCode under the service lock and rebind eligible managers to the same room. | tests/test_stabilization.py::test_league_lineup_ownership_lock_and_concurrent_bridge | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Unrelated AI teams padded into auction leagues | Source-confirmed defect or incomplete implementation | B04: Unrelated AI teams padded into auction leagues | Draft league padding ignored the actual auction participants. | Use actual auction teams and preserve the human-only/AI-enabled policy. | tests/test_stabilization.py::test_completed_human_leagues_two_through_ten | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Odd-team leagues could not generate fixtures | Source-confirmed defect or incomplete implementation | B05: Odd-team leagues could not generate fixtures | Circle scheduling required even team counts. | Add byes, distinct-team validation and complete odd-team home/away fixtures. | tests/stabilization.mjs: 27 seeded 2-10-team seasons | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Season snapshots aliased live standings | Source-confirmed defect or incomplete implementation | B06: Season snapshots aliased live standings | state() and restore reused mutable row objects. | Clone exported state and restore inputs. | tests/stabilization.mjs: restored and uninterrupted final states | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Unjoined franchises stranded retained players | Source-confirmed defect or incomplete implementation | B07: Unjoined franchises stranded retained players | No-bot pruning deleted teams without returning their contracts to the pool. | Return retained players before pruning and keep canonical set order. | tests/test_stabilization.py::test_no_bot_pruning_returns_abandoned_retentions_to_pool | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Custom purse settings could mint money | Source-confirmed defect or incomplete implementation | B08: Custom purse settings could mint money | Over-budget contracts were clamped to a positive purse and retention costs were misleading. | Deduct actual contracts, reject impossible budgets/retentions before mutation and explicitly label official replay budgets. | tests/test_stabilization.py::test_presets_validate_every_format_and_conserve_custom_purses | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Overseas caps were inconsistently enforced | Source-confirmed defect or incomplete implementation | B09: Overseas caps were inconsistently enforced | Arbitrary settings were coerced; completion and in-place UI controls assumed eight. | Validate 6/8/10 and use the selected squad cap throughout. Preserve the starting uncommitted bid/sale cap fix. | tests/auction_2026_server.py::test_custom_overseas_limit_applies_to_bids_and_sales | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Kick could turn a human franchise into a bot | Source-confirmed defect or incomplete implementation | B10: Kick could turn a human franchise into a bot | AI control was inferred only from current room members. | Freeze human-controlled franchises, revoke tokens, preserve contracts and honour a leading bid; confirm removal and lock ownership after league launch. | tests/test_stabilization.py::test_kick_leading_bid_preserves_sale_and_never_activates_bot; browser_flows.py::stabilization | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Spectators could inherit host authority | Source-confirmed defect or incomplete implementation | B11: Spectators could inherit host authority | Migration selected any active participant. | Select only active managers. | tests/test_stabilization.py::test_spectator_never_inherits_host | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Revoked/left members could receive waiting updates | Source-confirmed defect or incomplete implementation | B12: Revoked/left members could receive waiting updates | Long-poll/SSE authorization was performed before the wait or only at stream creation. | Revalidate membership after waits and before deliveries and stop removed clients' cues/auto-bids. | tests/test_stabilization.py::test_waiting_poll_rechecks_revoked_session; browser_flows.py::stabilization | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Active auctions leaked nested player ratings | Source-confirmed defect or incomplete implementation | B13: Active auctions leaked nested player ratings | Only pool and unsold entries were stripped; retained/purchased/eligible rosters remained rated. | Recursively strip active views and guard auction-specific local rating displays/rehydration. | tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Retained players lacked frozen snapshots | Source-confirmed defect or incomplete implementation | B14: Retained players lacked frozen snapshots | Snapshots only covered available pool players. | Include retained contracts and transfer snapshot values to leagues. | tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Countdown audio replayed on unrelated updates | Source-confirmed defect or incomplete implementation | B15: Countdown audio replayed on unrelated updates | Each update reset cue tracking and the initial DOM redraw reset remaining seconds. | Track clock identity, initialize remaining seconds correctly, silence pause/sold/unsold and catch audio resume rejection. | tests/auction-2026.mjs: final-five-second cue regression | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Chat history, reading position and typed drafts were lost | Source-confirmed defect or incomplete implementation | B16: Chat history, reading position and typed drafts were lost | Incremental chat kept twelve entries; full renders discarded scroll and input state. | Render bounded full history, skip unchanged messages and preserve follow/scroll/draft focus across renders. | tests/auction-2026.mjs: chat regression; browser_flows.py::stabilization | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Chat spam lacked a per-manager interval | Source-confirmed defect or incomplete implementation | B17: Chat spam lacked a per-manager interval | Length bounds existed but repeated messages were immediately accepted. | Enforce a 500 ms server interval and 429 response with existing length/room checks. | tests/test_stabilization.py::test_chat_validation_rate_limit_and_isolation | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Private watchlists carried across room identities | Source-confirmed defect or incomplete implementation | B18: Private watchlists carried across room identities | Watchlists/ceilings were global session state and nonfinite/excessive values were accepted. | Persist per private room, clear on new joins, validate finite affordable values and clear removed ceilings. | tests/browser_flows.py::stabilization; auction-2026.mjs | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Queued auto-bids could send stale or duplicate requests | Source-confirmed defect or incomplete implementation | B19: Queued auto-bids could send stale or duplicate requests | Callbacks did not consistently recheck lot/pass state and no client in-flight guard existed. | Recheck lot/phase/pause/pass/ceiling and serialize in-flight bid requests; retain authoritative server validation. | tests/auction-2026.mjs: delayed/paused callbacks; test_auction_http.py: concurrent bids | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: AI personalities missed server/canonical categories | Source-confirmed defect or incomplete implementation | B20: AI personalities missed server/canonical categories | Server profiles were incomplete; old FA/SP/WK/AL category names did not match FA1/UFA1 and similar sets. | Apply all ten profiles, normalize category IDs, resolve marquee roles and add per-slot budgets. | tests/test_stabilization.py::test_all_ten_personalities_apply_to_canonical_set_ids | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: AI auctions could finish without legal XIIs | Source-confirmed defect or incomplete implementation | B21: AI auctions could finish without legal XIIs | Generic reserves did not protect keeper/bowling coverage and natural completion differed from End Auction. | Reserve affordable domestic role coverage and fill affordable legal-XII gaps from unsold players at natural server completion. | tests/test_stabilization.py::test_seeded_ai_auctions_finish_with_legal_purses_and_unique_ownership | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Multiplayer post-auction trades changed only one browser | Source-confirmed defect or incomplete implementation | B22: Multiplayer post-auction trades changed only one browser | The local swap implementation was exposed in multiplayer. | Use the shared authenticated league trade window; constrain and validate the solo swap path. | tests/browser_flows.py::stabilization; test_stabilization.py trade regressions | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Trade lifecycle lacked unlock/cancel/conflict expiry | Source-confirmed defect or incomplete implementation | B23: Trade lifecycle lacked unlock/cancel/conflict expiry | Ready was one-way and competing offers remained pending. | Add unready/cancel, expire conflicting/season-start offers, validate owned XIIs and serialize acceptance. | tests/test_stabilization.py::test_conflicting_trade_atomicity_cancellation_and_unlock | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Trades left stale bowling/away plans | Source-confirmed defect or incomplete implementation | B24: Trades left stale bowling/away plans | Per-opponent plans were not cleared after player ownership changed. | Reset affected away/per-opponent plans, remove generic references and preserve contract/purse ownership. | tests/test_stabilization.py trade regressions | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: League room/results/profile writes could partially commit | Source-confirmed defect or incomplete implementation | B25: League room/results/profile writes could partially commit | Rooms and sessions used separate transactions, including nested result persistence. | Add atomic SQLite/Postgres batches, commit results with the enclosing mutation and restore memory after failures. | tests/test_stabilization.py::test_sqlite_batch_rolls_back_all_writes; test_online_storage_failure_rolls_back_trade | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Analytics misrepresented budgets and squad balance | Source-confirmed defect or incomplete implementation | B26: Analytics misrepresented budgets and squad balance | Efficiency assumed 120 minus purse; average squad ratings were labelled balanced and fallback/zero-price values distorted ratios. | Use actual contracts including retentions, strongest legal rated XII, comparable buys, deterministic ties and metric explanations. | tests/stabilization.mjs: analytics regressions | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Player of the Match differed between UI and engine | Source-confirmed defect or incomplete implementation | B27: Player of the Match differed between UI and engine | Two formulas and name/object-based tallies split all-rounder contributions or merged names. | Use one engine-owned stable-identity function with deterministic ties and existing run/ball/wicket/economy scoring. | tests/stabilization.mjs: awards; browser_flows.py::single_player_draft | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Sticky mobile controls targeted nonexistent classes | Source-confirmed defect or incomplete implementation | B28: Sticky mobile controls targeted nonexistent classes | CSS selected paddle-controls/bid-controls instead of bidding-controls. | Use actual markup, fixed safe-area controls below modals, content spacing and bounded portrait/landscape layouts. | tests/browser_flows.py::stabilization: 320x568, 390x844, 720x1024, 844x390 | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Automatic summary overwrote a manually opened scorecard | Source-confirmed defect or incomplete implementation | B29: Automatic summary overwrote a manually opened scorecard | The delayed post-match popup was not cancelled by scorecard/analysis actions. | Cancel that pending popup when users open either view. | tests/browser_flows.py::single_player_draft; initial-failures logs | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Non-host managers could close a draft room | Source-confirmed defect or incomplete implementation | B30: Non-host managers could close a draft room | The server close action lacked a host guard. | Authorize host-only room closure and show its button only to the host. | tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Idle online/disconnected indicators could remain stale | Source-confirmed defect or incomplete implementation | B31: Idle online/disconnected indicators could remain stale | Presence changes did not advance room versions and SSE did not refresh active presence. | Publish auction presence transitions and refresh validated SSE presence on delivery. | tests/test_stabilization.py::test_idle_presence_changes_are_broadcast | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: SSE tokens appeared in access logs | Source-confirmed defect or incomplete implementation | B32: SSE tokens appeared in access logs | Default request logging printed token query strings. | Redact query tokens and finish disconnected SSE handlers cleanly. | tests/test_online_http.py; local server logs | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Malformed input could crash handlers or silently choose another team | Source-confirmed defect or incomplete implementation | B33: Malformed input could crash handlers or silently choose another team | Untrusted names/actions used string/dict operations without shape validation; occupied joins fell back silently. | Validate shapes, return readable 400/409 errors and explain missing saved player records. | tests/test_stabilization.py::test_malformed_actions_and_taken_franchise_reject_safely; test_missing_saved_player_record_returns_clear_error | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Missing Node produced unrelated random scorecards | Source-confirmed defect or incomplete implementation | B34: Missing Node produced unrelated random scorecards | Fallback simulation did not use real engine squads or fixtures. | Return a reversible 503 and document Node 22+ as required instead of inventing results. | tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Tests could inherit external databases/sign-in | Source-confirmed defect or incomplete implementation | B35: Tests could inherit external databases/sign-in | Some tests imported the server before isolating both stores and inherited DATABASE_URL. | Use disposable paths, disable external credentials and provide one isolated local runner. Back up and remove only the one timestamp-identified room/session created by the initial unsafe baseline; preserve earlier rooms. | tests/tools/verify_local.py: complete local matrix | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Legacy Auction pool could not support ten legal teams | Source-confirmed defect or incomplete implementation | B36: Legacy Auction pool could not support ten legal teams | 75 domestic players could not supply the required 80 domestic XII places. | User explicitly requested complete removal: delete UI/mode/pool/importer support, reject new rooms and retain old saves with retired-format feedback. | tests/test_stabilization.py::test_removed_legacy_mode_rejects_new_and_preserves_old_rooms; auction-2026.mjs; browser_flows.py::pool_and_sets | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Fixed and Verified |
| Regression: Admin settings backend is incomplete | Source-confirmed defect or incomplete implementation | B37: Admin settings backend is incomplete | app/admin.js calls absent /api/admin. | No external admin identity/authorization design invented in this local stabilization task. | Source review only | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Incomplete |
| Regression: Account merge is a placeholder | Source-confirmed defect or incomplete implementation | B38: Account merge is a placeholder | /api/merge returns games:0 and external account binding is not implemented. | Local guest flows tested; external authenticated migration remains incomplete and no sign-in attempted. | Source review only | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Incomplete |
| Regression: Exact-tested-commit deployment is not proven | Source-confirmed defect or incomplete implementation | B39: Exact-tested-commit deployment is not proven | Deploy hook does not pin the tested SHA and Render independent auto-deploy settings are external. | Add local regressions to CI; do not claim remote workflow/Render settings were verified. | Local YAML review only | Related journeys in tests/browser_flows.py; exact coverage in E2E report | Unverified |

<a id="source-powerplay_multiplayer_stability_report"></a>
## Powerplay multiplayer stability report

Original source: `POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-powerplay_multiplayer_stability_report-powerplay-multiplayer-stability-report"></a>
### Powerplay multiplayer stability report

Later correction: shared `next` requests could advance multiple matchdays and replace slower phones' playback. See [the parallel simulation fix](#source-docs-local-verification-parallel_simulation_fix) for the persisted per-manager progress model and regression evidence. Earlier checks below did not cover that concurrency failure.

Report finalized: **2026-12-03**. Scope: local servers and disposable SQLite rooms only. No production participants, sign-in or deployment.

<a id="source-powerplay_multiplayer_stability_report-authority-bidding-and-synchronization"></a>
#### Authority, bidding and synchronization

Auction mutations retain per-room Condition/RLock serialization and durable persistence before a success response. The three-client concurrent opening-bid test produces exactly one successful bid and two 409 conflicts. Stale lot, purse/reserve, squad, overseas and unauthorized requests remain server validated. Client version checks, in-flight guards and delayed callback rechecks prevent old responses or queued auto-bids from applying to another room/lot. Private ceilings/tokens do not enter public room views, and nested active-auction ratings are stripped.

Long polls revalidate authorization after waiting. SSE revalidates membership before delivery, refreshes active presence and redacts query tokens from logs. Presence-only auction transitions now advance the version so disconnected badges can update without a bid.

<a id="source-powerplay_multiplayer_stability_report-lobby-kick-and-reconnection-results"></a>
#### Lobby, kick and reconnection results

Server/fake-clock tests cover the five-minute deadline, forced launch, names/readiness, host migration and spectator exclusion. Browser tests cover the visible countdown, unready-manager confirmation, rename, refresh/resume and removal notification. A full real five-minute browser wait and every host-loss network timing were not repeated.

Removal revokes the token while preserving contracts, purse and any leading bid. That bid is honoured. A removed human franchise does not become an auction bot, and a spectator cannot inherit host authority. A human-only league includes eligible current managers; AI-enabled leagues preserve actual auction franchises and squads. After league creation, auction ownership and accelerated rounds are locked.

<a id="source-powerplay_multiplayer_stability_report-dynamic-counts-and-rules"></a>
#### Dynamic counts and rules

Human-only rooms are checked with **2–10 managers**. Pruning returns unjoined franchises' retained players to the ordered pool. Completed auction-to-league seasons finish at every count 2–10. Odd counts use byes with no self/nonexistent opponents; small finals and larger playoffs complete. Two teams use the existing best-of-five series. No unrelated all-time team padding occurs in auction leagues.

The final supported creation matrix is **36 combinations: 25 accepted / 11 rejected clearly**. Retained contracts that cannot fit a selected purse/overseas cap are not silently rewritten. Standard Retentions uses the supplied official opening purses explicitly; nonstandard caps deduct actual contracts. Squad caps are 6/8/10; playing XIIs remain capped at four overseas.

All ten AI profiles now recognize canonical set categories, and role reserves protect affordable domestic keeper/bowling coverage. Three seeded complete auctions assert purse/size/overseas/uniqueness/legal-XII invariants. This is targeted evidence, not a proof over every seed and preset. AI uses player quality from the local dataset and never another manager's private ceiling.

<a id="source-powerplay_multiplayer_stability_report-complete-shared-workflow"></a>
#### Complete shared workflow

Independent browser contexts complete custom room creation → join/rename/chat/watchlist → force-start → kick → auction completion → host league launch → guest entry → proposed/accepted trade → ready/unlock → final results → refresh. The bridge ignores supplied client squads and transfers server-owned rosters, manager/franchise ownership, rules and frozen rating values. Repeated/concurrent launch returns the same persisted room. Code-only joins cannot take an auction seat; private auction credentials authorize manager recovery.

Trades validate ownership/recipient authority, both resulting XIIs, purse and overseas squad caps. Concurrent conflicting acceptance yields one successful exchange and an expired/rejected competing offer without duplicated players. Cancel, reject, expire and unlock states persist. Traded-away players are removed from plans; valid owned bench/lineup selections can be submitted before readiness. Pending offers expire when the season starts.

<a id="source-powerplay_multiplayer_stability_report-persistence-and-failures"></a>
#### Persistence and failures

SQLite service reconstruction proves private auction sessions, league seats, season progress and completed records survive local restarts. Browser refresh independently recovers active auctions and completed leagues. Injected failures prove auction/online rollback; a SQLite trigger demonstrates that room and session batch writes roll back together. Result recording is idempotent and saved with the enclosing mutation.

PostgreSQL adapters now use atomic room/session batches, but **no real local PostgreSQL server or test DSN was available**. Docker CLI is installed but its daemon is unavailable. Real PostgreSQL transaction/network/restart behavior is not claimed. DATABASE_URL does not silently fall back to SQLite, and no production credentials/data were used for tests.

Node 22+ is required for full multiplayer simulation. If unavailable, the service returns a reversible 503 rather than random unrelated scores.

<a id="source-powerplay_multiplayer_stability_report-remaining-limits"></a>
#### Remaining limits

- Legacy Auction was removed at the user's explicit request. Historical draft/reference cards remain; retired saves/rooms are preserved with clear feedback.
- At least two eligible human managers and legal participating XIIs are required to launch a shared league.
- Complete AI-enabled multi-human browser league permutations, sustained large-room load, physical mobile network/keyboard/audio behavior and production multi-process/deployment recovery were not exhaustively tested.
- External admin/account-merge functionality remains incomplete; it is separate from the verified local guest workflows.

Evidence: tests/test_stabilization.py, tests/auction_2026_server.py, tests/test_auction_http.py, tests/test_online_service.py, tests/test_online_http.py, tests/auction-2026.mjs, tests/stabilization.mjs, tests/browser_flows.py and docs/local-verification/results.json/logs.

<a id="source-project_context"></a>
## Powerplay · Project Context & Technical Reference

Original source: `PROJECT_CONTEXT.md`. Historical/source material retained in this consolidated report.

<a id="source-project_context-powerplay--project-context--technical-reference"></a>
### Powerplay · Project Context & Technical Reference

> **Purpose**: Self-contained technical reference for **Powerplay** (IPL Mega Auction & Franchise Cricket Simulator) so an AI assistant (e.g., ChatGPT) can understand the exact architecture, features, data models, APIs, rating engine, multiplayer flows, and known limitations without direct repository access.

---

> Local stabilization update (2026-12-02): Legacy Auction was removed at the user’s request. Historical cards remain in the draft/reference database. See the POWERPLAY_*_VERIFICATION / BUG_FIX / E2E reports for the current local evidence and remaining external limitations.

<a id="source-project_context-1-project-overview"></a>
#### 1. Project Overview

- **Project Name**: **Powerplay** (`Powerplay · IPL Mega Auction & Franchise Cricket`)
- **Deployed URL**: `https://powerplay-62mk.onrender.com/app/`
- **Core Concept**: An unofficial fan-made IPL franchise cricket web application combining:
  1. **IPL Mega Auction** (Solo vs. AI and Real-Time Multiplayer) with 3 auction formats, retention management, sequential set-based bidding, 5s/10s shot clocks, auto-bid ceilings, squad assembly, and tournament simulation.
  2. **Single-Player Draft & Season Mode** (12-player squad draft from historical franchise packs, batting-order/attack planner, 14-match league + playoffs against all-time franchise XIs, ball-by-ball match playback, and career progression).
  3. **Draft / League Multiplayer (`online.js` + `online_service.py`)** supporting Head-to-Head (best-of-5), Mini League (4 teams + final), and Full League (up to 10 teams + playoffs).
  4. **Reference & Scouting Tools**: Official 2026 Squads, All-Time Squads, Player Database (`3,862` cards across `2008–2026`), Compare Players, Records, and Career Cabinet.

<a id="source-project_context-available-auction-game-modes-auction_modes-in-appauction-datajs"></a>
##### Available Auction Game Modes (`AUCTION_MODES` in `app/auction-data.js`)
| Mode Key | Display Name | Retentions | Purse | Pool |
| :--- | :--- | :--- | :--- | :--- |
| `retentions_2026` | IPL 2026 Retentions | Real 2026 contracted squads (release for full refund) | Official remaining purse | `SEASON_2026.pool` (`397` players minus retained) |
| `mega_2026` | 2026 Mega Auction (Max 6) | Up to 6 (max 5 capped at 18/14/11/18/14 Cr, max 2 uncapped at 4 Cr) | `120 - retentionSpend` Cr | Non-retained 2026 players (`~360` players) |
| `full_2026` | 2026 Full Auction | 0 retentions | `₹120.00 Cr` | All 2026 players |

---

<a id="source-project_context-2-technology-stack-and-architecture"></a>
#### 2. Technology Stack and Architecture

- **Frontend**: Pure ES Modules (vanilla HTML/CSS/JS, zero build step):
  - `app/index.html` — Shell, bottom dock navigation, modal `#sheet`, cache-busted module entry (`app.js?v=ovr-v3`).
  - `app/app.js` — Main router, Draft/Season simulator, `playerCard()`, `inspect()`, `playback()`, `screens`.
  - `app/auction.js` — Complete IPL Auction UI & state engine (`createAuction(ctx)`), solo & multiplayer rooms, timers, auto-bid, pool modal, squad builder.
  - `app/auction-data.js` — `AUCTION_SETS`, `DEFAULT_FRANCHISES`, `AUCTION_MODES`, `ALL_PLAYERS_2026` (`223`), bid increment helpers (`getNextBid`, `getQuickBid`, `formatPurse`).
  - `app/auction-2026.mjs` — Generated 2026 dataset (`SEASON_2026`: `397` pool players, `410` 2026 cards, `franchises`, `finalSquads`).
  - `app/auction-sets.mjs` — Canonical set definitions (`AUCTION_SET_DEFINITIONS`), `setId()`, `setCards()`, `preparePool()`, `setProgress()`.
  - `app/auction-features.mjs` — Compare players, Squad Planner, Shortlist, Career tools.
  - `app/online.js` — Draft/League multiplayer client (SSE + REST).
  - `app/franchise-theme.mjs`, `app/franchise-tools.mjs`, `app/rules.mjs`, `app/auth.js`, `app/style.css`, `app/auction.css`, `app/clubhouse.css`.
- **Backend**: Pure Python 3.12 standard library (`server.py` using `ThreadedTCPServer` + `SimpleHTTPRequestHandler`):
  - `auction_service.py` — Authoritative multiplayer auction engine with SQLite persistence (`RoomStore`), SHA-256 hashed bearer tokens, server-owned bid clock thread (`tick()` every `0.25s`), AI bidding (`_ai()`), frozen `ratingSnapshot`, and backend rating stripping.
  - `auction_catalog.py` — Canonical server-side setup (`Catalog.setup()`) and squad completion (`Catalog.completion()`).
  - `auction_sets.py` — Python mirror of `app/auction-sets.mjs` (`SETS`, `ORDER`, `set_id()`, `prepare_pool()`).
  - `online_service.py` — Draft/League multiplayer backend with SQLite persistence and SSE streaming (`/api/rooms/<code>/events`), using `tools/online_sim.mjs` (Node is required). Shared matchday results are cached in `seasonSteps`; each manager's persisted `seasonStep` controls their own season view. `next` requires `expectedStep`; stale retries are idempotent. SSE never initiates or replaces client playback, and socket writes occur outside the room lock.
- **Database & Storage**:
  - Server: SQLite WAL databases in `.data/auctions.sqlite3` and `.data/online.sqlite3`.
  - Client: `localStorage` (`powerplay_auction_v9` for auction state, `powerplay-private-rooms-v1` for saved multiplayer room tokens/codes).
- **Hosting & Deployment**:
  - `render.yaml`: Render Web Service (`env: python`, `startCommand: "python server.py"`, `PORT=10000`).
  - `Dockerfile`: `python:3.12-slim` running `python server.py`.

---

<a id="source-project_context-3-website-pages-and-user-interface"></a>
#### 3. Website Pages and User Interface

<a id="source-project_context-top-level-navigation-dock-in-appindexhtml"></a>
##### Top-Level Navigation (`.dock` in `app/index.html`)
- **Home** (`data-action="home"`) — Hero, CTA buttons (`IPL Mega Auction`, `Single Player`, `Multiplayer`), `Set up your club`, `Resume single player`, `All ten 2026 squads`, `The best there has been`, `How it works`.
- **Single player** (`data-action="to-draft"`) — 12-pick historical franchise pack draft, Squad & Playing XI planner, 14-match season vs. All-Time XIs (`sim/data.json` `teams`).
- **IPL Auction** (`data-action="auction"`) — Opens the Auction Hub (`screens.hub()`).
- **Multiplayer** (`data-action="o-open"`) — Opens Draft/League multiplayer (`online.js`).
- **Records** (`data-action="records"`) — Cabinet, trophies, career stats.
- **Players** (`data-action="go" data-s="players"`) — Searchable `3,862`-card player browser with role/style filters.

<a id="source-project_context-ipl-auction-screens-screens-in-appauctionjs"></a>
##### IPL Auction Screens (`screens` in `app/auction.js`)
1. **Hub (`hub`)**: Format badge, `Play with Friends` (`auc-multiplayer-hub`), `Switch Mode` (`auc-mode-screen`), `Enter Auction Room` (`auc-start-room`), `Manage retained squad` / `Choose Retentions` (`auc-choose-retentions`), `Player Pool` (`auc-view-pool`), `View Squad` (`auc-squad-view`), `Reset` (`auc-reset`), Bid Clock (`10 Seconds (Standard)` / `5 Seconds (Blitz)`), and 10 Franchise selection cards.
2. **Mode Selector (`mode`)**: 3 cards for `retentions_2026`, `mega_2026`, `full_2026`.
3. **Multiplayer Hub (`mp-hub`)**: `Create Auction Room` (name, franchise picker, 10s/5s timer) and `Join Friend's Room` (`Enter Room Code`).
4. **Multiplayer Lobby (`mp-lobby`)**: Room code, `Copy Invite Link`, `Leave`, human/AI lineup banner, `10 IPL Franchises (Human vs AI)` picker, `Choose Retentions`, `Set Ready` / `✓ Ready`, host `Bid Clock` toggle, `Launch Live Auction`, and `Room Live Chat`.
5. **Live Auction Room (`room`)**:
   - `#auc-set-progress`: `Set X/Y · <Set Name>` and resolved/sold/unsold/remaining counts.
   - Podium Header: `Mallika Sagar · Auctioneer`, `Lot #N of M · <Set Name>`, shot-clock pill (`#auc-bid-timer-pill`), host controls (`auc-toggle-bid-timer`, `Skip Player`, `⏩ Skip Set`, `🏁 End Auction`), `View Player Pool` (`auc-view-pool`), Sound toggle, `Franchises Status` (`auc-view-franchises`), Exit.
   - `BID SHOT CLOCK` progress bar (`#auc-bid-timer-bar`).
   - Current High Bid & Leading Franchise display.
   - Player Spotlight Card: `playerCard(c, { hideRating: true })` (shows `?` instead of OVR and hides tier colors), `Scouted Talent · Rating Hidden` badge, `Base Price`, `Auction Set`, `Role`, `Playstyle`, `Category`.
   - Bidding Controls: `RAISE PADDLE · ₹X.XX Cr`, quick-increment buttons (`+0.20`, `+0.50`, `+1.00`), `Pass`, and `Auto-Bid Ceiling` (`+₹2 Cr`, `+₹5 Cr`, `Max ₹10 Cr`, `Max ₹15 Cr`, custom input).
   - Sidebar: `Auction Live Feed` (`#auc-feed-list`), `Room Chat` (multiplayer), and User Status Card (Purse Remaining, Squad Count `/ 25`, Overseas Count `/ 8`).
6. **Player Pool Modal (`auc-view-pool`)**:
   - Shows **Ongoing Set** (highlighted with progress bar) followed by **Upcoming Sets** in sequential order.
   - Completed sets are excluded from the remaining pool list.
   - Current player highlighted with `.is-current` and status `Currently in Auction`.
   - **No numeric ratings (`OVR`) or `View card` (`inspect`) buttons** are rendered in the pool.
7. **Squad & Summary (`squad`, `summary`)**: Assembled squad, Playing XI builder, `Play IPL Tournament` (`auc-play-tournament`).

---

<a id="source-project_context-4-complete-user-journey"></a>
#### 4. Complete User Journey

- **Solo Auction**: Home -> `IPL Mega Auction` -> Choose franchise & format (`Switch Mode`) -> Optionally customize retentions -> `Enter Auction Room` -> Bid / Quick Bid / Auto-Bid / Pass as AI teams counter-bid -> Lots resolve as Sold (`gavelCount = 3`) or Unsold (`gavelCount = -1`) and auto-advance after `2.5s` -> Sets progress sequentially from `M1` -> `summary`/`squad` -> `Play IPL Tournament`.
- **Multiplayer Auction**: Home -> `IPL Mega Auction` -> `Play with Friends` -> Host creates room (gets 6-char code + `#auction-room=CODE` invite link) -> Friends join and pick franchises -> All non-host managers click `Set Ready` -> Host clicks `Launch Live Auction` -> Server-authoritative clock drives bidding, AI bots for unclaimed franchises, and `2.5s` lot transitions -> On completion (`summary`/`squad`), ratings are revealed and players can launch a tournament.

---

<a id="source-project_context-5-auction-engine"></a>
#### 5. Auction Engine

- **Set Progression (`AUCTION_SET_DEFINITIONS` in `app/auction-sets.mjs`)**:
  `M1` (Marquee Set 1) -> `M2` (Marquee Set 2) -> `BA1` (Capped Batters) -> `WK1` (Capped Wicketkeepers) -> `AL1` (Capped All-Rounders) -> `FA1` (Capped Fast Bowlers) -> `SP1` (Capped Spinners) -> `UBA1` -> `UWK1` -> `UAL1` -> `UFA1` -> `USP1` -> `ACC` (Accelerated) -> `OTHER`.
  - Both `preparePool()` (JS) and `prepare_pool()` (Python) sort pending players by `AUCTION_SET_DEFINITIONS` index.
  - `randomizeFirstLot()` / `randomizeNextLot()` (solo) and `AuctionService._next()` (multiplayer) draw randomly **strictly within the current/next set** without jumping across sets.
- **Bidding Increments (`getNextBid` / `AuctionService.next_bid`)**:
  - `< ₹1.00 Cr`: `+₹0.05 Cr`
  - `₹1.00–1.99 Cr`: `+₹0.10 Cr`
  - `₹2.00–4.99 Cr`: `+₹0.20 Cr`
  - `>= ₹5.00 Cr`: `+₹0.50 Cr`
- **Budget & Squad Rules**:
  - Max squad size: `25`; Max overseas: `8`; Minimum playing squad: `18` (enforced via `reserve = max(0, 18 - len(squad) - 1) * 0.30` Cr).
  - On `end-auction`, `Catalog.completion()` / `completeSquads()` fills incomplete squads up to a legal 12-player XI (at least 1 WK, 5 bowlers, max 4 overseas) using affordable available players at base price.
- **RTM Status**: **Completely removed** from frontend, backend, state, timers, CSS, and tests. Winning valid bids resolve directly to the highest bidder.

---

<a id="source-project_context-6-player-database-and-data-sources"></a>
#### 6. Player Database and Data Sources

- **Datasets**:
  - `tools/data/cricsheet-card-stats.json` — Per `(player_id, season)` batting/bowling stats from Cricsheet IPL ball-by-ball data.
  - `tools/data/rating-evidence.json` — Context-adjusted expected-impact sums (`batN`, `batSum`, `bowlN`, `bowlSum`) and empirical reference distributions (`model.bat.reference`, `model.bowl.reference`).
  - `tools/data/ipl_2026_auction_squads.json` — Official 2026 franchise squads, auction sold/unsold lists, and replacements.
  - `sim/data.json` — `3,452` historical/base cards (`2008–2026`) and `10` franchise All-Time XIs (`teams`).
  - `app/auction-2026.mjs` — `SEASON_2026` (`397` pool players, `410` 2026 cards, `10` franchise starting/final squads).
  - `app/auction-data.js` — `ALL_PLAYERS_2026` (`223` players).
- **Base Price System (`tools/import_2026.py`)**:
  - Resolves base price in priority order: `p['basePriceCr']` -> `base_by_name` (`ALL_PLAYERS_2026` + `auctionSold`/`auctionUnsold`) -> `base_by_id` -> tier fallback (`0.3` Cr if uncapped, `2.0` Cr if capped with `price >= 2.0`, else `1.0` Cr).
  - Current `SEASON_2026.pool` distribution (`397` players): `0.3 Cr` (225), `1.0 Cr` (91), `2.0 Cr` (50), `0.75 Cr` (18), `1.5 Cr` (7), `0.5 Cr` (4), `0.4 Cr` (2).
- **Known Missing Data**: Non-IPL T20 leagues (T20I, BBL, PSL, SMAT) are not in the local Cricsheet archive; `82` of `410` 2026 cards have zero IPL deliveries and remain unrated (`overall: null`, `ratingProvisional: true`).

---

<a id="source-project_context-7-player-rating-system-powerplay-ovr-v4-in-toolsrating_modelpy"></a>
#### 7. Player Rating System (`powerplay-ovr-v4` in `tools/rating_model.py`)

- **Time Decay**: `RECENCY_WEIGHTS = {0: 0.50, 1: 0.25, 2: 0.15, 3: 0.06, 4: 0.04}` (zero future-data leakage).
- **Batting Score (`_score_batting`)**:
  - Bayesian-shrunk rates: `sr = 100 * (w_runs + 60 * 1.32) / (w_balls + 60)`, `avg = (w_runs + 4 * 25.0) / (w_outs + 4)`, `bound_pct = 100 * (w_bounds + 60 * 0.16) / (w_balls + 60)`.
  - `stat_score = 58.0 + avg_pts + sr_pts + bound_pts + vol_pts`.
  - Context-adjusted impact: `shrunk_imp = w_imp / (w_imp_n + 120.0)` mapped via empirical CDF `model.bat.reference` to `[45, 97]`.
  - Blend: `raw_score = 0.60 * imp_score + 0.40 * stat_score`; reliability shrinkage toward `66.0` with `reliability = w_balls / (w_balls + 65.0)`. Clamped to `[40, 98]` (`99` only if `runs_per_season_eq >= 600` and `sr >= 160`).
- **Bowling Score (`_score_bowling`)**:
  - Bayesian-shrunk rates: `econ = 6.0 * (w_conc + 60 * (8.5/6.0)) / (w_balls + 60)`, `bsr = (w_balls + 60) / (w_wkts + 2.6)`.
  - `stat_score = 63.0 + econ_pts + bsr_pts + vol_pts`, blended `60%` impact / `40%` stats, reliability shrinkage toward `66.0`. Clamped to `[40, 98]` (`99` only if `wkts_per_season_eq >= 24` and `econ <= 7.8`).
- **Overall Role Mapping**:
  - `batter` / WK: `overall = bat`
  - `bowler`: `overall = bowl`
  - `all-rounder`: `0.85 * max(bat, bowl) + 0.15 * min(bat, bowl) + bonus` (bonus up to `3.5` only if both `bat_n >= 60` and `bowl_n >= 60`).
- **Rating Security & Reveal Rules**:
  - `AuctionService.create()` freezes `ratingSnapshot` per room.
  - `AuctionService.view()` strips `overall`, `bat`, `bowl`, `ratingInterval`, `ratingConfidence`, `ratingImpact` from `pool` and `unsoldList` and omits `ratingSnapshot` during `lobby` and `room` phases, revealing them only when `phase` becomes `summary` or `squad`.

---

<a id="source-project_context-8-multiplayer-architecture"></a>
#### 8. Multiplayer Architecture

```mermaid
sequenceDiagram
    participant H as Host Client
    participant G as Guest Client(s)
    participant S as server.py / AuctionService
    participant DB as SQLite (.data/auctions.sqlite3)

    H->>S: POST /api/auction/create (mode, team, bidTimer)
    S->>DB: Save room + frozen ratingSnapshot
    S-->>H: code, playerId, sessionToken, view(room)
    G->>S: POST /api/auction/join (code, team, playerName)
    S-->>G: playerId, sessionToken, view(room)
    G->>S: GET /api/auction/poll?code=...&version=V (Long-poll, 15s wait)
    H->>S: POST /api/auction/act (action="start", Bearer token)
    S->>S: Background worker tick() every 0.25s (clock + AI)
    H->>S: POST /api/auction/act (action="bid", lotKey, amount)
    S->>S: Lock r['cond'], validate lotKey, increment, purse reserve
    S->>DB: Commit & notify_all()
    S-->>G: Long-poll returns updated room (version V+1)
```

- **Authorization**: Per-member `sessionToken` (`secrets.token_urlsafe(32)`), stored as SHA-256 hash in `r['_sessions']`. Host-only actions (`start`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `set-bid-timer`, `pause`, `resume-clock`) enforce `p['id'] == r['hostId']`.
- **Concurrency & Anti-Race**: Every room has a `threading.Condition(threading.RLock())` (`r['cond']`). Simultaneous bids check `lotKey == current_lot['key']` and exact `expected` bid; stale bids receive HTTP `409`. Client `onRoomUpdated()` ignores stale/duplicate `room.version <= currentVersion`.
- **Reconnection & Host Recovery**:
  - `localStorage['powerplay-private-rooms-v1']` persists `{code, playerId, sessionToken, team}`. Refreshing calls `auc-resume-room` (`GET /api/auction/room`).
  - `visibilitychange` and `window.focus` re-fetch `/api/auction/room` and restart `startMpLongPoll()`.
  - If the host's `lastSeen` exceeds `35s`, `tick()` automatically transfers `hostId` to an active participant (`lastSeen < 20s`).
- **Draft/League Multiplayer (`online_service.py` + `app/online.js`)**: Separate system using `/api/session`, `/api/profile`, `/api/rooms/*`, and SSE `/api/rooms/<code>/events`.

---

<a id="source-project_context-9-api-and-database-documentation"></a>
#### 9. API and Database Documentation

<a id="source-project_context-ipl-auction-api-serverpy---auctionservice"></a>
##### IPL Auction API (`server.py` -> `AuctionService`)
| Method | Endpoint | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auction/create` | None | Create room (`mode`, `team`, `playerName`, `bidTimer`) |
| `POST` | `/api/auction/join` | None | Join lobby (`code`, `team`, `playerName`) |
| `GET` | `/api/auction/room?code=` | Bearer | Fetch authoritative room snapshot |
| `GET` | `/api/auction/poll?code=&version=` | Bearer | Long-poll (15s timeout) for version > `version` |
| `GET` | `/api/auction/history?code=` | Bearer | Fetch full `_events` list |
| `POST` | `/api/auction/act` | Bearer | Execute action (`chat`, `switch-team`, `ready`, `set-retentions`, `release-player`, `start`, `bid`, `set-bid-timer`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `pause`, `resume-clock`) |

<a id="source-project_context-draftleague--system-api-serverpy---onlineservice"></a>
##### Draft/League & System API (`server.py` -> `OnlineService`)
- `GET /health`, `GET /api/health`, `GET /api/config`
- `POST /api/session`, `POST /api/profile`, `POST /api/rooms`, `POST /api/rooms/mine`
- `POST /api/rooms/<code>/join`, `POST /api/rooms/<code>/act`, `POST /api/rooms/<code>/matches`
- `GET /api/rooms/<code>/events?token=` (SSE)

---

<a id="source-project_context-10-previous-modifications-and-current-project-status"></a>
#### 10. Previous Modifications and Current Project Status

Recent git commits (`a6f77c9`, `3c362b0`, `5930218`, `cc3ec7e`) plus uncommitted working-tree improvements:
- **Removed RTM**: Eliminated all RTM logic, buttons, timers, and eligibility rules.
- **Fixed Set Progression & Pool UI**: Sequential `M1 -> M2 -> BA1 -> ...` order preserved after retention edits; Pool modal shows Ongoing Set + Upcoming Sets, hides completed sets, highlights active player, and hides ratings.
- **Upgraded Rating Engine**: Migrated from `v3` to `powerplay-ovr-v4` (`tools/rating_model.py`) with walk-forward backtesting (`tools/backtest_ratings.py`).
- **Fixed Base Prices & Capped Status**: Fixed `CAPPED_INDIANS` initial-name matching and base-price resolution in `tools/import_2026.py`.
- **Restored Single-Player All-Time XIs**: Rebuilt `sim/data.json` `teams` across `2008–2026`.
- **Hardened Multiplayer**: Added `ratingSnapshot` freezing, backend rating stripping, `room.version <= currentVersion` guard, and multi-client concurrent HTTP tests.

---

<a id="source-project_context-11-known-bugs-and-technical-limitations"></a>
#### 11. Known Bugs and Technical Limitations

- **High / Medium**:
  - *No non-IPL T20 archive*: Players with zero IPL deliveries (e.g., new overseas/domestic signings) have `overall: null` (`ratingProvisional: true`) because T20I/BBL/PSL/SMAT ball-by-ball data is not in `tools/data/`.
  - *SQLite on Render free tier*: `.data/auctions.sqlite3` lives on ephemeral container disk on Render free plans, so rooms do not survive Render container restarts/redeploys.
- **Low**:
  - *Local Playwright E2E*: Playwright is not installed in the local Python environment, so `tests/browser_flows.py` runs only in CI.
  - *Uncommitted working tree*: Recent fixes are in the local working tree and not yet committed/pushed to Render.

---

<a id="source-project_context-12-project-terminology"></a>
#### 12. Project Terminology

- **Lot (`currentLot()`)**: The player currently on the auction podium (`pool[lotIndex]`).
- **Set (`AUCTION_SET_DEFINITIONS`)**: Sequential auction group (`M1`, `M2`, `BA1`, `WK1`, `AL1`, `FA1`, `SP1`, `UBA1`, `UWK1`, `UAL1`, `UFA1`, `USP1`, `ACC`, `OTHER`).
- **Gavel Count (`gavelCount`)**: `0` = bidding active, `3` = sold, `-1` = unsold (`1`/`2` older gavel states).
- **Purse / Reserve**: Remaining franchise budget in Crores (`₹ Cr`); `reserve = max(0, 18 - squad.length - 1) * 0.30` Cr.
- **OVR (`overall`)**: Player's 0–100 (clamped `40–99`) overall ability rating from `powerplay-ovr-v4`.
- **Playing XII**: 11 starters + 1 Impact Player (`buildPlayingXI()` / `bestLineup()`).

---

<a id="source-project_context-13-testing-and-deployment"></a>
#### 13. Testing and Deployment

- **Local Development**: `python server.py` (serves `http://localhost:3000/app/`).
- **Automated Test Suites**:
  - `python -B -X utf8 tools/audit_ratings.py` — Audits all `3,862` cards against `powerplay-ovr-v4`.
  - `python -B -X utf8 tests/test_ratings.py` — 17 unit/regression/backtest tests.
  - `python -B -X utf8 tests/test_card_stats.py` — Card stats integrity tests.
  - `python -B -X utf8 tests/auction_2026_server.py` — 33 server-authoritative auction tests (including rating leakage, snapshot freezing, host recovery, sequential sets).
  - `python -B -X utf8 tests/test_auction_http.py` — HTTP API & multi-client concurrent bidding/reconnection tests.
  - `python -B -X utf8 tests/test_online_http.py` — Draft/League HTTP + SSE tests.
  - `node tests/auction-2026.mjs`, `card-stats.mjs`, `franchise-theme.mjs`, `simulation.mjs`, `season-statistics.mjs`, `simulation-calibration.mjs --check`.
- **Deployment**: Push to `main` on GitHub (`rahulpv333175/powerplay`), which auto-deploys to Render via `render.yaml`.

<a id="source-qa_test_report"></a>
## Powerplay — QA & Automated Test Report

Original source: `QA_TEST_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-qa_test_report-powerplay--qa--automated-test-report"></a>
### Powerplay — QA & Automated Test Report

<a id="source-qa_test_report-1-environment"></a>
#### 1. Environment
- **Local OS**: Windows (Python 3.12, Node.js v22.23.4)
- **Playwright**: Installed `playwright==1.65.2` + `chromium-1255` locally during this audit.
- **Note**: No application code or production data was modified during this audit.

<a id="source-qa_test_report-2-actual-test-results"></a>
#### 2. Actual Test Results

<a id="source-qa_test_report-a-python-backend-rating--integration-suites"></a>
##### A. Python Backend, Rating & Integration Suites
| Suite | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| Rating Audit | `python -B -X utf8 tools/audit_ratings.py` | **PASS** | `3,859` cards audited (`3,561` unique player-seasons), `0` errors, `model: powerplay-ovr-v5` |
| Rating Unit & Leakage Tests | `python -B -X utf8 tests/test_ratings.py` | **PASS** | `17/17` tests passed |
| Card Stats Integrity | `python -B -X utf8 tests/test_card_stats.py` | **PASS** | `2/2` tests passed |
| Auction Server Authority | `python -B -X utf8 tests/auction_2026_server.py` | **PASS** | `36/36` tests passed (sequential sets, hidden ratings, snapshot freezing, 5m countdown auto-start, host force-start, `403` guard, host recovery) |
| Auction HTTP & Concurrency | `python -B -X utf8 tests/test_auction_http.py` | **PASS** | `2/2` tests passed (3-client concurrent bid race test, reconnection, rating reveal on `summary`) |
| Online Draft/League HTTP+SSE | `python -B -X utf8 tests/test_online_http.py` | **PASS** | `1/1` test passed |

<a id="source-qa_test_report-b-nodejs-frontend--simulation-suites"></a>
##### B. Node.js Frontend & Simulation Suites
| Suite | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| JS Syntax Checks | `node --check app/app.js app/auction.js` | **PASS** | Exit code `0` |
| Auction 2026 & UI Flows | `node tests/auction-2026.mjs` | **PASS** | All assertions passed (pools, retentions, career, RTM removal, hidden ratings, force-start dialog) |
| Card Stats Audit | `node tests/card-stats.mjs` | **PASS** | Audited all `3,859` cards |
| Franchise Theme Contrast | `node tests/franchise-theme.mjs` | **PASS** | All 10 palettes + WCAG AA contrast |
| Match Simulation Invariants | `node tests/simulation.mjs` | **PASS** | 300 match invariants passed |
| Season Statistics | `node tests/season-statistics.mjs` | **PASS** | League & playoff reconciliation passed |
| Simulation Calibration | `node tests/simulation-calibration.mjs --check` | **PASS** | 820 simulated matches vs 164 real matches |

<a id="source-qa_test_report-c-real-browser-playwright-e2e-suites-testsbrowser_flowspy"></a>
##### C. Real-Browser Playwright E2E Suites (`tests/browser_flows.py`)
| Flow | Command | Result | Actual Output / Root Cause |
| :--- | :--- | :--- | :--- |
| Solo Auction & Career | `python -B -X utf8 tests/browser_flows.py --solo` | **PASS** | Draft rerolls, compare, shortlist, planner, end auction, tournament, statistics, mobile `390x844` overflow check, Season 2027 career all passed |
| Draft Multiplayer & Reference Pages | `python -B -X utf8 tests/browser_flows.py --online` | **PASS** | 2-context Chromium draft (24 picks), simulation, rematch, Account, Players search, Official/All-time Squads all passed |
| Player Pool & Sets | `python -B -X utf8 tests/browser_flows.py --pool` | **FAIL (Test Drift)** | Expected `#auc-pool-count` `'360'`, actual `'357'` (due to canonical-name deduplication) |
| Multiplayer Auction | `python -B -X utf8 tests/browser_flows.py --multiplayer` | **FAIL (Test Drift)** | `auc-create-room` stayed on `mp-hub` because test did not fill required `#mp-host-name` |

<a id="source-qa_test_report-3-unverified-functionality"></a>
#### 3. Unverified Functionality
- **Live Render Production (`https://powerplay-62mk.onrender.com/app/`)**: Not tested against local changes because changes are not yet committed/pushed.
- **2-Context Browser Force-Start & 5-Minute Expiry**: Covered by backend unit tests (`tests/auction_2026_server.py`) and JS unit tests (`tests/auction-2026.mjs`), not yet covered by a live Playwright browser test.

<a id="source-readme"></a>
## Powerplay Â· IPL Mega Auction & Franchise Cricket

Original source: `README.md`. Historical/source material retained in this consolidated report.

<a id="source-readme-powerplay--ipl-mega-auction--franchise-cricket"></a>
### Powerplay · IPL Mega Auction & Franchise Cricket

**Powerplay** is a real-time multiplayer IPL Mega Auction and Franchise Cricket Simulator built with vanilla ES Modules on the frontend and Python 3.12 (`ThreadedTCPServer`) on the backend.

- **Live App**: https://powerplay-62mk.onrender.com/app/

---

<a id="source-readme-key-features"></a>
#### Key Features

- **Multiplayer IPL Auction (Core Mode)**:
  - Create or join private 6-character rooms (`#auction-room=CODE` invite links).
  - Waiting Lobby with required display names, live name editing, franchise switching, retention management, Ready/Not Ready status, Room Live Chat, **5-minute server-authoritative auto-launch countdown**, and **Host Force-Start** (`Start Auction Anyway?`).
  - Sequential auction sets (`Marquee Set 1` -> `Marquee Set 2` -> Capped -> Uncapped -> Accelerated), 5s Blitz / 10s Standard shot clocks, Quick Bid, Auto-Bid Ceiling, AI bots for unclaimed franchises, and automatic host migration.
  - Hidden player ratings during active auctions (`Scouted Talent · Rating Hidden` + backend API stripping + frozen `ratingSnapshot`), revealed upon completion.
- **3 Auction Formats**:
  - `IPL 2026 Retentions`, `2026 Mega Auction (Max 6)`, `2026 Full Auction`.
- **Single-Player Draft & Season Mode**:
  - 12-pick historical franchise pack draft, Playing XII & bowling attack planner, 14-match league against All-Time Franchise XIs, playoffs, ball-by-ball playback, and Career progression.
- **Draft & League Multiplayer**:
  - Head-to-Head (best of 5), Mini League (4 teams), and Full League (up to 10 teams) powered by SSE (`online_service.py`).
- **Player Rating Engine (`powerplay-ovr-v7`)**:
  - Deterministic, era-normalized, context-adjusted Cricsheet ball-by-ball rating engine (`3,859` audited cards across `2008–2026`) with separate `season` and `auction` evaluation contexts.
- **Dual-Backend Persistence (`db_store.py`)**:
  - SQLite WAL for local development/CI and **Neon PostgreSQL** (`DATABASE_URL`) for permanent production room persistence on Render.

---

<a id="source-readme-local-development"></a>
#### Local Development

```bash
# 1. Install dependencies (optional for local SQLite; required for Postgres)
pip install -r requirements.txt

# Node.js 22+ is required for complete multiplayer match simulation.
# 2. Start the local server
python server.py
# Open http://localhost:3000/app/
```

<a id="source-readme-running-tests"></a>
#### Running Tests

Multiplayer seasons generate each matchday once on the server. Each manager has a saved progress position and receives the same cached scores when they reach that matchday. Other managers can play in parallel without advancing your phone or replacing your current playback. Use **Watch last match again** after a refresh, or **Your played matches** to replay an earlier game. Existing rooms retain their current position and scorecards. Refresh any already-open tabs after updating the server; older clients cannot safely advance matches without the new progress check.

Solo Play and Quick result also advance one matchday at a time after elimination; use the explicit simulation buttons to fast-forward. Summary and Post open when selected, rather than interrupting match controls automatically.

Run the entire isolated local matrix (Python, Node, Chromium, Firefox and WebKit) with `python -B -X utf8 tools/verify_local.py`. Install browser binaries first with `python -m playwright install chromium firefox webkit`. Results and logs are written to `docs/local-verification/`. The runner disables external database and sign-in configuration and never deploys.

```bash
python -B -X utf8 tests/test_admin_http.py
python -B -X utf8 tests/auction_2026_server.py
python -B -X utf8 tests/test_auction_http.py
python -B -X utf8 tests/test_online_http.py
python -B -X utf8 tests/test_positions.py
python -B -X utf8 tests/test_online_service.py
python -B -X utf8 tests/test_parallel_simulation.py
python -B -X utf8 tests/test_ratings.py
python -B -X utf8 tools/audit_ratings.py
node tests/auction-2026.mjs
node tests/auction-sets.mjs
node tests/positions.mjs
node tests/simulation.mjs
python -B -X utf8 tests/browser_flows.py
```

<a id="source-readme-documentation"></a>
#### Documentation

Start with the [detailed engineering and learning guide](#source-docs-powerplay_engineering_guide): architecture, software/tools, rating and simulation mathematics, reliability protocols, UX recovery, compatibility, tests, setup and operating limits.

The [per-commit version guide](#version-history) lists each source commit, its authored explanation, complete changed-file inventory and exact GitHub links. GitHub Actions refreshes it after main-branch pushes. The [engineering reference](#source-docs-engineering_reference) maps implementation symbols and test commands. Use [.gitmessage](../.gitmessage) to record why/how/verification for future commits.

The [gameplay reliability verification](#source-docs-gameplay_reliability_report) records the current failsafe changes, actual test results and remaining limits.
The [simple UX failsafes report](#source-docs-simple_ux_failsafes) covers disabled-action hints, unfinished-edit recovery and private-data-free error references.

The latest fixes, local admin API contract, verification matrix, and known limits are documented in [Local admin and gameplay stability release notes](#source-docs-local_gameplay_release_notes).

Full technical documentation, architecture diagrams, and traceability matrices are available in [docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md](#source-docs-project_report-powerplay_complete_project_report).


<a id="source-readme-gameplay-update"></a>
#### Gameplay update

Every draftable franchise-season pack has at least six distinct 80+ players, including three specialist batters and three specialist bowlers. The source membership, rating and order audit covers all 166 packs in [the balance report](#source-docs-player_rating_balance_report) and [audit](TEAM_SEASON_AUDIT.json). Batters can move up to two places from their natural batting position with a batting penalty. Rated specialist bowlers remain eligible even below the part-timer 60-delivery threshold. Solo and authoritative multiplayer simulation derive home/away penalties from the same rules.

The room shows connectivity, readiness and saved progression, with Sync Room, host recovery and explicit host-authorized AI takeover/reclaim for draft and lineup. Playback supports pause/resume and four speeds; matchday/stage dropdowns provide scorecard history. GitHub Actions runs regression checks; Render deployment is manual and the workflow does not call a deploy hook.

<a id="source-readme-local-admin-settings"></a>
##### Local admin settings

On `http://localhost:3000/app/#admin`, open Admin and click Unlock with an empty passcode unless `ADMIN_KEY` is configured. Settings are validated using the shared `sim/settings.mjs` limits (Node.js required), saved in `.data/admin.sqlite3`, and loaded again after a server restart. Set `POWERPLAY_ADMIN_DB_PATH` to use a disposable database for tests. Admin requests accept only loopback clients and localhost hosts; cross-origin writes are rejected. Reload other local browser tabs to load saved settings.

<a id="source-readme-draft-inactivity-failsafe"></a>
##### Draft inactivity failsafe

Solo and multiplayer draft turns have two minutes per pick. If the deadline expires, the highest-rated available legal card is selected automatically in its preferred available position (Impact is a fallback). Rerolls do not reset the clock. Multiplayer deadlines are persisted and enforced by one server worker, even without connected browsers; late manual picks cannot double-pick. Solo deadlines are saved locally and overdue picks apply when the draft resumes; a closed browser cannot run local simulation. Existing drafts without a deadline receive a fresh two-minute window.

The performance-based v7 rating update and complete team/year audit are documented in [Player rating balance](#source-docs-player_rating_balance_report-current-v7-performance-based-calibration).

<a id="source-readme-simple-drafts-and-lighter-startup"></a>
##### Simple drafts and lighter startup

Full-league rooms with 6–10 managers still show one pack. Offers prefer several strong legal options, address missing roles late in the draft, and replace dead offers without spending rerolls. Player uniqueness and squad rules are unchanged.

The browser uses a compact catalog, defers the auction module until needed, and avoids replacing unchanged match panels. `python server.py` builds current runtime data and precompressed assets automatically. After editing canonical data manually, run `python tools/build_runtime_assets.py`. See [implementation and verification notes](#source-docs-lightweight_draft_notes).

New seasons include broader, rating-independent match-day form; existing seasons keep their original engine. See [simulation variety and UI verification](#source-docs-simulation_variety_and_ui_report).

<a id="source-app-icons-teams-readme"></a>
## Team logo sources

Original source: `app/icons/teams/README.md`. Historical/source material retained in this consolidated report.

<a id="source-app-icons-teams-readme-team-logo-sources"></a>
### Team logo sources

Current franchise SVGs are sourced from IPL's team asset service; exact URLs are in `sources.json`.

The five retired franchises use the actual logos linked from their Wikipedia team pages:

- [Kochi Tuskers Kerala](https://en.wikipedia.org/wiki/Kochi_Tuskers_Kerala): original SVG.
- [Gujarat Lions](https://en.wikipedia.org/wiki/Gujarat_Lions): original PNG, embedded unchanged in a self-contained SVG.
- [Deccan Chargers](https://en.wikipedia.org/wiki/Deccan_Chargers): original PNG, embedded unchanged in a self-contained SVG.
- [Pune Warriors India](https://en.wikipedia.org/wiki/Pune_Warriors_India): original PNG, embedded unchanged in a self-contained SVG.
- [Rising Pune Supergiant](https://en.wikipedia.org/wiki/Rising_Pune_Supergiant): original PNG, embedded unchanged in a self-contained SVG.

These replace the former generic placeholder crests. They use the existing `KTK`, `GL`, `DCH`, `PWI` and `RPS` asset paths. PNG logos retain their original dimensions and aspect ratios. No external image request is needed at runtime. Team logos remain the property of their respective rights holders; these copies identify the franchises in historical cricket content.

`python tools/download_logos.py` refreshes the assets from the recorded URLs and preserves the shared `.svg` paths for PNG sources.

<a id="source-docs-comprehensive_regression_test_report"></a>
## Earlier local regression report

Original source: `docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-comprehensive_regression_test_report-earlier-local-regression-report"></a>
### Earlier local regression report

For the current admin, mobile, playback, and request-race changes, see [Local admin and gameplay stability release notes](#source-docs-local_gameplay_release_notes). The results below describe the earlier verification run.

<a id="source-docs-comprehensive_regression_test_report-match-playback"></a>
#### Match playback

The active ball-by-ball playback state now survives a screen redraw. Scorecard and explanation sheets no longer stop its timer. Browser checks assert that changing speed never rewinds the over count, pause/resume remains stable, and another phone finishing a match does not interrupt the match being watched.

<a id="source-docs-comprehensive_regression_test_report-all-time-xi-batting-order"></a>
#### All-Time XI batting order

The ten generated franchise XIs now contain six batters (including a keeper), one all-rounder and five specialist bowlers. The first two batters are natural openers; bowlers bat after the top seven. Each XII has twelve distinct players and at most four overseas players. The rating rebuild reproduces these XIs, and the season simulation suite passes with them.

<a id="source-docs-comprehensive_regression_test_report-multiplayer-draft-host-removal-and-sync"></a>
#### Multiplayer draft host removal and sync

The host can remove another manager during a player draft, including the current picker. The server updates the remaining draft order under the room lock, frees the removed manager's picks, and revokes their room access. Server and browser tests cover an unauthorized attempt, current and waiting drafters, continued picks, and the removed client's update. Auction-created leagues keep their existing manager rules.

Ten concurrent Chromium clients generated one shared first matchday with five fixtures, completed 74 unique fixtures, and converged on the same scores, standings and champion. Duplicate taps, delayed responses, a deliberately lost committed response, refresh and independent manager progress were checked. No unexpected browser errors occurred.

<a id="source-docs-comprehensive_regression_test_report-final-local-results"></a>
#### Final local results

`python -B -X utf8 tools/verify_local.py` passed **24/24 check groups**: 119 Python cases, the 3,859-card rating audit, ten JavaScript suites, complete Chromium/Firefox/WebKit browser journeys, and the ten-user Chromium sync run. The JavaScript checks include 300 match invariants, an 820-match calibration gate, and 27 seeded seasons. Browser logs and machine-readable results are in `docs/local-verification/`.

The tests used disposable local SQLite databases. Physical phones, public-network conditions, live PostgreSQL and a Render deployment were not tested. The GitHub workflow runs CI but does not call a Render deploy hook; deployment remains manual.

<a id="source-docs-draft_balance_analysis"></a>
## Draft balance analysis

Original source: `docs/DRAFT_BALANCE_ANALYSIS.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-draft_balance_analysis-draft-balance-analysis"></a>
### Draft balance analysis

The current base dataset contains 3452 cards. Rating bands: 70–79: 902, 80–89: 610, 90+: 186, below 70: 1727, unrated: 27.

There are 166 draftable franchise-season packs. Every pack contains at least one 80+ card; 164 contain at least two. Punjab 2015 and 2016 each have one. `FRANCHISE_SEASON_RATING_AUDIT.csv` lists every eligible pack with its 80+/75+ counts and three strongest cards. Two single-card legacy-team entries for 2026 are not draftable packs and are not represented as complete squads.

The contribution floor rewards individual season batting evidence, independently of team results. It does not guarantee elite cards for every role, and it does not duplicate players. Available packs still depend on global player ownership, eligible batting positions, overseas limits, keeper coverage, and bowling coverage. Specialists with recorded bowling ratings now count as bowling options without the part-timer 60-ball requirement.

Regressions check all eligible packs and browser/server position parity for every card. The match engine and authoritative multiplayer path share the same positional penalty function. The supported 2–10-manager progression and ten-browser recovery suites exercise consistency; these are not a new Monte Carlo estimate of optimal draft strategies.

<a id="source-docs-flexible_position_system_report"></a>
## Flexible position system report

Original source: `docs/FLEXIBLE_POSITION_SYSTEM_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-flexible_position_system_report-flexible-position-system-report"></a>
### Flexible position system report

<a id="source-docs-flexible_position_system_report-audited-implementation"></a>
#### Audited implementation

Flexible positions already exist in `app/rules.mjs` and `online_rules.py`. Player cards carry natural and alternate positions. The rules expose allowed slots and a position cost; open-slot calculation checks whether the remaining squad can still meet bowler and keeper requirements. Specialist bowlers are restricted to bowling places and Impact; auction lineups intentionally retain their separate eligibility behavior.

Lineup screens rate players at their assigned batting position. The selected XI's position shifts flow to `sim/engine.mjs`, which adjusts batting effectiveness once at the shared simulation layer. Bowling and keeping are not reduced by the batting-position penalty. Multiplayer API validation uses the same position rules for ordinary drafted rooms.

<a id="source-docs-flexible_position_system_report-verification-and-caveats"></a>
#### Verification and caveats

The complete rule and simulation regression suites passed locally, including positional assignment, swap eligibility, and simulation checks. The ten-browser match test also confirmed that shared match results converge independently of client playback.

This task did not replace the existing suitability model or recalibrate its historical coefficients. Historical position records are an imperfect proxy for suitability, and rare positions may have thin evidence. The auction path intentionally permits its existing role-based lineup behavior; keep that distinction when making future changes.


<a id="source-docs-flexible_position_system_report-expanded-displacement-and-specialist-bowling-correction"></a>
#### Expanded displacement and specialist bowling correction

Batters and all-rounders may use existing historical spots or move at most two places from their nearest natural position, within the role's batting range (batter through No. 7, all-rounder through No. 8). Specialist bowlers retain No. 8–11 and Impact. Moving up costs 3/9 batting points for one/two places; moving down costs 2/7. Opening slots share the opener position. Existing natural and historical alternate positions remain compatible.

Rated specialist bowlers count as bowling options even when their season workload is below 60 balls. Part-time options still need 60 balls. Matt Henry and Swapnil Singh 2017 are regression fixtures for legal first picks. This corrects the misleading shortage warning without removing the five-bowler lineup requirement.

The multiplayer Node simulation entry point now derives shifts for home and away orders using the same JavaScript rules as solo. Previously these shifts were omitted there. Existing cached results are retained, while newly generated fixtures apply the penalty. Every stored card's Python and JavaScript allowed positions are compared by an automated parity test.

<a id="source-docs-gameplay_reliability_report"></a>
## Gameplay reliability: final local verification

Original source: `docs/GAMEPLAY_RELIABILITY_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-gameplay_reliability_report-gameplay-reliability-final-local-verification"></a>
### Gameplay reliability: final local verification

Verified on 9 December 2026 (Asia/Calcutta). The remaining local implementation and verification work is complete within the scenarios below. External PostgreSQL and physical-device checks were explicitly skipped at the user's request. Nothing was deployed.

<a id="source-docs-gameplay_reliability_report-safeguards-already-present-and-verified"></a>
#### Safeguards already present and verified

- Authenticated membership, host permissions, phase/turn/deadline checks, legal squads, budgets, lot references, room locking and persistence rollback.
- Persisted two-minute draft clocks, highest-rated legal automatic picks, manual/timeout exclusion, unchanged reroll deadlines, free replacement of dead offers, and complete legal ten-manager drafts.
- Shared committed results, independent manager progression, deterministic restoration, stale-response rejection, replay/history, pause/resume, playback speeds and cancelled obsolete callbacks.
- All 166 playable packs and 3,859 cards pass the supplied-evidence roster/rating audits. Browser/server ordering, aliases, original performance data, stronger ratings, missing evidence and non-compounding boosts remain covered.
- Existing tie/Super Over and playoff rules remain unchanged. Weather abandonment/no-result simulation is outside the simulator's existing supported rules; it was not added as an unrelated feature.

<a id="source-docs-gameplay_reliability_report-missing-safeguards-now-implemented"></a>
#### Missing safeguards now implemented

1. **Persistent replay protection in both multiplayer modes.** Auction and draft/league mutations use action references, manager versions and bounded receipt journals. Concurrent retries and retries after restart cannot charge or apply the same action twice. Changed payloads cannot reuse a reference. Failed writes restore the last committed state. Rematches reset their action versions, and a completed Leave can be replayed without exposing room data after membership ends.
2. **Public protocol enforcement.** HTTP mutations without the new receipt fields receive a clear reload response. Match advancement retains its existing expected-step protocol; auction timer/presence no-ops remain harmless. Trusted internal service callers remain compatible.
3. **Pending and reconnect controls.** Both modes disable gameplay controls during pending actions and reconnects. Auction requests retry transport failures with the same reference, have deadlines, and resynchronize before accepting another action. Cached room state stays disabled until authoritative state arrives. Visibility/focus reconnects share one guarded path; old callbacks cannot affect a changed room or team. Automatic bidding rechecks the latest state after a pending action completes.
4. **Recoverable saved data.** Browser saves validate versions, structure and references. Damaged saves remain available for download before replacement. A failed backup cannot overwrite the original or accidentally download an older recovery copy. Database loaders preserve malformed/incompatible rows, load healthy rooms, reserve damaged room codes, and return a clear recovery message. Restoring the matching catalog or backup allows recovery. Admin settings use their own schema so this validation preserves their restart behavior.
5. **Playback checkpoints and completion receipts.** Up to 32 match checkpoints retain delivery positions and pause state. Checkpoints update every six deliveries and on pause, redraw, exit and visibility changes. Old checkpoints remain readable. Solo Resume reconstructs the watched fixture; refresh after completion does not repeat the result animation. Hidden tabs suspend playback without changing authoritative draft deadlines.
6. **Draft exhaustion recovery.** An impossible offer records one visible recovery message and stops repeated automatic attempts. Host Close, Leave and chat remain available. Existing picks are preserved; squad rules are not relaxed.
7. **Startup and storage failures.** Startup/config/session/poll requests have bounded waits. Failed startup offers a working Retry button and keeps technical details out of the gameplay message. Actual browser-storage failures show a clear warning while allowing play to continue.
8. **Accessible dialogs and mobile controls.** Dialogs contain keyboard focus, restore the actual opener in Safari/WebKit as well as Chromium/Firefox, retain visible focus and labels, and keep controls reachable at keyboard-height viewports. Existing reduced-motion behavior remains covered.
9. **Permanent rebuild checks.** The canonical rating rebuild runs both audits before replacing browser runtime assets. A new integration test runs the actual pipeline twice in a disposable copy and confirms identical catalogs, statistics, membership and ratings after both runs.

No dependencies were added.

<a id="source-docs-gameplay_reliability_report-tests-and-actual-results"></a>
#### Tests and actual results

**42/42 recorded local command groups pass, including 155 Python unittest cases.** Node assertions and browser journeys are additional to that case count; command groups are not counts of unique product features.

The matrix comprises 16 Python suites, 16 Node suites, two catalog audits, full Chromium/Firefox/WebKit journeys, a ten-manager convergence journey, a 200-cycle navigation soak, a before/after performance comparison and two focused browser reruns.

- [Commands, exit codes, timings and exact log paths](local-verification/results.json)
- [Final corrected/focused check records](local-verification/remaining-final-checks.json)
- [Ten-manager shared-result evidence](local-verification/sync-chromium-10.json)
- [Navigation soak samples](local-verification/navigation-soak.json)
- [Before/after frontend comparison](local-verification/reliability-performance.json)
- [External-check disposition](local-verification/external-checks.json)

Regression scenarios include concurrent and lost-response auction bids/rerolls, restart replay, stale/mismatched requests, receipt eviction, legacy public clients, transaction failure, corrupt database rows, unknown saved players, backup quota failure, exact recovery download contents, paused/completed refresh, hidden playback, exhausted drafts, keyboard focus, startup retry and storage warnings.

The full browser journeys and final focused reruns recorded zero unexpected console/network errors. Deliberately failed requests and expected unauthorized responses are tracked separately. Intermediate checks caught admin-store schema compatibility and WebKit opener-focus behavior; both were corrected and rerun successfully. The final matrix links the successful replacement results, while earlier diagnostic logs are retained.

The 200-cycle desktop soak lasted approximately seven minutes. DOM nodes remained at 6,580 and event listeners at 31 throughout the samples. Garbage-collected heap changed from 13.20 MB to 13.46 MB. The catalog and auction module were each fetched once. The before/after desktop sample recorded startup at 0.346/0.347 seconds and approximately 13.11/13.14 MB retained heap after ten navigation cycles. These measurements show bounded behavior in these runs, not proof of leak freedom or low-end-device performance.

<a id="source-docs-gameplay_reliability_report-scope-and-remaining-limits"></a>
#### Scope and remaining limits

- Live PostgreSQL/outage and physical Android/iPhone checks were skipped at the user's instruction. Local PostgreSQL adapter tests use a mocked connection to verify decoding and failed-transaction handling; they are not represented as a real server outage test. The installed Docker engine failed to start; the startup attempt was stopped and no test containers were created.
- No production deployment, production outage test or human screen-reader certification was performed.
- Checkpoints and recovery storage are intentionally bounded. An abrupt process/OS crash or unavailable storage can lose recent viewing position. Committed room progress/results are separate from viewing position. Damaged records are preserved rather than repaired by inventing missing data.
- Roster audits establish consistency with supplied local evidence, not independent resolution of previously documented uncertain identities. Missing evidence remains unrated.
- Tests cannot prove every possible seed, timing order or future catalog change. No zero-bug guarantee is made.

<a id="source-docs-gameplay_reliability_report-check-locally"></a>
#### Check locally

Use Python 3.12+, Node 22+ and installed Playwright browsers. From the repository root:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\rahul\AppData\Local\ms-playwright'
python -B -X utf8 tools/verify_local.py
python -B -X utf8 tests/browser_flows.py --perf
```

The standard runner now includes the actual rebuild test, all three browser engines, ten managers and the navigation soak: 39 command groups. The optional performance run and two focused browser reruns bring the recorded matrix to 42. The runner uses disposable databases and disables external database/sign-in configuration. Firefox may need a normal local terminal when the Windows app sandbox prevents it from starting.

For focused checks:

```powershell
python -B -X utf8 tests/test_remaining_reliability.py
python -B -X utf8 tests/test_catalog_rebuild.py
python -B -X utf8 tests/browser_flows.py --reliability --accessibility --multiplayer --draft
python server.py
```

Open `http://localhost:3000/app/` for manual play. For an unreadable persisted room, keep its original database row and restore its known backup or matching catalog before restarting the server; other healthy rooms can continue loading.

<a id="source-docs-lightweight_draft_notes"></a>
## Simple large drafts and lighter startup

Original source: `docs/LIGHTWEIGHT_DRAFT_NOTES.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-lightweight_draft_notes-simple-large-drafts-and-lighter-startup"></a>
### Simple large drafts and lighter startup

Updated 8 December 2026. The interface still shows one draft pack at a time. No extra pack-choice screen or undrafted-player swap flow has been added.

<a id="source-docs-lightweight_draft_notes-large-draft-behavior"></a>
#### Large draft behavior

For full-league rooms with six or more managers, the server prefers packs containing several legal 75+ choices when those exist. It selects from the strongest comparable offers, and can revisit a previously seen pack if it still contains undrafted players. The immediately preceding pack is avoided when alternatives exist. During the final four selections, missing keeper/bowling roles take priority. The existing domestic/overseas limits, positional eligibility, and unique-player-across-seasons rule still apply.

An obsolete offer with no legal choices is refreshed without using a reroll or extending the turn deadline. Smaller rooms retain their existing dealing behavior. The two-minute automatic-pick failsafe remains unchanged. No player strength is invented when the remaining legal pool is genuinely weak.

<a id="source-docs-lightweight_draft_notes-browser-and-server-changes"></a>
#### Browser and server changes

- `sim/runtime-data.json` is a derived browser catalog. Repeated rating descriptions/provenance are stored once; the loader shares those strings while retaining the existing card interface. Full canonical data remains in `sim/data.json` for auditing/server simulation. Tests compare every historical and modern field after expansion.
- Shared modern player cards and official squad references are available without opening the auction. The auction controller/module loads on demand. Loading, cancellation, failure/retry, module reuse, admin-modified cards, and saved franchise-season restoration have explicit checks.
- The fixed 2.1-second startup wait is removed. Initialization still waits for required data before enabling controls.
- Match panels keep their DOM when content is unchanged. Every real delivery still refreshes its ball effect, including consecutive identical boundaries; paused/completed redraws do not replay those effects.
- Static gzip responses use precompressed disk sidecars under ignored `.data/static-gzip/`. Source changes invalidate stale sidecars, with on-demand compression as a safe fallback. ETags allow `304` responses for unchanged assets. Static responses still revalidate; API responses remain `no-store`.

Run `python tools/build_runtime_assets.py` after editing canonical data. It also runs automatically on server startup and after `python tools/rate_cricsheet.py`. Generated files are written atomically so concurrent readers do not receive partial JSON/gzip bytes. No new dependency or frontend framework is required.

<a id="source-docs-lightweight_draft_notes-measurements-and-verification"></a>
#### Measurements and verification

See [local measurements](lightweight-performance.json) for before/after observations. These are desktop Chromium samples, not physical-phone RAM limits or a benchmark across devices. Removing the fixed splash wait accounts for much of the readiness improvement. Transfer sizes include fonts and logos; the principal catalog improvement is less data to decode/parse and less eager module work.

Checks cover compact/full data parity, runtime rating overrides, conditional caching and invalidation, large-room role-aware offers, free replacement of dead offers, complete ten-manager unique/valid drafts, loading failure/cancellation, saved games, playback, and multiplayer progress. The tests also retain the previous admin, timer, auction, profile, mobile, and season checks.


Final checks passed: 96 Python tests, 13 JavaScript suites, the 3,859-card rating audit, complete Chromium journeys, WebKit solo/multiplayer plus focused loading/timer/layout checks, and Firefox focused loading/timer checks. Ten concurrent browsers completed 74 matches with identical final scores, standings, and champion and no unexpected errors. Deliberate network failures used to test retry/recovery are tracked separately.

A WebKit check exposed an ambiguous test locator because both the home page and navigation contain a Multiplayer button. The test now selects its intended entry button; the affected host-removal/mobile-layout checks passed on rerun. Firefox reports a deliberately injected module failure differently from Chromium, so only the exact request marked by that test is treated as expected; other network errors remain failures.

The subsequent team-season balance update and expanded verification are recorded in [Team balance verification](#source-docs-team_balance_verification).

<a id="source-docs-local_gameplay_release_notes"></a>
## Local admin and gameplay stability release notes

Original source: `docs/LOCAL_GAMEPLAY_RELEASE_NOTES.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-local_gameplay_release_notes-local-admin-and-gameplay-stability-release-notes"></a>
### Local admin and gameplay stability release notes

Verification date: 6 December 2026 (Asia/Kolkata).

This update adds the missing local admin settings API and fixes mobile room layouts, repeated match effects, mode switching, and request races. It preserves existing room/session persistence and match-generation rules. GitHub publication is separate from deployment; this work does not invoke Render or a deployment hook.

<a id="source-docs-local_gameplay_release_notes-local-admin-settings"></a>
#### Local admin settings

Open `http://localhost:3000/app/#admin`. Leave the passcode empty unless `ADMIN_KEY` is configured. No account sign-in is required. An explicit admin URL remains on Admin even when the browser remembers a multiplayer room.

`POST /api/admin` accepts either a read request (`{ "key": "..." }`) or a complete replacement settings object (`{ "key": "...", "settings": { ... } }`). The response is `{ "settings": { ... } }`. Omitting `settings` reads the saved values; passing `{}` resets the overrides to built-in values. The UI retains its confirmation before resetting.

Settings use `rules`, `clocks`, `engine`, `ratings`, and optional `neutral`, as defined by `sim/settings.mjs`. `tools/admin_settings.mjs` runs that existing cleaner so the backend and form share limits: recognized numeric values are clamped, unknown fields/cards are dropped, and only supported rating fields survive. Modern 2026 cards are included in validation.

The backend reuses `SqliteRoomStore` with one settings record. It saves the database transaction before publishing the new in-memory configuration. Settings survive a server restart and are returned through `/api/config`; the saving browser reapplies them immediately. Reload other browser tabs to load their new configuration. This endpoint provides local settings persistence; it does not add a new production admin identity system or change how the authoritative multiplayer service consumes tuning.

| Setting or response | Behavior |
| --- | --- |
| `POWERPLAY_ADMIN_DB_PATH` | Overrides `.data/admin.sqlite3`; use a disposable path for verification |
| `ADMIN_KEY` | Optional local passcode; compared without ordinary string equality |
| Node.js | Required to validate saves using the shared JavaScript cleaner |
| Loopback and Host checks | Requests must originate on the local computer and use `localhost`, `127.0.0.1`, or `::1` |
| Origin check | Cross-origin admin requests are rejected |
| `400` | Invalid settings container or unsuccessful validation |
| `403` | Invalid configured passcode or nonlocal/cross-origin admin request |
| `503` | Settings validation process is unavailable or exceeds its timeout; database errors use the existing storage error response |

Existing auction and online database files are not migrated or reset. Local SQLite files and scratch output remain ignored by Git.

<a id="source-docs-local_gameplay_release_notes-match-playback-and-result-effects"></a>
#### Match playback and result effects

Previously, rebuilding the match DOM replayed delivery, milestone, and result animations even when the match had not advanced. Playback now distinguishes an advancing delivery from a redraw. Redrawing paused/completed playback disables entrance effects; finishing an already completed match does not replay the winning entrance. Completed win-predictor percentages come directly from the actual winner.

Pause, resume, four playback speeds, Skip, scorecards, summaries, posts, and independent multiplayer progression retain their existing controls. Browser regressions verify that a paused ball stays unchanged, the completed result stops refreshing, the winner and predictor agree, and faster managers cannot replace another manager's current match.

<a id="source-docs-local_gameplay_release_notes-mobile-room-and-match-layouts"></a>
#### Mobile room and match layouts

Room rows now reserve flexible space for names instead of inheriting player-card columns. Connection/host information sits below the manager's name. Names remain on one line; very long names use an ellipsis, retain their full DOM text, and expose a full-name title. Host buttons move below the identity on phones so they cannot squeeze the name into several lines.

Opening a sheet focuses the dialog without scrolling the page and starts the sheet at its top, avoiding the jump caused by focusing a lower button.

Draft pick counts and rating badges are arranged beside the name block. Auction manager rows and franchise cards stack their status information when narrow. Auction grid columns can shrink to the viewport instead of hiding overflowing content. The match score board stacks vertically on phones, and narrow navigation, player statistics, join-code fields, and reroll controls have explicit small-screen sizing.

Tests cover 320, 360, 390, and 430-pixel viewports. They check single-line manager names, element bounds, horizontal overflow, franchise-card bounds, chat controls, and host kick controls. Screenshots are inspected in addition to checking document width because a page can hide overflow while still clipping its controls.

<a id="source-docs-local_gameplay_release_notes-request-and-navigation-consistency"></a>
#### Request and navigation consistency

| Trigger | Previous failure | Current behavior |
| --- | --- | --- |
| Rapid Create or Join taps | More than one request/session could be started | One entry request runs at a time; entry buttons are disabled while pending |
| Rejected Leave request | The client discarded its room view even though leaving failed | The room remains open, shows the error, and allows a retry |
| Navigate away during Create/Join | A late response could attach a room to a new solo draft | Responses apply only while the original online view/state still owns the request |
| Close or replace a loading Account, History, or Review dialog | A late response could reopen or overwrite another dialog | The response checks the same dialog and, where relevant, room before drawing |
| Resume solo or start a new draft/auction with a room still connected | Background room state could interfere with team lookup and review/playback routing | Solo/auction actions detach the stream and room pointer while retaining the local session; the server-side room remains available through the room list |
| Open Admin with a remembered room | Startup could route back to the room | The explicit admin route takes precedence |
| Leave a room in WebKit | A subsequent profile POST could fail while reusing the closing event-stream connection | SSE advertises `Connection: close`; the event stream still remains open until it ends |

The WebKit POST failure was reproduced with an ordinary Leave operation without network interception. The header correction is covered by the HTTP integration test and WebKit browser regressions.

<a id="source-docs-local_gameplay_release_notes-verification-and-reproduction"></a>
#### Verification and reproduction

Run the complete isolated matrix from the repository root:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:/Users/rahul/AppData/Local/ms-playwright' # only if the installed browser cache needs this override
python -B -X utf8 tools/verify_local.py
```

On another machine, omit that Windows-specific cache override and install Playwright/browser binaries as needed. Python 3.12 and Node.js 22 are used by CI. The verification runner clears external database/sign-in configuration, assigns disposable auction/online/admin database paths, and writes per-check logs plus `docs/local-verification/results.json`.

Focused browser selections are available:

```text
python -B -X utf8 tests/browser_flows.py --admin
python -B -X utf8 tests/browser_flows.py --controls
python -B -X utf8 tests/browser_flows.py --room-layout
python -B -X utf8 tests/browser_flows.py --draft --online
```

Set `POWERPLAY_BROWSER` to `chromium`, `firefox`, or `webkit` to select an installed browser. The default full browser journey includes admin and control regressions. GitHub Actions now also runs the admin HTTP regression.

<a id="source-docs-local_gameplay_release_notes-final-results"></a>
##### Final results

All **25 check groups passed after the Firefox host retry**: 120 Python cases in ten groups, the rating audit, ten JavaScript suites, complete Chromium/Firefox/WebKit journeys, and ten-manager concurrency. Browser journeys report zero unexpected console/network errors; deliberately rejected or aborted requests are recorded separately.

The first sandbox matrix returned 24/25 because Firefox failed to initialize its Windows registry profile before loading the site. The same complete Firefox journey then passed outside the sandbox using a disposable local server/profile. The [raw matrix](local-verification/results.json), [initial Firefox failure](local-verification/browser-firefox.log), and [successful Firefox retry](local-verification/browser-firefox-host.log) are all retained. [Final results](local-verification/final-results.json) records both attempts rather than replacing the original failure.

| Check group | Final status | Evidence |
| --- | --- | --- |
| `test_admin_http.py` | Passed | [Log](local-verification/test_admin_http.py.log) |
| `test_positions.py` | Passed | [Log](local-verification/test_positions.py.log) |
| `auction_2026_server.py` | Passed | [Log](local-verification/auction_2026_server.py.log) |
| `test_auction_http.py` | Passed | [Log](local-verification/test_auction_http.py.log) |
| `test_online_http.py` | Passed | [Log](local-verification/test_online_http.py.log) |
| `test_online_service.py` | Passed | [Log](local-verification/test_online_service.py.log) |
| `test_parallel_simulation.py` | Passed | [Log](local-verification/test_parallel_simulation.py.log) |
| `test_ratings.py` | Passed | [Log](local-verification/test_ratings.py.log) |
| `test_card_stats.py` | Passed | [Log](local-verification/test_card_stats.py.log) |
| `test_stabilization.py` | Passed | [Log](local-verification/test_stabilization.py.log) |
| `rating-audit` | Passed | [Log](local-verification/rating-audit.log) |
| `auction-2026.mjs` | Passed | [Log](local-verification/auction-2026.mjs.log) |
| `auction-sets.mjs` | Passed | [Log](local-verification/auction-sets.mjs.log) |
| `card-stats.mjs` | Passed | [Log](local-verification/card-stats.mjs.log) |
| `franchise-theme.mjs` | Passed | [Log](local-verification/franchise-theme.mjs.log) |
| `positions.mjs` | Passed | [Log](local-verification/positions.mjs.log) |
| `simulation.mjs` | Passed | [Log](local-verification/simulation.mjs.log) |
| `season-statistics.mjs` | Passed | [Log](local-verification/season-statistics.mjs.log) |
| `solo-save.mjs` | Passed | [Log](local-verification/solo-save.mjs.log) |
| `simulation-calibration.mjs` | Passed | [Log](local-verification/simulation-calibration.mjs.log) |
| `stabilization.mjs` | Passed | [Log](local-verification/stabilization.mjs.log) |
| `browser-chromium` | Passed | [Log](local-verification/browser-chromium.log) |
| `browser-firefox` | Passed after host retry | [Log](local-verification/browser-firefox-host.log) |
| `browser-webkit` | Passed | [Log](local-verification/browser-webkit.log) |
| `browser-sync-chromium` | Passed | [Log](local-verification/browser-sync-chromium.log) |

The concurrency run completed 74 fixtures with ten simultaneous Chromium managers, one shared first matchday, duplicate-tap prevention, delayed HTTP/SSE ordering, lost-response recovery, refresh recovery, independent progress, and identical final scores/standings/champion. Profile records were counted once. [Concurrency results](local-verification/sync-chromium-10.json) contain timings and expected injected errors.

All 163 literal button actions have matching handlers; [the static inventory](local-verification/button-handlers.json) is separate from behavioral coverage. The browser journeys exercise auction, draft, career, comparison, shortlist, planner, room/host controls, trades, admin, match controls, history, records, and navigation. This is regression evidence, not a guarantee for every possible state.

Supplementary checks passed: JavaScript/Python syntax, `git diff --check`, relative documentation links, and a changed-file scan for unredacted tokens/private keys. Local data and scratch files are excluded from publication.

Mobile screenshot evidence: [320px room lobby](local-verification/room-lobby-mobile.png) and [320px paused match](local-verification/mobile-match-paused.png).


<a id="source-docs-local_gameplay_release_notes-verification-limits"></a>
#### Verification limits

Browser emulation is not a physical-phone or real mobile-network test. Static button-handler coverage does not prove every possible button/state combination. Sign-in providers, production databases, and Render deployment are outside this local verification. Saved local settings do not synchronize between browser tabs until those tabs reload.

<a id="source-docs-multiplayer_experience_improvement_report"></a>
## Multiplayer experience improvement report

Original source: `docs/MULTIPLAYER_EXPERIENCE_IMPROVEMENT_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-multiplayer_experience_improvement_report-multiplayer-experience-improvement-report"></a>
### Multiplayer experience improvement report

<a id="source-docs-multiplayer_experience_improvement_report-changes-in-this-local-revision"></a>
#### Changes in this local revision

- Added server-authorized, opt-in AI takeover during draft and lineup preparation. A takeover requires the host and a manager who has been offline for at least 40 seconds. Draft picks already made remain assigned; automatic picks are tagged in the draft history. The original manager can reclaim control without losing their squad.
- The connected participant's event stream elects them host after the previous host has been absent for 40 seconds during lobby, draft, or lineup. Election is persisted and broadcast by the room's existing versioned update.
- Added room status that shows connectivity and authoritative draft, readiness, AI-control, and per-manager season-step state. Added a Sync Room action that replaces the event stream and receives a fresh snapshot.
- Match playback now has pause/resume and 1×, 2×, 4×, and 8× controls.
- Added a proposed and incoming trade preview for both teams: effective overall, batting, bowling and all-rounder averages, keeper, overseas count, squad size, and legality. Server-side trade validation remains authoritative, including auction purse checks.

<a id="source-docs-multiplayer_experience_improvement_report-existing-synchronization-behavior-retained"></a>
#### Existing synchronization behavior retained

Each manager has a persisted season step. A room lock serializes generation of each authoritative matchday; scorecards and standings are cached once and each manager consumes their own snapshot. An expected-step check makes duplicate taps and retries idempotent. SSE updates do not replace a match being watched. Existing tests cover delayed HTTP responses, response loss, refresh/replay, restart, and different manager pacing.

<a id="source-docs-multiplayer_experience_improvement_report-remaining-limitations"></a>
#### Remaining limitations

- AI takeover is deliberately offered only during draft and lineup preparation. Match simulation does not wait for another manager, so no match takeover is needed. The host must initiate takeover; there is no silent replacement or automatic draft clock takeover.
- Playback progress is not restored at the exact ball after a browser refresh. The saved authoritative result can be replayed, and playback controls cannot alter that result.
- Trade strength figures are roster estimates, not win-probability claims. The server rechecks lineup and auction purse limits at acceptance; a monetary purse delta is not shown in the browser preview.
- Automated checks use local SQLite and local browser contexts. A live PostgreSQL service, real phones, and real network interruption were not exercised in this run.
- The full Chromium browser journey passed after pointing Playwright at the installed local browser binaries. No browser test used a remote service.

<a id="source-docs-multiplayer_experience_improvement_report-local-verification-evidence"></a>
#### Local verification evidence

- `tests/test_online_service.py`: 8 tests pass, including AI takeover, authorization, reclaim, and host recovery.
- `tests/test_parallel_simulation.py`: 15 tests pass across supported multiplayer modes, 2–10 users, retries, restarts, storage errors, and progression.
- `tests/browser_flows.py --online`: Chromium two-manager draft/series, reconnect, sync, pause/resume, and speed controls pass with zero unexpected browser errors.
- `tests/browser_flows.py --stability`: Chromium auction-to-league and incoming/outgoing trade preview journey passes.
- `tests/browser_sync.py` with 10 Chromium contexts: 74 unique fixtures, no duplicate matches, identical final results, and successful lost-response/refresh recovery.
- `tests/simulation-calibration.mjs --check`: compares 820 simulated matches against 164 archive fixtures; see the regression report for scope.


<a id="source-docs-multiplayer_experience_improvement_report-final-review-corrections"></a>
#### Final review corrections

AI managers automatically ready their legal team after the draft; reclaiming during lineup preparation unlocks it. Duplicate takeover requests do not pick twice, and AI-managed teams must be reclaimed before human squad actions. Pre-season event streams refresh presence even without a state mutation; the client accepts equal-version presence changes while rejecting older snapshots. Replaying a match resets pause state. Auction invite opening is idempotent so delayed duplicate handlers cannot clear a typed name. The GitHub workflow runs the new position suites and does not call Render deployment hooks; deployment remains manual.

<a id="source-docs-player_rating_balance_report"></a>
## Team-season gameplay balance

Original source: `docs/PLAYER_RATING_BALANCE_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-player_rating_balance_report-team-season-gameplay-balance"></a>
### Team-season gameplay balance

[Final local verification results](#source-docs-team_balance_verification) cover data, gameplay and browser checks.

The latest policy is `team-season-six-v1` (8 December 2026), applied after the v7 performance model. Every one of the 166 playable franchise-season packs now has at least six distinct 80+ players: three specialist batters and three specialist bowlers. The top three evidenced specialists in each discipline receive minimums of 84, 82 and 80. Stronger existing ratings stay unchanged. This explicitly meets the requested minimum even for poor seasons; it is a gameplay floor, not a claim about real performance. No unplayed season or missing delivery evidence is invented.

Adjusted cards retain `performanceRatings` and `performanceStrengths`; their details show the original and gameplay OVR separately. Match strengths receive the same bounded rating-to-strength translation used by admin settings, so the change affects gameplay as well as display. Rebuilding restores the baseline first, preventing compounded boosts. Card keys, source statistics, preferred positions and saved-game references are preserved.

KXIP 2016 now offers Sandeep Sharma 89, Murali Vijay 84, Axar Patel 82, Shaun Marsh 82, Glenn Maxwell 80 and Mohit Sharma 80.

Membership is checked against the supplied Cricsheet match archive for historical seasons and supplied final/starting contracts for 2026. Historical franchise names are normalized. Kulwant Khejroliya 2025 is corrected to Gujarat Titans; current contracted players use their supplied 2026 franchise, and unassigned players without 2026 appearances have no invented team. Alias keys remain available for saves but appear only once in draft offers. Draft cards sort by descending gameplay OVR; all-time XIIs keep batting order, six batters, one all-rounder, five bowlers, a keeper and at most four overseas players.

[Complete machine-readable audit](TEAM_SEASON_AUDIT.json) and [all 166 packs](TEAM_SEASON_RATING_BALANCE.csv) include the source hash, original/adjusted strong-player counts and membership/order errors. Zero errors were found across 3,859 cards and ten all-time XII teams. The 820-match calibration passes: first-innings mean 196.84 versus archive 193.46, chase wins 48.29% versus 51.83%. The supplied archive/roster is the verification boundary, not a live external roster feed.

Regenerate with `python tools/rate_cricsheet.py`, then run `python tools/audit_ratings.py`, `python tools/audit_team_seasons.py`, `python tests/test_team_balance.py`, and `node tests/team-balance.mjs`. Admin overrides can deliberately change the generated defaults. Existing local gameplay saves adopt the new catalog after reloading; completed results are retained.

<a id="source-docs-player_rating_balance_report-earlier-performance-model-changes"></a>
#### Earlier performance-model changes

<a id="source-docs-player_rating_balance_report-player-rating-balance-report"></a>
### Player rating balance report

<a id="source-docs-player_rating_balance_report-finding"></a>
#### Finding

The current update uses `powerplay-ovr-v7`: the existing v6 contribution floor plus a monotonic batting-scale calibration. It derives season-aware batting and bowling contribution from Cricsheet ball-by-ball evidence, shrinks sparse samples toward league expectations, maps disciplines to a bounded display scale, and records uncertainty/provenance. Do not inflate ratings globally to solve draft depth.

The held-out validation has 1,536 samples. The separate predictive evaluation remains at Spearman correlation 0.1474, 0.1444 for the career baseline, and 0.1152 for the recent-season baseline. High-confidence samples score 0.199; low-confidence samples score 0.0102. This is a modest ranking signal, not a precise forecast. Full data and methodology are in `docs/rating-model.md` and `tools/data/rating-validation.json`.

The current audit checks both base and 2026 cards against the rating model and archived season statistics, cross-mode identity consistency, rating bounds, and evidence years. `tools/audit_ratings.py` passed in the local baseline. The retrospective batting contribution floor described below is the rating change in this update.

<a id="source-docs-player_rating_balance_report-comparison-file"></a>
#### Comparison file

`PLAYER_RATING_COMPARISON.csv` compares the eight archived v3 benchmark examples with their current card values. The repository does not retain a complete v3 card export, so that sample must not be read as a whole-pool before/after estimate. Current complete model validation is the stronger evidence source.


<a id="source-docs-player_rating_balance_report-earlier-v6-batting-contribution-floor"></a>
#### Earlier v6 batting contribution floor

Historical batting cards (season evaluation context only) now have a transparent contribution floor when the target season has at least 150 runs and 100 balls. The floor rewards batting average above 20 (up to 12 points) and strike rate relative to that year's league scoring rate (up to 5 points), starting at 70 and capped at 87. Existing stronger ratings remain intact. This is a gameplay calibration choice, not a newly fitted predictive model. It never uses team wins, franchise identity or future seasons. No good card is invented for a team without sufficient evidence.

KKR 2009 examples: Brad Hodge 78 â†’ 80; Morne van Wyk 77 â†’ 86. Rating audit covers all 3,859 base and modern cards, including mirrored auction pool and retention entries. Calibration after the adjustment: 820 matches, mean first innings 197.02 versus archive 193.46; chase win rate 49.76% versus archive 51.83%. All existing calibration gates pass. Predictive superiority of this floor over the previous rating model has not been established.


<a id="source-docs-player_rating_balance_report-current-v7-performance-based-calibration"></a>
#### Current v7 performance based calibration

On 8 December 2026, the batting display score receives `min(5, max(0, (score - 65) * 0.2))` before rounding and the existing 99-point cap. Bowling scores remain unchanged. This is applied in the shared model to every season and the auction evaluation context, not as per-name or per-franchise overrides. It preserves the ordering of unrounded batting performance scores; rounding/capping can create ties. No missing evidence is invented, role labels and archive statistics are unchanged, and existing uncertainty intervals are rebuilt around the new display value.

Among draft-eligible cards in actual team-season packs:

| Specialist role | 80+ before | 80+ after | 85+ before | 85+ after | 90+ before | 90+ after |
| --- | --- | --- | --- | --- | --- | --- |
| Batter | 292 | 403 | 139 | 233 | 37 | 119 |
| Bowler | 382 | 382 | 255 | 255 | 117 | 117 |

At the v7 stage, historical squads were not forced to meet a strong-player quota. The latest gameplay policy above adds the requested minimum; the current CSV reports original and gameplay 80+ counts. These counts are card-seasons, not distinct people; multiplayer exclusivity still applies across seasons.

`python tools/rate_cricsheet.py` regenerates historical and modern cards, pool/retention copies, rating metadata, and all-time XIs; `python tools/audit_ratings.py` checks all 3,859 cards against that model and source archive. The 820-match calibration gate passes after rebuilding (first-innings mean 197.22, chase win rate 49.15%). Match scoring strengths remain derived from archived performance; the rating change is not an arbitrary run-scoring multiplier. Improved predictive accuracy has not been established for this display calibration.

<a id="source-docs-simple_ux_failsafes"></a>
## Simple UX failsafes

Original source: `docs/SIMPLE_UX_FAILSAFES.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-simple_ux_failsafes-simple-ux-failsafes"></a>
### Simple UX failsafes

Implemented and verified locally on 9 December 2026. These changes use the existing screens; no settings, recovery popups, external monitoring service or dependencies were added.

<a id="source-docs-simple_ux_failsafes-explain-unavailable-actions"></a>
#### Explain unavailable actions

- Auction bidding shows one short explanation for a paused/closing lot, an existing leading bid, a full squad, overseas limits or insufficient available purse. Higher-bid controls also explain purse restrictions. The previous larger resource-warning boxes were replaced with this compact hint.
- Pending multiplayer actions show one “Checking your last action…” status. Existing turn, readiness and connection messages remain in use.
- Save XII stays disabled while the planner is invalid, with the existing validation text linked to the control. No extra validation popup is introduced.

<a id="source-docs-simple_ux_failsafes-preserve-unfinished-edits"></a>
#### Preserve unfinished edits

- Unsaved squad-planner selections and order return when the same planner is reopened, including after refresh.
- Solo career trade selections/cash and multiplayer trade selections return after closing/reopening or refreshing. Online home/away planner-tab selection is retained too.
- Recovery is scoped to the current game, franchise/season or room/manager. Unavailable player selections are ignored against the current roster.
- Restoring a form never saves a lineup, spends purse or proposes/confirms a trade. Successful explicit submission clears the corresponding draft. Lineup changes that already commit immediately continue using their existing persistence.
- Draft storage retains at most 16 editing contexts. Malformed or unavailable browser storage does not crash gameplay; the existing storage-failure warnings still apply.

<a id="source-docs-simple_ux_failsafes-lightweight-diagnostics"></a>
#### Lightweight diagnostics

- API failures receive a reference ID, recorded in server diagnostics. Unexpected failures display that reference in the existing error message; ordinary validation messages remain uncluttered.
- Records contain time, reference, method, normalized route, status and category. Unexpected exceptions additionally record their class and up to four code locations.
- Request bodies, query strings, authorization headers, names, player/room identifiers, exception messages and local variables are not included in these diagnostic records. Existing HTTP access logs now redact entire query strings.
- Local files rotate at 256 KiB with two backups: `.data/diagnostics.log`, `.1` and `.2`. Sanitized records also go to the server's standard error stream for host logs. `POWERPLAY_DIAGNOSTICS_PATH` can point server-side tests or installations to another location.
- This monitors HTTP API failures. A request that cannot reach the server still uses the existing connection-recovery message; no browser tracking/analytics collector was added.

<a id="source-docs-simple_ux_failsafes-verification"></a>
#### Verification

**40/40 regression command groups passed, including 158 Python unittest cases.** Node assertions and browser journeys are additional, not included in that case count.

- All core Python/Node suites and both catalog audits passed.
- Full Chromium gameplay journey and focused Firefox/WebKit journeys passed, including refresh recovery, pending controls, safe trade acceptance, keyboard-height mobile layouts and reduced motion.
- Ten-manager shared-result/concurrency journey passed.
- Regression tests verified error-reference correlation, exclusion of private values, log rotation, malformed/quota-limited storage, edit isolation/retention, exact recovered selections, and no automatic lineup or trade commits.
- Twenty career trade-form reopenings left event listeners unchanged at 37; DOM nodes changed from 8,087 to 8,080. This is a focused cleanup check, not a claim of leak freedom on every device.
- No unexpected console/network errors were recorded in the successful browser journeys. Deliberately failed requests and expected authorization responses were tracked separately.

[Commands, exit codes, timings and log paths](local-verification/simple-ux-results.json) · [Form cleanup measurements](local-verification/simple-ux-memory.json)

Run focused checks from the repository root:

```powershell
node tests/ux-failsafes.mjs
python -B -X utf8 tests/test_diagnostics.py
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\rahul\AppData\Local\ms-playwright'
python -B -X utf8 tests/browser_flows.py --simple-ux --controls --multiplayer --stability
```

The new unit checks are included in the local verifier and GitHub Actions workflow. The default browser journey includes the new UX checks. Local tests use disposable game databases; nothing was deployed. Live PostgreSQL and physical-device testing remain excluded as requested earlier. Edit recovery depends on available browser storage, and passing checks cannot guarantee the absence of every possible bug.

<a id="source-docs-simulation_variety_and_ui_report"></a>
## Simulation variety and simple UI polish

Original source: `docs/SIMULATION_VARIETY_AND_UI_REPORT.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-simulation_variety_and_ui_report-simulation-variety-and-simple-ui-polish"></a>
### Simulation variety and simple UI polish

Implemented locally on 9 December 2026. No deployment was performed.

<a id="source-docs-simulation_variety_and_ui_report-simulation-improvements"></a>
#### Simulation improvements

New seasons use engine version 2. Match-day form follows a centered triangular distribution from 0.70 to 1.30 instead of the old 0.97 to 1.03. Ordinary days remain most common. The distribution is identical for all ratings: there is no hidden low-rating bonus or guaranteed upset. Batting form affects scoring and survival; bowling form affects economy and wicket-taking. Each player's batting/bowling form remains consistent through that match, including Super Overs.

Existing phase strengths, player matchups, pitch, venue, captain plans, positional penalties and chemistry still apply. A version-2-only scoring normalization preserves the existing archive calibration thresholds. No player ratings or catalog records were changed.

<a id="source-docs-simulation_variety_and_ui_report-controlled-comparison"></a>
##### Controlled comparison

Fixed synthetic lineups isolate skill and match-day variation. These are benchmark results, not promised win rates for real teams.

| Measure | Previous engine | Updated engine |
| --- | ---: | ---: |
| Weaker team wins, 1,000 matches | 39 (3.9%) | 88 (8.8%) |
| Lower-rated opener average, 2,000 innings | 26.06 | 26.47 |
| Higher-rated opener average, 2,000 innings | 36.62 | 37.23 |
| Lower-rated opener fifty rate | 15.85% | 16.35% |
| Lower-rated bowler three-wicket rate, 2,000 innings | 4.70% | 5.45% |

Stronger players still outperform weaker ones over many matches. The small individual milestone differences should not be treated as statistically established improvements; the main demonstrated difference is the controlled team upset rate. Wider variation also permits stronger players to have exceptional games.

Across 164 archived fixtures and 820 simulated matches, first-innings mean is 196.81 (archive 193.46), wickets 6.44 (archive 6.26), and chase wins 52.56% (archive 51.83%). All existing calibration gates pass without relaxing their thresholds. The upper tail is broader: simulated 90th percentile 252 versus archive 235; this remains within the existing 20-run tolerance.

Evidence: [controlled results](local-verification/simulation-variety.json), [before calibration](local-verification/simulation-variety-before.json), [after calibration](local-verification/simulation-variety-after.json).

<a id="source-docs-simulation_variety_and_ui_report-saved-season-compatibility-checks"></a>
#### Saved-season compatibility checks

New solo drafts, auction tournaments and multiplayer seasons select version 2. Existing untagged seasons retain version 1. Saved engine versions are validated, and a restore cannot silently switch engines. Match explanations use the same engine as their original result.

Six complete legacy replay hashes match the pre-change engine exactly. Tests cover old/new season restoration, browser/server parity for both versions, invalid version rejection, catalog immutability, and multiplayer database restart with committed scorecards preserved. Existing seasons intentionally retain the old behavior until a new season is started.

<a id="source-docs-simulation_variety_and_ui_report-ui-changes-and-checks"></a>
#### UI changes and checks

The auction entry is the clear main action; Play with Friends uses secondary styling. Mobile entry occupies its own row with a minimum 44px target. Existing secondary actions stay accessible. Technical player-pool information is available under an expandable About the player pool note. No new gameplay settings, dashboards, animations or dependencies were added.

Browser coverage includes the disclosure, auction entry, no horizontal overflow at 320/390/1280px, solo auction/tournament/career, saved edits, disabled controls, keyboard/startup behavior and multiplayer flows. Screenshots were visually inspected at desktop and mobile widths.

<a id="source-docs-simulation_variety_and_ui_report-local-regression-checks"></a>
#### Local regression checks

41/41 regression groups pass: 159 Python test cases, 18 Node suites, two data audits, three browser groups, and a 10-manager Chromium synchronization run. Chromium ran the full browser suite; Firefox and WebKit ran the affected solo, multiplayer, saved-edit, controls, accessibility and layout journeys. All three reported zero unexpected console/network errors. The first visual assertion incorrectly compared a button with the viewport instead of its padded container; that test was corrected before browser rechecks. No product fix was needed for that assertion.

[Core results](local-verification/simulation-ui-results.json) · [Browser rechecks](local-verification/simulation-ui-browser-rechecks.json).

<a id="source-docs-simulation_variety_and_ui_report-scope-and-remaining-limits"></a>
#### Scope and remaining limits

No live PostgreSQL outage test or physical-device test, as previously requested. The prior 200-cycle navigation soak was not repeated for this small UI/engine change. Local automated tests reduce regression risk; they cannot establish that no bugs exist. Real-world balance should continue to be monitored as players use the new engine.

<a id="source-docs-team_balance_verification"></a>
## Team balance verification — 8 December 2026

Original source: `docs/TEAM_BALANCE_VERIFICATION.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-team_balance_verification-team-balance-verification--8-december-2026"></a>
### Team balance verification — 8 December 2026

All executed checks passed locally before publication to GitHub. No deployment was performed.

<a id="source-docs-team_balance_verification-every-team-and-season"></a>
#### Every team and season

- 166/166 playable packs have six distinct 80+ options, including three specialist batters and three specialist bowlers.
- 3,859 base/auction cards pass model, source-statistic, identity, rating-bound and provenance checks.
- Historical membership was compared with the supplied 1,243-match archive (2008–2026); current contracts use the supplied 2026 roster. The cached membership evidence matches a fresh parse of the raw archive.
- Every browser/server pack has identical membership and ordering. Draft offers sort by descending OVR and exclude duplicate aliases; alias keys remain available to existing saves.
- Ten all-time XII teams pass identity, batting-order, keeper and overseas checks. Existing position-parity checks pass for every card.
- Reapplying the balance policy produces identical cards; original ratings, unadjusted disciplines, source statistics and keys are preserved. Missing evidence remains unrated.

See [audit](TEAM_SEASON_AUDIT.json) and [pack counts](TEAM_SEASON_RATING_BALANCE.csv).

<a id="source-docs-team_balance_verification-existing-gameplay-and-controls"></a>
#### Existing gameplay and controls

The local regression batch passed all 30 checks: 14 Python test programs (144 unittest cases), 14 JavaScript suites and two rating/team audits. The separate raw-statistics audit also passed. The 820-match simulation calibration passed scoring, wickets, chase balance, score spread and phase gates.

Chromium's full browser journey passed: local admin load/save/reset, auction loading/retry, controls, timers, solo draft/season, auction/career, player pool, multiplayer draft/auction/series, reconnects, saved games, scorecards and completed seasons. No unexpected console/network errors occurred; four expected unauthorized/favicon responses were recorded.

Firefox and WebKit focused checks passed the updated KXIP saved draft/card explanation, timer, full solo draft/season, playback, and room layouts at 320, 360, 390 and 430px. These include assertions that paused/completed delivery panels stop mutating and the result agrees with the winner display. No unexpected console/network errors occurred.

Ten concurrent Chromium browsers completed a 74-match league with identical final standings/champion, no duplicate committed matches or profile records, and successful lost-response/refresh recovery. Duplicate taps and an SSE response arriving before HTTP were exercised.

<a id="source-docs-team_balance_verification-local-app-and-limits"></a>
#### Local app and limits

The local server was restarted with the new catalog; `/app/` returned HTTP 200 and the served runtime catalog contains Vijay 2016 at 84. Reload `http://localhost:3000/app/` to use it. Local databases and existing saved results were retained.

Physical phones and laptops were not tested. Automated checks cover the stated flows and cannot prove every possible interaction is bug-free. Roster correctness is bounded by the supplied archive/roster, not an independent live data feed. Explicit admin overrides may change generated default ratings.

Reproduce with `python tools/verify_local.py` (requires Node, Playwright and its browsers); the raw archive audit is `python tools/audit_card_stats.py D:/DOWNLOADS/ipl_json.zip`. Detailed logs from this run are in `scratch/team-balance-*.log`; the aggregate exit codes are in `scratch/team-balance-checks.json`.

<a id="source-docs-auction-features"></a>
## Auction and franchise features

Original source: `docs/auction-features.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-auction-features-auction-and-franchise-features"></a>
### Auction and franchise features

The auction toolbar provides player comparison, private shortlist budgets, a playing XII planner, current-lot squad previews, spending/value reports, private room history, saved rooms and solo franchise careers. It follows the selected team's existing theme.

Comparison uses the displayed card's exact season, statistics and common rating scale. Missing records remain unrated. Value reports compare prices only when at least three other purchases share the role and fall within three rating points.

The planner selects twelve contracted players, including the Impact Player, at most four overseas players, a wicketkeeper and five bowlers with at least 60 recorded legal deliveries. Manual batting order is saved. Incomplete teams no longer borrow players from the original squads. Ending an auction completes legal playing squads at base price when available players and purse permit it; otherwise the tournament explains which teams remain incomplete.

<a id="source-docs-auction-features-room-reliability-and-privacy"></a>
#### Room reliability and privacy

The server loads canonical mode data and validates ownership, retentions, releases, bidding increments, deadlines, funds, squad limits and host permissions. Public player IDs do not authorize actions. Create/join returns a private session token; subsequent requests use the Authorization header. Tokens are hashed in server storage and never included in public room state or history.

The server owns AI turns, clocks, sales and lot advancement. It continues when a browser closes. An active manager becomes host after the old host is absent for 35 seconds. The host can pause and resume. The client reconnects on refresh/focus, stops superseded polling loops, synchronizes its timer to server timestamps and clears auto-bid ceilings when the lot changes.

Saved rooms retain private credentials in this browser's local storage. Choose **Saved rooms** to resume an existing seat. Clearing browser storage loses that seat's credential. Invite codes let a new manager join a lobby; they do not grant access to an existing manager's seat or a started room. Old rooms created before this update do not have compatible private credentials.

<a id="source-docs-auction-features-persistence-and-hosting"></a>
#### Persistence and hosting

Room state and complete bid/sale history are written transactionally to SQLite. The default file is `.data/auctions.sqlite3`; `.data` is excluded from Git, Docker build context and public HTTP access. A server restart restores rooms; active lots receive a fresh clock. Store failures return an error and do not leave a successful-looking in-memory purchase.

Set `POWERPLAY_DB_PATH` to a database file on a writable persistent volume for deployment. The current `render.yaml` does not provision such a volume. Without persistent storage, a new deployment/container can discard saved rooms. This change does not provision hosting storage, change the hosting plan or deploy the application. Keep one server process/instance for this SQLite room service; multiple replicas require shared transactional storage and coordinated clocks.

Back up the database using SQLite's backup facilities or stop the service before copying its database and WAL files. Room data includes private chat/history and hashed credentials; treat backups as private.

<a id="source-docs-auction-features-franchise-career"></a>
#### Franchise career

Complete a solo auction and play the tournament. On the completed season's match tab, choose **Next franchise season**. Contracts carry forward at their current price; the annual cap is 125 Cr in Replay and 120 Cr in other formats. Releases refund contracts into that year's purse and return players to the pool. Trades exchange one player each plus optional cash, respecting budgets and the eight-overseas-contract limit. AI managers use a transparent rating/cash threshold when evaluating offers.

Start the next auction from the hub after releases/trades. Previous champions and solo auction history remain in the career. Each tournament saves its owned team sheets so a refresh and **Resume** reconstruct the same season from its seed. Careers currently run in solo mode and reuse existing card performances; future seasons are simulations, not official future squads or predicted ratings.

<a id="source-docs-auction-features-checks"></a>
#### Checks

Run from the repository root:

```text
python -B -X utf8 tests/auction_2026_server.py
python -B -X utf8 tests/test_auction_http.py
python -B -X utf8 tests/test_ratings.py
python -B -X utf8 tests/test_card_stats.py
node tests/auction-2026.mjs
node tests/card-stats.mjs
node tests/franchise-theme.mjs
```

The auction flow suite plays two complete 74-match seasons and exercises carried contracts, refunds, trades, shortlist budgets and the saved planner. Server tests cover canonical modes, private identity/history, invalid and concurrent bids, purse/squad limits, host transfer, pauses, storage reload and HTTP privacy boundaries. GitHub Actions runs these checks and browser flows on pushes and pull requests.

Browser checks use development-only Playwright: `pip install playwright`, `python -m playwright install chromium`, then `python tests/browser_flows.py`. The test starts its own temporary server and database; it does not use production rooms.

Browser automation setup follows the [official Playwright Python library documentation](https://playwright.dev/python/docs/library).

<a id="source-docs-auction-features-player-ratings"></a>
##### Player ratings

All historical and modern cards use the same context-adjusted contribution model. See [rating methodology, sources and validation](#source-docs-rating-model). Season statistics remain unchanged, and unknown players remain unrated when the supplied IPL archive has no evidence. The player card explains its evidence window and uncertainty.

<a id="source-docs-local-verification-parallel_simulation_fix"></a>
## Parallel match simulation correction — 2026-12-03

Original source: `docs/local-verification/PARALLEL_SIMULATION_FIX.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-local-verification-parallel_simulation_fix-parallel-match-simulation-correction--2026-12-03"></a>
### Parallel match simulation correction — 2026-12-03

<a id="source-docs-local-verification-parallel_simulation_fix-reproduced-cause"></a>
#### Reproduced cause

Before the fix, ten managers each sending one `next` request produced **50 matches rather than 5**: the shared room advanced ten matchdays. Repeated requests advanced further rounds. The client watched only `season.last`, so later broadcasts replaced earlier playback or left slower managers unable to play matches after the room finished. SSE also wrote to sockets while holding the simulation lock, allowing a slow connection to delay everyone.

<a id="source-docs-local-verification-parallel_simulation_fix-resulting-behavior"></a>
#### Resulting behavior

- Each matchday is generated once under the existing room lock and cached with its table, caps, upcoming fixtures and immutable scorecard range.
- Every manager has a persisted position. Their next request consumes exactly the next saved matchday, or generates it if nobody has reached it. A fast manager can finish without advancing anyone else's position. All managers reaching the same position receive identical scores and standings.
- Requests include the expected position. Duplicate taps, repeated requests and stale tabs cannot accidentally advance another matchday. The client also disables simulation controls while its request is pending.
- SSE updates never start or replace playback. The initiating HTTP response selects that phone's match, so ordering between the response and SSE is safe.
- Visibility/network recovery reconnects the stream; request failure reconnects without resetting the season. Last-match replay and played-match history allow recovery after refresh or a lost response.
- Slow socket writes occur outside the room lock, with a bounded write timeout. Matchday generation remains serialized within a room; different users watch concurrently.
- Round caches, positions, engine state and profile updates use the existing atomic room/session persistence. An interrupted batch rolls back.

<a id="source-docs-local-verification-parallel_simulation_fix-solo-and-playback-corrections"></a>
#### Solo and playback corrections

Solo `playOne()` also contained an automatic loop that played the entire remaining season after elimination. A regression reproduced four advances from one Play action. That loop is removed: one action plays one matchday, and Play can watch the next fixture even when your team is not participating. Only the explicit simulation buttons fast-forward. The regression now observes one advance and opens the requested fixture.

WebKit reproduced a timed summary modal intercepting a scorecard tap. The automatic 1.1-second popup is removed. Summary and Post are still available through explicit buttons. Browser coverage waits 1.5 seconds after a match, checks that no modal appeared, then opens the scorecard and follows Summary → Continue → Post → Close manually.

<a id="source-docs-local-verification-parallel_simulation_fix-existing-rooms-and-scope"></a>
#### Existing rooms and scope

Rooms created by older versions adopt their current authoritative position as the starting point. Existing matches and scorecards are preserved; previously skipped playback is available through played-match history. Earlier standings snapshots cannot be reconstructed retroactively without rerunning the old season, so they are not invented. Refresh old tabs after deployment: clients without `expectedStep` receive a clear 409 instead of advancing unpredictably.

The change uses the current single Python process with room locks, as configured in `render.yaml`. Multiple independent server replicas would need shared database coordination; that deployment is not verified. Physical phones, production PostgreSQL and live mobile networks have not been tested. No production data or Render settings were changed.

<a id="source-docs-local-verification-parallel_simulation_fix-verification"></a>
#### Verification

`tests/test_parallel_simulation.py` has nine regressions: ten concurrent managers; duplicate/stale retries; slow-player catch-up after completion; restart recovery; invalid positions; atomic rollback; existing-room migration; complete catch-up for 2–10 managers; and asserting that SSE writes do not hold the room lock. All nine pass.

The initial expanded full suite recorded **19/21 command groups passing**, including all **101 Python cases** and all nine Node groups. Its two browser failures were the intermittent invite startup timeout in Chromium and the reproduced automatic-popup race in WebKit. These initial failures remain in `results.json`; they are not relabelled as passing. Later targeted runs cover the final product changes.

The browser draft/series journey exercises two phone-sized viewports, simultaneous play, a double tap producing one request, one manager finishing while the other is still watching Match 1, refresh/replay, sequential Match 2 catch-up and historical replay. Final browser logs are named `browser-*-final-simulation.log`. A full Chromium rerun and the original full Firefox journey passed before the final solo corrections.

The initial full Chromium run failed at the previously observed auction invite startup timeout (`#mp-join-name` missing). It stopped before reaching the new simulation journey; its failure remains in `browser-chromium.log` and `results.json`. The full rerun passed, with a final-output excerpt in `browser-chromium-rerun.log`. This does not establish the cause or correction of that separate intermittent startup failure.

<a id="source-docs-local-verification-parallel_simulation_fix-follow-up-concurrent-load-and-retired-team-logos--2026-12-04"></a>
#### Follow-up: concurrent load and retired-team logos — 2026-12-04

The invite startup failure was reproduced under four simultaneous browser launches: asset requests received `ERR_CONNECTION_REFUSED` because the threaded local server accepted only five queued connections. Raising its request backlog to 128 removes that burst failure in the checks below; it does not add server replicas or shared-process coordination.

During a season, match progress is private to each manager while match results remain shared. SSE now suppresses duplicate full-room snapshots when only another manager's private cursor changes. Shared actions still publish updates. The browser harness checks this along with the per-manager cursor and scores.

`tests/test_parallel_simulation.py` now has **14 passing regressions**, including same-manager duplicate retries, overlapping “Sim all” and “Play match,” separate rooms, shared/public revisions, and storage rollback. `tests/browser_sync.py` passed all requested paths in **Chromium with 10 independent mobile-sized clients** (74 matches, five shared first-round fixtures), and **Firefox and WebKit with four clients each** (13 matches, two shared first-round fixtures per run). In each run it checks duplicate taps, fast/slow clients, SSE arriving before the initiating response, a response deliberately lost after the server commits, refresh/replay, catch-up, final standings/champion equality, and one-time profile records. All runs report zero unexpected console/network errors. Single-match playback measured 0.95–3.31s in the 10-client Chromium run, 0.75–1.91s in Firefox, and 0.99–3.33s in WebKit; explicit batch simulation measured separately. Logs and structured results are `sync-{chromium-10,firefox-4,webkit-4}.*`.

The five retired-team assets are now actual franchise logos in their existing asset paths: KTK, Gujarat Lions, Deccan Chargers, Pune Warriors India and Rising Pune Supergiant. Tests decode the files on light and dark backgrounds and render them through the actual badge component, verifying the logo itself is not clipped by the old shield shape. Historical full-name variants for Pune Warriors India, Rising Pune Supergiants and Deccan Chargers Hyderabad resolve to the canonical saved-team names. Source pages and exact original asset URLs are in `app/icons/teams/README.md` and `sources.json`.

The above are isolated local tests. They do not verify production PostgreSQL/live networks, physical phone behavior, or multiple deployed server processes. Keep Render manual as requested.

<a id="source-docs-local-verification-parallel_simulation_fix-follow-up-action-retries-across-multiplayer-modes--2026-12-04"></a>
#### Follow-up: action retries across multiplayer modes — 2026-12-04

Identical in-flight room actions from one browser are now coalesced by the client. Identical pending trade offers are also idempotent on the server, covering separate tabs/devices and retries. Venue selection no longer changes the displayed team sheet optimistically; the room view updates only after the server accepts it.

The parallel match test now covers native **head-to-head (2 humans), mini league (3 humans plus the fourth league side), and full league (6 humans)** simulation rules. All 15 tests in `tests/test_parallel_simulation.py` and all 25 stabilization tests passed. A cross-client duplicate-trade regression passed, as did all five online service/HTTP lifecycle tests. The complete local browser stability journey passed in Chromium, Firefox and WebKit, with zero unexpected browser/network errors; it exercises a multiplayer auction, the auction-to-league handoff, overlapping trade clicks, lineups, parallel play, completion, and refresh. No production services were changed.

Final targeted verification of the complete changes passed in **Chromium, Firefox and WebKit**, using `tests/browser_flows.py --draft --online --stability`. Each engine completed the solo draft/season/scorecard/manual-summary/save journey, parallel phone-sized multiplayer draft/series/replay/catch-up journey, and the custom auction/trade/shared-league/final/refresh journey. Each reported **zero unexpected console/network errors**. Exact commands and final logs are in `final-simulation-results.json`. The final solo elimination regression also passes in `solo-save-final.log`.

<a id="source-docs-local-verification-recheck"></a>
## Local verification recheck — 2026-12-03

Original source: `docs/local-verification/RECHECK.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-local-verification-recheck-local-verification-recheck--2026-12-03"></a>
### Local verification recheck — 2026-12-03

This was an earlier recheck. See [the subsequent simulation corrections and final targeted results](#source-docs-local-verification-parallel_simulation_fix) for the latest work.

Verified product commit: `29cae3e`. No product code was changed. No sign-in, push, Render operation or production database was used.

`python -B -X utf8 tools/verify_local.py` completed with **19/20 groups passing**. All 92 Python test cases, the rating audit and nine Node suites passed. Full Firefox (203.992 s) and WebKit (145.643 s) browser journeys passed.

Chromium failed after 127.592 s during the stabilization journey: the auction invite page did not expose `#mp-join-name` within 30 seconds (`tests/browser_flows.py:172`). Its preceding solo, pool, multiplayer auction and online draft journeys completed. The full failure is preserved in `browser-chromium.log`; `results.json` retains the failure rather than replacing it with a retry.

A separate focused Chromium stabilization retry passed the custom auction, chat, private watchlist, mobile controls, removal/revocation, auction-to-league transfer, final results and refresh with zero unexpected browser errors. The root cause of the original invite timeout remains unresolved. This is an intermittent browser invite/startup failure, not a verified fix; it may originate in application startup or the harness.

This recheck does **not** establish that everything works. The earlier reports' 20/20 figures describe the earlier run; this recheck is the latest verdict. Admin settings still call an absent `/api/admin` backend, and `/api/merge` still returns a placeholder `games: 0`. Real PostgreSQL, external sign-in, physical devices, long-duration load and remote deployment remain unverified.

<a id="source-docs-multiplayer-investigation-2026-12-01"></a>
## Multiplayer investigation and fixes

Original source: `docs/multiplayer-investigation-2026-12-01.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-multiplayer-investigation-2026-12-01-multiplayer-investigation-and-fixes"></a>
### Multiplayer investigation and fixes

Investigation date: 1 December 2026, Asia/Kolkata. Requested games: 30 November
2026, rooms **RAECH7** and **ADHZKZ**.

Nine reproducible multiplayer problems were fixed locally. The friends' original
game records were not recovered, so these findings establish product bugs rather
than which problems those particular players encountered. Changes are not deployed.

<a id="source-docs-multiplayer-investigation-2026-12-01-original-game-records"></a>
#### Original game records

The initial live check returned the following:

| Source | Observed result |
| --- | --- |
| [Room RAECH7](https://powerplay-62mk.onrender.com/api/auction/room?code=RAECH7) | HTTP 404, `Auction room not found.` |
| [Room ADHZKZ](https://powerplay-62mk.onrender.com/api/auction/room?code=ADHZKZ) | HTTP 404, `Auction room not found.` |
| [Service health](https://powerplay-62mk.onrender.com/health) | HTTP 200, `rooms: 0`, `onlineRooms: 0`, `storage: sqlite`; response timestamp corresponds to 1 December 2026 at 04:40:26 IST |
| Local `.data/auctions.sqlite3` | One different room, PV453T, with one manager named Host |
| Local `.data/online.sqlite3` | No rooms or sessions |

The first hosted request showed Render's wake-up page before the service became
healthy. This proves a startup delay during this investigation, not during the
friends' games.

The repository's `render.yaml` specifies a free service without a persistent disk.
`server.py` defaults both SQLite files to `.data` in the application directory.
Container replacement or deployment is therefore a plausible explanation for the
missing rooms. The actual dashboard settings, environment overrides, deployment
history and backups have not been inspected. The dashboard requires sign-in; the
Render plugin was not connected during this investigation.

<a id="source-docs-multiplayer-investigation-2026-12-01-reproduced-problems-and-local-fixes"></a>
#### Reproduced problems and local fixes

| Problem | What players could experience | Fix and evidence |
| --- | --- | --- |
| A saved room blocked another invite | A new friend's invite silently left the player in the previous room | Invites to different rooms now open; known private seats resume through Saved rooms. Client regression failed before the fix; a second invite was verified in the browser. |
| Responses from the previous room overwrote the selected room | Switching rooms during a slow request could display another auction's state | Room updates must match the currently selected code. An asynchronous client regression failed before the fix and now passes. |
| RTM changed ownership but left the displayed winner unchanged | A player could join MI's squad while the live sale still said CSK won | Completing a sale synchronizes the leading franchise and manager. Server regression failed before the fix and now passes. |
| RTM was accepted at or after its deadline before the worker tick | Outcome depended on whether a late click or the background worker ran first | The action checks the server deadline, finalizes the original winner and rejects the late RTM without spending a card. Boundary regression failed before the fix and now passes. |
| RTM could resolve while the auction was paused | Pausing did not consistently freeze the decision | Server rejects paused decisions; the dialog disables both choices and updates on pause/resume. Server regression failed before the fix; server and client regressions now pass. |
| Restart expired pending RTM immediately | A server interruption could remove the manager's chance to decide | Restored, unpaused RTM decisions receive a fresh 12 seconds. Paused decisions keep their remaining duration. Restart regressions cover both cases. |
| Guests saw a host-only Next Player button | Clicking an apparently available control produced a permission error | Both initial sale screens and live updates hide this control from guests. Client checks verify guest and host behavior. |
| Auto-bid sent requests outside active bidding | RTM, pauses and delayed callbacks could trigger rejected bid requests | Auto-bid checks the current room, lot, phase, pause, pass and gavel state before queued requests. Setting a ceiling while paused arms it without sending a bid. Client regressions and a browser pause check pass. |
| Paused auctions still said Bidding is active | Managers could mistake a paused room for a broken bid button or clock | Initial and live displays now state that the auction is paused and waiting for the host. Verified in client checks and the browser. |

<a id="source-docs-multiplayer-investigation-2026-12-01-validation"></a>
#### Validation

- `python -B -X utf8 tests/auction_2026_server.py`: **37 tests passed**.
- `python -B -X utf8 tests/test_auction_http.py`: passed, using disposable databases.
- `node tests/auction-2026.mjs`: passed, including new client regressions and the
  existing two complete 74-match season flows.
- `node tests/auction-sets.mjs`: passed.
- `node tests/franchise-theme.mjs`: passed.
- `git diff --check`: passed.
- Browser checks against an isolated local server: two separate manager identities,
  invite join, readiness, synchronized start/pause, paused refresh recovery, a
  different invite after a saved room, completed auction, clear paused messaging,
  and an armed auto-bid that did not bid while paused. No browser console errors
  were observed in the checked flows.

The full Playwright browser suite was not run: its Python dependency is absent.
The browser checks above used the available browser-control tool instead. No
production room was created, altered or restarted by these local tests.

<a id="source-docs-multiplayer-investigation-2026-12-01-remaining-priorities"></a>
#### Remaining priorities

1. **Recover evidence before redeploying.** Inspect Render deployment logs and any
   available backups. Original players' browsers may retain a partial room
   snapshot in `powerplay_auction_v9`; `powerplay-private-rooms-v1` contains private
   seat credentials, not a full backup. Protect those credentials when exporting.
2. **Make hosted storage durable.** Verify the actual Render settings and put both
   SQLite databases on persistent storage, with backups. Local persistence cannot
   preserve files that the hosting platform discards. No paid plan or hosting
   configuration was changed during this task.
3. **Record failures for future playtests.** Current auction history records
   successful bids, sales and unsold lots, but lacks structured tracking for
   rejected actions, connection interruptions and browser exceptions. Add bounded
   diagnostics with room, action, timestamp and error category, excluding private
   tokens and chat contents, before the next playtest.
4. **Deploy and verify these fixes after preserving available data.** A passing
   local check does not establish that the hosted game contains these changes.

<a id="source-docs-project-work-report-2026-11-30"></a>
## Powerplay Project Work Report

Original source: `docs/project-work-report-2026-11-30.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-project-work-report-2026-11-30-powerplay-project-work-report"></a>
### Powerplay Project Work Report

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

<a id="source-docs-project-work-report-2026-11-30-1-original-requirements-and-how-the-scope-developed"></a>
#### 1. Original requirements and how the scope developed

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

<a id="source-docs-project-work-report-2026-11-30-2-current-architecture-and-main-files"></a>
#### 2. Current architecture and main files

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

<a id="source-docs-project-work-report-2026-11-30-3-ui-overhaul-and-franchise-immersion"></a>
#### 3. UI overhaul and franchise immersion

<a id="source-docs-project-work-report-2026-11-30-overall-presentation"></a>
##### Overall presentation

The UI was changed to a dark slate/navy clubhouse presentation, replacing the
green-dominant direction you disliked. The implementation uses consistent cards,
panels, spacing, borders, buttons and responsive layouts rather than introducing
a new frontend framework.

The interface was updated across the auction, squad, team-sheet, matchday,
statistics and related tool surfaces. Existing game flows were retained while
their presentation was changed.

<a id="source-docs-project-work-report-2026-11-30-team-specific-appearance"></a>
##### Team-specific appearance

The selected franchise controls the theme throughout the supported game screens,
including the transition from auction into the tournament. For example, SRH uses
orange and dark accents; MI uses blue and gold; CSK uses yellow and blue; KKR uses
purple and gold. All ten current franchises have theme definitions.

`app/franchise-theme.mjs` supplies shared theme values. Theme propagation and
selected-control text contrast are covered by automated checks for all ten teams.
This makes the selected franchise visible beyond the initial team-selection card.

<a id="source-docs-project-work-report-2026-11-30-original-logos"></a>
##### Original logos

The ten current IPL team logos are stored as SVG assets under `app/icons/teams/`.
Their source URLs are recorded in `app/icons/teams/sources.json` and point to the
official IPL team-asset endpoints on `iplt20.com`.

<a id="source-docs-project-work-report-2026-11-30-card-and-control-fixes"></a>
##### Card and control fixes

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

<a id="source-docs-project-work-report-2026-11-30-4-auction-formats-squads-and-purse-rules"></a>
#### 4. Auction formats, squads and purse rules

<a id="source-docs-project-work-report-2026-11-30-2026-retentions-replay"></a>
##### 2026 Retentions Replay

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

<a id="source-docs-project-work-report-2026-11-30-mega-2026"></a>
##### Mega 2026

The eligible roster lists were updated to the supplied latest 2026 squads. The
retention-selection list is rendered again, addressing the missing-player-list
problem you reported after the UI changes.

Mega retains its own ₹120 Cr setup and retention deduction rules. Its configured
capped retention deductions are ₹18/14/11/18/14 Cr, with ₹4 Cr for an uncapped
retention. These mechanics are distinct from refunding an existing Replay contract.

<a id="source-docs-project-work-report-2026-11-30-full-and-legacy-formats"></a>
##### Full and Legacy formats

Full 2026 remains a fresh modern auction format. Legacy/all-time selections remain
separate from the official current squads. Historical player cards retain their
specific card year; they are not relabelled as an official 2026 performance.

<a id="source-docs-project-work-report-2026-11-30-pool-expansion"></a>
##### Pool expansion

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

<a id="source-docs-project-work-report-2026-11-30-5-player-statistics-reconstruction-and-corrections"></a>
#### 5. Player-statistics reconstruction and corrections

<a id="source-docs-project-work-report-2026-11-30-performance-sources"></a>
##### Performance sources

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

<a id="source-docs-project-work-report-2026-11-30-what-was-rebuilt"></a>
##### What was rebuilt

Statistics were reconstructed by player registry identity and season, including
matches, batting innings, balls faced, runs, dismissals, fours, sixes, bowling
innings, legal bowling balls, conceded runs and credited wickets.

Derived figures use the corresponding season totals: batting average uses
dismissals, strike rate uses balls faced, and economy uses legal balls bowled.
Overs are displayed in cricket notation rather than interpreted as decimal overs.
Missing records and zero denominators use appropriate empty/dash states.

The fixes distinguish career totals from season totals. Card labels identify the
season being shown; rolling ability evidence is not inserted into those numbers.

<a id="source-docs-project-work-report-2026-11-30-examples-you-raised"></a>
##### Examples you raised

| Card | Incorrect value reported during the conversation | Audited 2026 runs |
| --- | ---: | ---: |
| Heinrich Klaasen | 2,104 | 624 |
| Sai Sudharsan | 2,515 | 722 |
| Vaibhav Sooryavanshi | 1,028 | 776 |

The incorrect examples corresponded to career-total presentation instead of the
intended season sample. The investigation also established an earlier local stale
browser build, so correcting the data and verifying the loaded asset version were
both necessary.

<a id="source-docs-project-work-report-2026-11-30-delivery-edge-cases"></a>
##### Delivery edge cases

- Wides do not count as balls faced.
- No-balls count as balls faced but not as legal bowling balls.
- Byes, leg-byes and penalty runs are excluded from bowler-conceded runs.
- Run-outs are not credited as bowler wickets.
- Retired-hurt events are not counted as dismissals.
- Non-boundary running fours/sixes are not recorded as boundary hits; the independent
  ZIP audit identified 29 such shots.
- Super overs are excluded consistently from the displayed season records.

<a id="source-docs-project-work-report-2026-11-30-audit-coverage"></a>
##### Audit coverage

The current database contains **3,452 base cards plus 410 modern cards**, or
**3,862 stored card records**. There are **3,564 unique player-season identities**
after overlap and aliases are accounted for. These figures describe cards and
player-seasons, not 3,862 different people.

The independent ZIP-based audit checked all 3,862 cards, 11 fields per card and
3,564 season records, with **zero recorded errors**. The generated rating audit
also verifies that rating generation has not changed the displayed season totals.

<a id="source-docs-project-work-report-2026-11-30-6-rating-revisions-and-why-earlier-approaches-were-replaced"></a>
#### 6. Rating revisions and why earlier approaches were replaced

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

<a id="source-docs-project-work-report-2026-11-30-7-current-rating-methodology"></a>
#### 7. Current rating methodology

<a id="source-docs-project-work-report-2026-11-30-research-used"></a>
##### Research used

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

<a id="source-docs-project-work-report-2026-11-30-common-contribution-unit"></a>
##### Common contribution unit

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

<a id="source-docs-project-work-report-2026-11-30-ability-history-and-small-samples"></a>
##### Ability history and small samples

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

<a id="source-docs-project-work-report-2026-11-30-display-scale-and-ovr"></a>
##### Display scale and OVR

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

<a id="source-docs-project-work-report-2026-11-30-coverage-and-current-example"></a>
##### Coverage and current example

All 3,862 card records were processed and audited. Bumrah's current 2026 OVR is
**96**, obtained from the same model as every other player.

There are **79 modern players without usable evidence in the six-season IPL window**.
They remain visibly unrated. Supplying invented values or importing incomparable
international/domestic rankings would not make those ratings reliable.

Wicketkeeping and fielding skill, opponent quality, batting position, required run
rate, injuries, tracking data and non-IPL performances are not modelled in this
rating version. These limits are also stated in `docs/rating-model.md`.

<a id="source-docs-project-work-report-2026-11-30-8-rating-validation-and-reliability-evidence"></a>
#### 8. Rating validation and reliability evidence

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

<a id="source-docs-project-work-report-2026-11-30-9-simulation-engine-improvements"></a>
#### 9. Simulation engine improvements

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

<a id="source-docs-project-work-report-2026-11-30-calibration-results-and-their-dates-within-the-work"></a>
##### Calibration results and their dates within the work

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

<a id="source-docs-project-work-report-2026-11-30-10-single-player-controls-and-statistics-section"></a>
#### 10. Single-player controls and Statistics section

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

<a id="source-docs-project-work-report-2026-11-30-11-auction-preparation-and-franchise-tools"></a>
#### 11. Auction preparation and franchise tools

<a id="source-docs-project-work-report-2026-11-30-player-comparison"></a>
##### Player comparison

Compare exact card seasons and their statistics side by side. Missing records stay
empty rather than silently receiving career totals. Ratings now come from the same
current model used elsewhere.

<a id="source-docs-project-work-report-2026-11-30-private-shortlist-and-budgets"></a>
##### Private shortlist and budgets

Maintain personal targets with a maximum planned price. Shortlist alerts identify
when a target reaches the lot. Notes do not submit bids and are not shared with
other managers.

<a id="source-docs-project-work-report-2026-11-30-owned-playing-xii-planner"></a>
##### Owned playing XII planner

Choose and reorder twelve contracted players, including the Impact Player. The
planner can pick a strong legal XII and validates ownership, unique selections,
at most four overseas players, a wicketkeeper and five qualifying bowlers. Bowling
eligibility requires at least 60 recorded legal deliveries for the selected card.

The old fallback of filling an incomplete side with unowned players was removed.
Auction completion can purchase affordable available players at base price when
that permits a legal side. It explains incomplete teams when purse/availability
constraints prevent completion.

<a id="source-docs-project-work-report-2026-11-30-lot-previews-and-auction-reports"></a>
##### Lot previews and auction reports

Current-lot previews help assess squad fit. Reports show contracted spending,
remaining purse, squad size, overseas contracts and squad needs.

Value comparisons use actual comparable purchases: the same role, within three
rating points, with at least three peer purchases. They are auction-price
comparisons, not guaranteed market valuations or performance predictions.

<a id="source-docs-project-work-report-2026-11-30-history-and-saved-rooms"></a>
##### History and saved rooms

Room members can review private auction events, bids and sales. Solo history stays
with the local save. Saved-room entries preserve the private credential needed to
resume that browser's seat.

<a id="source-docs-project-work-report-2026-11-30-12-multi-season-franchise-career"></a>
#### 12. Multi-season franchise career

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

<a id="source-docs-project-work-report-2026-11-30-13-multiplayer-authority-recovery-and-privacy"></a>
#### 13. Multiplayer authority, recovery and privacy

<a id="source-docs-project-work-report-2026-11-30-server-side-rules"></a>
##### Server-side rules

The server loads canonical auction formats and validates retained ownership,
releases, bid increments, deadlines, funds, squad limits and host permissions.
A client cannot make itself rich or replace the auction pool by submitting edited
franchise data.

<a id="source-docs-project-work-report-2026-11-30-manager-identity"></a>
##### Manager identity

Create/join produces a private session token. Public player IDs alone cannot
authorise actions. Tokens are sent in the Authorization header, stored hashed on
the server and omitted from public room state and history.

<a id="source-docs-project-work-report-2026-11-30-room-continuity"></a>
##### Room continuity

The server owns AI turns, clocks, sales and lot advancement. An auction is no longer
dependent on the host browser remaining open. An active manager can become host
after the previous host is absent for 35 seconds. Host pause/resume permissions
are enforced.

The client reconnects on refresh/focus, stops superseded polling loops, aligns its
timer to server timestamps and clears an auto-bid ceiling when the lot changes.

<a id="source-docs-project-work-report-2026-11-30-persistence"></a>
##### Persistence

Room state and complete history are written transactionally to SQLite. The default
database is `.data/auctions.sqlite3`. Server restart restores rooms and refreshes
active clocks. Storage errors do not leave successful-looking in-memory purchases.

The `.data` directory is excluded from Git, Docker build context and public HTTP
access. Private project/storage directories are not exposed as static website
assets. Static responses use cache revalidation; API responses use no-store
behaviour. MIME mappings support JavaScript modules and SVG assets.

<a id="source-docs-project-work-report-2026-11-30-limits-to-recovery"></a>
##### Limits to recovery

Browser local storage holds the manager's private room credential. Clearing that
storage loses the credential for that seat. An invitation code does not grant an
existing manager's identity. Old pre-token rooms do not gain compatible credentials
retroactively.

SQLite room service currently assumes one server process/instance. Multiple
replicas need shared transactional storage and coordinated auction clocks.

<a id="source-docs-project-work-report-2026-11-30-14-tests-and-verification-status"></a>
#### 14. Tests and verification status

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

<a id="source-docs-project-work-report-2026-11-30-15-github-history-and-delivery"></a>
#### 15. GitHub history and delivery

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

<a id="source-docs-project-work-report-2026-11-30-16-render-investigation-and-current-deployment-boundary"></a>
#### 16. Render investigation and current deployment boundary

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

<a id="source-docs-project-work-report-2026-11-30-current-hosting-configuration"></a>
##### Current hosting configuration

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

<a id="source-docs-project-work-report-2026-11-30-17-important-remaining-limitations"></a>
#### 17. Important remaining limitations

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

<a id="source-docs-project-work-report-2026-11-30-18-documentation-and-evidence-index"></a>
#### 18. Documentation and evidence index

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

<a id="source-docs-project-work-report-2026-11-30-19-current-delivery-position"></a>
#### 19. Current delivery position

The application work is pushed through **b602fd0**. The UI, team themes, corrected
season statistics, auction formats, larger pools, franchise tools, room persistence,
Statistics tables and current rating model are present in the repository. Current
data/model and application checks listed above passed within their stated scope.

The immediate operational follow-up is to deploy that commit on Render, verify
the live asset/feature version, and provision persistent storage if auction rooms
must survive deployments. Missing-data players and the documented model limits
should remain visible rather than being hidden behind claims of perfect accuracy.

<a id="source-docs-rating-model"></a>
## Player rating model: context-runs-v1

Original source: `docs/rating-model.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-rating-model-player-rating-model-context-runs-v1"></a>
### Player rating model: context-runs-v1

Every card from 2008–2026 uses this model. It replaces weighted averages of runs,
average, strike rate and wicket totals, and removes selection of a player's best
seasons. Ratings are game estimates of IPL contribution, not official ICC ratings.

<a id="source-docs-rating-model-research-basis"></a>
#### Research basis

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

<a id="source-docs-rating-model-contribution-rather-than-arbitrary-statistic-weights"></a>
#### Contribution rather than arbitrary statistic weights

The supplied 1,243-match archive is the performance source. A baseline is estimated
for season, innings, phase (overs 1–6, 7–15, 16–20), wickets lost (0–2, 3–5, 6+),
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

<a id="source-docs-rating-model-ability-and-uncertainty"></a>
#### Ability and uncertainty

All performances in the six-season window ending at the card's season count.
For each discipline, contribution and exposure are weighted by `decay ** age`.
The posterior rate is `weighted contribution / (weighted exposure + prior)`.
The prior is league-average contribution (zero), not a default invented player
score. Sparse observations therefore move toward the league norm. Nobody receives
a name-, reputation- or price-specific adjustment.

Separate batting and bowling decay/prior parameters are selected using training
years 2011–2020 and development years 2021–2022. The finite search grid is decay
0.5/0.65/0.8/0.9/1.0 and prior 30/60/120/240/480 deliveries. The five best training
candidates advance to development selection. Test years 2023–2026 are evaluated
once after selection. Equal player-season error is used, including part-time
players with at least 30 target-season attempts. The committed report contains
the parameters, candidate results, errors, and cohort sizes.

The displayed uncertainty range uses an approximate normal posterior with
delivery variance estimated through 2020. Deliveries are not truly independent,
so these ranges are precision indicators, not empirically calibrated coverage
guarantees. `Limited evidence` means less than half of the posterior information
comes from the weighted observed sample.

<a id="source-docs-rating-model-one-display-scale"></a>
#### One display scale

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

<a id="source-docs-rating-model-validation-and-boundaries"></a>
#### Validation and boundaries

`tools/data/rating-validation.json` contains the 2023–2026 held-out comparisons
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


<a id="source-docs-rating-model-previous-model-version-powerplay-ovr-v6"></a>
#### Previous model version: powerplay-ovr-v6

The current implementation is `tools/rating_model.py`. Version 6 adds a retrospective season-only batting contribution floor for at least 150 runs and 100 balls, based on season average and era-relative scoring rate, capped at 87. Team wins, names and franchise identity are not inputs. The separate predictive/auction evaluation context does not apply this floor: backtesting all 1,536 samples retains Spearman 0.1474 versus career 0.1444 and recent-season 0.1152. This is a gameplay presentation adjustment, not evidence of improved prediction. `tools/rate_cricsheet.py` regenerates base and auction cards plus their pool/retention copies together. The versioned audit checks all 3,859 cards.


<a id="source-docs-rating-model-current-model-version-powerplay-ovr-v7"></a>
#### Current model version: powerplay-ovr-v7

Version 7 retains the source evidence, shrinkage, confidence, and v6 season contribution floor. It adds a monotonic batting display calibration of `min(5, max(0, (score - 65) * 0.2))` points before rounding/capping. Bowling is unchanged. Historical squads keep their real role composition; no team/year-specific player or rating is invented. Base/2026 cards and mirrored pool/retention entries are regenerated together. See [the current balance report](#source-docs-player_rating_balance_report-current-v7-performance-based-calibration) and [every draft pack](TEAM_SEASON_RATING_BALANCE.csv) for the measured distributions. This is a gameplay scale calibration, not a claim of newly improved predictive accuracy.


<a id="source-docs-rating-model-team-season-gameplay-floor"></a>
#### Team-season gameplay floor

The performance model remains v7. A separate `team-season-six-v1` layer guarantees three specialist batters and three specialist bowlers rated 80+ per playable pack, with minimums 84/82/80 for the top three in each discipline. It retains original ratings and match strengths, applies the existing bounded rating-strength translation, and restores originals before rebuilding. It does not alter source statistics, roles, preferred positions or card identities. [Policy, source boundaries and verification](#source-docs-player_rating_balance_report) describe the distinction.

<a id="source-docs-simulation-model"></a>
## Single-player controls and match model

Original source: `docs/simulation-model.md`. Historical/source material retained in this consolidated report.

<a id="source-docs-simulation-model-single-player-controls-and-match-model"></a>
### Single-player controls and match model

Selected chips now use a solid franchise accent, contrasting dark text and a checkmark. The same state applies to home/away XIs, toss calls, bowling plans and matchday results. Selected-toggle text contrast is checked for all ten franchise palettes. New single-player drafts receive three rerolls; existing saved drafts retain their remaining count.

<a id="source-docs-simulation-model-match-strengths"></a>
#### Match strengths

`tools/build_simulation_model.py` reads the supplied Cricsheet ZIP and produces batting and bowling factors for each player-season in the powerplay, middle overs and death overs. The phase reference distributions and role priors use the archive's 2022–2026 deliveries. Match strengths use runs per ball, dismissal frequency, conceded runs per legal ball and credited wickets per legal ball. A forty-ball batting prior and sixty-ball bowling prior in each phase keep small samples from producing extreme strengths. Missing samples use role priors and remain unrated on the visible cards.

The engine no longer gives a special scoring floor, wicket protection or breakout bonus to players merely because their rating is below 82. A small match-day variation applies equally to all players. Run probabilities are tilted to the desired mean with a numerical solve, replacing the old linear approximation. Final partial overs and chases won on a wide are included in the result accounting. Credited dismissals and run-outs now have separate probability components, so increasing bowling strength does not also increase the underlying run-out risk. Both batters at the crease record an innings, including a non-striker who finishes on zero balls.

Venue, handedness, matchups, home/away team sheets, toss calls, bowling plans, batting position, chemistry and match situation continue to affect play. The same seed and model replay the same match. An older saved season is rebuilt using the updated engine on resume, so its recalculated results can differ from the old model.

<a id="source-docs-simulation-model-retrospective-checks"></a>
#### Retrospective checks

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

<a id="source-docs-simulation-model-rebuilding-and-verifying"></a>
#### Rebuilding and verifying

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


<a id="source-docs-simulation-model-season-statistics"></a>
#### Season statistics

The former Caps tab is now Statistics. Runs, wickets, batting average, strike rate, economy, sixes, fours and highest scores each show five rows initially, with an independent More/Less control for the top ten. Batting-rate tables require 50 balls; the average table also requires three dismissals. Economy requires ten overs. These thresholds are shown beside the tables and empty tables explain when nobody qualifies.

Tallies include league and playoff matches and exclude super overs. The same fantasy card used for different teams is counted separately for each team. Batting averages use dismissals, not innings; no dismissals produces a dash. Highest scores preserve not-out stars. Bowler tables include best figures. Stored snapshots preserve the expanded tallies; old snapshots without enough dismissal data do not invent batting averages. Ordinary local saves reconstruct the full season from its seed, so their statistics are rebuilt from the scorecards.

Run `node tests/season-statistics.mjs` to verify totals, rate calculations, not-outs, qualifications, snapshot recovery and independent five/ten-row rendering.


<a id="version-history"></a>
<!-- VERSION_HISTORY_START -->

## Per-commit version history

This section is generated by [tools/build_version_guide.py](../tools/build_version_guide.py) from full Git history. Edit the other report sections normally; do not hand-edit this generated section.

Technical reasoning, source ownership and verification evidence are included elsewhere in this same report.

This snapshot contains **36 source commits**, newest first. Commit dates retain their recorded timezone. Merge changes are compared with the first parent; a root commit is compared with an empty tree.

Every entry includes its actual title/body and complete changed-file inventory. A title-only historical commit has no invented rationale or test claim. Added/deleted line counts are Git diff counts; binary files show `-`. Open the exact commit diff or its parent to inspect file contents, including deletions. Paths are compact text so the single report does not repeat long URLs for every file.

Generated commits titled `docs: refresh version guide` or beginning `docs: update report history for ` are excluded to avoid a recursive documentation loop. The [complete raw GitHub history](https://github.com/rahulpv333175/powerplay/commits/main/) still includes them. A document cannot embed its own final containing commit hash.

The main-push documentation workflow refreshes this file. Check links show GitHub checks; their existence alone does not mean tests passed. Test claims in authored commit bodies are preserved as authored claims, not independently reconstructed execution evidence.

## Commit index

| Change | Commit | Recorded date |
| --- | --- | --- |
| [docs: explain the project and feature implementation before development history](#commit-c248c703d764d3808fc2e00d9388f4ba32664f74) | c248c70 | 2026-12-09T20:51:49+05:30 |
| [docs: keep Actions titles concise and describe automatic report updates](#commit-e29144af09aa6c13436554c3614b7075570cced2) | e29144a | 2026-12-09T20:39:57+05:30 |
| [docs: consolidate reports and name Actions runs by their changes](#commit-95139f6014450704d7a282c88b1fe01ea5033539) | 95139f6 | 2026-12-09T20:39:05+05:30 |
| [docs: remove CI status line from README](#commit-85e11b5de098fd24d2e3e504430ddffebdd6b695) | 85e11b5 | 2026-12-09T20:30:53+05:30 |
| [feat: strengthen gameplay reliability and simulation with detailed engineering guides](#commit-20673388b9e4ce56812e7352e33ed2177ee0cc38) | 2067338 | 2026-12-09T20:07:51+05:30 |
| [feat: balance team-season packs and harden draft recovery](#commit-a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb) | a8aad07 | 2026-12-08T15:44:45+05:30 |
| [fix: persist local admin settings and stabilize gameplay](#commit-60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f) | 60ace4c | 2026-12-06T06:37:44+05:30 |
| [fix: keep match playback stable and correct all-time XIs](#commit-b60e80fbffb75f48575aa402ac0eb9b6eb3118a8) | b60e80f | 2026-12-04T19:30:25+05:30 |
| [Push latest workspace changes](#commit-1cb185e56ad526eec8eb12f55f1a3d3c5a068897) | 1cb185e | 2026-12-04T07:45:11+05:30 |
| [fix: deduplicate multiplayer actions across game modes \[skip ci\]](#commit-622c9bd7880b272ec84275d76acc03d30bd0429b) | 622c9bd | 2026-12-04T05:44:49+05:30 |
| [fix: stabilize parallel match playback and restore legacy logos \[skip ci\]](#commit-d71c7a84e102fdde6a3535b0c20ae8fe955adfab) | d71c7a8 | 2026-12-04T04:50:01+05:30 |
| [fix: prevent skipped matches and synchronize parallel play \[skip ci\]](#commit-6723f90090b83878174aab4e2a0a555047340e2c) | 6723f90 | 2026-12-03T19:12:08+05:30 |
| [Merge local gameplay fixes and verification \[skip ci\]](#commit-87cb85fdcebc0d87456a68cb8b99e15f72e5abd1) | 87cb85f | 2026-12-03T08:01:57+05:30 |
| [docs: record latest local verification and invite timeout](#commit-4cf3630499e15cf3b64936555627e2b8b1c78889) | 4cf3630 | 2026-12-03T08:00:06+05:30 |
| [fix: stabilize local gameplay and remove legacy auction](#commit-29cae3ea82a49068564d3a25bfb2ef1f6ac1c204) | 29cae3e | 2026-12-03T07:36:56+05:30 |
| [Fix room chat auto-scroll to bottom on new messages](#commit-40a1d2241471ced0277d68e2caba1aab2e059ec8) | 40a1d22 | 2026-12-01T14:21:28+05:30 |
| [Fix AI Bots checkbox persistence, show bot status in lobby, and prune empty teams in no-bot mode](#commit-b4e0fbf21e8b60329694056b5b80821a8776ef2a) | b4e0fbf | 2026-12-01T14:18:55+05:30 |
| [Add watchlist auto-bid sync, purse presets, multiplayer trades, MOTM scorecard, and tests](#commit-8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1) | 8f7bcd3 | 2026-12-01T14:00:10+05:30 |
| [Add league bridge, quick reactions, AI personalities, watchlist, trade window, analytics, and mobile bid bar](#commit-9d0caa95874865ef8177d4245c5dc166f384b16e) | 9d0caa9 | 2026-12-01T13:51:15+05:30 |
| [Add live-room host kick, 5s timer cue, and CI-gated Render deploy](#commit-c60c350d53955be832ccae9e15608c87c2629882) | c60c350 | 2026-12-01T13:32:09+05:30 |
| [Add host kick, gzip compression, accelerated round, spectator mode, custom lobby settings, awards, and inline validation](#commit-042ca878b0689a6d317aa8f76ce7336c8f6aca75) | 042ca87 | 2026-12-01T12:27:50+05:30 |
| [Add complete project report, diagrams, traceability CSV, and update GitHub README](#commit-5796a0412249d11e03600baf98d44a5f4aef378b) | 5796a04 | 2026-12-01T07:30:50+05:30 |
| [Add dual-backend Neon PostgreSQL persistence for multiplayer rooms](#commit-8a99812813549d4a13ea317ebe99f6335cdd9c20) | 8a99812 | 2026-12-01T07:12:43+05:30 |
| [Fix Playwright Chromium install on Ubuntu 24.04 in CI checks](#commit-112168c6df72ab752d42fe23aad600488eaba250) | 112168c | 2026-12-01T06:50:55+05:30 |
| [Overhaul multiplayer lobby/countdown, rebuild OVR v5, standardize player names, fix base prices &amp; sets, and verify E2E](#commit-5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41) | 5cbf20b | 2026-12-01T06:47:05+05:30 |
| [Fix live auction sets, lot controls, and online draft flows](#commit-a6f77c9354aca5bbe5337a12165e7bf7e27fa377) | a6f77c9 | 2026-11-30T22:08:44+05:30 |
| [Restore Draft/League multiplayer &amp; profile endpoints, add Python sim fallback, and wire multiplayer RTM UI](#commit-3c362b09672a8c41c3f25494effe2e6243f27db2) | 3c362b0 | 2026-11-30T21:27:06+05:30 |
| [Fix capped vs uncapped classification for 2026 squads](#commit-5930218731775deb8ca3149bdbf651e108adee05) | 5930218 | 2026-11-30T21:19:26+05:30 |
| [Revamp OVR system (v3), add RTM, confirmations, Compare search, Planner contrast, red wickets, and legacy logos](#commit-cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2) | cc3ec7e | 2026-11-30T21:08:40+05:30 |
| [Replace heuristic OVR with validated context-adjusted run contributions](#commit-b602fd030c3f0755af00611de588bc9308166a6b) | b602fd0 | 2026-11-30T18:57:12+05:30 |
| [Unify player ability ratings across all IPL seasons 2008-2026](#commit-c0ba4e92eabb213a7370226bcc721c371daa9084) | c0ba4e9 | 2026-11-30T18:26:00+05:30 |
| [Calibrate auction ability for economy and sustained performance](#commit-d9c795465ed78c96f15757829d400a70441f7cfe) | d9c7954 | 2026-11-30T18:22:40+05:30 |
| [Fix auction OVR with sustained recent IPL ability ratings](#commit-c42d1f3f999ed764aa52fe542d6c71f378fd1570) | c42d1f3 | 2026-11-30T18:19:15+05:30 |
| [Add SQLite room persistence, franchise career tools, calibrated sim, and tests](#commit-5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6) | 5c2e544 | 2026-11-30T17:38:08+05:30 |
| [Powerplay v1.0 Production](#commit-62ace7613eadb06235768d08c53eee3f46bf498d) | 62ace76 | 2026-11-19T02:31:11+05:30 |
| [Initial commit](#commit-4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a) | 4c1b0e1 | 2026-11-19T02:32:27+05:30 |

<a id="commit-c248c703d764d3808fc2e00d9388f4ba32664f74"></a>
## c248c70 — docs: explain the project and feature implementation before development history

- Exact commit: [c248c703d764d3808fc2e00d9388f4ba32664f74](https://github.com/rahulpv333175/powerplay/commit/c248c703d764d3808fc2e00d9388f4ba32664f74)
- Recorded author date: 2026-12-09T20:51:49+05:30
- Parents: [25e686d](https://github.com/rahulpv333175/powerplay/commit/25e686d8bd9c54ed8cdbb86bb1893e23238cdebc)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/c248c703d764d3808fc2e00d9388f4ba32664f74/checks)

### Authored explanation

```text
Start the single report with product goals, user journeys, and a feature-to-implementation map. Reorder current chapters into tools, architecture, data/rules, simulation, server reliability, UX, verification and operations. Move imported-document inventory, maintenance notes and working history after all current technical details. Preserve every existing anchor and the generated history section. Verification: all three documentation tests pass, project-first ordering is regression-checked, local links resolve, Markdown fences balance, existing anchors/history are preserved, and git diff --check passes. Documentation only; gameplay tests were not rerun.
```

### Changed files (2)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| docs/POWERPLAY_COMPLETE_REPORT.md | M | 496 | 347 |
| tests/test_version_guide.py | M | 11 | 0 |

<a id="commit-e29144af09aa6c13436554c3614b7075570cced2"></a>
## e29144a — docs: keep Actions titles concise and describe automatic report updates

- Exact commit: [e29144af09aa6c13436554c3614b7075570cced2](https://github.com/rahulpv333175/powerplay/commit/e29144af09aa6c13436554c3614b7075570cced2)
- Recorded author date: 2026-12-09T20:39:57+05:30
- Parents: [945271e](https://github.com/rahulpv333175/powerplay/commit/945271e89b979d685ea691b9245e0eabce55c69c)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/e29144af09aa6c13436554c3614b7075570cced2/checks)

### Authored explanation

```text
Use GitHub's native commit-subject and pull-request-title run names so detailed commit bodies do not become long Actions labels. Automatic report commits already include the exact source change. This changes workflow display naming only; the consolidated report and its update checks remain intact.
```

### Changed files (2)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 0 | 1 |
| .github/workflows/version-guide.yml | M | 0 | 1 |

<a id="commit-95139f6014450704d7a282c88b1fe01ea5033539"></a>
## 95139f6 — docs: consolidate reports and name Actions runs by their changes

- Exact commit: [95139f6014450704d7a282c88b1fe01ea5033539](https://github.com/rahulpv333175/powerplay/commit/95139f6014450704d7a282c88b1fe01ea5033539)
- Recorded author date: 2026-12-09T20:39:05+05:30
- Parents: [25636b0](https://github.com/rahulpv333175/powerplay/commit/25636b010a7e52bc33b595056e1d297df8bcd553)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/95139f6014450704d7a282c88b1fe01ea5033539/checks)

### Authored explanation

```text
Combine all 38 source documents and diagrams into one complete technical report, preserve historical material with provenance hashes, rebase references, and retain a short README entry point. Update only the embedded history section on future main pushes, protect technical content with regression tests, and name workflow runs/generated documentation commits after the source change. Verification: three documentation regression cases pass, all 226 local report links resolve, imported-content inventory and Markdown fences pass, history generation is deterministic, and git diff --check passes. Published past commit messages/hashes and historical Actions titles are retained; no gameplay logic changed.
```

### Changed files (44)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 1 | 0 |
| .github/workflows/version-guide.yml | M | 7 | 5 |
| DEPLOYMENT_GUIDE.md | D | 0 | 87 |
| FEATURE_HEALTH_REPORT.md | D | 0 | 40 |
| IMPROVEMENT_ROADMAP.md | D | 0 | 32 |
| MULTIPLAYER_EXPERIENCE_REVIEW.md | D | 0 | 67 |
| POWERPLAY_BUG_FIX_REPORT.md | D | 0 | 484 |
| POWERPLAY_COMPLETE_AUDIT.md | D | 0 | 64 |
| POWERPLAY_E2E_TEST_REPORT.md | D | 0 | 78 |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | D | 0 | 262 |
| POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md | D | 0 | 48 |
| PROJECT_CONTEXT.md | D | 0 | 246 |
| QA_TEST_REPORT.md | D | 0 | 41 |
| README.md | M | 9 | 94 |
| app/icons/teams/README.md | D | 0 | 15 |
| docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md | D | 0 | 23 |
| docs/DRAFT_BALANCE_ANALYSIS.md | D | 0 | 9 |
| docs/ENGINEERING_REFERENCE.md | D | 0 | 194 |
| docs/FLEXIBLE_POSITION_SYSTEM_REPORT.md | D | 0 | 22 |
| docs/GAMEPLAY_RELIABILITY_REPORT.md | D | 0 | 75 |
| docs/LIGHTWEIGHT_DRAFT_NOTES.md | D | 0 | 32 |
| docs/LOCAL_GAMEPLAY_RELEASE_NOTES.md | D | 0 | 127 |
| docs/MULTIPLAYER_EXPERIENCE_IMPROVEMENT_REPORT.md | D | 0 | 35 |
| docs/PLAYER_RATING_BALANCE_REPORT.md | D | 0 | 54 |
| docs/POWERPLAY_COMPLETE_REPORT.md | A | 6628 | 0 |
| docs/POWERPLAY_ENGINEERING_GUIDE.md | D | 0 | 691 |
| docs/SIMPLE_UX_FAILSAFES.md | D | 0 | 49 |
| docs/SIMULATION_VARIETY_AND_UI_REPORT.md | D | 0 | 49 |
| docs/TEAM_BALANCE_VERIFICATION.md | D | 0 | 32 |
| docs/VERSION_GUIDE.md | D | 0 | 1557 |
| docs/auction-features.md | D | 0 | 53 |
| docs/local-verification/PARALLEL_SIMULATION_FIX.md | D | 0 | 57 |
| docs/local-verification/RECHECK.md | D | 0 | 13 |
| docs/local-verification/consolidation-checks.json | A | 22 | 0 |
| docs/multiplayer-investigation-2026-12-01.md | D | 0 | 82 |
| docs/project-work-report-2026-11-30.md | D | 0 | 710 |
| docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md | D | 0 | 247 |
| docs/project_report/diagrams/multiplayer_bidding_sequence.mmd | D | 0 | 20 |
| docs/project_report/diagrams/rating_and_etl_pipeline.mmd | D | 0 | 7 |
| docs/project_report/diagrams/system_architecture.mmd | D | 0 | 29 |
| docs/rating-model.md | D | 0 | 155 |
| docs/simulation-model.md | D | 0 | 54 |
| tests/test_version_guide.py | M | 37 | 2 |
| tools/build_version_guide.py | M | 25 | 16 |

<a id="commit-85e11b5de098fd24d2e3e504430ddffebdd6b695"></a>
## 85e11b5 — docs: remove CI status line from README

- Exact commit: [85e11b5de098fd24d2e3e504430ddffebdd6b695](https://github.com/rahulpv333175/powerplay/commit/85e11b5de098fd24d2e3e504430ddffebdd6b695)
- Recorded author date: 2026-12-09T20:30:53+05:30
- Parents: [027bb74](https://github.com/rahulpv333175/powerplay/commit/027bb74d6930f422bf09818aefa9dd49196ec5d2)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/85e11b5de098fd24d2e3e504430ddffebdd6b695/checks)

### Authored explanation

```text
Why: Remove the CI-status text requested by the user. How: Delete only that README line. Verification: Reviewed the one-line diff and git diff --check passed. Compatibility: Documentation only; automated tests remain configured.
```

### Changed files (1)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| README.md | M | 0 | 1 |

<a id="commit-20673388b9e4ce56812e7352e33ed2177ee0cc38"></a>
## 2067338 — feat: strengthen gameplay reliability and simulation with detailed engineering guides

- Exact commit: [20673388b9e4ce56812e7352e33ed2177ee0cc38](https://github.com/rahulpv333175/powerplay/commit/20673388b9e4ce56812e7352e33ed2177ee0cc38)
- Recorded author date: 2026-12-09T20:07:51+05:30
- Parents: [a8aad07](https://github.com/rahulpv333175/powerplay/commit/a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/20673388b9e4ce56812e7352e33ed2177ee0cc38/checks)

### Authored explanation

```text
Why:
Keep Powerplay simple while recovering safely from duplicate actions, refreshes,
network failures and damaged saves. Give lower-rated cards credible good days
without removing the long-run advantage of stronger players. Document the
technical decisions and maintain factual per-commit history on GitHub.

How:
- Persist bounded mutation receipts and manager version floors in both room
  services; reject stale/reused references, synchronize pending/reconnect UI,
  and restore committed state on persistence failure.
- Preserve incompatible browser/database saves, isolate damaged rooms, keep
  bounded playback checkpoints and completion receipts, stop impossible draft
  retries, and strengthen startup/storage/dialog recovery.
- Explain unavailable controls, recover unfinished planner/trade fields without
  auto-submission, and record bounded payload-free HTTP error references.
- Introduce centered triangular match-day form and survival effects in engine 2,
  retain match-scoped batting/bowling form, calibrate scoring, and pin old saved
  seasons/explanations to engine 1 with exact legacy replay fixtures.
- Clarify auction action hierarchy and mobile targets with optional pool details.
- Add the 691-line engineering learning guide, source/test reference, historical
  report notice, commit-message template and deterministic version guide.
- Generate source-commit titles/bodies, dates, parents and complete file-change
  tables after main pushes; exclude generated bookkeeping commits to avoid loops.
- Extend GitHub checks to cover all current local core Python/Node suites.

Verification:
Latest gameplay matrix: 41/41 groups, 159 Python unittest cases, 18 Node suites,
two audits, Chromium full journey, Firefox/WebKit affected journeys and a
10-manager synchronization test. Successful browser runs recorded no unexpected
console/network errors. Earlier soak/performance results remain linked separately.
Controlled benchmark: weaker team wins 39 to 88 per 1,000; stronger skill remains
better on average. Existing 820-match archive calibration gates pass unchanged.
Six complete legacy replay hashes, old/new restoration, server/browser parity,
catalog immutability and multiplayer restart preservation pass.
Documentation generator regression passes for root/merge/delete/history cases,
bookkeeping exclusion, authored fenced notes and deterministic output. Validated
74 local document links, code fences and complete core CI-command coverage.
Evidence: docs/local-verification/simulation-ui-results.json and
 docs/local-verification/documentation-checks.json.

Compatibility and limits:
New seasons use engine 2; existing untagged seasons retain engine 1. No player
rating/catalog change or new product dependency. Recovery and journals are bounded.
Physical-device and live PostgreSQL/outage checks remain skipped at user request;
Docker could not start. The prior 200-cycle soak was not repeated for the latest
small UI/engine pass. No production deployment was performed. Passing tests cannot
prove absence of every bug; multi-process room coordination is not implemented.
```

### Changed files (192)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 8 | 0 |
| .github/workflows/version-guide.yml | A | 37 | 0 |
| .gitmessage | A | 11 | 0 |
| README.md | M | 10 | 1 |
| app/action-feedback.mjs | A | 11 | 0 |
| app/app.js | M | 93 | 18 |
| app/auction-features.mjs | M | 16 | 5 |
| app/auction.js | M | 81 | 68 |
| app/clubhouse.css | M | 7 | 0 |
| app/edit-drafts.mjs | A | 11 | 0 |
| app/online.js | M | 47 | 18 |
| app/privacy.html | M | 2 | 0 |
| app/saved-game.mjs | A | 51 | 0 |
| app/why.mjs | M | 2 | 2 |
| auction_service.py | M | 34 | 18 |
| db_store.py | M | 62 | 9 |
| diagnostics.py | A | 30 | 0 |
| docs/ENGINEERING_REFERENCE.md | A | 194 | 0 |
| docs/GAMEPLAY_RELIABILITY_REPORT.md | A | 75 | 0 |
| docs/POWERPLAY_ENGINEERING_GUIDE.md | A | 691 | 0 |
| docs/SIMPLE_UX_FAILSAFES.md | A | 49 | 0 |
| docs/SIMULATION_VARIETY_AND_UI_REPORT.md | A | 49 | 0 |
| docs/VERSION_GUIDE.md | A | 1278 | 0 |
| docs/local-verification/auction-2026.mjs-final.log | A | 20 | 0 |
| docs/local-verification/auction-2026.mjs.log | M | 2 | 0 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-accessibility-chromium-final.log | A | 8 | 0 |
| docs/local-verification/browser-accessibility-firefox-final.log | A | 6 | 0 |
| docs/local-verification/browser-chromium-full.log | A | 20 | 0 |
| docs/local-verification/browser-chromium.log | M | 7 | 2 |
| docs/local-verification/browser-firefox.log | M | 21 | 46 |
| docs/local-verification/browser-navigation-soak.log | A | 15 | 0 |
| docs/local-verification/browser-performance-final.log | A | 6 | 0 |
| docs/local-verification/browser-performance.log | A | 6 | 0 |
| docs/local-verification/browser-sync-chromium.log | M | 2 | 2 |
| docs/local-verification/browser-webkit-final.log | A | 21 | 0 |
| docs/local-verification/browser-webkit.log | M | 30 | 12 |
| docs/local-verification/documentation-checks.json | A | 36 | 0 |
| docs/local-verification/documentation-version-generation.log | A | 1 | 0 |
| docs/local-verification/documentation-version-guide.log | A | 5 | 0 |
| docs/local-verification/draft-timeout.mjs.log | A | 1 | 0 |
| docs/local-verification/external-checks.json | A | 7 | 0 |
| docs/local-verification/navigation-soak.json | A | 87 | 0 |
| docs/local-verification/online-actions.mjs-final.log | A | 1 | 0 |
| docs/local-verification/online-actions.mjs.log | A | 1 | 0 |
| docs/local-verification/playback-render.mjs.log | A | 1 | 0 |
| docs/local-verification/rating-audit.log | M | 1 | 1 |
| docs/local-verification/reliability-performance.json | A | 18 | 0 |
| docs/local-verification/reliability-rechecks.json | A | 146 | 0 |
| docs/local-verification/remaining-final-checks.json | A | 130 | 0 |
| docs/local-verification/results.json | M | 248 | 32 |
| docs/local-verification/runtime-data.mjs.log | A | 1 | 0 |
| docs/local-verification/saved-game.mjs-final.log | A | 2 | 0 |
| docs/local-verification/saved-game.mjs.log | A | 2 | 0 |
| docs/local-verification/simple-ux-auction-2026.mjs.log | A | 20 | 0 |
| docs/local-verification/simple-ux-auction-sets.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-auction_2026_server.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-browser-chromium.log | A | 22 | 0 |
| docs/local-verification/simple-ux-browser-firefox.log | A | 10 | 0 |
| docs/local-verification/simple-ux-browser-sync-chromium.log | A | 8 | 0 |
| docs/local-verification/simple-ux-browser-webkit.log | A | 10 | 0 |
| docs/local-verification/simple-ux-card-stats.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-draft-timeout.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-franchise-theme.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-memory.json | A | 13 | 0 |
| docs/local-verification/simple-ux-online-actions.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-playback-render.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-positions.mjs.log | A | 2 | 0 |
| docs/local-verification/simple-ux-rating-audit.log | A | 1 | 0 |
| docs/local-verification/simple-ux-results.json | A | 499 | 0 |
| docs/local-verification/simple-ux-runtime-data.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-saved-game.mjs.log | A | 2 | 0 |
| docs/local-verification/simple-ux-season-statistics.mjs.log | A | 2 | 0 |
| docs/local-verification/simple-ux-simulation-calibration.mjs.log | A | 2 | 0 |
| docs/local-verification/simple-ux-simulation.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-solo-save.mjs.log | A | 3 | 0 |
| docs/local-verification/simple-ux-stabilization.mjs.log | A | 4 | 0 |
| docs/local-verification/simple-ux-team-balance.mjs.log | A | 1 | 0 |
| docs/local-verification/simple-ux-team-season-audit.log | A | 1 | 0 |
| docs/local-verification/simple-ux-test_admin_http.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_auction_http.py.log | A | 69 | 0 |
| docs/local-verification/simple-ux-test_card_stats.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_catalog_rebuild.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_diagnostics.py.log | A | 10 | 0 |
| docs/local-verification/simple-ux-test_draft_offers.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_draft_timeout.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_online_http.py.log | A | 14 | 0 |
| docs/local-verification/simple-ux-test_online_service.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_parallel_simulation.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_positions.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_ratings.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_remaining_reliability.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-test_stabilization.py.log | A | 9 | 0 |
| docs/local-verification/simple-ux-test_static_assets.py.log | A | 10 | 0 |
| docs/local-verification/simple-ux-test_team_balance.py.log | A | 5 | 0 |
| docs/local-verification/simple-ux-ux-failsafes.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-calibration.mjs.log | M | 1 | 1 |
| docs/local-verification/simulation-ui-auction-2026.mjs.log | A | 20 | 0 |
| docs/local-verification/simulation-ui-auction-sets.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-auction_2026_server.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-browser-chromium.log | A | 23 | 0 |
| docs/local-verification/simulation-ui-browser-firefox.log | A | 12 | 0 |
| docs/local-verification/simulation-ui-browser-rechecks.json | A | 55 | 0 |
| docs/local-verification/simulation-ui-browser-sync-chromium.log | A | 8 | 0 |
| docs/local-verification/simulation-ui-browser-webkit.log | A | 12 | 0 |
| docs/local-verification/simulation-ui-card-stats.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-draft-timeout.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-franchise-theme.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-online-actions.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-playback-render.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-positions.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-ui-rating-audit.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-results.json | A | 526 | 0 |
| docs/local-verification/simulation-ui-runtime-data.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-saved-game.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-ui-season-statistics.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-ui-simulation-calibration.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-ui-simulation-variety.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-ui-simulation.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-solo-save.mjs.log | A | 3 | 0 |
| docs/local-verification/simulation-ui-stabilization.mjs.log | A | 4 | 0 |
| docs/local-verification/simulation-ui-team-balance.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-team-season-audit.log | A | 1 | 0 |
| docs/local-verification/simulation-ui-test_admin_http.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_auction_http.py.log | A | 69 | 0 |
| docs/local-verification/simulation-ui-test_card_stats.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_catalog_rebuild.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_diagnostics.py.log | A | 10 | 0 |
| docs/local-verification/simulation-ui-test_draft_offers.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_draft_timeout.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_online_http.py.log | A | 14 | 0 |
| docs/local-verification/simulation-ui-test_online_service.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_parallel_simulation.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_positions.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_ratings.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_remaining_reliability.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-test_stabilization.py.log | A | 9 | 0 |
| docs/local-verification/simulation-ui-test_static_assets.py.log | A | 10 | 0 |
| docs/local-verification/simulation-ui-test_team_balance.py.log | A | 5 | 0 |
| docs/local-verification/simulation-ui-ux-failsafes.mjs.log | A | 1 | 0 |
| docs/local-verification/simulation-variety-after.json | A | 40 | 0 |
| docs/local-verification/simulation-variety-before.json | A | 40 | 0 |
| docs/local-verification/simulation-variety.json | A | 67 | 0 |
| docs/local-verification/simulation.mjs.log | M | 1 | 1 |
| docs/local-verification/solo-save.mjs-final.log | A | 3 | 0 |
| docs/local-verification/sync-chromium-10-server.log | M | 953 | 1130 |
| docs/local-verification/sync-chromium-10.json | M | 5 | 5 |
| docs/local-verification/team-balance.mjs.log | A | 1 | 0 |
| docs/local-verification/team-season-audit.log | A | 1 | 0 |
| docs/local-verification/test_admin_http.py-final.log | A | 5 | 0 |
| docs/local-verification/test_admin_http.py.log | M | 15 | 3 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_catalog_rebuild.py-final.log | A | 5 | 0 |
| docs/local-verification/test_draft_offers.py.log | A | 5 | 0 |
| docs/local-verification/test_draft_timeout.py.log | A | 5 | 0 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 2 | 2 |
| docs/local-verification/test_parallel_simulation.py.log | M | 1 | 1 |
| docs/local-verification/test_positions.py.log | M | 1 | 1 |
| docs/local-verification/test_ratings.py.log | M | 2 | 2 |
| docs/local-verification/test_remaining_reliability.py.log | A | 5 | 0 |
| docs/local-verification/test_stabilization.py.log | M | 4 | 4 |
| docs/local-verification/test_static_assets.py.log | A | 10 | 0 |
| docs/local-verification/test_team_balance.py.log | A | 5 | 0 |
| docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md | M | 2 | 0 |
| online_service.py | M | 49 | 7 |
| server.py | M | 10 | 5 |
| sim/engine.mjs | M | 24 | 12 |
| sim/league.mjs | M | 5 | 4 |
| tests/auction-2026.mjs | M | 8 | 0 |
| tests/browser_flows.py | M | 204 | 6 |
| tests/draft-timeout.mjs | M | 1 | 1 |
| tests/fixtures/simulation-legacy-replays.json | A | 32 | 0 |
| tests/online-actions.mjs | A | 41 | 0 |
| tests/positions.mjs | M | 5 | 3 |
| tests/saved-game.mjs | A | 47 | 0 |
| tests/simulation-variety.mjs | A | 79 | 0 |
| tests/solo-save.mjs | M | 1 | 1 |
| tests/test_auction_http.py | M | 3 | 0 |
| tests/test_catalog_rebuild.py | A | 26 | 0 |
| tests/test_diagnostics.py | A | 48 | 0 |
| tests/test_draft_offers.py | M | 10 | 0 |
| tests/test_online_http.py | M | 3 | 0 |
| tests/test_online_service.py | M | 42 | 0 |
| tests/test_parallel_simulation.py | M | 19 | 0 |
| tests/test_remaining_reliability.py | A | 86 | 0 |
| tests/test_version_guide.py | A | 54 | 0 |
| tests/ux-failsafes.mjs | A | 25 | 0 |
| tools/build_version_guide.py | A | 87 | 0 |
| tools/online_sim.mjs | M | 2 | 1 |
| tools/rate_cricsheet.py | M | 4 | 0 |
| tools/verify_local.py | M | 9 | 0 |

<a id="commit-a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb"></a>
## a8aad07 — feat: balance team-season packs and harden draft recovery

- Exact commit: [a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb](https://github.com/rahulpv333175/powerplay/commit/a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb)
- Recorded author date: 2026-12-08T15:44:45+05:30
- Parents: [60ace4c](https://github.com/rahulpv333175/powerplay/commit/60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/a8aad076f10ab1aeb5eb2f188c50e0bed116dcfb/checks)

### Authored explanation

```text
Guarantee six distinct 80+ options per pack, including three specialist
batters and three specialist bowlers, across all 166 team-seasons.
Retain original performance grades and strengths, correct assignments
from supplied archive/contracts, and hide duplicate aliases from offers
while preserving saved-game keys.

Add persisted two-minute draft deadlines and preferred-position automatic
picks. Improve single-pack offers for large leagues and replace exhausted
legal offers without charging rerolls.

Compact shared rating metadata, defer auction code, precompress static
assets with conditional caching, and preserve unchanged playback panels.
Document policies, measurements, source boundaries, and verification.

Validation: 144 Python tests, 14 JavaScript suites, rating/team/source
audits, 820-match calibration, full Chromium journeys, focused Firefox
and WebKit mobile/playback checks, and ten-browser 74-match league.
Fresh team-balance tests and runtime parity checks also pass.
No Render deployment or account sign-in performed.
```

### Changed files (47)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 9 | 0 |
| README.md | M | 17 | 5 |
| app/app.js | M | 61 | 27 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 1 | 1 |
| app/online.js | M | 2 | 2 |
| app/rules.mjs | M | 8 | 0 |
| docs/LIGHTWEIGHT_DRAFT_NOTES.md | A | 32 | 0 |
| docs/PLAYER_RATING_BALANCE_REPORT.md | M | 37 | 3 |
| docs/TEAM_BALANCE_VERIFICATION.md | A | 32 | 0 |
| docs/TEAM_SEASON_AUDIT.json | A | 1671 | 0 |
| docs/TEAM_SEASON_RATING_BALANCE.csv | A | 167 | 0 |
| docs/lightweight-performance.json | A | 57 | 0 |
| docs/rating-model.md | M | 20 | 10 |
| online_rules.py | M | 12 | 0 |
| online_service.py | M | 72 | 4 |
| server.py | M | 12 | 2 |
| sim/data.json | M | 1 | 1 |
| sim/runtime-data.json | A | 1 | 0 |
| sim/runtime-data.mjs | A | 7 | 0 |
| sim/settings.mjs | M | 1 | 1 |
| tests/auction-2026.mjs | M | 6 | 0 |
| tests/browser_flows.py | M | 80 | 3 |
| tests/draft-timeout.mjs | A | 24 | 0 |
| tests/playback-render.mjs | A | 14 | 0 |
| tests/runtime-data.mjs | A | 15 | 0 |
| tests/solo-save.mjs | M | 1 | 1 |
| tests/team-balance.mjs | A | 12 | 0 |
| tests/test_draft_offers.py | A | 50 | 0 |
| tests/test_draft_timeout.py | A | 71 | 0 |
| tests/test_ratings.py | M | 10 | 4 |
| tests/test_static_assets.py | A | 45 | 0 |
| tests/test_team_balance.py | A | 63 | 0 |
| tools/audit_ratings.py | M | 10 | 3 |
| tools/audit_team_seasons.py | A | 57 | 0 |
| tools/build_runtime_assets.py | A | 29 | 0 |
| tools/build_team_membership.py | A | 17 | 0 |
| tools/data/card-stats-audit.json | M | 2 | 2 |
| tools/data/cricsheet-ratings.json | M | 1 | 1 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/data/team-membership.json | A | 1 | 0 |
| tools/import_2026.py | M | 3 | 0 |
| tools/rate_cricsheet.py | M | 25 | 7 |
| tools/rating_model.py | M | 6 | 3 |
| tools/team_balance.py | A | 48 | 0 |
| tools/team_rosters.py | A | 28 | 0 |
| tools/verify_local.py | M | 3 | 2 |

<a id="commit-60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f"></a>
## 60ace4c — fix: persist local admin settings and stabilize gameplay

- Exact commit: [60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f](https://github.com/rahulpv333175/powerplay/commit/60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f)
- Recorded author date: 2026-12-06T06:37:44+05:30
- Parents: [b60e80f](https://github.com/rahulpv333175/powerplay/commit/b60e80fbffb75f48575aa402ac0eb9b6eb3118a8)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/60ace4c0ff9e458ddc4c7f4e2b8626babe8ab94f/checks)

### Authored explanation

```text
Add loopback-only admin settings persistence with shared validation and restart recovery.
Prevent repeated playback/result effects, repair mobile room and auction layouts,
and isolate solo play from background rooms. Guard duplicate/late requests,
failed leave actions, stale dialogs, and WebKit event-stream connection reuse.

Document API behavior, fixes, reproduction commands, limits, and final evidence.
Add admin, UI, request-race, mode-switch and SSE regressions to local checks/CI.

Validation: 120 Python cases, rating audit, 10 JavaScript suites, complete
Chromium/Firefox/WebKit journeys, and 10-client/74-match synchronization passed.
Firefox required a host retry after sandbox registry initialization failed.
No direct Render changes or deployment hooks were used.
```

### Changed files (39)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 1 | 0 |
| README.md | M | 7 | 0 |
| app/admin.js | M | 2 | 2 |
| app/app.js | M | 20 | 12 |
| app/auction.css | M | 21 | 3 |
| app/auction.js | M | 2 | 2 |
| app/online.js | M | 34 | 22 |
| app/style.css | M | 52 | 2 |
| docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md | M | 3 | 1 |
| docs/LOCAL_GAMEPLAY_RELEASE_NOTES.md | A | 127 | 0 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-chromium.log | M | 4 | 2 |
| docs/local-verification/browser-firefox-host.log | A | 16 | 0 |
| docs/local-verification/browser-firefox.log | M | 46 | 14 |
| docs/local-verification/browser-sync-chromium.log | M | 2 | 2 |
| docs/local-verification/browser-webkit.log | M | 4 | 2 |
| docs/local-verification/button-handlers.json | A | 170 | 0 |
| docs/local-verification/final-results.json | A | 357 | 0 |
| docs/local-verification/mobile-match-paused.png | A | - | - |
| docs/local-verification/results.json | M | 38 | 25 |
| docs/local-verification/room-lobby-mobile.png | A | - | - |
| docs/local-verification/solo-save.mjs.log | M | 1 | 0 |
| docs/local-verification/sync-chromium-10-server.log | M | 1130 | 1139 |
| docs/local-verification/sync-chromium-10.json | M | 4 | 4 |
| docs/local-verification/test_admin_http.py.log | A | 5 | 0 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 1 | 1 |
| docs/local-verification/test_parallel_simulation.py.log | M | 1 | 1 |
| docs/local-verification/test_positions.py.log | M | 1 | 1 |
| docs/local-verification/test_ratings.py.log | M | 1 | 1 |
| docs/local-verification/test_stabilization.py.log | M | 1 | 1 |
| server.py | M | 31 | 3 |
| tests/browser_flows.py | M | 133 | 7 |
| tests/solo-save.mjs | M | 12 | 0 |
| tests/test_admin_http.py | A | 39 | 0 |
| tests/test_online_http.py | M | 1 | 0 |
| tools/admin_settings.mjs | A | 6 | 0 |
| tools/verify_local.py | M | 2 | 2 |

<a id="commit-b60e80fbffb75f48575aa402ac0eb9b6eb3118a8"></a>
## b60e80f — fix: keep match playback stable and correct all-time XIs

- Exact commit: [b60e80fbffb75f48575aa402ac0eb9b6eb3118a8](https://github.com/rahulpv333175/powerplay/commit/b60e80fbffb75f48575aa402ac0eb9b6eb3118a8)
- Recorded author date: 2026-12-04T19:30:25+05:30
- Parents: [1cb185e](https://github.com/rahulpv333175/powerplay/commit/1cb185e56ad526eec8eb12f55f1a3d3c5a068897)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/b60e80fbffb75f48575aa402ac0eb9b6eb3118a8/checks)

### Authored explanation

```text
Let draft hosts remove players safely and cover the flows with local multiplayer and browser regressions.
```

### Changed files (24)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 6 | 5 |
| app/online.js | M | 4 | 2 |
| docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md | M | 11 | 26 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-chromium.log | M | 2 | 1 |
| docs/local-verification/browser-firefox.log | M | 2 | 1 |
| docs/local-verification/browser-sync-chromium.log | A | 8 | 0 |
| docs/local-verification/browser-webkit.log | M | 12 | 638 |
| docs/local-verification/results.json | M | 50 | 24 |
| docs/local-verification/stabilization.mjs.log | M | 1 | 1 |
| docs/local-verification/sync-chromium-10.json | M | 5 | 5 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 2 | 2 |
| docs/local-verification/test_parallel_simulation.py.log | M | 1 | 1 |
| docs/local-verification/test_positions.py.log | M | 2 | 2 |
| docs/local-verification/test_ratings.py.log | M | 1 | 1 |
| docs/local-verification/test_stabilization.py.log | M | 1 | 1 |
| online_service.py | M | 12 | 0 |
| sim/data.json | M | 1 | 1 |
| tests/browser_flows.py | M | 21 | 0 |
| tests/test_online_service.py | M | 23 | 0 |
| tests/test_positions.py | M | 11 | 0 |
| tools/rate_cricsheet.py | M | 22 | 0 |

<a id="commit-1cb185e56ad526eec8eb12f55f1a3d3c5a068897"></a>
## 1cb185e — Push latest workspace changes

- Exact commit: [1cb185e56ad526eec8eb12f55f1a3d3c5a068897](https://github.com/rahulpv333175/powerplay/commit/1cb185e56ad526eec8eb12f55f1a3d3c5a068897)
- Recorded author date: 2026-12-04T07:45:11+05:30
- Parents: [622c9bd](https://github.com/rahulpv333175/powerplay/commit/622c9bd7880b272ec84275d76acc03d30bd0429b)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/1cb185e56ad526eec8eb12f55f1a3d3c5a068897/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (53)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 2 | 11 |
| .gitignore | M | 3 | 0 |
| README.md | M | 10 | 1 |
| app/app.js | M | 24 | 14 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 6 | 1 |
| app/franchise-tools.mjs | M | 1 | 1 |
| app/online.js | M | 50 | 9 |
| app/rules.mjs | M | 5 | 4 |
| docs/COMPREHENSIVE_REGRESSION_TEST_REPORT.md | A | 36 | 0 |
| docs/DRAFT_BALANCE_ANALYSIS.md | A | 9 | 0 |
| docs/FLEXIBLE_POSITION_SYSTEM_REPORT.md | A | 22 | 0 |
| docs/FRANCHISE_SEASON_RATING_AUDIT.csv | A | 167 | 0 |
| docs/MULTIPLAYER_EXPERIENCE_IMPROVEMENT_REPORT.md | A | 35 | 0 |
| docs/PLAYER_RATING_BALANCE_REPORT.md | A | 20 | 0 |
| docs/PLAYER_RATING_COMPARISON.csv | A | 9 | 0 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-chromium.log | M | 7 | 29 |
| docs/local-verification/browser-firefox.log | M | 1 | 1 |
| docs/local-verification/browser-webkit.log | M | 632 | 67 |
| docs/local-verification/historical-logos-chromium.png | M | - | - |
| docs/local-verification/positions.mjs.log | A | 2 | 0 |
| docs/local-verification/rating-audit.log | M | 1 | 1 |
| docs/local-verification/results.json | M | 49 | 38 |
| docs/local-verification/simulation-calibration.mjs.log | M | 1 | 1 |
| docs/local-verification/solo-save.mjs.log | M | 1 | 0 |
| docs/local-verification/sync-chromium-10-server.log | M | 1139 | 1130 |
| docs/local-verification/sync-chromium-10.json | M | 5 | 5 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 2 | 2 |
| docs/local-verification/test_parallel_simulation.py.log | M | 2 | 17 |
| docs/local-verification/test_positions.py.log | A | 5 | 0 |
| docs/local-verification/test_ratings.py.log | M | 2 | 2 |
| docs/local-verification/test_stabilization.py.log | M | 6 | 31 |
| docs/rating-model.md | M | 5 | 0 |
| online_rules.py | M | 3 | 2 |
| online_service.py | M | 71 | 13 |
| server.py | M | 8 | 3 |
| sim/data.json | M | 1 | 1 |
| tests/browser_flows.py | M | 15 | 6 |
| tests/browser_sync.py | M | 1 | 1 |
| tests/positions.mjs | A | 41 | 0 |
| tests/test_online_service.py | M | 33 | 0 |
| tests/test_positions.py | A | 30 | 0 |
| tests/test_ratings.py | M | 5 | 0 |
| tools/data/cricsheet-ratings.json | M | 1 | 1 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/data/rating-validation.json | M | 1 | 1 |
| tools/online_sim.mjs | M | 6 | 0 |
| tools/rate_cricsheet.py | M | 20 | 0 |
| tools/rating_model.py | M | 13 | 3 |
| tools/verify_local.py | M | 2 | 2 |

<a id="commit-622c9bd7880b272ec84275d76acc03d30bd0429b"></a>
## 622c9bd — fix: deduplicate multiplayer actions across game modes [skip ci]

- Exact commit: [622c9bd7880b272ec84275d76acc03d30bd0429b](https://github.com/rahulpv333175/powerplay/commit/622c9bd7880b272ec84275d76acc03d30bd0429b)
- Recorded author date: 2026-12-04T05:44:49+05:30
- Parents: [d71c7a8](https://github.com/rahulpv333175/powerplay/commit/d71c7a84e102fdde6a3535b0c20ae8fe955adfab)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/622c9bd7880b272ec84275d76acc03d30bd0429b/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (8)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/online.js | M | 10 | 2 |
| docs/local-verification/PARALLEL_SIMULATION_FIX.md | M | 6 | 0 |
| docs/local-verification/test_parallel_simulation.py.log | M | 17 | 2 |
| docs/local-verification/test_stabilization.py.log | M | 27 | 2 |
| online_service.py | M | 3 | 0 |
| tests/browser_flows.py | M | 10 | 1 |
| tests/test_parallel_simulation.py | M | 20 | 3 |
| tests/test_stabilization.py | M | 8 | 2 |

<a id="commit-d71c7a84e102fdde6a3535b0c20ae8fe955adfab"></a>
## d71c7a8 — fix: stabilize parallel match playback and restore legacy logos [skip ci]

- Exact commit: [d71c7a84e102fdde6a3535b0c20ae8fe955adfab](https://github.com/rahulpv333175/powerplay/commit/d71c7a84e102fdde6a3535b0c20ae8fe955adfab)
- Recorded author date: 2026-12-04T04:50:01+05:30
- Parents: [6723f90](https://github.com/rahulpv333175/powerplay/commit/6723f90090b83878174aab4e2a0a555047340e2c)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/d71c7a84e102fdde6a3535b0c20ae8fe955adfab/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (33)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 3 | 0 |
| app/app.js | M | 3 | 2 |
| app/clubhouse.css | M | 1 | 0 |
| app/icons/teams/DCH.svg | M | 1 | 1 |
| app/icons/teams/GL.svg | M | 1 | 1 |
| app/icons/teams/KTK.svg | M | 442 | 1 |
| app/icons/teams/PWI.svg | M | 1 | 1 |
| app/icons/teams/README.md | A | 15 | 0 |
| app/icons/teams/RPS.svg | M | 1 | 1 |
| app/icons/teams/sources.json | M | 7 | 2 |
| docs/local-verification/PARALLEL_SIMULATION_FIX.md | M | 12 | 0 |
| docs/local-verification/historical-logos-chromium.png | A | - | - |
| docs/local-verification/historical-logos-firefox.png | A | - | - |
| docs/local-verification/historical-logos-webkit.png | A | - | - |
| docs/local-verification/initial-failures/sync-startup-before.log | A | 86 | 0 |
| docs/local-verification/sync-chromium-10-server.log | A | 1130 | 0 |
| docs/local-verification/sync-chromium-10.json | A | 21 | 0 |
| docs/local-verification/sync-chromium-10.log | A | 8 | 0 |
| docs/local-verification/sync-chromium-4.json | A | 16 | 0 |
| docs/local-verification/sync-firefox-4-server.log | A | 379 | 0 |
| docs/local-verification/sync-firefox-4.json | A | 21 | 0 |
| docs/local-verification/sync-firefox-4.log | A | 8 | 0 |
| docs/local-verification/sync-webkit-4-server.log | A | 399 | 0 |
| docs/local-verification/sync-webkit-4.json | A | 21 | 0 |
| docs/local-verification/sync-webkit-4.log | A | 8 | 0 |
| docs/local-verification/test_parallel_simulation.py.log | M | 2 | 2 |
| docs/local-verification/test_stabilization.py.log | M | 4 | 4 |
| online_service.py | M | 7 | 4 |
| server.py | M | 7 | 3 |
| tests/browser_sync.py | A | 246 | 0 |
| tests/test_parallel_simulation.py | M | 64 | 0 |
| tools/download_logos.py | M | 14 | 6 |
| tools/verify_local.py | M | 1 | 0 |

<a id="commit-6723f90090b83878174aab4e2a0a555047340e2c"></a>
## 6723f90 — fix: prevent skipped matches and synchronize parallel play [skip ci]

- Exact commit: [6723f90090b83878174aab4e2a0a555047340e2c](https://github.com/rahulpv333175/powerplay/commit/6723f90090b83878174aab4e2a0a555047340e2c)
- Recorded author date: 2026-12-03T19:12:08+05:30
- Parents: [87cb85f](https://github.com/rahulpv333175/powerplay/commit/87cb85fdcebc0d87456a68cb8b99e15f72e5abd1)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/6723f90090b83878174aab4e2a0a555047340e2c/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (36)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 1 | 0 |
| POWERPLAY_E2E_TEST_REPORT.md | M | 1 | 1 |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | M | 1 | 1 |
| POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md | M | 2 | 0 |
| PROJECT_CONTEXT.md | M | 1 | 1 |
| README.md | M | 5 | 0 |
| app/app.js | M | 2 | 8 |
| app/online.js | M | 69 | 24 |
| docs/local-verification/PARALLEL_SIMULATION_FIX.md | A | 39 | 0 |
| docs/local-verification/RECHECK.md | M | 2 | 0 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-chromium-final-simulation.log | A | 10 | 0 |
| docs/local-verification/browser-chromium-rerun.log | A | 7 | 0 |
| docs/local-verification/browser-chromium.log | M | 6 | 9 |
| docs/local-verification/browser-firefox-final-simulation.log | A | 10 | 0 |
| docs/local-verification/browser-firefox.log | M | 2 | 1 |
| docs/local-verification/browser-webkit-final-simulation.log | A | 10 | 0 |
| docs/local-verification/browser-webkit.log | M | 72 | 9 |
| docs/local-verification/final-simulation-results.json | A | 74 | 0 |
| docs/local-verification/results.json | M | 33 | 20 |
| docs/local-verification/solo-save-final.log | A | 2 | 0 |
| docs/local-verification/summary.json | M | 9 | 5 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 1 | 1 |
| docs/local-verification/test_parallel_simulation.py.log | A | 5 | 0 |
| docs/local-verification/test_ratings.py.log | M | 1 | 1 |
| docs/local-verification/test_stabilization.py.log | M | 1 | 1 |
| online_service.py | M | 66 | 12 |
| server.py | M | 12 | 7 |
| tests/browser_flows.py | M | 41 | 5 |
| tests/solo-save.mjs | M | 12 | 0 |
| tests/test_online_service.py | M | 3 | 1 |
| tests/test_parallel_simulation.py | A | 185 | 0 |
| tests/test_stabilization.py | M | 4 | 1 |
| tools/verify_local.py | M | 1 | 1 |

<a id="commit-87cb85fdcebc0d87456a68cb8b99e15f72e5abd1"></a>
## 87cb85f — Merge local gameplay fixes and verification [skip ci]

- Exact commit: [87cb85fdcebc0d87456a68cb8b99e15f72e5abd1](https://github.com/rahulpv333175/powerplay/commit/87cb85fdcebc0d87456a68cb8b99e15f72e5abd1)
- Recorded author date: 2026-12-03T08:01:57+05:30
- Parents: [40a1d22](https://github.com/rahulpv333175/powerplay/commit/40a1d2241471ced0277d68e2caba1aab2e059ec8), [4cf3630](https://github.com/rahulpv333175/powerplay/commit/4cf3630499e15cf3b64936555627e2b8b1c78889)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/87cb85fdcebc0d87456a68cb8b99e15f72e5abd1/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (71)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 3 | 0 |
| POWERPLAY_BUG_FIX_REPORT.md | A | 484 | 0 |
| POWERPLAY_E2E_TEST_REPORT.md | A | 78 | 0 |
| POWERPLAY_FEATURE_HEALTH_MATRIX.csv | A | 150 | 0 |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | A | 262 | 0 |
| POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md | A | 46 | 0 |
| PROJECT_CONTEXT.md | M | 7 | 6 |
| README.md | M | 5 | 2 |
| app/app.js | M | 12 | 18 |
| app/auction-ai.mjs | A | 16 | 0 |
| app/auction-analytics.mjs | A | 16 | 0 |
| app/auction-data.js | M | 2 | 3136 |
| app/auction-features.mjs | M | 3 | 2 |
| app/auction.css | M | 9 | 6 |
| app/auction.js | M | 120 | 129 |
| app/franchise-tools.mjs | M | 7 | 0 |
| app/online.js | M | 22 | 7 |
| auction_catalog.py | M | 15 | 7 |
| auction_service.py | M | 75 | 21 |
| db_store.py | M | 13 | 0 |
| docs/local-verification/RECHECK.md | A | 11 | 0 |
| docs/local-verification/action-inventory.csv | A | 177 | 0 |
| docs/local-verification/auction-2026.mjs.log | A | 18 | 0 |
| docs/local-verification/auction-sets.mjs.log | A | 1 | 0 |
| docs/local-verification/auction_2026_server.py.log | A | 5 | 0 |
| docs/local-verification/browser-chromium.log | A | 38 | 0 |
| docs/local-verification/browser-firefox.log | A | 12 | 0 |
| docs/local-verification/browser-webkit.log | A | 12 | 0 |
| docs/local-verification/card-stats.mjs.log | A | 1 | 0 |
| docs/local-verification/findings.json | A | 392 | 0 |
| docs/local-verification/franchise-theme.mjs.log | A | 1 | 0 |
| docs/local-verification/initial-failures/browser-chromium.log | A | 49 | 0 |
| docs/local-verification/initial-failures/browser-firefox.log | A | 44 | 0 |
| docs/local-verification/initial-failures/retired-route-chromium.log | A | 99 | 0 |
| docs/local-verification/initial-failures/retired-route-firefox.log | A | 99 | 0 |
| docs/local-verification/mobile-auction.png | A | - | - |
| docs/local-verification/performance.json | A | 36 | 0 |
| docs/local-verification/rating-audit.log | A | 1 | 0 |
| docs/local-verification/rating-benchmarks.json | A | 106 | 0 |
| docs/local-verification/results.json | A | 245 | 0 |
| docs/local-verification/season-statistics.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-calibration.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation.mjs.log | A | 1 | 0 |
| docs/local-verification/solo-save.mjs.log | A | 1 | 0 |
| docs/local-verification/stabilization.mjs.log | A | 4 | 0 |
| docs/local-verification/summary.json | A | 17 | 0 |
| docs/local-verification/test_auction_http.py.log | A | 57 | 0 |
| docs/local-verification/test_card_stats.py.log | A | 5 | 0 |
| docs/local-verification/test_online_http.py.log | A | 14 | 0 |
| docs/local-verification/test_online_service.py.log | A | 5 | 0 |
| docs/local-verification/test_ratings.py.log | A | 5 | 0 |
| docs/local-verification/test_stabilization.py.log | A | 9 | 0 |
| online_rules.py | M | 15 | 2 |
| online_service.py | M | 102 | 31 |
| server.py | M | 20 | 7 |
| sim/engine.mjs | M | 2 | 10 |
| sim/league.mjs | M | 6 | 4 |
| sim/match-awards.mjs | A | 17 | 0 |
| tests/auction-2026.mjs | M | 39 | 2 |
| tests/auction-sets.mjs | M | 2 | 2 |
| tests/auction_2026_server.py | M | 18 | 6 |
| tests/browser_flows.py | M | 116 | 6 |
| tests/solo-save.mjs | M | 1 | 1 |
| tests/stabilization.mjs | A | 46 | 0 |
| tests/test_auction_http.py | M | 9 | 2 |
| tests/test_online_http.py | M | 6 | 1 |
| tests/test_online_service.py | M | 2 | 1 |
| tests/test_stabilization.py | A | 226 | 0 |
| tools/import_2026.py | M | 2 | 2 |
| tools/online_sim.mjs | M | 1 | 0 |
| tools/verify_local.py | A | 39 | 0 |

<a id="commit-4cf3630499e15cf3b64936555627e2b8b1c78889"></a>
## 4cf3630 — docs: record latest local verification and invite timeout

- Exact commit: [4cf3630499e15cf3b64936555627e2b8b1c78889](https://github.com/rahulpv333175/powerplay/commit/4cf3630499e15cf3b64936555627e2b8b1c78889)
- Recorded author date: 2026-12-03T08:00:06+05:30
- Parents: [29cae3e](https://github.com/rahulpv333175/powerplay/commit/29cae3ea82a49068564d3a25bfb2ef1f6ac1c204)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/4cf3630499e15cf3b64936555627e2b8b1c78889/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (13)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| POWERPLAY_E2E_TEST_REPORT.md | M | 2 | 0 |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | M | 2 | 0 |
| docs/local-verification/RECHECK.md | A | 11 | 0 |
| docs/local-verification/auction_2026_server.py.log | M | 1 | 1 |
| docs/local-verification/browser-chromium.log | M | 30 | 4 |
| docs/local-verification/browser-firefox.log | M | 1 | 1 |
| docs/local-verification/browser-webkit.log | M | 1 | 1 |
| docs/local-verification/results.json | M | 21 | 21 |
| docs/local-verification/test_auction_http.py.log | M | 53 | 53 |
| docs/local-verification/test_online_http.py.log | M | 10 | 10 |
| docs/local-verification/test_online_service.py.log | M | 1 | 1 |
| docs/local-verification/test_ratings.py.log | M | 1 | 1 |
| docs/local-verification/test_stabilization.py.log | M | 1 | 1 |

<a id="commit-29cae3ea82a49068564d3a25bfb2ef1f6ac1c204"></a>
## 29cae3e — fix: stabilize local gameplay and remove legacy auction

- Exact commit: [29cae3ea82a49068564d3a25bfb2ef1f6ac1c204](https://github.com/rahulpv333175/powerplay/commit/29cae3ea82a49068564d3a25bfb2ef1f6ac1c204)
- Recorded author date: 2026-12-03T07:36:56+05:30
- Parents: [40a1d22](https://github.com/rahulpv333175/powerplay/commit/40a1d2241471ced0277d68e2caba1aab2e059ec8)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/29cae3ea82a49068564d3a25bfb2ef1f6ac1c204/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (70)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 3 | 0 |
| POWERPLAY_BUG_FIX_REPORT.md | A | 484 | 0 |
| POWERPLAY_E2E_TEST_REPORT.md | A | 76 | 0 |
| POWERPLAY_FEATURE_HEALTH_MATRIX.csv | A | 150 | 0 |
| POWERPLAY_FULL_VERIFICATION_REPORT.md | A | 260 | 0 |
| POWERPLAY_MULTIPLAYER_STABILITY_REPORT.md | A | 46 | 0 |
| PROJECT_CONTEXT.md | M | 7 | 6 |
| README.md | M | 5 | 2 |
| app/app.js | M | 12 | 18 |
| app/auction-ai.mjs | A | 16 | 0 |
| app/auction-analytics.mjs | A | 16 | 0 |
| app/auction-data.js | M | 2 | 3136 |
| app/auction-features.mjs | M | 3 | 2 |
| app/auction.css | M | 9 | 6 |
| app/auction.js | M | 120 | 129 |
| app/franchise-tools.mjs | M | 7 | 0 |
| app/online.js | M | 22 | 7 |
| auction_catalog.py | M | 15 | 7 |
| auction_service.py | M | 75 | 21 |
| db_store.py | M | 13 | 0 |
| docs/local-verification/action-inventory.csv | A | 177 | 0 |
| docs/local-verification/auction-2026.mjs.log | A | 18 | 0 |
| docs/local-verification/auction-sets.mjs.log | A | 1 | 0 |
| docs/local-verification/auction_2026_server.py.log | A | 5 | 0 |
| docs/local-verification/browser-chromium.log | A | 12 | 0 |
| docs/local-verification/browser-firefox.log | A | 12 | 0 |
| docs/local-verification/browser-webkit.log | A | 12 | 0 |
| docs/local-verification/card-stats.mjs.log | A | 1 | 0 |
| docs/local-verification/findings.json | A | 392 | 0 |
| docs/local-verification/franchise-theme.mjs.log | A | 1 | 0 |
| docs/local-verification/initial-failures/browser-chromium.log | A | 49 | 0 |
| docs/local-verification/initial-failures/browser-firefox.log | A | 44 | 0 |
| docs/local-verification/initial-failures/retired-route-chromium.log | A | 99 | 0 |
| docs/local-verification/initial-failures/retired-route-firefox.log | A | 99 | 0 |
| docs/local-verification/mobile-auction.png | A | - | - |
| docs/local-verification/performance.json | A | 36 | 0 |
| docs/local-verification/rating-audit.log | A | 1 | 0 |
| docs/local-verification/rating-benchmarks.json | A | 106 | 0 |
| docs/local-verification/results.json | A | 245 | 0 |
| docs/local-verification/season-statistics.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation-calibration.mjs.log | A | 2 | 0 |
| docs/local-verification/simulation.mjs.log | A | 1 | 0 |
| docs/local-verification/solo-save.mjs.log | A | 1 | 0 |
| docs/local-verification/stabilization.mjs.log | A | 4 | 0 |
| docs/local-verification/summary.json | A | 17 | 0 |
| docs/local-verification/test_auction_http.py.log | A | 57 | 0 |
| docs/local-verification/test_card_stats.py.log | A | 5 | 0 |
| docs/local-verification/test_online_http.py.log | A | 14 | 0 |
| docs/local-verification/test_online_service.py.log | A | 5 | 0 |
| docs/local-verification/test_ratings.py.log | A | 5 | 0 |
| docs/local-verification/test_stabilization.py.log | A | 9 | 0 |
| online_rules.py | M | 15 | 2 |
| online_service.py | M | 102 | 31 |
| server.py | M | 20 | 7 |
| sim/engine.mjs | M | 2 | 10 |
| sim/league.mjs | M | 6 | 4 |
| sim/match-awards.mjs | A | 17 | 0 |
| tests/auction-2026.mjs | M | 39 | 2 |
| tests/auction-sets.mjs | M | 2 | 2 |
| tests/auction_2026_server.py | M | 18 | 6 |
| tests/browser_flows.py | M | 116 | 6 |
| tests/solo-save.mjs | M | 1 | 1 |
| tests/stabilization.mjs | A | 46 | 0 |
| tests/test_auction_http.py | M | 9 | 2 |
| tests/test_online_http.py | M | 6 | 1 |
| tests/test_online_service.py | M | 2 | 1 |
| tests/test_stabilization.py | A | 226 | 0 |
| tools/import_2026.py | M | 2 | 2 |
| tools/online_sim.mjs | M | 1 | 0 |
| tools/verify_local.py | A | 39 | 0 |

<a id="commit-40a1d2241471ced0277d68e2caba1aab2e059ec8"></a>
## 40a1d22 — Fix room chat auto-scroll to bottom on new messages

- Exact commit: [40a1d2241471ced0277d68e2caba1aab2e059ec8](https://github.com/rahulpv333175/powerplay/commit/40a1d2241471ced0277d68e2caba1aab2e059ec8)
- Recorded author date: 2026-12-01T14:21:28+05:30
- Parents: [b4e0fbf](https://github.com/rahulpv333175/powerplay/commit/b4e0fbf21e8b60329694056b5b80821a8776ef2a)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/40a1d2241471ced0277d68e2caba1aab2e059ec8/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (1)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/auction.js | M | 12 | 14 |

<a id="commit-b4e0fbf21e8b60329694056b5b80821a8776ef2a"></a>
## b4e0fbf — Fix AI Bots checkbox persistence, show bot status in lobby, and prune empty teams in no-bot mode

- Exact commit: [b4e0fbf21e8b60329694056b5b80821a8776ef2a](https://github.com/rahulpv333175/powerplay/commit/b4e0fbf21e8b60329694056b5b80821a8776ef2a)
- Recorded author date: 2026-12-01T14:18:55+05:30
- Parents: [8f7bcd3](https://github.com/rahulpv333175/powerplay/commit/8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/b4e0fbf21e8b60329694056b5b80821a8776ef2a/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (3)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/auction.js | M | 9 | 2 |
| auction_service.py | M | 5 | 0 |
| tests/test_auction_http.py | M | 11 | 0 |

<a id="commit-8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1"></a>
## 8f7bcd3 — Add watchlist auto-bid sync, purse presets, multiplayer trades, MOTM scorecard, and tests

- Exact commit: [8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1](https://github.com/rahulpv333175/powerplay/commit/8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1)
- Recorded author date: 2026-12-01T14:00:10+05:30
- Parents: [9d0caa9](https://github.com/rahulpv333175/powerplay/commit/9d0caa95874865ef8177d4245c5dc166f384b16e)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/8f7bcd34fa4ea9df44c4c4f1570ec44a0c3bc2a1/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (6)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 17 | 1 |
| app/auction.js | M | 30 | 4 |
| app/online.js | M | 31 | 1 |
| auction_service.py | M | 9 | 4 |
| online_service.py | M | 56 | 0 |
| tests/test_auction_http.py | M | 18 | 0 |

<a id="commit-9d0caa95874865ef8177d4245c5dc166f384b16e"></a>
## 9d0caa9 — Add league bridge, quick reactions, AI personalities, watchlist, trade window, analytics, and mobile bid bar

- Exact commit: [9d0caa95874865ef8177d4245c5dc166f384b16e](https://github.com/rahulpv333175/powerplay/commit/9d0caa95874865ef8177d4245c5dc166f384b16e)
- Recorded author date: 2026-12-01T13:51:15+05:30
- Parents: [c60c350](https://github.com/rahulpv333175/powerplay/commit/c60c350d53955be832ccae9e15608c87c2629882)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/9d0caa95874865ef8177d4245c5dc166f384b16e/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (4)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/auction.css | M | 13 | 0 |
| app/auction.js | M | 102 | 5 |
| online_service.py | M | 14 | 0 |
| server.py | M | 1 | 0 |

<a id="commit-c60c350d53955be832ccae9e15608c87c2629882"></a>
## c60c350 — Add live-room host kick, 5s timer cue, and CI-gated Render deploy

- Exact commit: [c60c350d53955be832ccae9e15608c87c2629882](https://github.com/rahulpv333175/powerplay/commit/c60c350d53955be832ccae9e15608c87c2629882)
- Recorded author date: 2026-12-01T13:32:09+05:30
- Parents: [042ca87](https://github.com/rahulpv333175/powerplay/commit/042ca878b0689a6d317aa8f76ce7336c8f6aca75)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/c60c350d53955be832ccae9e15608c87c2629882/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (2)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 11 | 0 |
| app/auction.js | M | 10 | 5 |

<a id="commit-042ca878b0689a6d317aa8f76ce7336c8f6aca75"></a>
## 042ca87 — Add host kick, gzip compression, accelerated round, spectator mode, custom lobby settings, awards, and inline validation

- Exact commit: [042ca878b0689a6d317aa8f76ce7336c8f6aca75](https://github.com/rahulpv333175/powerplay/commit/042ca878b0689a6d317aa8f76ce7336c8f6aca75)
- Recorded author date: 2026-12-01T12:27:50+05:30
- Parents: [5796a04](https://github.com/rahulpv333175/powerplay/commit/5796a0412249d11e03600baf98d44a5f4aef378b)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/042ca878b0689a6d317aa8f76ce7336c8f6aca75/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (6)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/auction-sets.mjs | M | 1 | 1 |
| app/auction.js | M | 89 | 14 |
| auction_service.py | M | 31 | 8 |
| auction_sets.py | M | 1 | 1 |
| server.py | M | 9 | 1 |
| tests/auction_2026_server.py | M | 32 | 0 |

<a id="commit-5796a0412249d11e03600baf98d44a5f4aef378b"></a>
## 5796a04 — Add complete project report, diagrams, traceability CSV, and update GitHub README

- Exact commit: [5796a0412249d11e03600baf98d44a5f4aef378b](https://github.com/rahulpv333175/powerplay/commit/5796a0412249d11e03600baf98d44a5f4aef378b)
- Recorded author date: 2026-12-01T07:30:50+05:30
- Parents: [8a99812](https://github.com/rahulpv333175/powerplay/commit/8a99812813549d4a13ea317ebe99f6335cdd9c20)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/5796a0412249d11e03600baf98d44a5f4aef378b/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (6)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| README.md | M | 58 | 1 |
| docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md | A | 245 | 0 |
| docs/project_report/POWERPLAY_FEATURE_TRACEABILITY.csv | A | 16 | 0 |
| docs/project_report/diagrams/multiplayer_bidding_sequence.mmd | A | 20 | 0 |
| docs/project_report/diagrams/rating_and_etl_pipeline.mmd | A | 7 | 0 |
| docs/project_report/diagrams/system_architecture.mmd | A | 29 | 0 |

<a id="commit-8a99812813549d4a13ea317ebe99f6335cdd9c20"></a>
## 8a99812 — Add dual-backend Neon PostgreSQL persistence for multiplayer rooms

- Exact commit: [8a99812813549d4a13ea317ebe99f6335cdd9c20](https://github.com/rahulpv333175/powerplay/commit/8a99812813549d4a13ea317ebe99f6335cdd9c20)
- Recorded author date: 2026-12-01T07:12:43+05:30
- Parents: [112168c](https://github.com/rahulpv333175/powerplay/commit/112168c6df72ab752d42fe23aad600488eaba250)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/8a99812813549d4a13ea317ebe99f6335cdd9c20/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (6)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| auction_service.py | M | 4 | 3 |
| db_store.py | A | 160 | 0 |
| online_service.py | M | 14 | 17 |
| render.yaml | M | 1 | 1 |
| requirements.txt | M | 3 | 2 |
| server.py | M | 4 | 3 |

<a id="commit-112168c6df72ab752d42fe23aad600488eaba250"></a>
## 112168c — Fix Playwright Chromium install on Ubuntu 24.04 in CI checks

- Exact commit: [112168c6df72ab752d42fe23aad600488eaba250](https://github.com/rahulpv333175/powerplay/commit/112168c6df72ab752d42fe23aad600488eaba250)
- Recorded author date: 2026-12-01T06:50:55+05:30
- Parents: [5cbf20b](https://github.com/rahulpv333175/powerplay/commit/5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/112168c6df72ab752d42fe23aad600488eaba250/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (1)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 3 | 3 |

<a id="commit-5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41"></a>
## 5cbf20b — Overhaul multiplayer lobby/countdown, rebuild OVR v5, standardize player names, fix base prices &amp; sets, and verify E2E

- Exact commit: [5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41](https://github.com/rahulpv333175/powerplay/commit/5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41)
- Recorded author date: 2026-12-01T06:47:05+05:30
- Parents: [a6f77c9](https://github.com/rahulpv333175/powerplay/commit/a6f77c9354aca5bbe5337a12165e7bf7e27fa377)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/5cbf20b8a954e6c9c60aededf6a8d9196b8f0a41/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (31)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| FEATURE_HEALTH_REPORT.md | A | 40 | 0 |
| IMPROVEMENT_ROADMAP.md | A | 32 | 0 |
| MULTIPLAYER_EXPERIENCE_REVIEW.md | A | 67 | 0 |
| POWERPLAY_COMPLETE_AUDIT.md | A | 64 | 0 |
| PROJECT_CONTEXT.md | A | 245 | 0 |
| QA_TEST_REPORT.md | A | 41 | 0 |
| app/app.js | M | 5 | 5 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction-sets.mjs | M | 2 | 2 |
| app/auction.css | M | 0 | 34 |
| app/auction.js | M | 273 | 180 |
| app/clubhouse.css | M | 5 | 1 |
| app/franchise-tools.mjs | M | 10 | 8 |
| auction_catalog.py | M | 10 | 7 |
| auction_service.py | M | 56 | 42 |
| docs/multiplayer-investigation-2026-12-01.md | A | 82 | 0 |
| online_service.py | M | 76 | 37 |
| sim/data.json | M | 1 | 1 |
| tests/auction-2026.mjs | M | 120 | 2 |
| tests/auction_2026_server.py | M | 60 | 15 |
| tests/browser_flows.py | M | 7 | 24 |
| tests/solo-save.mjs | A | 37 | 0 |
| tests/test_auction_http.py | M | 36 | 0 |
| tests/test_ratings.py | M | 10 | 12 |
| tools/backtest_ratings.py | A | 100 | 0 |
| tools/build_canonical_names.py | A | 78 | 0 |
| tools/data/canonical-names.json | A | 11681 | 0 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/data/rating-validation.json | M | 13 | 234 |
| tools/import_2026.py | M | 25 | 6 |
| tools/rating_model.py | M | 190 | 77 |

<a id="commit-a6f77c9354aca5bbe5337a12165e7bf7e27fa377"></a>
## a6f77c9 — Fix live auction sets, lot controls, and online draft flows

- Exact commit: [a6f77c9354aca5bbe5337a12165e7bf7e27fa377](https://github.com/rahulpv333175/powerplay/commit/a6f77c9354aca5bbe5337a12165e7bf7e27fa377)
- Recorded author date: 2026-11-30T22:08:44+05:30
- Parents: [3c362b0](https://github.com/rahulpv333175/powerplay/commit/3c362b09672a8c41c3f25494effe2e6243f27db2)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/a6f77c9354aca5bbe5337a12165e7bf7e27fa377/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (17)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 2 | 0 |
| app/app.js | M | 9 | 4 |
| app/auction-data.js | M | 8 | 0 |
| app/auction-sets.mjs | A | 48 | 0 |
| app/auction.js | M | 205 | 327 |
| app/clubhouse.css | M | 22 | 0 |
| app/index.html | M | 2 | 2 |
| app/rules.mjs | M | 5 | 8 |
| auction_catalog.py | M | 3 | 1 |
| auction_service.py | M | 52 | 18 |
| auction_sets.py | A | 34 | 0 |
| online_rules.py | A | 29 | 0 |
| online_service.py | M | 77 | 42 |
| tests/auction-sets.mjs | A | 57 | 0 |
| tests/auction_2026_server.py | M | 53 | 0 |
| tests/browser_flows.py | M | 88 | 9 |
| tests/test_online_service.py | A | 61 | 0 |

<a id="commit-3c362b09672a8c41c3f25494effe2e6243f27db2"></a>
## 3c362b0 — Restore Draft/League multiplayer &amp; profile endpoints, add Python sim fallback, and wire multiplayer RTM UI

- Exact commit: [3c362b09672a8c41c3f25494effe2e6243f27db2](https://github.com/rahulpv333175/powerplay/commit/3c362b09672a8c41c3f25494effe2e6243f27db2)
- Recorded author date: 2026-11-30T21:27:06+05:30
- Parents: [5930218](https://github.com/rahulpv333175/powerplay/commit/5930218731775deb8ca3149bdbf651e108adee05)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/3c362b09672a8c41c3f25494effe2e6243f27db2/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (9)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 1 | 0 |
| app/app.js | M | 1 | 1 |
| app/auction.js | M | 15 | 0 |
| app/index.html | M | 2 | 2 |
| auction_service.py | M | 2 | 2 |
| online_service.py | A | 591 | 0 |
| server.py | M | 43 | 3 |
| tests/test_online_http.py | A | 83 | 0 |
| tools/online_sim.mjs | A | 40 | 0 |

<a id="commit-5930218731775deb8ca3149bdbf651e108adee05"></a>
## 5930218 — Fix capped vs uncapped classification for 2026 squads

- Exact commit: [5930218731775deb8ca3149bdbf651e108adee05](https://github.com/rahulpv333175/powerplay/commit/5930218731775deb8ca3149bdbf651e108adee05)
- Recorded author date: 2026-11-30T21:19:26+05:30
- Parents: [cc3ec7e](https://github.com/rahulpv333175/powerplay/commit/cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/5930218731775deb8ca3149bdbf651e108adee05/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (2)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/auction-2026.mjs | M | 1 | 1 |
| tools/import_2026.py | M | 22 | 1 |

<a id="commit-cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2"></a>
## cc3ec7e — Revamp OVR system (v3), add RTM, confirmations, Compare search, Planner contrast, red wickets, and legacy logos

- Exact commit: [cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2](https://github.com/rahulpv333175/powerplay/commit/cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2)
- Recorded author date: 2026-11-30T21:08:40+05:30
- Parents: [b602fd0](https://github.com/rahulpv333175/powerplay/commit/b602fd030c3f0755af00611de588bc9308166a6b)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/cc3ec7e2793c2ed4225296dd69e56c53ffb21ab2/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (18)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 1 | 1 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction-features.mjs | M | 29 | 2 |
| app/auction.js | M | 120 | 11 |
| app/clubhouse.css | M | 16 | 0 |
| app/icons/teams/DCH.svg | A | 1 | 0 |
| app/icons/teams/GL.svg | A | 1 | 0 |
| app/icons/teams/KTK.svg | A | 1 | 0 |
| app/icons/teams/PWI.svg | A | 1 | 0 |
| app/icons/teams/RPS.svg | A | 1 | 0 |
| auction_service.py | M | 28 | 7 |
| docs/project-work-report-2026-11-30.md | A | 710 | 0 |
| sim/data.json | M | 1 | 1 |
| tests/auction-2026.mjs | M | 6 | 4 |
| tests/test_ratings.py | M | 13 | 13 |
| tools/data/cricsheet-ratings.json | M | 1 | 1 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/rating_model.py | M | 142 | 38 |

<a id="commit-b602fd030c3f0755af00611de588bc9308166a6b"></a>
## b602fd0 — Replace heuristic OVR with validated context-adjusted run contributions

- Exact commit: [b602fd030c3f0755af00611de588bc9308166a6b](https://github.com/rahulpv333175/powerplay/commit/b602fd030c3f0755af00611de588bc9308166a6b)
- Recorded author date: 2026-11-30T18:57:12+05:30
- Parents: [c0ba4e9](https://github.com/rahulpv333175/powerplay/commit/c0ba4e92eabb213a7370226bcc721c371daa9084)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/b602fd030c3f0755af00611de588bc9308166a6b/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (19)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .github/workflows/checks.yml | M | 1 | 0 |
| app/app.js | M | 3 | 3 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 1 | 1 |
| app/index.html | M | 2 | 2 |
| docs/auction-features.md | M | 2 | 8 |
| docs/rating-model.md | A | 140 | 0 |
| sim/data.json | M | 1 | 1 |
| tests/auction-2026.mjs | M | 2 | 2 |
| tests/test_ratings.py | M | 108 | 96 |
| tools/audit_ratings.py | M | 24 | 30 |
| tools/build_rating_evidence.py | A | 160 | 0 |
| tools/data/cricsheet-ratings.json | M | 1 | 1 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/data/rating-evidence.json | A | 1 | 0 |
| tools/data/rating-validation.json | A | 236 | 0 |
| tools/import_2026.py | M | 2 | 3 |
| tools/rate_cricsheet.py | M | 13 | 9 |
| tools/rating_model.py | M | 43 | 65 |

<a id="commit-c0ba4e92eabb213a7370226bcc721c371daa9084"></a>
## c0ba4e9 — Unify player ability ratings across all IPL seasons 2008-2026

- Exact commit: [c0ba4e92eabb213a7370226bcc721c371daa9084](https://github.com/rahulpv333175/powerplay/commit/c0ba4e92eabb213a7370226bcc721c371daa9084)
- Recorded author date: 2026-11-30T18:26:00+05:30
- Parents: [d9c7954](https://github.com/rahulpv333175/powerplay/commit/d9c795465ed78c96f15757829d400a70441f7cfe)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/c0ba4e92eabb213a7370226bcc721c371daa9084/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (13)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 3 | 3 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 1 | 1 |
| app/index.html | M | 2 | 2 |
| docs/auction-features.md | M | 5 | 1 |
| sim/data.json | M | 1 | 1 |
| tests/test_ratings.py | M | 27 | 6 |
| tools/audit_ratings.py | M | 12 | 6 |
| tools/data/cricsheet-ratings.json | M | 1 | 1 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/import_2026.py | M | 5 | 3 |
| tools/rate_cricsheet.py | M | 13 | 7 |
| tools/rating_model.py | M | 10 | 20 |

<a id="commit-d9c795465ed78c96f15757829d400a70441f7cfe"></a>
## d9c7954 — Calibrate auction ability for economy and sustained performance

- Exact commit: [d9c795465ed78c96f15757829d400a70441f7cfe](https://github.com/rahulpv333175/powerplay/commit/d9c795465ed78c96f15757829d400a70441f7cfe)
- Recorded author date: 2026-11-30T18:22:40+05:30
- Parents: [c42d1f3](https://github.com/rahulpv333175/powerplay/commit/c42d1f3f999ed764aa52fe542d6c71f378fd1570)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/d9c795465ed78c96f15757829d400a70441f7cfe/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (9)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 2 | 2 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 1 | 1 |
| app/index.html | M | 2 | 2 |
| docs/auction-features.md | M | 3 | 1 |
| tests/test_ratings.py | M | 16 | 2 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/import_2026.py | M | 1 | 1 |
| tools/rating_model.py | M | 32 | 6 |

<a id="commit-c42d1f3f999ed764aa52fe542d6c71f378fd1570"></a>
## c42d1f3 — Fix auction OVR with sustained recent IPL ability ratings

- Exact commit: [c42d1f3f999ed764aa52fe542d6c71f378fd1570](https://github.com/rahulpv333175/powerplay/commit/c42d1f3f999ed764aa52fe542d6c71f378fd1570)
- Recorded author date: 2026-11-30T18:19:15+05:30
- Parents: [5c2e544](https://github.com/rahulpv333175/powerplay/commit/5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/c42d1f3f999ed764aa52fe542d6c71f378fd1570/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (11)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| app/app.js | M | 2 | 2 |
| app/auction-2026.mjs | M | 1 | 1 |
| app/auction.js | M | 1 | 1 |
| app/index.html | M | 2 | 2 |
| docs/auction-features.md | M | 4 | 0 |
| tests/auction-2026.mjs | M | 3 | 2 |
| tests/test_ratings.py | M | 13 | 2 |
| tools/audit_ratings.py | M | 4 | 4 |
| tools/data/rating-audit.json | M | 1 | 1 |
| tools/import_2026.py | M | 3 | 1 |
| tools/rating_model.py | M | 21 | 0 |

<a id="commit-5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6"></a>
## 5c2e544 — Add SQLite room persistence, franchise career tools, calibrated sim, and tests

- Exact commit: [5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6](https://github.com/rahulpv333175/powerplay/commit/5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6)
- Recorded author date: 2026-11-30T17:38:08+05:30
- Parents: [62ace76](https://github.com/rahulpv333175/powerplay/commit/62ace7613eadb06235768d08c53eee3f46bf498d)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/5c2e5441eb1c2f31bae4bd943a3d29b6e532f7c6/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (65)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .dockerignore | M | 1 | 0 |
| .github/workflows/checks.yml | A | 26 | 0 |
| .gitignore | M | 2 | 0 |
| DEPLOYMENT_GUIDE.md | M | 2 | 0 |
| app/app.js | M | 59 | 41 |
| app/auction-2026.mjs | A | 2 | 0 |
| app/auction-data.js | M | 3 | 3 |
| app/auction-features.mjs | A | 80 | 0 |
| app/auction.js | M | 253 | 250 |
| app/card-stats.mjs | A | 15 | 0 |
| app/clubhouse.css | A | 264 | 0 |
| app/franchise-theme.mjs | A | 118 | 0 |
| app/franchise-tools.mjs | A | 84 | 0 |
| app/icons/teams/CSK.svg | A | 236 | 0 |
| app/icons/teams/DC.svg | A | 82 | 0 |
| app/icons/teams/GT.svg | A | 33 | 0 |
| app/icons/teams/KKR.svg | A | 215 | 0 |
| app/icons/teams/LSG.svg | A | 1901 | 0 |
| app/icons/teams/MI.svg | A | 131 | 0 |
| app/icons/teams/PBKS.svg | A | 79 | 0 |
| app/icons/teams/RCB.svg | A | 24 | 0 |
| app/icons/teams/RR.svg | A | 41 | 0 |
| app/icons/teams/SRH.svg | A | 229 | 0 |
| app/icons/teams/sources.json | A | 12 | 0 |
| app/index.html | M | 3 | 1 |
| app/rules.mjs | M | 1 | 1 |
| app/season-statistics.mjs | A | 33 | 0 |
| auction_catalog.py | A | 60 | 0 |
| auction_service.py | A | 232 | 0 |
| docs/auction-features.md | A | 49 | 0 |
| docs/simulation-model.md | A | 54 | 0 |
| server.py | M | 61 | 695 |
| sim/data.json | M | 1 | 369294 |
| sim/engine.mjs | M | 44 | 51 |
| sim/league.mjs | M | 24 | 6 |
| sim/settings.mjs | M | 1 | 1 |
| tests/auction-2026.mjs | A | 72 | 0 |
| tests/auction_2026_server.py | A | 114 | 0 |
| tests/browser_flows.py | A | 96 | 0 |
| tests/card-stats.mjs | A | 31 | 0 |
| tests/franchise-theme.mjs | A | 21 | 0 |
| tests/season-statistics.mjs | A | 51 | 0 |
| tests/simulation-calibration.mjs | A | 22 | 0 |
| tests/simulation.mjs | A | 66 | 0 |
| tests/test_auction_http.py | A | 50 | 0 |
| tests/test_card_stats.py | A | 23 | 0 |
| tests/test_ratings.py | A | 56 | 0 |
| tools/audit_card_stats.py | A | 65 | 0 |
| tools/audit_ratings.py | A | 31 | 0 |
| tools/build_card_stats.py | A | 73 | 0 |
| tools/build_simulation_model.py | A | 101 | 0 |
| tools/data/card-stats-audit.json | A | 40 | 0 |
| tools/data/cricsheet-card-stats.json | A | 1 | 0 |
| tools/data/cricsheet-ratings.json | A | 1 | 0 |
| tools/data/ipl_2026_auction_squads.json | A | 4566 | 0 |
| tools/data/player-aliases.json | A | 13 | 0 |
| tools/data/rating-audit.json | A | 1 | 0 |
| tools/data/simulation-after.json | A | 40 | 0 |
| tools/data/simulation-before.json | A | 20 | 0 |
| tools/data/simulation-evidence.json | A | 1 | 0 |
| tools/data/simulation-fixtures.json | A | 1 | 0 |
| tools/download_logos.py | A | 7 | 0 |
| tools/import_2026.py | A | 79 | 0 |
| tools/rate_cricsheet.py | A | 34 | 0 |
| tools/rating_model.py | A | 31 | 0 |

<a id="commit-62ace7613eadb06235768d08c53eee3f46bf498d"></a>
## 62ace76 — Powerplay v1.0 Production

- Exact commit: [62ace7613eadb06235768d08c53eee3f46bf498d](https://github.com/rahulpv333175/powerplay/commit/62ace7613eadb06235768d08c53eee3f46bf498d)
- Recorded author date: 2026-11-19T02:31:11+05:30
- Parents: [4c1b0e1](https://github.com/rahulpv333175/powerplay/commit/4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a)
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/62ace7613eadb06235768d08c53eee3f46bf498d/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (43)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| .dockerignore | A | 9 | 0 |
| .gitignore | A | 7 | 0 |
| DEPLOYMENT_GUIDE.md | A | 85 | 0 |
| Dockerfile | A | 15 | 0 |
| Procfile | A | 1 | 0 |
| app/admin.js | A | 78 | 0 |
| app/app.js | A | 977 | 0 |
| app/auction-data.js | A | 12815 | 0 |
| app/auction.css | A | 1466 | 0 |
| app/auction.js | A | 3205 | 0 |
| app/auth.js | A | 85 | 0 |
| app/icons/logo-180.png | A | - | - |
| app/index.html | A | 71 | 0 |
| app/manifest.webmanifest | A | 14 | 0 |
| app/og.jpg | A | - | - |
| app/online.js | A | 446 | 0 |
| app/privacy.html | A | 75 | 0 |
| app/rules.mjs | A | 135 | 0 |
| app/scout.mjs | A | 94 | 0 |
| app/share.js | A | 106 | 0 |
| app/story.mjs | A | 84 | 0 |
| app/style.css | A | 771 | 0 |
| app/styles.mjs | A | 44 | 0 |
| app/vendor/Phosphor-Bold.woff2 | A | - | - |
| app/vendor/Phosphor-Fill.woff2 | A | - | - |
| app/vendor/Saira-400.woff2 | A | - | - |
| app/vendor/SairaCondensed-600.woff2 | A | - | - |
| app/vendor/SairaCondensed-700.woff2 | A | - | - |
| app/vendor/SairaCondensed-800.woff2 | A | - | - |
| app/vendor/SairaCondensed-900.woff2 | A | - | - |
| app/vendor/fonts.css | A | 69 | 0 |
| app/vendor/ph-bold.css | A | 4624 | 0 |
| app/vendor/ph-fill.css | A | 4624 | 0 |
| app/why.mjs | A | 176 | 0 |
| build_auction_pool.py | A | 161 | 0 |
| index.html | A | 18 | 0 |
| render.yaml | A | 10 | 0 |
| requirements.txt | A | 2 | 0 |
| server.py | A | 809 | 0 |
| sim/data.json | A | 369294 | 0 |
| sim/engine.mjs | A | 270 | 0 |
| sim/league.mjs | A | 129 | 0 |
| sim/settings.mjs | A | 51 | 0 |

<a id="commit-4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a"></a>
## 4c1b0e1 — Initial commit

- Exact commit: [4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a](https://github.com/rahulpv333175/powerplay/commit/4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a)
- Recorded author date: 2026-11-19T02:32:27+05:30
- Parents: Root commit
- [GitHub checks](https://github.com/rahulpv333175/powerplay/commit/4c1b0e18bdcdee8d66e49fb971c53d0dec4b720a/checks)

### Authored explanation

No extended commit body was recorded. Use the exact diff and linked source; detailed historical intent or verification cannot be inferred reliably.

### Changed files (1)

| File at this revision | Status | Added lines | Deleted lines |
| --- | --- | ---: | ---: |
| README.md | A | 1 | 0 |

<!-- VERSION_HISTORY_END -->
