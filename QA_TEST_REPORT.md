# Powerplay — QA & Automated Test Report

## 1. Environment
- **Local OS**: Windows (Python 3.12, Node.js v22.23.4)
- **Playwright**: Installed `playwright==1.65.2` + `chromium-1255` locally during this audit.
- **Note**: No application code or production data was modified during this audit.

## 2. Actual Test Results

### A. Python Backend, Rating & Integration Suites
| Suite | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| Rating Audit | `python -B -X utf8 tools/audit_ratings.py` | **PASS** | `3,859` cards audited (`3,561` unique player-seasons), `0` errors, `model: powerplay-ovr-v5` |
| Rating Unit & Leakage Tests | `python -B -X utf8 tests/test_ratings.py` | **PASS** | `17/17` tests passed |
| Card Stats Integrity | `python -B -X utf8 tests/test_card_stats.py` | **PASS** | `2/2` tests passed |
| Auction Server Authority | `python -B -X utf8 tests/auction_2026_server.py` | **PASS** | `36/36` tests passed (sequential sets, hidden ratings, snapshot freezing, 5m countdown auto-start, host force-start, `403` guard, host recovery) |
| Auction HTTP & Concurrency | `python -B -X utf8 tests/test_auction_http.py` | **PASS** | `2/2` tests passed (3-client concurrent bid race test, reconnection, rating reveal on `summary`) |
| Online Draft/League HTTP+SSE | `python -B -X utf8 tests/test_online_http.py` | **PASS** | `1/1` test passed |

### B. Node.js Frontend & Simulation Suites
| Suite | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| JS Syntax Checks | `node --check app/app.js app/auction.js` | **PASS** | Exit code `0` |
| Auction 2026 & UI Flows | `node tests/auction-2026.mjs` | **PASS** | All assertions passed (pools, retentions, career, RTM removal, hidden ratings, force-start dialog) |
| Card Stats Audit | `node tests/card-stats.mjs` | **PASS** | Audited all `3,859` cards |
| Franchise Theme Contrast | `node tests/franchise-theme.mjs` | **PASS** | All 10 palettes + WCAG AA contrast |
| Match Simulation Invariants | `node tests/simulation.mjs` | **PASS** | 300 match invariants passed |
| Season Statistics | `node tests/season-statistics.mjs` | **PASS** | League & playoff reconciliation passed |
| Simulation Calibration | `node tests/simulation-calibration.mjs --check` | **PASS** | 820 simulated matches vs 164 real matches |

### C. Real-Browser Playwright E2E Suites (`tests/browser_flows.py`)
| Flow | Command | Result | Actual Output / Root Cause |
| :--- | :--- | :--- | :--- |
| Solo Auction & Career | `python -B -X utf8 tests/browser_flows.py --solo` | **PASS** | Draft rerolls, compare, shortlist, planner, end auction, tournament, statistics, mobile `390x844` overflow check, Season 2027 career all passed |
| Draft Multiplayer & Reference Pages | `python -B -X utf8 tests/browser_flows.py --online` | **PASS** | 2-context Chromium draft (24 picks), simulation, rematch, Account, Players search, Official/All-time Squads all passed |
| Player Pool & Sets | `python -B -X utf8 tests/browser_flows.py --pool` | **FAIL (Test Drift)** | Expected `#auc-pool-count` `'360'`, actual `'357'` (due to canonical-name deduplication) |
| Multiplayer Auction | `python -B -X utf8 tests/browser_flows.py --multiplayer` | **FAIL (Test Drift)** | `auc-create-room` stayed on `mp-hub` because test did not fill required `#mp-host-name` |

## 3. Unverified Functionality
- **Live Render Production (`https://powerplay-62mk.onrender.com/app/`)**: Not tested against local changes because changes are not yet committed/pushed.
- **2-Context Browser Force-Start & 5-Minute Expiry**: Covered by backend unit tests (`tests/auction_2026_server.py`) and JS unit tests (`tests/auction-2026.mjs`), not yet covered by a live Playwright browser test.
