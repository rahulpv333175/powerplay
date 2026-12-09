# Gameplay reliability: final local verification

Verified on 9 December 2026 (Asia/Calcutta). The remaining local implementation and verification work is complete within the scenarios below. External PostgreSQL and physical-device checks were explicitly skipped at the user's request. Nothing was deployed.

## Safeguards already present and verified

- Authenticated membership, host permissions, phase/turn/deadline checks, legal squads, budgets, lot references, room locking and persistence rollback.
- Persisted two-minute draft clocks, highest-rated legal automatic picks, manual/timeout exclusion, unchanged reroll deadlines, free replacement of dead offers, and complete legal ten-manager drafts.
- Shared committed results, independent manager progression, deterministic restoration, stale-response rejection, replay/history, pause/resume, playback speeds and cancelled obsolete callbacks.
- All 166 playable packs and 3,859 cards pass the supplied-evidence roster/rating audits. Browser/server ordering, aliases, original performance data, stronger ratings, missing evidence and non-compounding boosts remain covered.
- Existing tie/Super Over and playoff rules remain unchanged. Weather abandonment/no-result simulation is outside the simulator's existing supported rules; it was not added as an unrelated feature.

## Missing safeguards now implemented

1. **Persistent replay protection in both multiplayer modes.** Auction and draft/league mutations use action references, manager versions and bounded receipt journals. Concurrent retries and retries after restart cannot charge or apply the same action twice. Changed payloads cannot reuse a reference. Failed writes restore the last committed state. Rematches reset their action versions, and a completed Leave can be replayed without exposing room data after membership ends.
2. **Public protocol enforcement.** HTTP mutations without the new receipt fields receive a clear reload response. Match advancement retains its existing expected-step protocol; auction timer/presence no-ops remain harmless. Trusted internal service callers remain compatible.
3. **Pending and reconnect controls.** Both modes disable gameplay controls during pending actions and reconnects. Auction requests retry transport failures with the same reference, have deadlines, and resynchronize before accepting another action. Cached room state stays disabled until authoritative state arrives. Visibility/focus reconnects share one guarded path; old callbacks cannot affect a changed room or team. Automatic bidding rechecks the latest state after a pending action completes.
4. **Recoverable saved data.** Browser saves validate versions, structure and references. Damaged saves remain available for download before replacement. A failed backup cannot overwrite the original or accidentally download an older recovery copy. Database loaders preserve malformed/incompatible rows, load healthy rooms, reserve damaged room codes, and return a clear recovery message. Restoring the matching catalog or backup allows recovery. Admin settings use their own schema so this validation preserves their restart behavior.
5. **Playback checkpoints and completion receipts.** Up to 32 match checkpoints retain delivery positions and pause state. Checkpoints update every six deliveries and on pause, redraw, exit and visibility changes. Old checkpoints remain readable. Solo Resume reconstructs the watched fixture; refresh after completion does not repeat the result animation. Hidden tabs suspend playback without changing authoritative draft deadlines.
6. **Draft exhaustion recovery.** An impossible offer records one visible recovery message and stops repeated automatic attempts. Host Close, Leave and chat remain available. Existing picks are preserved; squad rules are not relaxed.
7. **Startup and storage failures.** Startup/config/session/poll requests have bounded waits. Failed startup offers a working Retry button and keeps technical details out of the gameplay message. Actual browser-storage failures show a clear warning while allowing play to continue.
8. **Accessible dialogs and mobile controls.** Dialogs contain keyboard focus, restore the actual opener in Safari/WebKit as well as Chromium/Firefox, retain visible focus and labels, and keep controls reachable at keyboard-height viewports. Existing reduced-motion behavior remains covered.
9. **Permanent rebuild checks.** The canonical rating rebuild runs both audits before replacing browser runtime assets. A new integration test runs the actual pipeline twice in a disposable copy and confirms identical catalogs, statistics, membership and ratings after both runs.

