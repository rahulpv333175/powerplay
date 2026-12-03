# Powerplay multiplayer stability report

Later correction: shared `next` requests could advance multiple matchdays and replace slower phones' playback. See [the parallel simulation fix](docs/local-verification/PARALLEL_SIMULATION_FIX.md) for the persisted per-manager progress model and regression evidence. Earlier checks below did not cover that concurrency failure.

Report finalized: **2026-12-03**. Scope: local servers and disposable SQLite rooms only. No production participants, sign-in or deployment.

## Authority, bidding and synchronization

Auction mutations retain per-room Condition/RLock serialization and durable persistence before a success response. The three-client concurrent opening-bid test produces exactly one successful bid and two 409 conflicts. Stale lot, purse/reserve, squad, overseas and unauthorized requests remain server validated. Client version checks, in-flight guards and delayed callback rechecks prevent old responses or queued auto-bids from applying to another room/lot. Private ceilings/tokens do not enter public room views, and nested active-auction ratings are stripped.

Long polls revalidate authorization after waiting. SSE revalidates membership before delivery, refreshes active presence and redacts query tokens from logs. Presence-only auction transitions now advance the version so disconnected badges can update without a bid.

## Lobby, kick and reconnection results

Server/fake-clock tests cover the five-minute deadline, forced launch, names/readiness, host migration and spectator exclusion. Browser tests cover the visible countdown, unready-manager confirmation, rename, refresh/resume and removal notification. A full real five-minute browser wait and every host-loss network timing were not repeated.

Removal revokes the token while preserving contracts, purse and any leading bid. That bid is honoured. A removed human franchise does not become an auction bot, and a spectator cannot inherit host authority. A human-only league includes eligible current managers; AI-enabled leagues preserve actual auction franchises and squads. After league creation, auction ownership and accelerated rounds are locked.

## Dynamic counts and rules

Human-only rooms are checked with **2–10 managers**. Pruning returns unjoined franchises' retained players to the ordered pool. Completed auction-to-league seasons finish at every count 2–10. Odd counts use byes with no self/nonexistent opponents; small finals and larger playoffs complete. Two teams use the existing best-of-five series. No unrelated all-time team padding occurs in auction leagues.

The final supported creation matrix is **36 combinations: 25 accepted / 11 rejected clearly**. Retained contracts that cannot fit a selected purse/overseas cap are not silently rewritten. Standard Retentions uses the supplied official opening purses explicitly; nonstandard caps deduct actual contracts. Squad caps are 6/8/10; playing XIIs remain capped at four overseas.

All ten AI profiles now recognize canonical set categories, and role reserves protect affordable domestic keeper/bowling coverage. Three seeded complete auctions assert purse/size/overseas/uniqueness/legal-XII invariants. This is targeted evidence, not a proof over every seed and preset. AI uses player quality from the local dataset and never another manager's private ceiling.

## Complete shared workflow

Independent browser contexts complete custom room creation → join/rename/chat/watchlist → force-start → kick → auction completion → host league launch → guest entry → proposed/accepted trade → ready/unlock → final results → refresh. The bridge ignores supplied client squads and transfers server-owned rosters, manager/franchise ownership, rules and frozen rating values. Repeated/concurrent launch returns the same persisted room. Code-only joins cannot take an auction seat; private auction credentials authorize manager recovery.

Trades validate ownership/recipient authority, both resulting XIIs, purse and overseas squad caps. Concurrent conflicting acceptance yields one successful exchange and an expired/rejected competing offer without duplicated players. Cancel, reject, expire and unlock states persist. Traded-away players are removed from plans; valid owned bench/lineup selections can be submitted before readiness. Pending offers expire when the season starts.

## Persistence and failures

SQLite service reconstruction proves private auction sessions, league seats, season progress and completed records survive local restarts. Browser refresh independently recovers active auctions and completed leagues. Injected failures prove auction/online rollback; a SQLite trigger demonstrates that room and session batch writes roll back together. Result recording is idempotent and saved with the enclosing mutation.

PostgreSQL adapters now use atomic room/session batches, but **no real local PostgreSQL server or test DSN was available**. Docker CLI is installed but its daemon is unavailable. Real PostgreSQL transaction/network/restart behavior is not claimed. DATABASE_URL does not silently fall back to SQLite, and no production credentials/data were used for tests.

Node 22+ is required for full multiplayer simulation. If unavailable, the service returns a reversible 503 rather than random unrelated scores.

## Remaining limits

- Legacy Auction was removed at the user's explicit request. Historical draft/reference cards remain; retired saves/rooms are preserved with clear feedback.
- At least two eligible human managers and legal participating XIIs are required to launch a shared league.
- Complete AI-enabled multi-human browser league permutations, sustained large-room load, physical mobile network/keyboard/audio behavior and production multi-process/deployment recovery were not exhaustively tested.
- External admin/account-merge functionality remains incomplete; it is separate from the verified local guest workflows.

Evidence: tests/test_stabilization.py, tests/auction_2026_server.py, tests/test_auction_http.py, tests/test_online_service.py, tests/test_online_http.py, tests/auction-2026.mjs, tests/stabilization.mjs, tests/browser_flows.py and docs/local-verification/results.json/logs.
