# Powerplay Â· IPL Mega Auction & Franchise Cricket

**Powerplay** is a real-time multiplayer IPL Mega Auction and Franchise Cricket Simulator built with vanilla ES Modules on the frontend and Python 3.12 (`ThreadedTCPServer`) on the backend.

- **Live App**: https://powerplay-62mk.onrender.com/app/
- **CI Status**: GitHub Actions (`Powerplay checks`) â€” Python, Node.js, and Playwright Chromium E2E suites.

---

## Key Features

- **Multiplayer IPL Auction (Core Mode)**:
  - Create or join private 6-character rooms (`#auction-room=CODE` invite links).
  - Waiting Lobby with required display names, live name editing, franchise switching, retention management, Ready/Not Ready status, Room Live Chat, **5-minute server-authoritative auto-launch countdown**, and **Host Force-Start** (`Start Auction Anyway?`).
  - Sequential auction sets (`Marquee Set 1` -> `Marquee Set 2` -> Capped -> Uncapped -> Accelerated), 5s Blitz / 10s Standard shot clocks, Quick Bid, Auto-Bid Ceiling, AI bots for unclaimed franchises, and automatic host migration.
  - Hidden player ratings during active auctions (`Scouted Talent Â· Rating Hidden` + backend API stripping + frozen `ratingSnapshot`), revealed upon completion.
- **3 Auction Formats**:
  - `IPL 2026 Retentions`, `2026 Mega Auction (Max 6)`, `2026 Full Auction`.
- **Single-Player Draft & Season Mode**:
  - 12-pick historical franchise pack draft, Playing XII & bowling attack planner, 14-match league against All-Time Franchise XIs, playoffs, ball-by-ball playback, and Career progression.
- **Draft & League Multiplayer**:
  - Head-to-Head (best of 5), Mini League (4 teams), and Full League (up to 10 teams) powered by SSE (`online_service.py`).
- **Player Rating Engine (`powerplay-ovr-v7`)**:
  - Deterministic, era-normalized, context-adjusted Cricsheet ball-by-ball rating engine (`3,859` audited cards across `2008â€“2026`) with separate `season` and `auction` evaluation contexts.
- **Dual-Backend Persistence (`db_store.py`)**:
  - SQLite WAL for local development/CI and **Neon PostgreSQL** (`DATABASE_URL`) for permanent production room persistence on Render.

---

## Local Development

```bash
# 1. Install dependencies (optional for local SQLite; required for Postgres)
pip install -r requirements.txt

# Node.js 22+ is required for complete multiplayer match simulation.
# 2. Start the local server
python server.py
# Open http://localhost:3000/app/
```

## Running Tests

Multiplayer seasons generate each matchday once on the server. Each manager has a saved progress position and receives the same cached scores when they reach that matchday. Other managers can play in parallel without advancing your phone or replacing your current playback. Use **Watch last match again** after a refresh, or **Your played matches** to replay an earlier game. Existing rooms retain their current position and scorecards. Refresh any already-open tabs after updating the server; older clients cannot safely advance matches without the new progress check.

Solo Play and Quick result also advance one matchday at a time after elimination; use the explicit simulation buttons to fast-forward. Summary and Post open when selected, rather than interrupting match controls automatically.

Run the entire isolated local matrix (Python, Node, Chromium, Firefox and WebKit) with `python -B -X utf8 tools/verify_local.py`. Install browser binaries first with `python -m playwright install chromium firefox webkit`. Results and logs are written to `docs/local-verification/`. The runner disables external database and sign-in configuration and never deploys.

```bash
python -B -X utf8 tests/test_admin_http.py
python -B -X utf8 tests/auction_2026_server.py
python -B -X utf8 tests/test_auction_http.py
python -B -X utf8 tests/test_online_http.py
python -B -X utf8 tests/test_positions.py
python -B -X utf8 tests/test_online_service.py
python -B -X utf8 tests/test_parallel_simulation.py
python -B -X utf8 tests/test_ratings.py
python -B -X utf8 tools/audit_ratings.py
node tests/auction-2026.mjs
node tests/auction-sets.mjs
node tests/positions.mjs
node tests/simulation.mjs
python -B -X utf8 tests/browser_flows.py
```