No dependencies were added.

## Tests and actual results

**42/42 recorded local command groups pass, including 155 Python unittest cases.** Node assertions and browser journeys are additional to that case count; command groups are not counts of unique product features.

The matrix comprises 16 Python suites, 16 Node suites, two catalog audits, full Chromium/Firefox/WebKit journeys, a ten-manager convergence journey, a 200-cycle navigation soak, a before/after performance comparison and two focused browser reruns.

- [Commands, exit codes, timings and exact log paths](local-verification/results.json)
- [Final corrected/focused check records](local-verification/remaining-final-checks.json)
- [Ten-manager shared-result evidence](local-verification/sync-chromium-10.json)
- [Navigation soak samples](local-verification/navigation-soak.json)
- [Before/after frontend comparison](local-verification/reliability-performance.json)
- [External-check disposition](local-verification/external-checks.json)

Regression scenarios include concurrent and lost-response auction bids/rerolls, restart replay, stale/mismatched requests, receipt eviction, legacy public clients, transaction failure, corrupt database rows, unknown saved players, backup quota failure, exact recovery download contents, paused/completed refresh, hidden playback, exhausted drafts, keyboard focus, startup retry and storage warnings.

The full browser journeys and final focused reruns recorded zero unexpected console/network errors. Deliberately failed requests and expected unauthorized responses are tracked separately. Intermediate checks caught admin-store schema compatibility and WebKit opener-focus behavior; both were corrected and rerun successfully. The final matrix links the successful replacement results, while earlier diagnostic logs are retained.

The 200-cycle desktop soak lasted approximately seven minutes. DOM nodes remained at 6,580 and event listeners at 31 throughout the samples. Garbage-collected heap changed from 13.20 MB to 13.46 MB. The catalog and auction module were each fetched once. The before/after desktop sample recorded startup at 0.346/0.347 seconds and approximately 13.11/13.14 MB retained heap after ten navigation cycles. These measurements show bounded behavior in these runs, not proof of leak freedom or low-end-device performance.

## Scope and remaining limits

- Live PostgreSQL/outage and physical Android/iPhone checks were skipped at the user's instruction. Local PostgreSQL adapter tests use a mocked connection to verify decoding and failed-transaction handling; they are not represented as a real server outage test. The installed Docker engine failed to start; the startup attempt was stopped and no test containers were created.
- No production deployment, production outage test or human screen-reader certification was performed.
- Checkpoints and recovery storage are intentionally bounded. An abrupt process/OS crash or unavailable storage can lose recent viewing position. Committed room progress/results are separate from viewing position. Damaged records are preserved rather than repaired by inventing missing data.
- Roster audits establish consistency with supplied local evidence, not independent resolution of previously documented uncertain identities. Missing evidence remains unrated.
- Tests cannot prove every possible seed, timing order or future catalog change. No zero-bug guarantee is made.

## Check locally

Use Python 3.12+, Node 22+ and installed Playwright browsers. From the repository root:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\rahul\AppData\Local\ms-playwright'
python -B -X utf8 tools/verify_local.py
python -B -X utf8 tests/browser_flows.py --perf
```

The standard runner now includes the actual rebuild test, all three browser engines, ten managers and the navigation soak: 39 command groups. The optional performance run and two focused browser reruns bring the recorded matrix to 42. The runner uses disposable databases and disables external database/sign-in configuration. Firefox may need a normal local terminal when the Windows app sandbox prevents it from starting.

For focused checks:

```powershell
python -B -X utf8 tests/test_remaining_reliability.py
python -B -X utf8 tests/test_catalog_rebuild.py
python -B -X utf8 tests/browser_flows.py --reliability --accessibility --multiplayer --draft
python server.py
```

Open `http://localhost:3000/app/` for manual play. For an unreadable persisted room, keep its original database row and restore its known backup or matching catalog before restarting the server; other healthy rooms can continue loading.
