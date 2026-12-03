"""Canonical auction setups shared with the browser's generated data."""
import copy,json,re
from pathlib import Path
from auction_sets import prepare_pool,set_cards
ROOT=Path(__file__).resolve().parent

def exported(file,name):
 text=(ROOT/file).read_text(encoding='utf-8')
 match=re.search(r'export const '+re.escape(name)+r'\s*=\s*',text)
 if not match:raise ValueError(f'Missing export {name}')
 return json.JSONDecoder().raw_decode(text[match.end():])[0]

class Catalog:
 def __init__(self):
  self.season=exported('app/auction-2026.mjs','SEASON_2026')
  self.defaults=exported('app/auction-data.js','DEFAULT_FRANCHISES')
  self.modern=exported('app/auction-data.js','ALL_PLAYERS_2026')
  self.cards=json.loads((ROOT/'sim/data.json').read_text(encoding='utf-8'))['cards']|self.season['cards']
  self.set_cards=set_cards(self.cards,self.modern)
  for p in self.modern:
   c=self.cards.get(p['key'],{});p.update(overall=c.get('overall'),bat=c.get('bat'),bowl=c.get('bowl'),isWK=bool(c.get('wk')))
 @staticmethod
 def unique(pool):return list({p['key']:p for p in reversed(pool)}.values())
 def setup(self,mode):
  f=copy.deepcopy(self.defaults)
  if mode=='retentions_2026':
   f=copy.deepcopy(self.season['franchises'])
   for team in f.values():team.update(retentions=copy.deepcopy(team['startingSquad']),squad=copy.deepcopy(team['startingSquad']),purse=team['startingPurse'])
   pool=copy.deepcopy(self.season['pool'])
  elif mode=='mega_2026':
   pool=copy.deepcopy(self.unique([p for squad in self.season['finalSquads'].values() for p in squad]+self.season['pool']))
   for code,team in f.items():
    team['eligibleRoster']=copy.deepcopy(self.season['finalSquads'][code]);team['retentions']=sorted([p for p in team['eligibleRoster'] if not p.get('uncapped')],key=lambda p:p.get('overall') or 0,reverse=True)[:5]
    team['squad']=[dict(p,price=cost,retention=True) for p,cost in zip(team['retentions'],[18,14,11,18,14])];team['retentions']=copy.deepcopy(team['squad']);team.update(purse=120-sum(p['price'] for p in team['squad']))
  elif mode=='full_2026':
   pool=copy.deepcopy(self.unique([p for squad in self.season['finalSquads'].values() for p in squad]+self.season['pool']))
   for team in f.values():team.update(squad=[],retentions=[],purse=120)
  else:raise ValueError('Unknown auction format.')
  retained={p['key'] for team in f.values() for p in team['squad']}
  return f,prepare_pool([p for p in self.unique(pool) if p['key'] not in retained],self.set_cards,mode=mode)

 def completion(self,franchises,pool,max_overseas=8):
  owned={p['key'] for f in franchises.values() for p in f['squad']};purchases=[]
  for f in franchises.values():
   squad_overseas=sum(bool(p.get('overseas')) for p in f['squad'])
   candidates=f['squad']+[p for p in pool if p['key'] not in owned and p.get('basePrice',.3)<=f['purse']]
   states={(0,0,0,0,0,0):(0,[],0)}
   for p in self.unique(candidates):
    c=self.cards.get(p['key'],p);o=bool(p.get('overseas',c.get('overseas')));b=c.get('bowl') is not None and c.get('bowl_balls',0)>=60;w=bool(c.get('wk') or p.get('isWK') or p.get('category')=='WK')
    updated=dict(states)
    for (n,overseas,bowl,keeper,added,added_overseas),(score,keys,spent) in states.items():
     if n>=12 or overseas+o>4:continue
     incoming=p['key'] not in owned;cost=spent+(p.get('basePrice',.3) if incoming else 0)
     if len(f['squad'])+added+incoming>25 or squad_overseas+added_overseas+(incoming and o)>max_overseas or cost>f['purse']+.001:continue
     key=(n+1,overseas+o,min(5,bowl+b),int(keeper or w),added+incoming,added_overseas+(incoming and o));candidate=(score+(100000 if not incoming else -100*p.get('basePrice',.3)),keys+[p['key']],cost)
     if key not in updated or candidate[0]>updated[key][0]:updated[key]=candidate
    states=updated
   options=[v for k,v in states.items() if k[0]==12 and k[2:4]==(5,1)]
   if not options:continue
   chosen=max(options,key=lambda v:v[0])[1];lookup={p['key']:p for p in candidates};needed=[lookup[k] for k in chosen if k not in owned]
   if len(f['squad'])+len(needed)>25 or sum(bool(p.get('overseas')) for p in f['squad']+needed)>max_overseas or sum(p.get('basePrice',.3) for p in needed)>f['purse']+.001:continue
   for p in needed:
    bought=dict(p,price=p.get('basePrice',.3),team=f['code'],retention=False);f['squad'].append(bought);f['purse']=round(f['purse']-bought['price'],2);owned.add(p['key']);purchases.append(bought)
  return purchases

 def configuration_issue(self,franchises,pool):
  from online_rules import is_bowler
  players=self.unique(pool+[p for f in franchises.values() for p in f['squad']]);count=len(franchises)
  if any(p['key'] not in self.cards for p in players):return 'Player records are missing from this dataset. Restore the matching dataset before starting this saved room.'
  counts=[(len(players),12*count,'players'),(sum(not p.get('overseas') for p in players),8*count,'domestic players'),(sum(bool(p.get('isWK') or self.cards[p['key']].get('wk')) for p in players),count,'wicketkeepers'),(sum(is_bowler(self.cards[p['key']]) for p in players),5*count,'proven bowlers')]
  for available,required,label in counts:
   if available<required:return f'This pool has {available} {label}; {count} legal playing XIIs require at least {required}. Use fewer human-only teams or another format.'
  return None
