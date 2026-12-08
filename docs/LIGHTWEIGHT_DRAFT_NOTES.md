# Simple large drafts and lighter startup

Updated 8 December 2026. The interface still shows one draft pack at a time. No extra pack-choice screen or undrafted-player swap flow has been added.

## Large draft behavior

For full-league rooms with six or more managers, the server prefers packs containing several legal 75+ choices when those exist. It selects from the strongest comparable offers, and can revisit a previously seen pack if it still contains undrafted players. The immediately preceding pack is avoided when alternatives exist. During the final four selections, missing keeper/bowling roles take priority. The existing domestic/overseas limits, positional eligibility, and unique-player-across-seasons rule still apply.

An obsolete offer with no legal choices is refreshed without using a reroll or extending the turn deadline. Smaller rooms retain their existing dealing behavior. The two-minute automatic-pick failsafe remains unchanged. No player strength is invented when the remaining legal pool is genuinely weak.

## Browser and server changes

- `sim/runtime-data.json` is a derived browser catalog. Repeated rating descriptions/provenance are stored once; the loader shares those strings while retaining the existing card interface. Full canonical data remains in `sim/data.json` for auditing/server simulation. Tests compare every historical and modern field after expansion.
- Shared modern player cards and official squad references are available without opening the auction. The auction controller/module loads on demand. Loading, cancellation, failure/retry, module reuse, admin-modified cards, and saved franchise-season restoration have explicit checks.
- The fixed 2.1-second startup wait is removed. Initialization still waits for required data before enabling controls.
- Match panels keep their DOM when content is unchanged. Every real delivery still refreshes its ball effect, including consecutive identical boundaries; paused/completed redraws do not replay those effects.
- Static gzip responses use precompressed disk sidecars under ignored `.data/static-gzip/`. Source changes invalidate stale sidecars, with on-demand compression as a safe fallback. ETags allow `304` responses for unchanged assets. Static responses still revalidate; API responses remain `no-store`.

Run `python tools/build_runtime_assets.py` after editing canonical data. It also runs automatically on server startup and after `python tools/rate_cricsheet.py`. Generated files are written atomically so concurrent readers do not receive partial JSON/gzip bytes. No new dependency or frontend framework is required.

## Measurements and verification

See [local measurements](lightweight-performance.json) for before/after observations. These are desktop Chromium samples, not physical-phone RAM limits or a benchmark across devices. Removing the fixed splash wait accounts for much of the readiness improvement. Transfer sizes include fonts and logos; the principal catalog improvement is less data to decode/parse and less eager module work.

Checks cover compact/full data parity, runtime rating overrides, conditional caching and invalidation, large-room role-aware offers, free replacement of dead offers, complete ten-manager unique/valid drafts, loading failure/cancellation, saved games, playback, and multiplayer progress. The tests also retain the previous admin, timer, auction, profile, mobile, and season checks.


Final checks passed: 96 Python tests, 13 JavaScript suites, the 3,859-card rating audit, complete Chromium journeys, WebKit solo/multiplayer plus focused loading/timer/layout checks, and Firefox focused loading/timer checks. Ten concurrent browsers completed 74 matches with identical final scores, standings, and champion and no unexpected errors. Deliberate network failures used to test retry/recovery are tracked separately.

A WebKit check exposed an ambiguous test locator because both the home page and navigation contain a Multiplayer button. The test now selects its intended entry button; the affected host-removal/mobile-layout checks passed on rerun. Firefox reports a deliberately injected module failure differently from Chromium, so only the exact request marked by that test is treated as expected; other network errors remain failures.

The subsequent team-season balance update and expanded verification are recorded in [Team balance verification](TEAM_BALANCE_VERIFICATION.md).
