"""Run the actual catalog pipeline twice in a disposable checkout of its inputs."""
import json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class CatalogRebuild(unittest.TestCase):
 def test_actual_rebuild_audits_and_does_not_compound_ratings(self):
  with tempfile.TemporaryDirectory() as folder:
   target=Path(folder)
   for name in ('tools','tools/data','sim','app','docs'):(target/name).mkdir(parents=True,exist_ok=True)
   for source in (ROOT/'tools').glob('*.py'):shutil.copy2(source,target/'tools'/source.name)
   for source in (ROOT/'tools/data').iterdir():
    if source.is_file():shutil.copy2(source,target/'tools/data'/source.name)
   for name in ('online_service.py','online_rules.py','db_store.py','sim/data.json','app/auction-2026.mjs'):shutil.copy2(ROOT/name,target/name)
   def catalogs():
    return (json.loads((target/'sim/data.json').read_text(encoding='utf8')),json.loads((target/'app/auction-2026.mjs').read_text(encoding='utf8').split('export const SEASON_2026 = ',1)[1].rstrip(';\n')))
   before=catalogs()
   for _ in range(2):
    result=subprocess.run([sys.executable,'-B','-X','utf8','tools/rate_cricsheet.py'],cwd=target,env=os.environ|{'DATABASE_URL':''},capture_output=True,text=True,encoding='utf8',timeout=120)
    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
    self.assertEqual(catalogs(),before,'The rebuild changed existing membership, statistics or ratings')
    self.assertEqual(json.loads((target/'docs/TEAM_SEASON_AUDIT.json').read_text())['errors'],[])
    self.assertEqual(json.loads((target/'tools/data/rating-audit.json').read_text())['errors'],[])
    self.assertTrue((target/'sim/runtime-data.json').exists())

if __name__=='__main__':unittest.main()
