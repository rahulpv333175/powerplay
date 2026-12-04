"""Development/CI browser checks. Uses only a disposable local room database."""
import os,re,secrets,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]

OBSERVED_ERRORS=[]
EXPECTED_FAILURES=[]
def page_for(context):
 page=context.new_page()
 def console(message):
  if message.type!='error':return
  detail=message.text
  if '401' in detail or 'favicon.ico' in (message.location.get('url') or ''):EXPECTED_FAILURES.append(detail)
  else:OBSERVED_ERRORS.append('console: '+detail)
 def failed(request):
  detail=request.failure or ''
  if not any(word in detail.lower() for word in ('abort','cancel','ns_binding')):OBSERVED_ERRORS.append('network: '+request.url+' '+detail)
 def response(value):
  if value.status>=500:OBSERVED_ERRORS.append(f'HTTP {value.status}: '+value.url)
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
def solo(page):
 auction(page)
 page.locator('[data-action="auc-select-team"][data-code="SRH"]').click()
 compare_and_plan(page)
 click(page,'auc-start-room');click(page,'auc-end-auction');click(page,'auc-end-auction-confirm')
 click(page,'auc-play-tournament');expect(page.get_by_role('button',name='Sim the league',exact=True)).to_be_visible()
 page.get_by_role('button',name='Quick result',exact=True).click();page.get_by_role('button',name='Quick result',exact=True).click()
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
 for i in range(12):
  expect(page.locator('.packhead h3')).to_contain_text(f'Pick {i+1} of 12')
  expect(page.locator('.rolling')).to_have_count(0)
  page.locator('[data-action="inspect"]:not(.blocked)').first.click();page.locator('[data-action="pick"]:not([disabled])').first.click()
 expect(page.locator('[data-action="start-season"]')).to_be_visible();page.wait_for_timeout(500)
 if page.locator('#sheet').is_visible():page.locator('#sheet [data-action="close-sheet"]').first.click()
 click(page,'start-season');click(page,'play');click(page,'skip');expect(page.locator('[data-action="after-match"]')).to_be_visible()
 page.wait_for_timeout(1500);expect(page.locator('#sheet')).to_be_hidden()
 page.locator('[data-action="scorecard"][data-watch="1"]').click();expect(page.locator('#sheet')).to_contain_text('Player of the Match');click(page,'close-sheet')
 click(page,'view-summary');summary_dialog=page.get_by_role('dialog',name='Match summary',exact=True);expect(summary_dialog).to_be_visible()
 summary_dialog.get_by_role('button',name='Continue',exact=True).click()
 page.get_by_role('dialog',name='Match post',exact=True).get_by_role('button',name='Close',exact=True).click();click(page,'after-match')
 click(page,'sim-all');click(page,'sim-all');expect(page.get_by_role('heading',name='Champions',exact=True)).to_be_visible()
 page.locator('[data-matchday-select]').first.select_option('0');expect(page.locator('[data-matchday-select]').first).to_have_value('0')
 page.locator('[data-matchday-select]').first.select_option('playoffs');expect(page.locator('[data-matchday-select]').first).to_have_value('playoffs')
 page.locator('[data-matchday-select]').first.select_option('final');expect(page.locator('[data-matchday-select]').first).to_have_value('final')
 page.reload();click(page,'resume');expect(page.get_by_role('heading',name='Champions',exact=True)).to_be_visible()
 assert not errors,errors
 print('PASS: full solo draft (12 legal picks), season, ball playback, scorecard/MOTM, playoffs, final and saved-game restoration',flush=True);context.close()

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

def draft_multiplayer_and_reference_pages(browser):
 contexts=[browser.new_context(),browser.new_context()];host,guest=[page_for(c) for c in contexts];errors=[]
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
 for page in (host,guest):expect(page.locator('[data-action="o-next"]')).to_be_visible()
 click(host,'o-sync');expect(host.locator('.panel').filter(has_text='Room status · season')).to_be_visible()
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
 host.goto(BASE+'/app/');click(host,'o-open');host.locator('#o-name').fill('Draft Host');click(host,'o-create')
 code=host.locator('h1.code').inner_text().strip()
 guest.goto(BASE+'/app/#room-'+code);guest.locator('#o-name').fill('Draft Guest');click(guest,'o-join')
 expect(host.locator('body')).to_contain_text('Draft Guest');click(host,'o-start')
 expect(host.locator('[data-action="o-kick"]')).to_be_visible()
 host.locator('[data-action="o-kick"]').click()
 expect(host.locator('.panel').filter(has_text='Room status · draft')).not_to_contain_text('Draft Guest')
 expect(guest.locator('body')).to_contain_text('not in this room',timeout=20000)
 expect(host.locator('.turnbar.mine')).to_be_visible()
 for context in contexts:context.close()

def multiplayer(browser):
 host_context=browser.new_context();guest_context=browser.new_context();host=page_for(host_context);guest=page_for(guest_context)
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
 click(host,'auc-bid');click(host,'auc-pause-room')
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
 host.on('request',lambda r:trade_requests.append(r) if r.method=='POST' and r.url.endswith('/act') and 'propose-trade' in (r.post_data or '') else None)
 host.route('**/api/rooms/*/act',lambda route:held_trades.append(route) if 'propose-trade' in (route.request.post_data or '') else route.continue_())
 try:
  host.locator('[data-action="o-propose-trade"]').click();host.locator('[data-action="o-propose-trade"]').click()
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
 env=os.environ|{'DATABASE_URL':'','SUPABASE_URL':'','SUPABASE_ANON_KEY':'','EMAIL_SIGNIN':'','PORT':str(port),'POWERPLAY_DB_PATH':str(Path(folder)/'rooms.sqlite3'),'POWERPLAY_ONLINE_DB_PATH':str(Path(folder)/'online.sqlite3')}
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
    page.goto(BASE+'/app/');page.get_by_role('button',name='Single Player',exact=True).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*3 left'))).to_be_visible();page.get_by_role('button',name=re.compile(r'Reroll:.*3 left')).click();expect(page.get_by_role('button',name=re.compile(r'Reroll:.*2 left'))).to_be_visible();
    selected=sys.argv[1:]
    if not selected or '--solo' in selected:
     print('Checking solo auction and career',flush=True);solo(page);assert not errors,errors
    context.close()
    if not selected or '--draft' in selected:
     print('Checking complete single-player draft and season',flush=True);single_player_draft(browser)
    if not selected or '--pool' in selected:
     print('Checking player pool and sets',flush=True);pool_and_sets(browser)
    if not selected or '--multiplayer' in selected:
     print('Checking multiplayer auction',flush=True);multiplayer(browser)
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
