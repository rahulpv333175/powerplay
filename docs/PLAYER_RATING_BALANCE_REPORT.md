# Player rating balance report

## Finding

The update uses `powerplay-ovr-v6`, based on the existing v5 model with a retrospective batting contribution floor. It derives season-aware batting and bowling contribution from Cricsheet ball-by-ball evidence, shrinks sparse samples toward league expectations, maps disciplines to a bounded display scale, and records uncertainty/provenance. Do not inflate ratings globally to solve draft depth.

The held-out validation has 1,536 samples. The separate predictive evaluation remains at Spearman correlation 0.1474, 0.1444 for the career baseline, and 0.1152 for the recent-season baseline. High-confidence samples score 0.199; low-confidence samples score 0.0102. This is a modest ranking signal, not a precise forecast. Full data and methodology are in `docs/rating-model.md` and `tools/data/rating-validation.json`.

The current audit checks both base and 2026 cards against the rating model and archived season statistics, cross-mode identity consistency, rating bounds, and evidence years. `tools/audit_ratings.py` passed in the local baseline. The retrospective batting contribution floor described below is the rating change in this update.

## Comparison file

`PLAYER_RATING_COMPARISON.csv` compares the eight archived v3 benchmark examples with their current card values. The repository does not retain a complete v3 card export, so that sample must not be read as a whole-pool before/after estimate. Current complete model validation is the stronger evidence source.


## Final local batting balance adjustment

Historical batting cards (season evaluation context only) now have a transparent contribution floor when the target season has at least 150 runs and 100 balls. The floor rewards batting average above 20 (up to 12 points) and strike rate relative to that year's league scoring rate (up to 5 points), starting at 70 and capped at 87. Existing stronger ratings remain intact. This is a gameplay calibration choice, not a newly fitted predictive model. It never uses team wins, franchise identity or future seasons. No good card is invented for a team without sufficient evidence.

KKR 2009 examples: Brad Hodge 78 → 80; Morne van Wyk 77 → 86. Rating audit covers all 3,859 base and modern cards, including mirrored auction pool and retention entries. Calibration after the adjustment: 820 matches, mean first innings 197.02 versus archive 193.46; chase win rate 49.76% versus archive 51.83%. All existing calibration gates pass. Predictive superiority of this floor over the previous rating model has not been established.
