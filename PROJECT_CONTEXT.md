# Powerplay · Project Context & Technical Reference

> **Purpose**: Self-contained technical reference for **Powerplay** (IPL Mega Auction & Franchise Cricket Simulator) so an AI assistant (e.g., ChatGPT) can understand the exact architecture, features, data models, APIs, rating engine, multiplayer flows, and known limitations without direct repository access.

---

> Local stabilization update (2026-12-02): Legacy Auction was removed at the user’s request. Historical cards remain in the draft/reference database. See the POWERPLAY_*_VERIFICATION / BUG_FIX / E2E reports for the current local evidence and remaining external limitations.

## 1. Project Overview

- **Project Name**: **Powerplay** (`Powerplay · IPL Mega Auction & Franchise Cricket`)
- **Deployed URL**: `https://powerplay-62mk.onrender.com/app/`
- **Core Concept**: An unofficial fan-made IPL franchise cricket web application combining:
  1. **IPL Mega Auction** (Solo vs. AI and Real-Time Multiplayer) with 3 auction formats, retention management, sequential set-based bidding, 5s/10s shot clocks, auto-bid ceilings, squad assembly, and tournament simulation.
  2. **Single-Player Draft & Season Mode** (12-player squad draft from historical franchise packs, batting-order/attack planner, 14-match league + playoffs against all-time franchise XIs, ball-by-ball match playback, and career progression).
  3. **Draft / League Multiplayer (`online.js` + `online_service.py`)** supporting Head-to-Head (best-of-5), Mini League (4 teams + final), and Full League (up to 10 teams + playoffs).
  4. **Reference & Scouting Tools**: Official 2026 Squads, All-Time Squads, Player Database (`3,862` cards across `2008–2026`), Compare Players, Records, and Career Cabinet.

### Available Auction Game Modes (`AUCTION_MODES` in `app/auction-data.js`)
| Mode Key | Display Name | Retentions | Purse | Pool |
| :--- | :--- | :--- | :--- | :--- |
| `retentions_2026` | IPL 2026 Retentions | Real 2026 contracted squads (release for full refund) | Official remaining purse | `SEASON_2026.pool` (`397` players minus retained) |
| `mega_2026` | 2026 Mega Auction (Max 6) | Up to 6 (max 5 capped at 18/14/11/18/14 Cr, max 2 uncapped at 4 Cr) | `120 - retentionSpend` Cr | Non-retained 2026 players (`~360` players) |
| `full_2026` | 2026 Full Auction | 0 retentions | `₹120.00 Cr` | All 2026 players |

---

## 2. Technology Stack and Architecture

- **Frontend**: Pure ES Modules (vanilla HTML/CSS/JS, zero build step):
  - `app/index.html` — Shell, bottom dock navigation, modal `#sheet`, cache-busted module entry (`app.js?v=ovr-v3`).
  - `app/app.js` — Main router, Draft/Season simulator, `playerCard()`, `inspect()`, `playback()`, `screens`.
  - `app/auction.js` — Complete IPL Auction UI & state engine (`createAuction(ctx)`), solo & multiplayer rooms, timers, auto-bid, pool modal, squad builder.
  - `app/auction-data.js` — `AUCTION_SETS`, `DEFAULT_FRANCHISES`, `AUCTION_MODES`, `ALL_PLAYERS_2026` (`223`), bid increment helpers (`getNextBid`, `getQuickBid`, `formatPurse`).
  - `app/auction-2026.mjs` — Generated 2026 dataset (`SEASON_2026`: `397` pool players, `410` 2026 cards, `franchises`, `finalSquads`).
  - `app/auction-sets.mjs` — Canonical set definitions (`AUCTION_SET_DEFINITIONS`), `setId()`, `setCards()`, `preparePool()`, `setProgress()`.
  - `app/auction-features.mjs` — Compare players, Squad Planner, Shortlist, Career tools.
  - `app/online.js` — Draft/League multiplayer client (SSE + REST).
  - `app/franchise-theme.mjs`, `app/franchise-tools.mjs`, `app/rules.mjs`, `app/auth.js`, `app/style.css`, `app/auction.css`, `app/clubhouse.css`.
