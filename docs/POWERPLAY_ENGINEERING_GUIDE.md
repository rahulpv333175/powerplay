# Powerplay: implementation and learning guide

Written on 9 December 2026 from the source and recorded local verification. This guide explains the architecture, technical logic, reliability improvements, quiet UX safeguards, simulation update, tools and workflow. Existing features are distinguished from changes made during this work. Linked source modules are the executable specification, including every branch not duplicated as prose.

The older [complete project report](project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md) covers the original project. Its dated model/deployment statements are historical. Use this guide, the [engineering reference](ENGINEERING_REFERENCE.md) and [per-commit version guide](VERSION_GUIDE.md) for the current implementation.

## Contents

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

## 1. Requirements and decisions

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

## 2. Software and tools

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

## 3. Architecture and ownership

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

## 4. Data, identity and rating mathematics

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

### Explicit pack floors and rebuild safety

Each playable pack must have three distinct specialist batters and three specialist bowlers at 80+. Eligible top-three specialists have minimums 84/82/80 only if below them. Existing stronger values remain. Eligibility requires a rated team/season and 30 batting or 24 bowling balls.

Original values remain in performanceRatings, affected engine values in performanceStrengths, and teamBalance records floors. clear_team_balance restores originals before rebuilding so boosts never compound. The new engine adds no permanent card bonus.

The rebuild checks archive hashes, aligns membership, rates season/auction contexts, applies explicit floors, synchronizes modern pool/retention copies and runs both audits before runtime generation. Canonical outputs are written during the pipeline; this is not one atomic transaction across every file. Run it in a clean/recoverable checkout. Individual runtime writes use temporary files plus os.replace and avoid rewriting unchanged files.

The rebuild integration test executes the real pipeline twice in a disposable copy and checks stable membership, statistics and ratings. Audits establish supplied-evidence consistency, not independent resolution of uncertain identities.

## 5. Draft, lineup and auction rules

Existing drafts keep one pack visible. Large-room offers prefer useful legal choices, fill missing roles late and replace dead offers without charging rerolls. Rerolls never reset a turn deadline.

Each turn has a persisted two-minute deadline. Multiplayer's worker enforces it without browsers. Solo executes an overdue auto-pick when browser code runs again; a closed browser is not a background server. Old drafts without deadlines receive one fresh window, not repeated reconnect extensions.

Manual/timeout picks share the room lock/current-turn checks. Auto-selection picks the strongest legal available card in a preferred slot, with Impact as fallback. Both cannot win one turn. Keeper, bowling, overseas, identity and positional rules remain enforced.

Flexible batting positions retain drops: two places higher 9, one higher 3, natural 0, one lower 2, two lower 7. Openers share the opener mapping; specialist bowlers use late slots; Impact is separate. Batting-position penalties affect batting strengths, not bowling economy. Tests compare browser/server home/away shifts and opponent plans.

An impossible draft now persists draft.error, displays one recovery explanation and stops repeated automatic attempts. Picks remain preserved. Host Close, Leave and chat remain available. Legality rules are not silently relaxed to force progress.

The auction already supports sequential sets, retained contracts, 5/10-second clocks, server-owned lot completion, purses and AI. The current lot/lotKey prevents delayed actions applying to the next player. Tokens establish membership; a supplied playerId must match. Host actions require server authorization.

New bidBlockReason explains, in order: no lot, paused auction, closing lot, already leading, full squad, overseas cap, insufficient purse and insufficient reserve. It uses capacity 25 and reserves 0.30 Cr per remaining minimum place up to 18 contracts. Example: with 16 contracts, the current bid must leave one minimum contract's reserve after signing this player. This helper explains the UI; server financial checks remain authoritative.

## 6. HTTP, realtime and trust boundaries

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

## 7. Duplicate-action protocol and transactions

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

## 8. Reconnect and independent progress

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

## 9. Saved data and recovery

SQLite stores JSON snapshots in rooms/sessions tables with WAL and connection locks. WAL improves reader/writer behavior, not unlimited concurrent writers. Nonempty DATABASE_URL selects PostgreSQL pools (min 1/max 5, connect timeout 10 seconds). Local admin settings keep their separate SQLite store.

