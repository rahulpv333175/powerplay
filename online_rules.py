"""Draft eligibility matching the default twelve-slot browser rules."""
def is_bowler(card):
 return card.get('bowl') is not None and card.get('bowl_balls',0)>=60

def positions(card):
 if card.get('role')=='bowler':return [7,8,9,10,11] if is_bowler(card) else [11]
 hi=8 if card.get('role')=='all-rounder' else 7
 spots=(card.get('spots') or [])[:3] or [max(2,min(hi,int((card.get('pos') or hi)+.5)))]
 if len(spots)==1:spots=spots+[spots[0]+1 if spots[0]<hi else spots[0]-1]
 return [n for n in range(11) if (2 if n<=1 else n+1) in spots]+[11]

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

def legal_lineup(slots,cards):
 if len(slots)!=12 or any(k not in cards for k in slots):return False
 squad=[cards[k] for k in slots]
 return len({c['id'] for c in squad})==12 and sum(bool(c.get('overseas')) for c in squad)<=4 and any(c.get('wk') for c in squad) and sum(is_bowler(c) for c in squad)>=5 and all(i in positions(c) for i,c in enumerate(squad))
