# POWERPLAY — IPL MEGA AUCTION & FRANCHISE CRICKET SIMULATOR

> Historical report: this document describes an earlier project snapshot. For the current implementation, newer engine/rating versions, reliability safeguards and recorded checks, read the [engineering and learning guide](../POWERPLAY_ENGINEERING_GUIDE.md) and [per-commit version guide](../VERSION_GUIDE.md).

**Complete Project Documentation, Technical Report, and Development History**

- **Project**: Powerplay (`https://powerplay-62mk.onrender.com/app/`)
- **Repository**: `https://github.com/rahulpv333175/powerplay`
- **Latest Verified Commit**: `8a99812`
- **Author / Team**: `[Student / Team Name Placeholder]`
- **Institution / Guide**: `[Institution / Guide Name Placeholder]`
- **Date**: `December 1, 2026`

> *Note on PDF/DOCX Conversion*: `pandoc` and `wkhtmltopdf` are not installed in this local environment. To export this report to PDF or Word, run:
> `pandoc docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md -o docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.docx`
> `pandoc docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.md -o docs/project_report/POWERPLAY_COMPLETE_PROJECT_REPORT.pdf`

---

## Table of Contents

- **Chapter 1** — Abstract
- **Chapter 2** — Introduction
- **Chapter 3** — Problem Statement
- **Chapter 4** — Project Objectives and Scope
- **Chapter 5** — Requirement Analysis (SRS)
- **Chapter 6** — Technology Stack
- **Chapter 7** — Complete System Architecture
- **Chapter 8** — Complete Development History
- **Chapter 9** — Complete Project Directory and File Structure
- **Chapter 10** — Frontend Development
- **Chapter 11** — Backend Development
- **Chapter 12** — Database Design and Persistence
- **Chapter 13** — Cricket Data Collection and Processing
- **Chapter 14** — Player Identity and Name Standardization
- **Chapter 15** — Complete Player Rating System (`powerplay-ovr-v5`)
- **Chapter 16** — Complete IPL Auction Engine
- **Chapter 17** — Multiplayer Auction System
- **Chapter 18** — Single-Player Draft and Season Mode
- **Chapter 19** — Draft and League Multiplayer
- **Chapter 20** — Match Simulation Engine
- **Chapter 21** — Tournament Simulation
- **Chapter 22** — Complete API Documentation
- **Chapter 23** — Data Structures and Algorithms
- **Chapter 24** — User Interface and User Experience
- **Chapter 25** — Security and Data Integrity
- **Chapter 26** — Testing and Quality Assurance
- **Chapter 27** — Bugs, Challenges and Solutions
- **Chapter 28** — Deployment and CI/CD
- **Chapter 29** — Complete User Manual
- **Chapter 30** — Results and Project Outcomes
- **Chapter 31** — Limitations and Current Project Status
- **Chapter 32** — Future Scope
- **Chapter 33** — Conclusion
- **Chapter 34** — References and Bibliography
- **Appendices A–K**

---

## List of Figures & Abbreviations

- **Figure 7.1**: Overall System Architecture (`diagrams/system_architecture.mmd`)
- **Figure 7.2**: Multiplayer Bidding Sequence (`diagrams/multiplayer_bidding_sequence.mmd`)
- **Figure 7.3**: Player Data & Rating ETL Pipeline (`diagrams/rating_and_etl_pipeline.mmd`)
- **Abbreviations**: **IPL** (Indian Premier League), **OVR** (Overall Rating), **RTM** (Right to Match — removed), **SSE** (Server-Sent Events), **CDF** (Cumulative Distribution Function), **WAL** (Write-Ahead Logging), **NRR** (Net Run Rate), **CI/CD** (Continuous Integration / Continuous Deployment).

---

## Chapter 1 — Abstract

Powerplay is a full-stack web-based IPL Mega Auction and Franchise Cricket Simulator designed around real-time multiplayer competition. Built with a zero-build vanilla ES Module frontend (`app/`) and a Python 3.12 `ThreadedTCPServer` backend (`server.py`), Powerplay enables friends to host and join private 6-character auction rooms, manage franchise retentions, bid against human and AI managers under 5s/10s shot clocks, assemble legal Playing XIIs, and simulate full 14-match IPL seasons and playoffs. Player abilities are computed deterministically from Cricsheet ball-by-ball IPL archives (`2008–2026`, `3,859` audited cards) using the `powerplay-ovr-v5` engine, while multiplayer state is persisted via a dual-backend adapter (`db_store.py`) supporting SQLite locally/in CI and Neon PostgreSQL in production.

---

## Chapter 2 — Introduction

Real IPL auctions combine salary-cap strategy, sequential player sets (Marquee, Capped, Uncapped), retention slabs, and high-pressure bidding wars. Powerplay brings this experience to the browser with **multiplayer as its core**: friends can create a room, share a `#auction-room=CODE` invite link, customize retentions, and compete in real time with AI bots filling unclaimed franchises.

