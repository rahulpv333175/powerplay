"""Powerplay Player Rating Engine (powerplay-ovr-v7).

Role-aware, era-aware, context-adjusted IPL rating engine with separate
evaluation contexts for historical season cards (season-first) and pre-auction
ability (recency-weighted form), using Cricsheet ball-by-ball evidence.
"""
import bisect
import json
import math
from functools import lru_cache
from pathlib import Path

MODEL_VERSION = "powerplay-ovr-v7"
RATING_METHOD = (
    "Era-normalized, context-adjusted ball-by-ball expected-impact model blended "
    "with Bayesian-shrunk role-specific rates. Historical cards prioritize the target "
    "season (85%+ when volume >= 100 balls) while auction ratings use multi-season "
    "recency decay (50/25/15/6/4) with zero future-data leakage. Sustained target-season batting output receives a gameplay contribution floor, capped at 87 before monotonic batting-scale calibration (up to 5 points)."
)

AUCTION_RECENCY_WEIGHTS = {0: 0.50, 1: 0.25, 2: 0.15, 3: 0.06, 4: 0.04}


@lru_cache(maxsize=1)
def load_evidence():
    base = Path(__file__).parent / "data"
    stats = json.loads((base / "cricsheet-card-stats.json").read_text(encoding="utf8"))
    ev_path = base / "rating-evidence.json"
    ev = json.loads(ev_path.read_text(encoding="utf8")) if ev_path.exists() else {}
    seasons = stats["seasons"]

    # Compute era-specific league baselines per season (runs/ball and econ)
    era = {}
    by_year = {}
    for k, r in seasons.items():
        y = int(k.split(":")[1])
        agg = by_year.setdefault(y, [0, 0, 0, 0])
        agg[0] += r.get("runs", 0)
        agg[1] += r.get("balls", 0)
        agg[2] += r.get("conceded", 0)
        agg[3] += r.get("bowl_balls", 0)
    for y, (runs, balls, conc, bballs) in by_year.items():
        era[y] = {
            "sr": 100.0 * runs / max(1, balls),
            "econ": 6.0 * conc / max(1, bballs),
        }

    return {
        "version": MODEL_VERSION,
        "archiveSha256": stats.get("archiveSha256", ev.get("archiveSha256")),
        "seasons": seasons,
        "era": era,
        "model": ev.get("model", {}),
        "records": ev.get("records", {}),
    }


def _clamp(val, lo=40, hi=99):
    if not math.isfinite(val):
        return lo
    return max(lo, min(hi, int(round(val))))


def _percentile_score(value, reference):
    """Map context-adjusted impact to [42, 99] via empirical reference CDF."""
    if not reference:
        return 68.0
    idx = bisect.bisect_left(reference, value)
    pct = idx / len(reference)
    # Smooth convex tail so top-1% seasons reach 97-99 naturally
    tail = (pct ** 1.35) if pct > 0.5 else pct
    return 44.0 + 55.0 * (0.65 * pct + 0.35 * tail)


def _season_weights(seasons_map, pid, year, ball_field, context):
    if context == "auction":
        return AUCTION_RECENCY_WEIGHTS
    cur = seasons_map.get(f"{pid}:{year}", {})
    cur_balls = cur.get(ball_field, 0)
    if cur_balls >= 180:
        return {0: 0.90, 1: 0.07, 2: 0.03}
    if cur_balls >= 80:
        return {0: 0.80, 1: 0.14, 2: 0.06}
    return {0: 0.55, 1: 0.25, 2: 0.12, 3: 0.08}


