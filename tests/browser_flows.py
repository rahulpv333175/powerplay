"""Development/CI browser checks. Uses only a disposable local room database."""
import os,re,secrets,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]

OBSERVED_ERRORS=[]
EXPECTED_FAILURES=[]
def page_for(context,expected_statuses=(401,),expected_requests=None):
 page=context.new_page()
 def console(message):
  if message.type!='error':return
  detail=message.text
  if expected_requests and any(r.url == (message.location.get('url') or '') for r in expected_requests):
   EXPECTED_FAILURES.append(detail);return
  if any(str(status) in detail for status in expected_statuses) or 'favicon.ico' in (message.location.get('url') or ''):EXPECTED_FAILURES.append(detail)
  else:OBSERVED_ERRORS.append('console: '+detail)
 def failed(request):
  if expected_requests is not None and request in expected_requests:
   EXPECTED_FAILURES.append('Deliberately failed request: '+request.url);return
  detail=request.failure or ''
  if not any(word in detail.lower() for word in ('abort','cancel','ns_binding')):OBSERVED_ERRORS.append('network: '+request.url+' '+detail)
 def response(value):
  if value.status>=500 and value.status not in expected_statuses:OBSERVED_ERRORS.append(f'HTTP {value.status}: '+value.url)
 page.on('console',console);page.on('requestfailed',failed);page.on('response',response)
 return page

def click(page,action):page.locator(f'[data-action="{action}"]').click()

def join_name(page,name):
 try:
  page.locator('#mp-join-name').fill(name);page.wait_for_timeout(400);expect(page.locator('#mp-join-name')).to_have_value(name)
 except Exception:
  print('INVITE FAILURE URL:',page.url,flush=True)
  print('INVITE FAILURE SCREEN:',page.locator('body').inner_text(),flush=True)
  print('INVITE FAILURE ERRORS:',OBSERVED_ERRORS,flush=True)
  page.screenshot(path=str(ROOT/'scratch'/'auction-invite-failure.png'))
  raise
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

def visual_polish(browser):
 context=browser.new_context(viewport={'width':1280,'height':900});page=page_for(context)
 auction(page)
 note=page.locator('.auction-pool-note');expect(note).not_to_have_attribute('open','')
 note.locator('summary').click();expect(note.locator('p')).to_be_visible();note.locator('summary').click()
 for width in (1280,390,320):
  page.set_viewport_size({'width':width,'height':900 if width==1280 else 844})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Auction hub horizontal overflow'
  primary=page.locator('.auction-hub-actions > .primary');expect(primary).to_be_visible()
  assert page.locator('.auction-hero .btn.primary').count()==2,'Only the main action and selected bid clock should be emphasized'
  if width<640:
   assert primary.bounding_box()['height']>=44
   assert primary.bounding_box()['width']>=page.locator('.auction-hub-actions').bounding_box()['width']-2,'Main action should occupy its own mobile row'
  page.screenshot(path=str(ROOT/'scratch'/f'polished-hub-{browser.browser_type.name}-{width}.png'),full_page=True)
 click(page,'auc-start-room');expect(page.locator('[data-action="auc-end-auction"]')).to_be_visible()
 context.close();print('PASS: calm auction hierarchy, optional pool details, clear main action and no overflow at 320/390/1280px',flush=True)
def solo(page):
 auction(page)
 page.locator('[data-action="auc-select-team"][data-code="SRH"]').click()
 compare_and_plan(page)
 click(page,'auc-start-room');click(page,'auc-end-auction');click(page,'auc-end-auction-confirm')
 click(page,'auc-play-tournament');expect(page.get_by_role('button',name='Sim the league',exact=True)).to_be_visible()
 page.get_by_role('button',name='Quick result',exact=True).click();page.get_by_role('button',name='Quick result',exact=True).click()
 page.reload();click(page,'resume');expect(page.get_by_role('button',name='Sim the league',exact=True)).to_be_visible()
 selected=page.locator("[data-matchday-select]").first;expect(selected).to_have_value("1")
 selected.select_option("0");expect(page.locator("[data-matchday-select]").first).to_have_value("0")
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
def single_player_draft(browser):
 context=browser.new_context(viewport={'width':1280,'height':900});page=page_for(context);errors=[]
 page.on('pageerror',lambda e:errors.append(e.stack));page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click()
 page.set_viewport_size({'width':320,'height':720})
 for i in range(12):
  expect(page.locator('.packhead h3')).to_contain_text(f'Pick {i+1} of 12')
  expect(page.locator('.rolling')).to_have_count(0)
  if i==0:assert page.locator('.rerollbtn').bounding_box()['x']+page.locator('.rerollbtn').bounding_box()['width']<=321,'Reroll is clipped on a narrow phone'
  page.locator('[data-action="inspect"]:not(.blocked)').first.click()
  if i==0:
   expect(page.locator('#sheet .sheet-in')).to_be_focused()
   assert page.locator('.statgrid').first.evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length") == 2,'Card statistics are too narrow'
  page.locator('[data-action="pick"]:not([disabled])').first.click()
  if i==0:page.set_viewport_size({'width':1280,'height':900})
 expect(page.locator('[data-action="start-season"]')).to_be_visible();page.wait_for_timeout(500)
 if page.locator('#sheet').is_visible():page.locator('#sheet [data-action="close-sheet"]').first.click()
 click(page,'start-season');click(page,'play')
 page.set_viewport_size({'width':320,'height':720})
 page.wait_for_timeout(1500);click(page,'pause-match')
 paused=page.locator('#m-flash').inner_text()
 page.evaluate("window.__ballChanges=0;new MutationObserver(()=>window.__ballChanges++).observe(document.querySelector('#m-flash'),{childList:true,subtree:true})")
 page.wait_for_timeout(1500)
 assert page.locator('#m-flash').inner_text()==paused and page.evaluate('window.__ballChanges')==0,'Paused ball refreshed'
 checkpoint=page.evaluate('JSON.parse(localStorage.getItem("powerplay-playback-v2")).at(-1)')
 page.reload();click(page,'resume');expect(page.locator('#pause-match')).to_have_text('Resume')
 assert page.locator('#m-flash').inner_text()==paused
 assert page.evaluate('JSON.parse(localStorage.getItem("powerplay-playback-v2")).at(-1).index')==checkpoint['index'],'Refresh lost delivery position'
 page.wait_for_timeout(500);assert page.locator('#m-flash').inner_text()==paused
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile match overflows'
 page.screenshot(path=str(ROOT/'scratch'/'mobile-match-paused.png'),full_page=True)
 click(page,'pause-match')
 page.evaluate('Object.defineProperty(document,"hidden",{configurable:true,value:true});document.dispatchEvent(new Event("visibilitychange"))')
 hidden=page.locator('#feed').inner_text();page.wait_for_timeout(1000);assert page.locator('#feed').inner_text()==hidden,'Hidden playback advanced'
 page.evaluate('delete document.hidden;document.dispatchEvent(new Event("visibilitychange"))')
 click(page,'skip');expect(page.locator('[data-action="after-match"]')).to_be_visible()
 page.reload();click(page,'resume');expect(page.locator('[data-action="after-match"]')).to_be_visible()
 expect(page.locator('#verdict.rise')).to_have_count(0)
 page.wait_for_timeout(1500);expect(page.locator('#sheet')).to_be_hidden()
 winner=page.locator('#m-win .mc-prob span').filter(has_text='100%').inner_text().replace('100%','').strip()
 assert winner.lower() in page.locator('#m-flash').inner_text().lower(),'Result and win predictor disagree'
 page.evaluate("window.__resultChanges=0;new MutationObserver(()=>window.__resultChanges++).observe(document.querySelector('#m-flash'),{childList:true,subtree:true})")
 page.wait_for_timeout(1200)
 assert page.evaluate('window.__resultChanges')==0,'Completed result keeps refreshing'
 page.locator('[data-action="scorecard"][data-watch="1"]').click();expect(page.locator('#sheet')).to_contain_text('Player of the Match');click(page,'close-sheet')
 click(page,'view-summary');summary_dialog=page.get_by_role('dialog',name='Match summary',exact=True);expect(summary_dialog).to_be_visible()
 summary_dialog.get_by_role('button',name='Continue',exact=True).click()
 page.get_by_role('dialog',name='Match post',exact=True).get_by_role('button',name='Close',exact=True).click();click(page,'after-match')
 click(page,'sim-all');click(page,'sim-all');expect(page.get_by_role('heading',name='Champions',exact=True)).to_be_visible()
 page.locator('[data-matchday-select]').first.select_option('0');expect(page.locator('[data-matchday-select]').first).to_have_value('0')
 page.locator('[data-matchday-select]').first.select_option('playoffs');expect(page.locator('[data-matchday-select]').first).to_have_value('playoffs')
 page.locator('[data-matchday-select]').first.select_option('final');expect(page.locator('[data-matchday-select]').first).to_have_value('final')
 page.reload();click(page,'resume');expect(page.get_by_role('heading',name='Champions',exact=True)).to_be_visible()
 click(page,'menu');page.locator('#sheet [data-action="o-open"]').click()
 page.locator('#o-name').fill('Side Room');click(page,'o-create');expect(page.locator('h1.code')).to_be_visible()
 click(page,'menu');page.locator('#sheet [data-action="home"]').click();click(page,'resume')
 expect(page.get_by_role('heading',name='Champions',exact=True)).to_be_visible()
 click(page,'review');expect(page.get_by_role('dialog')).to_be_visible();click(page,'close-sheet')
 assert not errors,errors
 print('PASS: full solo draft (12 legal picks), season, ball playback, scorecard/MOTM, playoffs, final and saved-game restoration',flush=True);context.close()

