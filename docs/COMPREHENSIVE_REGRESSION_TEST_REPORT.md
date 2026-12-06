# Earlier local regression report

For the current admin, mobile, playback, and request-race changes, see [Local admin and gameplay stability release notes](LOCAL_GAMEPLAY_RELEASE_NOTES.md). The results below describe the earlier verification run.

## Match playback

The active ball-by-ball playback state now survives a screen redraw. Scorecard and explanation sheets no longer stop its timer. Browser checks assert that changing speed never rewinds the over count, pause/resume remains stable, and another phone finishing a match does not interrupt the match being watched.

## All-Time XI batting order

The ten generated franchise XIs now contain six batters (including a keeper), one all-rounder and five specialist bowlers. The first two batters are natural openers; bowlers bat after the top seven. Each XII has twelve distinct players and at most four overseas players. The rating rebuild reproduces these XIs, and the season simulation suite passes with them.

## Multiplayer draft host removal and sync

The host can remove another manager during a player draft, including the current picker. The server updates the remaining draft order under the room lock, frees the removed manager's picks, and revokes their room access. Server and browser tests cover an unauthorized attempt, current and waiting drafters, continued picks, and the removed client's update. Auction-created leagues keep their existing manager rules.

Ten concurrent Chromium clients generated one shared first matchday with five fixtures, completed 74 unique fixtures, and converged on the same scores, standings and champion. Duplicate taps, delayed responses, a deliberately lost committed response, refresh and independent manager progress were checked. No unexpected browser errors occurred.

## Final local results

`python -B -X utf8 tools/verify_local.py` passed **24/24 check groups**: 119 Python cases, the 3,859-card rating audit, ten JavaScript suites, complete Chromium/Firefox/WebKit browser journeys, and the ten-user Chromium sync run. The JavaScript checks include 300 match invariants, an 820-match calibration gate, and 27 seeded seasons. Browser logs and machine-readable results are in `docs/local-verification/`.

The tests used disposable local SQLite databases. Physical phones, public-network conditions, live PostgreSQL and a Render deployment were not tested. The GitHub workflow runs CI but does not call a Render deploy hook; deployment remains manual.
