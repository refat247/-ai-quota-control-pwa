"""Synthetic-only Chromium smoke tests. No personal dataset or production writes."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright, Error

ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'
assert (DIST/'index.html').exists() and (DIST/'index.html').read_bytes()==(ROOT/'index.html').read_bytes(), 'run npm run build:hosting first'
HTML=(DIST/'index.html').read_text('utf8')
STORE='ai-quota-control-center-v1'
BASE='https://quota-test.example/'
GITHUB='https://refat247.github.io/-ai-quota-control-pwa/'

def fixture():
    subs=[{'id':f's{i}','provider':'SuperGrok' if i==5 else f'Synthetic Provider {i}', 'plan':f'Test Plan {i}', 'emails':'', 'status':'unknown'} for i in range(6)]
    windows=['weekly','5h','custom']
    quotas=[{'id':f'q{i}','subId':f's{i%6}','model':f'Test Pool {i}','scope':'synthetic','window':'weekly' if i%6==5 else windows[i%3], 'used':'15', 'nextReset':'','behavior':'manual','cycleHours':'','project':False,'verified':False,'note':''} for i in range(17)]
    milestones=[{'id':f'm{i}','title':f'Synthetic date {i}','date':'','kind':'test','note':''} for i in range(6)]
    return {'meta':{'snapshot':'synthetic','version':'3.3.1','updated':''}, 'subs':subs,'quotas':quotas,'milestones':milestones}

def assert_page(page,expression,msg):
    assert page.evaluate(expression), msg

def open_home_filters(page):
    if not page.locator('#cockpitFilters').evaluate('(e)=>e.open'):
        page.locator('#cockpitFilters summary').click()

def main():
    with sync_playwright() as p:
        executable=os.environ.get('CHROME_PATH')
        browser=p.chromium.launch(headless=True, executable_path=executable if executable else None, args=['--no-sandbox'])
        def get_page(width=390,host=BASE,add_init=None,stored=None,force_home_error=False,clock_time=None,with_locks=True):
            # This model environment blocks even localhost navigation. Chromium DOM
            # simulation uses an explicit in-memory localStorage and test-only
            # fileMode/origin substitutions. Do not classify as real HTTPS persistence.
            context=browser.new_context(viewport={'width':width,'height':700 if width==320 else 800 if width==360 else 844 if width==390 else 932 if width==430 else 780},service_workers='block')
            page=context.new_page()
            if clock_time is not None:
                page.clock.install(time=clock_time)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('dialog',lambda d:d.accept())
            seed={STORE:stored} if stored is not None else {}
            lock_js=("""Object.defineProperty(navigator,'locks',{configurable:true,value:{
                  request(name,fn){return Promise.resolve(fn({name}))}
                }});""" if with_locks else "Object.defineProperty(navigator,'locks',{configurable:true,value:undefined});")
            js="""window.__quotaStorage = %s;
                Object.defineProperty(window,'localStorage',{configurable:true,value:{
                  getItem(k){return Object.prototype.hasOwnProperty.call(window.__quotaStorage,k)?window.__quotaStorage[k]:null},
                  setItem(k,v){window.__quotaStorage[k]=String(v)},
                  removeItem(k){delete window.__quotaStorage[k]}
                }});
                %s
                """%(json.dumps(seed),lock_js)
            page.evaluate(js)
            if add_init: page.evaluate(add_init)
            fake=HTML.replace("const fileMode=!['http:','https:'].includes(location.protocol);","const fileMode=false;")
            fake=fake.replace("const sharedGitHubOrigin=location.origin==='https://refat247.github.io';", "const sharedGitHubOrigin=" + ("true" if host==GITHUB else "false") + ";")
            if force_home_error:
                fake=fake.replace('function overview(){', "function overview(){throw new TypeError('Synthetic home-only exception');",1)
            page.set_content(fake,wait_until='domcontentloaded')
            page.wait_for_selector('#appview .cockpit, #appview .page-head')
            assert not errors, f'JS errors: {errors}'
            return context,page,errors
        for width in [320,360,390,430,768,1366]:
            ctx,page,errs=get_page(width)
            assert_page(page,'document.documentElement.scrollWidth <= window.innerWidth',f'overflow at {width}')
            assert 'PRIVATE IMPORT HOLD' not in page.locator('#saveStatus').inner_text(), 'not github host'
            if width==390:
                # Correct first-use Home empty state plus guided Plan → Quota flow.
                assert 'No plans yet' in page.locator('#appview').inner_text(), 'first-run empty state incorrectly says filter miss'
                assert page.locator('[data-new="sub"]').count()>0, 'first-run Add Plan action missing'
                page.locator('button[data-tab="quotas"]').first.click()
                assert 'Start with a Plan' in page.locator('#appview').inner_text()
                page.locator('button[data-new="quota"]').first.click()
                assert page.locator('#sheetTitle').inner_text()=='Add plan', 'empty subscription opened impossible quota editor'
                assert 'Step 1 of 2' in page.locator('#sheetHint').inner_text()
                page.locator('input[name="provider"]').fill('Synthetic Provider')
                page.locator('input[name="plan"]').fill('Test Only')
                page.locator('#sheetSave').click()
                assert page.locator('#sheetTitle').inner_text()=='Add quota', 'Plan save did not resume quota form'
                assert 'Step 2 of 2' in page.locator('#sheetHint').inner_text()
                assert page.locator('select[name="subId"]').input_value()!=''
                page.locator('input[name="model"]').fill('Demo Model')
                page.locator('input[name="used"]').fill('42')
                page.locator('#sheetSave').click()
                saved=json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))
                assert len(saved['subs'])==1 and len(saved['quotas'])==1, 'guided Plan/Quota not saved'
                assert str(saved['quotas'][0]['used'])=='42'
                assert saved['quotas'][0]['subId']==saved['subs'][0]['id']
                print('PASS first-run: Add quota guides to Plan, resumes quota and saves')
            page.locator('button[data-tab="backup"]').first.click()
            assert page.locator('#pasteJSON').count()==1, 'missing paste UI'
            assert 'primary' in (page.locator('[data-action="exportJSON"]').get_attribute('class') or ''), 'safe Export must be primary'
            assert 'primary' not in (page.locator('[data-action="import"]').get_attribute('class') or ''), 'replace-all Import must not be primary'
            if width==390:
                data=fixture()
                data['subs'][0].update(cancelDate='2026-12-07', endDate='2026-12-31T20:49')
                data['quotas'][0]['nextReset']='2026-12-08 02:03'
                data['quotas'][1]['nextReset']=None
                data['milestones'][0]['date']='2028-02-29'
                page.locator('#pasteJSON').fill(json.dumps(data))
                page.locator('button[data-action="pasteImport"]').click()
                assert page.locator('#pasteJSON').input_value()=='', 'paste not cleared'
                # Verify file input also uses the common validated import path.
                page.locator('#filePicker').set_input_files(files={'name':'synthetic.json','mimeType':'application/json','buffer':json.dumps(data).encode()})
                page.wait_for_timeout(100)
                assert page.evaluate('localStorage.getItem("'+STORE+'")') is not None, 'file import failed'
                stored=json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))
                assert [len(stored[k]) for k in ('subs','quotas','milestones')]==[6,17,6], 'import counts'
                assert stored['subs'][0]['endDate']=='2026-12-31T20:49'
                assert stored['quotas'][0]['nextReset']=='2026-12-08 02:03'
                assert stored['quotas'][1]['nextReset'] is None
                assert stored['milestones'][0]['date']=='2028-02-29'
                # Import must reject an unsupported Grok five-hour window, even via paste.
                before_bad=page.evaluate('localStorage.getItem("'+STORE+'")')
                for table, field, value in (
                    ('subs','cancelDate','not-a-date'),
                    ('subs','endDate','2026-02-29'),
                    ('quotas','nextReset','2026-12-07 24:01'),
                    ('milestones','date',20261207),
                ):
                    bad=fixture()
                    bad[table][0][field]=value
                    invalid_json=json.dumps(bad)
                    page.locator('#pasteJSON').fill(invalid_json)
                    page.locator('[data-action="pasteImport"]').click()
                    assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_bad, f'paste accepted {field}'
                    page.locator('#filePicker').set_input_files(
                        {'name':'invalid-date.json','mimeType':'application/json','buffer':invalid_json.encode()})
                    page.wait_for_function("document.querySelector('#filePicker').value === ''")
                    assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_bad, f'file accepted {field}'
                print('PASS backup dates: valid mixed formats and missing values, malformed file/paste preserves saved bytes')
                bad=fixture();bad['quotas'][5]['window']='5h'
                page.locator('#pasteJSON').fill(json.dumps(bad))
                page.locator('button[data-action="pasteImport"]').click()
                assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_bad, 'invalid import replaced previously saved data'
                bad_alias=fixture();bad_alias['subs'][5]['provider']='xAI';bad_alias['quotas'][5]['window']='5h'
                page.locator('#pasteJSON').fill(json.dumps(bad_alias))
                page.locator('button[data-action="pasteImport"]').click()
                assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_bad, 'xAI 5h alias accepted'
                # v3.3.1 visual cockpit: ring cards, drilldowns, data remains untouched.
                page.locator('button[data-tab="overview"]').first.click()
                assert page.locator('#homeProviderList .provider-row').count()==6
                last_tile=page.locator('#homeProviderList .cockpit-tile').last
                last_tile.focus()
                assert last_tile.evaluate(
                    "tile => tile.getBoundingClientRect().bottom <= document.querySelector('#navigation').getBoundingClientRect().top"
                ), 'focused provider tile is behind bottom navigation'
                assert page.locator('.home-kpi').count()==3
                assert page.locator('.home-usage-legend .legend-item').count()==4
                assert page.locator('.provider-row[data-sub-id="s1"] [data-window="5h"] .home-pool-entry').count()==3
                assert 'Not tracked' in page.locator('.provider-row[data-sub-id="s1"] [data-window="weekly"]').inner_text()
                page.locator('.provider-row[data-sub-id="s1"]').click()
                assert page.locator('#cockpitDialog').evaluate('(x)=>x.open')
                assert page.locator('#cockpitDialog .cockpit-detail-row').count()==3
                assert page.locator('#cockpitDialog [data-quick]').count()==3
                page.evaluate('history.back()')
                page.wait_for_function('!document.querySelector("#cockpitDialog").open')
                assert page.locator('[data-dashboard="home"]').count()==1, 'Back left Home instead of closing dialog'
                page.locator('.provider-row[data-sub-id="s1"]').click()
                page.locator('#cockpitDialog [data-quick="q1"]').click()
                assert page.locator('#sheetback').evaluate('(x)=>x.classList.contains("open")'), 'drilldown quick edit failed'
                page.locator('#sheetCancel').click()
                page.wait_for_function('!document.querySelector("#sheetback").classList.contains("open")')
                # Provider editor cancellation returns to Home; successful save returns to provider.
                page.locator('.provider-row[data-sub-id="s1"]').click()
                page.locator('#cockpitDialog [data-quick="q1"]').click()
                page.locator('input[name="used"]').fill('61')
                page.locator('#sheetSave').click()
                page.wait_for_function('document.querySelector("#cockpitDialog").open')
                assert '61%' in page.locator('#cockpitDialog').inner_text(), 'Quick Save did not reopen same provider with updated value'
                page.locator('[data-close-cockpit]').click()
                page.locator('.provider-row[data-sub-id="s1"]').click()
                page.locator('#cockpitDialog [data-new="quota"]').click()
                assert page.locator('select[name="subId"]').input_value()=='s1', 'new model did not inherit selected provider'
                page.locator('#sheetCancel').click()
                page.locator('.provider-row[data-sub-id="s5"]').click()
                assert '5-hour pool: N/A' in page.locator('#cockpitDialog').inner_text()
                page.locator('[data-close-cockpit]').click()
                before_ui=page.evaluate('localStorage.getItem("'+STORE+'")')
                open_home_filters(page)
                page.locator('#homeSearch').fill('Synthetic Provider 1')
                assert page.locator('#homeProviderList .provider-row').count()==1
                page.locator('[data-clear-home]').click()
                assert page.locator('#homeProviderList .provider-row').count()==6
                page.locator('.provider-row[data-sub-id="s1"]').click()
                page.locator('#cockpitDialog [data-pin-provider="s1"]').click()
                open_home_filters(page)
                page.locator('[data-home-filter="pinned"]').click()
                assert page.locator('#homeProviderList .provider-row').count()==1
                open_home_filters(page)
                page.locator('[data-home-filter="all"]').click()
                open_home_filters(page)
                page.locator('[data-home-density="comfortable"]').click()
                assert page.evaluate('document.documentElement.dataset.quotaDensity')=='comfortable'
                assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_ui
                assert page.evaluate('localStorage.getItem("ai-quota-ui-preferences-v1")') is not None
                page.locator('button[data-tab="subscriptions"]').first.click()
                assert page.locator('.cockpit-plan-tile').count()==6
                page.locator('[data-open-plan="s1"]').click()
                assert page.locator('#cockpitDialog [data-edit="sub"]').count()==1
                page.locator('[data-close-cockpit]').click()
                page.locator('button[data-tab="deadlines"]').first.click()
                assert page.locator('.cockpit-segments button').count()==4
                assert page.locator('.cockpit-event-list .eventrow').count()<=3
                page.locator('[data-open-events="all"]').click()
                assert page.locator('#cockpitDialog').evaluate('(x)=>x.open')
                page.locator('[data-close-cockpit]').click()
                assert page.evaluate('localStorage.getItem("'+STORE+'")')==before_ui
                print('PASS v3.3.1 visual cockpit, plan/quotas/date navigation and untouched JSON')

                page.locator('button[data-tab="quotas"]').first.click()
                assert page.locator('.cockpit-icon-tile').count()==6, 'six quota provider shortcuts'
                assert page.locator('.cockpit-icon-tile .cockpit-ring').count()>=5, 'provider shortcut must show worst-used ring'
                page.locator('[data-quota-list="list"]').click()
                assert page.locator('#quotaList .quota-card').count()==17, 'all models retained'
                assert page.locator('#quotaList .compact-quota').count()==17, 'old tall quota cards not replaced'
                assert page.locator('#quotaList [data-quick]').count()==17, 'every model Update missing'
                page.locator('[data-quick="q0"]').first.click()
                assert page.locator('#sheetSave').inner_text()=='Save changes'
                assert page.locator('.layout').evaluate('(e)=>e.inert') is True, 'background not inert'
                page.locator('input[name="used"]').fill('140')
                page.locator('#sheetSave').click()
                assert page.locator('#sheetError').is_visible(), '140 must show inline validation error'
                assert page.locator('input[name="used"]').get_attribute('aria-invalid')=='true', 'invalid input must be announced'
                page.locator('input[name="used"]').fill('42')
                page.locator('#sheetSave').click()
                assert page.locator('.layout').evaluate('(e)=>e.inert') is False
                assert 'Saved automatically' in page.locator('#saveStatus').inner_text()
                saved_raw=page.evaluate('localStorage.getItem("'+STORE+'")')
                ctx2,page2,errs2=get_page(390,stored=saved_raw)
                stored=json.loads(page2.evaluate('localStorage.getItem("'+STORE+'")'))
                ctx2.close()
                assert str(stored['quotas'][0]['used'])=='42', 'quota reverted after reload'
                assert not errs,errs
                print('PASS 390px: 6/17/6 paste, Grok5h rejection, 42% edit, same-origin reload, focus inert')
            ctx.close()
            print('PASS viewport',width)
        # v3.3.1 synthetic thresholds; every color must retain a textual percentage/Unknown.
        color_fixture=fixture()
        color_fixture['quotas'][0]['used']='30'
        color_fixture['quotas'][1]['used']='80'
        color_fixture['quotas'][2]['used']='95'
        color_fixture['quotas'][3]['used']=''
        color_fixture['quotas'][4]['used']='0'
        fresh_iso=datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
        color_fixture['quotas'][13]['used']='100'
        color_fixture['quotas'][13]['nextReset']='2030-01-01 12:00'
        color_fixture['quotas'][13]['usageReading']={'source':'manual','recordedAt':fresh_iso}
        color_fixture['quotas'][14]['used']='95'
        color_raw=json.dumps(color_fixture)
        for width in (320,360,390,430):
            ctx,page,errs=get_page(width,stored=color_raw)
            assert page.locator('#homeProviderList .home-balance.good').count()>0, 'missing Home 100% Left balance'
            assert page.locator('#homeProviderList .home-balance.warn').count()>0, 'missing Home near/at-limit balance'
            assert page.locator('#homeProviderList .home-balance.unknown').count()>0, 'missing Home Unknown balance'
            assert page.locator('#homeProviderList .home-balance.untracked').count()>0, 'missing Home Not tracked balance'
            assert page.locator('.home-usage-legend').is_visible(), 'usage legend is missing'
            # 0% Left, 100% Left, Unknown and Not tracked stay distinct on Home and Quotas.
            page.locator('button[data-tab="quotas"]').first.click()
            page.locator('[data-quota-list="list"]').click()
            assert page.locator('#quotaList .cockpit-ring.tone-low .meter-text').filter(has_text='0%').count()>=1, 'zero must not be unknown'
            assert page.locator('#quotaList .cockpit-ring.tone-unknown').count()>=1, 'blank must remain Unknown in full list'
            page.locator('button[data-tab="overview"]').first.click()
            assert page.locator('#homeProviderList .provider-row').count()==6, 'six provider compact rows required'

            # Measure actual DOM geometry: no overlapping columns or text leaving account cards.
            metrics=page.evaluate("""() => {
              const tiles=[...document.querySelectorAll('#homeProviderList .home-account-card')];
              let overlap=0,outside=0;
              for(const tile of tiles){
                const box=tile.getBoundingClientRect();
                const cols=[...tile.querySelectorAll('.home-window-col')];
                const rects=cols.map(c=>c.getBoundingClientRect());
                for(let i=0;i<rects.length;i++){
                  const r=rects[i];
                  if(r.left<box.left-.5||r.right>box.right+.5)outside++;
                  for(let j=i+1;j<rects.length;j++){
                    const x=Math.min(r.right,rects[j].right)-Math.max(r.left,rects[j].left);
                    const y=Math.min(r.bottom,rects[j].bottom)-Math.max(r.top,rects[j].top);
                    if(x>.5&&y>.5)overlap++;
                  }
                }
              }
              return {overlap,outside,doc:document.documentElement.scrollHeight,
                      viewport:innerHeight,secondBottom:tiles[1]?.getBoundingClientRect().bottom,
                      nav:document.querySelector('#navigation')?.getBoundingClientRect().top};
            }""")
            assert metrics['overlap']==0, f'Home window columns overlap at {width}: {metrics}'
            assert metrics['outside']==0, f'Home window columns leave card at {width}: {metrics}'
            if width==320:
                page.locator('#homeProviderList .cockpit-tile').last.focus()
                assert page.locator('#homeProviderList .cockpit-tile').last.evaluate(
                    "tile => tile.getBoundingClientRect().bottom <= document.querySelector('#navigation').getBoundingClientRect().top"
                ), f'320px focused account card is behind navigation: {metrics}'
            print('Home measured geometry',width,metrics)
            page.locator('button[data-tab="quotas"]').first.click()
            centering=page.locator('.cockpit-icon-tile .cockpit-ring').first.evaluate("""r=>{
              const outer=r.getBoundingClientRect(),t=r.querySelector('.meter-text').getBoundingClientRect();
              return {dx:Math.abs((outer.left+outer.right-t.left-t.right)/2),
                      dy:Math.abs((outer.top+outer.bottom-t.top-t.bottom)/2)};
            }""")
            assert centering['dx']<=1.5 and centering['dy']<=1.5, f'A112 N2 ring text off-center {width}: {centering}'
            page.locator('button[data-tab="overview"]').first.click()

            s1_text=page.locator('.provider-row[data-sub-id="s1"]').inner_text()
            s2_text=page.locator('.provider-row[data-sub-id="s2"]').inner_text()
            assert '0% Left' in s1_text and 'At limit' in s1_text, s1_text
            assert '5% Left' in s2_text and 'Test Pool 2' in s2_text and 'Not tracked' in s2_text, s2_text
            assert 'Test Pool 13' in s1_text, 'individual model identity not shown'
            assert_page(page,'document.documentElement.scrollWidth <= window.innerWidth','v3.3.1 compact UI overflow')
            assert page.evaluate('localStorage.getItem("'+STORE+'")')==color_raw, 'UI changed original quota JSON'
            assert not errs, 'v3.3.1 JS errors: '+str(errs)
            ctx.close()
        print('PASS v3.3.1 manual color legend, per-model chips, quick vs comfortable and 320/390px')
        # The result is derived from saved records, including after a reset passes.
        weekly = fixture()
        dhaka = timezone(timedelta(hours=6))
        now = datetime(2026, 12, 8, 12, 0, tzinfo=dhaka)
        soon = (now + timedelta(hours=2)).strftime('%Y-%m-%d %H:%M')
        later = (now + timedelta(hours=6)).strftime('%Y-%m-%d %H:%M')
        past = (now - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M')
        fresh_at = (now - timedelta(minutes=30)).astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        weekly['subs'][0].update(provider='Gemini', plan='Gemini Pro', emails='Test A')
        weekly['subs'][1].update(provider='Gemini', plan='Gemini Pro', emails='Test B')
        weekly['subs'][2].update(status='cancelled')
        weekly['subs'][3].update(endDate=(now-timedelta(days=2)).strftime('%Y-%m-%d'), endDateVerified=True)
        weekly['quotas'] = [
            dict(weekly['quotas'][i], id=key, model=key, window=window, nextReset=reset,
                 used=used, project=project, cycleHours='168' if project else '',
                 usageReading={'source': 'manual', 'recordedAt': fresh_at} if used != '' else None)
            for i, key, window, reset, used, project in [
                (0, 'Soon low remaining', 'weekly', soon, '80', False),
                (1, 'Soon largest remaining', 'weekly', soon, 0, False),
                (4, 'Later balance', 'weekly', later, '10', False),
                (5, 'Later fourth', 'weekly', later, '40', False),
                (4, 'Date-only', 'weekly', soon[:10], '0', False),
                (4, 'Unknown usage', 'weekly', soon, '', False),
                (4, 'Past projected', 'weekly', past, '0', True),
                (4, 'Fully used', 'weekly', soon, '100', False),
                (4, 'Five hours', '5h', soon, '0', False),
                (2, 'Cancelled plan', 'weekly', soon, '0', False),
                (3, 'Expired plan', 'weekly', soon, '0', False),
            ]
        ]
        for q in weekly['quotas']:
            if q['usageReading'] is None:
                del q['usageReading']
        weekly_raw = json.dumps(weekly)
        ctx, page, errs = get_page(320, stored=weekly_raw, clock_time=now)
        page.set_viewport_size({'width': 320, 'height': 568})
        panel = page.locator('#weeklyPriority')
        rows = panel.locator('li')
        assert rows.count() == 3
        assert '100% left' in rows.nth(0).inner_text() and 'Test B' in rows.nth(0).inner_text()
        assert '20% left' in rows.nth(1).inner_text() and 'Test A' in rows.nth(1).inner_text()
        assert '90% left' in rows.nth(2).inner_text() and 'Later balance' in rows.nth(2).inner_text()
        assert '3 to check' in panel.inner_text() and '3 earliest of 4' in panel.inner_text()
        # 3.5.0: "Use first now" leads Home; the weekly card follows it directly.
        first_box, weekly_box = page.locator('#homeUseFirst').bounding_box(), page.locator('#homeNextWeekly').bounding_box()
        assert first_box['y'] < 200 and 0 <= weekly_box['y'] - (first_box['y'] + first_box['height']) <= 24
        assert panel.bounding_box()['width'] <= 320
        assert_page(page, 'document.documentElement.scrollWidth <= window.innerWidth', 'weekly card overflows')
        rows.nth(0).get_by_role('button').click()
        assert 'Test B' in page.locator('#cockpitDialog').inner_text()
        page.locator('[data-close-cockpit]').click()
        page.locator('#cockpitDialog').wait_for(state='hidden')
        page.clock.fast_forward(3 * 60 * 60 * 1000)
        assert rows.count() == 2 and 'Later balance' in rows.first.inner_text(), panel.inner_text()
        assert page.evaluate('localStorage.getItem("'+STORE+'")') == weekly_raw
        assert not errs, errs
        ctx.close()
        print('PASS Home weekly priorities: tie break, exclusions, mobile identity, expiry refresh and read-only state')
        # Expiry changes ranking, while a planned cancel is its own cue.
        expiry = json.loads(weekly_raw)
        expiry['subs'].append(dict(expiry['subs'][4], id='verified-end',
            endDate=(now+timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M'), endDateVerified=True))
        expiry['quotas'][2]['subId'] = 'verified-end'
        expiry['subs'][0]['cancelDate'] = (now+timedelta(days=2)).strftime('%Y-%m-%d')
        expiry['subs'][0]['endDate'] = (now+timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M')
        expiry['subs'][5].update(endDate=(now+timedelta(days=1)).strftime('%Y-%m-%d'), endDateVerified=True)
        expiry['quotas'][3]['nextReset'] = ''
        expiry_raw = json.dumps(expiry)
        ctx, page, errs = get_page(320, stored=expiry_raw, clock_time=now)
        priority = page.locator('#weeklyPriority > ol > li')
        assert 'Access ends' in priority.first.inner_text() and '90% left' in priority.first.inner_text()
        assert 'Test B' in priority.nth(1).inner_text()
        assert 'Test A' in priority.nth(2).inner_text() and 'Resets' in priority.nth(2).inner_text()
        warning = page.locator('[data-cancel-soon]')
        assert all(s in warning.inner_text() for s in ('Test A', '20% left', 'verify access end'))
        page.locator('[data-tab="subscriptions"]').first.click()
        page.locator('[data-open-plan="verified-end"]').click()
        page.locator('#cockpitDialog [data-edit="sub"]').click()
        assert page.locator('[name="endDateVerified"]').is_checked()
        page.locator('[name="endDate"]').fill((now+timedelta(days=5)).strftime('%Y-%m-%d'))
        assert not page.locator('[name="endDateVerified"]').is_checked()
        page.locator('#sheetCancel').click()
        page.locator('#sheetback').wait_for(state='hidden')
        page.locator('[data-open-plan="s0"]').click()
        assert all(s in page.locator('#cockpitDialog').inner_text() for s in ('Planned cancel', 'Access ends'))
        page.locator('[data-close-cockpit]').click()
        page.locator('#cockpitDialog').wait_for(state='hidden')
        page.locator('[data-tab="deadlines"]').first.click()
        page.locator('[data-date-mode="all"]').click()
        assert 'Planned cancel' in page.locator('.cockpit-event-list').inner_text()
        assert 'Access ends' in page.locator('.cockpit-event-list').inner_text()
        assert 'time unknown' in page.locator('.cockpit-event-list').inner_text()
        page.locator('[data-tab="overview"]').first.click()
        page.clock.fast_forward(7*60*60*1000)
        assert 'Access ends' in priority.first.inner_text()
        assert 'time unknown' in priority.first.inner_text()
        assert page.evaluate('localStorage.getItem("'+STORE+'")') == expiry_raw
        assert not errs, errs
        ctx.close()
        print('PASS Home expiry and planned cancel separation, date-only expiry, Plans and Dates labels')
        # Batch A data-driven filter regression: timed resets and type filters.
        # Synthetic Dhaka timestamps only; avoids user's private quota data.
        filter_data=fixture()
        dhaka=timezone(timedelta(hours=6))
        now_bd=datetime.now(dhaka)
        filter_data['quotas'][0]['nextReset']=(now_bd+timedelta(hours=3)).strftime('%Y-%m-%d %H:%M')
        filter_data['quotas'][2]['nextReset']=(now_bd-timedelta(hours=3)).strftime('%Y-%m-%d %H:%M')
        filter_raw=json.dumps(filter_data)
        ctx,page,errs=get_page(390,stored=filter_raw)
        open_home_filters(page)
        page.locator('[data-home-filter="soon"]').click()
        assert page.locator('#homeProviderList .provider-row').count()==1, 'soon filter should match one provider'
        assert page.locator('#homeProviderList .provider-row').first.get_attribute('data-sub-id')=='s0', 'soon filter provider mismatch'
        open_home_filters(page)
        page.locator('[data-home-filter="overdue"]').click()
        assert page.locator('#homeProviderList .provider-row').count()==1, 'overdue filter should match one provider'
        assert page.locator('#homeProviderList .provider-row').first.get_attribute('data-sub-id')=='s2', 'overdue filter provider mismatch'
        open_home_filters(page)
        page.locator('[data-home-filter="weekly"]').click()
        assert page.locator('#homeProviderList .provider-row[data-sub-id="s5"]').count()==1, 'weekly should include Grok weekly'
        open_home_filters(page)
        page.locator('[data-home-filter="5h"]').click()
        assert page.locator('#homeProviderList .provider-row[data-sub-id="s1"]').count()==1, '5-hour should include matching provider'
        assert page.locator('#homeProviderList .provider-row[data-sub-id="s5"]').count()==0, 'Grok must not acquire fake 5-hour pool'
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==filter_raw, 'Home filters modified quota JSON'
        assert not errs, f'Home filter JS errors: {errs}'
        ctx.close()
        print('PASS Batch A deterministic 24h/overdue/weekly/5h filtering; quota JSON unchanged')
        # F1: a formerly valid saved dataset made invalid by a plan/provider change
        # must enter non-destructive read-only recovery; it must not silently reset.
        corrupted=fixture()
        corrupted['subs'][1]['provider']='xAI'
        assert corrupted['quotas'][1]['window']=='5h'
        raw_corrupt=json.dumps(corrupted)
        ctx,page,_=get_page(390,stored=raw_corrupt)
        assert 'Read-only recovery' in page.locator('#appview').inner_text()
        assert page.locator('[data-action="exportRaw"]').count()==1
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw_corrupt
        page.locator('button[data-tab="subscriptions"]').first.click()
        assert 'Read-only recovery' in page.locator('#appview').inner_text()
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw_corrupt
        ctx.close()
        print('PASS F1 malformed cache preserves original raw data and locks editing')
        # F1: an edit to xAI must be rejected while a linked 5h quota exists.
        valid=fixture()
        ctx,page,_=get_page(390,stored=json.dumps(valid))
        page.locator('button[data-tab="subscriptions"]').first.click()
        page.locator('.cockpit-plan-tile[data-open-plan="s1"]').click()
        page.locator('#cockpitDialog [data-edit="sub"][data-id="s1"]').click()
        page.locator('input[name="provider"]').fill('xAI')
        page.locator('#sheetSave').click()
        assert json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))['subs'][1]['provider']=='Synthetic Provider 1'
        assert page.locator('#sheetback').evaluate('(e)=>e.classList.contains("open")') is True
        ctx.close()
        print('PASS F1 invalid provider rename blocked before localStorage write')
        # Shared-origin MUST NOT accept private JSON even when file-picker event is forced.
        ctx,page,_=get_page(390,GITHUB)
        assert 'PRIVATE IMPORT HOLD' in page.locator('#saveStatus').inner_text()
        page.locator('button[data-tab="backup"]').first.click()
        assert page.locator('#pasteJSON').is_disabled()
        assert page.locator('button[data-action="import"]').is_disabled()
        page.locator('#filePicker').set_input_files(files={'name':'dummy.json','mimeType':'application/json','buffer':json.dumps(fixture()).encode()})
        page.wait_for_timeout(300)
        assert page.evaluate('localStorage.getItem("'+STORE+'")') is None,'shared-origin import succeeded'
        page.locator('button[data-tab="subscriptions"]').first.click()
        page.locator('button[data-new="sub"]').first.click()
        assert not page.locator('#sheetback').evaluate('(e)=>e.classList.contains("open")'), 'editor opened on shared origin'
        assert page.evaluate('localStorage.getItem("'+STORE+'")') is None,'shared-origin manual edit wrote storage'
        ctx.close()
        # 3.6.2: dialog Delete on shared github.io origin must refuse with shared-origin alert, not confirm/save.
        gh_raw=json.dumps(fixture())
        ctx,page,errs=get_page(390,stored=gh_raw,host=GITHUB)
        gh_dialogs=[]
        page.on('dialog',lambda d:gh_dialogs.append((d.type,d.message)))
        page.locator('button[data-tab="subscriptions"]').first.click()
        page.locator('[data-open-plan="s0"]').click()
        page.locator('#cockpitDialog [data-delete="sub"]').click()
        assert gh_dialogs==[('alert','Editing is disabled on this shared GitHub Pages host. Use the dedicated Firebase web.app site.')], gh_dialogs
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==gh_raw, 'shared-origin dialog delete changed storage'
        ctx.close()
        print('PASS shared github.io origin import, manual editor and dialog delete blocked')
        # A86 root cause: multiple monthly renewal dates previously hit
        # ReferenceError because comparator referenced undefined 'o' not 'a'.
        # Tests use synthetic data only; never inspect owner localStorage.
        renewals=fixture()
        renewals['subs'][0]['renewDay']='24'
        renewals['subs'][1]['renewDay']='25'
        original_renewals=json.dumps(renewals)
        ctx,page,errs=get_page(390,stored=original_renewals)
        assert page.locator('#appview .home-kpi').count()==3, 'Home failed with two renewal dates'
        assert 'Home temporarily unavailable' not in page.locator('#appview').inner_text(), 'root bug still triggers the fallback'
        assert 'Synthetic Provider 0' in page.locator('.home-kpi').nth(1).inner_text(), 'incorrect earliest expected renewal'
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==original_renewals, 'Home changed stored synthetic data'
        ctx.close()
        print('PASS A86 two monthly renewals: Home renders and selects earliest without storage change')
        # A85 Android blank-Home regression: a synthetic view failure must show a
        # non-destructive recovery panel and keep original localStorage untouched.
        original=json.dumps(fixture())
        ctx,page,errs=get_page(390,stored=original,force_home_error=True)
        assert 'Home temporarily unavailable' in page.locator('#appview').inner_text()
        assert 'Diagnostic: TypeError' in page.locator('#appview').inner_text()
        assert page.locator('#saveStatus').inner_text().strip(), 'save status blank after Home exception'
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==original, 'Home fallback changed stored data'
        page.locator('button[data-tab="backup"]').first.click()
        assert 'Home temporarily unavailable' not in page.locator('#appview').inner_text(), 'backup navigation failed'
        assert page.locator('[data-action="exportJSON"]').count()>0, 'private export unavailable after Home error'
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==original, 'backup route mutated records'
        ctx.close()
        print('PASS A85 forced Home TypeError: visible error boundary, Backup available, storage unchanged')
        # Simulate quota-save storage failure, status must not claim saved.
        init="const real=window.localStorage.setItem.bind(window.localStorage); window.localStorage.setItem=function(k,v){if(k==='"+STORE+"')throw Error('Simulated quota storage failure');return real(k,v)};"
        ctx,page,_=get_page(390,BASE,init,stored=json.dumps(fixture()))
        page.locator('button[data-tab="quotas"]').first.click()
        page.locator('[data-quota-list="list"]').click()
        page.locator('[data-quick="q0"]').first.click()
        page.locator('input[name="used"]').fill('44')
        page.locator('#sheetSave').click()
        assert 'Not saved reliably' in page.locator('#saveStatus').inner_text()
        assert 'Saved automatically' not in page.locator('#saveStatus').inner_text()
        ctx.close(); print('PASS localStorage setItem failure status')
        # Paste-usage-text: SYNTHETIC samples only (not real /usage or /status output).
        def usage_ds(extra_claude_weekly=False):
            q=lambda i,sub,model,win,used:{'id':i,'subId':sub,'scope':'','model':model,'window':win,'used':used,'nextReset':'','behavior':'manual','cycleHours':'','project':False,'verified':False,'note':''}
            quotas=[q('u1','c1','Claude session','5h','10'),q('u2','c1','Claude weekly all','weekly','20'),q('u3','g1','Codex 5h','5h','30'),q('u4','g1','Codex weekly','weekly','40')]
            if extra_claude_weekly: quotas.append(q('u5','c2','Claude weekly all','weekly','50'))
            subs=[{'id':'c1','provider':'Claude Pro (synthetic)','plan':'P1','emails':'','status':'unknown'},{'id':'g1','provider':'ChatGPT Plus (synthetic)','plan':'P2','emails':'','status':'unknown'}]
            if extra_claude_weekly: subs.append({'id':'c2','provider':'Claude Max (synthetic)','plan':'P3','emails':'','status':'unknown'})
            return {'meta':{'snapshot':'synthetic','version':'3.3.1','updated':''},'subs':subs,'quotas':quotas,'milestones':[]}
        CODEX_TXT='Rate limits:\n  5h limit: [####--] 96% left (resets in 2h 15m)\n  Weekly limit: [###] 94% left (resets 14:30 on 28 Nov)\n'
        CLAUDE_TXT='Current session\n 12% used\nResets 3pm (Asia/Dhaka)\nCurrent week (all models)\n 34% used\nResets Nov 27, 9am (Asia/Dhaka)\n'
        def open_paste(page):
            page.locator('button[data-tab="quotas"]').first.click()
            page.locator('#usagePanel summary').click()
        ds=usage_ds(); raw0=json.dumps(ds)
        ctx,page,_=get_page(390,stored=raw0)
        reqs=[]; page.on('request',lambda r:reqs.append(r.url))
        open_paste(page)
        # Preview then Cancel: stored JSON byte-identical, textarea cleared.
        page.locator('#usagePaste').fill(CODEX_TXT); page.locator('[data-usage-action="preview"]').click()
        t=page.locator('#usagePanel').inner_text()
        assert 'Preview' in t and 'nothing saved yet' in t and 'used 4%' in t and 'used 6%' in t, t
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw0,'preview wrote storage'
        page.locator('[data-usage-action="cancel"]').click()
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw0,'cancel changed storage'
        page.locator('#usagePanel summary').click()
        assert page.locator('#usagePaste').input_value()=='', 'textarea not cleared after cancel'
        # Garbage: clear error, no change.
        page.locator('#usagePaste').fill('hello world 50% used'); page.locator('[data-usage-action="preview"]').click()
        assert 'No usage lines recognised' in page.locator('#usagePanel').inner_text()
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw0,'garbage changed storage'
        # Confirm Codex (remaining -> used): only matched pools get a new reading.
        page.locator('#usagePaste').fill(CODEX_TXT); page.locator('[data-usage-action="preview"]').click()
        assert page.locator('[data-usage-action="confirm"]').is_enabled()
        page.locator('[data-usage-action="confirm"]').click()
        st=json.loads(page.evaluate('localStorage.getItem("'+STORE+'")')); old=json.loads(raw0)
        qs={x['id']:x for x in st['quotas']}
        assert qs['u3']['used']=='4' and qs['u4']['used']=='6', qs
        assert qs['u3']['nextReset'] and qs['u4']['nextReset'].endswith('-11-28 14:30'), qs
        assert qs['u1']['used']=='10' and qs['u2']['used']=='20','unrelated pools changed'
        assert set(st)==set(old)
        assert all(qs[key]==old['quotas'][i] for i,key in enumerate(('u1','u2')))
        for key in ('u3','u4'):
            reading=qs[key]['usageReading']
            assert reading['source']=='paste'
            assert datetime.fromisoformat(reading['recordedAt']).tzinfo is not None
        assert 'read-back verified' in page.locator('#usagePanel').inner_text()
        page.locator('#usagePanel summary').click()
        assert page.locator('#usagePaste').input_value()=='','textarea not cleared after save'
        assert not reqs, f'network requests made: {reqs}'
        ctx.close(); print('PASS paste usage: preview/cancel byte-identical, garbage error, remaining->used confirm, no network')
        # Full resets list (Codex "Usage limit resets"): numbers unchanged, one note line saved, existing note kept, read-back verified.
        ds=usage_ds(False)
        for q in ds['quotas']:
            if q['id']=='u4': q['note']='my own note'
        raw2=json.dumps(ds); ctx,page,reqs=get_page(390,stored=raw2); open_paste(page)
        page.locator('#usagePaste').fill('Codex\nUsage limit resets\nAvailable 2\nFull reset (Weekly + 5 hr)\nExpires Dec 3, 2:15 AM GMT+6\nFull reset (Weekly + 5 hr)\nExpires Dec 5, 6:40 AM GMT+6\n')
        page.locator('[data-usage-action="preview"]').click()
        assert 'Full resets available: 2' in page.locator('#usagePanel').inner_text()
        page.locator('#usageResetPool').select_option('u4')
        page.locator('[data-usage-action="confirm"]').click()
        st=json.loads(page.evaluate('localStorage.getItem("'+STORE+'")')); old=json.loads(raw2)
        qs={x['id']:x for x in st['quotas']}; oq={x['id']:x for x in old['quotas']}
        import re
        assert qs['u4']['note'].startswith('my own note\nFull resets available: 2 ') and re.search(r'expires \d{4}-12-03 02:15; Weekly \+ 5 hr expires \d{4}-12-05 06:40$',qs['u4']['note']), qs['u4']['note']
        assert all(qs[k]['used']==oq[k]['used'] and qs[k].get('nextReset')==oq[k].get('nextReset') for k in qs),'numbers changed by full-reset save'
        assert all(qs[k]['note']==oq[k]['note'] for k in qs if k!='u4'),'other notes changed'
        assert set(st.keys())==set(old.keys()) and all(set(a.keys())==set(b.keys()) for a,b in zip(st['quotas'],old['quotas'])),'schema changed'
        assert 'read-back verified' in page.locator('#usagePanel').inner_text()
        assert not reqs, f'network requests made: {reqs}'
        # Foreign-timezone expiry is left out, not guessed.
        page.locator('#usagePanel summary').click()
        page.locator('#usagePaste').fill('Codex\nFull reset\nExpires Dec 3, 2:15 AM GMT-5\n'); page.locator('[data-usage-action="preview"]').click()
        assert page.locator('#usageError, [role="alert"]').first.is_visible() or 'No usage lines' in page.locator('#usagePanel').inner_text()
        ctx.close(); print('PASS paste usage: full resets saved as note line, numbers/schema unchanged, foreign timezone left out')
        # Ambiguous pools (two Claude weekly pools): never auto-picked; Confirm blocked until user chooses.
        ds=usage_ds(True); raw1=json.dumps(ds)
        ctx,page,_=get_page(390,stored=raw1); open_paste(page)
        page.locator('#usagePaste').fill('Current week (all models)\n 34% used\n'); page.locator('[data-usage-action="preview"]').click()
        assert page.locator('[data-usage-action="confirm"]').is_disabled(), 'ambiguous row confirmable without a choice'
        assert 'Choose a pool' in page.locator('#usagePanel').inner_text()
        page.locator('select[data-usage-row="0"]').select_option('u5')
        assert page.locator('[data-usage-action="confirm"]').is_enabled()
        page.locator('[data-usage-action="confirm"]').click()
        qs={x['id']:x for x in json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))['quotas']}
        assert qs['u5']['used']=='34' and qs['u2']['used']=='20' and qs['u1']['used']=='10','wrong pool updated'
        ctx.close(); print('PASS paste usage: ambiguous pool requires explicit choice')
        # Duplicate target: same text pasted twice maps both rows to one pool; Confirm blocked.
        ctx,page,_=get_page(390,stored=raw0); open_paste(page)
        page.locator('#usagePaste').fill('5h limit: 96% left\n5h limit: 90% left\n'); page.locator('[data-usage-action="preview"]').click()
        assert page.locator('[data-usage-action="confirm"]').is_disabled() and 'same pool' in page.locator('#usagePanel').inner_text()
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw0
        ctx.close(); print('PASS paste usage: duplicate target pool blocks confirm')
        # D01 fail-closed check: without navigator.locks, app stays read-only and refuses writes.
        ctx,page,_=get_page(390,stored=raw0,with_locks=False)
        assert 'READ-ONLY' in page.locator('#saveStatus').inner_text() and 'write lock' in page.locator('#saveStatus').inner_text(), 'missing read-only Web Locks status'
        page.locator('button[data-tab="backup"]').first.click()
        page.locator('#pasteJSON').fill(json.dumps(fixture()))
        page.locator('button[data-action="pasteImport"]').click()
        assert page.evaluate('localStorage.getItem("'+STORE+'")')==raw0, 'write succeeded without Web Locks'
        ctx.close(); print('PASS D01 fail-closed: without navigator.locks app stays read-only and blocks writes')
        if os.environ.get('QUOTA_REAL_ORIGIN_TEST') == '1':
            # GitHub-hosted runner can reach a real loopback HTTP origin.
            # This is stronger than the mock-store test, but not Android acceptance.
            import threading
            from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
            class QuietHandler(SimpleHTTPRequestHandler):
                def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(DIST),**kwargs)
                def log_message(self,*args):pass
            srv=ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
            thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
            try:
                url=f'http://127.0.0.1:{srv.server_address[1]}/'
                ctx=browser.new_context(viewport={'width':390,'height':780},service_workers='block')
                page=ctx.new_page(); page.on('dialog',lambda d:d.accept())
                page.goto(url,wait_until='domcontentloaded')
                page.locator('button[data-tab="backup"]').first.click()
                page.locator('#pasteJSON').fill(json.dumps(fixture()))
                page.locator('button[data-action="pasteImport"]').click()
                page.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
                assert len(json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))['quotas'])==17
                page.locator('button[data-tab="quotas"]').first.click()
                page.locator('[data-quota-list="list"]').click()
                page.locator('[data-quick="q0"]').first.click()
                page.locator('input[name="used"]').fill('42')
                page.locator('#sheetSave').click()
                page.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
                page.close()
                page=ctx.new_page();page.goto(url,wait_until='domcontentloaded')
                assert str(json.loads(page.evaluate('localStorage.getItem("'+STORE+'")'))['quotas'][0]['used'])=='42'
                print('PASS CI real localhost origin: imported 17 quotas; 42% survives new Chromium tab')
                ctx.close()
            finally:srv.shutdown();srv.server_close()
        browser.close()
if __name__=='__main__':main()