- **Backend**: Pure Python 3.12 standard library (`server.py` using `ThreadedTCPServer` + `SimpleHTTPRequestHandler`):
  - `auction_service.py` — Authoritative multiplayer auction engine with SQLite persistence (`RoomStore`), SHA-256 hashed bearer tokens, server-owned bid clock thread (`tick()` every `0.25s`), AI bidding (`_ai()`), frozen `ratingSnapshot`, and backend rating stripping.
  - `auction_catalog.py` — Canonical server-side setup (`Catalog.setup()`) and squad completion (`Catalog.completion()`).
  - `auction_sets.py` — Python mirror of `app/auction-sets.mjs` (`SETS`, `ORDER`, `set_id()`, `prepare_pool()`).
  - `online_service.py` — Draft/League multiplayer backend with SQLite persistence and SSE streaming (`/api/rooms/<code>/events`), using `tools/online_sim.mjs` (Node is required). Shared matchday results are cached in `seasonSteps`; each manager's persisted `seasonStep` controls their own season view. `next` requires `expectedStep`; stale retries are idempotent. SSE never initiates or replaces client playback, and socket writes occur outside the room lock.
- **Database & Storage**:
  - Server: SQLite WAL databases in `.data/auctions.sqlite3` and `.data/online.sqlite3`.
  - Client: `localStorage` (`powerplay_auction_v9` for auction state, `powerplay-private-rooms-v1` for saved multiplayer room tokens/codes).
- **Hosting & Deployment**:
  - `render.yaml`: Render Web Service (`env: python`, `startCommand: "python server.py"`, `PORT=10000`).
  - `Dockerfile`: `python:3.12-slim` running `python server.py`.

---

## 3. Website Pages and User Interface

### Top-Level Navigation (`.dock` in `app/index.html`)
- **Home** (`data-action="home"`) — Hero, CTA buttons (`IPL Mega Auction`, `Single Player`, `Multiplayer`), `Set up your club`, `Resume single player`, `All ten 2026 squads`, `The best there has been`, `How it works`.
- **Single player** (`data-action="to-draft"`) — 12-pick historical franchise pack draft, Squad & Playing XI planner, 14-match season vs. All-Time XIs (`sim/data.json` `teams`).
- **IPL Auction** (`data-action="auction"`) — Opens the Auction Hub (`screens.hub()`).
- **Multiplayer** (`data-action="o-open"`) — Opens Draft/League multiplayer (`online.js`).
- **Records** (`data-action="records"`) — Cabinet, trophies, career stats.
- **Players** (`data-action="go" data-s="players"`) — Searchable `3,862`-card player browser with role/style filters.

### IPL Auction Screens (`screens` in `app/auction.js`)
1. **Hub (`hub`)**: Format badge, `Play with Friends` (`auc-multiplayer-hub`), `Switch Mode` (`auc-mode-screen`), `Enter Auction Room` (`auc-start-room`), `Manage retained squad` / `Choose Retentions` (`auc-choose-retentions`), `Player Pool` (`auc-view-pool`), `View Squad` (`auc-squad-view`), `Reset` (`auc-reset`), Bid Clock (`10 Seconds (Standard)` / `5 Seconds (Blitz)`), and 10 Franchise selection cards.
2. **Mode Selector (`mode`)**: 3 cards for `retentions_2026`, `mega_2026`, `full_2026`.
3. **Multiplayer Hub (`mp-hub`)**: `Create Auction Room` (name, franchise picker, 10s/5s timer) and `Join Friend's Room` (`Enter Room Code`).
4. **Multiplayer Lobby (`mp-lobby`)**: Room code, `Copy Invite Link`, `Leave`, human/AI lineup banner, `10 IPL Franchises (Human vs AI)` picker, `Choose Retentions`, `Set Ready` / `✓ Ready`, host `Bid Clock` toggle, `Launch Live Auction`, and `Room Live Chat`.
5. **Live Auction Room (`room`)**:
   - `#auc-set-progress`: `Set X/Y · <Set Name>` and resolved/sold/unsold/remaining counts.
   - Podium Header: `Mallika Sagar · Auctioneer`, `Lot #N of M · <Set Name>`, shot-clock pill (`#auc-bid-timer-pill`), host controls (`auc-toggle-bid-timer`, `Skip Player`, `⏩ Skip Set`, `🏁 End Auction`), `View Player Pool` (`auc-view-pool`), Sound toggle, `Franchises Status` (`auc-view-franchises`), Exit.
   - `BID SHOT CLOCK` progress bar (`#auc-bid-timer-bar`).
   - Current High Bid & Leading Franchise display.
   - Player Spotlight Card: `playerCard(c, { hideRating: true })` (shows `?` instead of OVR and hides tier colors), `Scouted Talent · Rating Hidden` badge, `Base Price`, `Auction Set`, `Role`, `Playstyle`, `Category`.
   - Bidding Controls: `RAISE PADDLE · ₹X.XX Cr`, quick-increment buttons (`+0.20`, `+0.50`, `+1.00`), `Pass`, and `Auto-Bid Ceiling` (`+₹2 Cr`, `+₹5 Cr`, `Max ₹10 Cr`, `Max ₹15 Cr`, custom input).
   - Sidebar: `Auction Live Feed` (`#auc-feed-list`), `Room Chat` (multiplayer), and User Status Card (Purse Remaining, Squad Count `/ 25`, Overseas Count `/ 8`).