New saved_records decodes rows separately, rejects non-finite JSON and validates session/auction/online/settings shapes. One damaged room cannot prevent healthy rooms loading. Bad codes enter recovery_rooms and cannot be reused. Original rows remain untouched. Catalog compatibility checks saved keys, including bridged auction cards. Missing references require a matching catalog/backup, not guessed repair.

Admin settings have a distinct settings shape. Intermediate regression checks caught that they cannot use auction-room validation; the typed store preserves settings restart behavior.

Browser validSavedGame checks supported versions, screens, player/pack references, lineup length/uniqueness, rerolls and season fields. validAuctionSave checks its different shape. Compatible untagged older saves remain readable.

Malformed/unknown-key saves retain raw text and attempt a recovery copy. Failed backup sets savePreserved=false, blocking ordinary autosave from replacing the original. Download prioritizes the current damaged raw text over older recovery entries. A quota failure must not erase progress or download the wrong save. This preserves data; it does not automatically repair it.

## 10. Playback and completion

A match is simulated before viewing. Playback reads an immutable delivery log instead of rerolling outcomes with speed changes. Compact events reference batter/bowler indexes; codes include 0..6 runs, w wide, b bye/leg-bye, W bowler wicket and R run-out.

Pause stops progression, navigation cancels obsolete callbacks, and completion clears timers. Hidden tabs save/suspend viewing without extending authoritative draft deadlines.

Checkpoint identity combines room/season seed, stage, sides and innings totals. powerplay-playback-v2 retains 32 entries; v1 remains readable. Index must be an integer within the event count. Writes happen every six deliveries and on pause/redraw/exit/visibility changes.

A checkpoint includes index, paused, completed and seen. seen is a completion receipt: rewatching may reset current completed state but must not erase the previous celebration. Resume re-applies preceding events deterministically. Completed refreshes do not repeatedly animate results.

Committed season progress differs from visual position. Losing a recent checkpoint cannot erase a committed result. Old viewing positions can intentionally expire from bounded storage.

## 11. Unfinished edits and simple UI

app/edit-drafts.mjs uses powerplay-edits-v1. Rows contain a context key/object value. Malformed reads return null; writes replace the context and keep 16 newest contexts. Exceptions cannot crash gameplay.

Auction context includes game editId/room, franchise and career year. Online includes room/manager. Solo editId is created lazily and persisted, so refresh returns to the same context. Drafts cannot bleed into another team/season.

Planner recovery deduplicates selected keys and removes players no longer owned. It restores order without saving the lineup. Existing validation explains invalid selections. Explicit Save XII commits and clears that draft. Solo career trades restore selection/cash; online restores trade choices, scout and home/away tab. Recovery never spends purse, proposes/accepts a trade or changes ownership. Existing immediately committed lineup changes keep their original persistence.

No navigation-blocking popup was added. Recovery is local: clearing browser storage or moving devices does not transfer edits.

Disabled controls use nearby concise reasons. Bid hints share one helper; pending actions use one status; Save XII links to existing validation with aria-describedby. Larger overlapping warnings were avoided.

Visual polish keeps auction entry dominant and Play with Friends secondary. Mobile main entry occupies a full content row with minimum 44px target. Native details/summary hides optional player-pool technical text until requested. Existing palettes, tools and typography remain. No new settings, dashboards or decorative effects were introduced.

Dialogs contain Tab focus and restore the actual opener. WebKit did not reliably focus clicked buttons first, so dispatch explicitly captures the action opener instead of relying only on document.activeElement. Removed openers are not focused. Existing labels, visible focus, reduced motion, scrollable sheets and keyboard-height layouts remain covered.

## 12. Diagnostics and privacy

record_failure creates a reference with secrets.token_hex(5): ten hexadecimal characters. It records time, reference, allowlisted method, normalized route, status/category. Unexpected errors add exception class and at most four basename/line/function frames.

Dynamic online room codes become :room; unknown routes become /other; query strings disappear. New diagnostic entries exclude bodies, headers, tokens, names, player/room identifiers, exception messages and local variables. HTTP access logs also strip entire query strings.

Fictional example:

```json
{"time":1796774400,"reference":"0a1b2c3d4e","method":"POST","route":"/api/rooms/:room/act","status":500,"category":"internal","exception":"RuntimeError","frames":[{"file":"online_service.py","line":123,"function":"example"}]}
```

