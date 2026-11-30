"""Reliable, cricket-grounded IPL OVR rating model (powerplay-ovr-v3)."""
import json
import math
from functools import lru_cache
from pathlib import Path

MODEL_VERSION = "powerplay-ovr-v3"
RATING_METHOD = (
    "Multi-season recency-weighted IPL performance model combining batting average, strike rate, "
    "and run volume for batters; economy, bowling strike rate, and wicket volume for bowlers; "
    "and dual-discipline synergy for all-rounders. Uses up to 5 seasons ending at the card year "
    "with sample-size stabilization and zero future data leakage."
)

RECENCY_WEIGHTS = {0: 1.0, 1: 0.65, 2: 0.42, 3: 0.26, 4: 0.15}


@lru_cache(maxsize=1)
def load_evidence():
    base = Path(__file__).parent / "data"
    stats = json.loads((base / "cricsheet-card-stats.json").read_text(encoding="utf8"))
    # Keep archiveSha256 and version compatible with audit/tests.
    ev_path = base / "rating-evidence.json"
    ev = json.loads(ev_path.read_text(encoding="utf8")) if ev_path.exists() else {}
    return {
        "version": MODEL_VERSION,
        "archiveSha256": stats.get("archiveSha256", ev.get("archiveSha256")),
        "seasons": stats["seasons"],
        "model": ev.get("model", {}),
        "records": ev.get("records", {}),
    }


def _clamp(val, lo=45, hi=98):
    return max(lo, min(hi, round(val)))


def _score_batting(seasons_map, pid, year):
    w_runs = w_balls = w_outs = w_mat = w_sum = 0.0
    raw_balls = 0
    years_used = []
    for delta, w in RECENCY_WEIGHTS.items():
        y = year - delta
        r = seasons_map.get(f"{pid}:{y}")
        if not r or r.get("balls", 0) <= 0:
            continue
        years_used.append(y)
        raw_balls += r["balls"]
        w_runs += w * r.get("runs", 0)
        w_balls += w * r.get("balls", 0)
        w_outs += w * r.get("outs", 0)
        w_mat += w * max(1, r.get("mat", 0) or r.get("bat_inn", 0) or 1)
        w_sum += w

    if w_balls <= 0:
        return None, 0, None, 0.0, years_used

    # Shrink rates gently for tiny samples so cameos stay realistic.
    sr = 100.0 * (w_runs + 60 * 1.32) / (w_balls + 60)
    avg = (w_runs + 4 * 25.0) / (w_outs + 4)
    runs_per_season_eq = w_runs / max(1.0, w_sum)

    avg_pts = min(22.0, max(-8.0, (avg - 19.0) * 0.56))
    sr_pts = min(20.0, max(-8.0, (sr - 116.0) * 0.34))
    vol_pts = min(14.0, runs_per_season_eq / 46.0)

    raw_score = 56.0 + avg_pts + sr_pts + vol_pts
    # Stabilize very small career samples (<120 weighted balls) toward 68.
    reliability = w_balls / (w_balls + 55.0)
    score = 68.0 + reliability * (raw_score - 68.0)

    # Allow 99 only for truly historic high-volume seasons.
    cap = 99 if (runs_per_season_eq >= 650 and sr >= 165 and score >= 97.5) else 98
    grade_val = _clamp(score, 45, cap)
    spread = max(1, round(6.5 * (1.0 - reliability) + 1.5))
    interval = [max(45, grade_val - spread), min(cap, grade_val + spread)]
    return grade_val, round(raw_balls), interval, round(reliability, 4), sorted(years_used)


def _score_bowling(seasons_map, pid, year):
    w_balls = w_conc = w_wkts = w_sum = 0.0
    raw_balls = 0
    years_used = []
    for delta, w in RECENCY_WEIGHTS.items():
        y = year - delta
        r = seasons_map.get(f"{pid}:{y}")
        if not r or r.get("bowl_balls", 0) <= 0:
            continue
        years_used.append(y)
        raw_balls += r["bowl_balls"]
        w_balls += w * r["bowl_balls"]
        w_conc += w * r.get("conceded", 0)
        w_wkts += w * r.get("wkts", 0)
        w_sum += w

    if w_balls <= 0:
        return None, 0, None, 0.0, years_used

    econ = 6.0 * (w_conc + 55 * (8.6 / 6.0)) / (w_balls + 55)
    bsr = (w_balls + 55) / (w_wkts + 2.5)
    wkts_per_season_eq = w_wkts / max(1.0, w_sum)

    econ_pts = min(25.0, max(-10.0, (9.6 - econ) * 8.5))
    bsr_pts = min(19.0, max(-6.0, (24.5 - bsr) * 1.45))
    vol_pts = min(16.0, wkts_per_season_eq * 0.72)

    raw_score = 64.0 + econ_pts + bsr_pts + vol_pts
    reliability = w_balls / (w_balls + 55.0)
    score = 68.0 + reliability * (raw_score - 68.0)

    cap = 99 if (wkts_per_season_eq >= 26 and econ <= 7.8 and score >= 97.5) else 98
    grade_val = _clamp(score, 45, cap)
    spread = max(1, round(6.5 * (1.0 - reliability) + 1.5))
    interval = [max(45, grade_val - spread), min(cap, grade_val + spread)]
    return grade_val, round(raw_balls), interval, round(reliability, 4), sorted(years_used)


def rate_player(evidence, pid, year, role):
    seasons_map = evidence["seasons"]
    bat_val, bat_n, bat_int, bat_conf, bat_yrs = _score_batting(seasons_map, pid, year)
    bowl_val, bowl_n, bowl_int, bowl_conf, bowl_yrs = _score_bowling(seasons_map, pid, year)

    if role == "batter":
        overall = bat_val
    elif role == "bowler":
        overall = bowl_val
    else:
        if bat_val is not None and bowl_val is not None:
            overall = min(98, max(bat_val, bowl_val) + round(max(0, min(bat_val, bowl_val) - 66) * 0.25))
        else:
            overall = bat_val if bat_val is not None else bowl_val

    reliability = bat_conf if role == "batter" else bowl_conf if role == "bowler" else max(bat_conf, bowl_conf)
    years = sorted(set(bat_yrs) | set(bowl_yrs))
    return {
        "bat": bat_val,
        "bowl": bowl_val,
        "overall": overall,
        "ratingBalls": bat_n,
        "ratingBowlBalls": bowl_n,
        "ratingProvisional": reliability < 0.5,
        "ratingScope": "multi-season IPL performance",
        "ratingSeason": year,
        "ratingModel": MODEL_VERSION,
        "ratingSource": "Cricsheet archive",
        "ratingYears": years,
        "ratingImpact": {"bat": bat_val, "bowl": bowl_val},
        "ratingInterval": {"bat": bat_int, "bowl": bowl_int},
        "ratingConfidence": {"bat": bat_conf, "bowl": bowl_conf},
    }
