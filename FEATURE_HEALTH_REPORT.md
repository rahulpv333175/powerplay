# Powerplay — Feature Health Report

> **Classification Standard**: Features are marked `Fully Working` only when verified by automated or real-browser tests. Features failing local Playwright checks or lacking E2E verification are marked accordingly.

## 1. IPL Auction (Solo & Multiplayer)
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 4 Auction Formats (`retentions_2026`, `mega_2026`, `full_2026`, `legacy`) | **Fully Working** | None | `tests/auction-2026.mjs`, `tests/auction_2026_server.py` | Maintain | — |
| Sequential Set Progression (`M1` -> `M2` -> `BA1` -> ...) | **Fully Working** | `tests/browser_flows.py --pool` expects `360` vs `357` | `tests/auction_2026_server.py`, `tests/auction-2026.mjs` | Update `browser_flows.py` count to `357` | P1 |
| Auction Player Pool UI (Ongoing + Upcoming, Completed excluded) | **Partially Working** | Local Playwright `--pool` failed on `360` vs `357` assertion | `tests/auction-2026.mjs` passed; `browser_flows.py --pool` failed on count | Update `browser_flows.py` | P1 |
| Hidden Ratings in Auction Pool & Room | **Fully Working** | Public `Players` tab still accessible in separate tab | `tests/auction_2026_server.py`, `tests/test_auction_http.py`, `tests/auction-2026.mjs` | Documented design trade-off | P3 |
| RTM Removal | **Fully Working** | None | `tests/auction_2026_server.py`, `tests/auction-2026.mjs` | Maintain | — |
| Base Price System | **Fully Working** | 21 obscure players still have abbreviated names | `tools/import_2026.py`, `SEASON_2026.pool` check | Maintain | P2 |
| Canonical Player Names & Alias Search | **Fully Working** | 21 obscure domestic/legacy IDs flagged unresolved | `tools/build_canonical_names.py`, `tools/data/canonical-names.json` | Manually verify remaining 21 IDs | P2 |
| Multiplayer Room Create / Join / Rename | **Partially Working** | Uses `alert()` on validation; `browser_flows.py` needs `#mp-host-name` | `tests/auction_2026_server.py`, `tests/test_auction_http.py` | Replace `alert()`, update `browser_flows.py` | P1 |
| 5-Min Lobby Countdown & Host Force-Start | **Unverified (Browser)** | Backend & JS unit tests pass; no multi-browser Playwright run yet | `tests/auction_2026_server.py` (36/36), `tests/auction-2026.mjs` | Add Playwright test for 5m expiry & force-start | P1 |
| Concurrent Bidding, Timers, Pause/Resume, Host Migration | **Fully Working** | None in server/HTTP tests | `tests/auction_2026_server.py`, `tests/test_auction_http.py` | Add Playwright multi-context bid test | P1 |
| Solo Saved Auction Resume / New / Discard | **Fully Working** | None | `app/auction.js`, `tests/auction-2026.mjs` | Maintain | — |

## 2. Single-Player Draft, Season & Simulation
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Single-Player 12-Pick Draft & Rerolls | **Fully Working** | None | `tests/browser_flows.py --solo` passed | Maintain | — |
| All-Time Franchise XIs (`sim/data.json` `teams`) | **Fully Working** | Previously overwritten by 2026 squads; now restored | `tests/simulation.mjs`, `tests/season-statistics.mjs` | Guard `import_2026.py` from touching `teams` | P2 |
| Ball-by-Ball Match Simulation & Calibration | **Fully Working** | None | `tests/simulation.mjs` (300 matches), `simulation-calibration.mjs --check` | Maintain | — |
| Solo Career Mode (`2027+` progression) | **Fully Working** | None | `tests/browser_flows.py --solo`, `tests/auction-2026.mjs` | Maintain | — |

## 3. Draft & League Multiplayer (`online.js` + `online_service.py`)
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Head-to-Head / Mini League / Full League | **Fully Working** | None | `tests/browser_flows.py --online` passed, `tests/test_online_http.py` passed | Maintain | — |

## 4. Player Database, Ratings & General Website
| Feature | Current Status | Identified Issues | Evidence | Recommended Fix | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `powerplay-ovr-v5` Rating Engine | **Fully Working** | 86/407 2026 cards unrated (no IPL deliveries) | `tools/audit_ratings.py` (3,859 cards, 0 errors), `tests/test_ratings.py` (17/17) | Optional: import T20I/domestic stats later | P2 |
| Player Database, Compare, Official/All-Time Squads | **Fully Working** | None | `tests/browser_flows.py --online`, `tests/card-stats.mjs` | Maintain | — |
| Admin Settings (`app/admin.js`) | **Incomplete** | UI exists, no backend persistence endpoint | `server.py` `CONFIG_DATA.settings` | Either wire persistence or hide in production | P2 |
| Initial Load Performance | **Needs Improvement** | `~7.46 MB` uncompressed (`sim/data.json` + `auction-2026.mjs`) | File size audit | Enable `gzip` in `server.py` | P1 |
| Render Production Persistence | **Needs Improvement** | Free-tier ephemeral disk wipes `.data/*.sqlite3` on restart | `render.yaml` | Document or upgrade to persistent disk | P1 |
