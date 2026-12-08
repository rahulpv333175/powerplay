"""Build a compact browser catalog and gzip sidecars; canonical audit data stays intact."""
import gzip,json,os,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIELDS=('ratingMethod','ratingSource','ratingArchiveSha256','ratingScope','ratingVersion','ratingModel','balanceVersion')
def write_changed(path,body):
 if path.exists() and path.read_bytes()==body:return
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
  f.write(body);temporary=f.name
 os.replace(temporary,path)
def build():
 data=json.loads((ROOT/'sim/data.json').read_text(encoding='utf-8'))
 modern=json.loads((ROOT/'app/auction-2026.mjs').read_text(encoding='utf-8').split('export const SEASON_2026 = ',1)[1].rstrip(';\n'))
 cards=[*data['cards'].values(),*modern['cards'].values()]
 shared={field:cards[0][field] for field in FIELDS if all(field in c and c[field]==cards[0].get(field) for c in cards)}
 for card in cards:
  for field in shared:card.pop(field)
 data.update(ratingMetadata=shared,auctionCards=modern['cards'],officialContracts2026=modern['finalSquads'],officialSquads2026={modern['franchises'][code]['name']:[p['key'] for p in squad] for code,squad in modern['finalSquads'].items()})
 write_changed(ROOT/'sim/runtime-data.json',json.dumps(data,ensure_ascii=False,separators=(',',':')).encode())
 for folder in ('app','sim'):
  for p in (ROOT/folder).rglob('*'):
   if p.is_file() and p.suffix in ('.js','.mjs','.json','.css','.html','.svg') and p.stat().st_size>1024:
    target=ROOT/'.data/static-gzip'/p.relative_to(ROOT)
    target=target.with_name(target.name+'.gz')
    if not target.exists() or target.stat().st_mtime_ns<p.stat().st_mtime_ns:
     write_changed(target,gzip.compress(p.read_bytes(),compresslevel=5,mtime=0))
     os.utime(target,None)
if __name__=='__main__':build()
