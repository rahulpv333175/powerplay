# Simple UX failsafes

Implemented and verified locally on 9 December 2026. These changes use the existing screens; no settings, recovery popups, external monitoring service or dependencies were added.

## Explain unavailable actions

- Auction bidding shows one short explanation for a paused/closing lot, an existing leading bid, a full squad, overseas limits or insufficient available purse. Higher-bid controls also explain purse restrictions. The previous larger resource-warning boxes were replaced with this compact hint.
- Pending multiplayer actions show one “Checking your last action…” status. Existing turn, readiness and connection messages remain in use.
- Save XII stays disabled while the planner is invalid, with the existing validation text linked to the control. No extra validation popup is introduced.

## Preserve unfinished edits

- Unsaved squad-planner selections and order return when the same planner is reopened, including after refresh.
- Solo career trade selections/cash and multiplayer trade selections return after closing/reopening or refreshing. Online home/away planner-tab selection is retained too.
- Recovery is scoped to the current game, franchise/season or room/manager. Unavailable player selections are ignored against the current roster.
- Restoring a form never saves a lineup, spends purse or proposes/confirms a trade. Successful explicit submission clears the corresponding draft. Lineup changes that already commit immediately continue using their existing persistence.
- Draft storage retains at most 16 editing contexts. Malformed or unavailable browser storage does not crash gameplay; the existing storage-failure warnings still apply.

## Lightweight diagnostics

- API failures receive a reference ID, recorded in server diagnostics. Unexpected failures display that reference in the existing error message; ordinary validation messages remain uncluttered.
- Records contain time, reference, method, normalized route, status and category. Unexpected exceptions additionally record their class and up to four code locations.
- Request bodies, query strings, authorization headers, names, player/room identifiers, exception messages and local variables are not included in these diagnostic records. Existing HTTP access logs now redact entire query strings.
- Local files rotate at 256 KiB with two backups: `.data/diagnostics.log`, `.1` and `.2`. Sanitized records also go to the server's standard error stream for host logs. `POWERPLAY_DIAGNOSTICS_PATH` can point server-side tests or installations to another location.
- This monitors HTTP API failures. A request that cannot reach the server still uses the existing connection-recovery message; no browser tracking/analytics collector was added.

## Verification

**40/40 regression command groups passed, including 158 Python unittest cases.** Node assertions and browser journeys are additional, not included in that case count.

- All core Python/Node suites and both catalog audits passed.
- Full Chromium gameplay journey and focused Firefox/WebKit journeys passed, including refresh recovery, pending controls, safe trade acceptance, keyboard-height mobile layouts and reduced motion.
- Ten-manager shared-result/concurrency journey passed.
- Regression tests verified error-reference correlation, exclusion of private values, log rotation, malformed/quota-limited storage, edit isolation/retention, exact recovered selections, and no automatic lineup or trade commits.
- Twenty career trade-form reopenings left event listeners unchanged at 37; DOM nodes changed from 8,087 to 8,080. This is a focused cleanup check, not a claim of leak freedom on every device.
- No unexpected console/network errors were recorded in the successful browser journeys. Deliberately failed requests and expected authorization responses were tracked separately.

[Commands, exit codes, timings and log paths](local-verification/simple-ux-results.json) · [Form cleanup measurements](local-verification/simple-ux-memory.json)

Run focused checks from the repository root:

```powershell
node tests/ux-failsafes.mjs
python -B -X utf8 tests/test_diagnostics.py
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\rahul\AppData\Local\ms-playwright'
python -B -X utf8 tests/browser_flows.py --simple-ux --controls --multiplayer --stability
```

The new unit checks are included in the local verifier and GitHub Actions workflow. The default browser journey includes the new UX checks. Local tests use disposable game databases; nothing was deployed. Live PostgreSQL and physical-device testing remain excluded as requested earlier. Edit recovery depends on available browser storage, and passing checks cannot guarantee the absence of every possible bug.