6. **Player Pool Modal (`auc-view-pool`)**:
   - Shows **Ongoing Set** (highlighted with progress bar) followed by **Upcoming Sets** in sequential order.
   - Completed sets are excluded from the remaining pool list.
   - Current player highlighted with `.is-current` and status `Currently in Auction`.
   - **No numeric ratings (`OVR`) or `View card` (`inspect`) buttons** are rendered in the pool.
7. **Squad & Summary (`squad`, `summary`)**: Assembled squad, Playing XI builder, `Play IPL Tournament` (`auc-play-tournament`).

---

## 4. Complete User Journey

- **Solo Auction**: Home -> `IPL Mega Auction` -> Choose franchise & format (`Switch Mode`) -> Optionally customize retentions -> `Enter Auction Room` -> Bid / Quick Bid / Auto-Bid / Pass as AI teams counter-bid -> Lots resolve as Sold (`gavelCount = 3`) or Unsold (`gavelCount = -1`) and auto-advance after `2.5s` -> Sets progress sequentially from `M1` -> `summary`/`squad` -> `Play IPL Tournament`.
- **Multiplayer Auction**: Home -> `IPL Mega Auction` -> `Play with Friends` -> Host creates room (gets 6-char code + `#auction-room=CODE` invite link) -> Friends join and pick franchises -> All non-host managers click `Set Ready` -> Host clicks `Launch Live Auction` -> Server-authoritative clock drives bidding, AI bots for unclaimed franchises, and `2.5s` lot transitions -> On completion (`summary`/`squad`), ratings are revealed and players can launch a tournament.

---

## 5. Auction Engine

- **Set Progression (`AUCTION_SET_DEFINITIONS` in `app/auction-sets.mjs`)**:
  `M1` (Marquee Set 1) -> `M2` (Marquee Set 2) -> `BA1` (Capped Batters) -> `WK1` (Capped Wicketkeepers) -> `AL1` (Capped All-Rounders) -> `FA1` (Capped Fast Bowlers) -> `SP1` (Capped Spinners) -> `UBA1` -> `UWK1` -> `UAL1` -> `UFA1` -> `USP1` -> `ACC` (Accelerated) -> `OTHER`.
  - Both `preparePool()` (JS) and `prepare_pool()` (Python) sort pending players by `AUCTION_SET_DEFINITIONS` index.
  - `randomizeFirstLot()` / `randomizeNextLot()` (solo) and `AuctionService._next()` (multiplayer) draw randomly **strictly within the current/next set** without jumping across sets.
- **Bidding Increments (`getNextBid` / `AuctionService.next_bid`)**:
  - `< ₹1.00 Cr`: `+₹0.05 Cr`
  - `₹1.00–1.99 Cr`: `+₹0.10 Cr`
  - `₹2.00–4.99 Cr`: `+₹0.20 Cr`
  - `>= ₹5.00 Cr`: `+₹0.50 Cr`