def _score_batting(evidence, pid, year, context="season"):
    seasons_map = evidence["seasons"]
    records_map = evidence.get("records", {})
    era_map = evidence.get("era", {})
    model_bat = evidence.get("model", {}).get("bat", {})
    weights = _season_weights(seasons_map, pid, year, "balls", context)

    w_runs = w_balls = w_outs = w_bounds = w_imp = w_imp_n = w_sum = w_era_sr = 0.0
    raw_balls = 0
    years_used = []

    for delta, w in weights.items():
        y = year - delta
        key = f"{pid}:{y}"
        r = seasons_map.get(key)
        if not r or r.get("balls", 0) <= 0:
            continue
        years_used.append(y)
        balls = r["balls"]
        raw_balls += balls
        w_runs += w * r.get("runs", 0)
        w_balls += w * balls
        w_outs += w * r.get("outs", 0)
        w_bounds += w * (r.get("fours", 0) + r.get("sixes", 0))
        w_era_sr += w * balls * era_map.get(y, {}).get("sr", 132.0)
        w_sum += w

        rec = records_map.get(key)
        if rec and rec.get("batN", 0) > 0:
            w_imp += w * rec.get("batSum", 0.0)
            w_imp_n += w * rec["batN"]

    if w_balls <= 0:
        return None, 0, None, 0.0, years_used, 0.0

    era_sr = w_era_sr / w_balls
    sr = 100.0 * (w_runs + 45.0 * (era_sr / 100.0)) / (w_balls + 45.0)
    avg = (w_runs + 3.0 * 24.0) / (w_outs + 3.0)
    bound_pct = 100.0 * (w_bounds + 45.0 * 0.16) / (w_balls + 45.0)
    runs_per_season_eq = w_runs / max(0.25, w_sum)

    # Era-relative strike rate + average + boundary + volume
    avg_pts = min(22.0, max(-10.0, (avg - 21.0) * 0.45))
    sr_pts = min(20.0, max(-10.0, (sr - era_sr + 10.0) * 0.34))
    bound_pts = min(8.0, max(-4.0, (bound_pct - 15.0) * 0.45))
    vol_pts = min(14.0, runs_per_season_eq / 58.0)
    stat_score = 57.0 + avg_pts + sr_pts + bound_pts + vol_pts

    if w_imp_n > 0:
        shrunk_imp = w_imp / (w_imp_n + 90.0)
        imp_score = _percentile_score(shrunk_imp, model_bat.get("reference", []))
        raw_score = 0.50 * imp_score + 0.50 * stat_score
    else:
        shrunk_imp = 0.0
        raw_score = stat_score

    # Peak-season excellence bonus for truly historic volume + efficiency
    if runs_per_season_eq >= 700 and avg >= 45 and sr >= era_sr + 10:
        raw_score += min(5.5, (runs_per_season_eq - 700) / 70.0 + (avg - 45) / 15.0)

    reliability = w_balls / (w_balls + 50.0)
    score = 66.0 + reliability * (raw_score - 66.0)

    # Reward sustained individual batting output even in a losing franchise.
    # This uses only the target season and never team wins or player reputation.
    current = seasons_map.get(f"{pid}:{year}", {})
    runs, balls, outs = current.get("runs", 0), current.get("balls", 0), current.get("outs", 0)
    if context == "season" and runs >= 150 and balls >= 100:
        season_avg = runs / max(1, outs)
        relative_sr = (100 * runs / balls) / max(1, era_map.get(year, {}).get("sr", 132))
        contribution = 70 + min(12, max(0, season_avg - 20) * 0.4) + min(5, max(0, relative_sr - 0.9) * 20)
        score = max(score, min(87, contribution))

    # Match the batting upper tail to bowling without changing performance ordering.
    score += min(5.0, max(0.0, (score - 65.0) * 0.2))

    grade_val = _clamp(score, 40, 99)
    spread = max(1, round(7.0 * (1.0 - reliability) + 1.5))
    interval = [max(40, grade_val - spread), min(99, grade_val + spread)]
    return grade_val, round(raw_balls), interval, round(reliability, 4), sorted(years_used), round(shrunk_imp, 4)


