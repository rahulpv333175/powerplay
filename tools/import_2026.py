import json,re,unicodedata,hashlib,subprocess,sys
from pathlib import Path
from build_simulation_model import profile
from rating_model import rate_player,load_evidence,MODEL_VERSION,RATING_METHOD
src=json.loads(Path(sys.argv[1] if len(sys.argv)>1 else 'tools/data/ipl_2026_auction_squads.json').read_text(encoding='utf-8'))
old=json.loads(subprocess.check_output(['node','--input-type=module','-e',"import * as a from './app/auction-data.js'; console.log(JSON.stringify(a));"],encoding='utf-8')); sim=json.loads(Path('sim/data.json').read_text(encoding='utf-8'))
def norm(n):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',n).lower())
lookup={}
for k,c in sim['cards'].items():
 for n in [c['name'],c.get('full','')]:
  if n and (norm(n) not in lookup or c['season']>lookup[norm(n)][1]['season']):lookup[norm(n)]=(k,c)
for p in old['ALL_PLAYERS_2026']:
 if p['key'] in sim['cards']:lookup[norm(p['name'])]=(p['key'],sim['cards'][p['key']])
alias={'mohammedshami':'mohammadshami','mohammedsiraj':'mohammedsiraj','quintondekock':'quintondekock'}
evidence=json.loads(Path('tools/data/cricsheet-ratings.json').read_text(encoding='utf-8')); stats=evidence['players']; card_stats=json.loads(Path('tools/data/cricsheet-card-stats.json').read_text(encoding='utf-8'));  names={norm(n):pid for n,pid in evidence['aliases'].items()}; cards={};fallback=[]
canonical_reg=json.loads(Path('tools/data/canonical-names.json').read_text(encoding='utf-8'))['players'] if Path('tools/data/canonical-names.json').exists() else {}
simulation=json.loads(Path('tools/data/simulation-evidence.json').read_text(encoding='utf8')) if Path('tools/data/simulation-evidence.json').exists() else None
if simulation and simulation['model']['archiveSha256']!=card_stats['archiveSha256']:raise ValueError('Rebuild simulation evidence for this archive with tools/build_simulation_model.py --apply before importing squads.')
CAPPED_INDIANS={norm(x) for x in [
 'Virat Kohli','Rohit Sharma','Jasprit Bumrah','Hardik Pandya','Suryakumar Yadav','Rishabh Pant','KL Rahul',
 'Shubman Gill','Ravindra Jadeja','Ravichandran Ashwin','Mohammed Shami','Mohammed Siraj','Arshdeep Singh',
 'Kuldeep Yadav','Yuzvendra Chahal','Axar Patel','Sanju Samson','Ishan Kishan','Shreyas Iyer','Tilak Varma',
 'Yashasvi Jaiswal','Rinku Singh','Ruturaj Gaikwad','Shivam Dube','Mukesh Kumar','Avesh Khan','Ravi Bishnoi',
 'Washington Sundar','Shardul Thakur','Deepak Chahar','Bhuvneshwar Kumar','Ishant Sharma','Ajinkya Rahane',
 'Venkatesh Iyer','Nitish Kumar Reddy','Abhishek Sharma','Harshit Rana','Varun Chakaravarthy','Khaleel Ahmed',
 'T Natarajan','Prasidh Krishna','Sai Sudharsan','Riyan Parag','Dhruv Jurel','Jitesh Sharma','Rajat Patidar',
 'Mayank Yadav','Umran Malik','Rahul Chahar','Krunal Pandya','Nitish Rana','Manish Pandey','Karun Nair',
 'Vijay Shankar','Jaydev Unadkat','Sandeep Sharma','Mohit Sharma','Harshal Patel','Devdutt Padikkal',
 'Prithvi Shaw','Sarfaraz Khan','Shahbaz Ahmed','Akash Deep','MS Dhoni','Dinesh Karthik','Shikhar Dhawan',
 'Cheteshwar Pujara','Wriddhiman Saha','Mayank Agarwal','Deepak Hooda','Rahul Tripathi','Navdeep Saini',
 'Chetan Sakariya','Kamlesh Nagarkoti','Shivam Mavi','Tushar Deshpande','Ramandeep Singh','sai kishore',
 'R Sai Kishore','Naman Dhir','Suyash Sharma','Ashutosh Sharma','Shashank Singh','Prabhsimran Singh',
 'V Kohli','RG Sharma','JJ Bumrah','HH Pandya','SA Yadav','RR Pant','RA Jadeja','R Ashwin','SV Samson',
 'AR Patel','YS Chahal','RD Gaikwad','S Dube','B Sai Sudharsan','YBK Jaiswal','SS Iyer','RK Singh',
 'NT Tilak Varma','KH Pandya','CV Varun','KK Ahmed','DL Chahar','SN Thakur','B Kumar','I Sharma',
 'AM Rahane','VR Iyer','NKR','NK Reddy','MP Yadav','N Rana','MK Pandey','KK Nair','V Shankar',
 'JD Unadkat','MM Sharma','HV Patel','D Padikkal','PP Shaw','SN Khan','S Dhawan','WP Saha',
 'MA Agarwal','DJ Hooda','RA Tripathi','NA Saini','RD Chahar','DC Jurel','JM Sharma','RM Patidar',
 'TU Deshpande'
]}
def is_uncapped(p,overseas,c):
 if p.get('category')=='Uncapped' or p.get('uncapped') is True:return True
 if p.get('category')=='Capped' or overseas:return False
 if c.get('overall') is None:return True
 candidates={norm(p['name']),norm(c.get('full','')),norm(c.get('name',''))}
 return not any(x in CAPPED_INDIANS for x in candidates if x)

