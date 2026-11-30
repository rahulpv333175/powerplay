"""Development/CI browser checks. Uses only a disposable local room database."""
import os,re,secrets,socket,subprocess,sys,tempfile,time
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
 page.locator('#tools-compare-search').fill('Gill')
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
 click(page,'auc-start-room');click(page,'auc-end-auction');click(page,'auc-end-auction-confirm')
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
def pool_and_rtm(browser):
 context=browser.new_context(viewport={'width':1280,'height':900});page=context.new_page();errors=[]
 page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
 page.on('dialog',lambda dialog:dialog.accept())
 auction(page);click(page,'auc-mode-screen');page.locator('button[data-action="auc-select-mode"][data-mode="mega_2026"]').click()
 click(page,'auc-view-pool');expect(page.locator('#auc-pool-count')).to_have_text('360');expect(page.locator('.auction-pool-player')).to_have_count(360)
 page.locator('#auc-pool-search').fill('not-a-real-player');expect(page.locator('.auction-pool-empty')).to_be_visible();expect(page.locator('#auc-pool-count')).to_have_text('0')
 click(page,'auc-clear-pool');expect(page.locator('.auction-pool-player')).to_have_count(360)
 page.locator('[data-action="auc-pool-set"][data-set="SP1"]').click();expect(page.locator('.auction-pool-set h3')).to_contain_text('Spinners')
 click(page,'auc-clear-pool');page.locator('#auc-pool-search').fill('Rashid');expect(page.locator('.auction-pool-player')).to_have_count(1)
 page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
 page.screenshot(path=None);page.set_viewport_size({'width':1280,'height':900});click(page,'close-sheet')
 # Seed only this disposable browser with a real Mega contract's RTM situation.
 fixture=page.evaluate("""() => {
   const s=JSON.parse(localStorage.getItem('powerplay_auction_v9'));
   const eligible=new Set(s.franchises.MI.eligibleRoster.map(p=>p.key));
   const player=s.pool.find(p=>eligible.has(p.key));
   const next=s.pool.find(p=>p.key!==player.key && p.set!==player.set);
   Object.assign(s,{userTeam:'MI',phase:'room',pool:[player,next],lotIndex:0,currentBid:player.basePrice,leadingTeam:'CSK',gavelCount:0,history:[{type:'bid',key:player.key,text:'CSK bidding for '+player.name}],soldList:[],unsoldList:[],events:[],sound:false});
   localStorage.setItem('powerplay_auction_v9',JSON.stringify(s));return {name:player.name,key:player.key,price:player.basePrice};
 }""")
 page.goto(BASE+'/app/');expect(page.get_by_role('button',name='IPL Auction',exact=True)).to_be_visible();page.clock.install();page.get_by_role('button',name='IPL Auction',exact=True).click()
 expect(page.locator('#auc-set-progress')).to_contain_text('Set ')
 page.clock.fast_forward(11000);expect(page.get_by_role('dialog',name='Right to Match')).to_be_visible()
 # Reload during the decision, preserving the original deadline and manager's options.
 page.reload();page.clock.run_for(2500);page.get_by_role('button',name='IPL Auction',exact=True).click();expect(page.get_by_role('dialog',name='Right to Match')).to_be_visible()
 click(page,'auc-rtm-use');expect(page.locator('#auc-feed-list')).to_contain_text(fixture['name']);expect(page.locator('#auc-feed-list')).to_contain_text('Sold to MI')
 page.clock.fast_forward(3000);expect(page.locator('#auc-feed-list')).to_contain_text(fixture['name']);expect(page.locator('.auctioneer-status')).to_contain_text('Lot #2')
 click(page,'auc-view-pool');sale=page.locator('.auction-pool-player').filter(has_text=fixture['name']);expect(sale).to_contain_text('Sold to MI');page.clock.run_for(400);page.screenshot(path=None);click(page,'close-sheet')
 assert not errors,errors
 context.close()

