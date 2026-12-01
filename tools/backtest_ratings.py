"""Walk-forward historical backtesting for powerplay-ovr-v4 without future-data leakage."""
import json
import math
from pathlib import Path
from rating_model import load_evidence, rate_player, MODEL_VERSION


def _rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    for r, idx in enumerate(order):
        ranks[idx] = float(r)
    return ranks


def spearman(xs, ys):
    if len(xs) < 3:
        return 0.0
    rx, ry = _rank(xs), _rank(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return round(num / den, 4) if den > 0 else 0.0


def main():
    ev = load_evidence()
    records = ev["records"]
    seasons = ev["seasons"]

    v4_preds, career_preds, recent_preds, actuals = [], [], [], []
    confs = []

    for key, rec in records.items():
        pid, y_str = key.split(":")
        year = int(y_str)
        if year < 2012 or year > 2025:
            continue
        bat_n = rec.get("batN", 0)
        bowl_n = rec.get("bowlN", 0)
        if bat_n < 60 and bowl_n < 60:
            continue

        role = "batter" if bat_n >= bowl_n else "bowler"
        actual_imp = (rec["batSum"] / bat_n) if role == "batter" else (rec["bowlSum"] / bowl_n)

        # Predict using <= year - 1 only (zero future leakage, auction context)
        rated = rate_player(ev, pid, year - 1, role, context="auction")
        if rated["overall"] is None:
            continue

        # Career baseline (unweighted <= year - 1)
        c_sum = c_n = 0.0
        for y in range(2008, year):
            r = records.get(f"{pid}:{y}")
            if r:
                n = r.get("batN", 0) if role == "batter" else r.get("bowlN", 0)
                s = r.get("batSum", 0.0) if role == "batter" else r.get("bowlSum", 0.0)
                c_sum += s
                c_n += n
        if c_n <= 0:
            continue
        career_imp = c_sum / c_n

        # Recent-year-only baseline (year - 1)
        r_prev = records.get(f"{pid}:{year - 1}", {})
        rn = r_prev.get("batN", 0) if role == "batter" else r_prev.get("bowlN", 0)
        rs = r_prev.get("batSum", 0.0) if role == "batter" else r_prev.get("bowlSum", 0.0)
        recent_imp = (rs / rn) if rn > 0 else career_imp

        v4_preds.append(rated["overall"])
        career_preds.append(career_imp)
        recent_preds.append(recent_imp)
        actuals.append(actual_imp)
        confs.append(rated["ratingConfidence"])

    hi_idx = [i for i, c in enumerate(confs) if c >= 0.7]
    lo_idx = [i for i, c in enumerate(confs) if c < 0.7]

    report = {
        "model": MODEL_VERSION,
        "samples": len(actuals),
        "spearman": {
            "v4": spearman(v4_preds, actuals),
            "careerBaseline": spearman(career_preds, actuals),
            "recentBaseline": spearman(recent_preds, actuals),
        },
        "confidenceCalibration": {
            "highConfSamples": len(hi_idx),
            "lowConfSamples": len(lo_idx),
            "highConfSpearman": spearman([v4_preds[i] for i in hi_idx], [actuals[i] for i in hi_idx]),
            "lowConfSpearman": spearman([v4_preds[i] for i in lo_idx], [actuals[i] for i in lo_idx]),
        },
    }
    Path("tools/data/rating-validation.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
