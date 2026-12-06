# Local admin and gameplay stability release notes

Verification date: 6 December 2026 (Asia/Kolkata).

This update adds the missing local admin settings API and fixes mobile room layouts, repeated match effects, mode switching, and request races. It preserves existing room/session persistence and match-generation rules. GitHub publication is separate from deployment; this work does not invoke Render or a deployment hook.

## Local admin settings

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

## Match playback and result effects

Previously, rebuilding the match DOM replayed delivery, milestone, and result animations even when the match had not advanced. Playback now distinguishes an advancing delivery from a redraw. Redrawing paused/completed playback disables entrance effects; finishing an already completed match does not replay the winning entrance. Completed win-predictor percentages come directly from the actual winner.

Pause, resume, four playback speeds, Skip, scorecards, summaries, posts, and independent multiplayer progression retain their existing controls. Browser regressions verify that a paused ball stays unchanged, the completed result stops refreshing, the winner and predictor agree, and faster managers cannot replace another manager's current match.

## Mobile room and match layouts

Room rows now reserve flexible space for names instead of inheriting player-card columns. Connection/host information sits below the manager's name. Names remain on one line; very long names use an ellipsis, retain their full DOM text, and expose a full-name title. Host buttons move below the identity on phones so they cannot squeeze the name into several lines.

Opening a sheet focuses the dialog without scrolling the page and starts the sheet at its top, avoiding the jump caused by focusing a lower button.

Draft pick counts and rating badges are arranged beside the name block. Auction manager rows and franchise cards stack their status information when narrow. Auction grid columns can shrink to the viewport instead of hiding overflowing content. The match score board stacks vertically on phones, and narrow navigation, player statistics, join-code fields, and reroll controls have explicit small-screen sizing.

Tests cover 320, 360, 390, and 430-pixel viewports. They check single-line manager names, element bounds, horizontal overflow, franchise-card bounds, chat controls, and host kick controls. Screenshots are inspected in addition to checking document width because a page can hide overflow while still clipping its controls.

## Request and navigation consistency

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

## Verification and reproduction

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

### Final results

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


## Verification limits

Browser emulation is not a physical-phone or real mobile-network test. Static button-handler coverage does not prove every possible button/state combination. Sign-in providers, production databases, and Render deployment are outside this local verification. Saved local settings do not synchronize between browser tabs until those tabs reload.
