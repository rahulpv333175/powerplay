# Powerplay bug fix report

Report finalized: 2026-12-03, Asia/Calcutta. All executable reproductions use disposable local data. The initial checkout already had the selected-overseas-limit bid/sale correction and its test; those changes were preserved and verified. No tests were disabled to obtain success.

There are 39 tracked findings: 35 corrected bug groups, the explicit user-requested removal of Legacy Auction, two pre-existing incomplete admin/account features, and one unverified deployment risk. Fixed-and-verified labels refer to the named local regression evidence; they do not imply physical-device, PostgreSQL or production verification.

Reproduce a finding with its named test file (python -B -X utf8 tests/FILE.py or node tests/FILE.mjs), or the named browser journey. The root-cause paragraph records the original actual behavior. Expected behavior is the corrected behavior described below, including rejection without partial state mutation. The health matrix distinguishes narrower patch verification from broader feature coverage.

## B01 — Forged/unauthorized auction league creation

Severity: **Critical**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Client squads and an unrelated online token were trusted.

**Expected behavior/fix:** Authenticate the auction bearer, host, phase and eligible ownership; ignore client franchises.

**Affected files:** server.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_bridge_authorization_completion_idempotence_and_ownership; test_auction_http.py.

## B02 — Empty league bridge and invalid browser handoff

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Transferred squads were unused; the client used a nonexistent token key and unsupported route.

**Expected behavior/fix:** Populate authoritative squads, managers, snapshots and rules and enter through the existing online client.

**Affected files:** online_service.py; app/auction.js; app/online.js; app/app.js; tools/online_sim.mjs.

**Reproduction/regression:** tests/browser_flows.py::stabilization.

## B03 — Duplicate league rooms on retry

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Each launch allocated another room.

**Expected behavior/fix:** Recover the persisted auctionCode under the service lock and rebind eligible managers to the same room.

**Affected files:** online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_league_lineup_ownership_lock_and_concurrent_bridge.

## B04 — Unrelated AI teams padded into auction leagues

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Draft league padding ignored the actual auction participants.

**Expected behavior/fix:** Use actual auction teams and preserve the human-only/AI-enabled policy.

**Affected files:** online_service.py; tools/online_sim.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_completed_human_leagues_two_through_ten.

## B05 — Odd-team leagues could not generate fixtures

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Circle scheduling required even team counts.

**Expected behavior/fix:** Add byes, distinct-team validation and complete odd-team home/away fixtures.

**Affected files:** sim/league.mjs.

**Reproduction/regression:** tests/stabilization.mjs: 27 seeded 2-10-team seasons.

## B06 — Season snapshots aliased live standings

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** state() and restore reused mutable row objects.

**Expected behavior/fix:** Clone exported state and restore inputs.

**Affected files:** sim/league.mjs.

**Reproduction/regression:** tests/stabilization.mjs: restored and uninterrupted final states.

## B07 — Unjoined franchises stranded retained players

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** No-bot pruning deleted teams without returning their contracts to the pool.

**Expected behavior/fix:** Return retained players before pruning and keep canonical set order.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_no_bot_pruning_returns_abandoned_retentions_to_pool.

## B08 — Custom purse settings could mint money

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Over-budget contracts were clamped to a positive purse and retention costs were misleading.

**Expected behavior/fix:** Deduct actual contracts, reject impossible budgets/retentions before mutation and explicitly label official replay budgets.

**Affected files:** auction_service.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_presets_validate_every_format_and_conserve_custom_purses.

## B09 — Overseas caps were inconsistently enforced

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Arbitrary settings were coerced; completion and in-place UI controls assumed eight.

**Expected behavior/fix:** Validate 6/8/10 and use the selected squad cap throughout. Preserve the starting uncommitted bid/sale cap fix.

**Affected files:** auction_service.py; auction_catalog.py; app/auction.js.

**Reproduction/regression:** tests/auction_2026_server.py::test_custom_overseas_limit_applies_to_bids_and_sales.

## B10 — Kick could turn a human franchise into a bot

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** AI control was inferred only from current room members.

