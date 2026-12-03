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

Final targeted verification of the complete changes passed in **Chromium, Firefox and WebKit**, using `tests/browser_flows.py --draft --online --stability`. Each engine completed the solo draft/season/scorecard/manual-summary/save journey, parallel phone-sized multiplayer draft/series/replay/catch-up journey, and the custom auction/trade/shared-league/final/refresh journey. Each reported **zero unexpected console/network errors**. Exact commands and final logs are in `final-simulation-results.json`. The final solo elimination regression also passes in `solo-save-final.log`.