def player(p):
 n=p['name'];match=lookup.get(norm(n)) or lookup.get(alias.get(norm(n),'')); role={'Batter':'batter','Wicket-Keeper':'batter','All-Rounder':'all-rounder','Bowler':'bowler'}.get(p.get('role'),'batter')
 if match:
  key,c=match;c=dict(c);key=c['id']+':2026';c['season']=2026
  if 'role' not in p: role=c['role']
 else:
  key='new'+hashlib.sha256(n.encode()).hexdigest()[:10]+':2026';fallback.append(n)
  c=dict(id=key.split(':')[0],name=n,full=n,season=2026,team='',role=role,overall=70,bat=70 if role!='bowler' else 30,bowl=70 if role!='batter' else None,rm=1,om=1,em=1,wm=1,pr=[1,1,1],po=[1,1,1],pe=[1,1,1],pw=[1,1,1],balls=0,bowl_balls=60 if role!='batter' else 0,runs=0,outs=0,wkts=0,conceded=0,styles=[],spots=[2,3,4] if role=='batter' else [5,6,7],kind='pace',type='right-arm pace',hand='R',mu={},vn={})
 pid=c.get('id')
 if pid not in stats:pid=names.get(norm(c.get('name',''))) or names.get(norm(n))
 archive_aliases=json.loads(Path('tools/data/player-aliases.json').read_text(encoding='utf-8'))
 if not pid:pid=names.get(norm(archive_aliases.get(n,'')))
 observed=evidence["seasons"].get(f"{pid}:2026")
 if observed:
  for field in ['bat','bowl','overall','ratingSource','ratingScope','ratingSeason','ratingProvisional','ratingBalls','ratingBowlBalls']:c[field]=observed[field]
  c['overall']=c['bat'] if role=='batter' else c['bowl'] if role=='bowler' else max((v for v in [c['bat'],c['bowl']] if v is not None),default=None)
  key=pid+':2026';c['id']=pid;c['ratingModel']=evidence['modelVersion'];c['ratingMatches']=evidence['matches'];c['lastPlayed']=2026

 else:
  c.update(ratingScope='season',ratingSeason=2026,ratingProvisional=True,ratingBalls=0,ratingBowlBalls=0,bat=None,bowl=None,overall=None,balls=0,runs=0,outs=0,bowl_balls=0,conceded=0,wkts=0,ratingSource='No deliveries in supplied archive')
 # Ratings and displayed statistics use the same season sample.
 season_stats=card_stats['seasons'].get(f"{pid}:2026",dict.fromkeys(['matches','innings','balls','runs','outs','fours','sixes','bowl_innings','bowl_balls','conceded','wkts'],0))
 if simulation:c.update(profile(simulation['phaseRecords'].get(f'{pid}:2026'),simulation['model'],role))
 c.update(season_stats,statsSource='Supplied Cricsheet archive',statsScope='IPL 2026',statsThrough=card_stats['throughDate'],statsAvailable=bool(season_stats['matches']))
 overseas=p.get('overseas'  ,c.get('overseas',False));wk=p.get('role')=='Wicket-Keeper' or c.get('wk',False)
 cid=c.get('id',key.split(':')[0])
 reg=canonical_reg.get(cid,{})
 display_name=reg.get('canonical') or c.get('full') or n
 aliases=sorted(set(reg.get('aliases',[]))|{n,display_name,c.get('name','')}- {''})
 cards[key]={**c,'full':display_name,'aliases':aliases,'country':p.get('nationality') or c.get('country') or 'Unknown','role':role,'overseas':overseas,'wk':wk,'team':src['franchises'].get(p.get('team'),{}).get('name',c.get('team',''))}
 cat=p.get('set') or ('WK1' if wk else ('SP1' if c.get('kind')=='spin' else 'FA1') if role=='bowler' else 'AL1' if role=='all-rounder' else 'BA1')
 base_by_name={norm(x['name']):x['basePrice'] for x in old['ALL_PLAYERS_2026'] if x.get('basePrice')}
 base_by_id={x['key'].split(':')[0]:x['basePrice'] for x in old['ALL_PLAYERS_2026'] if x.get('basePrice') and ':' in x.get('key','')}
 for x in src['auctionSold']+src['auctionUnsold']:
  if x.get('basePriceCr'):base_by_name.setdefault(norm(x['name']),x['basePriceCr'])
 uncapped=is_uncapped(p,overseas,c)
 bp=p.get('basePriceCr') or base_by_name.get(norm(n)) or base_by_name.get(norm(c.get('full',''))) or base_by_id.get(c.get('id','')) or (0.3 if uncapped else (2.0 if p.get('priceCr',p.get('soldPriceCr',0))>=2.0 else 1.0))
 return dict(key=key,name=display_name,aliases=aliases,role=role,overseas=overseas,isWK=wk,overall=c.get('overall'),bat=c.get('bat'),bowl=c.get('bowl'),styles=c.get('styles',[]),price=p.get('priceCr',p.get('soldPriceCr',0)),basePrice=bp,category=cat,set=cat,uncapped=uncapped)