**Expected behavior/fix:** Freeze human-controlled franchises, revoke tokens, preserve contracts and honour a leading bid; confirm removal and lock ownership after league launch.

**Affected files:** auction_service.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_kick_leading_bid_preserves_sale_and_never_activates_bot; browser_flows.py::stabilization.

## B11 — Spectators could inherit host authority

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Migration selected any active participant.

**Expected behavior/fix:** Select only active managers.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_spectator_never_inherits_host.

## B12 — Revoked/left members could receive waiting updates

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Long-poll/SSE authorization was performed before the wait or only at stream creation.

**Expected behavior/fix:** Revalidate membership after waits and before deliveries and stop removed clients' cues/auto-bids.

**Affected files:** auction_service.py; server.py; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_waiting_poll_rechecks_revoked_session; browser_flows.py::stabilization.

## B13 — Active auctions leaked nested player ratings

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Only pool and unsold entries were stripped; retained/purchased/eligible rosters remained rated.

**Expected behavior/fix:** Recursively strip active views and guard auction-specific local rating displays/rehydration.

**Affected files:** auction_service.py; app/auction.js; app/auction-features.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container.

## B14 — Retained players lacked frozen snapshots

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Snapshots only covered available pool players.

**Expected behavior/fix:** Include retained contracts and transfer snapshot values to leagues.

**Affected files:** auction_service.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_no_rating_or_private_token_in_any_active_player_container.

## B15 — Countdown audio replayed on unrelated updates

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Each update reset cue tracking and the initial DOM redraw reset remaining seconds.

**Expected behavior/fix:** Track clock identity, initialize remaining seconds correctly, silence pause/sold/unsold and catch audio resume rejection.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/auction-2026.mjs: final-five-second cue regression.

## B16 — Chat history, reading position and typed drafts were lost

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Incremental chat kept twelve entries; full renders discarded scroll and input state.

**Expected behavior/fix:** Render bounded full history, skip unchanged messages and preserve follow/scroll/draft focus across renders.

**Affected files:** app/auction.js; app/app.js.

**Reproduction/regression:** tests/auction-2026.mjs: chat regression; browser_flows.py::stabilization.

## B17 — Chat spam lacked a per-manager interval

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Length bounds existed but repeated messages were immediately accepted.

**Expected behavior/fix:** Enforce a 500 ms server interval and 429 response with existing length/room checks.

**Affected files:** auction_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_chat_validation_rate_limit_and_isolation.

## B18 — Private watchlists carried across room identities

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Watchlists/ceilings were global session state and nonfinite/excessive values were accepted.

**Expected behavior/fix:** Persist per private room, clear on new joins, validate finite affordable values and clear removed ceilings.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/browser_flows.py::stabilization; auction-2026.mjs.

## B19 — Queued auto-bids could send stale or duplicate requests

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Callbacks did not consistently recheck lot/pass state and no client in-flight guard existed.

**Expected behavior/fix:** Recheck lot/phase/pause/pass/ceiling and serialize in-flight bid requests; retain authoritative server validation.

**Affected files:** app/auction.js.

**Reproduction/regression:** tests/auction-2026.mjs: delayed/paused callbacks; test_auction_http.py: concurrent bids.

## B20 — AI personalities missed server/canonical categories

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Server profiles were incomplete; old FA/SP/WK/AL category names did not match FA1/UFA1 and similar sets.

**Expected behavior/fix:** Apply all ten profiles, normalize category IDs, resolve marquee roles and add per-slot budgets.

**Affected files:** server.py; auction_service.py; app/auction.js; app/auction-ai.mjs.

**Reproduction/regression:** tests/test_stabilization.py::test_all_ten_personalities_apply_to_canonical_set_ids.

## B21 — AI auctions could finish without legal XIIs

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Generic reserves did not protect keeper/bowling coverage and natural completion differed from End Auction.

**Expected behavior/fix:** Reserve affordable domestic role coverage and fill affordable legal-XII gaps from unsold players at natural server completion.

**Affected files:** auction_service.py; auction_catalog.py; app/auction-ai.mjs; app/auction.js.

**Reproduction/regression:** tests/test_stabilization.py::test_seeded_ai_auctions_finish_with_legal_purses_and_unique_ownership.

