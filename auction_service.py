"""Authenticated, persistent auction rooms with a server-owned clock."""
import copy,hashlib,json,math,os,secrets,threading,time
from auction_catalog import Catalog
from auction_sets import prepare_pool
from db_store import DB_ERRORS, SqliteRoomStore as RoomStore, open_auction_store, catalog_compatible

class AuctionError(Exception):
 def __init__(self,message,status=400):super().__init__(message);self.status=status

class AuctionService:
 def __init__(self,path,valuation,clock=time.time,catalog=None):
  self.catalog=catalog or Catalog();self.store,self.storage_backend=open_auction_store(path);self.valuation=valuation;self.clock=clock;self.rooms={};self._saved={};self.lock=threading.RLock();self.stop=threading.Event()
  for r in self.store.load():
   if not catalog_compatible(r,self.catalog.cards,auction=True):self.store.recovery_rooms.add(r['code']);continue
   self._saved[r['code']]=json.dumps(r)
   r['cond']=threading.Condition(threading.RLock())
   # A restarted service gives every active lot a complete clock.
   if r['phase']=='room' and r['gavelCount']==0:r['timerStart']=clock();r['_aiAt']=clock()+1.5
   r.pop('rtmPending',None)
   self.rooms[r['code']]=r
 def start(self):
  def loop():
   while not self.stop.wait(.25):
    for r in list(self.rooms.values()):
     try:self.tick(r)
     except DB_ERRORS:continue
  self.worker=threading.Thread(target=loop,daemon=True,name='auction-clock');self.worker.start()
 def close(self):
  self.stop.set()
  if hasattr(self,'worker'):self.worker.join(timeout=3)
  self.store.close()
 @staticmethod
 def hash_token(token):return hashlib.sha256(token.encode()).hexdigest()
 def _commit(self,r):
  r['version']+=1
  try:self._saved[r['code']]=self.store.save(r)
  except DB_ERRORS:
   saved=json.loads(self._saved[r['code']]);cond=r['cond']
   if saved:r.clear();r.update(saved,cond=cond)
   raise
  r['cond'].notify_all()
 def _event(self,r,kind,text,**data):
  item=dict(type=kind,text=text,time=self.clock(),lotIndex=r['lotIndex'],**data);r['_events'].append(item);r['history'].insert(0,item)
 def _chat(self,r,text):r['chat'].append(dict(sender='System',team='',text=text,time=time.strftime('%H:%M')));r['chat']=r['chat'][-200:]
 def _room(self,code):
  r=self.rooms.get(str(code).upper().strip())
  if not r and str(code).upper().strip() in getattr(self.store,'recovery_rooms',set()):raise AuctionError('This saved room needs recovery. Its original data is preserved; ask the server owner to restore its backup.',409)
  if not r:raise AuctionError('Auction room not found.',404)
  if r['mode'] not in ('retentions_2026','mega_2026','full_2026'):raise AuctionError('This auction format has been retired. Create a supported 2026 auction.',410)
  return r
 def _member(self,r,token):
  digest=self.hash_token(token or '')
  pid=next((pid for pid,value in r['_sessions'].items() if secrets.compare_digest(value,digest)),None)
  if not pid:raise AuctionError('Rejoin this room with your private room session.',401)
  p=next(p for p in r['players'] if p['id']==pid);p['lastSeen']=self.clock();return p
 def view(self,r):
  keys=['code','hostId','mode','phase','franchises','pool','lotIndex','currentBid','leadingTeam','leadingPlayer','gavelCount','history','chat','soldList','unsoldList','version','bidTimer','timerStart','speed','lobbyDeadline','maxOverseas','purseCap','aiEnabled','leagueCode']
  result={k:copy.deepcopy(r.get(k)) for k in keys};result['players']=[{k:v for k,v in p.items() if k!='lastSeen' and not k.startswith('_')}|{'online':self.clock()-p['lastSeen']<35} for p in r['players']]
  if r['phase'] in ('lobby','room'):
   def hide(value):
    if isinstance(value,dict):
     for field in ('overall','bat','bowl','ratingInterval','ratingConfidence','ratingImpact'):value.pop(field,None)
     for child in value.values():hide(child)
    elif isinstance(value,list):
     for child in value:hide(child)
   hide(result)
  else:
   result['ratingSnapshot']=copy.deepcopy(r.get('ratingSnapshot',{}))
  lobby_rem=max(0,round(r['lobbyDeadline']-self.clock(),1)) if r.get('lobbyDeadline') and r['phase']=='lobby' else 0
  return result|dict(serverDriven=True,serverNow=self.clock(),persistence=self.storage_backend,paused=r.get('paused',False),pausedRemaining=r.get('_remaining',r['bidTimer']),lobbyRemaining=lobby_rem,timerEndsAt=r.get('_advanceAt',r['timerStart']+r['bidTimer']) if r['gavelCount'] in (3,-1) else r['timerStart']+r['bidTimer'],clockDuration=2.5 if r['gavelCount'] in (3,-1) else r['bidTimer'])
 def _identity(self,r,name,team,host=False):
  clean=name.strip() if isinstance(name,str) else ''
  if not 1<=len(clean)<=40:raise AuctionError('Enter a display name (1–40 characters).')
  if any(q['name'].lower()==clean.lower() for q in r['players']):raise AuctionError('That display name is already taken in this room.')
  pid=secrets.token_hex(8);token=secrets.token_urlsafe(32)
  p=dict(id=pid,name=clean,team=team,isHost=host,ready=host,lastSeen=self.clock());r['players'].append(p);r['_sessions'][pid]=self.hash_token(token)
  return p,token
 def create(self,body):
  try:f,pool=self.catalog.setup(body.get('mode','retentions_2026'))
  except ValueError as e:raise AuctionError(str(e))
  team=body.get('team','CSK');timer=body.get('bidTimer',10);purse_cap=body.get('purseCap',120)
  if team not in f or timer not in (5,10):raise AuctionError('Choose a valid franchise and 5s or 10s clock.')
  if purse_cap not in (45,80,120,150):raise AuctionError('Choose a valid purse cap preset (45, 80, 120, or 150 Cr).')
  max_overseas=body.get('maxOverseas',8)
  if type(max_overseas) is not int or max_overseas not in (6,8,10):raise AuctionError('Choose an overseas squad limit of 6, 8, or 10.')
  if type(body.get('aiEnabled',True)) is not bool:raise AuctionError('AI enabled must be true or false.')
  if purse_cap!=120:
   for t in f.values():
    t['purse']=round(purse_cap-sum(p.get('price',0) for p in t['squad']),2)
   if any(t['purse']<max(0,18-len(t['squad']))*.3 for t in f.values()):
    raise AuctionError('This purse cannot cover the default retained contracts and squad reserve. Choose Full Auction or a higher purse.')
  if any(sum(bool(p.get('overseas')) for p in t['squad'])>max_overseas for t in f.values()):raise AuctionError('Retained squads exceed this overseas limit. Choose Full Auction or a higher limit.')
  with self.lock:
   code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
   while code in self.rooms or code in getattr(self.store,'recovery_rooms',set()):code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
   snap={p['key']:{'overall':self.catalog.cards.get(p['key'],p).get('overall'),'bat':self.catalog.cards.get(p['key'],p).get('bat'),'bowl':self.catalog.cards.get(p['key'],p).get('bowl')} for p in pool+[p for t in f.values() for p in t['squad']]}
   now=self.clock()
   r=dict(code=code,hostId='',mode=body.get('mode','retentions_2026'),phase='lobby',players=[],franchises=f,pool=pool,ratingSnapshot=snap,lotIndex=0,currentBid=pool[0]['basePrice'] if pool else .3,leadingTeam=None,leadingPlayer=None,gavelCount=0,history=[],chat=[],soldList=[],unsoldList=[],version=1,bidTimer=timer,timerStart=now,lobbyDeadline=now+300,maxOverseas=max_overseas,purseCap=purse_cap,aiEnabled=body.get('aiEnabled',True),speed='normal',_sessions={},_events=[],paused=False,cond=threading.Condition(threading.RLock()))
   p,token=self._identity(r,body.get('playerName','Host'),team,True);r['hostId']=p['id'];self._chat(r,f'Room {code} created. 5-minute lobby countdown started.');self._saved[code]=self.store.save(r);self.rooms[code]=r
  return dict(code=code,playerId=p['id'],sessionToken=token,room=self.view(r))
 def join(self,body):
  r=self._room(body.get('code',''))
  with r['cond']:
   if body.get('spectate'):
    supplied=body.get('playerName') or 'Spectator'
    if not isinstance(supplied,str):raise AuctionError('Enter a valid spectator name.')
    clean=supplied.strip()[:40] or 'Spectator'
    pid=secrets.token_hex(8);token=secrets.token_urlsafe(32)
    r['players'].append(dict(id=pid,name=clean,team='',isHost=False,ready=True,spectator=True,lastSeen=self.clock()))
    r['_sessions'][pid]=self.hash_token(token)
    self._chat(r,f"{clean} joined as a spectator.");self._commit(r)
    return dict(playerId=pid,sessionToken=token,room=self.view(r))
   if r['phase']!='lobby':raise AuctionError('This auction has started. Use Resume with your existing room session.')
   taken={p['team'] for p in r['players']};available=[t for t in r['franchises'] if t not in taken]
   if not available:raise AuctionError('All franchises are occupied.')
   if body.get('team') and body['team'] not in available:raise AuctionError('That franchise is already occupied or unavailable.',409)
   team=body.get('team') if body.get('team') in available else available[0]
   p,token=self._identity(r,body.get('playerName','Player'),team);self._chat(r,f"{p['name']} joined managing {team}.");self._commit(r)
   return dict(playerId=p['id'],sessionToken=token,room=self.view(r))
 def get(self,code,token,version=None,history=False):
  r=self._room(code)
  with r['cond']:
   self._member(r,token)
   if version is not None and r['version']<=version:r['cond'].wait(timeout=15)
   self._member(r,token)
   result=dict(room=self.view(r),version=r['version'])
   if history:result['events']=copy.deepcopy(r['_events'])
   return result
 @staticmethod
 def next_bid(value):return round(value+(.05 if value<1 else .1 if value<2 else .2 if value<5 else .5),2)
 def lot(self,r):return r['pool'][r['lotIndex']] if r['lotIndex']<len(r['pool']) else None
 def can_buy(self,f,lot,amount,max_overseas=8):
  reserve=max(0,18-len(f['squad'])-1)*.3
  return len(f['squad'])<25 and not(lot.get('overseas') and sum(bool(p.get('overseas')) for p in f['squad'])>=max_overseas) and amount<=round(f['purse']-reserve,2) and not any(p['key']==lot['key'] for p in f['squad'])
 @staticmethod
 def valid_jump(expected,amount,step):
  return abs((amount-expected)/step-round((amount-expected)/step))<.001
 def _bid(self,r,team,amount,name):
  lot=self.lot(r);f=r['franchises'][team]
  expected=self.next_bid(r['currentBid']) if r['leadingTeam'] else lot['basePrice']
  valid=math.isfinite(amount) and amount>=expected-.001 and abs(amount*100-round(amount*100))<.001
  if valid:
   valid=amount<=r['franchises'][team]['purse'] and self.valid_jump(expected,amount,round(self.next_bid(r['currentBid'])-r['currentBid'],2))
  if not valid:raise AuctionError(f'The next bid is ₹{expected:.2f} Cr. Refresh before bidding.',409)
  if r['leadingTeam']==team:raise AuctionError('Your franchise already leads this lot.')
  if not self.can_buy(f,lot,amount,r.get('maxOverseas',8)):raise AuctionError('This bid exceeds the purse reserve, squad or overseas limit.')
  r.update(currentBid=amount,leadingTeam=team,leadingPlayer=name,timerStart=self.clock(),_aiAt=self.clock()+1.5)
  self._event(r,'bid',f"{lot['name']}: {name} ({team}) bids ₹{amount:.2f} Cr.",team=team,amount=amount,key=lot['key'])
 def _complete_sale(self,r,lot,team,amount):
  f=r['franchises'][team]
  if not self.can_buy(f,lot,amount,r.get('maxOverseas',8)):raise AuctionError('The leading franchise is no longer eligible for this player.')
  bought=dict(lot,price=amount,team=f['code'],retention=False);f['purse']=round(f['purse']-amount,2);f['squad'].append(bought);r['soldList'].append(bought);r['gavelCount']=3
  r['leadingTeam']=team;r['leadingPlayer']=next((p['name'] for p in r['players'] if p['team']==team),'AI')
  self._event(r,'sold',f"{lot['name']} sold to {f['code']} for ₹{amount:.2f} Cr.",team=f['code'],amount=amount,key=lot['key'])
  r['_advanceAt']=self.clock()+2.5
  control=r.pop('_afterResolution',None)
  if control:self._apply_control(r,control)
 def _finish(self,r):
  lot=self.lot(r)
  if not lot:return
  if r['leadingTeam']:
   self._complete_sale(r,lot,r['leadingTeam'],r['currentBid'])
  else:
   if not any(u['key']==lot['key'] for u in r['unsoldList']):r['unsoldList'].append(lot)
   r['gavelCount']=-1;self._event(r,'unsold',f"{lot['name']} is unsold.",key=lot['key']);r['_advanceAt']=self.clock()+2.5
 def _next(self,r):
  r['lotIndex']+=1
  if not self.lot(r):
   self._complete_squads(r,r['unsoldList']);r['phase']='summary';self._chat(r,'Auction complete.');return
  # Draw randomly within the next set while keeping the remaining sets grouped.
  start=r['lotIndex'];r['pool']=prepare_pool(r['pool'],self.catalog.set_cards,start,r['mode']);group=r['pool'][start].get('set');indices=[i for i in range(start,len(r['pool'])) if r['pool'][i].get('set')==group];pick=secrets.choice(indices);r['pool'][start],r['pool'][pick]=r['pool'][pick],r['pool'][start]
  r.update(currentBid=self.lot(r)['basePrice'],leadingTeam=None,leadingPlayer=None,gavelCount=0,timerStart=self.clock(),_aiAt=self.clock()+1.5)
 def _request_control(self,r,control):
  if r['gavelCount']==0 and r['leadingTeam']:
   r['_afterResolution']=control;self._finish(r);return
  self._apply_control(r,control)
 def _apply_control(self,r,control):
  lot=self.lot(r)
  if lot and r['gavelCount']==0:
   r['leadingTeam']=None;self._finish(r)
  if control['type']=='skip-player':
   self._next(r)
  elif control['type']=='skip':
   group=control['set'];start=r['lotIndex']+1
   skipped=[p for p in r['pool'][start:] if p['set']==group];pending=[p for p in r['pool'][start:] if p['set']!=group]
   for p in skipped:
    if not any(u['key']==p['key'] for u in r['unsoldList']):r['unsoldList'].append(p)
    self._event(r,'unsold',f"{p['name']} · Unsold (set skipped).",key=p['key'])
   r['pool']=r['pool'][:start]+skipped+pending;r['lotIndex']+=len(skipped);self._next(r)
  else:
   self._complete_squads(r,r['pool'][r['lotIndex']:]+r['unsoldList'])
   r['phase']='summary';self._chat(r,'Host ended the auction. Affordable available players completed incomplete playing squads.')

 def _complete_squads(self,r,pool):
  purchases=self.catalog.completion(r['franchises'],pool,r.get('maxOverseas',8))
  r['soldList'].extend(purchases);owned={p['key'] for p in r['soldList']};r['unsoldList']=[p for p in r['unsoldList'] if p['key'] not in owned]
  for bought in purchases:self._event(r,'sold',f"Squad completion: {bought['name']} to {bought['team']} at base price.",team=bought['team'],amount=bought['price'],key=bought['key'])

 def _ai_can_complete(self,r,f,lot,amount):
  from online_rules import is_bowler
  def bowler(p):return is_bowler(self.catalog.cards.get(p['key'],p))
  def keeper(p):return bool(p.get('isWK') or self.catalog.cards.get(p['key'],p).get('wk'))
  squad=f['squad']+[lot];domestic=[p for p in squad if not p.get('overseas')]
  missing_bowl=max(0,5-sum(bowler(p) for p in domestic));missing_wk=not any(keeper(p) for p in domestic)
  if len(squad)+missing_bowl+missing_wk>25:return False
  owned={p['key'] for team in r['franchises'].values() for p in team['squad']}|{lot['key']}
  available=[p for p in r['pool'][r['lotIndex']+1:]+r['unsoldList'] if p['key'] not in owned and not p.get('overseas')]
  bowls=sorted(p.get('basePrice',.3) for p in available if bowler(p))[:missing_bowl]
  keepers=[p.get('basePrice',.3) for p in available if keeper(p)]
  if len(bowls)<missing_bowl or (missing_wk and not keepers):return False
  reserve=sum(bowls)+(min(keepers) if missing_wk else 0)
  reserve+=max(0,18-len(squad)-missing_bowl-missing_wk)*.3
  return amount<=round(f['purse']-reserve,2)

 def _ai(self,r):
  if not r.get('aiEnabled',True):return False
  lot=self.lot(r);card=self.catalog.set_cards.get(lot['key'],{});valued_lot=dict(lot,kind=card.get('kind'),isWK=bool(lot.get('isWK') or card.get('wk')));amount=self.next_bid(r['currentBid']) if r['leadingTeam'] else lot['basePrice'];humans=set(r.get('_humanTeams',[p['team'] for p in r['players'] if not p.get('spectator')]))
  candidates=[f for t,f in r['franchises'].items() if t not in humans and t!=r['leadingTeam'] and self.can_buy(f,lot,amount,r.get('maxOverseas',8)) and self.valuation(f,valued_lot)>=amount and self._ai_can_complete(r,f,lot,amount)]
  if candidates:
   f=max(candidates,key=lambda f:self.valuation(f,valued_lot));self._bid(r,f['code'],amount,'AI');return True
  r['_aiAt']=self.clock()+2;return False
 def _start_auction(self,r,auto=False,force=False):
  if r['phase']!='lobby':return False
  humans={p['team'] for p in r['players'] if not p.get('spectator') and p.get('team')}
  franchises=r['franchises'] if r.get('aiEnabled',True) else {k:v for k,v in r['franchises'].items() if k in humans}
  released=[p for k,f in r['franchises'].items() if k not in franchises for p in f['squad']]
  issue=self.catalog.configuration_issue(franchises,r['pool']+released)
  if issue:
   if auto:r['lobbyDeadline']=self.clock()+120;self._chat(r,'Auto-launch paused: '+issue);return True
   raise AuctionError(issue)
  if not r['pool']:
   if auto:
    r['lobbyDeadline']=self.clock()+120;self._chat(r,'Auto-launch paused: no available players in pool.');return True
   raise AuctionError('There are no available players.')
  if auto:
   for x in r['players']:x['ready']=True
   self._chat(r,'5-minute lobby countdown expired. Auction launched automatically!')
  elif force:
   for x in r['players']:x['ready']=True
   self._chat(r,'Host started the auction. All joined managers are included.')
  else:
   if any(not x['ready'] for x in r['players']):raise AuctionError('Some managers are not ready yet. Confirm force-start to launch anyway.')
   self._chat(r,'Auction started. The server controls the clock.')
  if not r.get('aiEnabled',True):
   humans={p['team'] for p in r['players'] if not p.get('spectator') and p.get('team')}
   if humans:
    released=[dict(p,retention=False) for k,f in r['franchises'].items() if k not in humans for p in f['squad']]
    r['franchises']={k:v for k,v in r['franchises'].items() if k in humans}
    r['pool']=prepare_pool(self.catalog.unique(r['pool']+released),self.catalog.set_cards,mode=r['mode'])
    self._chat(r,f"No-Bot Mode: Auction running with {len(r['franchises'])} human-controlled teams.")
  r['_humanTeams']=[p['team'] for p in r['players'] if not p.get('spectator')]
  r['phase']='room';r['lotIndex']=-1;self._next(r);return True
 def tick(self,r):
  if r['mode'] not in ('retentions_2026','mega_2026','full_2026'):return
  with r['cond']:
   changed=False;now=self.clock();host=next((p for p in r['players'] if p['id']==r['hostId']),None)
   presence={p['id']:now-p['lastSeen']<35 for p in r['players']}
   if r.get('_presence')!=presence:r['_presence']=presence;changed=True
   if host and now-host['lastSeen']>35:
    active=next((p for p in r['players'] if not p.get('spectator') and now-p['lastSeen']<20),None)
    if active:
     host['isHost']=False;active['isHost']=True;r['hostId']=active['id'];self._chat(r,f"{active['name']} is now host.");changed=True
   if r['phase']=='lobby' and r.get('lobbyDeadline') and now>=r['lobbyDeadline']:
    changed=self._start_auction(r,auto=True) or changed
   if r['phase']=='room' and not r.get('paused') and self.lot(r):
    if r['gavelCount'] in (3,-1):
     if now>=r.get('_advanceAt',now):self._next(r);changed=True
    elif now>=r['timerStart']+r['bidTimer']:self._finish(r);changed=True
    elif now>=r.get('_aiAt',now+1):changed=self._ai(r) or changed
   if changed:self._commit(r)
 def act(self,body,token,require_receipt=False):
  r=self._room(body.get('code',''))
  with r['cond']:
   p=self._member(r,token)
   if body.get('action') in ('timeout','tick','ai-check','ping'):return self._act(body,token)
   request_id=body.get('requestId')
   if request_id is None:
    if require_receipt:raise AuctionError('Reload the game before trying this action again.',409)
    return self._act(body,token)
   try:
    if not isinstance(request_id,str) or not 1<=len(request_id)<=100:raise AuctionError('Invalid action reference.')
    try:action=json.dumps({k:v for k,v in body.items() if k not in ('requestId','expectedVersion')},sort_keys=True,allow_nan=False)
    except (ValueError,TypeError):raise AuctionError('Choose a valid auction action.')
    receipts=r.setdefault('_actions',[])
    previous=next((q for q in receipts if q['player']==p['id'] and q['id']==request_id),None)
    if previous:
     if previous['action']!=action:raise AuctionError('Action reference already used.',409)
     return dict(ok=True,replayed=True,room=self.view(r))
    expected=body.get('expectedVersion')
    if type(expected) is not int or not p.get('_actionVersion',0)<=expected<=r['version']:raise AuctionError('The room changed. Sync the room and try again.',409)
    before=r['version'];p['_actionVersion']=before+1
    r['_actions']=(receipts+[dict(player=p['id'],id=request_id,action=action)])[-128:]
    self._act(body,token)
    if r['version']==before:self._commit(r)
    return dict(ok=True,room=self.view(r))
   except Exception:
    cond=r['cond'];saved=json.loads(self._saved[r['code']]);r.clear();r.update(saved,cond=cond)
    raise
 def _act(self,body,token):
  r=self._room(body.get('code',''))
  with r['cond']:
   p=self._member(r,token);action=body.get('action');host=p['id']==r['hostId']
   if p.get('spectator') and action!='chat':raise AuctionError('Spectators cannot perform auction actions.',403)
   f=r['franchises'].get(p['team'])
   if body.get('playerId') and body['playerId']!=p['id']:raise AuctionError('Room session does not own this player.',403)
   host_actions={'start','start-auction','next-lot','skip-player','skip-set','end-auction','set-bid-timer','pause','resume-clock','kick','accelerated-round'}
   if action in host_actions and not host:raise AuctionError('Only the host can do that.',403)
   if body.get('lotKey') and self.lot(r) and body['lotKey']!=self.lot(r)['key']:raise AuctionError('The auction moved to another lot.',409)
   if action=='chat':
    text=body.get('text','')
    if not isinstance(text,str) or not 1<=len(text.strip())<=500:raise AuctionError('Chat messages must be 1–500 characters.')
    if self.clock()-p.get('_chatAt',-100)<.5:raise AuctionError('Please wait before sending another message.',429)
    p['_chatAt']=self.clock()
    r['chat'].append(dict(sender=p['name'],team=p['team'],text=text.strip(),time=time.strftime('%H:%M')));r['chat']=r['chat'][-200:]
   elif action=='rename':
    clean=body.get('name','').strip() if isinstance(body.get('name'),str) else ''
    if not 1<=len(clean)<=40:raise AuctionError('Enter a display name (1–40 characters).')
    if any(q['id']!=p['id'] and q['name'].lower()==clean.lower() for q in r['players']):raise AuctionError('That display name is already taken in this room.')
    old=p['name'];p['name']=clean;self._chat(r,f"{old} is now {clean}.")
   elif action=='kick':
    if r.get('leagueCode'):raise AuctionError('The league has launched; auction ownership is locked.')
    target_id=body.get('targetId')
    if target_id==r['hostId']:raise AuctionError('The host cannot kick themselves.')
    kicked=next((q for q in r['players'] if q['id']==target_id),None)
    if not kicked:raise AuctionError('Player not found in this room.',404)
    r['players']=[q for q in r['players'] if q['id']!=target_id]
    r['_sessions'].pop(target_id,None)
    self._chat(r,f"{kicked['name']} was removed from the room by the host.")
   elif action=='switch-team':
    team=body.get('team')
    if r['phase']!='lobby' or team not in r['franchises'] or any(q['team']==team for q in r['players'] if q['id']!=p['id']):raise AuctionError('That franchise is unavailable.')
    p['team']=team;p['ready']=host
   elif action=='ready':
    if r['phase']!='lobby':raise AuctionError('The lobby has closed.')
    p['ready']=bool(body.get('ready'))
   elif action=='set-retentions':
    if r['phase']!='lobby' or r['mode']!='mega_2026' or body.get('team',p['team'])!=p['team']:raise AuctionError('Retentions can only be changed for your own Mega Auction team in the lobby.')
    supplied=body.get('retentions',[])
    if not isinstance(supplied,list):raise AuctionError('Invalid retentions.')
    keys=[x.get('key') for x in supplied if isinstance(x,dict)];eligible={x['key']:x for x in f['eligibleRoster']}
    if len(keys)!=len(supplied) or len(set(keys))!=len(keys) or len(keys)>6 or any(k not in eligible for k in keys):raise AuctionError('Choose up to six distinct players from your roster.')
    chosen=[eligible[k] for k in keys];capped=sorted([x for x in chosen if not x.get('uncapped')],key=lambda x:x.get('overall') or 0,reverse=True);uncapped=[x for x in chosen if x.get('uncapped')]
    if len(capped)>5 or len(uncapped)>2:raise AuctionError('Maximum five capped and two uncapped retentions, six total.')
    squad=[dict(x,price=cost,retention=True) for x,cost in zip(capped,[18,14,11,18,14])]+[dict(x,price=4,retention=True) for x in uncapped]
    purse=round(r.get('purseCap',120)-sum(x['price'] for x in squad),2)
    if purse<max(0,18-len(squad))*.3 or sum(bool(x.get('overseas')) for x in squad)>r.get('maxOverseas',8):raise AuctionError('Retentions exceed your purse reserve or overseas squad limit.')
    f.update(squad=squad,retentions=copy.deepcopy(squad),purse=purse)
    _,pool=self.catalog.setup('mega_2026');all_players=self.catalog.unique(pool+[x for t in r['franchises'].values() for x in t['eligibleRoster']]);retained={x['key'] for t in r['franchises'].values() for x in t['squad']};r['pool']=prepare_pool([x for x in all_players if x['key'] not in retained],self.catalog.set_cards,mode=r['mode'])
   elif action=='release-player':
    if r['phase']!='lobby' or r['mode']!='retentions_2026':raise AuctionError('Release players before the replay auction starts.')
    key=body.get('key');contract=next((x for x in f['startingSquad'] if x['key']==key),None)
    if contract and any(x['key']==key for x in f['squad']):
     f['squad']=[x for x in f['squad'] if x['key']!=key];f['retentions']=[x for x in f['retentions'] if x['key']!=key];f['purse']=round(f['purse']+contract['price'],2)
     if not any(x['key']==key for x in r['pool']):r['pool']=prepare_pool(r['pool']+[copy.deepcopy(contract)],self.catalog.set_cards,mode=r['mode'])
   elif action in ('start','start-auction'):
    if r['phase']!='lobby':raise AuctionError('Auction already started.')
    self._start_auction(r,auto=False,force=bool(body.get('force')))
   elif action=='bid':
    if r['phase']!='room' or r['gavelCount']!=0 or r.get('paused') or not self.lot(r):raise AuctionError('This lot is not accepting bids.')
    if body.get('lotKey')!=self.lot(r)['key']:raise AuctionError('Refresh this lot before bidding.',409)
    if self.clock()>=r['timerStart']+r['bidTimer']:
     self._finish(r);self._commit(r);raise AuctionError('Bidding for this lot has closed.',409)
    try:amount=float(body.get('amount'))
    except (TypeError,ValueError):raise AuctionError('Enter a valid bid.')
    self._bid(r,p['team'],amount,p['name'])
   elif action=='set-bid-timer':
    value=body.get('timer')
    if value not in (5,10):raise AuctionError('Choose 5 or 10 seconds.')
    if r['gavelCount'] in (3,-1):raise AuctionError('Change the bid clock on the next player.')
    r.update(bidTimer=value,timerStart=self.clock())
    if r.get('paused'):r['_remaining']=value
   elif action=='next-lot':
    if r['phase']!='room' or r['gavelCount'] not in (3,-1):raise AuctionError('Resolve this lot first.')
    self._next(r)
   elif action=='skip-player':
    if r['phase']!='room' or not self.lot(r):raise AuctionError('No active auction.')
    if body.get('lotKey')!=self.lot(r)['key']:raise AuctionError('Refresh this lot before skipping.',409)
    self._request_control(r,dict(type='skip-player'))
   elif action=='skip-set':
    if r['phase']!='room' or not self.lot(r):raise AuctionError('No active auction.')
    self._request_control(r,dict(type='skip',set=self.lot(r)['set']))
   elif action=='end-auction':
    if r['phase']!='room':raise AuctionError('No active auction.')
    self._request_control(r,dict(type='end'))
   elif action=='accelerated-round':
    if r.get('leagueCode'):raise AuctionError('The league has launched; auction squads are locked.')
    if r['phase']!='summary' or not r.get('unsoldList'):raise AuctionError('No unsold players available for an accelerated round.')
    acc=[dict(x,set='ACC',category='ACC') for x in r['unsoldList']]
    r['unsoldList']=[];r['pool'].extend(acc);r['phase']='room';r['lotIndex']=len(r['pool'])-len(acc)-1;self._next(r)
    self._chat(r,f"Accelerated Round started with {len(acc)} unsold players!")
   elif action in ('pause','resume-clock'):
    if r['phase']!='room':raise AuctionError('No active auction.')
    if (action=='pause' and r.get('paused')) or (action=='resume-clock' and not r.get('paused')):return dict(ok=True,room=self.view(r))
    if action=='pause':
     deadline=r.get('_advanceAt') if r['gavelCount'] in (3,-1) else r['timerStart']+r['bidTimer']
     r['_remaining']=max(0,deadline-self.clock());r['paused']=True
    else:
     remaining=r.get('_remaining',r['bidTimer'])
     if r['gavelCount'] in (3,-1):
      r['_advanceAt']=self.clock()+remaining
     else:r['timerStart']=self.clock()-r['bidTimer']+remaining
     r['paused']=False;r['_aiAt']=self.clock()+1.5
   elif action in ('timeout','tick','ai-check','ping'):return dict(ok=True,room=self.view(r))
   else:raise AuctionError('Unknown auction action.')
   self._commit(r);return dict(ok=True,room=self.view(r))