- **Budget & Squad Rules**:
  - Max squad size: `25`; Max overseas: `8`; Minimum playing squad: `18` (enforced via `reserve = max(0, 18 - len(squad) - 1) * 0.30` Cr).
  - On `end-auction`, `Catalog.completion()` / `completeSquads()` fills incomplete squads up to a legal 12-player XI (at least 1 WK, 5 bowlers, max 4 overseas) using affordable available players at base price.
- **RTM Status**: **Completely removed** from frontend, backend, state, timers, CSS, and tests. Winning valid bids resolve directly to the highest bidder.

---

## 6. Player Database and Data Sources

- **Datasets**:
  - `tools/data/cricsheet-card-stats.json` — Per `(player_id, season)` batting/bowling stats from Cricsheet IPL ball-by-ball data.
  - `tools/data/rating-evidence.json` — Context-adjusted expected-impact sums (`batN`, `batSum`, `bowlN`, `bowlSum`) and empirical reference distributions (`model.bat.reference`, `model.bowl.reference`).
  - `tools/data/ipl_2026_auction_squads.json` — Official 2026 franchise squads, auction sold/unsold lists, and replacements.
  - `sim/data.json` — `3,452` historical/base cards (`2008–2026`) and `10` franchise All-Time XIs (`teams`).
  - `app/auction-2026.mjs` — `SEASON_2026` (`397` pool players, `410` 2026 cards, `10` franchise starting/final squads).
  - `app/auction-data.js` — `ALL_PLAYERS_2026` (`223` players).
- **Base Price System (`tools/import_2026.py`)**:
  - Resolves base price in priority order: `p['basePriceCr']` -> `base_by_name` (`ALL_PLAYERS_2026` + `auctionSold`/`auctionUnsold`) -> `base_by_id` -> tier fallback (`0.3` Cr if uncapped, `2.0` Cr if capped with `price >= 2.0`, else `1.0` Cr).
  - Current `SEASON_2026.pool` distribution (`397` players): `0.3 Cr` (225), `1.0 Cr` (91), `2.0 Cr` (50), `0.75 Cr` (18), `1.5 Cr` (7), `0.5 Cr` (4), `0.4 Cr` (2).
- **Known Missing Data**: Non-IPL T20 leagues (T20I, BBL, PSL, SMAT) are not in the local Cricsheet archive; `82` of `410` 2026 cards have zero IPL deliveries and remain unrated (`overall: null`, `ratingProvisional: true`).

---

## 7. Player Rating System (`powerplay-ovr-v4` in `tools/rating_model.py`)

- **Time Decay**: `RECENCY_WEIGHTS = {0: 0.50, 1: 0.25, 2: 0.15, 3: 0.06, 4: 0.04}` (zero future-data leakage).
- **Batting Score (`_score_batting`)**:
  - Bayesian-shrunk rates: `sr = 100 * (w_runs + 60 * 1.32) / (w_balls + 60)`, `avg = (w_runs + 4 * 25.0) / (w_outs + 4)`, `bound_pct = 100 * (w_bounds + 60 * 0.16) / (w_balls + 60)`.
  - `stat_score = 58.0 + avg_pts + sr_pts + bound_pts + vol_pts`.
  - Context-adjusted impact: `shrunk_imp = w_imp / (w_imp_n + 120.0)` mapped via empirical CDF `model.bat.reference` to `[45, 97]`.
  - Blend: `raw_score = 0.60 * imp_score + 0.40 * stat_score`; reliability shrinkage toward `66.0` with `reliability = w_balls / (w_balls + 65.0)`. Clamped to `[40, 98]` (`99` only if `runs_per_season_eq >= 600` and `sr >= 160`).
- **Bowling Score (`_score_bowling`)**:
  - Bayesian-shrunk rates: `econ = 6.0 * (w_conc + 60 * (8.5/6.0)) / (w_balls + 60)`, `bsr = (w_balls + 60) / (w_wkts + 2.6)`.
  - `stat_score = 63.0 + econ_pts + bsr_pts + vol_pts`, blended `60%` impact / `40%` stats, reliability shrinkage toward `66.0`. Clamped to `[40, 98]` (`99` only if `wkts_per_season_eq >= 24` and `econ <= 7.8`).
