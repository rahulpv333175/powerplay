"""Context-adjusted IPL run contribution, with validated shrinkage and recency."""
import bisect
import json
import math
from functools import lru_cache
from pathlib import Path
from build_rating_evidence import history

MODEL_VERSION='context-runs-v1'
RATING_METHOD='Context-adjusted runs above league expectation per delivery. Conditions: season, innings, phase, wickets lost and venue. Wicket run values learned from first-innings runs remaining. All performances in the preceding six seasons are included with validated recency weights; no best-season selection or player-specific overrides. Sample shrinkage is chosen on earlier seasons and evaluated on 2023–2026. One fixed specialist-reference percentile scale across 2008–2026. Season statistics stay separate. OVR is the named specialist discipline, or the stronger discipline for an all-rounder. No evidence means unrated.'

@lru_cache(maxsize=1)
def load_evidence():
    return json.loads((Path(__file__).parent/'data/rating-evidence.json').read_text(encoding='utf8'))


def grade(value, reference):
    """Fixed display scale; percentiles compare contribution, not raw seasonal totals."""
    if value is None:return None
    percentile=(bisect.bisect_left(reference,value)+bisect.bisect_right(reference,value))/(2*len(reference))
    anchors=[(0,35),(.01,45),(.1,60),(.25,70),(.5,78),(.75,85),(.9,90),(.95,94),(.99,97),(1,99)]
    for (lo,a),(hi,b) in zip(anchors,anchors[1:]):
        if percentile<=hi:return round(a+(b-a)*(percentile-lo)/(hi-lo))
    return 99


def rate_player(evidence,pid,year,role):
    records=evidence['records'];result={};impacts={};intervals={};confidence={};samples={}
    for discipline,field in [('bat','bat'),('bowl','bowl')]:
        model=evidence['model'][discipline]
        mean,n=history(records,pid,year,discipline,model['decay'],model['prior'])
        samples[field]=n;result[field]=grade(mean,model['reference'])
        confidence[field]=round(n/(n+model['prior']),4) if n else 0
        impacts[field]=round(100*mean,4) if mean is not None else None
        if mean is not None:
            # Approximate normal posterior interval; a precision indicator, not a guarantee.
            sd=math.sqrt(model['deliveryVariance']/(n+model['prior']))
            intervals[field]=[grade(mean-1.645*sd,model['reference']),grade(mean+1.645*sd,model['reference'])]
        else:intervals[field]=None
    result['overall']=result['bat'] if role=='batter' else result['bowl'] if role=='bowler' else max((v for v in result.values() if v is not None),default=None)
    reliability=confidence['bat'] if role=='batter' else confidence['bowl'] if role=='bowler' else max(confidence.values())
    years=[y for y in range(year-5,year+1) if f'{pid}:{y}' in records]
    result.update(ratingBalls=round(samples['bat']),ratingBowlBalls=round(samples['bowl']),ratingProvisional=reliability<.5,
                  ratingScope='context adjusted IPL ability',ratingSeason=year,ratingModel=MODEL_VERSION,ratingSource='Cricsheet archive',
                  ratingYears=years,ratingImpact=impacts,ratingInterval=intervals,ratingConfidence=confidence)
    return result
