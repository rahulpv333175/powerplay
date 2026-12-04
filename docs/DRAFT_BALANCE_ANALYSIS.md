# Draft balance analysis

The current base dataset contains 3452 cards. Rating bands: 70–79: 902, 80–89: 610, 90+: 186, below 70: 1727, unrated: 27.

There are 166 draftable franchise-season packs. Every pack contains at least one 80+ card; 164 contain at least two. Punjab 2015 and 2016 each have one. `FRANCHISE_SEASON_RATING_AUDIT.csv` lists every eligible pack with its 80+/75+ counts and three strongest cards. Two single-card legacy-team entries for 2026 are not draftable packs and are not represented as complete squads.

The contribution floor rewards individual season batting evidence, independently of team results. It does not guarantee elite cards for every role, and it does not duplicate players. Available packs still depend on global player ownership, eligible batting positions, overseas limits, keeper coverage, and bowling coverage. Specialists with recorded bowling ratings now count as bowling options without the part-timer 60-ball requirement.

Regressions check all eligible packs and browser/server position parity for every card. The match engine and authoritative multiplayer path share the same positional penalty function. The supported 2–10-manager progression and ten-browser recovery suites exercise consistency; these are not a new Monte Carlo estimate of optimal draft strategies.
