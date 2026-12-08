"""Draft eligibility matching the default twelve-slot browser rules."""
def is_bowler(card):
 return card.get('bowl') is not None and (card.get('role')=='bowler' or card.get('bowl_balls',0)>=60)

def positions(card):
 if card.get('role')=='bowler':return [7,8,9,10,11] if is_bowler(card) else [11]
 hi=8 if card.get('role')=='all-rounder' else 7
 spots=(card.get('spots') or [])[:3] or [max(2,min(hi,int((card.get('pos') or hi)+.5)))]
 if len(spots)==1:spots=spots+[spots[0]+1 if spots[0]<hi else spots[0]-1]
 natural=card.get('nat') or [spots[0]]
 return [n for n in range(11) if (p:=(2 if n<=1 else n+1))<=hi and (p in spots or any(abs(p-home)<=2 for home in natural))]+[11]

def open_slots(card,slots,cards):
 squad=[cards[k] for k in slots if k]
 if any(c['id']==card['id'] for c in squad) or card.get('overseas') and sum(bool(c.get('overseas')) for c in squad)>=4:return []
 result=[]
 for index in positions(card):
  if slots[index]:continue
  proposed=slots[:];proposed[index]='candidate';filled=squad+[card];free=[i for i,k in enumerate(proposed) if not k]
  short=max(0,5-sum(is_bowler(c) for c in filled))-sum(i in (7,8,9,10) for i in free)
  impact=11 in free
  if short>(1 if impact else 0):continue
  if not any(c.get('wk') for c in filled) and not any(i<7 for i in free) and not(impact and short<1):continue
  result.append(index)
 return result

def legal_lineup(slots,cards,strict_positions=True):
 if len(slots)!=12 or any(k not in cards for k in slots):return False
 squad=[cards[k] for k in slots]
 return len({c['id'] for c in squad})==12 and sum(bool(c.get('overseas')) for c in squad)<=4 and any(c.get('wk') for c in squad) and sum(is_bowler(c) for c in squad)>=5 and (not strict_positions or all(i in positions(c) for i,c in enumerate(squad)))

def auction_lineup(squad,cards):
 states={(0,0,0,False):(0,[])}
 for key in dict.fromkeys(p['key'] for p in squad):
  c=cards[key];updated=dict(states)
  for (n,o,b,w),(score,keys) in states.items():
   if n>=12 or o+bool(c.get('overseas'))>4:continue
   state=(n+1,o+bool(c.get('overseas')),min(5,b+is_bowler(c)),w or bool(c.get('wk')))
   value=(score+(c.get('overall') or 0),keys+[key])
   if state not in updated or value[0]>updated[state][0]:updated[state]=value
  states=updated
 options=[v for k,v in states.items() if k[0]==12 and k[2:]==(5,True)]
 return sorted(max(options,key=lambda v:v[0])[1],key=lambda k:-(cards[k].get('bat') or 0)) if options else []


def preferred_slot(card, slots):
 """Prefer a natural batting position, reserving Impact as a fallback."""
 preferred=(card.get('spots') or [card.get('pos') or (8 if card.get('role')=='bowler' else 7)])[0]
 natural=card.get('nat') or [preferred]
 def rank(n):
  position=2 if n<=1 else n+1
  nearest=min(natural,key=lambda home:abs(position-home))
  drop=0 if card.get('role')=='bowler' or n==11 else {-2:9,-1:3,0:0,1:2,2:7}[max(-2,min(2,position-nearest))]
  return (n==11,drop,abs(position-preferred),n)
 return min(slots,key=rank)