def _score_bowling(evidence, pid, year, context="season"):
    seasons_map = evidence["seasons"]
    records_map = evidence.get("records", {})
    era_map = evidence.get("era", {})
    model_bowl = evidence.get("model", {}).get("bowl", {})
    weights = _season_weights(seasons_map, pid, year, "bowl_balls", context)

    w_balls = w_conc = w_wkts = w_imp = w_imp_n = w_sum = w_era_econ = 0.0
    raw_balls = 0
    years_used = []

    for delta, w in weights.items():
        y = year - delta
        key = f"{pid}:{y}"
        r = seasons_map.get(key)
        if not r or r.get("bowl_balls", 0) <= 0:
            continue
        years_used.append(y)
        balls = r["bowl_balls"]
        raw_balls += balls
        w_balls += w * balls
        w_conc += w * r.get("conceded", 0)
        w_wkts += w * r.get("wkts", 0)
        w_era_econ += w * balls * era_map.get(y, {}).get("econ", 8.2)
        w_sum += w

        rec = records_map.get(key)
        if rec and rec.get("bowlN", 0) > 0:
            w_imp += w * rec.get("bowlSum", 0.0)
            w_imp_n += w * rec["bowlN"]

    if w_balls <= 0:
        return None, 0, None, 0.0, years_used, 0.0

    era_econ = w_era_econ / w_balls
    econ = 6.0 * (w_conc + 45.0 * (era_econ / 6.0)) / (w_balls + 45.0)
    bsr = (w_balls + 45.0) / (w_wkts + 2.2)
    wkts_per_season_eq = w_wkts / max(0.25, w_sum)

    econ_pts = min(22.0, max(-10.0, (era_econ + 0.8 - econ) * 8.0))
    bsr_pts = min(18.0, max(-6.0, (23.0 - bsr) * 1.40))
    vol_pts = min(15.0, wkts_per_season_eq * 0.62)
    stat_score = 62.0 + econ_pts + bsr_pts + vol_pts

    if w_imp_n > 0:
        shrunk_imp = w_imp / (w_imp_n + 90.0)
        imp_score = _percentile_score(shrunk_imp, model_bowl.get("reference", []))
        raw_score = 0.50 * imp_score + 0.50 * stat_score
    else:
        shrunk_imp = 0.0
        raw_score = stat_score

    if wkts_per_season_eq >= 24 and econ <= era_econ - 0.5:
        raw_score += min(4.0, (wkts_per_season_eq - 24) * 0.35 + (era_econ - econ))

    reliability = w_balls / (w_balls + 50.0)
    score = 66.0 + reliability * (raw_score - 66.0)

    grade_val = _clamp(score, 40, 99)
    spread = max(1, round(7.0 * (1.0 - reliability) + 1.5))
    interval = [max(40, grade_val - spread), min(99, grade_val + spread)]
    return grade_val, round(raw_balls), interval, round(reliability, 4), sorted(years_used), round(shrunk_imp, 4)


def rate_player(evidence, pid, year, role, context="season"):
    bat_val, bat_n, bat_int, bat_conf, bat_yrs, bat_imp = _score_batting(evidence, pid, year, context)
    bowl_val, bowl_n, bowl_int, bowl_conf, bowl_yrs, bowl_imp = _score_bowling(evidence, pid, year, context)

    years = sorted(set(bat_yrs) | set(bowl_yrs))

    if role == "bowler":
        overall = bowl_val if bowl_val is not None else bat_val
        conf = bowl_conf if bowl_val is not None else bat_conf
        impact = bowl_imp if bowl_val is not None else bat_imp
    elif role == "all-rounder":
        if bat_val is not None and bowl_val is not None:
            hi, lo = max(bat_val, bowl_val), min(bat_val, bowl_val)
            # Genuine dual-discipline bonus when both disciplines have >= 60 balls & lo >= 70
            bonus = min(5.0, (lo - 68) * 0.22) if (bat_n >= 60 and bowl_n >= 60 and lo >= 70) else 0.0
            overall = _clamp(hi + bonus, 40, 99)
            conf = round(0.6 * max(bat_conf, bowl_conf) + 0.4 * min(bat_conf, bowl_conf), 4)
            impact = round(0.5 * (bat_imp + bowl_imp), 4)
        else:
            overall = bat_val if bat_val is not None else bowl_val
            conf = bat_conf if bat_val is not None else bowl_conf
            impact = bat_imp if bat_val is not None else bowl_imp
    else:
        overall = bat_val if bat_val is not None else bowl_val
        conf = bat_conf if bat_val is not None else bowl_conf
        impact = bat_imp if bat_val is not None else bowl_imp

    provisional = overall is None or (bat_n + bowl_n) < 60
    return {
        "bat": bat_val,
        "bowl": bowl_val,
        "overall": overall,
        "ratingMethod": RATING_METHOD,
        "ratingVersion": MODEL_VERSION,
        "ratingSource": "Cricsheet IPL ball-by-ball archive",
        "ratingScope": "multi-season IPL performance" if context == "auction" else "season-first IPL performance",
        "ratingArchiveSha256": evidence.get("archiveSha256"),
        "ratingSeason": year,
        "ratingYears": years,
        "ratingProvisional": provisional,
        "ratingConfidence": round(conf, 4),
        "ratingImpact": impact,
        "ratingInterval": {"bat": bat_int, "bowl": bowl_int},
    }