---

## Chapter 3 — Problem Statement

Powerplay addresses five key gaps in casual cricket auction games:
1. **Unreliable Multiplayer Sync**: Solved via server-authoritative `AuctionService` with per-room `threading.Condition(RLock)` and 15s long-polling.
2. **Inconsistent/Reputation-Biased Ratings**: Solved via `powerplay-ovr-v5` using Cricsheet ball-by-ball expected impact + era-relative statistical rates.
3. **Abbreviated Statistical Names & Flat Base Prices**: Solved via `canonical-names.json` and `import_2026.py` base-price resolution.
4. **Disconnected Auction vs. Gameplay**: Solved by carrying auctioned squads directly into `sim/engine.mjs` and `sim/league.mjs` for full tournament simulation.
5. **Ephemeral Cloud Storage**: Solved via `db_store.py` supporting Neon PostgreSQL (`DATABASE_URL`).

---

## Chapter 4 — Project Objectives and Scope

- **Completed Objectives**: 4 auction formats (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`), sequential set progression (`M1` -> `OTHER`), RTM removal, hidden auction ratings with frozen `ratingSnapshot`, 5-minute server-authoritative lobby countdown + host force-start, `powerplay-ovr-v5` rating engine, canonical player names, Single-Player Draft & Season Mode (All-Time XIs), Draft/League Multiplayer (`online_service.py`), dual-backend SQLite/Neon PostgreSQL persistence, and full Playwright + Python + Node CI (`checks.yml`).
- **Partially Completed / Future**: Non-IPL T20 archive integration (86/407 2026 cards remain unrated), `app/admin.js` backend persistence, and shared post-auction multiplayer tournament brackets.

---

## Chapter 5 — Requirement Analysis (SRS)

- **Functional Requirements**: Navigation (`app/index.html`), Player Database & Alias Search (`app/app.js`), Compare & Squad Planner (`app/auction-features.mjs`), 4 Auction Modes (`auction_catalog.py`), Multiplayer Create/Join/Rename/Lobby/5m Countdown/Force-Start (`auction_service.py`, `app/auction.js`), Bidding/Auto-Bid/Shot Clock, Playing XII & Tournament Sim (`sim/engine.mjs`, `sim/league.mjs`), Single-Player Draft, and Head-to-Head/Mini/Full League (`app/online.js`, `online_service.py`).
- **Non-Functional Requirements**: Server-authoritative state, SHA-256 hashed bearer tokens, `r['cond']` lock concurrency, `allow_nan=False` JSON serialization, responsive mobile (`390x844`) and desktop (`1280x900`) layouts.
- **Software Requirements**: Python 3.12, `psycopg[binary,pool]>=3.2` (for PostgreSQL), Node.js 22 (for JS tests/sim), Chromium/Playwright (for E2E tests).

---

## Chapter 6 — Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla ES Modules | Zero-build SPA (`app/app.js`, `app/auction.js`, `app/online.js`) |
| **Backend** | Python 3.12 `http.server` + `ThreadingMixIn` | REST API, 15s long-poll, SSE (`/api/rooms/<code>/events`), 0.25s clock worker |
| **Database** | SQLite WAL (local/CI) / Neon PostgreSQL (`psycopg_pool`) | Persistent JSONB room & session storage (`db_store.py`) |
| **Data & Ratings** | Python ETL (`tools/*.py`) + Cricsheet JSON | `powerplay-ovr-v5` ratings, canonical names, 2026 squads |
| **CI/CD & Hosting** | GitHub Actions (`checks.yml`), Render (`render.yaml`), Docker | Automated testing & continuous deployment |

---

## Chapter 7 — Complete System Architecture

```mermaid
flowchart TB
  UI["app/index.html + app/app.js"] --> AUC["app/auction.js"] & ONL["app/online.js"]
  AUC <-->|"REST + 15s Long-Poll"| AS["AuctionService (auction_service.py)"]
  ONL <-->|"REST + SSE"| OS["OnlineService (online_service.py)"]
  AS --> DB["db_store.py"]
  OS --> DB
  DB -->|"Local/CI"| SQL["SQLite WAL"]
  DB -->|"Render Prod"| PG["Neon PostgreSQL"]
```

---

## Chapter 8 — Complete Development History

Reconstructed from `git log --reverse`:
1. `4c1b0e1` -> `62ace76` (**Initial & v1.0 Production**): Core single-player draft, ball-by-ball sim, and initial IPL auction.
2. `5c2e544`: Added SQLite `RoomStore`, franchise career tools, calibrated sim, and automated tests.
3. `c42d1f3` -> `b602fd0`: Replaced heuristic OVR with context-adjusted ball-by-ball run contributions.
4. `cc3ec7e` -> `3c362b0`: Added OVR v3, RTM, Compare search, Planner contrast, red wickets, legacy logos, capped/uncapped fixes (`5930218`), and restored Draft/League multiplayer (`online_service.py`).
5. `a6f77c9`: Fixed live auction sets, lot controls, and online draft flows.
6. `5cbf20b`: Overhauled multiplayer lobby/5-minute countdown & host force-start, rebuilt OVR to `powerplay-ovr-v5`, standardized canonical player names, fixed base prices, removed RTM, restored All-Time XIs in `sim/data.json`, and updated `tests/browser_flows.py`.
7. `112168c`: Fixed Playwright Chromium installation on Ubuntu 24.04 in `.github/workflows/checks.yml` (all CI steps green).
8. `8a99812`: Implemented dual-backend Neon PostgreSQL persistence (`db_store.py`, `requirements.txt`, `render.yaml`).

---

## Chapter 9 — Complete Project Directory and File Structure

- `server.py` — HTTP server, static file handler, `/api/auction/*`, `/api/rooms/*`, `/api/health`.
- `auction_service.py` — Authoritative multiplayer auction engine, 0.25s `tick()` worker, `_start_auction()`, `_bid()`, `_finish()`, `view()`.
- `auction_catalog.py` — `Catalog.setup(mode)` and `Catalog.completion()`.
- `auction_sets.py` / `app/auction-sets.mjs` — Shared `AUCTION_SET_DEFINITIONS` (`M1`..`OTHER`) and `preparePool`/`setProgress`.
- `online_service.py` — Draft & League multiplayer backend (`h2h`, `mini`, `league`).
- `db_store.py` — Dual-backend SQLite / PostgreSQL (`DATABASE_URL`) persistence adapter.
- `app/app.js`, `app/auction.js`, `app/online.js`, `app/auction-features.mjs`, `app/auction-data.js`, `app/auction-2026.mjs`.
- `tools/rating_model.py`, `tools/backtest_ratings.py`, `tools/audit_ratings.py`, `tools/build_canonical_names.py`, `tools/import_2026.py`.
- `tests/` — `auction_2026_server.py`, `test_auction_http.py`, `test_online_http.py`, `test_online_service.py`, `test_ratings.py`, `test_card_stats.py`, `browser_flows.py`, `auction-2026.mjs`, `auction-sets.mjs`, `card-stats.mjs`, `franchise-theme.mjs`, `simulation.mjs`, `season-statistics.mjs`, `simulation-calibration.mjs`.

---

## Chapter 10 — Frontend Development

Vanilla ES Modules with `app/app.js` managing top-level navigation (`.dock`), `#sheet` modal dialogs, and delegating auction routes to `createAuction(ctx)` in `app/auction.js` and Draft/League routes to `createOnline(ctx)` in `app/online.js`. State is persisted in `localStorage` (`powerplay_auction_v9`, `powerplay-private-rooms-v1`, `powerplay_display_name_v1`).

---

## Chapter 11 — Backend Development

`server.py` runs `ThreadedTCPServer` with `daemon_threads=True`. `AuctionService` maintains an in-memory `rooms` dict protected by per-room `threading.Condition(RLock)`, persists synchronously on `_commit(r)`, and wakes waiting `/api/auction/poll` threads via `r['cond'].notify_all()`.

---

## Chapter 12 — Database Design and Persistence

`db_store.py` provides `SqliteRoomStore` / `SqliteOnlineStore` for local/CI and `PostgresRoomStore` / `PostgresOnlineStore` (using `psycopg_pool.ConnectionPool(min_size=1, max_size=5)`) when `DATABASE_URL` is set. Tables: `auction_rooms(code, body JSONB, updated_at)`, `online_rooms(code, body JSONB, updated_at)`, `online_sessions(token, body JSONB, updated_at)`.

---

## Chapter 13 — Cricket Data Collection and Processing

Cricsheet IPL ball-by-ball archives (`tools/data/cricsheet-card-stats.json`, `tools/data/rating-evidence.json`, `archiveSha256: 46ff2f5e...`) + `ipl_2026_auction_squads.json` feed `tools/build_canonical_names.py`, `tools/rating_model.py`, and `tools/import_2026.py` to produce `sim/data.json` (`3,452` cards, `10` All-Time XIs) and `app/auction-2026.mjs` (`407` 2026 cards, `397` pool players).

---

## Chapter 14 — Player Identity and Name Standardization

`tools/data/canonical-names.json` maps `822` unique player IDs to verified canonical display names and `aliases` (e.g. `RK Singh` -> `Rinku Singh`, `MA Starc` -> `Mitchell Starc`, `AR Patel` -> `Axar Patel`, `JC Buttler` -> `Jos Buttler`, `SV Samson` -> `Sanju Samson`), while `21` obscure domestic/legacy IDs are flagged `unresolved`. `updatePoolDOM()` and `playerGrid()` search across `name`, `full`, and `aliases`.

---

## Chapter 15 — Complete Player Rating System (`powerplay-ovr-v5`)

- **Contexts**: `season` (90%/7%/3% weights for `>=180` balls, era-relative `era_sr` & `era_econ`, peak-season bonus) and `auction` (50%/25%/15%/6%/4% recency decay).
- **Blend**: `50%` context-adjusted ball-by-ball expected impact (`_percentile_score` with convex tail) + `50%` Bayesian-shrunk statistical rates, shrunk toward `66.0` by `reliability = w_balls / (w_balls + 50.0)`.
- **Benchmarks**: V Kohli 2016 = `99`, CH Gayle 2011 = `99`, SP Narine 2012 = `99`, SL Malinga 2011 = `99`, JJ Bumrah 2024 = `97`, JC Buttler 2022 = `96`, Shubman Gill 2023 = `96`.
- **Walk-Forward Backtest (`2012–2025`, `n=1,536`)**: Spearman `0.1474` (v5) vs `0.1444` (career) vs `0.1152` (recent); High-confidence `0.1990` vs Low-confidence `0.0102`.

---

## Chapter 16 — Complete IPL Auction Engine

Supports 4 modes (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`), 14 sequential sets (`M1` -> `OTHER`), bid increments (`0.05`, `0.10`, `0.20`, `0.50` Cr), purse reserve (`max(0, 18 - squad - 1) * 0.30` Cr), 5s/10s shot clocks, AI valuation (`calculate_ai_valuation`), and direct sale without RTM.

---

## Chapter 17 — Multiplayer Auction System

Covers room creation/joining, 6-char codes, `#auction-room=CODE` links, required display names + `rename`, 5-minute server-authoritative `lobbyDeadline` countdown, host force-start (`Start Auction Anyway?`), 15s long-polling, `lotKey` + `version` anti-race checks, host migration (`lastSeen > 35s`), frozen `ratingSnapshot`, and backend rating stripping.

---

## Chapter 18–21 — Single-Player Draft, Online League, Match & Tournament Simulation

- **Single-Player Draft & Season**: 12-pick historical packs, Playing XII planner, 14-match league vs. All-Time XIs, playoffs, ball-by-ball playback, Career `2027+`.
- **Draft & League Multiplayer**: `app/online.js` + `online_service.py` with SSE `/api/rooms/<code>/events`.
- **Match & Tournament Sim**: `sim/engine.mjs` + `sim/league.mjs`, calibrated against 164 real IPL matches (`simulation-calibration.mjs --check`).

---

## Chapter 22–25 — API, Data Structures, UI/UX, and Security

- **APIs**: `/api/auction/{create,join,room,poll,history,act}`, `/api/rooms/*`, `/api/session`, `/api/profile`, `/api/health`, `/api/config`.
- **Security**: SHA-256 hashed bearer tokens, `r['cond']` locking, server-side purse/squad/increment validation, host-only `403` guards, and `lobby`/`room` rating stripping.

---

## Chapter 26–28 — Testing, Bug History, and CI/CD

- **GitHub Actions (`.github/workflows/checks.yml`)**: Run `46552621245` (`112168c`) **passed all 21+ steps**, including `tests/browser_flows.py` on Ubuntu 24.04.
- **Render**: Auto-deploys `main` via `render.yaml` (`pip install -r requirements.txt` -> `python server.py`).

---

## Chapter 29–34 — User Manual, Outcomes, Limitations, Future Scope, Conclusion & References

- **Outcomes**: `3,859` audited cards, `0` audit errors, 100% passing Python/Node/Playwright suites.
- **Limitations**: `86` unrated 2026 cards (no non-IPL T20 archive), `21` unresolved domestic names, `app/admin.js` lacks backend persistence.
- **References**: Cricsheet (`https://cricsheet.org`), Python 3.12 docs, Neon (`https://neon.tech/docs`), Render (`https://render.com/docs`), Playwright (`https://playwright.dev`).

---

## Appendices A–K

- **Appendix A**: Root + `app/` + `sim/` + `tools/` + `tests/` + `docs/` tree.
- **Appendix B–E**: Core modules (`server.py`, `auction_service.py`, `db_store.py`, `tools/rating_model.py`), formulas, APIs, and `JSONB`/`SQLite` schemas.
- **Appendix F–K**: Test catalogue (`tests/*`), `canonical-names.json` & `rating-audit.json` stats, Git timeline (`4c1b0e1`..`8a99812`), Glossary, Local Setup (`python server.py`), and `POWERPLAY_FEATURE_TRACEABILITY.csv`.
