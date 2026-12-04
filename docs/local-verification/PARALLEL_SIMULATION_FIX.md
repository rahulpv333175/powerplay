# Parallel match simulation correction — 2026-12-03

## Reproduced cause

Before the fix, ten managers each sending one `next` request produced **50 matches rather than 5**: the shared room advanced ten matchdays. Repeated requests advanced further rounds. The client watched only `season.last`, so later broadcasts replaced earlier playback or left slower managers unable to play matches after the room finished. SSE also wrote to sockets while holding the simulation lock, allowing a slow connection to delay everyone.

## Resulting behavior

- Each matchday is generated once under the existing room lock and cached with its table, caps, upcoming fixtures and immutable scorecard range.
- Every manager has a persisted position. Their next request consumes exactly the next saved matchday, or generates it if nobody has reached it. A fast manager can finish without advancing anyone else's position. All managers reaching the same position receive identical scores and standings.
- Requests include the expected position. Duplicate taps, repeated requests and stale tabs cannot accidentally advance another matchday. The client also disables simulation controls while its request is pending.
- SSE updates never start or replace playback. The initiating HTTP response selects that phone's match, so ordering between the response and SSE is safe.
- Visibility/network recovery reconnects the stream; request failure reconnects without resetting the season. Last-match replay and played-match history allow recovery after refresh or a lost response.
- Slow socket writes occur outside the room lock, with a bounded write timeout. Matchday generation remains serialized within a room; different users watch concurrently.
- Round caches, positions, engine state and profile updates use the existing atomic room/session persistence. An interrupted batch rolls back.

## Solo and playback corrections

Solo `playOne()` also contained an automatic loop that played the entire remaining season after elimination. A regression reproduced four advances from one Play action. That loop is removed: one action plays one matchday, and Play can watch the next fixture even when your team is not participating. Only the explicit simulation buttons fast-forward. The regression now observes one advance and opens the requested fixture.

WebKit reproduced a timed summary modal intercepting a scorecard tap. The automatic 1.1-second popup is removed. Summary and Post are still available through explicit buttons. Browser coverage waits 1.5 seconds after a match, checks that no modal appeared, then opens the scorecard and follows Summary → Continue → Post → Close manually.

## Existing rooms and scope

Rooms created by older versions adopt their current authoritative position as the starting point. Existing matches and scorecards are preserved; previously skipped playback is available through played-match history. Earlier standings snapshots cannot be reconstructed retroactively without rerunning the old season, so they are not invented. Refresh old tabs after deployment: clients without `expectedStep` receive a clear 409 instead of advancing unpredictably.

The change uses the current single Python process with room locks, as configured in `render.yaml`. Multiple independent server replicas would need shared database coordination; that deployment is not verified. Physical phones, production PostgreSQL and live mobile networks have not been tested. No production data or Render settings were changed.

## Verification

`tests/test_parallel_simulation.py` has nine regressions: ten concurrent managers; duplicate/stale retries; slow-player catch-up after completion; restart recovery; invalid positions; atomic rollback; existing-room migration; complete catch-up for 2–10 managers; and asserting that SSE writes do not hold the room lock. All nine pass.

The initial expanded full suite recorded **19/21 command groups passing**, including all **101 Python cases** and all nine Node groups. Its two browser failures were the intermittent invite startup timeout in Chromium and the reproduced automatic-popup race in WebKit. These initial failures remain in `results.json`; they are not relabelled as passing. Later targeted runs cover the final product changes.

The browser draft/series journey exercises two phone-sized viewports, simultaneous play, a double tap producing one request, one manager finishing while the other is still watching Match 1, refresh/replay, sequential Match 2 catch-up and historical replay. Final browser logs are named `browser-*-final-simulation.log`. A full Chromium rerun and the original full Firefox journey passed before the final solo corrections.

The initial full Chromium run failed at the previously observed auction invite startup timeout (`#mp-join-name` missing). It stopped before reaching the new simulation journey; its failure remains in `browser-chromium.log` and `results.json`. The full rerun passed, with a final-output excerpt in `browser-chromium-rerun.log`. This does not establish the cause or correction of that separate intermittent startup failure.

## Follow-up: concurrent load and retired-team logos — 2026-12-04

The invite startup failure was reproduced under four simultaneous browser launches: asset requests received `ERR_CONNECTION_REFUSED` because the threaded local server accepted only five queued connections. Raising its request backlog to 128 removes that burst failure in the checks below; it does not add server replicas or shared-process coordination.

During a season, match progress is private to each manager while match results remain shared. SSE now suppresses duplicate full-room snapshots when only another manager's private cursor changes. Shared actions still publish updates. The browser harness checks this along with the per-manager cursor and scores.

`tests/test_parallel_simulation.py` now has **14 passing regressions**, including same-manager duplicate retries, overlapping “Sim all” and “Play match,” separate rooms, shared/public revisions, and storage rollback. `tests/browser_sync.py` passed all requested paths in **Chromium with 10 independent mobile-sized clients** (74 matches, five shared first-round fixtures), and **Firefox and WebKit with four clients each** (13 matches, two shared first-round fixtures per run). In each run it checks duplicate taps, fast/slow clients, SSE arriving before the initiating response, a response deliberately lost after the server commits, refresh/replay, catch-up, final standings/champion equality, and one-time profile records. All runs report zero unexpected console/network errors. Single-match playback measured 0.95–3.31s in the 10-client Chromium run, 0.75–1.91s in Firefox, and 0.99–3.33s in WebKit; explicit batch simulation measured separately. Logs and structured results are `sync-{chromium-10,firefox-4,webkit-4}.*`.

The five retired-team assets are now actual franchise logos in their existing asset paths: KTK, Gujarat Lions, Deccan Chargers, Pune Warriors India and Rising Pune Supergiant. Tests decode the files on light and dark backgrounds and render them through the actual badge component, verifying the logo itself is not clipped by the old shield shape. Historical full-name variants for Pune Warriors India, Rising Pune Supergiants and Deccan Chargers Hyderabad resolve to the canonical saved-team names. Source pages and exact original asset URLs are in `app/icons/teams/README.md` and `sources.json`.

The above are isolated local tests. They do not verify production PostgreSQL/live networks, physical phone behavior, or multiple deployed server processes. Keep Render manual as requested.

## Follow-up: action retries across multiplayer modes — 2026-12-04

Identical in-flight room actions from one browser are now coalesced by the client. Identical pending trade offers are also idempotent on the server, covering separate tabs/devices and retries. Venue selection no longer changes the displayed team sheet optimistically; the room view updates only after the server accepts it.

The parallel match test now covers native **head-to-head (2 humans), mini league (3 humans plus the fourth league side), and full league (6 humans)** simulation rules. All 15 tests in `tests/test_parallel_simulation.py` and all 25 stabilization tests passed. A cross-client duplicate-trade regression passed, as did all five online service/HTTP lifecycle tests. The complete local browser stability journey passed in Chromium, Firefox and WebKit, with zero unexpected browser/network errors; it exercises a multiplayer auction, the auction-to-league handoff, overlapping trade clicks, lineups, parallel play, completion, and refresh. No production services were changed.

Final targeted verification of the complete changes passed in **Chromium, Firefox and WebKit**, using `tests/browser_flows.py --draft --online --stability`. Each engine completed the solo draft/season/scorecard/manual-summary/save journey, parallel phone-sized multiplayer draft/series/replay/catch-up journey, and the custom auction/trade/shared-league/final/refresh journey. Each reported **zero unexpected console/network errors**. Exact commands and final logs are in `final-simulation-results.json`. The final solo elimination regression also passes in `solo-save-final.log`.