def control_regressions(browser):
 context=browser.new_context();page=page_for(context,expected_statuses=(409,503))
 page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 held_config=[];held=[];held_create=[]
 flags={'config':True,'session':True,'create':False,'leave':False}
 page.route('**/api/config',lambda route:held_config.append(route) if flags['config'] else route.continue_())
 page.route('**/api/session',lambda route:held.append(route) if flags['session'] else route.continue_())
 page.route('**/api/rooms',lambda route:held_create.append(route) if flags['create'] else route.continue_())
 page.route('**/api/rooms/*/act',lambda route:route.fulfill(status=503 if flags['leave']=='server' else 409,json={'error':'Test: leave was refused','reference':'testref'}) if flags['leave'] and route.request.post_data_json['action']['type']=='leave' else route.continue_())
 click(page,'account');expect(page.get_by_role('dialog')).to_contain_text('One moment')
 page.keyboard.press('Escape');click(page,'menu')
 flags['config']=False
 for route in held_config:route.continue_()
 page.wait_for_timeout(200)
 expect(page.get_by_role('dialog',name='Menu',exact=True)).to_be_visible()
 click(page,'close-sheet');page.locator('[data-action="o-open"]').first.click();page.locator('#o-name').fill('Rapid Host')
 page.evaluate("()=>{const b=document.querySelector('[data-action=\"o-create\"]');b.click();b.click();}")
 page.wait_for_timeout(300)
 count=len(held)
 flags['session']=False
 for route in held:route.continue_()
 assert count==1,f'Double Create sent {count} session requests'
 expect(page.locator('h1.code')).to_be_visible()
 code=page.locator('h1.code').inner_text().strip()
 flags['leave']=True
 click(page,'o-leave');expect(page.locator('[role=alert]')).to_contain_text('leave was refused')
 expect(page.locator('h1.code')).to_have_text(code)
 flags['leave']='server';click(page,'o-leave');expect(page.locator('[role=alert]')).to_contain_text('Ref testref')
 expect(page.locator('h1.code')).to_have_text(code)
 flags['leave']=False
 click(page,'o-leave');expect(page.locator('[data-action=o-create]')).to_be_visible()
 page.wait_for_load_state('networkidle')
 flags['create']=True
 page.locator('#o-name').fill('Slow Host');click(page,'o-create')
 page.wait_for_timeout(200);assert len(held_create)==1
 click(page,'menu');page.locator('#sheet [data-action="home"]').click();page.locator('[data-action="new"]').first.click()
 flags['create']=False
 for route in held_create:route.continue_()
 page.wait_for_timeout(400)
 expect(page.locator('.packhead h3')).to_contain_text('Pick 1 of 12')
 assert page.evaluate("!JSON.parse(localStorage.getItem('floodlit-v3-online')||'{}').code"),'Delayed Create attached a room to the solo draft'
 context.close()
 context=browser.new_context(reduced_motion='reduce',viewport={'width':320,'height':720});page=page_for(context)
 page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click()
 expect(page.locator('.packhead h3')).to_contain_text('Pick 1 of 12')
 expect(page.locator('.rolling')).to_have_count(0)
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Reduced-motion mobile draft overflows'
 context.close()
 print('PASS: duplicate Create, failed Leave retry, delayed dialogs/mode switches and reduced-motion mobile draft',flush=True)

def team_balance_ui(browser):
 context=browser.new_context(viewport={'width':320,'height':720});page=page_for(context)
 page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click()
 page.evaluate("()=>{const key='powerplay-game-v2',s=JSON.parse(localStorage.getItem(key));Object.assign(s,{pack:'Punjab Kings|2016',used:['Punjab Kings|2016'],reveal:false,draftDeadline:Date.now()+120000});localStorage.setItem(key,JSON.stringify(s));}")
 page.reload();click(page,'resume');expect(page.locator('.packhead h3')).to_contain_text('Pick 1 of 12')
 page.locator('[data-action="inspect"]').filter(has_text='Vijay').first.click()
 page.locator('.rating-explanation summary').click()
 expect(page.locator('.rating-explanation')).to_contain_text('gameplay OVR 79 → 84')
 expect(page.locator('.rating-explanation')).to_contain_text('three batting and three bowling options rated 80+')
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Balanced card detail overflows a narrow phone'
 context.close()
 print('PASS: KXIP 2016 saved draft loads new gameplay rating, original performance explanation and narrow-mobile detail',flush=True)

def draft_timeout_ui(browser):
 context=browser.new_context(viewport={'width':320,'height':720});page=page_for(context)
 page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click()
 expect(page.locator('#draft-clock')).to_have_text(re.compile(r'(2:00|1:[0-5][0-9])'))
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Draft timer overflows a narrow phone'
 before=page.evaluate("JSON.parse(localStorage.getItem('powerplay-game-v2')).draftDeadline")
 click(page,'reroll');expect(page.locator('.rolling')).to_have_count(0)
 assert page.evaluate("JSON.parse(localStorage.getItem('powerplay-game-v2')).draftDeadline")==before
 expected=page.locator('[data-action="inspect"]:not(.blocked)').first.get_attribute('data-key')
 page.evaluate("()=>{const key='powerplay-game-v2',s=JSON.parse(localStorage.getItem(key));s.draftDeadline=Date.now()-1;localStorage.setItem(key,JSON.stringify(s));}")
 page.reload();click(page,'resume');expect(page.locator('.packhead h3')).to_contain_text('Pick 2 of 12')
 saved=page.evaluate("JSON.parse(localStorage.getItem('powerplay-game-v2'))")
 assert saved['picks']==[expected],'Timeout did not select the highest legal player'
 context.close()
 print('PASS: visible two-minute solo clock, unchanged reroll deadline and automatic highest-legal pick after resume',flush=True)

