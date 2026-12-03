# Local verification recheck — 2026-12-03

This was an earlier recheck. See [the subsequent simulation corrections and final targeted results](PARALLEL_SIMULATION_FIX.md) for the latest work.

Verified product commit: `29cae3e`. No product code was changed. No sign-in, push, Render operation or production database was used.

`python -B -X utf8 tools/verify_local.py` completed with **19/20 groups passing**. All 92 Python test cases, the rating audit and nine Node suites passed. Full Firefox (203.992 s) and WebKit (145.643 s) browser journeys passed.

Chromium failed after 127.592 s during the stabilization journey: the auction invite page did not expose `#mp-join-name` within 30 seconds (`tests/browser_flows.py:172`). Its preceding solo, pool, multiplayer auction and online draft journeys completed. The full failure is preserved in `browser-chromium.log`; `results.json` retains the failure rather than replacing it with a retry.

A separate focused Chromium stabilization retry passed the custom auction, chat, private watchlist, mobile controls, removal/revocation, auction-to-league transfer, final results and refresh with zero unexpected browser errors. The root cause of the original invite timeout remains unresolved. This is an intermittent browser invite/startup failure, not a verified fix; it may originate in application startup or the harness.

This recheck does **not** establish that everything works. The earlier reports' 20/20 figures describe the earlier run; this recheck is the latest verdict. Admin settings still call an absent `/api/admin` backend, and `/api/merge` still returns a placeholder `games: 0`. Real PostgreSQL, external sign-in, physical devices, long-duration load and remote deployment remain unverified.
