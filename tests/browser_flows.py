"""Development/CI browser checks. Uses only a disposable local room database."""
import os,re,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]

def click(page,action):page.locator(f'[data-action="{action}"]').click()
def auction(page):
 page.goto(BASE+'/app/')
 page.get_by_role('button',name='IPL Auction',exact=True).click()
 expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
def compare_and_plan(page):
 click(page,'tools-compare')
 for field,year in [('tools-compare-a','2025'),('tools-compare-b','2026')]:
  choice=page.locator(f'#{field} option').filter(has_text=re.compile(r'Gill.*'+year)).first
  page.locator('#'+field).select_option(choice.get_attribute('value'))
 click(page,'tools-compare-show');expect(page.locator('#tools-comparison')).to_contain_text('650');expect(page.locator('#tools-comparison')).to_contain_text('732')
 click(page,'close-sheet');click(page,'tools-shortlist');page.locator('#tools-budget').fill('3.5');click(page,'tools-add-target')
 expect(page.locator('.feature-body')).to_contain_text('Budget ₹3.50 Cr');click(page,'close-sheet')
 click(page,'tools-planner');expect(page.locator('.feature-body')).to_contain_text('Legal XII');click(page,'tools-save-lineup')
def solo(page):
 auction(page)
 page.locator('[data-action="auc-select-team"][data-code="SRH"]').click()
 compare_and_plan(page)
 click(page,'auc-start-room');click(page,'auc-end-auction')
 click(page,'auc-play-tournament');expect(page.get_by_role('button',name='Sim the league',exact=True)).to_be_visible()
 page.get_by_role('button',name='Quick result',exact=True).click();page.get_by_role('button',name='Quick result',exact=True).click()
 selected=page.get_by_role('button',name=re.compile(r'MD 2')).first;expect(selected).to_have_attribute('aria-pressed','true')
 assert selected.evaluate("e => getComputedStyle(e,'::after').content")== '"✓"'
 page.get_by_role('button',name='MD 1',exact=True).first.click();expect(page.get_by_role('button',name=re.compile(r'MD 1')).first).to_have_attribute('aria-pressed','true')
 expect(page.get_by_role('heading',name='Statistics',exact=True)).to_be_visible()
 expect(page.locator('#statistics-runs-table tbody tr')).to_have_count(5)
 page.get_by_role('button',name='Show top ten for Most runs',exact=True).click();expect(page.locator('#statistics-runs-table tbody tr')).to_have_count(10);expect(page.locator('#statistics-wickets-table tbody tr')).to_have_count(5)
 page.get_by_role('button',name='Show top five for Most runs',exact=True).click();expect(page.locator('#statistics-runs-table tbody tr')).to_have_count(5)
 page.set_viewport_size({'width':390,'height':844});page.get_by_role('tab',name='Statistics',exact=True).click()
 assert not page.locator('#statistics-runs-table').evaluate("t=>[...t.tBodies[0].rows].some(r=>r.querySelector('.statistic-player-identity').getBoundingClientRect().right>r.cells[2].getBoundingClientRect().left)"),'Player names overlap statistics'
 page.set_viewport_size({'width':1280,'height':900})
 page.get_by_role('button',name='Sim the league',exact=True).click()
 final=page.get_by_role('button',name='Sim to the final',exact=True)
 if final.is_visible():final.click()
 # The match tab owns the completed-season career entry.
 page.get_by_role('button',name='Next franchise season',exact=True).click()
 page.get_by_role('button',name='Continue to next season',exact=True).click()
 expect(page.locator('.feature-body')).to_contain_text('Season 2027')
 expect(page.locator('.feature-body')).to_contain_text('Pre-season contracts')
 click(page,'close-sheet');click(page,'tools-career');expect(page.locator('.feature-body')).to_contain_text('Season 2027');click(page,'close-sheet')
 page.set_viewport_size({'width':390,'height':844})
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'),'Mobile page overflows horizontally'
 page.set_viewport_size({'width':1280,'height':900})
def multiplayer(browser):
 host_context=browser.new_context();guest_context=browser.new_context();host=host_context.new_page();guest=guest_context.new_page()
 host.on('dialog',lambda dialog:dialog.accept())
 auction(host);click(host,'auc-multiplayer-hub');click(host,'auc-create-room')
 expect(host.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 code=re.search(r'Room ([A-Z0-9]{6})',host.locator('body').inner_text()).group(1)
 guest.goto(BASE+'/app/#auction-room='+code)
 guest.locator('#mp-join-name').fill('Guest')
 guest.locator('[data-action="auc-join-pick-team"][data-code="MI"]').click()
 click(guest,'auc-join-submit');expect(guest.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 click(guest,'auc-mp-toggle-ready');click(host,'auc-mp-start-auction')
 expect(host.locator('.auction-stage')).to_be_visible();expect(guest.locator('.auction-stage')).to_be_visible()
 click(host,'auc-bid');click(host,'auc-pause-room')
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 expect(guest.get_by_role('button',name='Pause clock',exact=True)).to_have_count(0)
 host.reload();host.get_by_role('button',name='IPL Auction',exact=True).click()
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 click(host,'tools-history');expect(host.locator('.feature-body')).to_contain_text('bid');click(host,'close-sheet')
 click(host,'auc-pause-room');click(host,'auc-end-auction')
 expect(host.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 expect(guest.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 click(host,'auc-squad-view');expect(host.get_by_role('button',name='Play IPL Tournament',exact=True)).to_be_visible()
 click(host,'tools-report');expect(host.locator('.feature-body')).to_contain_text('Contracted spending');click(host,'close-sheet')
 assert guest_context.request.get(BASE+'/api/auction/history?code='+code).status==401
 host_context.close();guest_context.close()

with tempfile.TemporaryDirectory() as folder:
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 BASE=f'http://127.0.0.1:{port}'
 env=os.environ|{'PORT':str(port),'POWERPLAY_DB_PATH':str(Path(folder)/'rooms.sqlite3')}
 with open(Path(folder)/'server.log','w') as log:
  process=subprocess.Popen([sys.executable,'-B','-X','utf8','server.py'],cwd=ROOT,env=env,stdout=log,stderr=log)
  try:
   for attempt in range(50):
    try:
     with urlopen(BASE+'/health',timeout=1):break
    except OSError:time.sleep(.1)
   else:raise RuntimeError('Test server did not start')
   with sync_playwright() as pw:
    browser=pw.chromium.launch();context=browser.new_context(viewport={'width':1280,'height':900});page=context.new_page();page.on('dialog',lambda dialog:dialog.accept());errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*3 left'))).to_be_visible();page.get_by_role('button',name=re.compile(r'Reroll:.*3 left')).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*2 left'))).to_be_visible();
    solo(page);assert not errors,errors;context.close();multiplayer(browser);browser.close()
   print('PASS: browser comparison, shortlist, planner, auction, tournament, career, mobile layout, two managers, reconnect and private history')
  finally:
   process.terminate();process.wait(timeout=10)