def reliability_ui(browser):
 import json
 for raw in ('{broken',json.dumps({'screen':'draft','picks':['unknown']})):
  context=browser.new_context();page=page_for(context)
  page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
  page.evaluate('(raw)=>localStorage.setItem("powerplay-game-v2",raw)',raw);page.reload()
  expect(page.locator('[role=alert]')).to_contain_text('saved game is damaged')
  with page.expect_download() as download:click(page,'download-save')
  assert Path(download.value.path()).read_text()==raw
  assert page.evaluate('localStorage.getItem("powerplay-game-v2")')==raw
  click(page,'new');expect(page.locator('.packhead h3')).to_contain_text('Pick 1 of 12')
  assert page.evaluate('localStorage.getItem("powerplay-game-v2-recovery")')==raw
  context.close()
 context=browser.new_context();page=page_for(context);page.goto(BASE+'/app/')
 expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 page.evaluate('localStorage.setItem("powerplay_auction_v9","{broken")')
 page.locator('[data-action=auction]').first.click();expect(page.get_by_role('heading',name='Saved auction needs recovery')).to_be_visible()
 with page.expect_download() as download:page.get_by_role('link',name='Download saved auction').click()
 assert Path(download.value.path()).read_text()=='{broken'
 assert page.evaluate('localStorage.getItem("powerplay_auction_v9")')=='{broken'
 context.close()
 deliberate=set();contexts=[browser.new_context(),browser.new_context()];pages=[page_for(c,expected_requests=deliberate) for c in contexts];host,guest=pages
 host.goto(BASE+'/app/');host.locator('[data-action=o-open]').first.click();host.locator('#o-name').fill('Retry host');click(host,'o-create');expect(host.locator('h1.code')).to_be_visible();code=host.locator('h1.code').inner_text().strip()
 guest.goto(BASE+'/app/#room-'+code);guest.locator('#o-name').fill('Retry guest');click(guest,'o-join');expect(host.locator('body')).to_contain_text('Retry guest');click(host,'o-start')
 for page in pages:expect(page.locator('.packhead h3')).to_contain_text('Round 1')
 actor=next(p for p in pages if p.locator('.turnbar.mine').count());requests=[]
 def lost(route):
  if route.request.post_data_json['action']['type']!='reroll':return route.continue_()
  requests.append(route.request.post_data_json)
  if len(requests)==1:
   assert route.fetch().ok;deliberate.add(route.request);route.abort()
  else:route.continue_()
 actor.route('**/api/rooms/*/act',lost)
 click(actor,'o-reroll');expect(actor.locator('[data-action=o-reroll]')).to_have_attribute('aria-label',re.compile('2 left'))
 actor.wait_for_timeout(300);assert len(requests)==2 and requests[0]==requests[1]
 actor.reload();expect(actor.locator('[data-action=o-reroll]')).to_have_attribute('aria-label',re.compile('2 left'))
 for context in contexts:context.close()
 print('PASS: recovery downloads preserve damaged solo/auction saves; lost committed reroll replays once and survives refresh',flush=True)

def simple_ux(browser):
 context=browser.new_context();page=page_for(context);auction(page)
 page.locator('[data-action=auc-select-team][data-code=SRH]').click();click(page,'tools-planner')
 removed=page.locator('[data-action=tools-pick]').filter(has_text='Remove').first.get_attribute('data-key')
 page.locator(f'[data-action=tools-pick][data-key="{removed}"]').click();expect(page.locator('[data-action=tools-save-lineup]')).to_be_disabled()
 expect(page.locator('#planner-reason')).not_to_be_empty();order=page.locator('.planner-order').inner_text()
 click(page,'close-sheet');click(page,'tools-planner');assert page.locator('.planner-order').inner_text()==order
 page.reload();page.get_by_role('button',name='IPL Auction',exact=True).click();click(page,'tools-planner')
 assert page.locator('.planner-order').inner_text()==order;expect(page.locator('[data-action=tools-save-lineup]')).to_be_disabled()
 assert page.evaluate('JSON.parse(localStorage.getItem("powerplay_auction_v9")).playingXI') is None,'Restoring edits must not commit a lineup'
 page.locator(f'[data-action=tools-pick][data-key="{removed}"]').click();click(page,'tools-save-lineup')
 assert page.evaluate('JSON.parse(localStorage.getItem("powerplay_auction_v9")).playingXI.length')==12
 page.evaluate('(()=>{const s=JSON.parse(localStorage.getItem("powerplay_auction_v9"));s.career={year:2027,preseason:true,history:[]};s.phase="hub";localStorage.setItem("powerplay_auction_v9",JSON.stringify(s))})()')
 page.reload();page.get_by_role('button',name='IPL Auction',exact=True).click();click(page,'tools-career')
 out=page.locator('#tools-trade-out option').nth(1).get_attribute('value');incoming=page.locator('#tools-trade-in option').nth(1).get_attribute('value')
 page.locator('#tools-trade-out').select_option(out);page.locator('#tools-trade-in').select_option(incoming);page.locator('#tools-trade-cash').fill('1.25')
 before=page.evaluate('localStorage.getItem("powerplay_auction_v9")')
 click(page,'close-sheet');click(page,'tools-career');expect(page.locator('#tools-trade-cash')).to_have_value('1.25')
 page.reload();page.get_by_role('button',name='IPL Auction',exact=True).click();click(page,'tools-career')
 expect(page.locator('#tools-trade-out')).to_have_value(out);expect(page.locator('#tools-trade-in')).to_have_value(incoming);expect(page.locator('#tools-trade-cash')).to_have_value('1.25')
 assert page.evaluate('localStorage.getItem("powerplay_auction_v9")')==before,'Restoring a trade form must not spend purse or trade players'
 if browser.browser_type.name=='chromium':
  import json
  cdp=context.new_cdp_session(page);cdp.send('HeapProfiler.collectGarbage');baseline=cdp.send('Memory.getDOMCounters')
  for _ in range(20):click(page,'close-sheet');click(page,'tools-career')
  page.wait_for_timeout(700);cdp.send('HeapProfiler.collectGarbage');after=cdp.send('Memory.getDOMCounters')
  assert after['jsEventListeners']<=baseline['jsEventListeners']+10,'Trade form listeners accumulated'
  assert after['nodes']<=baseline['nodes']+200,'Closed trade form nodes accumulated'
  (ROOT/'docs/local-verification/simple-ux-memory.json').write_text(json.dumps(dict(reopens=20,before=baseline,after=after),indent=2))
 context.close();print('PASS: quiet planner/trade recovery after close and refresh, invalid lineup explanation, and no automatic commits',flush=True)