HTTP replies return that reference. Clients append it to unexpected errors in the existing message surface; ordinary validation remains concise. Operators correlate it with .data/diagnostics.log or stderr without requesting session credentials.

Files rotate at 262,144 bytes (256 KiB), with two backups. Approximate file budget is three files; host stderr retention is external. POWERPLAY_DIAGNOSTICS_PATH changes the path. If file setup fails, stderr remains; diagnostic failure must not break gameplay.

This records HTTP failures, not offline browser errors that never reach the server. No external analytics collector was added. These privacy guarantees apply to new diagnostic records/access-query redaction, not every possible existing platform log.

## 13. Simulation delivery by delivery

### Preparing the match

createSim returns match, innings, sides and bowlingPlan. match validates engineVersion, seeds Mulberry32, resolves venue and prepares sides. sides requires 12 distinct identities and at most four overseas players. It copies cards, applies chemistry and batting-position shifts, then derives elevens using the existing Impact rule: weakest batter excluded from batting and a different weakest bowler excluded from bowling.

The seed determines toss and the manager's call/ground tendency. Pitch quality uses a lognormal factor from seeded Box-Muller normal draws; pitch lean changes spin/pace help. These existing factors remain.

bowlingPlan builds legal 20 overs with four-over quotas and no consecutive overs per bowler. It uses phase effectiveness, named phase/off preferences and seeded mood. Bounded backtracking tries pools of five to seven bowlers, with a 20,000-step budget for a candidate pool. Impossible attacks throw rather than making illegal allocations.

### Each ball's context

Phases are overs 1..6, 7..15 and 16..20. A bounded wide branch adds an extra without consuming a legal delivery; a chase can finish on a wide. Otherwise the engine combines batter/bowler phase strength, bowling-type/head-to-head matchup, venue history, handedness, innings tendency and match situation.

The situation model compares wickets remaining to an expected curve. More wickets allow aggression; collapse encourages rebuilding. Required rate changes scoring/risk during a chase within bounded extremes. Elite class cushions hostile conditions. Existing skill still matters even with wider form.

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

### Scoring distribution

The combined mean multiplier includes batter rm/form/pr, bowler em divided by form, bowling pe, venue/innings factors, type/pair matchups, personal ground history, handedness, pitch/situation and version normalization. Boundary tendencies reshape baseline weights first.

runWeights uses exponential tilting rather than an approximate linear multiplier:

```text
weight(r) = baselineWeight(r) * exp(lambda*r), r in [0,1,2,3,4,5,6]
choose lambda so sum(r*weight(r))/sum(weight(r)) approaches targetMean
```

It performs 14 bisection steps over -8..8 and bounds targetMean to 0.05..5.8. Seeded weighted sampling selects runs. A zero can become a bye/leg-bye through the existing extras branch. Strike changes according to runs/extras and the over boundary.

### Full result

First innings sets target=score+1. Ties use existing Super Overs; abandonment/DLS/no-result simulation was not added. Results include both scorecards, falls, over totals, compact logs, winner/result, toss/pitch and player of the match. Playback and tables consume that result, not independent winner calculations.

## 14. Version 2 mathematics and calibration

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

### Failed candidate and normalization

Centered form does not guarantee centered aggregate cricket output: division by random factors and nonlinear survival/distribution rules change expectation. The first unnormalized candidate produced mean 200.67 and p90=255, failing existing gates. We kept the gates unchanged.

Version-2-only scoring normalization 0.98 restored mean runs near the prior engine while preserving wider form. Version 1 keeps factor 1 and old draws/formulas. This is empirical calibration for the supplied fixtures, not a universal cricket law or proof of out-of-sample accuracy.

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

## 15. Compatibility and deterministic replay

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

## 16. Seasons, statistics and results

The existing season builder accepts 2..10 distinct teams and uses seeded shuffled circle scheduling with home/away fixtures. Two sides play best-of-five, ending at three wins. Larger leagues retain the existing schedule, with 10-team seasons capped at 14 games per side.

Small leagues go directly to a top-two final; six or more use Qualifier 1, Eliminator, Qualifier 2, Final. League standings freeze at playoffs. Wins give two points. Net run rate tracks runs/balls for/against, charging an all-out side its full innings allocation. Cap tallies retain player/team identity, rates and evidence completeness.