- **Overall Role Mapping**:
  - `batter` / WK: `overall = bat`
  - `bowler`: `overall = bowl`
  - `all-rounder`: `0.85 * max(bat, bowl) + 0.15 * min(bat, bowl) + bonus` (bonus up to `3.5` only if both `bat_n >= 60` and `bowl_n >= 60`).
- **Rating Security & Reveal Rules**:
  - `AuctionService.create()` freezes `ratingSnapshot` per room.
  - `AuctionService.view()` strips `overall`, `bat`, `bowl`, `ratingInterval`, `ratingConfidence`, `ratingImpact` from `pool` and `unsoldList` and omits `ratingSnapshot` during `lobby` and `room` phases, revealing them only when `phase` becomes `summary` or `squad`.

---

## 8. Multiplayer Architecture

```mermaid
sequenceDiagram
    participant H as Host Client
    participant G as Guest Client(s)
    participant S as server.py / AuctionService
    participant DB as SQLite (.data/auctions.sqlite3)

    H->>S: POST /api/auction/create (mode, team, bidTimer)
    S->>DB: Save room + frozen ratingSnapshot
    S-->>H: code, playerId, sessionToken, view(room)
    G->>S: POST /api/auction/join (code, team, playerName)
    S-->>G: playerId, sessionToken, view(room)
    G->>S: GET /api/auction/poll?code=...&version=V (Long-poll, 15s wait)
    H->>S: POST /api/auction/act (action="start", Bearer token)
    S->>S: Background worker tick() every 0.25s (clock + AI)
    H->>S: POST /api/auction/act (action="bid", lotKey, amount)
    S->>S: Lock r['cond'], validate lotKey, increment, purse reserve
    S->>DB: Commit & notify_all()
    S-->>G: Long-poll returns updated room (version V+1)
```

- **Authorization**: Per-member `sessionToken` (`secrets.token_urlsafe(32)`), stored as SHA-256 hash in `r['_sessions']`. Host-only actions (`start`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `set-bid-timer`, `pause`, `resume-clock`) enforce `p['id'] == r['hostId']`.
- **Concurrency & Anti-Race**: Every room has a `threading.Condition(threading.RLock())` (`r['cond']`). Simultaneous bids check `lotKey == current_lot['key']` and exact `expected` bid; stale bids receive HTTP `409`. Client `onRoomUpdated()` ignores stale/duplicate `room.version <= currentVersion`.
- **Reconnection & Host Recovery**:
  - `localStorage['powerplay-private-rooms-v1']` persists `{code, playerId, sessionToken, team}`. Refreshing calls `auc-resume-room` (`GET /api/auction/room`).
  - `visibilitychange` and `window.focus` re-fetch `/api/auction/room` and restart `startMpLongPoll()`.
  - If the host's `lastSeen` exceeds `35s`, `tick()` automatically transfers `hostId` to an active participant (`lastSeen < 20s`).
- **Draft/League Multiplayer (`online_service.py` + `app/online.js`)**: Separate system using `/api/session`, `/api/profile`, `/api/rooms/*`, and SSE `/api/rooms/<code>/events`.

---

## 9. API and Database Documentation

