# Comprehensive regression test report

## Local run results

- Online lifecycle suite: 6 tests pass, including authorized disconnected-manager takeover, reclaim, and stale-host recovery.
- Parallel simulation suite: 15 tests pass; it covers 2–10 managers, all three multiplayer room modes, duplicate and stale requests, fast/slow pacing, restart, cache consistency, database write failure, and rollback.
- Chromium browser flows: the two-manager draft/series path passes with the new Sync Room and playback assertions; the auction-to-league stability journey passes with the new trade preview assertion. Browser console/network checks reported zero unexpected errors for the draft/series run.
- The full `tools/verify_local.py` Chromium browser flow passed, including solo, auction, multiplayer draft/series, and stabilization checks (129.8 seconds).
- The focused WebKit multiplayer draft/series flow passed. Its later legacy auction stability scenario failed before entering the room because the browser test submitted an empty display name. Firefox could not start in this sandbox: its headless process exited while accessing a Windows registry API.
- Ten concurrent Chromium contexts: passed. Ten clients requested the same round concurrently; the server generated five first-round fixtures once. The full run ended with 74 unique fixtures and identical final standings/champion across clients. A deliberately lost committed response and refresh recovered without duplication. Playback request times were 0.293–1.303 seconds and explicit batch simulations 0.739–2.900 seconds in this local run.
- Simulation calibration: 820 generated matches (five seeds per each of 164 archive fixtures) are checked against real totals, wickets, chase rate, score spread, and innings phases.
- Existing Python, JavaScript, rating-audit, position, and simulation checks passed through the baseline run. Changed Python/JavaScript files also pass syntax checks.

## Test harness corrections

`tests/browser_sync.py` now opens its read-only SQLite assertion database using `Path.as_uri()`, so its database URI is valid on Windows. Playwright requires `PLAYWRIGHT_BROWSERS_PATH` to point to the already-installed local browsers in this environment.

## Not verified

The complete `tools/verify_local.py` matrix could not finish across all browser engines because of the Firefox launch failure; the focused WebKit auction scenario also hit the empty-name test failure. The Chromium full matrix and 10-user sync test passed. No deployed Render instance, GitHub push, live PostgreSQL, physical phone, or public-network test was used.


## Final card balance and matchday selector pass

The revised card model passed the 3,859-card audit and 18 rating tests twice. Simulation checks passed 300 invariant matches and the 820-match calibration gates. Fifteen parallel service tests passed. Chromium completed solo draft/season, multiplayer draft/series and auction-to-league stability journeys. Ten concurrent Chromium clients completed 74 unique fixtures with identical final results and successful lost-response recovery. A second solo browser run explicitly exercises the matchday, playoffs and final dropdown options. Multiplayer saved match history now provides a stage dropdown and explicit scorecard actions for both draft and auction-created leagues.

The batting contribution floor is a documented gameplay choice and has not been proven to improve predictive accuracy. Existing rooms retain their saved results. Restart the local server and refresh browser tabs to load regenerated cards. Physical devices and live PostgreSQL remain outside these local checks.


## Specialist bowling and expanded-position verification

- All 166 draftable team-season packs have at least one 80+ card; 164 have at least two. Punjab 2015 and 2016 each have one. `FRANCHISE_SEASON_RATING_AUDIT.csv` lists every pack, counts and three strongest players. Synthetic one-card legacy franchise entries for 2026 are not eligible draft packs.
- Four new Python regressions pass: every-card browser/server allowed-position parity, both screenshot bowlers legal before the first pick, two-position boundaries, and every-pack rating coverage.
- Position tests confirm 1/2-position penalties, immutable base ratings, batting-only effects and exact same-seed authoritative multiplayer/solo equivalence for home and away orders.
- Eighteen rating checks, six lifecycle checks, fifteen parallel simulation checks, 300 match invariant checks, 820-match calibration and 27 seeded season checks passed.
- Ten Chromium contexts completed 74 fixtures with identical final standings, idempotent retry behavior and recovery after response loss. No unexpected browser errors were reported.
