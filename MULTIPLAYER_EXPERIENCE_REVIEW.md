# Powerplay — Multiplayer Experience Review

## 1. Architecture Overview
Powerplay has **two** independent multiplayer systems:
1. **IPL Auction Multiplayer** (`app/auction.js` + `auction_service.py` + `server.py`):
   - **Transport**: REST `POST /api/auction/*` + 15-second HTTP Long-Polling (`GET /api/auction/poll?code=...&version=...`) + `BroadcastChannel` for same-browser tabs.
   - **Concurrency**: Per-room `threading.Condition(threading.RLock())` (`r['cond']`) serializes `bid`, `tick`, `start`, `join`, `pause`, `skip-set`, `end-auction`.
   - **Clock**: Background daemon thread (`AuctionService.start()`) calls `tick(r)` every `0.25s`.
   - **Auth**: Per-member `sessionToken` (`secrets.token_urlsafe(32)`), stored as SHA-256 hash in `r['_sessions']`.
2. **Draft & League Multiplayer** (`app/online.js` + `online_service.py` + `server.py`):
   - **Transport**: REST `POST /api/rooms/*` + Server-Sent Events (`GET /api/rooms/<code>/events?token=...`).
   - **Verified Status**: Passed full 2-context Playwright E2E test (`tests/browser_flows.py --online`) including 24-pick draft, simulation, and rematch.

---

## 2. Detailed Evaluation of IPL Auction Multiplayer

### Room Creation & Joining
- **Strengths**:
  - Prominent `Your Display Name (Required)` on Create (`mp-host-name`) and Join (`mp-join-name`), remembered in `powerplay_display_name_v1`.
  - Case-insensitive duplicate display-name prevention in `_identity()` and `act('rename')`.
  - Format selector (`mp-host-mode`), franchise picker, and 10s/5s bid clock selector.
  - `#auction-room=CODE` invite hash auto-opens Join modal or resumes saved session.
- **Issues Found**:
  - Validation errors use `alert()` instead of inline form feedback.
  - `tests/browser_flows.py --multiplayer` was not updated for required `#mp-host-name`.

### Waiting Lobby (`mp-lobby`)
- **Strengths**:
  - Server-authoritative 5-minute countdown (`lobbyDeadline = now + 300`), preserved across refreshes, reconnects, and host migration, highlighted red when `< 60s`.
  - Host force-start (`Start Auction Anyway?`) lists unready managers + franchises and offers `Continue Waiting` / `Start Auction Anyway`.
  - Live `Edit Name` (`auc-mp-rename`), franchise switching with real-time conflict blocking, retention modal, `X Ready / Y Not Ready` badges, `Disconnected` indicator (`online: false` when `lastSeen >= 35s`), and Room Live Chat.
- **Issues Found**:
  - Host cannot kick an AFK/unwanted manager in the lobby.
  - No explicit "Lobby full / All 10 franchises taken" capacity indicator before joining.

### Live Auction Room & Security
- **Strengths**:
  - Frozen `ratingSnapshot` created on `create()` and omitted from `view()` during `lobby`/`room`.
  - `overall`, `bat`, `bowl`, `ratingInterval`, `ratingConfidence`, `ratingImpact` stripped from `pool` and `unsoldList` in `view()` during `lobby`/`room`.
  - Simultaneous bid race conditions prevented by `r['cond']` lock + `lotKey` check + exact `expected` increment check (`409` on stale bid, tested with 3 concurrent threads in `tests/test_auction_http.py`).
  - Host-only actions (`start`, `next-lot`, `skip-player`, `skip-set`, `end-auction`, `set-bid-timer`, `pause`, `resume-clock`) enforce `p['id'] == r['hostId']` (`403` otherwise).
  - Auto-host migration in `tick()` transfers `hostId` if host `lastSeen > 35s` to an active player (`lastSeen < 20s`).
  - Client `onRoomUpdated()` ignores `room.version <= currentVersion` to eliminate duplicate renders.
- **Issues Found**:
  - If all humans disconnect for >35s and reconnect together, host migration only triggers once someone's `lastSeen < 20s` (works, but UI could show a clearer `"Reconnecting to room…"` banner during network drops).
  - Public Player Database (`Players` tab) exposes `2008–2026` card ratings to anyone opening a second tab (inherent to having a public reference database alongside a hidden-rating auction).

---

## 3. Recommended Multiplayer Improvements (Prioritized)

1. **Replace `alert()` with Inline Form Validation** (Complexity: Low, Implement Now)
   - *Problem*: Native `alert()` blocks the thread and feels dated on mobile.
   - *Solution*: Render inline `.field-error` text inside Create/Join modals.
2. **Host "Kick Manager" in Waiting Lobby** (Complexity: Low, Implement Now)
   - *Problem*: If a random/duplicate user joins and goes AFK, the host cannot free that franchise before start.
   - *Solution*: Add `kick` host action in `auction_service.py` (lobby-only) to remove a non-host player and free their franchise.
3. **Gzip Compression in `server.py`** (Complexity: Low, Implement Now)
   - *Problem*: `~7.46 MB` initial payload slows mobile friends joining via invite links.
   - *Solution*: Compress JSON/JS/CSS responses when `Accept-Encoding: gzip` is present.
4. **Shared Multiplayer Post-Auction Tournament Bracket** (Complexity: High, Implement Later)
   - *Problem*: After a multiplayer IPL auction finishes, each player runs `Play IPL Tournament` locally against AI rather than playing a shared multiplayer league against their friends' auctioned squads.
   - *Solution*: Bridge `AuctionService` completed squads into `OnlineService` league rooms.
5. **Spectator Mode for Late Joiners** (Complexity: Medium, Implement Later)
   - *Problem*: Friends arriving after `phase === 'room'` starts cannot watch the live auction.
   - *Solution*: Allow read-only `spectate` token in `AuctionService.join()` when `phase == 'room'`.