def draft_multiplayer_and_reference_pages(browser):
 contexts=[browser.new_context(),browser.new_context()];host,guest=[c.new_page() for c in contexts];errors=[]
 for page in [host,guest]:page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
 host.goto(BASE+'/app/');host.locator('[data-action="account"]').first.click();expect(host.get_by_role('dialog',name='Account')).to_contain_text('Player Profile');click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="go"][data-s="players"]').click();host.locator('#p-q').fill('Varun');host.locator('[data-action="peek"]').first.click();expect(host.locator('#sheet')).to_be_visible();click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="go"][data-s="teams"]').click();host.locator('[data-action="official-roster"]').first.click();expect(host.locator('#sheet')).to_contain_text('2026');click(host,'close-sheet');host.locator('[data-action="alltime-roster"]').first.click();expect(host.locator('#sheet')).to_be_visible();click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="o-open"]').click();host.locator('#o-name').fill('Browser Alice');click(host,'o-create');expect(host.locator('h1.code')).to_be_visible();code=host.locator('h1.code').inner_text().strip()
 guest.goto(BASE+'/app/#room-'+code);guest.locator('#o-name').fill('Browser Bob');click(guest,'o-join');expect(host.locator('body')).to_contain_text('Browser Bob');click(host,'o-start')
 for turn in range(24):
  actor=None
  for attempt in range(100):
   for page in [host,guest]:
    if page.locator('.turnbar.mine').count() and page.locator('[data-action="o-inspect"]:not(.blocked)').count():actor=page;break
   if actor:break
   time.sleep(.02)
  assert actor is not None,'Draft has no legal current pick'
  row=actor.locator('button[data-action="o-roster"]').filter(has_text='(you)');before=int(row.locator('.pos').inner_text())
  actor.locator('[data-action="o-inspect"]:not(.blocked)').first.click();actor.locator('[data-action="o-pick"]').first.click()
  if turn<23:expect(row.locator('.pos')).to_have_text(str(before+1))
  else:expect(actor.locator('[data-action="o-ready"]')).to_be_visible()
 for page in [host,guest]:expect(page.locator('[data-action="o-ready"]')).to_be_visible();click(page,'o-ready')
 expect(host.locator('[data-action="o-sim-all"]')).to_be_visible();click(host,'o-sim-all');expect(host.locator('[data-action="o-rematch"]')).to_be_visible(timeout=20000)
 click(host,'menu');host.locator('#sheet [data-action="records"]').click();expect(host.get_by_role('heading',name='Recent rooms',exact=True)).to_be_visible();expect(host.locator('body')).to_contain_text('Browser Bob')
 assert not errors,errors
 for context in contexts:context.close()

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
 click(guest,'auc-mp-toggle-ready');click(host,'auc-mp-start-auction');click(host,'auc-mp-start-confirm')
 expect(host.locator('.auction-stage')).to_be_visible();expect(guest.locator('.auction-stage')).to_be_visible()
 expect(guest.locator('[data-action="auc-skip-player"]')).to_have_count(0)
 click(host,'auc-skip-player')
 for page in [host,guest]:
  expect(page.locator('.auctioneer-status')).to_contain_text('Lot #2')
  expect(page.locator('#auc-feed-list')).to_contain_text('Recent unsold players')
 click(host,'auc-bid');click(host,'auc-pause-room')
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 expect(guest.get_by_role('button',name='Pause clock',exact=True)).to_have_count(0)
 host.reload();host.get_by_role('button',name='IPL Auction',exact=True).click()
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 click(host,'tools-history');expect(host.locator('.feature-body')).to_contain_text('bid');click(host,'close-sheet')
 click(host,'auc-pause-room');click(host,'auc-end-auction');click(host,'auc-end-auction-confirm')
 expect(host.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 expect(guest.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 click(host,'auc-squad-view');expect(host.get_by_role('button',name='Play IPL Tournament',exact=True)).to_be_visible()
 click(host,'tools-report');expect(host.locator('.feature-body')).to_contain_text('Contracted spending');click(host,'close-sheet')
 assert guest_context.request.get(BASE+'/api/auction/history?code='+code).status==401
 host_context.close();guest_context.close()

with tempfile.TemporaryDirectory() as folder:
 for attempt in range(100):
  with socket.socket() as sock:
   try:sock.bind(('127.0.0.1',49152+secrets.randbelow(16000)));port=sock.getsockname()[1];break
   except OSError:continue
 else:raise RuntimeError('No free browser-safe test port')
 BASE=f'http://127.0.0.1:{port}'
 print('Browser test server:',BASE,flush=True)
 env=os.environ|{'PORT':str(port),'POWERPLAY_DB_PATH':str(Path(folder)/'rooms.sqlite3'),'POWERPLAY_ONLINE_DB_PATH':str(Path(folder)/'online.sqlite3')}
 with open(Path(folder)/'server.log','w') as log:
  process=subprocess.Popen([getattr(sys,'_base_executable',sys.executable),'-B','-X','utf8','server.py'],cwd=ROOT,env=env,stdout=log,stderr=log)
  try:
   for attempt in range(50):
    try:
     with urlopen(BASE+'/health',timeout=1):break
    except OSError:time.sleep(.1)
   else:raise RuntimeError('Test server did not start')
   with sync_playwright() as pw:
    browser=pw.chromium.launch();context=browser.new_context(viewport={'width':1280,'height':900});page=context.new_page();page.on('dialog',lambda dialog:dialog.accept());errors=[];page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
    page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*3 left'))).to_be_visible();page.get_by_role('button',name=re.compile(r'Reroll:.*3 left')).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*2 left'))).to_be_visible();
    selected=sys.argv[1:]
    if not selected or '--solo' in selected:
     print('Checking solo auction and career',flush=True);solo(page);assert not errors,errors
    context.close()
    if not selected or '--pool' in selected:
     print('Checking player pool and RTM refresh',flush=True);pool_and_rtm(browser)
    if not selected or '--multiplayer' in selected:
     print('Checking multiplayer auction',flush=True);multiplayer(browser)
    if not selected or '--online' in selected:
     print('Checking profiles, squads, players and full multiplayer draft/series',flush=True);draft_multiplayer_and_reference_pages(browser)
    browser.close()
   print('PASS: browser comparison, shortlist, planner, auction, tournament, career, mobile layout, two managers, reconnect and private history')
  finally:
   process.terminate();process.wait(timeout=10)