def accessibility_and_startup(browser):
 context=browser.new_context(reduced_motion='reduce');deliberate=set();page=page_for(context,expected_statuses=(503,),expected_requests=deliberate)
 failing={'value':True}
 def unavailable(route):
  if failing['value']:deliberate.add(route.request);route.fulfill(status=503,body='Deliberate unavailable catalog')
  else:route.continue_()
 page.route('**/sim/runtime-data.json*',unavailable)
 page.goto(BASE+'/app/');expect(page.get_by_role('alert')).to_contain_text('Game data could not load')
 failing['value']=False;page.get_by_role('button',name='Retry loading game').click()
 expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 for width in (320,360,390,430):
  page.set_viewport_size({'width':width,'height':340})
  opener=page.locator('[data-action=club-open]').first;opener.click();dialog=page.get_by_role('dialog')
  expect(dialog).to_be_visible();assert page.evaluate('document.querySelector("[role=dialog]").contains(document.activeElement)')
  controls=dialog.locator('button:visible,input:visible,select:visible,a[href]:visible')
  controls.last.focus();page.keyboard.press('Tab');assert page.evaluate('document.querySelector("[role=dialog]").contains(document.activeElement)')
  controls.first.focus();page.keyboard.press('Shift+Tab');assert page.evaluate('document.querySelector("[role=dialog]").contains(document.activeElement)')
  page.keyboard.press('Tab');assert page.evaluate('document.activeElement.matches(":focus-visible") && getComputedStyle(document.activeElement).outlineStyle!=="none"')
  for button in dialog.get_by_role('button').all():
   if button.is_visible():assert not re.match(r'^- button\s*:',button.aria_snapshot()),'Dialog button has no accessible label'
  controls.last.scroll_into_view_if_needed();box=controls.last.bounding_box();assert box and box['y']>=0 and box['y']+box['height']<=340
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Keyboard-height dialog overflows horizontally'
  page.keyboard.press('Escape');expect(dialog).to_have_count(0);expect(opener).to_be_focused()
 context.close()
 context=browser.new_context();page=page_for(context)
 page.add_init_script('Storage.prototype.setItem=function(){throw new DOMException("Storage full","QuotaExceededError")}')
 page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click()
 expect(page.get_by_role('alert')).to_contain_text('Browser storage is unavailable')
 expect(page.locator('.packhead h3')).to_contain_text('Pick 1 of 12')
 context.close();print('PASS: startup retry, storage failure warning, reduced-motion dialogs, focus containment/return, labels and keyboard-height layouts at four widths',flush=True)

def navigation_soak(browser):
 import json
 context=browser.new_context();page=page_for(context);requests=[];page.on('request',lambda r:requests.append(r.url));samples=[]
 page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 cdp=context.new_cdp_session(page);cdp.send('Performance.enable');started=time.perf_counter()
 for batch in range(10):
  for _ in range(20):
   page.get_by_role('button',name='Single Player',exact=True).click();expect(page.locator('.packhead h3')).to_be_visible()
   page.locator('[data-action=home]').first.click();page.locator('[data-action=auction]').first.click();expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
   page.locator('[data-action=home]').first.click()
  page.wait_for_timeout(2000);cdp.send('HeapProfiler.collectGarbage')
  sample=cdp.send('Memory.getDOMCounters');sample.update(cycles=(batch+1)*20,seconds=round(time.perf_counter()-started,3),heap=next(m['value'] for m in cdp.send('Performance.getMetrics')['metrics'] if m['name']=='JSHeapUsedSize'))
  samples.append(sample);print('SOAK:',json.dumps(sample),flush=True)
 assert sum('/sim/runtime-data.json' in u for u in requests)==1
 assert sum('/app/auction.js' in u for u in requests)==1
 assert samples[-1]['heap']<=samples[0]['heap']+5_000_000,'Retained heap grew beyond the soak allowance'
 assert samples[-1]['nodes']<=samples[0]['nodes']+500,'DOM nodes accumulated'
 assert samples[-1]['jsEventListeners']<=samples[0]['jsEventListeners']+100,'Listeners accumulated'
 (ROOT/'docs/local-verification/navigation-soak.json').write_text(json.dumps(dict(cycles=200,samples=samples,catalogRequests=1,auctionModuleRequests=1),indent=2))
 context.close();print('PASS: 200 navigation cycles with bounded heap, DOM nodes, event listeners and one catalog/module fetch',flush=True)

def performance_smoke(browser):
 import json
 comparison={}
 baseline={path:subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT).decode('utf-8') for path in ('app/app.js','app/online.js','app/auction.js')}
 for variant in ('baseline','current'):
  context=browser.new_context();page=page_for(context);requests=[];page.on('request',lambda r:requests.append(r.url))
  if variant=='baseline':
   for path,body in baseline.items():page.route('**/'+path+'*',lambda route,request,body=body:route.fulfill(status=200,content_type='application/javascript',body=body))
  started=time.perf_counter();page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
  ready=round(time.perf_counter()-started,3)
  cdp=context.new_cdp_session(page);cdp.send('Performance.enable');cdp.send('HeapProfiler.collectGarbage')
  heap=lambda:next(m['value'] for m in cdp.send('Performance.getMetrics')['metrics'] if m['name']=='JSHeapUsedSize')
  initial=heap()
  for _ in range(10):
   page.get_by_role('button',name='Single Player',exact=True).click();expect(page.locator('.packhead h3')).to_be_visible()
   page.locator('[data-action=home]').first.click();page.locator('[data-action=auction]').first.click();expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
   page.locator('[data-action=home]').first.click()
  cdp.send('HeapProfiler.collectGarbage')
  comparison[variant]=dict(readySeconds=ready,heapBeforeNavigation=initial,heapAfterNavigation=heap(),navigationCycles=10,catalogRequests=sum('/sim/runtime-data.json' in u for u in requests),auctionModuleRequests=sum('/app/auction.js' in u for u in requests))
  assert comparison[variant]['catalogRequests']==1 and comparison[variant]['auctionModuleRequests']==1
  context.close()
 (ROOT/'docs/local-verification/reliability-performance.json').write_text(json.dumps(comparison,indent=2))
 print('PERFORMANCE COMPARISON:',json.dumps(comparison),flush=True)
 context=browser.new_context(viewport={'width':390,'height':844});page=page_for(context);urls=[]
 page.on('request',lambda r:urls.append(r.url))
 started=time.perf_counter();page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 ready=round(time.perf_counter()-started,3);page.wait_for_timeout(250)
 metrics=page.evaluate("()=>({heap:performance.memory?.usedJSHeapSize??null,resources:performance.getEntriesByType('resource').map(r=>({name:r.name.split('/').pop(),decoded:r.decodedBodySize,transfer:r.transferSize}))})")
 metrics.update(readySeconds=ready,auctionLoadedBeforeUse=any('/app/auction.js' in u for u in urls))
 (ROOT/'scratch'/'lightweight-performance.json').write_text(__import__('json').dumps(metrics,indent=2))
 print('PERFORMANCE:',__import__('json').dumps(metrics),flush=True)
 context.close()

def lightweight_ui(browser):
 context=browser.new_context();deliberate=set();page=page_for(context,expected_statuses=(503,),expected_requests=deliberate);urls=[];fail={'active':True}
 page.on('request',lambda r:urls.append(r.url))
 def module_request(route):
  if fail['active']:
   deliberate.add(route.request);route.fulfill(status=503,body='Deliberate module-load failure')
  else:route.continue_()
 page.route('**/app/auction.js*',module_request)
 page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 assert not any('/app/auction.js' in u for u in urls),'Auction loaded before it was requested'
 page.locator('[data-action="auction"]').first.click();expect(page.get_by_role('button',name='Retry',exact=True)).to_be_visible()
 fail['active']=False;page.get_by_role('button',name='Retry',exact=True).click()
 expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
 count=len([u for u in urls if '/app/auction.js' in u])
 page.locator('[data-action="home"]').first.click();page.locator('[data-action="auction"]').first.click()
 expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
 assert len([u for u in urls if '/app/auction.js' in u])==count,'Auction module loaded again after initialization'
 context.close()
 context=browser.new_context();page=page_for(context);held=[]
 page.route('**/app/auction.js*',lambda route:held.append(route))
 page.goto(BASE+'/app/');page.locator('[data-action="auction"]').first.click()
 expect(page.get_by_role('status')).to_contain_text('Loading the auction')
 page.locator('[data-action="home"]').first.click()
 for route in held:route.continue_()
 page.unroute('**/app/auction.js*');page.wait_for_timeout(200)
 expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible()
 page.locator('[data-action="auction"]').first.click();expect(page.get_by_role('navigation',name='Franchise tools')).to_be_visible()
 context.close()
 print('PASS: deferred auction loading, failed-load retry, module reuse, cancelled navigation and saved auction access',flush=True)

