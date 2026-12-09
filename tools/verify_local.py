"""Run Powerplay checks against disposable local data, without deployment or sign-in."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'docs'/'local-verification'
OUTPUT.mkdir(parents=True,exist_ok=True)
python_tests=['test_team_balance.py','test_static_assets.py','test_draft_offers.py','test_draft_timeout.py','test_admin_http.py','test_positions.py','auction_2026_server.py','test_auction_http.py','test_online_http.py','test_online_service.py','test_parallel_simulation.py','test_ratings.py','test_card_stats.py','test_stabilization.py']
node_tests=['team-balance.mjs','playback-render.mjs','runtime-data.mjs','draft-timeout.mjs','auction-2026.mjs','auction-sets.mjs','card-stats.mjs','franchise-theme.mjs','positions.mjs','simulation.mjs','season-statistics.mjs','solo-save.mjs','simulation-calibration.mjs','stabilization.mjs']
node_tests.append('online-actions.mjs')
node_tests.append('saved-game.mjs')
python_tests.append('test_remaining_reliability.py')
python_tests.append('test_catalog_rebuild.py')
python_tests.append('test_diagnostics.py')
python_tests.append('test_version_guide.py')
node_tests.append('ux-failsafes.mjs')
node_tests.append('simulation-variety.mjs')
checks=[(name,[sys.executable,'-B','-X','utf8','tests/'+name],{}) for name in python_tests]
checks.append(('team-season-audit',[sys.executable,'-B','-X','utf8','tools/audit_team_seasons.py'],{}))
checks.append(('rating-audit',[sys.executable,'-B','-X','utf8','tools/audit_ratings.py'],{}))
checks.extend((name,['node','tests/'+name]+(['--check'] if name=='simulation-calibration.mjs' else []),{}) for name in node_tests)
checks.extend(('browser-'+name,[sys.executable,'-B','-X','utf8','tests/browser_flows.py'],{'POWERPLAY_BROWSER':name}) for name in ('chromium','firefox','webkit'))
checks.append(('browser-sync-chromium',[sys.executable,'-B','-X','utf8','tests/browser_sync.py'],{'POWERPLAY_BROWSER':'chromium','POWERPLAY_SYNC_USERS':'10'}))
checks.append(('browser-navigation-soak',[sys.executable,'-B','-X','utf8','tests/browser_flows.py','--soak'],{'POWERPLAY_BROWSER':'chromium'}))
results=[]
for name,command,extra in checks:
    with tempfile.TemporaryDirectory() as folder:
        env=os.environ|{'DATABASE_URL':'','SUPABASE_URL':'','SUPABASE_ANON_KEY':'','EMAIL_SIGNIN':'','POWERPLAY_DB_PATH':str(Path(folder)/'auction.db'),'POWERPLAY_ONLINE_DB_PATH':str(Path(folder)/'online.db'),'POWERPLAY_ADMIN_DB_PATH':str(Path(folder)/'admin.db')}|extra
        started=time.perf_counter()
        try:
            run=subprocess.run(command,cwd=ROOT,env=env,text=True,encoding='utf-8',errors='replace',stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
            code,output=run.returncode,run.stdout
        except subprocess.TimeoutExpired as error:
            code,output=124,str(error)
        output=re.sub(r'([?&]token=)[^&\s"]+',r'\1[redacted]',output)
        (OUTPUT/(name+'.log')).write_text(output,encoding='utf-8')
        count=re.search(r'Ran (\d+) tests? in',output)
        result=dict(name=name,command=command[1:] if command[0]==sys.executable else command,exitCode=code,seconds=round(time.perf_counter()-started,3),tests=int(count[1]) if count else None,log=name+'.log')
        results.append(result)
        (OUTPUT/'results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
        print(f"{'PASS' if code==0 else 'FAIL'} {name}: {result['seconds']}s",flush=True)
        if code:print(output[-3500:],flush=True)
print(f"{sum(r['exitCode']==0 for r in results)}/{len(results)} local checks passed",flush=True)
sys.exit(any(r['exitCode'] for r in results))
