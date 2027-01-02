"""320/390 px browser smoke for quota-live/worker.js. Synthetic data only; providers are mocked."""
import pathlib, subprocess, time, urllib.request
from playwright.sync_api import sync_playwright

U = 'http://127.0.0.1:8799/'
server = subprocess.Popen(['node', str(pathlib.Path(__file__).with_name('quota_live_serve.mjs'))])
for _ in range(50):
    try:
        urllib.request.urlopen(U + '__mode/ok'); break
    except OSError:
        time.sleep(0.1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    for w in (320,390):
        urllib.request.urlopen(U+'__mode/ok')
        pg=b.new_page(viewport={'width':w,'height':800}); errs=[]
        pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(U)
        pg.fill('#token','wrong'); pg.click('#refresh'); pg.wait_for_selector('#openrouter .stale')
        assert 'token ভুল' in pg.inner_text('#status') and 'আজকের' not in pg.inner_text('#out')
        pg.fill('#token','synthetic-app-token-0000000000'); pg.click('#refresh'); pg.wait_for_selector('#openrouter .big')
        t=pg.inner_text('#out'); assert '38' in t and 'Pass বাকি: 59%' in t and '92%' in t and not pg.locator('.stale').count()
        for s in pg.locator('summary').all(): s.click()
        assert pg.evaluate('document.documentElement.scrollWidth')<=w
        urllib.request.urlopen(U+'__mode/fail'); pg.click('#refresh'); pg.wait_for_selector('.stale')
        t=pg.inner_text('#out'); assert pg.locator('.stale:visible').count()==2 and '38' in t
        pg.reload(); assert pg.locator('.stale:visible').count()==2
        pg.evaluate("localStorage.setItem('quota-live-snapshot', JSON.stringify({tokenharbor:{checkedAt:new Date().toISOString(),data:{plan:'Agent',planUsedPct:1,resetAt:'2000-01-01T00:00:00Z'}}}))"); pg.reload()
        assert 'weekly reset হয়ে গেছে' in pg.inner_text('#tokenharbor')
        pg.click('#forget'); assert pg.evaluate('Object.keys(localStorage).length')==0
        # expected resource errors: the 401 from the wrong token
        bad=[e for e in errs if '401' not in e]; assert not bad, bad
        print('PASS',w); pg.close()
    b.close()
finally:
    server.kill()
