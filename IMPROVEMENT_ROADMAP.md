# Powerplay — Prioritized Improvement Roadmap

## Phase 1 — Critical Stability & Deployment (Immediate)
1. **Update & Pass Full `tests/browser_flows.py` Locally**
   - Update `pool_and_sets()` (`357` pool count) and `multiplayer()` (`#mp-host-name` input) in `tests/browser_flows.py`.
   - Add Playwright assertions for 5-minute lobby countdown, host force-start (`Start Auction Anyway?`), and simultaneous bidding.
   - **Acceptance Criteria**: `python -B -X utf8 tests/browser_flows.py` exits `0` with zero console/page errors.
2. **Commit & Deploy Verified Local Changes to GitHub / Render**
   - Commit all verified changes (`powerplay-ovr-v5`, canonical names, base prices, RTM removal, 5-minute countdown, host force-start, All-Time XIs) and push to `main`.
   - Verify `https://powerplay-62mk.onrender.com/api/health` and live UI.

## Phase 2 — Feature Completion (Short-Term)
1. **Replace `alert()` Dialogs with Inline Validation** (`app/auction.js`) — Clean inline errors for Create/Join display name and room code validation.
2. **Resolve or Clean Up `app/admin.js` & `/api/merge` Stub** — Either persist admin overrides or gate/remove unused stub UI.
3. **Verify Remaining 21 Unresolved Domestic/Legacy Player Names** (`tools/data/canonical-names.json`).

## Phase 3 — Multiplayer Experience (Short-Term / Medium-Term)
1. **Host "Kick Manager" in Waiting Lobby** (`auction_service.py`, `app/auction.js`) — Allow host to remove AFK managers and free their franchise before auction start.
2. **Enhanced Reconnection Banner** — Show clear `"Reconnecting…"` / `"Restoring room state…"` toast/banner during transient drops.
3. **Shared Multiplayer Post-Auction Tournament** (Longer-Term) — Bridge completed `AuctionService` squads into `OnlineService` league fixtures.

## Phase 4 — UI/UX Polish
- Improve mobile touch targets and empty-state guidance in `mp-hub` and `mp-lobby`.
- Add sound/visual pulse cues for final 5 seconds of Bid Shot Clock and final 60 seconds of Lobby Countdown.

## Phase 5 — Performance & Infrastructure
1. **Gzip Compression in `server.py`** (Free, High Impact) — Reduce `~7.46 MB` (`sim/data.json` + `auction-2026.mjs`) transfer by ~75–80% on mobile.
2. **Persistent Storage for Render** (Paid Render Disk or external DB) — Required if rooms must survive Render container restarts/redeploys.

## Phase 6 — Optional Enhancements
- Spectator mode for late joiners in live multiplayer auctions.
- Non-IPL T20 dataset integration (T20I/BBL/PSL/SMAT) to rate the 86 currently unrated 2026 cards.