franchises={};final={}
for code,meta in src['franchises'].items():
 f=dict(old['DEFAULT_FRANCHISES'][code]);roster=[player(p) for p in src['squads'] if p['team']==code]; retained=[player(p) for p in src['squads'] if p['team']==code and p['status']!='Auction Bought']
 f.update(startingSquad=retained,startingPurse=round(125-meta['retainedSpend'],2),eligibleRoster=roster)
 franchises[code]=f;final[code]=roster
for r in src['replacements']:
 if r['replacementPlayer']=='—':continue
 team=final[r['team']]; prior=next((p for p in team if p['name']==r['withdrawnPlayer']),None)
 if prior:
  replacement=player(dict(name=r['replacementPlayer'],role={'batter':'Batter','bowler':'Bowler','all-rounder':'All-Rounder'}[prior['role']],overseas=(lookup.get(norm(r['replacementPlayer']),('',{}))[1].get('overseas',prior['overseas'])),priceCr=r['replacementPriceCr'],team=r['team']))
  team[team.index(prior)]=replacement
pool=[player(p) for p in src['auctionSold']]+[player(p) for p in src['auctionUnsold']]
# Expand recent IPL auction players; historical cards remain available to the single-player draft.
byid={c['id']:c for c in sim['cards'].values()}
for pid,r in stats.items():
 if r['lastSeason']<2024:continue
 c=byid.get(pid,{})
 role=(c.get('role') if c.get('role') in ('batter','bowler','all-rounder') else None) or ('bowler' if r['bowl_balls']>r['balls']*2 else 'all-rounder' if r['bowl_balls']>=60 else 'batter')
 lookup[norm(r['name'])]=(pid+':2026',{**dict(id=pid,name=r['name'],full=c.get('full',r['name']),season=2026,team=r['team'],role=role,styles=[],pr=[1,1,1],po=[1,1,1],pe=[1,1,1],pw=[1,1,1],spots=[2,3,4] if role=='batter' else [5,6,7],kind='pace',type='right-arm pace',hand='R',mu={},vn={}),**c})
 pool.append(player(dict(name=r['name'],role={'batter':'Batter','bowler':'Bowler','all-rounder':'All-Rounder'}[role],overseas=c.get('overseas',False))))
for p in old['ALL_PLAYERS_2026']:pool.append(player(dict(name=p['name'],role={'batter':'Batter','bowler':'Bowler','all-rounder':'All-Rounder'}[p['role']],overseas=p['overseas'],basePriceCr=p.get('basePrice'))))
# Official franchise ownership wins over historical/free-agent card metadata.
for code in franchises:
 for p in franchises[code]['startingSquad'] + final[code]:
  cards[p['key']].update(team=franchises[code]['name'],role=p['role'],wk=p['isWK'],full=p['name'],overseas=p['overseas'])
canonical={c['id']:c['role'] for c in sim['cards'].values() if c['season']==2026}
for c in cards.values():
 if c['id'] in canonical:c['role']=canonical[c['id']]
 c['overall']=c['bat'] if c['role']=='batter' else c['bowl'] if c['role']=='bowler' else max((v for v in (c['bat'],c['bowl']) if v is not None),default=None)
 c.update(rate_player(load_evidence(),c['id'],2026,c['role']))
for p in pool + [p for squad in final.values() for p in squad] + [p for f in franchises.values() for p in f['startingSquad'] + f['eligibleRoster']]:
 c=cards[p['key']]
 p.update(bat=c['bat'],bowl=c['bowl'],overall=c['overall'],overseas=c['overseas'],role=c['role'])
unique=lambda ps:list({p['key']:p for p in reversed(ps)}.values())
result=dict(cap=125,franchises=franchises,finalSquads=final,pool=unique(pool),cards=cards,unratedPlayers=sorted({c['full'] for c in cards.values() if c['overall'] is None}),ratingMethod=RATING_METHOD,ratingModel=MODEL_VERSION)
Path('app/auction-2026.mjs').write_text('// Generated from supplied squads and Cricsheet deliveries. No evidence means unrated.\nexport const SEASON_2026 = '+json.dumps(result,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
print('Generated',len(cards),'cards; unrated',len(result['unratedPlayers']));print('MI starting purse',franchises['MI']['startingPurse'])

# Apply the same ownership corrections and team-season gameplay floors as every rebuild.
subprocess.run([sys.executable,str(Path(__file__).with_name("rate_cricsheet.py"))],check=True)