## B22 — Multiplayer post-auction trades changed only one browser

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The local swap implementation was exposed in multiplayer.

**Expected behavior/fix:** Use the shared authenticated league trade window; constrain and validate the solo swap path.

**Affected files:** app/auction.js; app/online.js; online_service.py.

**Reproduction/regression:** tests/browser_flows.py::stabilization; test_stabilization.py trade regressions.

## B23 — Trade lifecycle lacked unlock/cancel/conflict expiry

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Ready was one-way and competing offers remained pending.

**Expected behavior/fix:** Add unready/cancel, expire conflicting/season-start offers, validate owned XIIs and serialize acceptance.

**Affected files:** online_service.py; app/online.js.

**Reproduction/regression:** tests/test_stabilization.py::test_conflicting_trade_atomicity_cancellation_and_unlock.

## B24 — Trades left stale bowling/away plans

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Per-opponent plans were not cleared after player ownership changed.

**Expected behavior/fix:** Reset affected away/per-opponent plans, remove generic references and preserve contract/purse ownership.

**Affected files:** online_service.py.

**Reproduction/regression:** tests/test_stabilization.py trade regressions.

## B25 — League room/results/profile writes could partially commit

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Rooms and sessions used separate transactions, including nested result persistence.

**Expected behavior/fix:** Add atomic SQLite/Postgres batches, commit results with the enclosing mutation and restore memory after failures.

**Affected files:** db_store.py; online_service.py.

**Reproduction/regression:** tests/test_stabilization.py::test_sqlite_batch_rolls_back_all_writes; test_online_storage_failure_rolls_back_trade.

## B26 — Analytics misrepresented budgets and squad balance

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Efficiency assumed 120 minus purse; average squad ratings were labelled balanced and fallback/zero-price values distorted ratios.

**Expected behavior/fix:** Use actual contracts including retentions, strongest legal rated XII, comparable buys, deterministic ties and metric explanations.

**Affected files:** app/auction-analytics.mjs; app/auction.js.

**Reproduction/regression:** tests/stabilization.mjs: analytics regressions.

## B27 — Player of the Match differed between UI and engine

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Two formulas and name/object-based tallies split all-rounder contributions or merged names.

**Expected behavior/fix:** Use one engine-owned stable-identity function with deterministic ties and existing run/ball/wicket/economy scoring.

**Affected files:** sim/match-awards.mjs; sim/engine.mjs; app/app.js.

**Reproduction/regression:** tests/stabilization.mjs: awards; browser_flows.py::single_player_draft.

## B28 — Sticky mobile controls targeted nonexistent classes

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** CSS selected paddle-controls/bid-controls instead of bidding-controls.

**Expected behavior/fix:** Use actual markup, fixed safe-area controls below modals, content spacing and bounded portrait/landscape layouts.

**Affected files:** app/auction.css.

**Reproduction/regression:** tests/browser_flows.py::stabilization: 320x568, 390x844, 720x1024, 844x390.

## B29 — Automatic summary overwrote a manually opened scorecard

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The delayed post-match popup was not cancelled by scorecard/analysis actions.

**Expected behavior/fix:** Cancel that pending popup when users open either view.

**Affected files:** app/app.js.

**Reproduction/regression:** tests/browser_flows.py::single_player_draft; initial-failures logs.

## B30 — Non-host managers could close a draft room

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** The server close action lacked a host guard.

**Expected behavior/fix:** Authorize host-only room closure and show its button only to the host.

**Affected files:** online_service.py; app/online.js.

**Reproduction/regression:** tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation.

## B31 — Idle online/disconnected indicators could remain stale

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Presence changes did not advance room versions and SSE did not refresh active presence.

**Expected behavior/fix:** Publish auction presence transitions and refresh validated SSE presence on delivery.

**Affected files:** auction_service.py; server.py.

**Reproduction/regression:** tests/test_stabilization.py::test_idle_presence_changes_are_broadcast.

## B32 — SSE tokens appeared in access logs

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Default request logging printed token query strings.

**Expected behavior/fix:** Redact query tokens and finish disconnected SSE handlers cleanly.

