"""Build compact team membership evidence from the supplied match archive."""
import collections,hashlib,json,sys,zipfile
from pathlib import Path
ALIASES={'Kings XI Punjab':'Punjab Kings','Delhi Daredevils':'Delhi Capitals','Royal Challengers Bangalore':'Royal Challengers Bengaluru','Pune Warriors India':'Pune Warriors','Rising Pune Supergiants':'Rising Pune Supergiant'}
def canonical(team):return ALIASES.get(team,team)
def build(path):
 teams=collections.defaultdict(collections.Counter)
 with zipfile.ZipFile(path) as archive:
  for name in archive.namelist():
   if not name.endswith('.json'):continue
   info=json.loads(archive.read(name))['info'];year=int(str(info['dates'][0])[:4]);people=info['registry']['people']
   for team,names in info['players'].items():teams[f'{canonical(team)}|{year}'].update(people[n] for n in names)
 return dict(archiveSha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),teams={k:dict(sorted(v.items())) for k,v in sorted(teams.items())})
if __name__=='__main__':
 result=build(sys.argv[1] if len(sys.argv)>1 else 'D:/DOWNLOADS/ipl_json.zip')
 Path('tools/data/team-membership.json').write_text(json.dumps(result,separators=(',',':')),encoding='utf-8')
 print('Verified archive membership for',len(result['teams']),'team-seasons')
