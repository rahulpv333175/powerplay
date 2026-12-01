# Multiplayer investigation and fixes

Investigation date: 1 December 2026, Asia/Kolkata. Requested games: 30 November
2026, rooms **RAECH7** and **ADHZKZ**.

Nine reproducible multiplayer problems were fixed locally. The friends' original
game records were not recovered, so these findings establish product bugs rather
than which problems those particular players encountered. Changes are not deployed.

## Original game records

The initial live check returned the following:

| Source | Observed result |
| --- | --- |
| [Room RAECH7](https://powerplay-62mk.onrender.com/api/auction/room?code=RAECH7) | HTTP 404, `Auction room not found.` |
| [Room ADHZKZ](https://powerplay-62mk.onrender.com/api/auction/room?code=ADHZKZ) | HTTP 404, `Auction room not found.` |
| [Service health](https://powerplay-62mk.onrender.com/health) | HTTP 200, `rooms: 0`, `onlineRooms: 0`, `storage: sqlite`; response timestamp corresponds to 1 December 2026 at 04:40:26 IST |
| Local `.data/auctions.sqlite3` | One different room, PV453T, with one manager named Host |
| Local `.data/online.sqlite3` | No rooms or sessions |

The first hosted request showed Render's wake-up page before the service became
healthy. This proves a startup delay during this investigation, not during the
friends' games.

The repository's `render.yaml` specifies a free service without a persistent disk.
`server.py` defaults both SQLite files to `.data` in the application directory.
Container replacement or deployment is therefore a plausible explanation for the
missing rooms. The actual dashboard settings, environment overrides, deployment
history and backups have not been inspected. The dashboard requires sign-in; the
Render plugin was not connected during this investigation.

## Reproduced problems and local fixes

| Problem | What players could experience | Fix and evidence |
| --- | --- | --- |
| A saved room blocked another invite | A new friend's invite silently left the player in the previous room | Invites to different rooms now open; known private seats resume through Saved rooms. Client regression failed before the fix; a second invite was verified in the browser. |
| Responses from the previous room overwrote the selected room | Switching rooms during a slow request could display another auction's state | Room updates must match the currently selected code. An asynchronous client regression failed before the fix and now passes. |
| RTM changed ownership but left the displayed winner unchanged | A player could join MI's squad while the live sale still said CSK won | Completing a sale synchronizes the leading franchise and manager. Server regression failed before the fix and now passes. |
| RTM was accepted at or after its deadline before the worker tick | Outcome depended on whether a late click or the background worker ran first | The action checks the server deadline, finalizes the original winner and rejects the late RTM without spending a card. Boundary regression failed before the fix and now passes. |
| RTM could resolve while the auction was paused | Pausing did not consistently freeze the decision | Server rejects paused decisions; the dialog disables both choices and updates on pause/resume. Server regression failed before the fix; server and client regressions now pass. |
| Restart expired pending RTM immediately | A server interruption could remove the manager's chance to decide | Restored, unpaused RTM decisions receive a fresh 12 seconds. Paused decisions keep their remaining duration. Restart regressions cover both cases. |
| Guests saw a host-only Next Player button | Clicking an apparently available control produced a permission error | Both initial sale screens and live updates hide this control from guests. Client checks verify guest and host behavior. |
| Auto-bid sent requests outside active bidding | RTM, pauses and delayed callbacks could trigger rejected bid requests | Auto-bid checks the current room, lot, phase, pause, pass and gavel state before queued requests. Setting a ceiling while paused arms it without sending a bid. Client regressions and a browser pause check pass. |
| Paused auctions still said Bidding is active | Managers could mistake a paused room for a broken bid button or clock | Initial and live displays now state that the auction is paused and waiting for the host. Verified in client checks and the browser. |

## Validation

- `python -B -X utf8 tests/auction_2026_server.py`: **37 tests passed**.
- `python -B -X utf8 tests/test_auction_http.py`: passed, using disposable databases.
- `node tests/auction-2026.mjs`: passed, including new client regressions and the
  existing two complete 74-match season flows.
- `node tests/auction-sets.mjs`: passed.
- `node tests/franchise-theme.mjs`: passed.
- `git diff --check`: passed.
- Browser checks against an isolated local server: two separate manager identities,
  invite join, readiness, synchronized start/pause, paused refresh recovery, a
  different invite after a saved room, completed auction, clear paused messaging,
  and an armed auto-bid that did not bid while paused. No browser console errors
  were observed in the checked flows.

The full Playwright browser suite was not run: its Python dependency is absent.
The browser checks above used the available browser-control tool instead. No
production room was created, altered or restarted by these local tests.

## Remaining priorities

1. **Recover evidence before redeploying.** Inspect Render deployment logs and any
   available backups. Original players' browsers may retain a partial room
   snapshot in `powerplay_auction_v9`; `powerplay-private-rooms-v1` contains private
   seat credentials, not a full backup. Protect those credentials when exporting.
2. **Make hosted storage durable.** Verify the actual Render settings and put both
   SQLite databases on persistent storage, with backups. Local persistence cannot
   preserve files that the hosting platform discards. No paid plan or hosting
   configuration was changed during this task.
3. **Record failures for future playtests.** Current auction history records
   successful bids, sales and unsold lots, but lacks structured tracking for
   rejected actions, connection interruptions and browser exceptions. Add bounded
   diagnostics with room, action, timestamp and error category, excluding private
   tokens and chat contents, before the next playtest.
4. **Deploy and verify these fixes after preserving available data.** A passing
   local check does not establish that the hosted game contains these changes.
