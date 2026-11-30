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


def auction_ability(seasons, pid, year, baseline, role):
    """Sustained three-season ceiling plus recent form; never use future seasons."""
    samples=[]
    for age in range(3):
        record=seasons.get(f'{pid}:{year-age}')
        if record:
            samples.append((age, rate(record, baseline, role), record))
    result={}
    for field, balls, minimum in [('bat','balls',120),('bowl','bowl_balls',60)]:
        supported=[(age,r[field]) for age,r,record in samples if record[balls]>=minimum and r[field] is not None]
        available=supported or [(age,r[field]) for age,r,record in samples if r[field] is not None]
        if available:
            weights=[3-age for age,value in available]
            form=sum(value*w for (age,value),w in zip(available,weights))/sum(weights)
            result[field]=round(.6*max(value for age,value in available)+.4*form)
        else:result[field]=None
    result['overall']=result['bat'] if role=='batter' else result['bowl'] if role=='bowler' else max((v for v in result.values() if v is not None),default=None)
    result.update(ratingBalls=sum(record['balls'] for age,r,record in samples),ratingBowlBalls=sum(record['bowl_balls'] for age,r,record in samples),ratingScope='recent IPL ability',ratingSeason=year,ratingModel='auction-ability-v1',ratingSource='Cricsheet archive',ratingYears=[year-age for age,r,record in samples])
    return result
