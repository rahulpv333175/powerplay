"""Real browser concurrency/recovery checks against one disposable, pre-drafted room."""
import asyncio
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from online_service import OnlineService

COUNT = int(os.environ.get('POWERPLAY_SYNC_USERS', '4'))
BROWSER = os.environ.get('POWERPLAY_BROWSER', 'chromium')
assert COUNT in (4, 6, 8, 10)
OUT = ROOT / 'docs' / 'local-verification'
OUT.mkdir(parents=True, exist_ok=True)


async def logos(browser, base):
    teams = {'KTK':'Kochi Tuskers Kerala','GL':'Gujarat Lions','DCH':'Deccan Chargers','PWI':'Pune Warriors India','RPS':'Rising Pune Supergiant'}
    context = await browser.new_context(viewport={'width':1100,'height':530})
    page = await context.new_page()
    await page.goto(base+'/health')
    tiles = ''.join(f'<article><h2>{name}</h2><div class="dark"><img src="{base}/app/icons/teams/{code}.svg" alt="{name}"></div><div class="light"><img src="{base}/app/icons/teams/{code}.svg" alt="{name}"></div><div class="real-crests" data-team="{name}"></div></article>' for code,name in teams.items())
    await page.set_content(f'<base href="{base}/app/"><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="clubhouse.css"><style>body{{margin:20px;background:#13182b;color:white;font:14px system-ui}}main{{display:grid;grid-template-columns:repeat(5,1fr);gap:16px}}h1{{font:700 28px system-ui}}h2{{font-size:15px;height:38px}}img{{width:150px;height:125px;object-fit:contain}}article>div{{text-align:center;padding:6px;border-radius:8px;margin-bottom:10px}}.dark{{background:#080c1b}}.light{{background:white}}.real-crests{{height:74px;display:flex;align-items:center;justify-content:center}}</style><h1>Historical franchise logos</h1><main>'+tiles+'</main>')
    source=(ROOT/'app/app.js').read_text(encoding='utf-8')
    mapping=source[source.index('const TEAMS ='):source.index('let neutral = false;')]
    renderer=source[source.index('function badge('):source.index('// ---------- your club')]
    await page.add_script_tag(content=mapping+'\nconst esc=s=>String(s);\n'+renderer)
    await page.locator('.real-crests').evaluate_all('nodes=>nodes.forEach(n=>n.innerHTML=badge(n.dataset.team,true)+badge(n.dataset.team))')
    await page.locator('img').evaluate_all('images=>Promise.all(images.map(image=>image.decode()))')
    assert await page.locator('img').evaluate_all('images=>images.every(i=>i.complete&&i.naturalWidth>0&&i.naturalHeight>0)')
    assert await page.locator('.crest.official').evaluate_all('nodes=>nodes.length===10&&nodes.every(n=>getComputedStyle(n).clipPath==="none")')
    await page.screenshot(path=str(OUT/f'historical-logos-{BROWSER}.png'))
    await context.close()
    print('PASS: all five actual historical logos decode and render on dark and light backgrounds', flush=True)


