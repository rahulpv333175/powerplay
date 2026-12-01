# Powerplay — Complete Product & Technical Audit

## Executive Summary

- **Biggest Problems Currently Affecting Powerplay**:
  1. **Large Initial Payload**: `sim/data.json` (`6,468.8 KB`) and `app/auction-2026.mjs` (`990.6 KB`) total `~7.46 MB` of uncompressed JSON/JS loaded on startup, slowing first-load on mobile networks.
  2. **Ephemeral Render Free-Tier Storage**: `.data/auctions.sqlite3` and `.data/online.sqlite3` reside on ephemeral container disk in `render.yaml` (`plan: free`), meaning active rooms are lost on Render container restarts/redeploys.
  3. **Browser E2E Test Drift**: `tests/browser_flows.py` failed locally on `--pool` (expected `360`, actual `357` after canonical-name deduplication) and `--multiplayer` (did not fill required `#mp-host-name`), leaving the 2-context live browser auction flow unverified end-to-end after the latest UI changes.
  4. **21 Unresolved Abbreviated Player Names & 86 Unrated 2026 Cards**: 21 obscure domestic/legacy IDs in `tools/data/canonical-names.json` remain abbreviated, and 86 of 407 2026 cards have no IPL deliveries in the Cricsheet archive (`overall: null`).
  5. **Local Uncommitted Working Tree vs. Production**: Recent fixes (`powerplay-ovr-v5`, canonical names, base-price fixes, 5-minute lobby countdown, host force-start, RTM removal) exist locally and are not yet deployed to `https://powerplay-62mk.onrender.com/app/`.
- **What Prevents an Excellent Multiplayer Experience**:
  - No host kick/remove-inactive-player control in the Waiting Lobby.
  - No spectator mode or post-auction multiplayer tournament bracket directly linked from the Auction Summary.
  - `alert()` / `prompt()` native browser dialogs are still used in a few error/validation paths (`auc-create-room`, `auc-join-submit`, `auc-copy-link` fallback) instead of consistent themed inline/toast/sheet feedback.
  - Uncommitted local changes mean production still has older bugs until deployed.
- **Half-Baked / Incomplete Features**:
  - `app/admin.js`: Client-side admin overrides (`CONFIG_DATA.settings`) exist as UI scaffolding, but `server.py` returns static empty dicts (`rules: {}, clocks: {}, engine: {}, ratings: {}`) with no persistence endpoint.
  - `POST /api/merge`: Stub endpoint in `server.py` returning `{"games": 0}`.
  - Non-IPL T20 competitions: `rating_model.py` supports only the Cricsheet IPL archive; T20I/BBL/PSL/SMAT data is absent.
- **What Should Be Fixed First**:
  1. Update `tests/browser_flows.py` (`357` pool count, `#mp-host-name` fill, force-start + 5m countdown E2E checks) and verify all 4 Playwright suites pass.
  2. Commit and deploy the verified working tree to GitHub/Render.
  3. Replace native `alert()` calls in `app/auction.js` with inline/toast validation, and add HTTP gzip compression in `server.py` for `sim/data.json` and `app/auction-2026.mjs`.
- **What Should Not Be Changed**:
  - Pure Python `ThreadedTCPServer` + `AuctionService` per-room `threading.Condition` lock architecture (already prevents bid race conditions cleanly).
  - Server-authoritative `ratingSnapshot` freezing and backend rating stripping during `lobby`/`room`.
  - Removal of RTM (cleanly removed across frontend/backend).
  - `powerplay-ovr-v5` dual-context (`season` vs `auction`) rating engine.
- **Ready for Regular Use by Friends?**: **Locally: Nearly ready** (pending E2E update in `tests/browser_flows.py` and `alert()` cleanup). **Production (`onrender.com`): Not yet**, because recent fixes are uncommitted locally and Render free-tier storage is ephemeral.

---

## Confirmed Issues & Technical Findings

### P0 — Critical
- **P0-1: Uncommitted Local Fixes Not Deployed to Production**
  - **Problem**: `git status` shows 20+ modified files locally; `https://powerplay-62mk.onrender.com/app/` still runs commit `a6f77c9`.
  - **Affected**: All recent fixes (RTM removal, `powerplay-ovr-v5`, canonical names, base prices, 5-minute lobby countdown, host force-start).
  - **Acceptance Criteria**: Clean `git status`, pushed to `main`, Render health check `/api/health` verified.

### P1 — High
- **P1-1: `tests/browser_flows.py` Fails on `--pool` and `--multiplayer`**
  - **Reproduction**: Run `python -B -X utf8 tests/browser_flows.py`.
  - **Actual Behaviour**: `--pool` fails expecting `'360'` (actual `'357'`); `--multiplayer` fails waiting for `Lobby` because `#mp-host-name` is required and left empty.
  - **Root Cause**: Canonical deduplication reduced `mega_2026` pool from `360` to `357`, and `#mp-host-name` was changed from default `"Host"` to required empty input.
  - **Affected Files**: `tests/browser_flows.py` lines 58, 60, 97.
- **P1-2: Ephemeral SQLite Storage on Render Free Tier**
  - **Problem**: `.data/auctions.sqlite3` and `.data/online.sqlite3` are stored on ephemeral container filesystem (`render.yaml` `plan: free`).
  - **Impact**: Server restarts or idle spin-downs wipe active multiplayer rooms.
  - **Recommended Solution**: Documented warning for free tier, or mount persistent disk (paid Render plan) / external Turso/Postgres adapter if permanent persistence is required.
- **P1-3: Uncompressed `~7.46 MB` Static Payload on Load**
  - **Measurements**: `sim/data.json` (`6,468.8 KB`), `app/auction-2026.mjs` (`990.6 KB`), `app/auction-data.js` (`278.3 KB`), `app/auction.js` (`162.9 KB`).
  - **Root Cause**: `server.py` (`SimpleHTTPRequestHandler`) serves raw uncompressed JSON/JS without `gzip` `Content-Encoding`.
  - **Recommended Solution**: Add `gzip` response compression in `server.py` (free, ~75–80% bandwidth reduction) and lazy-load `sim/data.json` historical cards if not on home/players.

### P2 — Medium
- **P2-1: Native `alert()` Dialogs in Multiplayer Create/Join & Retention Flows** (`app/auction.js` lines 1690, 1770, 1775, 1789, 1882).
- **P2-2: 21 Unresolved Abbreviated Domestic/Legacy Player Identities** (`tools/data/canonical-names.json`: `MA Khote`, `MD Choudhary`, `RA Shaikh`, `SU Parakh`, `DV Malewar`, `T Dahiya`, `M Tiwari`, `RS Ambrish`, `VS Yeligati`, `TP Sudhindra`, `BR Sharath`, etc.).
- **P2-3: 86 Unrated 2026 Cards Due to Missing Non-IPL T20 Archive** (`overall: null`, `ratingProvisional: true`).
- **P2-4: `app/admin.js` Settings Have No Backend Persistence** (`CONFIG_DATA.settings` is static in `server.py`).
- **P2-5: `POST /api/merge` Stub Endpoint** (`server.py` line 196 returns `{"games": 0}`).

### P3 — Low
- **P3-1: Minor Naming/UX Polish**: Add inline validation messages instead of `alert()`, add `Kick/Remove` host action in `mp-lobby`, and add post-auction multiplayer tournament launch directly from `summary` for all human managers.
