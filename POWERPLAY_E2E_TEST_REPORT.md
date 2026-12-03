# Powerplay local end-to-end test report

Latest recheck: **19/20 groups passed**, with an unresolved intermittent Chromium invite timeout. See [the recheck](docs/local-verification/RECHECK.md). The all-pass figures below describe the earlier run.

Report finalized: **2026-12-03**, Asia/Calcutta. Environment: Windows, Python 3.12.10, Node v22.23.4, Playwright 1.65.1. Local browser binaries: **Chromium 159.0.8154.6**, **Firefox 159.0**, **WebKit 27.2**.

All browser journeys use localhost on disposable ports with temporary SQLite room/session databases. The local runner disables external database and sign-in configuration. No Render sign-in, deployment, production request or external account operation was performed.

## Actual recorded results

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

## Browser journey inventory

1. **Solo auction/career:** comparison, shortlist, planner, completed auction, legal tournament, results/statistics, mobile table layout and next franchise season.
2. **Complete solo draft:** twelve legal historical picks, playing squad, match playback/skip, scorecard and Player of Match, league/playoffs/champion and saved-season restoration.
3. **Player pool/modes:** exact deduplicated count, search/empty/reset states, set filter, mobile width and removal of Legacy mode. A seeded old-format save shows retired feedback without silent conversion, and selectors contain only the three supported modes.
4. **Two-manager live auction:** create/join/ready, host-only controls, lot progression, bids, pause, refresh, private history, summary and squad completion.
5. **Draft multiplayer/reference:** account/profile modal, player/reference squads, full two-manager 24-pick draft, series simulation, rematch and records.
6. **Stabilization journey:** three independent managers, 45 Cr/6-overseas human-only rules, rename, escaped and long chat, follow versus old-reading scroll, one reaction per click, unready force-start, private watchlists, mobile fixed controls/modals, kick/revocation, completed auction, authenticated host/guest league entry, proposed/accepted trade, ready/unlock, final results and refresh.

Desktop viewport: **1280×900**. Auction viewport assertions: **320×568, 390×844, 720×1024, 844×390**. The actual mobile screenshot is docs/local-verification/mobile-auction.png. This is viewport emulation, not physical-device certification.

Browser monitoring rejects unexpected console/network failures and server 5xx responses. Deliberate unauthorized responses after removal, favicon requests and normal cancelled polling requests are distinguished from unhandled errors. Each command's log reports the observed result.

## Regression/failure evidence

The added solo draft/season journey reproduced a real automatic-summary/scorecard race in Chromium and Firefox: the scheduled popup replaced a manually opened scorecard before the close click. Initial failing logs are retained under docs/local-verification/initial-failures/. The correction cancels the pending popup; the test still opens the scorecard immediately. The retired-save browser check additionally caught a route handler resetting retired state to the hub; the route is corrected. The draft test waits for the visible pack-deal reels to stop before selecting, preserving the twelve-pick assertions rather than racing an unfinished animation. No assertion was removed or weakened to hide this problem.

Initial loopback failures were Windows sandbox restrictions; the local HTTP/browser suites were rerun with local network access. An early WebKit test race was corrected by waiting for the authoritative pause response before the next test click. Actual application defects found afterward were fixed at their responsible layer.

## Automated integration/simulation coverage

- Supported creation presets: **36 combinations**, **25 accepted / 11 explicitly rejected**. The earlier 48-combination result included Legacy before its requested removal. Every full auction/browser/preset permutation was not run.
- Human-only rooms and completed auction-to-league seasons for **2–10 managers**.
- **27 seeded seasons** across 2–10 teams, including byes, equal fixture counts, legal opponents, final results and deterministic restoration.
- Three complete seeded AI auctions sampling 45/80/150 Cr and 6/8/10 caps, with purse, squad size, overseas, uniqueness and legal-XII assertions.
- **300 match invariants** and **820 calibration matches** against **164** local reference fixtures.
- Rating/card audit: **3,859 cards / 3,561 unique player-seasons**. Eight manual local benchmark entries are recorded in rating-benchmarks.json.
- Concurrent opening bids, revoked waiting polls, conflicting trade acceptance, duplicate league creation, ownership validation, SQLite failed-write rollback and service reconstruction.

## Not executed / not claimed

Real PostgreSQL integration; actual GitHub Actions or Render behavior; authenticated admin/account-merge workflows; physical mobile keyboards, audio or screen readers; every slow-network interruption; full real five-minute lobby expiry and every host-loss browser timing; long-duration production-scale load. These are not counted as passing simply because source or SQLite tests exist.

## Reproduction

Install Playwright and its Chromium/Firefox/WebKit binaries; ensure Node 22+ is on PATH. Run:

    python -B -X utf8 tools/verify_local.py

Focused browser flags are --solo, --draft, --pool, --multiplayer, --online and --stability. POWERPLAY_BROWSER selects chromium, firefox or webkit. All test room/session data is temporary. The source-discovered control list is docs/local-verification/action-inventory.csv; individual exhaustive testing of every control is not implied by a source inventory.
