"""Explicit gameplay floors over unchanged performance-model ratings."""
import math

BALANCE_VERSION='team-season-six-v1'
GOOD_RATING=80
FIELDS=('bat','bowl','overall','ratingInterval')
STRENGTHS=('rm','om','em','wm')
def clear_team_balance(cards):
 for c in cards.values():
  baseline=c.pop('performanceRatings',None)
  if baseline:c.update(baseline)
  strengths=c.pop('performanceStrengths',None)
  if strengths:c.update(strengths)
  c.pop('teamBalance',None);c.pop('balanceVersion',None)
def eligible(card):
 return bool(card.get('team') and card.get('season') and card.get('overall') is not None and (card.get('balls',0)>=30 or card.get('bowl_balls',0)>=24))
def apply_team_balance(*catalogs,levels=None):
 cards=[c for catalog in catalogs for c in catalog.values()]
 for catalog in catalogs:clear_team_balance(catalog)
 groups={}
 for c in cards:
  if eligible(c):groups.setdefault((c['team'],c['season']),{})[c['id']]=c
 floors={}
 for (team,year),players in groups.items():
  for role,field in [('batter','bat'),('bowler','bowl')]:
   ranked=sorted((c for c in players.values() if c['role']==role and c.get(field) is not None),key=lambda c:(-c[field],c['id']))
   if len(ranked)<3:raise ValueError(f'{team} {year} needs three evidenced {role} options; only {len(ranked)} available')
   for c,minimum in zip(ranked[:3],(84,82,80)):
    identity=(c['id'],year);one=floors.setdefault(identity,{})
    one[field]=max(one.get(field,0),minimum)
 for c in cards:
  performance={field:c[field] for field in FIELDS}
  c['balanceVersion']=BALANCE_VERSION
  changes={field:minimum for field,minimum in floors.get((c['id'],c['season']),{}).items() if c.get(field) is not None and c[field]<minimum}
  if not changes:continue
  c['performanceRatings']=performance
  if levels and all(field in c for field in STRENGTHS):
   strengths={field:c[field] for field in STRENGTHS};c['performanceStrengths']=strengths
   db=(max(c['bat'] or 0,changes.get('bat',0))-(c['bat'] or 0))/levels['spread']
   dw=(max(c['bowl'] or 0,changes.get('bowl',0))-(c['bowl'] or 0))/levels['spread']
   bound=lambda v,lo,hi:max(lo,min(hi,v))
   if db:c.update(rm=bound(strengths['rm']*math.exp(levels['bat'][0]*db),.6,1.6),om=bound(strengths['om']*math.exp(-levels['bat'][1]*db),*levels['out']))
   if dw:c.update(em=bound(strengths['em']*math.exp(-levels['bowl'][0]*dw),.75,1.35),wm=bound(strengths['wm']*math.exp(levels['bowl'][1]*dw),.4,levels['wkt']))
  c.update(changes)
  c['overall']=c['bat'] if c['role']=='batter' else c['bowl'] if c['role']=='bowler' else max(c['overall'],c['bat'] or 0,c['bowl'] or 0)
  c['ratingInterval']={field:None if interval is None else [min(interval[0],c[field]),max(interval[1],c[field])] for field,interval in performance['ratingInterval'].items()}
  c['teamBalance']=dict(policy=BALANCE_VERSION,floors=changes)
 return groups
