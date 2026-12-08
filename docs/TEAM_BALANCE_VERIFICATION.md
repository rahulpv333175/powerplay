# Team balance verification — 8 December 2026

All executed checks passed locally before publication to GitHub. No deployment was performed.

## Every team and season

- 166/166 playable packs have six distinct 80+ options, including three specialist batters and three specialist bowlers.
- 3,859 base/auction cards pass model, source-statistic, identity, rating-bound and provenance checks.
- Historical membership was compared with the supplied 1,243-match archive (2008–2026); current contracts use the supplied 2026 roster. The cached membership evidence matches a fresh parse of the raw archive.
- Every browser/server pack has identical membership and ordering. Draft offers sort by descending OVR and exclude duplicate aliases; alias keys remain available to existing saves.
- Ten all-time XII teams pass identity, batting-order, keeper and overseas checks. Existing position-parity checks pass for every card.
- Reapplying the balance policy produces identical cards; original ratings, unadjusted disciplines, source statistics and keys are preserved. Missing evidence remains unrated.

See [audit](TEAM_SEASON_AUDIT.json) and [pack counts](TEAM_SEASON_RATING_BALANCE.csv).

## Existing gameplay and controls

The local regression batch passed all 30 checks: 14 Python test programs (144 unittest cases), 14 JavaScript suites and two rating/team audits. The separate raw-statistics audit also passed. The 820-match simulation calibration passed scoring, wickets, chase balance, score spread and phase gates.

Chromium's full browser journey passed: local admin load/save/reset, auction loading/retry, controls, timers, solo draft/season, auction/career, player pool, multiplayer draft/auction/series, reconnects, saved games, scorecards and completed seasons. No unexpected console/network errors occurred; four expected unauthorized/favicon responses were recorded.

Firefox and WebKit focused checks passed the updated KXIP saved draft/card explanation, timer, full solo draft/season, playback, and room layouts at 320, 360, 390 and 430px. These include assertions that paused/completed delivery panels stop mutating and the result agrees with the winner display. No unexpected console/network errors occurred.

Ten concurrent Chromium browsers completed a 74-match league with identical final standings/champion, no duplicate committed matches or profile records, and successful lost-response/refresh recovery. Duplicate taps and an SSE response arriving before HTTP were exercised.

## Local app and limits

The local server was restarted with the new catalog; `/app/` returned HTTP 200 and the served runtime catalog contains Vijay 2016 at 84. Reload `http://localhost:3000/app/` to use it. Local databases and existing saved results were retained.

Physical phones and laptops were not tested. Automated checks cover the stated flows and cannot prove every possible interaction is bug-free. Roster correctness is bounded by the supplied archive/roster, not an independent live data feed. Explicit admin overrides may change generated default ratings.

Reproduce with `python tools/verify_local.py` (requires Node, Playwright and its browsers); the raw archive audit is `python tools/audit_card_stats.py D:/DOWNLOADS/ipl_json.zip`. Detailed logs from this run are in `scratch/team-balance-*.log`; the aggregate exit codes are in `scratch/team-balance-checks.json`.
