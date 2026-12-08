"""Verify season membership; current supplied contracts override old card labels."""
from build_team_membership import canonical

def official_owners(modern):
 owners={}
 for code,f in modern['franchises'].items():
  for p in f['startingSquad']:owners[modern['cards'][p['key']]['id']]=f['name']
 for code,squad in modern['finalSquads'].items():
  for p in squad:owners[modern['cards'][p['key']]['id']]=modern['franchises'][code]['name']
 return owners

def align_teams(catalogs,membership,modern):
 owners=official_owners(modern);appearances={}
 for group,players in membership['teams'].items():
  team,year=group.rsplit('|',1)
  for pid,count in players.items():appearances.setdefault((pid,int(year)),{})[team]=count
 changes=[]
 for cards in catalogs:
  for key,c in cards.items():
   old=c.get('team','');teams=appearances.get((c['id'],c['season']),{})
   if c['season']==2026 and c['id'] in owners:new=owners[c['id']]
   elif canonical(old) in teams:new=canonical(old)
   elif teams:new=max(teams,key=lambda team:(teams[team],team))
   elif c['season']==2026:new=''
   else:new=old
   if new!=old:changes.append(dict(key=key,name=c.get('full',c['name']),before=old,after=new))
   c['team']=new
 return changes