### IPL Auction API (`server.py` -> `AuctionService`)
| Method | Endpoint | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auction/create` | None | Create room (`mode`, `team`, `playerName`, `bidTimer`) |
| `POST` | `/api/auction/join` | None | Join lobby (`code`, `team`, `playerName`) |
| `GET` | `/api/auction/room?code=` | Bearer | Fetch authoritative room snapshot |
| `GET` | `/api/auction/poll?code=&version=` | Bearer | Long-poll (15s timeout) for version > `version` |
| `GET` | `/api/auction/history?code=` | Bearer | Fetch full `_events` list |
| `POST` | `/api/auction/act` | Bearer | Execute action (`chat`, `switch-team`, `ready`, `set-retentions`, `release-player`, `start`, `bid`, `set-bid-timer`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `pause`, `resume-clock`) |

### Draft/League & System API (`server.py` -> `OnlineService`)
- `GET /health`, `GET /api/health`, `GET /api/config`
- `POST /api/session`, `POST /api/profile`, `POST /api/rooms`, `POST /api/rooms/mine`
- `POST /api/rooms/<code>/join`, `POST /api/rooms/<code>/act`, `POST /api/rooms/<code>/matches`
- `GET /api/rooms/<code>/events?token=` (SSE)

---

## 10. Previous Modifications and Current Project Status

Recent git commits (`a6f77c9`, `3c362b0`, `5930218`, `cc3ec7e`) plus uncommitted working-tree improvements:
- **Removed RTM**: Eliminated all RTM logic, buttons, timers, and eligibility rules.
- **Fixed Set Progression & Pool UI**: Sequential `M1 -> M2 -> BA1 -> ...` order preserved after retention edits; Pool modal shows Ongoing Set + Upcoming Sets, hides completed sets, highlights active player, and hides ratings.
- **Upgraded Rating Engine**: Migrated from `v3` to `powerplay-ovr-v4` (`tools/rating_model.py`) with walk-forward backtesting (`tools/backtest_ratings.py`).
- **Fixed Base Prices & Capped Status**: Fixed `CAPPED_INDIANS` initial-name matching and base-price resolution in `tools/import_2026.py`.
- **Restored Single-Player All-Time XIs**: Rebuilt `sim/data.json` `teams` across `2008–2026`.
- **Hardened Multiplayer**: Added `ratingSnapshot` freezing, backend rating stripping, `room.version <= currentVersion` guard, and multi-client concurrent HTTP tests.

---

## 11. Known Bugs and Technical Limitations

- **High / Medium**:
  - *No non-IPL T20 archive*: Players with zero IPL deliveries (e.g., new overseas/domestic signings) have `overall: null` (`ratingProvisional: true`) because T20I/BBL/PSL/SMAT ball-by-ball data is not in `tools/data/`.
  - *SQLite on Render free tier*: `.data/auctions.sqlite3` lives on ephemeral container disk on Render free plans, so rooms do not survive Render container restarts/redeploys.
- **Low**:
  - *Local Playwright E2E*: Playwright is not installed in the local Python environment, so `tests/browser_flows.py` runs only in CI.
  - *Uncommitted working tree*: Recent fixes are in the local working tree and not yet committed/pushed to Render.

---

## 12. Project Terminology

- **Lot (`currentLot()`)**: The player currently on the auction podium (`pool[lotIndex]`).
- **Set (`AUCTION_SET_DEFINITIONS`)**: Sequential auction group (`M1`, `M2`, `BA1`, `WK1`, `AL1`, `FA1`, `SP1`, `UBA1`, `UWK1`, `UAL1`, `UFA1`, `USP1`, `ACC`, `OTHER`).
- **Gavel Count (`gavelCount`)**: `0` = bidding active, `3` = sold, `-1` = unsold (`1`/`2` older gavel states).
- **Purse / Reserve**: Remaining franchise budget in Crores (`₹ Cr`); `reserve = max(0, 18 - squad.length - 1) * 0.30` Cr.
- **OVR (`overall`)**: Player's 0–100 (clamped `40–99`) overall ability rating from `powerplay-ovr-v4`.
- **Playing XII**: 11 starters + 1 Impact Player (`buildPlayingXI()` / `bestLineup()`).

---

## 13. Testing and Deployment

- **Local Development**: `python server.py` (serves `http://localhost:3000/app/`).
- **Automated Test Suites**:
  - `python -B -X utf8 tools/audit_ratings.py` — Audits all `3,862` cards against `powerplay-ovr-v4`.
  - `python -B -X utf8 tests/test_ratings.py` — 17 unit/regression/backtest tests.
  - `python -B -X utf8 tests/test_card_stats.py` — Card stats integrity tests.
  - `python -B -X utf8 tests/auction_2026_server.py` — 33 server-authoritative auction tests (including rating leakage, snapshot freezing, host recovery, sequential sets).
  - `python -B -X utf8 tests/test_auction_http.py` — HTTP API & multi-client concurrent bidding/reconnection tests.
  - `python -B -X utf8 tests/test_online_http.py` — Draft/League HTTP + SSE tests.
  - `node tests/auction-2026.mjs`, `card-stats.mjs`, `franchise-theme.mjs`, `simulation.mjs`, `season-statistics.mjs`, `simulation-calibration.mjs --check`.
- **Deployment**: Push to `main` on GitHub (`rahulpv333175/powerplay`), which auto-deploys to Render via `render.yaml`.