async def check(browser, base, identities, code, path):
    errors, expected_errors, timings, batch_timings, deliberate_aborts = [], [], [], [], set()
    contexts, pages, pending_urls = [], [], []
    expect.set_options(timeout=30000)
    for i, identity in enumerate(identities):
        context = await browser.new_context(viewport={'width': 390 + i % 2 * 22, 'height': 844}, has_touch=True)
        await context.add_init_script('localStorage.setItem("floodlit-v3-online",' + json.dumps(json.dumps(dict(identity, code=code))) + ');')
        await context.add_init_script("""window.__syncPackets=[];const NativeEventSource=window.EventSource;window.EventSource=class extends NativeEventSource{constructor(...args){super(...args);this.addEventListener('message',e=>{const r=JSON.parse(e.data);window.__syncPackets.push({step:r.seasonStep,version:r.version});});}};""")
        page = await context.new_page()
        pending = set(); pending_urls.append(pending)
        page.on('request', lambda r, pending=pending: pending.add(r.url))
        page.on('requestfinished', lambda r, pending=pending: pending.discard(r.url))
        page.on('requestfailed', lambda r, pending=pending: pending.discard(r.url))
        def failed(request):
            if request in deliberate_aborts:
                deliberate_aborts.discard(request)
                expected_errors.append('Expected request failure: '+str(request.failure))
            elif not any(s in str(request.failure).lower() for s in ('abort','cancel','ns_binding')):
                errors.append('network: '+request.url.split('?')[0]+' '+str(request.failure))
        page.on('requestfailed', failed)
        page.on('console', lambda m: errors.append('console: '+m.text) if m.type=='error' and 'favicon' not in m.text and 'ERR_ABORTED' not in m.text else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('response', lambda r: errors.append(f'HTTP {r.status}: {r.url}') if r.status >= 500 else None)
        contexts.append(context); pages.append(page)
    def stored():
        with sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True) as db:
            return json.loads(db.execute('SELECT body FROM rooms WHERE code=?', (code,)).fetchone()[0])
    async def play(i, all=False, duplicate=False):
        page = pages[i]
        started = time.perf_counter()
        async with page.expect_response(lambda r: r.url.endswith(f'/api/rooms/{code}/act') and r.request.method == 'POST') as pending:
            action = 'o-sim-all' if all else 'o-next'
            if duplicate:
                await page.evaluate("""action=>{const b=document.querySelector(`[data-action="${action}"]`); b.click(); b.click();}""", action)
            else:
                await page.locator(f'[data-action="{action}"]').click()
        response = await pending.value
        assert response.ok, await response.text()
        room = (await response.json())['room']
        if not all:
            own = [m for m in room['season']['last'] if room['me']['team'] in (m['home'], m['away'])]
            assert len(own) == 1
            await expect(page.locator('.mc-top')).to_contain_text(own[0]['stage'])
            await expect(page.locator('#m-bug .team-logo')).to_have_attribute('alt', own[0]['innings'][0]['team'] + ' logo')
        (batch_timings if all else timings).append(round(time.perf_counter() - started, 3))
        return room
    async def finish(i):
        page = pages[i]
        await page.locator('[data-action="skip"]').click()
        await page.locator('#verdict [data-action="after-match"]').click()
        await expect(page.locator('[data-action="o-next"], [data-action="o-rematch"], .title h3').first).to_be_visible()
    async def assert_played(i, n):
        await expect(pages[i].locator('.dash table').first.locator('tbody tr.me td').nth(2)).to_have_text(str(n))
    try:
        await asyncio.gather(*(p.goto(base + '/app/') for p in pages))
        await asyncio.gather(*(expect(p.locator('[data-action="o-next"]')).to_be_visible() for p in pages))
        first = await asyncio.gather(*(play(i, duplicate=(i == 0)) for i in range(COUNT)))
        assert len(stored()['matches']) == COUNT // 2
        assert all(r['seasonStep'] == 1 and r['season'] == first[0]['season'] for r in first)
        print(f'PASS: {COUNT} simultaneous browsers each opened its own fixture; one shared matchday, duplicate tap ignored', flush=True)

        await asyncio.gather(*(p.wait_for_function('window.__syncPackets.some(p=>p.step===1)') for p in pages))
        packet_counts = [await p.evaluate('window.__syncPackets.length') for p in pages]
        await finish(0); await assert_played(0, 1)
        await play(0)
        for i, p in enumerate(pages[1:], 1):
            await expect(p.locator('.mc-top')).to_contain_text('Matchday 1')
            assert await p.evaluate('window.__syncPackets.length') == packet_counts[i], 'Another manager progress sent a redundant full room snapshot'
        await asyncio.gather(*(finish(i) for i in range(1, COUNT)))
        await asyncio.gather(*(assert_played(i, 1) for i in range(1, COUNT)))
        second = await asyncio.gather(*(play(i) for i in range(1, COUNT)))
        assert all(r['seasonStep'] == 2 for r in second)
        assert len(stored()['matches']) == COUNT
        print('PASS: completion updates each dashboard; a faster browser cannot replace slower playback or skip its next match', flush=True)

        # Commit the next round, deliver SSE first, then release the HTTP response.
        await finish(0)
        committed, release = asyncio.Event(), asyncio.Event()
        async def delay(route):
            response = await route.fetch()
            committed.set()
            await release.wait()
            await route.fulfill(response=response)
        await pages[0].route('**/api/rooms/' + code + '/act', delay, times=1)
        request = asyncio.create_task(play(0))
        await asyncio.wait_for(committed.wait(), 30)
        await expect(pages[0].locator('[data-action="o-next"]')).to_be_disabled()
        assert stored()['players'][0]['seasonStep'] == 3
        release.set(); delayed = await request
        assert delayed['seasonStep'] == 3
        print('PASS: SSE arriving before a delayed HTTP response opens exactly the requested match', flush=True)

        # Lose the response after the server commit, then recover the saved fixture.
        await finish(0)
        async def lose(route):
            await route.fetch()
            expected_errors.append('Deliberately aborted one committed simulation response')
            deliberate_aborts.add(route.request)
            await route.abort('aborted')
        await pages[0].route('**/api/rooms/' + code + '/act', lose, times=1)
        await pages[0].locator('[data-action="o-next"]').click()
        await expect(pages[0].locator('.fixture h3')).to_contain_text('Matchday 5')
        await pages[0].locator('[data-action="o-replay"]').click()
        await expect(pages[0].locator('.mc-top')).to_contain_text('Matchday 4')
        assert stored()['players'][0]['seasonStep'] == 4
        for p in pages[1:]:
            await expect(p.locator('.mc-top')).to_contain_text('Matchday 2')
        await finish(0)
        await asyncio.gather(*(finish(i) for i in range(1, COUNT)))
        await asyncio.gather(*(p.reload() for p in pages))
        for i, p in enumerate(pages):
            await expect(p.locator('[data-action="o-replay"]')).to_be_visible()
            await assert_played(i, 4 if i == 0 else 2)
        assert len(stored()['matches']) == 2 * COUNT
        print('PASS: lost response and refresh preserve independent positions and recover the committed match without duplicates', flush=True)

        # At the same position, final scores, standings and champion must converge.
        league = await asyncio.gather(*(play(i, all=True) for i in range(COUNT)))
        assert all(r['season'] == league[0]['season'] for r in league)
        final = await asyncio.gather(*(play(i, all=True) for i in range(COUNT)))
        assert all(r['phase'] == 'done' and r['season'] == final[0]['season'] for r in final)
        state = stored()
        signatures = [(m['stage'], m['home'], m['away']) for m in state['matches']]
        assert len(signatures) == len(set(signatures))
        for i, context in enumerate(contexts):
            profile = await (await context.request.post(base+'/api/profile', data=identities[i])).json()
            assert profile['rooms'] == 1
            own = await (await context.request.post(base+f'/api/rooms/{code}/matches', data=identities[i])).json()
            assert profile['won'] + profile['lost'] == len(own['matches'])
        assert not errors, errors
        result = dict(browser=BROWSER, users=COUNT, passed=True, matches=len(signatures), firstRoundSharedFixtures=COUNT//2,
                      oneMatchToPlaybackSeconds=dict(min=min(timings), max=max(timings)), batchSimulationSeconds=dict(min=min(batch_timings),max=max(batch_timings)), errors=errors, expectedErrors=expected_errors,
                      champion=final[0]['season']['champion'])
        (OUT/f'sync-{BROWSER}-{COUNT}.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
        print('PASS: every browser converged to identical final scores, standings and champion; profile records counted once', flush=True)
        print(json.dumps(result), flush=True)
    except Exception:
        print('BROWSER ERRORS:', errors, flush=True)
        print('PENDING REQUESTS:', [[url.split('?')[0] for url in pending] for pending in pending_urls], flush=True)
        for i, page in enumerate(pages):
            await page.screenshot(path=str(ROOT/'scratch'/f'sync-{BROWSER}-{i}-failure.png'))
        raise
    finally:
        for context in contexts:
            await context.close()


async def main():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'online.db'
        env = os.environ | {'DATABASE_URL':'', 'SUPABASE_URL':'', 'SUPABASE_ANON_KEY':'', 'EMAIL_SIGNIN':'',
                            'POWERPLAY_DB_PATH':str(Path(folder)/'auction.db'), 'POWERPLAY_ONLINE_DB_PATH':str(path)}
        with patch.dict(os.environ, env):
            service = OnlineService(path)
            identities = [service.create_session({'name':f'Sync manager {i}'}) for i in range(COUNT)]
            code = service.create_room(dict(identities[0], mode='league'))['code']
            for identity in identities[1:]:service.join_room(code, identity)
            room = service.rooms[code]
            for p, (name, keys) in zip(room['players'], service.ai_teams.items()):
                p.update(team=name, slots=keys[:], picks=keys[:], ready=True)
            room.update(phase='season', seasonSeed=291, auctionCode='sync-fixture', auctionCards={},
                        auctionTeams={p['team']:p['slots'] for p in room['players']})
            service._sim_season(room); service._save_room(room); service.store.close()
        for _ in range(100):
            with socket.socket() as sock:
                try:sock.bind(('127.0.0.1', 49152 + secrets.randbelow(16000)));port = sock.getsockname()[1];break
                except OSError:continue
        else:raise RuntimeError('No browser-safe local port available')
        env['PORT'] = str(port)
        base = f'http://127.0.0.1:{port}'
        with open(Path(folder)/'server.log', 'w') as log:
            process = subprocess.Popen([sys.executable,'-B','-X','utf8','server.py'], cwd=ROOT, env=env, stdout=log, stderr=log)
            try:
                async with async_playwright() as pw:
                    request = await pw.request.new_context()
                    for _ in range(100):
                        try:
                            if (await request.get(base+'/health')).ok:break
                        except Exception:pass
                        await asyncio.sleep(.1)
                    else:raise RuntimeError('Local sync test server did not start')
                    await request.dispose()
                    browser = await getattr(pw,BROWSER).launch()
                    try:
                        print(f'Checking {COUNT} concurrent {BROWSER} browsers on {base}', flush=True)
                        await logos(browser, base)
                        if '--logos-only' not in sys.argv:
                            await check(browser, base, identities, code, path)
                    finally:await browser.close()
            finally:
                process.terminate(); process.wait(timeout=10)
                log.flush()
                text = re.sub(r'([?&]token=)[^&\s"]+', r'\1[redacted]', Path(folder,'server.log').read_text())
                (OUT/f'sync-{BROWSER}-{COUNT}-server.log').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    asyncio.run(main())
