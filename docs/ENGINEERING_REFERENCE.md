# Engineering reference

Current source ownership and regression commands for the reliability, UX, simulation and documentation work. Read the [learning guide](POWERPLAY_ENGINEERING_GUIDE.md) for reasoning and the [version guide](VERSION_GUIDE.md) for commit history. This inventory identifies symbols; it is not a claim that every function was newly implemented.

## Changed Python modules and definitions

### [auction_service.py](../auction_service.py)

Top-level: `AuctionError`, `AuctionService`.

Methods: `AuctionError.__init__`, `AuctionService.__init__`, `AuctionService.start`, `AuctionService.close`, `AuctionService.hash_token`, `AuctionService._commit`, `AuctionService._event`, `AuctionService._chat`, `AuctionService._room`, `AuctionService._member`, `AuctionService.view`, `AuctionService._identity`, `AuctionService.create`, `AuctionService.join`, `AuctionService.get`, `AuctionService.next_bid`, `AuctionService.lot`, `AuctionService.can_buy`, `AuctionService.valid_jump`, `AuctionService._bid`, `AuctionService._complete_sale`, `AuctionService._finish`, `AuctionService._next`, `AuctionService._request_control`, `AuctionService._apply_control`, `AuctionService._complete_squads`, `AuctionService._ai_can_complete`, `AuctionService._ai`, `AuctionService._start_auction`, `AuctionService.tick`, `AuctionService.act`, `AuctionService._act`.

### [db_store.py](../db_store.py)

Top-level: `saved_records`, `catalog_compatible`, `SqliteRoomStore`, `PostgresRoomStore`, `SqliteOnlineStore`, `PostgresOnlineStore`, `open_auction_store`, `open_online_store`.

Methods: `SqliteRoomStore.__init__`, `SqliteRoomStore.save`, `SqliteRoomStore.load`, `SqliteRoomStore.close`, `PostgresRoomStore.__init__`, `PostgresRoomStore.save`, `PostgresRoomStore.load`, `PostgresRoomStore.close`, `SqliteOnlineStore.__init__`, `SqliteOnlineStore.load_all`, `SqliteOnlineStore.save_session`, `SqliteOnlineStore.save_room`, `SqliteOnlineStore.save_batch`, `SqliteOnlineStore.close`, `PostgresOnlineStore.__init__`, `PostgresOnlineStore.load_all`, `PostgresOnlineStore.save_session`, `PostgresOnlineStore.save_room`, `PostgresOnlineStore.save_batch`, `PostgresOnlineStore.close`.

### [diagnostics.py](../diagnostics.py)

Top-level: `safe_route`, `record_failure`.

Methods: None.

### [online_service.py](../online_service.py)

Top-level: `OnlineError`, `OnlineService`.

Methods: `OnlineError.__init__`, `OnlineService.__init__`, `OnlineService.start`, `OnlineService.close`, `OnlineService.tick`, `OnlineService.db`, `OnlineService._build_packs`, `OnlineService._save_session`, `OnlineService._restore_room`, `OnlineService._save_room`, `OnlineService._session`, `OnlineService._room`, `OnlineService._player`, `OnlineService.recover_host`, `OnlineService.create_session`, `OnlineService.profile`, `OnlineService.my_rooms`, `OnlineService._new_player`, `OnlineService.create_room`, `OnlineService.create_room_from_auction`, `OnlineService._new_room`, `OnlineService.join_room`, `OnlineService._deal_pack`, `OnlineService.refresh_draft_offer`, `OnlineService._start_draft`, `OnlineService._advance_draft`, `OnlineService._ai_draft_pick`, `OnlineService._sim_season`, `OnlineService._remember_season_step`, `OnlineService._player_season`, `OnlineService._next_season`, `OnlineService._record_results`, `OnlineService._sim_season_py`, `OnlineService.act`, `OnlineService._act`, `OnlineService.matches`, `OnlineService.view`.

### [server.py](../server.py)

Top-level: `get_next_bid`, `calculate_ai_valuation`, `Handler`, `ThreadedTCPServer`.

Methods: `Handler.__init__`, `Handler.log_message`, `Handler.end_headers`, `Handler.reply`, `Handler.token`, `Handler._sse_room`, `Handler.do_GET`, `Handler.do_HEAD`, `Handler.list_directory`, `Handler.do_POST`.

### [tools/build_version_guide.py](../tools/build_version_guide.py)

Top-level: `git`, `render`, `main`.

Methods: None.

### [tools/rate_cricsheet.py](../tools/rate_cricsheet.py)