## Documentation

Start with the [detailed engineering and learning guide](docs/POWERPLAY_ENGINEERING_GUIDE.md): architecture, software/tools, rating and simulation mathematics, reliability protocols, UX recovery, compatibility, tests, setup and operating limits.

The [per-commit version guide](docs/VERSION_GUIDE.md) lists each source commit, its authored explanation, complete changed-file inventory and exact GitHub links. GitHub Actions refreshes it after main-branch pushes. The [engineering reference](docs/ENGINEERING_REFERENCE.md) maps implementation symbols and test commands. Use [.gitmessage](.gitmessage) to record why/how/verification for future commits.

The [gameplay reliability verification](docs/GAMEPLAY_RELIABILITY_REPORT.md) records the current failsafe changes, actual test results and remaining limits.
The [simple UX failsafes report](docs/SIMPLE_UX_FAILSAFES.md) covers disabled-action hints, unfinished-edit recovery and private-data-free error references.

The latest fixes, local admin API contract, verification matrix, and known limits are documented in [Local admin and gameplay stability release notes](docs/LOCAL_GAMEPLAY_RELEASE_NOTES.md).

Full technical documentation, architecture diagrams, and traceability matrices are available in [docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md](docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md).


## Gameplay update

Every draftable franchise-season pack has at least six distinct 80+ players, including three specialist batters and three specialist bowlers. The source membership, rating and order audit covers all 166 packs in [the balance report](docs/PLAYER_RATING_BALANCE_REPORT.md) and [audit](docs/TEAM_SEASON_AUDIT.json). Batters can move up to two places from their natural batting position with a batting penalty. Rated specialist bowlers remain eligible even below the part-timer 60-delivery threshold. Solo and authoritative multiplayer simulation derive home/away penalties from the same rules.

The room shows connectivity, readiness and saved progression, with Sync Room, host recovery and explicit host-authorized AI takeover/reclaim for draft and lineup. Playback supports pause/resume and four speeds; matchday/stage dropdowns provide scorecard history. GitHub Actions runs regression checks; Render deployment is manual and the workflow does not call a deploy hook.

### Local admin settings

On `http://localhost:3000/app/#admin`, open Admin and click Unlock with an empty passcode unless `ADMIN_KEY` is configured. Settings are validated using the shared `sim/settings.mjs` limits (Node.js required), saved in `.data/admin.sqlite3`, and loaded again after a server restart. Set `POWERPLAY_ADMIN_DB_PATH` to use a disposable database for tests. Admin requests accept only loopback clients and localhost hosts; cross-origin writes are rejected. Reload other local browser tabs to load saved settings.

### Draft inactivity failsafe

Solo and multiplayer draft turns have two minutes per pick. If the deadline expires, the highest-rated available legal card is selected automatically in its preferred available position (Impact is a fallback). Rerolls do not reset the clock. Multiplayer deadlines are persisted and enforced by one server worker, even without connected browsers; late manual picks cannot double-pick. Solo deadlines are saved locally and overdue picks apply when the draft resumes; a closed browser cannot run local simulation. Existing drafts without a deadline receive a fresh two-minute window.

The performance-based v7 rating update and complete team/year audit are documented in [Player rating balance](docs/PLAYER_RATING_BALANCE_REPORT.md#current-v7-performance-based-calibration).

### Simple drafts and lighter startup

Full-league rooms with 6â€“10 managers still show one pack. Offers prefer several strong legal options, address missing roles late in the draft, and replace dead offers without spending rerolls. Player uniqueness and squad rules are unchanged.

The browser uses a compact catalog, defers the auction module until needed, and avoids replacing unchanged match panels. `python server.py` builds current runtime data and precompressed assets automatically. After editing canonical data manually, run `python tools/build_runtime_assets.py`. See [implementation and verification notes](docs/LIGHTWEIGHT_DRAFT_NOTES.md).

New seasons include broader, rating-independent match-day form; existing seasons keep their original engine. See [simulation variety and UI verification](docs/SIMULATION_VARIETY_AND_UI_REPORT.md).
