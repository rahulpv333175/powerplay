# Auction and franchise features

The auction toolbar provides player comparison, private shortlist budgets, a playing XII planner, current-lot squad previews, spending/value reports, private room history, saved rooms and solo franchise careers. It follows the selected team's existing theme.

Comparison uses the displayed card's exact season, statistics and common rating scale. Missing records remain unrated. Value reports compare prices only when at least three other purchases share the role and fall within three rating points.

The planner selects twelve contracted players, including the Impact Player, at most four overseas players, a wicketkeeper and five bowlers with at least 60 recorded legal deliveries. Manual batting order is saved. Incomplete teams no longer borrow players from the original squads. Ending an auction completes legal playing squads at base price when available players and purse permit it; otherwise the tournament explains which teams remain incomplete.

## Room reliability and privacy

The server loads canonical mode data and validates ownership, retentions, releases, bidding increments, deadlines, funds, squad limits and host permissions. Public player IDs do not authorize actions. Create/join returns a private session token; subsequent requests use the Authorization header. Tokens are hashed in server storage and never included in public room state or history.

The server owns AI turns, clocks, sales and lot advancement. It continues when a browser closes. An active manager becomes host after the old host is absent for 35 seconds. The host can pause and resume. The client reconnects on refresh/focus, stops superseded polling loops, synchronizes its timer to server timestamps and clears auto-bid ceilings when the lot changes.

Saved rooms retain private credentials in this browser's local storage. Choose **Saved rooms** to resume an existing seat. Clearing browser storage loses that seat's credential. Invite codes let a new manager join a lobby; they do not grant access to an existing manager's seat or a started room. Old rooms created before this update do not have compatible private credentials.

## Persistence and hosting

Room state and complete bid/sale history are written transactionally to SQLite. The default file is `.data/auctions.sqlite3`; `.data` is excluded from Git, Docker build context and public HTTP access. A server restart restores rooms; active lots receive a fresh clock. Store failures return an error and do not leave a successful-looking in-memory purchase.

Set `POWERPLAY_DB_PATH` to a database file on a writable persistent volume for deployment. The current `render.yaml` does not provision such a volume. Without persistent storage, a new deployment/container can discard saved rooms. This change does not provision hosting storage, change the hosting plan or deploy the application. Keep one server process/instance for this SQLite room service; multiple replicas require shared transactional storage and coordinated clocks.

Back up the database using SQLite's backup facilities or stop the service before copying its database and WAL files. Room data includes private chat/history and hashed credentials; treat backups as private.

## Franchise career

Complete a solo auction and play the tournament. On the completed season's match tab, choose **Next franchise season**. Contracts carry forward at their current price; the annual cap is 125 Cr in Replay and 120 Cr in other formats. Releases refund contracts into that year's purse and return players to the pool. Trades exchange one player each plus optional cash, respecting budgets and the eight-overseas-contract limit. AI managers use a transparent rating/cash threshold when evaluating offers.

Start the next auction from the hub after releases/trades. Previous champions and solo auction history remain in the career. Each tournament saves its owned team sheets so a refresh and **Resume** reconstruct the same season from its seed. Careers currently run in solo mode and reuse existing card performances; future seasons are simulations, not official future squads or predicted ratings.

## Checks

Run from the repository root:

```text
python -B -X utf8 tests/auction_2026_server.py
python -B -X utf8 tests/test_auction_http.py
python -B -X utf8 tests/test_ratings.py
python -B -X utf8 tests/test_card_stats.py
node tests/auction-2026.mjs
node tests/card-stats.mjs
node tests/franchise-theme.mjs
```

The auction flow suite plays two complete 74-match seasons and exercises carried contracts, refunds, trades, shortlist budgets and the saved planner. Server tests cover canonical modes, private identity/history, invalid and concurrent bids, purse/squad limits, host transfer, pauses, storage reload and HTTP privacy boundaries. GitHub Actions runs these checks and browser flows on pushes and pull requests.

Browser checks use development-only Playwright: `pip install playwright`, `python -m playwright install chromium`, then `python tests/browser_flows.py`. The test starts its own temporary server and database; it does not use production rooms.

Browser automation setup follows the [official Playwright Python library documentation](https://playwright.dev/python/docs/library).

### Auction ability ratings

Every historical and modern card uses the three-year IPL window ending in its season: 90% mean of the best two supported seasons and 10% recent form weighted 3:2:1. Supported seasons require 120 batting balls or 60 bowling balls; cameos are used only when no supported season exists. Missing evidence stays unrated. Displayed season statistics remain separate from ability OVR. This is a game ability estimate, not an official rating.

Bowling ability weights economy 55%, wicket strike rate 35% and wicket volume 10%. Batting weights average 45%, strike rate 40% and volume 15%. Rates shrink toward the shared archive benchmark. Full confidence requires 300 batting balls or 180 bowling balls; elite scores use a smooth ceiling to retain ordering. These weights are game design choices, not objective player rankings.

### Consistent 2008–2026 ability

Every historical and modern card now uses `ipl-ability-v3`: the same batting, bowling and OVR calculation with a three-year window ending in its displayed season. No player-specific boosts or later player performances enter a historical card. The benchmark is fixed across the supplied archive, so this is a retrospective comparison scale, not a historical forecasting backtest. Runs, wickets and rate statistics still describe only the displayed season. A stronger single-season score does not guarantee higher ability when the preceding histories differ. Wicketkeeping and fielding skill are not inferred from batting or bowling totals. Supplied 2026 roster roles are shared across modes; unknown roles retain existing metadata.