Restore state stores table rows, batting/bowling maps, drawn-seed count, played count, playoffs, champion and completion. Restore reconstructs scheduling and advances seeded match draws to the saved count. Multiplayer separately keeps committed scorecards/logs; the restore summary is not falsely treated as a complete delivery archive.

## 17. Startup, performance and cleanup

Existing runtime compression hoists common metadata, includes modern auction cards and defers mode-specific auction code. It avoids repeated large catalog fetching/parsing and unchanged match-panel rebuilds. Gzip sidecars/ETags keep delivery light without a framework.

Startup/config/session/poll waits are bounded. Failure offers a working Retry, not endless loading/technical stack traces. Actual storage failure gives a short warning while in-memory play can continue.

Navigation closes/replaces obsolete streams, aborts requests, clears timers, cleans temporary listeners and checks current room/screen identities. Receipts, histories, edit contexts and checkpoints use bounded retention. Hidden decorative playback stops without altering authoritative server clocks.

Earlier 200-cycle soak measurements: DOM nodes stayed 6,580 and listeners 31; garbage-collected heap changed 13.20 to 13.46 MB; catalog/auction module each fetched once. A separate before/after desktop sample measured startup 0.346/0.347 seconds and retained heap about 13.11/13.14 MB. Twenty trade-form reopenings kept 37 listeners, nodes changed 8,087 to 8,080.

These are local samples, not proof of no leaks or low-end-phone speed. The latest small UI/engine pass did not repeat the prior 200-cycle soak; current browser journeys and ten-manager checks did run.

## 18. Verification and evidence

### Latest local matrix

41/41 command groups passed: 17 Python suites with 159 unittest cases, 18 Node suites, two data audits, three browser groups and a separate ten-manager Chromium group. Node assertions/browser scenarios are additional to the Python case count. A command group is not a count of unique features.

Chromium ran the full journey. Firefox/WebKit ran affected solo, multiplayer, edit-recovery, control, accessibility and visual checks. Zero unexpected console/network errors were reported; deliberate failures and expected unauthorized responses were tracked separately. Ten managers converged on identical cached results, standings and champion with profile records counted once.

The first new visual assertion compared a content button to the viewport rather than its padded container. It failed; the assertion was corrected and all three browsers rerun. No product fix was needed for that test error. Previous attempt metadata remains in final results.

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
- [Earlier reliability snapshot](GAMEPLAY_RELIABILITY_REPORT.md): 42 groups/155 Python cases, including additional historical checks.
- [Earlier UX snapshot](SIMPLE_UX_FAILSAFES.md): 40 groups/158 cases.
- [Latest simulation/UI report](SIMULATION_VARIETY_AND_UI_REPORT.md).

Historical case counts overlap; do not add them. The full tools/verify_local.py now has 43 groups, including the newer variety test, navigation soak and documentation-generator test. The latter was added after the 41-group gameplay run and has its own recorded check. Latest 41-group evidence skipped that already-run soak. Scratch orchestration ran independent groups with up to three workers; the committed full runner is the reproducible entry point. Isolated databases/servers prevented tests mutating production game data.

## 19. Setup, operation and deployment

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

## 20. Versions and future commits

[VERSION_GUIDE.md](VERSION_GUIDE.md) is generated from full Git history by [tools/build_version_guide.py](../tools/build_version_guide.py). Each source commit records full hash, date, subject/body, parents, file statuses, added/deleted line totals, and exact GitHub commit/check links. The [engineering reference](ENGINEERING_REFERENCE.md) maps current implementation symbols and checks.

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

## 21. Troubleshooting, learning exercises and limits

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

### Limits

Real PostgreSQL outage and physical Android/iPhone checks were explicitly skipped at the user's request. Docker startup failed and was stopped. Mocked adapters are not a live outage; browser resizing is not handset certification. No production deployment, human screen-reader certification, distributed-server validation or zero-bug guarantee is claimed.

Storage/history is bounded and can expire. Browser storage can be cleared/unavailable. Engine compatibility still depends on appropriate input catalog/settings. Audits establish consistency with supplied evidence, not independent verification of every disputed identity. Fixed seeds/scenarios cannot cover every future timing pattern or data change.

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
