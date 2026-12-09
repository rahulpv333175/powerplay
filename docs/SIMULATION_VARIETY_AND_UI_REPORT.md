# Simulation variety and simple UI polish

Implemented locally on 9 December 2026. No deployment was performed.

## Simulation improvements

New seasons use engine version 2. Match-day form follows a centered triangular distribution from 0.70 to 1.30 instead of the old 0.97 to 1.03. Ordinary days remain most common. The distribution is identical for all ratings: there is no hidden low-rating bonus or guaranteed upset. Batting form affects scoring and survival; bowling form affects economy and wicket-taking. Each player's batting/bowling form remains consistent through that match, including Super Overs.

Existing phase strengths, player matchups, pitch, venue, captain plans, positional penalties and chemistry still apply. A version-2-only scoring normalization preserves the existing archive calibration thresholds. No player ratings or catalog records were changed.

### Controlled comparison

Fixed synthetic lineups isolate skill and match-day variation. These are benchmark results, not promised win rates for real teams.

| Measure | Previous engine | Updated engine |
| --- | ---: | ---: |
| Weaker team wins, 1,000 matches | 39 (3.9%) | 88 (8.8%) |
| Lower-rated opener average, 2,000 innings | 26.06 | 26.47 |
| Higher-rated opener average, 2,000 innings | 36.62 | 37.23 |
| Lower-rated opener fifty rate | 15.85% | 16.35% |
| Lower-rated bowler three-wicket rate, 2,000 innings | 4.70% | 5.45% |

Stronger players still outperform weaker ones over many matches. The small individual milestone differences should not be treated as statistically established improvements; the main demonstrated difference is the controlled team upset rate. Wider variation also permits stronger players to have exceptional games.

Across 164 archived fixtures and 820 simulated matches, first-innings mean is 196.81 (archive 193.46), wickets 6.44 (archive 6.26), and chase wins 52.56% (archive 51.83%). All existing calibration gates pass without relaxing their thresholds. The upper tail is broader: simulated 90th percentile 252 versus archive 235; this remains within the existing 20-run tolerance.

Evidence: [controlled results](local-verification/simulation-variety.json), [before calibration](local-verification/simulation-variety-before.json), [after calibration](local-verification/simulation-variety-after.json).

## Saved-season compatibility checks

New solo drafts, auction tournaments and multiplayer seasons select version 2. Existing untagged seasons retain version 1. Saved engine versions are validated, and a restore cannot silently switch engines. Match explanations use the same engine as their original result.

Six complete legacy replay hashes match the pre-change engine exactly. Tests cover old/new season restoration, browser/server parity for both versions, invalid version rejection, catalog immutability, and multiplayer database restart with committed scorecards preserved. Existing seasons intentionally retain the old behavior until a new season is started.

## UI changes and checks

The auction entry is the clear main action; Play with Friends uses secondary styling. Mobile entry occupies its own row with a minimum 44px target. Existing secondary actions stay accessible. Technical player-pool information is available under an expandable About the player pool note. No new gameplay settings, dashboards, animations or dependencies were added.

Browser coverage includes the disclosure, auction entry, no horizontal overflow at 320/390/1280px, solo auction/tournament/career, saved edits, disabled controls, keyboard/startup behavior and multiplayer flows. Screenshots were visually inspected at desktop and mobile widths.

## Local regression checks

41/41 regression groups pass: 159 Python test cases, 18 Node suites, two data audits, three browser groups, and a 10-manager Chromium synchronization run. Chromium ran the full browser suite; Firefox and WebKit ran the affected solo, multiplayer, saved-edit, controls, accessibility and layout journeys. All three reported zero unexpected console/network errors. The first visual assertion incorrectly compared a button with the viewport instead of its padded container; that test was corrected before browser rechecks. No product fix was needed for that assertion.

[Core results](local-verification/simulation-ui-results.json) · [Browser rechecks](local-verification/simulation-ui-browser-rechecks.json).

## Scope and remaining limits

No live PostgreSQL outage test or physical-device test, as previously requested. The prior 200-cycle navigation soak was not repeated for this small UI/engine change. Local automated tests reduce regression risk; they cannot establish that no bugs exist. Real-world balance should continue to be monitored as players use the new engine.