**Affected files:** server.py.

**Reproduction/regression:** tests/test_online_http.py; local server logs.

## B33 — Malformed input could crash handlers or silently choose another team

Severity: **Medium**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Untrusted names/actions used string/dict operations without shape validation; occupied joins fell back silently.

**Expected behavior/fix:** Validate shapes, return readable 400/409 errors and explain missing saved player records.

**Affected files:** auction_service.py; online_service.py; auction_catalog.py.

**Reproduction/regression:** tests/test_stabilization.py::test_malformed_actions_and_taken_franchise_reject_safely; test_missing_saved_player_record_returns_clear_error.

## B34 — Missing Node produced unrelated random scorecards

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Fallback simulation did not use real engine squads or fixtures.

**Expected behavior/fix:** Return a reversible 503 and document Node 22+ as required instead of inventing results.

**Affected files:** online_service.py; README.md.

**Reproduction/regression:** tests/test_stabilization.py::test_missing_engine_and_guest_close_reject_without_mutation.

## B35 — Tests could inherit external databases/sign-in

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** Some tests imported the server before isolating both stores and inherited DATABASE_URL.

**Expected behavior/fix:** Use disposable paths, disable external credentials and provide one isolated local runner. Back up and remove only the one timestamp-identified room/session created by the initial unsafe baseline; preserve earlier rooms.

**Affected files:** tests; tools/verify_local.py.

**Reproduction/regression:** tests/tools/verify_local.py: complete local matrix.

## B36 — Legacy Auction pool could not support ten legal teams

Severity: **High**. Final status: **Fixed and Verified**.

**Original behavior/root cause:** 75 domestic players could not supply the required 80 domestic XII places.

**Expected behavior/fix:** User explicitly requested complete removal: delete UI/mode/pool/importer support, reject new rooms and retain old saves with retired-format feedback.

**Affected files:** app/auction-data.js; app/auction.js; auction_catalog.py; auction_service.py; tools/import_2026.py.

**Reproduction/regression:** tests/test_stabilization.py::test_removed_legacy_mode_rejects_new_and_preserves_old_rooms; auction-2026.mjs; browser_flows.py::pool_and_sets.

## B37 — Admin settings backend is incomplete

Severity: **Medium**. Final status: **Incomplete**.

**Original behavior/root cause:** app/admin.js calls absent /api/admin.

**Expected behavior/fix:** No external admin identity/authorization design invented in this local stabilization task.

**Affected files:** app/admin.js; server.py.

**Reproduction/regression:** Source review only.

## B38 — Account merge is a placeholder

Severity: **Medium**. Final status: **Incomplete**.

**Original behavior/root cause:** /api/merge returns games:0 and external account binding is not implemented.

**Expected behavior/fix:** Local guest flows tested; external authenticated migration remains incomplete and no sign-in attempted.

**Affected files:** app/auth.js; app/online.js; server.py; online_service.py.

**Reproduction/regression:** Source review only.

## B39 — Exact-tested-commit deployment is not proven

Severity: **High**. Final status: **Unverified**.

**Original behavior/root cause:** Deploy hook does not pin the tested SHA and Render independent auto-deploy settings are external.

**Expected behavior/fix:** Add local regressions to CI; do not claim remote workflow/Render settings were verified.

**Affected files:** .github/workflows/checks.yml; render.yaml.

**Reproduction/regression:** Local YAML review only.

## Browser failure evidence

The expanded full solo draft/season test reproduced the automatic-summary/scorecard race in Chromium and Firefox. Initial failing logs are retained in docs/local-verification/initial-failures/. The test still opens the scorecard immediately; the fix cancels the pending popup. Full local reruns, rather than source inspection alone, establish the final result. Normal cancelled polling connections and deliberate removed-session 401 responses are distinguished from unexpected browser errors.

## Remaining work

Admin authorization/settings persistence and authenticated account merge are incomplete. Actual GitHub/Render deployment and real PostgreSQL behavior are not verified in this local-only task. Legacy is removed rather than expanded, as explicitly requested by the user. Existing retired saves/rooms are preserved with a clear retired-format response, not silently converted.

