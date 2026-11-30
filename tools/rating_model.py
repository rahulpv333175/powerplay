"""Transparent season-performance ratings, using only supplied Cricsheet totals."""
import math

def reference(records):
    batting=[r for r in records if r['balls']>=120]
    bowling=[r for r in records if r['bowl_balls']>=60]
    def total(group,key):return sum(r[key] for r in group)
    def percentile(group,key):
        values=sorted(r[key] for r in group)
        return max(1,values[int((len(values)-1)*.75)]) if values else 1
    return dict(average=total(batting,'runs')/max(1,total(batting,'outs')),strikeRate=100*total(batting,'runs')/max(1,total(batting,'balls')),runs=percentile(batting,'runs'),economy=6*total(bowling,'conceded')/max(1,total(bowling,'bowl_balls')),bowlingStrikeRate=total(bowling,'bowl_balls')/max(1,total(bowling,'wkts')),wickets=percentile(bowling,'wkts'))

def rate(record,baseline,role):
    r=record
    def grade(score,balls,full_sample):
        confidence=min(1,balls/full_sample)
        ceiling=60+39*confidence
        return round(max(35,min(99,ceiling,75+55*math.log(max(.1,score)))))
    bat=bowl=None;bat_score=bowl_score=None
    if r['balls']:
        average=(r['runs']+3*baseline['average'])/(r['outs']+3)
        sr=100*(r['runs']+.6*baseline['strikeRate'])/(r['balls']+60)
        bat_score=.45*average/max(1,baseline['average'])+.35*sr/max(1,baseline['strikeRate'])+.2*min(2,r['runs']/baseline['runs'])
        bat=grade(bat_score,r['balls'],300)
    if r['bowl_balls']:
        economy=6*(r['conceded']+10*baseline['economy'])/(r['bowl_balls']+60)
        strike=(r['bowl_balls']+60)/(r['wkts']+60/max(1,baseline['bowlingStrikeRate']))
        bowl_score=.4*baseline['economy']/max(.1,economy)+.35*baseline['bowlingStrikeRate']/strike+.25*min(2,r['wkts']/baseline['wickets'])
        bowl=grade(bowl_score,r['bowl_balls'],180)
    overall=bat if role=='batter' else bowl if role=='bowler' else max((x for x in (bat,bowl) if x is not None),default=None)
    return dict(bat=bat,bowl=bowl,overall=overall,ratingSource='Cricsheet archive',ratingScope='season',ratingBalls=r['balls'],ratingBowlBalls=r['bowl_balls'],ratingProvisional=(r['bowl_balls']<180 if role=='bowler' else r['balls']<300 if role=='batter' else (r['balls']<300 and r['bowl_balls']<180)))


def ability_season(record, baseline):
    """Game ability scale: regular IPL standard is 80; elite is 90–99."""
    r=record
    def grade(score, balls, full):
        raw=80+85*math.log(max(.1,score))
        # Preserve separation among elite performances instead of clipping them all to 99.
        if raw>90:raw=90+9*(1-math.exp(-(raw-90)/12))
        return round(max(35,min(99,60+39*min(1,balls/full),raw)))
    bat=bowl=None
    if r['balls']:
        average=(r['runs']+3*baseline['average'])/(r['outs']+3)
        strike=100*(r['runs']+.6*baseline['strikeRate'])/(r['balls']+60)
        score=.45*average/baseline['average']+.4*strike/baseline['strikeRate']+.15*min(2,r['runs']/baseline['runs'])
        bat=grade(score,r['balls'],300)
    if r['bowl_balls']:
        economy=6*(r['conceded']+10*baseline['economy'])/(r['bowl_balls']+60)
        strike=(r['bowl_balls']+60)/(r['wkts']+60/baseline['bowlingStrikeRate'])
        score=.55*baseline['economy']/max(.1,economy)+.35*baseline['bowlingStrikeRate']/strike+.1*min(2,r['wkts']/baseline['wickets'])
        bowl=grade(score,r['bowl_balls'],180)
    return dict(bat=bat,bowl=bowl)


def auction_ability(seasons, pid, year, baseline, role):
    """Supported track record dominates form; no future evidence or name overrides."""
    samples=[]
    for age in range(3):
        record=seasons.get(f'{pid}:{year-age}')
        if record:samples.append((age,ability_season(record,baseline),record))
    result={}
    for field,balls,minimum in [('bat','balls',120),('bowl','bowl_balls',60)]:
        supported=[(age,r[field]) for age,r,record in samples if record[balls]>=minimum and r[field] is not None]
        available=supported or [(age,r[field]) for age,r,record in samples if r[field] is not None]
        if available:
            # Two supported seasons establish ability; a single breakout remains provisional.
            best=sorted((value for age,value in available),reverse=True)[:2]
            track=sum(best)/len(best)
            weights=[3-age for age,value in available]
            form=sum(value*w for (age,value),w in zip(available,weights))/sum(weights)
            result[field]=round(.9*track+.1*form)
        else:result[field]=None
    result['overall']=result['bat'] if role=='batter' else result['bowl'] if role=='bowler' else max((v for v in result.values() if v is not None),default=None)
    batballs=sum(record['balls'] for age,r,record in samples)
    bowlballs=sum(record['bowl_balls'] for age,r,record in samples)
    result.update(ratingBalls=batballs,ratingBowlBalls=bowlballs,ratingProvisional=(batballs<300 if role=='batter' else bowlballs<180 if role=='bowler' else batballs<300 and bowlballs<180),ratingScope='recent IPL ability',ratingSeason=year,ratingModel='auction-ability-v2',ratingSource='Cricsheet archive',ratingYears=[year-age for age,r,record in samples])
    return result