Top-level: `sync_copies`.

Methods: None.

### [tools/verify_local.py](../tools/verify_local.py)

Top-level: .

Methods: None.

## Changed JavaScript modules and named functions

Nested functions are included where named; action-map entries and anonymous callbacks remain in linked source.

### [app/action-feedback.mjs](../app/action-feedback.mjs)

Exports: `bidBlockReason`.

Named functions: `bidBlockReason`.

### [app/app.js](../app/app.js)

Exports: No named exports.

Named functions: `setNeutral`, `side`, `chemLine`, `balanceReport`, `styleNudge`, `nameParts`, `homeSpot`, `playerCard`, `playerGrid`, `resultRow`, `post`, `badge`, `saveClub`, `clubSheet`, `readClub`, `referenceRoster`, `roster`, `whySheet`, `summary`, `reviewSheet`, `scorecard`, `inspect`, `openSheet`, `playback`, `apply`, `prob`, `paint`, `finish`, `ensureAuction`, `buildSeason`, `playOne`, `rollPack`, `render`, `draftTick`.

### [app/auction-features.mjs](../app/auction-features.mjs)

Exports: `createAuctionFeatures`.

Named functions: `createAuctionFeatures`, `targets`, `editKey`, `keepEdits`, `planner`, `shortlist`, `comparison`, `report`, `history`, `completedSeason`, `career`, `toolbar`.

### [app/auction.js](../app/auction.js)

Exports: `createAuction`.

Named functions: `createAuction`, `playSound`, `showToast`, `launchConfetti`, `draw`, `buildModeSetup`, `initSession`, `refreshRatings`, `normalizePool`, `savedDisplayName`, `saveDisplayName`, `roomSessions`, `rememberRoom`, `save`, `currentLot`, `userFranchise`, `stopTimer`, `updateBidTimerDOM`, `resetBidTimer`, `scheduleAiCounterBid`, `scheduleAutoAdvance`, `advanceGavelOnTimeout`, `updateChatDOM`, `updateAuctionRoomDOM`, `renderSetProgress`, `renderAuctionFeed`, `updatePoolDOM`, `renderRatingBadge`, `calculateValuation`, `scheduleNextTick`, `auctionTick`, `placeBid`, `completeSale`, `resumeSoloClock`, `skipSoloSet`, `finishSoloAuction`, `afterCurrentLot`, `finalizeSale`, `randomizeNextLot`, `randomizeFirstLot`, `nextLot`, `buildPlayingXI`, `mpAct`, `onRoomUpdated`, `startMpLongPoll`, `checkUrlInvite`.

### [app/edit-drafts.mjs](../app/edit-drafts.mjs)

Exports: `readEdits`, `writeEdits`.

Named functions: `readEdits`, `writeEdits`.

### [app/online.js](../app/online.js)

Exports: `createOnline`.

Named functions: `createOnline`, `post`, `session`, `clubChanged`, `loadProfile`, `records`, `saveFormEdits`, `connect`, `leave`, `update`, `playNext`, `chat`, `enter`, `accountSheet`, `carryOver`, `arrive`, `screen`, `filterHistory`.

### [app/saved-game.mjs](../app/saved-game.mjs)

Exports: `readPlayback`, `writePlayback`, `validSavedGame`, `validAuctionSave`.

Named functions: `readPlayback`, `writePlayback`, `validSavedGame`, `validAuctionSave`.

### [app/why.mjs](../app/why.mjs)

Exports: `explain`, `review`.

Named functions: `explain`, `review`.

### [sim/engine.mjs](../sim/engine.mjs)

Exports: `SIMULATION_VERSION`, `matchDayForm`, `TUNE`, `runWeights`, `dismissalChances`, `rng`, `createSim`.

Named functions: `matchDayForm`, `runWeights`, `dismissalChances`, `rng`, `createSim`, `sides`, `bowlingPlan`, `innings`, `match`.

### [sim/league.mjs](../sim/league.mjs)

Exports: `versus`, `createSeason`, `season`.

Named functions: `createSeason`, `record`, `season`.

### [tools/online_sim.mjs](../tools/online_sim.mjs)

Exports: No named exports.

Named functions: See linked action/module definitions.

## Full local check inventory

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

## Important numerical bounds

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

## Evidence and maintenance

Gameplay evidence is under [local-verification](local-verification/). Version-guide generation/tests and documentation validation have separate records in documentation-checks.json. This symbol inventory is a documentation snapshot, while VERSION_GUIDE.md is regenerated after future commits. Update this reference when ownership or the verification matrix changes.