def pool_and_sets(browser):
 context=browser.new_context(viewport={'width':1280,'height':900});page=page_for(context);errors=[]
 page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
 page.on('dialog',lambda dialog:dialog.accept())
 auction(page);click(page,'auc-mode-screen');page.locator('button[data-action="auc-select-mode"][data-mode="mega_2026"]').click()
 click(page,'auc-view-pool');expect(page.locator('#auc-pool-count')).to_have_text('357');expect(page.locator('.auction-pool-player')).to_have_count(357)
 page.locator('#auc-pool-search').fill('not-a-real-player');expect(page.locator('.auction-pool-empty')).to_be_visible();expect(page.locator('#auc-pool-count')).to_have_text('0')
 click(page,'auc-clear-pool');expect(page.locator('.auction-pool-player')).to_have_count(357)
 page.locator('[data-action="auc-pool-set"][data-set="SP1"]').click();expect(page.locator('.auction-pool-set h3')).to_contain_text('Spinners')
 click(page,'auc-clear-pool');page.locator('#auc-pool-search').fill('Harshal Patel');expect(page.locator('.auction-pool-player')).to_have_count(1)
 page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
 page.screenshot(path=None);page.set_viewport_size({'width':1280,'height':900});click(page,'close-sheet')
 page.evaluate("()=>{const key='powerplay_auction_v9',saved=JSON.parse(localStorage.getItem(key));saved.mode='legacy';saved.phase='room';localStorage.setItem(key,JSON.stringify(saved));}")
 page.reload();page.get_by_role('button',name='IPL Auction',exact=True).click();expect(page.get_by_role('heading',name='This auction format has been retired',exact=True)).to_be_visible()
 assert page.evaluate("JSON.parse(localStorage.getItem('powerplay_auction_v9')).mode")=='legacy'
 click(page,'auc-mode-screen');expect(page.locator('[data-mode="legacy"]')).to_have_count(0);expect(page.locator('button[data-action="auc-select-mode"]')).to_have_count(3)
 assert not errors,errors
 context.close()

def check_room_names(page, selector, screenshot):
 for width in (320,360,390,430):
  page.set_viewport_size({'width':width,'height':844})
  names=page.locator(selector)
  assert names.count(), 'No room names to check'
  page.screenshot(path=str(ROOT/'scratch'/screenshot),full_page=True)
  assert names.evaluate_all("xs=>xs.every(e=>{const s=getComputedStyle(e);return s.whiteSpace==='nowrap' && e.getBoundingClientRect().height<=(parseFloat(s.lineHeight)||parseFloat(s.fontSize)*1.5)+1 && e.clientWidth>=90})"),f'Room names wrap or are squeezed at {width}px'
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'Room overflow at {width}px'
  assert names.evaluate_all('xs=>xs.every(e=>{const r=e.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth})'),f'Room names clipped at {width}px'
  assert page.locator('.mp-lobby-team-card, #mp-chat-input, [data-action=auc-send-chat]').evaluate_all('xs=>xs.every(e=>{const r=e.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth})'),f'Room controls clipped at {width}px'
 page.set_viewport_size({'width':320,'height':844})
 page.screenshot(path=str(ROOT/'scratch'/screenshot),full_page=True)
 page.set_viewport_size({'width':1280,'height':900})

def draft_multiplayer_and_reference_pages(browser):
 contexts=[browser.new_context(),browser.new_context()];host,guest=[page_for(c) for c in contexts];errors=[]
 for page in [host,guest]:page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
 host.goto(BASE+'/app/');host.locator('[data-action="account"]').first.click();expect(host.get_by_role('dialog',name='Account')).to_contain_text('Player Profile');click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="go"][data-s="players"]').click();host.locator('#p-q').fill('Varun');host.locator('[data-action="peek"]').first.click();expect(host.locator('#sheet')).to_be_visible();click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="go"][data-s="teams"]').click();host.locator('[data-action="official-roster"]').first.click();expect(host.locator('#sheet')).to_contain_text('2026');click(host,'close-sheet');host.locator('[data-action="alltime-roster"]').first.click();expect(host.locator('#sheet')).to_be_visible();click(host,'close-sheet')
 click(host,'menu');host.locator('#sheet [data-action="o-open"]').click();host.locator('#o-name').fill('Browser Alice');click(host,'o-create');expect(host.locator('h1.code')).to_be_visible();code=host.locator('h1.code').inner_text().strip()
 guest.goto(BASE+'/app/#room-'+code);guest.locator('#o-name').fill('Browser Bob');click(guest,'o-join');expect(host.locator('body')).to_contain_text('Browser Bob')
 check_room_names(host,'.lobby-member .who b','room-lobby-mobile.png')
 click(host,'o-start')
 check_room_names(host,'.manager-row .who b, .draft-member .who b','room-draft-mobile.png')
 if '--room-layout' in sys.argv:
  for context in contexts:context.close()
  return
 host.wait_for_function('scrollY < 2')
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
 for page in (host,guest):expect(page.locator('[data-action="o-next"]')).to_be_visible()
 click(host,'o-sync');expect(host.locator('.panel').filter(has_text='Room status · season')).to_be_visible()
 expect(host.locator('[data-action="o-next"]')).to_be_enabled()
 host.set_viewport_size({'width':390,'height':844});guest.set_viewport_size({'width':412,'height':915})
 # Parallel phones and a rapid duplicate tap must request only one round per manager.
 requests=[];host.on('request',lambda r:requests.append(r.post_data_json) if r.method=='POST' and r.url.endswith('/act') else None)
 host.evaluate("()=>{const b=document.querySelector('[data-action=\"o-next\"]');b.click();b.click();}")
 click(guest,'o-next')
 for page in (host,guest):expect(page.locator('.mc-top')).to_contain_text('Match 1 of 5')
 assert len([r for r in requests if r.get('action',{}).get('type')=='next'])==1,'Duplicate tap sent another simulation'
 host.locator('#pause-match').click();paused_feed=host.locator('#feed').inner_text();host.wait_for_timeout(700);assert host.locator('#feed').inner_text()==paused_feed,'Paused playback advanced';host.locator('#pause-match').click();expect(host.locator('#feed')).not_to_be_empty(timeout=3000)
 speeds=('1×','2×','4×','8×');speed=(speeds.index(host.locator('#speed').inner_text())+1)%4
 for _ in range(4):
  host.locator('#speed').click();expect(host.locator('#speed')).to_have_text(speeds[speed]);speed=(speed+1)%4
 # Control changes and another phone finishing must never rewind the live score.
 host.wait_for_function("() => Number(document.querySelector('#m-bug .mc-score span')?.textContent.split('.')[0]) >= 1",timeout=10000)
 before=host.locator('#m-bug .mc-score span').inner_text()
 host.locator('#speed').click()
 after=host.locator('#m-bug .mc-score span').inner_text()
 assert tuple(map(int,after.split()[0].split('.'))) >= tuple(map(int,before.split()[0].split('.'))),'Speed change restarted playback'
 # Let one phone finish while the other is still watching its first match.
 click(guest,'skip');guest.locator('#verdict [data-action="after-match"]').click()
 click(guest,'o-sim-all');expect(guest.locator('[data-action="o-rematch"]')).to_be_visible(timeout=20000)
 expect(host.locator('.mc-top')).to_contain_text('Match 1 of 5')
 host.reload();expect(host.locator('[data-action="o-replay"]')).to_be_visible(timeout=20000)
 click(host,'o-replay');expect(host.locator('.mc-top')).to_contain_text('Match 1 of 5');expect(host.locator('#pause-match')).to_have_text('Pause')
 click(host,'skip');host.locator('#verdict [data-action="after-match"]').click()
 click(host,'o-next');expect(host.locator('.mc-top')).to_contain_text('Match 2 of 5')
 click(host,'skip');host.locator('#verdict [data-action="after-match"]').click()
 click(host,'o-sim-all');expect(host.locator('[data-action="o-rematch"]')).to_be_visible(timeout=20000)
 held_history=[];host.route('**/api/rooms/*/matches',lambda route:held_history.append(route))
 click(host,'o-match-history');expect(host.get_by_role('dialog')).to_contain_text('Fetching')
 host.keyboard.press('Escape')
 for route in held_history:route.continue_()
 host.unroute('**/api/rooms/*/matches');host.wait_for_timeout(200)
 expect(host.locator('#sheet')).to_be_hidden()
 click(host,'o-match-history')
 host.locator('#o-history-day').select_option(index=0);expect(host.locator('[data-action="o-history-watch"]').first).to_be_visible();host.locator('[data-action="o-history-watch"]').first.click();expect(host.locator('.mc-top')).to_contain_text('Match 1 of 5')
 click(host,'skip');host.locator('#verdict [data-action="after-match"]').click()
 print('PASS: parallel mobile play, duplicate taps, no interrupted playback, refresh/replay, sequential catch-up and complete match history',flush=True)
 click(host,'menu');host.locator('#sheet [data-action="records"]').click();expect(host.get_by_role('heading',name='Recent rooms',exact=True)).to_be_visible();expect(host.locator('body')).to_contain_text('Browser Bob')
 assert not errors,errors
 for context in contexts:context.close()

def draft_host_kick(browser):
 contexts=[browser.new_context(),browser.new_context()];host,guest=[page_for(c) for c in contexts]
 for page in (host,guest):page.on('dialog',lambda dialog:dialog.accept())
 host.goto(BASE+'/app/');host.locator('[data-action="o-open"]').first.click();host.locator('#o-name').fill('Draft Host');click(host,'o-create')
 code=host.locator('h1.code').inner_text().strip()
 guest.goto(BASE+'/app/#room-'+code);guest.locator('#o-name').fill('Draft Guest');click(guest,'o-join')
 expect(host.locator('body')).to_contain_text('Draft Guest');click(host,'o-start')
 expect(host.locator('[data-action="o-kick"]')).to_be_visible()
 host.set_viewport_size({'width':320,'height':720})
 expect(host.locator('.mobile-chat')).to_be_visible();expect(host.locator('.chatfab')).to_be_hidden()
 assert host.locator('.manager-row .who').first.bounding_box()['width'] > 120,'Manager name is squeezed on a narrow phone'
 assert host.locator('.rerollbtn').bounding_box()['x']+host.locator('.rerollbtn').bounding_box()['width']<=321,'Multiplayer reroll is clipped'
 host.locator('[data-action="o-kick"]').click()
 expect(host.locator('.panel').filter(has_text='Room status · draft')).not_to_contain_text('Draft Guest')
 expect(guest.locator('body')).to_contain_text('not in this room',timeout=20000)
 expect(host.locator('.turnbar.mine')).to_be_visible()
 for context in contexts:context.close()

def multiplayer(browser):
 host_context=browser.new_context();guest_context=browser.new_context();deliberate=set();host=page_for(host_context,expected_requests=deliberate);guest=page_for(guest_context)
 host.on('dialog',lambda dialog:dialog.accept())
 auction(host);click(host,'auc-multiplayer-hub');host.locator('#mp-host-name').fill('Host');click(host,'auc-create-room')
 expect(host.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 code=re.search(r'Room ([A-Z0-9]{6})',host.locator('body').inner_text()).group(1)
 guest.goto(BASE+'/app/#auction-room='+code)
 join_name(guest,'Guest')
 guest.locator('[data-action="auc-join-pick-team"][data-code="MI"]').click()
 click(guest,'auc-join-submit');expect(guest.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 click(guest,'auc-mp-toggle-ready');expect(host.get_by_text('2 Ready')).to_be_visible();click(host,'auc-mp-start-auction')
 expect(host.locator('.auction-stage')).to_be_visible();expect(guest.locator('.auction-stage')).to_be_visible()
 expect(guest.locator('[data-action="auc-skip-player"]')).to_have_count(0)
 click(host,'auc-skip-player')
 for page in [host,guest]:
  expect(page.locator('.auctioneer-status')).to_contain_text('Lot #2')
  expect(page.locator('#auc-feed-list')).to_contain_text('Recent unsold players')
 bid_requests=[]
 def lost_bid(route):
  if route.request.post_data_json.get('action')!='bid':return route.continue_()
  bid_requests.append(route.request.post_data_json)
  if len(bid_requests)==1:
   assert route.fetch().ok;deliberate.add(route.request);route.abort()
  else:route.continue_()
 host.route('**/api/auction/act',lost_bid)
 host.evaluate('document.querySelector("[data-action=auc-bid]").click();document.querySelector("[data-action=auc-bid]").click()')
 expect(host.locator('[data-action=auc-pause-room]')).to_be_enabled()
 assert len(bid_requests)==2 and bid_requests[0]==bid_requests[1],'A committed auction bid must retry the same reference once'
 host.unroute('**/api/auction/act',lost_bid)
 click(host,'auc-pause-room')
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 expect(guest.get_by_role('button',name='Pause clock',exact=True)).to_have_count(0)
 host.reload();host.get_by_role('button',name='IPL Auction',exact=True).click()
 expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 click(host,'tools-history');expect(host.locator('.feature-body')).to_contain_text('bid');click(host,'close-sheet')
 click(host,'auc-pause-room');expect(host.get_by_role('button',name='Pause clock',exact=True)).to_be_visible();click(host,'auc-end-auction');click(host,'auc-end-auction-confirm')
 expect(host.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 expect(guest.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 click(host,'auc-squad-view');expect(host.get_by_role('button',name='Play IPL Tournament',exact=True)).to_be_visible()
 click(host,'tools-report');expect(host.locator('.feature-body')).to_contain_text('Contracted spending');click(host,'close-sheet')
 assert guest_context.request.get(BASE+'/api/auction/history?code='+code).status==401
 host_context.close();guest_context.close()

def stabilization(browser):
 contexts=[browser.new_context(viewport={'width':1280,'height':900}) for _ in range(3)]
 host,guest,kicked=[page_for(c) for c in contexts];errors=[]
 for page in (host,guest,kicked):
  page.on('pageerror',lambda error:errors.append(error.stack))
  page.on('dialog',lambda d:d.accept())
 auction(host);click(host,'auc-multiplayer-hub');host.locator('#mp-host-name').fill('Stability Host')
 host.locator('#mp-host-mode').select_option('full_2026');host.locator('#mp-host-ai').uncheck();host.locator('#mp-host-purse').select_option('45');host.locator('#mp-host-overseas').select_option('6')
 click(host,'auc-create-room');expect(host.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 code=re.search(r'Room ([A-Z0-9]{6})',host.locator('body').inner_text()).group(1)
 for page,name,team in ((guest,'Stability Guest','MI'),(kicked,'Removed Guest','RCB')):
  page.goto(BASE+'/app/#auction-room='+code);join_name(page,name);page.locator(f'[data-action="auc-join-pick-team"][data-code="{team}"]').click();click(page,'auc-join-submit');expect(page.get_by_role('heading',name=re.compile('Lobby'))).to_be_visible()
 expect(host.locator('body')).to_contain_text('No AI Bots')
 check_room_names(host,'.auction-member > .row:first-child b','auction-room-mobile.png')
 if '--room-layout' in sys.argv:
  for context in contexts:context.close()
  return
 host.locator('#mp-lobby-rename-input').fill('Renamed Host');click(host,'auc-mp-rename');expect(guest.locator('body')).to_contain_text('Renamed Host')
 host.locator('#mp-chat-input').fill('<img src=x onerror=alert(1)>');click(host,'auc-send-chat');expect(guest.locator('#mp-lobby-chat-list')).to_contain_text('<img src=x onerror=alert(1)>')
 click(host,'auc-mp-start-auction');expect(host.locator('#sheet')).to_contain_text('Start Auction Anyway?');click(host,'auc-mp-start-confirm')
 for page in (host,guest,kicked):expect(page.locator('.auction-stage')).to_be_visible()
 click(host,'auc-pause-room');expect(host.get_by_role('button',name='Resume clock',exact=True)).to_be_visible()
 # Long messages, preserved reading position, following mode and one reaction per click.
 for i in range(2):
  host.wait_for_timeout(550);host.locator('#mp-chat-input').fill(f'Chat marker {i} '+('a'*440));click(host,'auc-send-chat');expect(guest.locator('#mp-room-chat-list')).to_contain_text(f'Chat marker {i}')
 guest.locator('#mp-room-chat-list').evaluate('e=>e.scrollTop=0')
 host.wait_for_timeout(550);host.locator('#mp-chat-input').fill('Newest marker '+('b'*440));click(host,'auc-send-chat');expect(guest.locator('#mp-room-chat-list')).to_contain_text('Newest marker')
 assert guest.locator('#mp-room-chat-list').evaluate('e=>e.scrollTop')==0,'Chat forced an older reader to the bottom'
 assert host.locator('#mp-room-chat-list').evaluate('e=>e.scrollHeight-e.scrollTop-e.clientHeight')<80,'Following chat failed to scroll'
 host.wait_for_timeout(550);reaction=host.locator('[data-action="auc-quick-react"]').first;react_text=reaction.get_attribute('data-react');reaction.click();expect(guest.locator('#mp-room-chat-list').get_by_text(react_text,exact=True)).to_have_count(1)
 # Watchlists are private and can be edited while the authoritative clock is paused.
 click(host,'auc-view-pool');row=host.locator('.auction-pool-player.is-current');row.locator('[data-action="auc-toggle-watch"]').click();row.locator('[data-watch-ceil]').fill('2');row.locator('[data-watch-ceil]').blur()
 click(host,'close-sheet');click(guest,'auc-view-pool');expect(guest.locator('.auction-pool-player.is-current [data-watch-ceil]')).to_have_count(0);click(guest,'close-sheet')
 host.set_viewport_size({'width':390,'height':844});expect(host.locator('[data-action="auc-bid"]')).to_be_in_viewport()
 assert host.locator('.bidding-controls').evaluate("e=>getComputedStyle(e).position")=='fixed'
 click(host,'auc-view-pool');expect(host.locator('#sheet')).to_be_visible();click(host,'close-sheet');assert host.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 host.screenshot(path=str(ROOT/'scratch'/'local-mobile-auction.png'))
 for width,height in ((320,568),(720,1024),(844,390)):
  host.set_viewport_size({'width':width,'height':height});expect(host.locator('[data-action="auc-bid"]')).to_be_in_viewport();assert host.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'Overflow at {width}x{height}'
 host.set_viewport_size({'width':1280,'height':900})
 click(host,'auc-view-franchises')
 host.locator('#sheet tr').filter(has_text='Removed Guest').locator('[data-action="auc-mp-kick"]').click();host.locator('[data-action="close-sheet"]').first.click()
 expect(kicked.locator('#auc-toast')).to_contain_text('session ended',timeout=20000)
 click(host,'auc-pause-room');expect(host.get_by_role('button',name='Pause clock',exact=True)).to_be_visible();click(host,'auc-bid');click(host,'auc-end-auction');click(host,'auc-end-auction-confirm')
 for page in (host,guest):expect(page.get_by_role('heading',name='The Hammer Has Fallen!')).to_be_visible()
 expect(host.locator('body')).to_contain_text('3 franchises')
 click(host,'auc-launch-mp-league');expect(host.locator('[data-action="o-ready"]')).to_be_visible(timeout=20000)
 click(guest,'auc-launch-mp-league');expect(guest.locator('[data-action="o-ready"]')).to_be_visible(timeout=20000)
 # Both auction managers recover their own franchise and a legal XII without drafting again.
 expect(host.locator('#o-team')).to_have_value('CSK');expect(guest.locator('#o-team')).to_have_value('MI')
 # Pick an equal-contract swap preserving keeper, overseas and bowling eligibility.
 pair=host.evaluate("""async()=>{const data=await fetch('/sim/data.json').then(r=>r.json());const {SEASON_2026}=await import('/app/auction-2026.mjs');const cards={...data.cards,...SEASON_2026.cards};const a=[...document.querySelector('#o-trade-give').options].map(o=>o.value),b=[...document.querySelector('#o-trade-want').options].map(o=>o.value);return a.flatMap(give=>b.map(want=>[give,want])).find(([a,b])=>cards[a].role===cards[b].role&&cards[a].overseas===cards[b].overseas&&cards[a].wk===cards[b].wk&&((cards[a].bowl_balls||0)>=60)===((cards[b].bowl_balls||0)>=60));}""")
 assert pair,'No role-compatible trade candidates'
 expect(host.locator('.panel[role="status"]').filter(has_text='Trade impact preview')).to_be_visible()
 host.locator('#o-trade-give').select_option(pair[0]);host.locator('#o-trade-want').select_option(pair[1]);trade_requests=[];held_trades=[]
 host.reload();expect(host.locator('#o-trade-give')).to_have_value(pair[0]);expect(host.locator('#o-trade-want')).to_have_value(pair[1]);expect(host.locator('[data-action=o-cancel-trade]')).to_have_count(0)
 host.on('request',lambda r:trade_requests.append(r) if r.method=='POST' and r.url.endswith('/act') and 'propose-trade' in (r.post_data or '') else None)
 host.route('**/api/rooms/*/act',lambda route:held_trades.append(route) if 'propose-trade' in (route.request.post_data or '') else route.continue_())
 try:
  host.locator('[data-action="o-propose-trade"]').click()
  expect(host.locator('[data-action="o-propose-trade"]')).to_be_disabled()
  expect(host.get_by_text('Checking your last action…',exact=True)).to_have_count(1)
  host.evaluate('document.querySelector("[data-action=o-propose-trade]").click()')
  assert len(trade_requests)==1,'Duplicate in-flight trade taps must send one request'
 finally:
  for route in held_trades:route.continue_()
  host.unroute('**/api/rooms/*/act')
 expect(guest.locator('[data-action="o-accept-trade"]')).to_be_visible()
 expect(guest.locator('[data-action="o-accept-trade"]')).to_be_visible();click(guest,'o-accept-trade');expect(guest.locator('[data-action="o-accept-trade"]')).to_have_count(0)
 expect(host.locator(f'#o-trade-give option[value="{pair[1]}"]')).to_have_count(1);expect(host.locator(f'#o-trade-give option[value="{pair[0]}"]')).to_have_count(0)
 click(host,'o-ready');expect(host.locator('[data-action="o-unready"]')).to_be_visible();click(host,'o-unready');click(host,'o-ready');click(guest,'o-ready')
 expect(host.locator('[data-action="o-sim-all"]')).to_be_visible(timeout=20000)
 click(host,'o-sim-all');expect(host.locator('[data-action="o-rematch"]')).to_be_visible(timeout=20000)
 guest.reload();expect(guest.locator('[data-action="o-next"]')).to_be_visible(timeout=20000)
 click(guest,'o-sim-all');expect(guest.locator('[data-action="o-rematch"]')).to_be_visible(timeout=20000)
 assert not errors,errors
 print('PASS: stability browser journey: custom human-only room, rename, escaped chat, force-start, private watchlist, mobile fixed bid controls, kick/revocation, completed auction, two-manager league, unlock, final results and refresh',flush=True)
 for context in contexts:context.close()

with tempfile.TemporaryDirectory() as folder:
 for attempt in range(100):
  with socket.socket() as sock:
   try:sock.bind(('127.0.0.1',49152+secrets.randbelow(16000)));port=sock.getsockname()[1];break
   except OSError:continue
 else:raise RuntimeError('No free browser-safe test port')
 BASE=f'http://127.0.0.1:{port}'
 print('Browser test server:',BASE,flush=True)
 env=os.environ|{'DATABASE_URL':'','SUPABASE_URL':'','SUPABASE_ANON_KEY':'','EMAIL_SIGNIN':'','PORT':str(port),'POWERPLAY_ADMIN_DB_PATH':str(Path(folder)/'admin.sqlite3'),'POWERPLAY_DB_PATH':str(Path(folder)/'rooms.sqlite3'),'POWERPLAY_ONLINE_DB_PATH':str(Path(folder)/'online.sqlite3')}
 with open(Path(folder)/'server.log','w') as log:
  process=subprocess.Popen([getattr(sys,'_base_executable',sys.executable),'-B','-X','utf8','server.py'],cwd=ROOT,env=env,stdout=log,stderr=log)
  try:
   for attempt in range(50):
    try:
     with urlopen(BASE+'/health',timeout=1):break
    except OSError:time.sleep(.1)
   else:raise RuntimeError('Test server did not start')
   with sync_playwright() as pw:
    browser=getattr(pw,os.environ.get('POWERPLAY_BROWSER','chromium')).launch();print('Browser:',browser.browser_type.name,browser.version,flush=True);context=browser.new_context(viewport={'width':1280,'height':900});page=page_for(context);page.on('dialog',lambda dialog:dialog.accept());errors=[];page.on('pageerror',lambda error:(print('BROWSER ERROR:',error.stack,flush=True),errors.append(error.stack)))
    page.goto(BASE+'/app/');expect(page.get_by_role('button',name='Single Player',exact=True)).to_be_visible();page.set_viewport_size({'width':320,'height':720});expect(page.locator('.dock')).to_be_visible()
    assert page.evaluate('Array.from(document.querySelectorAll(".dock button")).every(b => b.getBoundingClientRect().left >= -1 && b.getBoundingClientRect().right <= innerWidth + 1)'), 'Mobile navigation is clipped'
    page.set_viewport_size({'width':1280,'height':900});page.get_by_role('button',name='Single Player',exact=True).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*3 left'))).to_be_visible();page.get_by_role('button',name=re.compile(r'Reroll:.*3 left')).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*2 left'))).to_be_visible();
    selected=sys.argv[1:]
    if not selected or '--solo' in selected:
     print('Checking solo auction and career',flush=True);solo(page);assert not errors,errors
    if not selected or '--admin' in selected:
     page.goto(BASE+'/app/#admin');click(page,'admin-unlock')
     field=page.locator('[data-set="rules.rerolls"]');expect(field).to_be_visible()
     field.fill('4');click(page,'admin-save');expect(page.locator('.chip.ok')).to_contain_text('Saved')
     page.reload();click(page,'admin-unlock');expect(page.locator('[data-set="rules.rerolls"]')).to_have_value('4')
     click(page,'admin-reset');expect(page.locator('[data-set="rules.rerolls"]')).to_have_value('')
     page.set_viewport_size({'width':320,'height':720})
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Admin mobile overflow'
     page.evaluate("localStorage.setItem('floodlit-v3-online',JSON.stringify({token:'local-admin-test',code:'ABCDE'}))")
     page.reload();expect(page.locator('[data-set=\"rules.rerolls\"]')).to_be_visible()
     print('PASS: admin unlock, save, reload, reset, mobile layout and explicit route with a remembered room',flush=True)
    context.close()
    if not selected or '--visual-polish' in selected:visual_polish(browser)
    if not selected or '--controls' in selected:control_regressions(browser)
    if not selected or '--reliability' in selected:reliability_ui(browser)
    if not selected or '--simple-ux' in selected:simple_ux(browser)
    if not selected or '--accessibility' in selected:accessibility_and_startup(browser)
    if '--soak' in selected:navigation_soak(browser)
    if '--perf' in selected:performance_smoke(browser)
    if not selected or '--lightweight' in selected:lightweight_ui(browser)
    if not selected or '--timer' in selected:draft_timeout_ui(browser)
    if not selected or '--balance' in selected:team_balance_ui(browser)
    if not selected or '--draft' in selected:
     print('Checking complete single-player draft and season',flush=True);single_player_draft(browser)
    if not selected or '--pool' in selected:
     print('Checking player pool and sets',flush=True);pool_and_sets(browser)
    if not selected or '--multiplayer' in selected:
     print('Checking multiplayer auction',flush=True);multiplayer(browser)
    if '--room-layout' in selected:
     draft_multiplayer_and_reference_pages(browser);draft_host_kick(browser);stabilization(browser)
     print('PASS: room names and controls at 320, 360, 390 and 430px in lobby, draft and auction',flush=True)
    if not selected or '--online' in selected:
     print('Checking profiles, squads, players and full multiplayer draft/series',flush=True);draft_multiplayer_and_reference_pages(browser)
     print('Checking host removal during a live draft',flush=True);draft_host_kick(browser)
    if not selected or '--stability' in selected:
     print('Checking stabilization journey',flush=True);stabilization(browser)
    browser.close()
   assert not OBSERVED_ERRORS,OBSERVED_ERRORS
   print('Browser console/network checks:',len(OBSERVED_ERRORS),'unexpected errors;',len(EXPECTED_FAILURES),'expected unauthorized/favicon responses',flush=True)
   print('PASS: browser comparison, shortlist, planner, auction, tournament, career, mobile layout, two managers, reconnect and private history')
  except Exception:
   if 'browser' in locals():
    for i,context in enumerate(browser.contexts):
     for j,page in enumerate(context.pages):
      try:page.screenshot(path=str(ROOT/'scratch'/f'browser-{browser.browser_type.name}-failure-{i}-{j}.png'))
      except Exception:pass
   raise
  finally:
   process.terminate();process.wait(timeout=10)
   log.flush();(ROOT/'scratch'/f'browser-{os.environ.get("POWERPLAY_BROWSER","chromium")}-server.log').write_text(Path(folder,'server.log').read_text(),encoding='utf-8')
