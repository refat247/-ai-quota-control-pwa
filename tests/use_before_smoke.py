"""Use-before board, Full reset inventory and credit pools in Chromium. SYNTHETIC data only.

Run after `npm run build:hosting`:  python tests/use_before_smoke.py <evidence-dir>
The evidence directory receives screenshots of synthetic data; keep it outside the repository.
"""

import json
import re
import os
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mobile_decision_smoke import serve  # noqa: E402

STORE = 'ai-quota-control-center-v1'
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)  # 16:00 Asia/Dhaka
RECENT = (NOW - timedelta(hours=1)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
OLD = (NOW - timedelta(hours=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
WIDTHS = ((320, 568), (390, 844))
ROOT = Path(__file__).resolve().parents[1]


def board_data():
    providers = [('Claude', 'Claude Pro'), ('ChatGPT', 'ChatGPT Plus'), ('ChatGPT', 'ChatGPT Team'),
                 ('Gemini', 'Gemini Pro'), ('Grok', 'SuperGrok'), ('Token Pass', 'Agent Pass')]
    subs = [dict(id=f's{i}', provider=p, plan=plan, emails=f'Test Account {chr(65 + i)}', status='keep',
                 renewDay='', cancelDate='', endDate='', credit='', memo='') for i, (p, plan) in enumerate(providers)]
    subs.append(dict(subs[5], id='s9', plan='Old plan', status='cancelled'))
    quotas = []
    for i in range(22):
        window = 'weekly' if i % 3 else '5h'
        if i % 6 == 4 and window == '5h':
            window = 'weekly'  # Grok-like s4 has no 5-hour pool
        day = 13 + (i * 5) % 9
        quotas.append(dict(id=f'q{i}', subId=f's{i % 6}', model=f'Pool {i}', scope='synthetic', window=window,
                           used=str((i * 13) % 100), nextReset='' if i == 21 else f'2026-12-{day:02d} {i % 24:02d}:15',
                           behavior='manual', cycleHours='', project=False, verified=False, note='',
                           usageReading=dict(source='manual', recordedAt=OLD if i in (5, 11) else RECENT)))
    quotas.append(dict(quotas[0], id='q-old', subId='s9', model='Cancelled pool', usageReading=None))
    del quotas[-1]['usageReading']
    subs[0]['fullResets'] = [dict(id=f'r{i}', kind='full', expires=f'2026-12-{13 + 3 * i} 04:25', status='unused')
                             for i in range(3)]
    subs[1]['fullResets'] = [dict(id='r3', kind='weekly', expires='2026-12-14', status='unused'),
                             dict(id='r4', kind='5h', expires='2026-12-20 12:00', status='used'),
                             dict(id='r5', kind='full', expires='2026-12-10 12:00', status='unused')]
    base = dict(unit='usd', limit=None, used=None, balance=None, minBalance=None, resetAt='', firstUseAt='',
                windowHours=None, expires='', recordedAt=RECENT)
    subs[5]['creditPools'] = [
        dict(base, id='k1', name='Weekly credit', limit=2000, used=320, resetAt='2026-12-18 20:00'),
        dict(base, id='k2', name='Free requests', unit='count', limit=600, used=20, windowHours=24,
             firstUseAt='2026-12-12 09:00'),
        dict(base, id='k3', name='Paid balance', balance=820, minBalance=500, expires='2026-12-19'),
    ]
    subs[0]['duet'] = dict(weekly=dict(limit=50000, used=1200, reset='2026-12-16 07:00'),
                           daily=dict(limit=7500, used=900, reset='2026-12-13 05:40'), expires='2027-01-20 12:00')
    return dict(meta=dict(snapshot='synthetic', version='3.3.1', updated='2026-12-12 15:00', revision=3),
                subs=subs, quotas=quotas, milestones=[])


def revision27_shape():
    """Older backup layout: no duet, usageReading, fullResets or creditPools. Values are synthetic."""
    subs = [dict(id=f'p{i}', provider=p, plan=f'Plan {i}', emails=f'Test Account {i}', status='keep', renewDay='',
                 cancelDate='', endDate='', credit='', memo='') for i, p in enumerate(['Claude', 'ChatGPT', 'Grok'])]
    quotas = [dict(id=f'o{i}', subId=f'p{i % 3}', model=f'Old pool {i}', scope='synthetic',
                   window='weekly' if i % 3 == 2 or i % 2 else '5h', used=str(10 * i), nextReset='2026-12-14 09:00',
                   behavior='manual', cycleHours='', project=False, verified=False, note='') for i in range(6)]
    milestones = [dict(id=f'm{i}', title=f'Synthetic date {i}', date='2026-12-20', kind='test', note='') for i in range(2)]
    meta = dict(snapshot='synthetic', timezone='Asia/Dhaka', version='3.3.1', updated='2026-12-07 21:37',
                source='synthetic', changedAtISO='2026-12-07T15:37:53.221Z', revision=27)
    return dict(meta=meta, subs=subs, quotas=quotas, milestones=milestones)


def storage(page):
    return page.evaluate('(k) => localStorage.getItem(k)', STORE)


def fits(page, selector=None):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'page overflows horizontally'
    if selector:
        assert page.locator(selector).first.evaluate('(e) => e.scrollWidth <= e.clientWidth + 1'), selector


def open_provider(page, sub_id):
    page.locator('[data-tab="quotas"]').first.click()
    page.locator(f'.cockpit-icon-grid [data-open-provider="{sub_id}"]').click()
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    return dialog


def close_dialog(page):
    page.locator('#cockpitDialog [data-close-cockpit]').click()
    expect(page.locator('#cockpitDialog')).to_be_hidden()


def paste_import(page, dataset):
    page.locator('[data-tab="backup"]').first.click()
    page.locator('#pasteJSON').fill(json.dumps(dataset))
    page.locator('[data-action="pasteImport"]').click()
    page.evaluate("() => navigator.locks ? navigator.locks.request('ai-quota-control-center-v1-write', () => true) : true")
    page.wait_for_timeout(20)


def subs_by_id(raw):
    return {s['id']: s for s in json.loads(raw)['subs']}


def run(browser, origin, width, height, evidence):
    seed = board_data()
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block', accept_downloads=True)
    raw0 = json.dumps(seed)
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors, dialogs, foreign = [], [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    page.on('request', lambda r: None if r.url.startswith(origin) else foreign.append(r.url))
    page.goto(origin)

    # R1 board: deadline order, states, collapsed to 8, then all rows; viewing never writes storage (AC4).
    board = page.locator('#useBeforeBoard')
    expect(board).to_contain_text('Use-before board')
    assert board.locator('li.ub-row').count() == 8
    board.locator('[data-ub-toggle]').click()
    rows = board.locator('li.ub-row')
    total = rows.count()
    assert total >= 28, total  # 22 pools + 4 live resets + 3 credit pools + 2 Duet windows (minus cancelled)
    ms = [v for v in rows.evaluate_all('(els) => els.map(e => e.dataset.deadlineMs)')]
    dated = [int(v) for v in ms if v]
    first_undated = ms.index('') if '' in ms else len(ms)
    assert all(v for v in ms[:first_undated]) and not any(ms[first_undated:]), ms
    assert dated == sorted(dated), dated
    states = set(rows.evaluate_all('(els) => els.map(e => e.dataset.ubState)'))
    assert {'under', 'over', 'ok', 'stale'} <= states, states
    types = rows.evaluate_all('(els) => els.map(e => e.dataset.ubType)')
    assert types.count('reset') == 4 and types.count('credit') == 5, types
    assert 'Cancelled pool' not in board.inner_text()
    expect(board).to_contain_text('condition met')
    expect(board).to_contain_text('Estimate:')
    assert storage(page) == raw0, 'viewing the board changed stored data'
    fits(page, '#useBeforeBoard')
    board.locator('#ubTitle').scroll_into_view_if_needed()
    page.screenshot(path=evidence / f'{width}-board.png')

    # R3 inventory: value check, add/validate, mark used, edit, delete.
    dialog = open_provider(page, 's0')
    inventory = dialog.get_by_role('region', name='Full reset inventory')
    expect(inventory).to_contain_text('Full resets · 3 unused of 3')
    expect(inventory.locator('[data-reset-value]')).to_contain_text('Blocked (≥90% used)')
    fits(page, '#cockpitDialog')
    inventory.scroll_into_view_if_needed()
    page.screenshot(path=evidence / f'{width}-inventory.png')
    inventory.get_by_role('button', name='+ Add reset').click()
    expect(page.locator('#sheetTitle')).to_have_text('Add full reset')
    page.locator('[name="resetExpires"]').fill('tomorrow')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetError')).to_contain_text('valid expiry')
    assert storage(page) == raw0
    page.locator('[name="resetKind"]').select_option('weekly')
    page.locator('[name="resetExpires"]').fill('2026-12-26 11:20')
    fits(page, '.sheet')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    expect(page.locator('#cockpitDialog')).to_be_visible()
    s0 = subs_by_id(storage(page))['s0']
    assert len(s0['fullResets']) == 4 and s0['fullResets'][-1]['kind'] == 'weekly'
    assert s0['fullResets'][-1]['expires'] == '2026-12-26 11:20' and s0['fullResets'][-1]['status'] == 'unused'
    after = json.loads(storage(page))
    assert after['quotas'] == seed['quotas'] and after['subs'][1:] == seed['subs'][1:], 'unrelated records changed'
    page.locator('#cockpitDialog [data-reset-toggle="s0"][data-item="r0"]').click()
    expect(page.locator('#cockpitDialog [data-reset-id="r0"]')).to_contain_text('Used')
    assert subs_by_id(storage(page))['s0']['fullResets'][0]['status'] == 'used'
    page.locator('#cockpitDialog [data-edit="reset"][data-item="r1"]').click()
    expect(page.locator('#sheetTitle')).to_have_text('Edit full reset')
    page.locator('[name="resetExpires"]').fill('2026-12-16 08:30')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    assert subs_by_id(storage(page))['s0']['fullResets'][1]['expires'] == '2026-12-16 08:30'
    page.locator('#cockpitDialog [data-delete-nested="reset"][data-item="r2"]').click()
    expect(page.locator('#cockpitDialog [data-reset-id="r2"]')).to_have_count(0)
    assert [r['id'] for r in subs_by_id(storage(page))['s0']['fullResets']][:2] == ['r0', 'r1']
    assert len(subs_by_id(storage(page))['s0']['fullResets']) == 3
    close_dialog(page)

    # R4 credit pool: validation, save with balance condition and reading time.
    dialog = open_provider(page, 's3')
    dialog.get_by_role('button', name='+ Add credit pool').click()
    expect(page.locator('#sheetTitle')).to_have_text('Add credit pool')
    before = storage(page)
    for name, value in (('creditName', 'Free model'), ('creditLimit', '600'), ('creditUsed', '601'),
                        ('creditBalance', '8.20'), ('creditMinBalance', '5'), ('creditExpires', '2026-12-19')):
        page.locator(f'[name="{name}"]').fill(value)
    page.locator('[name="creditUnit"]').select_option('count')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetError')).to_contain_text('more than the limit')
    assert storage(page) == before
    page.locator('[name="creditUsed"]').fill('20')
    fits(page, '.sheet')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    pool = subs_by_id(storage(page))['s3']['creditPools'][0]
    assert {k: pool[k] for k in ('name', 'unit', 'limit', 'used', 'balance', 'minBalance', 'expires')} == dict(
        name='Free model', unit='count', limit=600, used=20, balance=820, minBalance=500, expires='2026-12-19'), pool
    assert pool['recordedAt'].endswith('Z')
    credits = page.locator('#cockpitDialog').get_by_role('region', name='Credit and free-allowance pools')
    expect(credits).to_contain_text('Balance $8.20 ≥ $5.00 · condition met')  # same wording as the Home board row
    fits(page, '#cockpitDialog')
    credits.scroll_into_view_if_needed()
    page.screenshot(path=evidence / f'{width}-credit.png')
    close_dialog(page)

    # R3 paste route: "Usage limit resets" list goes to the account inventory, duplicates skipped.
    page.locator('[data-tab="quotas"]').first.click()
    text = ('Codex\nUsage limit resets\nAvailable 2\nFull reset (Weekly + 5 hr)\nExpires Dec 13, 4:25 AM GMT+6\n'
            'Full reset (Weekly + 5 hr)\nExpires Dec 26, 11:20 AM GMT+6\n')
    for expected in ('2 resets added to inventory (0 already listed)', '0 resets added to inventory (2 already listed)'):
        page.locator('#usagePanel summary').click()
        page.locator('#usagePaste').fill(text)
        page.locator('[data-usage-action="preview"]').click()
        expect(page.locator('[data-usage-inventory]')).to_be_checked()
        page.locator('#usageResetPool').select_option('q1')
        page.locator('[data-usage-action="confirm"]').click()
        expect(page.locator('#usagePanel')).to_contain_text(expected)
        expect(page.locator('#usagePanel')).to_contain_text('read-back verified')
    pasted = subs_by_id(storage(page))['s1']['fullResets']
    assert len(pasted) == 5 and [r['expires'] for r in pasted[3:]] == ['2026-12-13 04:25', '2026-12-26 11:20'], pasted

    # Backup round trip keeps the optional fields.
    page.locator('[data-tab="backup"]').first.click()
    with page.expect_download() as download:
        page.locator('[data-action="exportJSON"]').click()
    exported = json.loads(Path(download.value.path()).read_text('utf-8'))
    assert exported == json.loads(storage(page))

    # Invalid inventory in an import is rejected; stored data stays byte-identical.
    before = storage(page)
    bad = deepcopy(exported)
    bad['subs'][0]['fullResets'][0]['kind'] = 'monthly'
    count = len(dialogs)
    paste_import(page, bad)
    assert storage(page) == before
    assert dialogs[count:] == ['Import stopped. Check the Full reset inventory and credit pool entries.'], dialogs[count:]

    # R7 compatibility: revision-27-shape backup imports intact and the board works without the new fields.
    old = revision27_shape()
    paste_import(page, old)
    imported = json.loads(storage(page))
    assert imported['subs'] == old['subs'] and imported['quotas'] == old['quotas']
    assert imported['milestones'] == old['milestones'] and imported['meta']['revision'] == 28
    page.locator('[data-tab="overview"]').first.click()
    expect(page.locator('#useBeforeBoard')).to_contain_text('Use-before board · 6')
    settled = storage(page)
    page.reload()
    expect(page.locator('#useBeforeBoard')).to_contain_text('STALE')
    assert storage(page) == settled, 'reload without new fields changed data'

    # Removing the new fields from stored data: app still renders, nothing rewritten.
    stripped = deepcopy(exported)
    for sub in stripped['subs']:
        sub.pop('fullResets', None)
        sub.pop('creditPools', None)
    raw = json.dumps(stripped)
    page.evaluate('([k, v]) => localStorage.setItem(k, v)', [STORE, raw])
    page.reload()
    expect(page.locator('#useBeforeBoard')).to_contain_text('Use-before board')
    assert page.locator('#useBeforeBoard li[data-ub-type="reset"]').count() == 0
    assert storage(page) == raw
    fits(page, '#useBeforeBoard')

    assert not errors, errors
    assert not foreign, foreign
    context.close()
    print(f'PASS use-before {width}x{height}: board order/states, reset CRUD, credit pool, paste->inventory, '
          'backup round trip, invalid import rejected, old backup import, fields removed, no overflow, no network')


def regression_data():
    """Synthetic fixture for the independent-review regressions (D1, D4, D7, D9, D12, D13, D14, N2, N4, N9)."""
    subs = [dict(id='z0', provider='Claude', plan='Ending plan', emails='Test Account Z', status='keep', renewDay='',
                 cancelDate='', endDate='2026-12-13 16:00', endDateVerified=True, credit='', memo=''),
            dict(id='z1', provider='ChatGPT', plan='Full list plan', emails='Test Account Y', status='keep', renewDay='',
                 cancelDate='', endDate='', credit='', memo='',
                 fullResets=[dict(id=f'u{i}', kind='5h', expires='', status='used') for i in range(60)]),
            dict(id='z2', provider='ChatGPT', plan='No pool plan', emails='Test Account X', status='keep', renewDay='',
                 cancelDate='', endDate='', credit='', memo=''),
            dict(id='zc', provider='ChatGPT', plan='Cancelled plan', emails='Test Account W', status='cancelled',
                 renewDay='', cancelDate='', endDate='', credit='', memo='')]
    reading = dict(source='manual', recordedAt=RECENT)
    quotas = [dict(id='zq0', subId='z0', model='All models', scope='synthetic', window='weekly', used='20',
                   nextReset='2026-12-18 16:00', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading),
              dict(id='zq1', subId='z1', model='Codex', scope='synthetic', window='weekly', used='99.995',
                   nextReset='2026-12-17 16:00', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading),
              dict(id='zqc', subId='zc', model='Codex', scope='synthetic', window='weekly', used='40',
                   nextReset='2026-12-18 10:00', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading)]
    return dict(meta=dict(snapshot='synthetic', version='3.3.1', updated='2026-12-12 15:00', revision=5),
                subs=subs, quotas=quotas, milestones=[])


def run_regressions(browser, origin, width, height):
    seed = regression_data()
    raw0 = json.dumps(seed)
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors, dialogs = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    page.goto(origin)
    board = page.locator('#useBeforeBoard')

    # D1: access end before the reset -> deadline and estimate use the access end, state UNDER-USE.
    ending = board.locator('li[data-ub-type="quota"]').filter(has_text='Ending plan')
    expect(ending).to_contain_text('Access ends')
    expect(ending).to_contain_text('used by access end')
    assert ending.get_attribute('data-ub-state') == 'under', ending.inner_text()
    # D7: "<0.01%" is shown once-escaped, never as "&lt;".
    tiny = board.locator('li[data-ub-type="quota"]').filter(has_text='Full list plan')
    expect(tiny).to_contain_text('<0.01% left')
    assert '&lt;' not in board.inner_text()

    # D12: the live refresh does not rebuild the board under keyboard focus.
    button = ending.locator('button')
    button.focus()
    page.clock.run_for(65000)
    assert page.evaluate('document.activeElement && document.activeElement.closest("#useBeforeBoard li") !== null'), \
        'board refresh dropped keyboard focus'
    button.blur()
    page.clock.run_for(31000)
    expect(ending).not_to_contain_text('1d 0h left')

    # D13: the 61st reset gets an inline limit message; storage unchanged.
    dialog = open_provider(page, 'z1')
    dialog.get_by_role('button', name='+ Add reset').click()
    page.locator('[name="resetExpires"]').fill('2026-12-26 11:20')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetError')).to_contain_text('60 Full reset entries')
    assert storage(page) == raw0
    page.keyboard.press('Escape')
    expect(page.locator('#sheetback')).to_be_hidden()

    # D14: a date-only first use is refused with guidance.
    dialog = open_provider(page, 'z1')
    dialog.get_by_role('button', name='+ Add credit pool').click()
    for name, value in (('creditName', 'Daily cap'), ('creditLimit', '75'), ('creditUsed', '9'),
                        ('creditWindowHours', '24'), ('creditFirstUseAt', '2026-12-12')):
        page.locator(f'[name="{name}"]').fill(value)
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetError')).to_contain_text('First use needs a time')
    assert storage(page) == raw0
    page.keyboard.press('Escape')
    expect(page.locator('#sheetback')).to_be_hidden()

    # D9: the inventory account is chosen apart from the note pool, so an account without quota pools can
    # receive pasted resets; with "Do not save a note line" no note changes. Unticked -> inventory not saved.
    page.locator('[data-tab="quotas"]').first.click()
    page.locator('#usagePanel summary').click()
    page.locator('#usagePaste').fill('Codex\nUsage limit resets\nAvailable 1\nFull reset (Weekly + 5 hr)\n'
                                     'Expires Dec 20, 4:00 AM GMT+6\n')
    page.locator('[data-usage-action="preview"]').click()
    # N2: a cancelled account's pool or inventory is never offered or chosen for pasted resets.
    assert page.locator('#usageResetPool option[value="zqc"]').count() == 0
    assert page.locator('#usageInvSub option[value="zc"]').count() == 0
    assert page.locator('#usageInvSub').input_value() != 'zc'
    # N9: an explicit blank account choice stays blank and blocks saving; the checkbox row is a 44px target.
    page.locator('#usageInvSub').select_option('z2')
    page.locator('#usageInvSub').select_option('')
    expect(page.locator('#usageInvSub')).to_have_value('')
    expect(page.locator('[data-usage-action="confirm"]')).to_be_disabled()
    assert page.locator('#usagePanel label.inline-check').first.bounding_box()['height'] >= 44
    page.locator('#usageResetPool').select_option('skip')
    page.locator('[data-usage-inventory]').uncheck()
    expect(page.locator('#usagePanel')).to_contain_text('Inventory: not saved')
    expect(page.locator('[data-usage-action="confirm"]')).to_be_disabled()
    page.locator('[data-usage-inventory]').check()
    expect(page.locator('#usagePanel')).to_contain_text('Choose an account for the Full reset inventory')
    expect(page.locator('[data-usage-action="confirm"]')).to_be_disabled()
    page.locator('#usageInvSub').select_option('z2')
    before_notes = [q['note'] for q in json.loads(storage(page))['quotas']]
    page.locator('[data-usage-action="confirm"]').click()
    expect(page.locator('#usagePanel')).to_contain_text('1 reset added to inventory (0 already listed)')
    after = json.loads(storage(page))
    z2 = {s['id']: s for s in after['subs']}['z2']
    assert [(r['kind'], r['expires'], r['status']) for r in z2['fullResets']] == [('full', '2026-12-20 04:00', 'unused')]
    assert [q['note'] for q in after['quotas']] == before_notes, 'no note line when Do not save a note line is chosen'

    # D4: another tab saved after this tab loaded -> Mark used / Delete refuse to overwrite it.
    other = context.new_page()
    other.goto(origin)
    tab2 = json.loads(storage(other))
    tab2['subs'][0]['creditPools'] = [dict(id='t2', name='Tab two pool', unit='usd', limit=1000, used=0, balance=None,
                                           minBalance=None, resetAt='', firstUseAt='', windowHours=None, expires='')]
    tab2_raw = json.dumps(tab2)
    other.evaluate('([k, v]) => localStorage.setItem(k, v)', [STORE, tab2_raw])
    other.close()
    dialog = open_provider(page, 'z1')
    count = len(dialogs)
    dialog.locator('[data-reset-toggle="z1"][data-item="u0"]').click()
    dialog.locator('[data-delete-nested="reset"][data-item="u1"]').click()
    assert dialogs[count:] == ['Saved data changed in another tab. Reopen the app before updating.'] * 2, dialogs[count:]
    assert storage(page) == tab2_raw, 'another tab\'s save was overwritten'
    # N4 + R7: the full plan editor refuses upfront on a stale tab before opening, and storage keeps the other tab's save.
    before_edit_dialogs = len(dialogs)
    dialog.locator('[data-edit="sub"]').first.click()
    page.wait_for_timeout(120)
    assert dialogs[before_edit_dialogs:] == ['Saved data changed in another tab. Reopen the app before updating.'], dialogs[before_edit_dialogs:]
    expect(page.locator('#sheetback')).to_be_hidden()
    assert storage(page) == tab2_raw, 'full editor overwrote another tab\'s save'

    assert not errors, errors
    context.close()
    print(f'PASS review regressions {width}x{height}: access-end cap, <0.01%, focus kept on refresh, 60-reset limit, '
          'date-only first use, paste->inventory for an account without pools, cancelled account never chosen, '
          'blank account stays blank, 44px checkbox, two-tab overwrite refused (incl. full plan editor)')


STALE = 'Saved data changed in another tab. Reopen the app before updating.'


def review3_data():
    """Synthetic fixture for the third independent review (M1-M3, M5, M7, M9, M10)."""
    reading = dict(source='manual', recordedAt=RECENT)
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT)
    s0 = dict(id='s0', provider='Claude', plan='Claude Pro', emails='Test Account A', status='keep', renewDay='',
              cancelDate='', endDate='2026-12-13 16:00', endDateVerified=True, credit='', memo='seed',
              creditPools=[dict(credit, id='k1', name='Weekly credit', limit=10000, used=2000,
                                resetAt='2026-12-18 16:00', windowHours=168, expires=''),
                           dict(credit, id='k2', name='Expired pool', limit=10000, used=2000,
                                resetAt='2026-12-18 16:00', windowHours=168, expires='2026-12-11 16:00')],
              fullResets=[dict(id='r0', kind='full', expires='2026-12-15 04:25', status='unused'),
                          dict(id='r1', kind='full', expires='2026-12-16 04:25', status='unused')])
    s1 = dict(id='s1', provider='Claude', plan='Claude Max', emails='Test Account B', status='keep', renewDay='',
              cancelDate='', endDate='', credit='', memo='',
              duet=dict(weekly=dict(limit=10000, used=2000, reset='2026-12-18 16:00', recordedAt=OLD), daily=None,
                        expires='2027-01-20 12:00', recordedAt=OLD))
    sc = dict(id='sc', provider='ChatGPT', plan='Old ChatGPT', emails='Test Account C', status='cancelled', renewDay='',
              cancelDate='', endDate='', credit='', memo='')
    quotas = [dict(id='qc', subId='sc', model='Codex', scope='synthetic', window='weekly', used='40',
                   nextReset='2026-12-18 10:00', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading)]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s0, s1, sc], quotas=quotas, milestones=[])


def run_review3(browser, origin, width, height):
    seed = review3_data()
    raw0 = json.dumps(seed)
    newer = dict(seed, meta=dict(seed['meta'], revision=9), subs=[dict(seed['subs'][0], memo='newer write')] + seed['subs'][1:])
    newer_raw = json.dumps(newer)

    def fresh():
        context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                      timezone_id='Asia/Dhaka', service_workers='block')
        context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                                f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
        page = context.new_page()
        page.clock.install(time=NOW)
        errors, dialogs = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
        page.goto(origin)
        return context, page, errors, dialogs

    def click_js(page, selector):
        assert page.evaluate('(s) => { const el = document.querySelector(s); if (el) el.click(); return !!el; }', selector), selector

    context, page, errors, dialogs = fresh()
    # M5 + M7: one evaluation for the board and the provider sheet; paced credit shows the %/day estimate.
    k1 = page.locator('#useBeforeBoard li[data-ub-type="credit"]').filter(has_text='Weekly credit').first
    assert k1.get_attribute('data-ub-state') == 'under'
    assert '/day uses it all' in k1.text_content()
    # M3: a pool whose own expiry has passed is not on the board; the sheet keeps it as history.
    assert page.locator('#useBeforeBoard li').filter(has_text='Expired pool').count() == 0
    click_js(page, '[data-open-provider="s0"]')
    expect(page.locator('#cockpitDialog [data-credit-id="k1"]')).to_contain_text('UNDER-USE RISK')
    expect(page.locator('#cockpitDialog [data-credit-id="k2"]')).to_contain_text('Ended · expiry passed')
    # M2: another tab saves while the Delete confirm is open -> the commit-time guard refuses.
    page.evaluate('([k, v]) => { window.confirm = (m) => { if (/Delete/.test(String(m))) localStorage.setItem(k, v); return true; }; }',
                  [STORE, newer_raw])
    page.locator('#cockpitDialog [data-delete-nested="reset"][data-item="r0"]').click()
    expect(page.locator('#cockpitDialog')).to_be_hidden()
    page.wait_for_timeout(200)
    assert storage(page) == newer_raw, 'nested Delete overwrote a newer save'
    assert dialogs[-1] == STALE, dialogs
    context.close()

    context, page, errors, dialogs = fresh()
    # M2: another tab saves between the Mark used guard and the overlay's popstate callback.
    page.evaluate('([k, v]) => { const back = history.back.bind(history); history.back = () => { localStorage.setItem(k, v); back(); }; }',
                  [STORE, newer_raw])
    click_js(page, '[data-open-provider="s0"]')
    page.locator('#cockpitDialog [data-reset-toggle="s0"][data-item="r0"]').click()
    page.wait_for_timeout(300)
    assert storage(page) == newer_raw, 'Mark used overwrote a newer save'
    context.close()

    context, page, errors, dialogs = fresh()
    # M1: import from a stale tab, and over a stored copy that became malformed after load, is refused.
    page.evaluate('([k, v]) => localStorage.setItem(k, v)', [STORE, newer_raw])
    paste_import(page, dict(seed, subs=[dict(seed['subs'][0], memo='imported')] + seed['subs'][1:]))
    assert storage(page) == newer_raw, 'stale-tab import replaced a newer save'
    page.reload()
    page.evaluate('(k) => localStorage.setItem(k, "{")', STORE)
    paste_import(page, seed)
    assert storage(page) == '{', 'import overwrote a malformed stored copy (F1)'
    context.close()

    context, page, errors, dialogs = fresh()
    # M9: a date-only Duet edit keeps the old reading time; "checked just now" refreshes that window.
    click_js(page, '[data-open-provider="s1"]')
    click_js(page, '#cockpitDialog [data-edit="duet"][data-id="s1"]')
    page.locator('#editForm [name="duetExpires"]').fill('2027-01-25 12:00')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    duet = json.loads(storage(page))['subs'][1]['duet']
    assert duet['expires'] == '2027-01-25 12:00' and duet['weekly']['recordedAt'] == OLD, duet
    expect(page.locator('#useBeforeBoard li[data-ub-type="credit"]').filter(has_text='Weekly promo').first).to_contain_text('Old reading')
    click_js(page, '[data-open-provider="s1"]')
    click_js(page, '#cockpitDialog [data-edit="duet"][data-id="s1"]')
    page.locator('#editForm [name="readingChecked"]').check()
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    assert json.loads(storage(page))['subs'][1]['duet']['weekly']['recordedAt'] not in (OLD, None)
    # M10: with only a cancelled matching account, its quota is not offered for the reset note line.
    page.locator('[data-tab="quotas"]').first.click()
    page.locator('#usagePanel summary').click()
    page.locator('#usagePaste').fill('Codex\nUsage limit resets\nAvailable 1\nFull reset (Weekly + 5 hr)\n'
                                     'Expires Dec 20, 4:00 AM GMT+6\n')
    page.locator('[data-usage-action="preview"]').click()
    assert page.locator('#usageResetPool option[value="qc"]').count() == 0
    assert not errors, errors
    context.close()
    print(f'PASS review-3 regressions {width}x{height}: one evaluation for board and sheet, expired pool off the board, '
          '%/day estimate, commit-time two-tab guard (Delete, Mark used, import, malformed copy kept), Duet reading time '
          'kept on date-only edit and refreshed when checked, cancelled quota not offered')



def status_text(el):
    """State, deadline and estimate of one pool row, as rendered by the shared status renderer (board or sheet)."""
    est = el.locator('.ub-est')
    text = est.text_content() if est.count() else ''
    text = text[text.find('Estimate:'):] if 'Estimate:' in text else ''
    return '|'.join([el.get_attribute('data-ub-state') or '', el.locator('.ub-when').text_content(),
                     text, el.locator('.ub-state').text_content()])


def review4_data():
    """Synthetic fixture for the fourth independent review (P2-P7, M7): sheet rows come from the board's rows."""
    reading = dict(source='manual', recordedAt=RECENT)
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT)
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep')
    s0 = dict(base, id='s0', provider='Claude', plan='Claude Pro', emails='Test Account A', endDate='',
              creditPools=[dict(credit, id='k1', name='Expiry capped', limit=10000, used=8000, resetAt='2026-12-18 16:00',
                                windowHours=168, expires='2026-12-13 04:00', extra='kept by edits'),
                           dict(credit, id='k2', name='Expired pool', limit=10000, used=2000, resetAt='2026-12-18 16:00',
                                windowHours=168, expires='2026-12-11 16:00')],
              fullResets=[dict(id='r5', kind='5h', expires='2026-12-20 04:00', status='unused')],
              duet=dict(weekly=dict(limit=10000, used=2000, reset='2026-12-18 16:00', recordedAt=OLD),
                        daily=dict(limit=1000, used=100, reset='2026-12-13 10:00', recordedAt=RECENT), expires=''))
    s1 = dict(base, id='s1', provider='ChatGPT', plan='Ended plan', emails='Test Account B', endDate='2026-12-12 15:50',
              endDateVerified=True, creditPools=[dict(credit, id='k3', name='After access', limit=10000, used=8000,
                                                     resetAt='2026-12-18 16:00', windowHours=168, expires='')])
    quotas = [dict(id='qw', subId='s0', model='Claude', scope='synthetic', window='weekly', used='95',
                   nextReset='2026-12-15 16:00', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading),
              dict(id='qd', subId='s0', model='Opus', scope='synthetic', window='weekly', used='5',
                   nextReset='2026-12-12', behavior='manual', cycleHours='', project=False, verified=False,
                   note='', usageReading=reading)]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s0, s1], quotas=quotas, milestones=[])


def run_review4(browser, origin, width, height):
    raw0 = json.dumps(review4_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: d.accept())
    page.goto(origin)

    def click_js(selector):
        assert page.evaluate('(s) => { const el = document.querySelector(s); if (el) el.click(); return !!el; }', selector), selector

    # P2: 95% left with the reset later today (date only) is UNDER-USE on the board, not OK.
    qd = page.locator('#useBeforeBoard li[data-ub-type="quota"]').filter(has_text='Opus').first
    assert qd.get_attribute('data-ub-state') == 'under', qd.text_content()
    # One renderer: each sheet row repeats the board row's evaluated text exactly.
    board = {status_text(li) for li in page.locator('#useBeforeBoard li[data-ub-type="credit"]').all()}
    click_js('[data-open-provider="s0"]')
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    sheet = {status_text(el) for el in dialog.locator('[data-credit-id] , [data-duet-window]').all()
             if el.get_attribute('data-ub-state') and 'Ended' not in el.text_content()}
    assert len(board) == 3 and sheet == board, (sheet, board)
    # P4a: the expiry cap is named as the expiry. P4b: an ended pool shows its past end, no future reset.
    k1 = dialog.locator('[data-credit-id="k1"]')
    expect(k1).to_contain_text('used by expiry at this pace')
    expect(k1).to_contain_text('may run out before it ends')
    k2 = dialog.locator('[data-credit-id="k2"]')
    expect(k2).to_contain_text('Ended 11 Dec 2026')
    assert 'Resets' not in k2.text_content(), k2.text_content()
    # P3: the Duet weekly window shows the same Old reading state as the board; the daily one its estimate.
    expect(dialog.locator('[data-duet-window="weekly"]')).to_contain_text('STALE · Old reading')
    expect(dialog.locator('[data-duet-window="daily"]')).to_contain_text('/day uses it all')
    # P5: only a 5-hour reset is unused, so the weekly 95% block does not count.
    value = dialog.locator('[data-reset-value]')
    expect(value).to_contain_text('Blocked (≥90% used): No')
    expect(value).to_contain_text('Only 5-hour resets are unused: only a 5-hour block counts.')
    # P7: an ordinary credit edit keeps a field this version does not know.
    dialog.locator('[data-edit="credit"][data-item="k1"]').click()
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).to_be_hidden()
    k1_saved = [c for c in subs_by_id(storage(page))['s0']['creditPools'] if c['id'] == 'k1'][0]
    assert k1_saved['extra'] == 'kept by edits' and k1_saved['used'] == 8000, k1_saved
    # P4c: a plan whose verified access ended shows its pool as history, not OVER-USE.
    click_js('[data-open-provider="s1"]')
    k3 = page.locator('#cockpitDialog [data-credit-id="k3"]')
    expect(k3).to_contain_text('STALE · Access ended')
    assert 'OVER-USE' not in k3.text_content(), k3.text_content()
    page.keyboard.press('Escape')
    expect(page.locator('#cockpitDialog')).to_be_hidden()
    # P6: more than 20 reset rows -> the preview says how many were not read.
    page.locator('[data-tab="quotas"]').first.click()
    page.locator('#usagePanel summary').click()
    page.locator('#usagePaste').fill('Codex\nUsage limit resets\n' + '\n'.join(
        ['Full reset (Weekly) · Expires Dec 15, 10:00 AM (GMT+6)'] * 21))
    page.locator('[data-usage-action="preview"]').click()
    expect(page.locator('#usagePanel')).to_contain_text('1 more full reset was not read')
    assert not errors, errors
    context.close()
    print(f'PASS review-4 regressions {width}x{height}: sheet rows = board rows (credit + Duet), ended pools as '
          'history, expiry vs access-end wording, near-reset UNDER without pace, reset kind matches the block, '
          'unknown field kept on edit, 21st pasted reset reported')


def review5_data():
    """Synthetic fixture for the fifth independent review (Q1, Q2, Q4-Q7)."""
    reading = dict(source='manual', recordedAt=RECENT)
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT, expires='')
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', window='weekly', behavior='manual', cycleHours='', project=False, verified=False,
                 note='', usageReading=reading)
    s0 = dict(base, id='s0', provider='Claude', plan='Claude Pro', emails='Test Account A', endDate='2026-12-20 16:00',
              endDateVerified=True,
              creditPools=[dict(credit, id='k1', name='Passed reset', limit=10000, used=2000, resetAt='2026-12-12 10:00',
                                windowHours=168),
                           dict(credit, id='k2', name='Fresh day', limit=10000, used=0, resetAt='2026-12-13 16:00',
                                windowHours=24)],
              duet=dict(weekly=dict(limit=10000, used=2000, reset='2026-12-18 16:00', recordedAt=RECENT), daily=None,
                        expires=''))
    s1 = dict(base, id='s1', provider='Claude', plan='Old Claude', emails='Test Account B', status='cancelled',
              creditPools=[dict(credit, id='k3', name='Cancelled pool', limit=10000, used=8000,
                                resetAt='2026-12-18 16:00', windowHours=168)],
              fullResets=[dict(id='r1', kind='full', expires='2026-12-20 04:00', status='unused')])
    s2 = dict(base, id='s2', provider='ChatGPT', plan='Short access', emails='Test Account C', endDate='2026-12-12 19:00',
              endDateVerified=True, fullResets=[dict(id='r2', kind='full', expires='2026-12-20 04:00', status='unused')])
    quotas = [dict(quota, id='qc', subId='s1', model='Opus', used='95', nextReset='2026-12-17 16:00'),
              dict(quota, id='qs', subId='s2', model='Codex', used='95', nextReset='2026-12-17 16:00')]
    quotas += [dict(quota, id=f'q{i}', subId='s0', model=f'Model {i}', used='30', nextReset=f'2026-12-1{5 + i % 3} 1{i}:00')
               for i in range(8)]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s0, s1, s2], quotas=quotas, milestones=[])


def run_review5(browser, origin, width, height):
    raw0 = json.dumps(review5_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(origin)
    def open_sheet(sub_id):
        page.locator('[data-tab="quotas"]').first.click()
        found = page.evaluate('(id) => { const el = document.querySelector(`[data-open-provider="${id}"]`); if (el) el.click(); return !!el; }', sub_id)
        assert found, 'no provider button for ' + sub_id
        expect(page.locator('#cockpitDialog')).to_be_visible()

    board = page.locator('#useBeforeBoard')
    # Q1 smoke only: the page clock moves on, so the exact elapsed-0 case is proven in verify.cjs, not here.
    assert board.locator('li[data-ub-type="credit"]').filter(has_text='Fresh day').first.get_attribute('data-ub-state') == 'ok'
    # Q7: the board toggle (more than 8 rows) keeps a 44px touch target.
    toggle = board.locator('[data-ub-toggle]')
    assert toggle.bounding_box()['height'] >= 44, toggle.bounding_box()
    toggle.click()
    # Q2: a passed credit reset shows its own past date on the board and sorts with passed rows (after dated ones).
    k1 = board.locator('li[data-ub-type="credit"]').filter(has_text='Passed reset').first
    expect(k1.locator('.ub-when')).to_contain_text('Reset passed 12 Dec 2026')
    assert board.locator('li').last.text_content() == k1.text_content(), 'passed credit row sorts after dated rows'
    open_sheet('s0')
    dialog = page.locator('#cockpitDialog')
    expect(dialog.locator('[data-credit-id="k1"] .ub-when')).to_have_text('Reset passed 12 Dec 2026, 10:00 am Dhaka')
    # Q5: status lines in the Duet card are separate block lines, not run together.
    duet = dialog.locator('[data-duet-window="weekly"]')
    assert duet.locator('.ub-when').evaluate('e => getComputedStyle(e).display') == 'block'
    assert duet.locator('.ub-est').evaluate('e => getComputedStyle(e).display') == 'block'
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    # Q4: a cancelled plan's sheet shows its pool as history and gives no pressing-now advice.
    open_sheet('s1')
    expect(dialog.locator('[data-credit-id="k3"]')).to_contain_text('STALE · Plan cancelled')
    assert 'OVER-USE' not in dialog.text_content() and 'Both conditions met' not in dialog.text_content()
    expect(dialog.locator('[data-reset-value]')).to_contain_text('Plan cancelled')
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    # Q6: less than 24h of verified access: line 2 says No because access ends, with that time.
    open_sheet('s2')
    expect(dialog.locator('[data-reset-value]')).to_contain_text('(≥24h): No · access ends 12 Dec 2026')
    assert not errors, errors
    context.close()
    print(f'PASS review-5 regressions {width}x{height}: passed credit reset date and order, '
          'cancelled plan as history, Duet status lines, short-access reason, 44px board toggle')


def review6_data():
    """Synthetic fixture for the sixth independent review (S3, S4, S6, S8, S9)."""
    aging = (NOW - timedelta(hours=24) + timedelta(minutes=1)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT, expires='',
                  resetAt='2026-12-18 16:00', windowHours=168, limit=10000)
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    s0 = dict(base, id='s0', provider='Claude', plan='Claude Pro', emails='Test Account A',
              creditPools=[dict(credit, id='k1', name='Aging pool', used=1000, recordedAt=aging),
                           dict(credit, id='k2', name='Short pool', used=2500, expires='2026-12-12 16:15'),
                           dict(credit, id='k3', name='Minimum pool', used=1000, minBalance=300),
                           dict(credit, id='k4', name='Own key pool', used=1000, constructor='synthetic extension')],
              fullResets=[dict(id='r1', kind='full', expires='2026-12-20 04:00', status='unused',
                               constructor='synthetic extension')],
              duet=dict(weekly=dict(limit=10000, used=2000, reset='2026-12-18 16:00', recordedAt=RECENT,
                                    constructor='synthetic window'),
                        daily=None, expires='', constructor='synthetic extension'))
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s0], quotas=[], milestones=[])


def run_review6(browser, origin, width, height):
    raw0 = json.dumps(review6_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors, dialogs = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    page.goto(origin)
    board, dialog = page.locator('#useBeforeBoard'), page.locator('#cockpitDialog')
    # S3: 15 minutes left is written in minutes. S8: a minimum with no balance is shown as unknown.
    expect(board.locator('li[data-ub-type="credit"]').filter(has_text='Short pool').first).to_contain_text('left for 15m')
    open_provider(page, 's0')
    expect(dialog.locator('[data-credit-id="k3"]')).to_contain_text('Balance unknown · minimum $3.00 · condition unknown')
    # S9: the sheet stays open while the reading turns 24h old; it turns STALE on the same tick as Home.
    k1 = dialog.locator('[data-credit-id="k1"]')
    assert k1.get_attribute('data-ub-state') != 'stale', k1.text_content()
    page.clock.run_for(125000)
    expect(k1).to_have_attribute('data-ub-state', 'stale')
    expect(k1.locator('.ub-state')).to_have_text('STALE · Old reading')
    close_dialog(page)
    page.locator('[data-tab="overview"]').first.click()
    expect(board.locator('li[data-ub-type="credit"]').filter(has_text='Aging pool').first).to_have_attribute('data-ub-state', 'stale')
    # S4: a key named like a JavaScript built-in survives credit, reset and Duet edits.
    for selector in ('[data-edit="credit"][data-item="k4"]', '[data-edit="reset"][data-item="r1"]', '[data-edit="duet"]'):
        open_provider(page, 's0')
        dialog.locator(selector).first.click()
        page.locator('#sheetSave').click()
        expect(page.locator('#sheetback')).to_be_hidden()
        if dialog.is_visible():
            close_dialog(page)
    s0 = subs_by_id(storage(page))['s0']
    k4 = [c for c in s0['creditPools'] if c['id'] == 'k4'][0]
    assert k4.get('constructor') == 'synthetic extension', k4
    assert s0['fullResets'][0].get('constructor') == 'synthetic extension', s0['fullResets']
    assert s0['duet'].get('constructor') == 'synthetic extension', s0['duet']
    assert s0['duet']['weekly'].get('constructor') == 'synthetic window', s0['duet']
    assert not errors, errors
    context.close()
    # S6: a revisionless copy open in tab A; tab B removes the stored key; A's save is refused and nothing returns.
    legacy = review6_data()
    del legacy['meta']['revision']
    context = browser.new_context(viewport={'width': width, 'height': height}, timezone_id='Asia/Dhaka',
                                  service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)}) && !sessionStorage.getItem("seeded")) '
                            f'{{ localStorage.setItem({json.dumps(STORE)}, {json.dumps(json.dumps(legacy))}); sessionStorage.setItem("seeded", "1"); }}')
    a = context.new_page()
    messages = []
    a.on('dialog', lambda d: (messages.append(d.message), d.accept()))
    a.goto(origin)
    b = context.new_page()
    b.goto(origin)
    open_provider(a, 's0')
    a.locator('#cockpitDialog [data-edit="sub"]').click()
    expect(a.locator('#sheetback')).to_be_visible()
    b.evaluate(f'localStorage.removeItem({json.dumps(STORE)})')
    a.locator('#sheetSave').click()
    expect(a.locator('#sheetError')).to_have_text('Saved data changed in another tab. Reopen the app before updating.')
    assert a.evaluate(f'localStorage.getItem({json.dumps(STORE)})') is None, 'a cleared copy came back'
    context.close()
    print(f'PASS review-6 regressions {width}x{height}: minutes under 1h, unknown balance condition, open sheet turns '
          'STALE with Home, built-in-named keys kept by credit/reset/Duet edits, cleared copy not restored by a stale tab')


def review7_data():
    """Synthetic fixture for the seventh independent reviews (T1/T2/T4 and own `__proto__` fields)."""
    aging = (NOW - timedelta(hours=24) + timedelta(minutes=1)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', window='weekly', behavior='manual', cycleHours='', project=False, verified=False,
                 note='')
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT, expires='',
                  resetAt='2026-12-18 16:00', windowHours=168, limit=10000)
    proto = {'__proto__': 'synthetic proto'}
    s7 = dict(base, id='s7', provider='Claude', plan='Claude Pro', emails='Test Account A',
              fullResets=[dict(id='r1', kind='weekly', expires='2026-12-20 04:00', status='unused', **proto),
                          dict(id='r2', kind='full', expires='2026-12-12 16:01', status='unused')],
              creditPools=[dict(credit, id='k1', name='Proto pool', used=1000, **proto)],
              duet=dict(weekly=dict(limit=10000, used=2000, reset='2026-12-18 16:00', recordedAt=RECENT, **proto),
                        daily=None, expires='', **proto))
    s8 = dict(base, id='s8', provider='ChatGPT', plan='Ending', emails='Test Account B', endDate='2026-12-12 16:01',
              endDateVerified=True, fullResets=[dict(id='r3', kind='weekly', expires='2026-12-20 04:00', status='unused')])
    s9 = dict(base, id='s9', provider='Gemini', plan='Long access', emails='Test Account C', endDate='2026-12-15 04:00',
              endDateVerified=True)
    quotas = [dict(quota, id='qa', subId='s7', model='Aging weekly', used='96', nextReset='2026-12-18 16:00',
                   usageReading=dict(source='manual', recordedAt=aging)),
              dict(quota, id='qe', subId='s8', model='Ending weekly', used='96', nextReset='2026-12-18 16:00',
                   usageReading=dict(source='manual', recordedAt=RECENT)),
              dict(quota, id='qg', subId='s9', model='Fresh week', used='0', nextReset='2026-12-19 15:00',
                   usageReading=dict(source='manual', recordedAt=RECENT))]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s7, s8, s9], quotas=quotas, milestones=[])


def run_review7(browser, origin, width, height):
    raw0 = json.dumps(review7_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: d.accept())
    page.goto(origin)
    board, dialog = page.locator('#useBeforeBoard'), page.locator('#cockpitDialog')
    # T1: a fresh week with nothing used and access ending in 60h (more than 48h) is OK, not UNDER-USE.
    expect(board.locator('li[data-ub-type="quota"]').filter(has_text='Fresh week').first).to_have_attribute('data-ub-state', 'ok')
    # T2/T4: the open sheet ages its Full reset inventory on the same tick as Home.
    open_provider(page, 's7')
    inv = dialog.locator('[data-reset-inv="s7"]')
    expect(inv.locator('[data-reset-live]')).to_contain_text('Both conditions met.')
    expect(inv.locator('[data-reset-head]')).to_have_text('Full resets · 2 unused of 2')
    keep = inv.locator('[data-reset-id="r1"] [data-reset-toggle]')
    keep.focus()
    page.clock.run_for(125000)
    expect(inv.locator('[data-reset-live]')).to_contain_text('Conditions not both met.')
    expect(inv.locator('[data-reset-id="r2"] [data-reset-tag]')).to_have_text('Expired')
    expect(inv.locator('[data-reset-head]')).to_have_text('Full resets · 1 unused of 2')
    assert page.evaluate('document.activeElement && document.activeElement.dataset.item') == 'r1', 'focus kept'
    close_dialog(page)
    open_provider(page, 's8')
    expect(dialog.locator('[data-reset-inv="s8"] [data-reset-live]')).to_contain_text('access has ended')
    close_dialog(page)
    # Own `__proto__` fields survive credit, reset and Duet edits (D3).
    for selector in ('[data-edit="credit"][data-item="k1"]', '[data-edit="reset"][data-item="r1"]', '[data-edit="duet"]'):
        open_provider(page, 's7')
        dialog.locator(selector).first.click()
        page.locator('#sheetSave').click()
        expect(page.locator('#sheetback')).to_be_hidden()
        if dialog.is_visible():
            close_dialog(page)
    s7 = subs_by_id(storage(page))['s7']
    assert s7['creditPools'][0].get('__proto__') == 'synthetic proto', s7['creditPools']
    assert s7['fullResets'][0].get('__proto__') == 'synthetic proto', s7['fullResets']
    assert s7['duet'].get('__proto__') == 'synthetic proto', s7['duet']
    assert s7['duet']['weekly'].get('__proto__') == 'synthetic proto', s7['duet']
    fits(page)
    assert not errors, errors
    context.close()
    print(f'PASS review-7 regressions {width}x{height}: fresh week with 60h access OK, open sheet ages reset status, '
          'count and pressing-now check with focus kept, own __proto__ kept by credit/reset/Duet edits')


def review8_data():
    """Synthetic fixture for the eighth independent review (V1 date-only reset with an earlier access end)."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep')
    quota = dict(scope='synthetic', window='weekly', behavior='manual', cycleHours='', project=False, verified=False,
                 note='', usageReading=dict(source='manual', recordedAt=RECENT))
    s1 = dict(base, id='s1', provider='Claude', plan='Claude Pro', emails='Test Account A', endDate='2026-12-14 16:00',
              endDateVerified=True)
    quotas = [dict(quota, id='qd', subId='s1', model='Date-only week', used='60', nextReset='2026-12-17'),
              dict(quota, id='qc', subId='s1', model='Custom pool', window='custom', cycleHours='24', used='10',
                   nextReset='2026-12-13 10:00')]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=5),
                subs=[s1], quotas=quotas, milestones=[])


def run_review8(browser, origin, width, height):
    raw0 = json.dumps(review8_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, timezone_id='Asia/Dhaka',
                                  service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors, dialogs = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    page.goto(origin)
    board = page.locator('#useBeforeBoard')
    # V1: reset on a date only, access ends first; every possible reset minute of that day projects over 100%.
    expect(board.locator('li[data-ub-type="quota"]').filter(has_text='Date-only week').first).to_have_attribute('data-ub-state', 'over')
    # V2 / V4: an invalid reset kind or a non-finite projection interval stops the import; storage is unchanged.
    before = storage(page)
    bad_kind = review8_data()
    bad_kind['subs'][0]['fullResets'] = [dict(id='r1', kind=['weekly'], expires='2026-12-20 04:00', status='unused')]
    paste_import(page, bad_kind)
    expect(page.locator('#pasteJSON')).to_be_visible()
    assert dialogs[-1] == 'Import stopped. Check the Full reset inventory and credit pool entries.', dialogs
    assert storage(page) == before, 'invalid reset kind changed storage'
    for value in ('Infinity', '-5', '0', 'abc', ' '):
        bad_cycle = review8_data()
        bad_cycle['quotas'][1]['cycleHours'] = value
        paste_import(page, bad_cycle)
        assert dialogs[-1].startswith('Import stopped. Quotas, row ') and 'Custom pool' not in dialogs[-1], dialogs
        assert storage(page) == before, f'cycleHours {value} changed storage'
    # Blank and positive finite intervals still import (AC4).
    for value in ('', '24', 24):
        good = review8_data()
        good['quotas'][1]['cycleHours'] = value
        good['meta']['revision'] = json.loads(storage(page))['meta'].get('revision', 0) + 1
        paste_import(page, good)
        assert dialogs[-1].startswith('Import saved'), (value, dialogs)
        assert json.loads(storage(page))['quotas'][1]['cycleHours'] == value, value
    fits(page)
    assert not errors, errors
    context.close()
    print(f'PASS review-8 regressions {width}x{height}: date-only reset with earlier access end judged over the whole day, '
          'invalid reset kind and non-finite/zero/negative/text projection interval refused with storage unchanged, '
          'blank/positive intervals still import')


def android_ux_data():
    """Synthetic fixture for the owner's Android check (B4 sheet delete, B5 estimated reset label)."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    s1 = dict(base, id='s1', provider='Claude', plan='Claude Pro', emails='Test Account A')
    quotas = [
        # Fresh reading, but the recorded reset passed and only the projected cycle rolls it forward.
        dict(quota, id='qw', subId='s1', model='Synthetic General', window='weekly', used='76', nextReset='2026-11-17 09:00',
             project=True, cycleHours='168', usageReading=dict(source='manual', recordedAt=RECENT)),
        dict(quota, id='q5', subId='s1', model='Synthetic General', window='5h', used='73', nextReset='2026-12-12 18:00',
             usageReading=dict(source='manual', recordedAt=RECENT)),
        # Superseded pool: higher percent, no reading time, no reset.
        dict(quota, id='qold', subId='s1', model='Old label', window='weekly', used='83', nextReset=''),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=4),
                subs=[s1], quotas=quotas, milestones=[])


def glance_data():
    """Synthetic fixture for the glance audit fixes (G1 weekly title, G2 last saved and UNKNOWN, G4 at-limit estimate)."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    fresh = dict(source='manual', recordedAt=RECENT)
    subs = [dict(base, id='g1', provider='Claude', plan='Glance Claude', emails='Test Account A'),
            dict(base, id='g2', provider='Gemini', plan='Glance Gemini', emails='Test Account B'),
            dict(base, id='g3', provider='ChatGPT', plan='Glance ChatGPT', emails='Test Account C')]
    quotas = [
        dict(quota, id='gfresh', subId='g1', model='General', window='5h', used='20', nextReset='2026-12-12 18:00', usageReading=fresh),
        dict(quota, id='gold', subId='g1', model='Old label', window='weekly', used='83', nextReset=''),
        dict(quota, id='gpassed', subId='g3', model='Plus', window='5h', used='40', nextReset='2026-12-12 14:00', usageReading=fresh),
        dict(quota, id='gblank', subId='g2', model='Pro', window='weekly', used='', nextReset='2026-12-18 16:00'),
        dict(quota, id='glimit', subId='g3', model='Plus', window='weekly', used='100', nextReset='2026-12-14 16:00', usageReading=fresh),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=4),
                subs=subs, quotas=quotas, milestones=[])


def backlog_data():
    """Synthetic fixture for the backlog fixes (X2 spaces as usage, G3 custom pool, G5 tile name, C1 open-sheet reset)."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    fresh = dict(source='manual', recordedAt=RECENT)
    subs = [dict(base, id='b1', provider='Claude', plan='Backlog Claude', emails='Test Account A'),
            dict(base, id='b2', provider='Other', plan='Backlog Other', emails='Test Account B')]
    quotas = [
        # Projected weekly pool whose recorded reset passes one minute after NOW.
        dict(quota, id='bw', subId='b1', model='General', window='weekly', used='30', nextReset='2026-12-12 16:01',
             project=True, cycleHours='168', usageReading=fresh),
        dict(quota, id='bsp', subId='b1', model='Spaces', window='5h', used='   ', nextReset='2026-12-12 18:00'),
        dict(quota, id='bc', subId='b2', model='Custom pool', window='custom', used='10', nextReset='2026-12-13 16:00',
             usageReading=fresh),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.0', updated='2026-12-12 15:00', revision=4),
                subs=subs, quotas=quotas, milestones=[])


def run_version(browser, origin, width, height):
    """3.4.1: the version is visible on every page; after an update the app says so once."""
    version = json.load(open(ROOT / 'package.json', encoding='utf-8'))['version']
    raw0 = json.dumps(backlog_data())

    def ctx(with_data):
        c = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                timezone_id='Asia/Dhaka', service_workers='block')
        if with_data:
            c.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                              f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
        return c

    # A returning user (saved data, no version seen yet) sees the notice once.
    context = ctx(True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(origin)
    chip, notice = page.locator('#versionChip'), page.locator('#versionNotice')
    expect(chip).to_have_text(f'v{version}')
    box = chip.bounding_box()
    assert box['height'] >= 24 and box['width'] >= 24, box
    expect(notice).to_be_visible()
    expect(notice).to_contain_text(f'Updated to v{version}')
    assert page.evaluate("localStorage.getItem('ai-quota-last-seen-version')") == version
    stored = page.evaluate(f'localStorage.getItem({json.dumps(STORE)})')
    fits(page)
    # "See what's new" opens the release history at this version.
    page.locator('#versionNoticeOpen').click()
    expect(notice).to_be_hidden()
    history = page.locator('#appview details').filter(has_text='release history')
    expect(history).to_have_attribute('open', '')
    expect(history).to_contain_text(f'{version} · ')
    # The chip works from any page.
    page.locator('#navigation [data-tab="quotas"]').click()
    chip.click()
    expect(page.locator('#appview details').filter(has_text='release history')).to_have_attribute('open', '')
    # Shown once: a reload does not show it again; the quota data was not touched.
    page.reload()
    expect(notice).to_be_hidden()
    assert page.evaluate(f'localStorage.getItem({json.dumps(STORE)})') == stored
    assert not errors, errors
    context.close()

    # Dismiss returns focus to the chip.
    context = ctx(True)
    page = context.new_page()
    page.goto(origin)
    page.locator('#versionNoticeClose').click()
    expect(page.locator('#versionNotice')).to_be_hidden()
    expect(page.locator('#versionChip')).to_be_focused()
    context.close()

    # A first-time user with no data sees no notice.
    context = ctx(False)
    page = context.new_page()
    page.goto(origin)
    expect(page.locator('#versionChip')).to_have_text(f'v{version}')
    expect(page.locator('#versionNotice')).to_be_hidden()
    context.close()
    print(f'PASS version {width}x{height}: v{version} chip on every page opens release history, one-time update '
          'notice for returning users only, dismiss keeps focus, quota data untouched')


def run_backlog(browser, origin, width, height):
    raw0 = json.dumps(backlog_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(origin)
    # X2: usage of only spaces is unknown on Home, not 100% left.
    expect(page.locator('#homeProviderList [data-pool-id="bsp"] .home-balance')).to_have_text('Unknown')
    # G3: a custom pool is a full-size row on the Home tile.
    custom = page.locator('#homeProviderList [data-sub-id="b2"] .home-custom-col')
    expect(custom).to_contain_text('90% Left')
    fs = 'e => parseFloat(getComputedStyle(e).fontSize)'
    weekly_size = page.locator('#homeProviderList [data-pool-id="bw"] .home-balance').evaluate(fs)
    assert custom.locator('.home-balance').evaluate(fs) == weekly_size, weekly_size
    # G5: the tile's accessible name gives each pool's state.
    label = page.locator('#homeProviderList [data-sub-id="b1"]').get_attribute('aria-label')
    assert 'General weekly: 70% left' in label and 'Spaces 5-hour: usage unknown' in label, label
    # Headings stand out.
    size = page.locator('#ubTitle').evaluate('e => parseFloat(getComputedStyle(e).fontSize)')
    assert size >= 16, size
    # Public reset announcements are collapsed by default and open from their heading.
    page.locator('#navigation [data-tab="deadlines"]').click()
    box = page.locator('[data-public-resets-box]')
    expect(box).not_to_have_attribute('open', '')
    expect(page.locator('[data-public-resets]')).to_be_hidden()
    box.locator('summary').click()
    expect(page.locator('[data-public-resets]')).to_be_visible()
    # X2 in the ring: spaces do not count as a reading.
    page.locator('#navigation [data-tab="quotas"]').click()
    expect(page.locator('.cockpit-icon-grid [data-open-provider="b1"]')).to_contain_text('Max 30% used')
    # C1: an open sheet's reset line follows the clock past a passed projected reset.
    dialog = open_provider(page, 'b1')
    line = dialog.locator('[data-q-reset="bw"]')
    expect(line).not_to_contain_text('Estimated')
    page.clock.run_for(150000)
    expect(line).to_contain_text('Estimated ')
    expect(line).to_contain_text('recorded reset passed')
    fits(page)
    assert not errors, errors
    context.close()
    print(f'PASS backlog {width}x{height}: spaces usage unknown (Home and ring), custom pool full size, tile name with '
          'pool states, larger headings, announcements collapsed by default, open sheet reset follows the clock')


def run_glance(browser, origin, width, height):
    raw0 = json.dumps(glance_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(origin)
    # G1: the "use first" list says it covers weekly quotas only.
    expect(page.locator('#weeklyPriorityTitle')).to_have_text('Weekly quotas · use first before reset or access ends')
    # G2: an untrusted percentage is labelled as the last saved value; a fresh one is not.
    for pid in ('gold', 'gpassed'):
        expect(page.locator(f'#homeProviderList [data-pool-id="{pid}"] .home-balance')).to_contain_text('Last saved')
    expect(page.locator('#homeProviderList [data-pool-id="gfresh"] .home-balance')).not_to_contain_text('Last saved')
    board = page.locator('#useBeforeBoard')
    gem = board.locator('.ub-row').filter(has_text='Glance Gemini')
    expect(gem.locator('.ub-state')).to_have_text('UNKNOWN · Usage unknown')
    expect(board.locator('.ub-row').filter(has_text='Glance ChatGPT').filter(has_text='Reset passed').first.locator('.ub-state')).to_contain_text('STALE')
    expect(board).to_contain_text('unknown')
    # G4: a pool at its limit is not given a spend rate.
    limit = board.locator('.ub-row').filter(has_text='Glance ChatGPT').filter(has_text='Weekly')
    expect(limit).not_to_contain_text('uses it all')
    fits(page)
    assert not errors, errors
    context.close()
    print(f'PASS glance {width}x{height}: weekly-only title, last saved label on untrusted percentages, UNKNOWN for '
          'blank usage, no spend rate at the limit')


def run_android_ux(browser, origin, width, height):
    raw0 = json.dumps(android_ux_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors, dialogs, accept = [], [], [True]
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept() if accept[0] else d.dismiss()))
    page.goto(origin)
    page.locator('[data-tab="quotas"]').first.click()
    tile = page.locator('.cockpit-icon-grid [data-open-provider="s1"]')
    # The provider ring is unchanged from the reviewed 3.4.0 candidate (B3 withdrawn after review 10).
    expect(tile).to_contain_text('Max 83% used')
    tile.focus()
    page.keyboard.press('Enter')
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    rows = dialog.locator('.cockpit-detail-row')
    # B5: a reset rolled forward from a passed one is labelled as an estimate.
    expect(rows.filter(has=page.locator('[data-quick="qw"]'))).to_contain_text('Estimated ')
    expect(rows.filter(has=page.locator('[data-quick="qw"]'))).to_contain_text('recorded reset passed')
    expect(rows.filter(has=page.locator('[data-quick="q5"]'))).not_to_contain_text('Estimated')
    # B4: each quota in the sheet has a Delete button (44 px), using the guarded delete with a confirm.
    for qid in ('qw', 'q5', 'qold'):
        for sel in (f'[data-quick="{qid}"]', f'[data-delete="quota"][data-id="{qid}"]'):
            box = dialog.locator(sel).bounding_box()
            assert box and box['height'] >= 44 and box['width'] >= 44, (sel, box)
    fits(page)
    before = storage(page)
    # A dismissed confirm deletes nothing.
    accept[0] = False
    dialog.locator('[data-delete="quota"][data-id="qold"]').click()
    assert dialogs[-1] == 'Delete this local record?', dialogs
    assert storage(page) == before, 'dismissed delete changed storage'
    accept[0] = True
    # X5 + 3.6.2: a keyboard Delete keeps the provider sheet open for additional deletes, and closing returns focus to the provider tile.
    dialog.locator('[data-delete="quota"][data-id="qold"]').focus()
    page.keyboard.press('Enter')
    expect(dialog).to_be_visible()
    expect(dialog.locator('[data-delete="quota"][data-id="qold"]')).to_have_count(0)
    expect(dialog.locator('[data-quick="qw"]')).to_be_visible()
    expect(dialog.locator('[data-quick="q5"]')).to_be_visible()
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    expect(page.locator('.cockpit-icon-grid [data-open-provider="s1"]')).to_be_focused()
    assert dialogs[-1] == 'Delete this local record?', dialogs
    stored = json.loads(storage(page))
    assert [q['id'] for q in stored['quotas']] == ['qw', 'q5'], stored['quotas']
    assert stored['quotas'] == android_ux_data()['quotas'][:2], 'other quotas unchanged'
    context.close()
    assert not errors, errors
    print(f'PASS android-ux {width}x{height}: estimated reset labelled after a passed reset, Delete in the provider '
          'sheet (44px, confirm, only that quota, focus back on the provider tile)')


def truthful_data():
    """Synthetic fixture for 3.4.2 (UX audit F1, F3, F5): an ended plan and a 5-hour reading whose reset passes."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    fresh = dict(source='manual', recordedAt=RECENT)
    subs = [dict(base, id='t1', provider='Other', plan='Truthful Ended', emails='Test Account A',
                 endDate='2026-12-12 15:00', endDateVerified=True),
            dict(base, id='t2', provider='Other', plan='Truthful Live', emails='Test Account B')]
    quotas = [
        dict(quota, id='tw', subId='t1', model='Ended pool', window='weekly', used='15', nextReset='2026-12-14 16:00',
             usageReading=fresh),
        # Its recorded reset passes one minute after NOW.
        dict(quota, id='tf', subId='t2', model='Fast pool', window='5h', used='32', nextReset='2026-12-12 16:01',
             usageReading=fresh),
        dict(quota, id='tl', subId='t2', model='Long pool', window='weekly', used='10', nextReset='2026-12-15 16:00',
             usageReading=fresh),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.1', updated='2026-12-12 15:00', revision=4),
                subs=subs, quotas=quotas, milestones=[])


def run_truthful(browser, origin, width, height):
    """3.4.2: ended access and reset-passed readings never look current (F1 Home + Dates, F3 live summary, F5 sheet + list)."""
    raw0 = json.dumps(truthful_data())

    def new_page():
        c = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                timezone_id='Asia/Dhaka', service_workers='block')
        c.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                          f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
        pg = c.new_page()
        pg.clock.install(time=NOW)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(origin)
        return c, pg, errs

    context, page, errors = new_page()
    stored = storage(page)
    tiles = page.locator('#homeProviderList .home-account-card')
    # F1: the ended plan is marked, sorted after the live one, and its pool is history, not a balance.
    expect(tiles.first).to_have_attribute('data-sub-id', 't2')
    ended = page.locator('#homeProviderList [data-sub-id="t1"]')
    expect(ended.locator('.home-account-ended')).to_have_text('Access ended')
    assert 'access ended' in ended.get_attribute('aria-label')
    expect(ended.locator('[data-pool-id="tw"] .home-balance')).to_contain_text('Last saved')
    expect(ended.locator('[data-pool-id="tw"] .home-pool-meta')).to_have_text('Access ended · history only')
    expect(page.locator('#homeProviderList [data-pool-id="tf"] .home-balance')).not_to_contain_text('Last saved')
    kpi = page.locator('#homeKpi .home-kpi')
    expect(kpi.nth(0)).to_contain_text('Next 5-hour reset')
    expect(kpi.nth(2).locator('.cockpit-metric-circle')).to_have_text('0')
    fits(page)
    # F3: the reset passes with Home open; the summary agrees with the board on the next tick, without a reload.
    page.clock.run_for(120000)
    expect(page.locator('#useBeforeBoard .ub-row').filter(has_text='Fast pool').locator('.ub-state')).to_contain_text('STALE')
    expect(kpi.nth(2).locator('.cockpit-metric-circle')).to_have_text('1')
    expect(kpi.nth(0)).to_contain_text('Next weekly reset')
    expect(kpi.nth(0)).to_contain_text('Long pool')
    expect(page.locator('#homeProviderList [data-pool-id="tf"] .home-balance')).to_contain_text('Last saved')
    assert storage(page) == stored
    assert not errors, errors
    context.close()

    context, page, errors = new_page()
    # F5: an open provider sheet turns the passed reading into "Last saved" on the tick, ring greyed and named.
    dialog = open_provider(page, 't2')
    bal = dialog.locator('[data-q-bal="tf"]')
    expect(bal).to_have_text('5-hour · 68% Left · 32% used')
    page.clock.run_for(120000)
    expect(bal).to_have_text('5-hour · Last saved: 68% Left · 32% used')
    expect(bal).to_have_class('quota-last-saved')
    ring = dialog.locator('.cockpit-detail-row:has([data-q-bal="tf"]) .cockpit-ring')
    assert 'last saved' in ring.get_attribute('aria-label')
    expect(ring).to_have_class('cockpit-ring tone-low meter-last-saved')
    expect(dialog.locator('[data-q-bal="tl"]')).to_have_text('Weekly · 90% Left · 10% used')
    close_dialog(page)
    # F5: the quota list uses the same rule; the ended plan's pool is history too.
    page.locator('[data-quota-list="list"]').click()
    expect(page.locator('article[data-quota-id="tf"] .quota-balance')).to_have_text('Last saved: 68% left')
    expect(page.locator('article[data-quota-id="tw"] .quota-balance')).to_have_text('Last saved: 85% left')
    expect(page.locator('article[data-quota-id="tl"] .quota-balance')).to_have_text('90% left')
    # F1: Dates does not list the ended plan's later reset as upcoming.
    page.locator('[data-tab="deadlines"]').first.click()
    page.locator('[data-date-mode="all"]').click()
    events = page.locator('.cockpit-event-list').first
    expect(events).to_contain_text('Long pool')
    expect(events).not_to_contain_text('Ended pool')
    fits(page)
    assert not errors, errors
    context.close()
    print(f'PASS truthful {width}x{height}: ended plan marked and sorted last with history pools, its later reset '
          'off Dates; Home summary refreshes on the tick; sheet and list label passed readings Last saved')


def use_first_data():
    """Synthetic fixture for 3.5.0 (UX audit F2, F4, F6, F7 and the ring pool name), shaped like the audit's case."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    fresh = dict(source='manual', recordedAt=RECENT)
    subs = [dict(base, id='u1', provider='Falcon', plan='Falcon Plus', emails='Test Account A'),
            dict(base, id='u2', provider='Nimbus', plan='Nimbus Max', emails='Test Account B'),
            dict(base, id='u3', provider='Orchid', plan='Orchid Empty', emails='Test Account C')]
    quotas = [
        # 75% left, reset two minutes after NOW: must lead "Use first now" and say Resets soon.
        dict(quota, id='ufast', subId='u1', model='Fast chat', window='5h', used='25', nextReset='2026-12-12 16:02',
             usageReading=fresh),
        dict(quota, id='ugen', subId='u1', model='Weekly general', window='weekly', used='10',
             nextReset='2026-12-14 16:00', usageReading=fresh),
        dict(quota, id='ures', subId='u1', model='Research pool', window='custom', used='', nextReset=''),
        # At its limit with an earlier deadline than the weekly pool: never offered as "use first".
        dict(quota, id='uadv', subId='u2', model='Weekly advanced', window='weekly', used='100',
             nextReset='2026-12-12 17:00', usageReading=fresh),
        dict(quota, id='ubat', subId='u2', model='Batch requests', window='custom', used='40',
             nextReset='2026-12-12 16:30', usageReading=fresh),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.2', updated='2026-12-12 15:00', revision=4),
                subs=subs, quotas=quotas, milestones=[])


def run_use_first(browser, origin, width, height):
    """3.5.0: Use first now on top, Resets soon hint, rows open their pool, add-quota next step, ring names its pool."""
    raw0 = json.dumps(use_first_data())

    def new_page():
        c = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                timezone_id='Asia/Dhaka', service_workers='block')
        c.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                          f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
        pg = c.new_page()
        pg.clock.install(time=NOW)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(origin)
        return c, pg, errs

    context, page, errors = new_page()
    stored = storage(page)
    card = page.locator('#homeUseFirst')
    # F2: the card is the first section on Home, above the weekly card, and leads with the soonest usable pool.
    order = page.evaluate("[...document.querySelectorAll('[data-dashboard=home] > section')].map(s => s.id)")
    assert order[0] == 'homeUseFirst', order
    expect(card.locator('#useFirstTitle')).to_have_text('Use first now')
    rows = card.locator('.use-first-row')
    expect(rows).to_have_count(3)
    expect(rows.nth(0)).to_contain_text('Falcon Plus')
    expect(rows.nth(0)).to_contain_text('75% left')
    expect(rows.nth(0)).to_contain_text('5-hour · Fast chat')
    expect(rows.nth(1)).to_contain_text('Batch requests')
    expect(rows.nth(2)).to_contain_text('Weekly general')
    expect(card).not_to_contain_text('Weekly advanced')
    box = card.bounding_box()
    assert box['y'] + box['height'] <= height, ('Use first now must fit on the first screen', box, height)
    # F4: the hint shows on the card and the board; the board badge stays OK (D8).
    # 3.6.1: the card's chip is short and follows the board badge (OK, D8); the board keeps the full F4 hint.
    expect(rows.nth(0).locator('.use-first-note')).to_have_text('OK · resets soon')
    fast = page.locator('#useBeforeBoard .ub-row').filter(has_text='Fast chat')
    expect(fast).to_contain_text('Resets soon · 75% unused unless used now')
    expect(fast.locator('.ub-state')).to_have_text('OK')
    # F7: the plan with no quota says what to do next.
    setup = page.locator('#homeProviderList .home-setup-next')
    expect(setup).to_contain_text('Orchid Empty has no quota yet')
    fits(page)
    # F6: a board row opens the sheet on that pool's Update, highlighted.
    fast.locator('button').click()
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    expect(dialog.locator('[data-quick="ufast"]')).to_be_focused()
    expect(dialog.locator('.cockpit-detail-row.pool-target')).to_contain_text('Fast chat')
    expect(dialog.locator('.pool-target')).to_have_count(1)
    close_dialog(page)
    # F6: a Use-first row does the same for its own pool.
    card.locator('.use-first-row').filter(has_text='Weekly general').locator('[data-open-provider]').click()
    expect(dialog.locator('[data-quick="ugen"]')).to_be_focused()
    close_dialog(page)
    # F2 refresh: after the 5-hour reset passes, the card drops that pool on the next tick, without a reload.
    page.clock.run_for(180000)
    expect(rows.nth(0)).to_contain_text('Batch requests')
    expect(card).not_to_contain_text('Fast chat')
    # Focus was on the Weekly general row when the sheet closed: the card still rebuilt, and focus stayed on that row.
    expect(card.locator('[data-focus-pool="ugen"]')).to_be_focused()
    assert storage(page) == stored
    assert not errors, errors
    context.close()

    context, page, errors = new_page()
    # F7: the button opens the quota editor already set to that plan.
    page.locator('#homeProviderList .home-setup-next button').click()
    expect(page.locator('#sheetFields select[name="subId"]')).to_have_value('u3')
    page.keyboard.press('Escape')
    # Ring pool name on the Quotas tiles; no overflow.
    page.locator('[data-tab="quotas"]').first.click()
    expect(page.locator('.cockpit-icon-grid [data-open-provider="u1"] .ring-pool')).to_have_text('Ring: Fast chat · 5-hour')
    expect(page.locator('.cockpit-icon-grid [data-open-provider="u2"] .ring-pool')).to_have_text('Ring: Weekly advanced · Weekly')
    fits(page)
    for tile in page.locator('.cockpit-icon-grid .ring-pool').all():
        assert tile.evaluate('(e) => e.getBoundingClientRect().right <= e.closest(".cockpit-icon-tile").getBoundingClientRect().right + 1')
        # The whole name is readable: nothing clipped or cut with an ellipsis.
        assert tile.evaluate('(e) => e.scrollWidth <= e.clientWidth + 1 && getComputedStyle(e).textOverflow !== "ellipsis"')
    assert not errors, errors
    context.close()
    print(f'PASS use-first {width}x{height}: Use first now leads Home with the soonest pool that has balance (at-limit '
          'left out) and refreshes on the tick; Resets soon on card and board with badge OK; rows open their pool; '
          'add-quota next step pre-sets the plan; Quotas ring names its pool; no overflow')


def review1_data(date_only=False):
    """Synthetic fixture for the 3.5.0 independent review (findings 1-10). All names and values are made up."""
    base = dict(renewDay='', cancelDate='', credit='', memo='', status='keep', endDate='')
    quota = dict(scope='synthetic', behavior='manual', cycleHours='', project=False, verified=False, note='')
    fresh = dict(source='manual', recordedAt=RECENT)
    credit = dict(unit='usd', balance=None, minBalance=None, firstUseAt='', recordedAt=RECENT)
    if date_only:
        subs = [dict(base, id='z1', provider='Zeta', plan='Zeta Pro', emails='Account Z')]
        # Read 30 minutes before 23:30 Dhaka, so the reading is fresh and the row is OK: only the hint is tested.
        late_read = (NOW + timedelta(hours=7)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        quotas = [dict(quota, id='zd', subId='z1', model='Zeta Fast', window='5h', used='25', nextReset='2026-12-12',
                       usageReading=dict(source='manual', recordedAt=late_read))]
        return dict(meta=dict(snapshot='synthetic', version='3.4.2', updated='2026-12-12 15:00', revision=4),
                    subs=subs, quotas=quotas, milestones=[])
    subs = [dict(base, id='a1', provider='Atlas', plan='Atlas Plus', emails='Account A',
                 creditPools=[dict(credit, id='ac1', name='Audit credits', limit=2000, used=500,
                                   resetAt='2026-12-12 16:01', windowHours=24, expires='')]),
            dict(base, id='a2', provider='Atlas', plan='Atlas Plus', emails='Account B'),
            dict(base, id='e1', provider='Ember', plan='Ember Go', emails='Account E'),
            dict(base, id='d1', provider='Dune', plan='Dune Pro', emails='Account D'),
            dict(base, id='l1', provider='Long', plan='LongWorkspaceIdentifier' * 8, emails='')]
    quotas = [
        dict(quota, id='af1', subId='a1', model='Atlas Fast', window='5h', used='25', nextReset='2026-12-12 17:30',
             usageReading=fresh),
        dict(quota, id='af2', subId='a2', model='Atlas Fast', window='5h', used='25', nextReset='2026-12-12 17:30',
             usageReading=fresh),
        dict(quota, id='ed', subId='e1', model='Ember weekly', window='weekly', used='0.0000012345678901234567',
             nextReset='2026-12-15 16:00', usageReading=fresh),
        dict(quota, id='d5', subId='d1', model='5h limit', window='5h', used='25', nextReset='2026-12-12 16:02',
             usageReading=fresh),
        dict(quota, id='d6', subId='d1', model='5h', window='5h', used='14', nextReset='2026-12-12 20:00',
             usageReading=fresh),
    ]
    return dict(meta=dict(snapshot='synthetic', version='3.4.2', updated='2026-12-12 15:00', revision=4),
                subs=subs, quotas=quotas, milestones=[])


def assert_target(dialog, focus_selector):
    """The focused control is inside the one highlighted row of the sheet (review 1, #10)."""
    expect(dialog.locator('.pool-target')).to_have_count(1)
    expect(dialog.locator('.pool-target ' + focus_selector)).to_be_focused()


def run_review1(browser, origin, width, height):
    """3.5.0 review 1: findings 1-10 each reproduced on synthetic data and checked fixed."""
    def new_page(raw, at=NOW):
        c = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                timezone_id='Asia/Dhaka', service_workers='block')
        c.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                          f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw)});')
        pg = c.new_page()
        pg.clock.install(time=at)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(origin)
        return c, pg, errs

    raw = json.dumps(review1_data())
    context, page, errors = new_page(raw)
    stored = storage(page)
    card, board, dialog = page.locator('#homeUseFirst'), page.locator('#useBeforeBoard'), page.locator('#cockpitDialog')
    # #3: two plans with one name are told apart by account.
    # 3.6.0: the account sits in the muted detail line under the plan-name headline.
    atlas = card.locator('.use-first-row').filter(has=page.locator('.hx-title', has_text='Atlas Plus'))
    expect(atlas.filter(has_text='Account A').locator('.hx-detail')).to_contain_text('Account A')
    expect(atlas.filter(has_text='Account B').locator('.hx-detail')).to_contain_text('Account B')
    # #7: a very long plan name wraps inside the next-step note.
    note = page.locator('#homeProviderList .home-setup-next')
    expect(note).to_be_visible()
    fits(page)
    assert note.evaluate('(n) => [...n.querySelectorAll("*")].every(c => c.getBoundingClientRect().right <= '
                         'n.getBoundingClientRect().right + 1)'), 'next-step text or button overflows its note'
    # #10 + F6: card path and board path both land on the pool's Update inside the only highlighted row.
    card.locator('[data-focus-pool="d5"]').click()
    assert_target(dialog, '[data-quick="d5"]')
    close_dialog(page)
    board.locator('[data-focus-pool="af2"]').click()
    assert_target(dialog, '[data-quick="af2"]')
    close_dialog(page)
    # #2: a credit board row lands on that credit pool's Edit.
    board.locator('[data-focus-credit="ac1"]').click()
    assert_target(dialog, '[data-edit="credit"]')
    expect(dialog.locator('.pool-target')).to_contain_text('Audit credits')
    close_dialog(page)
    # #9 (sheet): open from the card, let that pool's reset pass, close: focus goes to the card title, not another pool.
    card.locator('[data-focus-pool="d5"]').click()
    expect(dialog.locator('[data-quick="d5"]')).to_be_focused()
    page.clock.run_for(180000)
    close_dialog(page)
    expect(card).not_to_contain_text('5h limit')
    expect(page.locator('#useFirstTitle')).to_be_focused()
    # #1: a focused board row is still refreshed: once its reset (17:30) passes it is no longer OK, focus stays on it.
    row = board.locator('.ub-row').filter(has=page.locator('[data-focus-pool="af1"]'))
    expect(row.locator('.ub-state')).to_have_text('OK')
    board.locator('[data-focus-pool="af1"]').focus()
    page.clock.run_for(92 * 60000)
    expect(row.locator('.ub-state')).not_to_have_text('OK')
    expect(board.locator('[data-focus-pool="af1"]')).to_be_focused()
    # #9 (tick): focus on the next-step button survives a live rebuild of that list (Dune's 20:00 reset passes).
    nxt = page.locator('#homeProviderList .home-setup-next button')
    nxt.focus()
    before = page.locator('#homeProviderList').inner_html()
    page.clock.run_for(150 * 60000)
    assert page.locator('#homeProviderList').inner_html() != before, 'the list must have been rebuilt for this check'
    expect(nxt).to_be_focused()
    assert storage(page) == stored
    assert not errors, errors
    context.close()

    context, page, errors = new_page(raw)
    page.locator('[data-tab="quotas"]').first.click()
    grid = page.locator('.cockpit-icon-grid')
    # #5: the ring names the saved pool, so "5h limit" and "5h" are two pools.
    expect(grid.locator('[data-open-provider="d1"] .ring-pool')).to_have_text('Ring: 5h limit · 5-hour')
    # #6: a long decimal is bounded and nothing overflows.
    expect(grid.locator('[data-open-provider="e1"]')).to_contain_text('Max <0.01% used')
    fits(page)
    # #8: the grid ring follows the clock: after the reset passes it is "last saved", without leaving the tab.
    ring = grid.locator('[data-open-provider="d1"] .cockpit-ring')
    expect(ring).not_to_have_class(re.compile('meter-last-saved'))
    page.clock.run_for(180000)
    expect(ring).to_have_class(re.compile('meter-last-saved'))
    assert not errors, errors
    context.close()

    # #4: a date-only reset never says "Resets soon", even late in the day.
    late = NOW + timedelta(hours=7, minutes=30)  # 23:30 Dhaka
    context, page, errors = new_page(json.dumps(review1_data(date_only=True)), at=late)
    zeta = page.locator('#useBeforeBoard .ub-row').filter(has_text='Zeta Fast')
    expect(zeta.locator('.ub-state')).to_have_text('OK')
    expect(page.locator('#homeUseFirst')).to_contain_text('Zeta Fast')
    expect(page.locator('body')).not_to_contain_text('Resets soon')
    assert not errors, errors
    context.close()
    print(f'PASS review-1 {width}x{height}: accounts told apart; card and board land on the pool inside the only '
          'highlight; credit row lands on its Edit; closed sheet after the pool left goes to the card title; focused '
          'board row still refreshes; next-step focus survives the tick; ring names "5h limit"; decimal and long '
          'names fit; grid ring turns last-saved on the tick; date-only reset has no Resets soon')


def rubric_edge_data():
    """docs/QUALITY_RUBRIC.md section 4 edge-case fixture. Synthetic only; Duet needs a Claude provider."""
    base=dict(renewDay='',cancelDate='',credit='',memo='',status='keep',endDate='')
    q=dict(scope='synthetic',behavior='manual',cycleHours='',project=False,verified=False,note='')
    fr=dict(source='manual',recordedAt=RECENT)
    cr=dict(unit='usd',limit=None,used=None,balance=None,minBalance=None,resetAt='',firstUseAt='',windowHours=None,expires='',recordedAt=RECENT)
    long='W'*190
    subs=[dict(base,id='k1',provider='Claude',plan='Kite All Kinds',emails='Kinds account',
               fullResets=[dict(id='fr1',kind='full',expires='2026-12-13 04:25',status='unused')],
               creditPools=[dict(cr,id='cp1',name='Kite credit',limit=2000,used=500,resetAt='2026-12-12 18:00')],
               duet=dict(weekly=dict(limit=50000,used=1200,reset='2026-12-16 07:00'),daily=dict(limit=7500,used=900,reset='2026-12-13 05:40'),expires='2027-01-20 12:00')),
          dict(base,id='l1',provider='Longco',plan=long,emails=''),
          dict(base,id='a1',provider='Atlas',plan='Atlas Plus',emails='Account A'),
          dict(base,id='a2',provider='Atlas',plan='Atlas Plus',emails='Account B'),
          dict(base,id='b1',provider='Birch',plan='Birch Team',emails=''),
          dict(base,id='b2',provider='Birch',plan='Birch Team',emails=''),
          dict(base,id='x1',provider='Xeno',plan='Xeno Ending',emails='Account X',endDate='2026-12-12 16:05',endDateVerified=True),
          dict(base,id='x2',provider='Xeno',plan='Xeno Ended',emails='Account Y',endDate='2026-12-11 12:00',endDateVerified=True),
          dict(base,id='c1',provider='Cedar',plan='Cedar Gone',emails='Account C',status='cancelled'),
          dict(base,id='bn',provider='Banglo',plan='বাংলা প্ল্যান',emails='বাংলা অ্যাকাউন্ট'),
          dict(base,id='y1',provider='Yew',plan='Yew Soon',emails='Account Y1',endDate='2026-12-12 16:04',endDateVerified=True)]
    Q=lambda i,s,m,w,used,nr: dict(q,id=i,subId=s,model=m,window=w,used=used,nextReset=nr,usageReading=fr)
    quotas=[Q('k5','k1','Kite fast','5h','25','2026-12-12 16:03'),
            Q('l5','l1','L'*120,'weekly','99.999','2026-12-14 10:00'),
            Q('a5','a1','Atlas Fast','5h','25','2026-12-12 17:30'),Q('a6','a2','Atlas Fast','5h','25','2026-12-12 17:30'),
            Q('b5','b1','Birch Fast','5h','30','2026-12-12 18:00'),Q('b6','b2','Birch Fast','5h','30','2026-12-12 18:00'),
            Q('x5','x1','Xeno weekly','weekly','10','2026-12-15 10:00'),Q('x6','x2','Xeno old','weekly','20','2026-12-15 10:00'),
            Q('c5','c1','Cedar pool','weekly','5','2026-12-15 10:00'),
            Q('n0','bn','দৈনিক সীমা','5h','0','2026-12-12'),Q('n1','bn','শূন্য','weekly','100','2026-12-14 09:00'),
            Q('n2','bn','দশমিক','weekly','0.0000012345678901234567','2026-12-14 09:00'),Q('n3','bn','অজানা','weekly','',''),
            Q('n4','bn','পুরনো','weekly','40','2026-12-12 15:00')]
    return dict(meta=dict(snapshot='synthetic',version='3.4.2',updated='2026-12-12 15:00',revision=4),subs=subs,quotas=quotas,milestones=[])


def run_rubric_edge(browser, origin, width, height):
    """docs/QUALITY_RUBRIC.md v1.0: I1, I2, I3, I5, I6, I7, I8 on the section 4 edge fixture, at one width."""
    R = []

    def rec(inv, ok, what):
        R.append((inv, ok, what))

    def page_of(b, w, h, raw):
        c = b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                          timezone_id='Asia/Dhaka', service_workers='block')
        c.add_init_script(f'if(!localStorage.getItem({json.dumps(STORE)}))'
                          f'localStorage.setItem({json.dumps(STORE)},{json.dumps(raw)});')
        p = c.new_page()
        p.clock.install(time=NOW)
        errs = []
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.goto(origin)
        return c, p, errs

    def overflow(p):
        return p.evaluate('document.documentElement.scrollWidth-innerWidth')

    def entities(p):
        return p.evaluate(r"(/&(lt|gt|amp|quot|#\d+);/.test(document.body.innerText))")

    LIVE = ['#homeUseFirst', '#useBeforeBoard', '#homeProviderList', '#homeNextWeekly', '#weeklyPriority']
    b, w, h, raw = browser, width, height, json.dumps(rubric_edge_data())
    c,p,errs=page_of(b,w,h,raw); stored=storage(p)
    # I8 each tab
    for tab in ['overview','quotas','subscriptions','deadlines','backup']:
        p.locator(f'[data-tab="{tab}"]').first.click(); p.wait_for_timeout(50)
        rec('I8',overflow(p)<=0,f'{w}: tab {tab} no horizontal overflow ({overflow(p)}px)')
        rec('I8',not entities(p),f'{w}: tab {tab} no raw HTML entity')
    p.locator('[data-tab="overview"]').first.click()
    # I8 duplicates
    for sel in ['#homeUseFirst .use-first-row','#useBeforeBoard .ub-row']:
        texts=p.locator(sel).all_inner_texts(); dup=[t for t in set(texts) if texts.count(t)>1]
        rec('I8',not dup,f'{w}: {sel} rows distinguishable {"" if not dup else dup[0][:60]}')
    # I8 every provider sheet
    for sid in ['k1','l1','b1','bn']:
        p.locator(f'[data-tab="quotas"]').first.click(); p.locator(f'.cockpit-icon-grid [data-open-provider="{sid}"]').click()
        d=p.locator('#cockpitDialog'); 
        rec('I8',d.evaluate('(d)=>d.scrollWidth<=d.clientWidth+1'),f'{w}: sheet {sid} no overflow')
        rec('I8',not d.evaluate("(d)=>/&(lt|gt|amp);/.test(d.innerText)"),f'{w}: sheet {sid} no raw entity')
        close_dialog(p)
    p.locator('[data-tab="overview"]').first.click()
    # I6/I7 every row kind from the board: visible highlight + focus inside it
    if p.locator('#useBeforeBoard [data-ub-toggle]').count() and 'Show all' in p.locator('#useBeforeBoard [data-ub-toggle]').inner_text(): p.locator('#useBeforeBoard [data-ub-toggle]').click()
    for attr in ['data-focus-pool="k5"','data-focus-credit="cp1"','data-focus-reset="fr1"','data-focus-duet']:
        btn=p.locator(f'#useBeforeBoard [{attr}]').first
        if btn.count()==0: rec('I6',False,f'{w}: board has a row for {attr}'); continue
        btn.click(); d=p.locator('#cockpitDialog')
        st=d.evaluate("(d)=>{const t=d.querySelectorAll('.pool-target');if(t.length!==1)return 'count '+t.length;const s=getComputedStyle(t[0]);return (s.outlineStyle!=='none'||s.backgroundColor!=='rgba(0, 0, 0, 0)')&&t[0].contains(document.activeElement)?'ok':'outline '+s.outlineStyle+' bg '+s.backgroundColor+' focusIn '+t[0].contains(document.activeElement)}")
        rec('I6/I7',st=='ok',f'{w}: board row {attr} opens sheet with visible highlight and focus inside ({st})')
        close_dialog(p)
    # I5 item leaves its section: the next-step note for Yew Soon goes when its access ends (16:04); focus goes to
    # the section heading (it sits just before the Home list), never to the page body.
    nxt=p.locator('#homeProviderList .home-setup-next button')
    rec('I5',nxt.count()==1 and 'Yew Soon' in nxt.inner_text(),f'{w}: next-step note names the plan with no quota')
    nxt.focus(); p.clock.run_for(5*60000)
    tag=p.evaluate('document.activeElement.tagName')
    rec('I5',p.locator('#homeProviderList .home-setup-next').count()==0 and tag in ('H1','H2','H3'),f'{w}: note gone after access end, focus on heading ({tag})')
    # I8 accessible names carry no raw HTML entities either.
    rec('I8',not p.evaluate("[...document.querySelectorAll('[aria-label]')].some(e=>/&(lt|gt|amp);/.test(e.getAttribute('aria-label')))"),f'{w}: no raw entity in any aria-label')
    # I5 ordinary tick: no focusin churn, focus kept, per live section
    p.evaluate("window.__fi=0;document.addEventListener('focusin',()=>window.__fi++)")
    for sec in LIVE:
        el=p.locator(f'{sec} button').first
        if el.count()==0: continue
        el.focus(); p.evaluate('window.__fi=0'); sel_before=p.evaluate('document.activeElement.outerHTML.slice(0,120)')
        p.clock.run_for(61000)
        fi=p.evaluate('window.__fi'); tag=p.evaluate('document.activeElement.tagName')
        rec('I5',fi==0 and tag!='BODY',f'{w}: {sec} ordinary minute: focusin {fi}, focus on {tag}')
    # I1/I2 after 16:03 reset and 16:05 access end (now ~16:05+)
    p.locator('[data-tab="overview"]').first.click()
    p.clock.run_for(240000)
    card=p.locator('#homeUseFirst').inner_text()
    rec('I1',('Kite fast' not in card) and ('Xeno' not in card),f'{w}: card drops passed reset and ended access')
    board_kite=p.locator('#useBeforeBoard .ub-row').filter(has=p.locator('[data-focus-pool="k5"]'))
    rec('I1',board_kite.count()==0 or board_kite.locator('.ub-state').inner_text()!='OK',f'{w}: board marks passed reset not OK')
    rec('I1','Xeno weekly' not in p.locator('#useBeforeBoard').inner_text(),f'{w}: board drops ended access')
    hl=p.locator('#homeProviderList').inner_text()
    rec('I1',('Xeno Ending' not in hl) or ('Access ended' in hl),f'{w}: Home list: Xeno Ending, if shown, says Access ended')
    p.locator('[data-tab="quotas"]').first.click()
    ring=p.locator('.cockpit-icon-grid [data-open-provider="k1"] .cockpit-ring')
    rec('I1/I2','meter-last-saved' in (ring.get_attribute('class') or ''),f'{w}: grid ring Kite last-saved after reset')
    p.locator('.cockpit-icon-grid [data-open-provider="k1"]').click()
    bal=p.locator('#cockpitDialog [data-q-bal="k5"]').inner_text()
    rec('I1/I2','Last saved' in bal,f'{w}: sheet Kite fast says Last saved ({bal[:40]})')
    close_dialog(p)
    # I5 dialog close from each entry after a change
    p.locator('[data-tab="overview"]').first.click()
    for sec in ['#homeUseFirst','#useBeforeBoard','#homeProviderList','#homeNextWeekly','#weeklyPriority']:
        btn=p.locator(f'{sec} [data-open-provider]').first
        if btn.count()==0: rec('I5',True,f'{w}: {sec} has no sheet opener (skip)'); continue
        btn.click(); p.clock.run_for(61000); p.keyboard.press('Escape'); p.wait_for_timeout(100)
        if p.locator('#cockpitDialog').is_visible(): close_dialog(p)
        tag=p.evaluate('document.activeElement.tagName')
        rec('I5',tag!='BODY',f'{w}: close sheet opened from {sec}: focus on {tag}')
    # I5 toggle
    t=p.locator('#useBeforeBoard [data-ub-toggle]')
    if t.count():
        t.focus(); p.keyboard.press('Enter'); rec('I5',p.evaluate('document.activeElement.tagName')!='BODY',f'{w}: board Show all keeps focus')
    rec('I3',storage(p)==stored,f'{w}: stored JSON unchanged by read-only use')
    rec('I0',not errs,f'{w}: no page errors {errs[:1]}')
    c.close()
    fails = [f'{inv}: {what}' for inv, ok, what in R if not ok]
    assert not fails, 'rubric edge checks failed:\n' + '\n'.join(fails)
    print(f'PASS rubric-edge {width}x{height}: {len(R)} checks (I1 I2 I3 I5 I6 I7 I8) on the section 4 edge fixture')


HX_BG = {'use': 'rgb(255, 224, 178)', 'limit': 'rgb(253, 236, 236)', 'ok': 'rgb(217, 244, 247)', 'old': 'rgb(233, 238, 239)'}
HX_STATE = {'under': 'use', 'over': 'limit', 'ok': 'ok', 'stale': 'old'}


def run_hierarchy(browser, origin, width, height):
    """3.6.0: headline first (plan + big % left, no account), one meaning-coloured chip, main line, muted detail; the
    same pool's chip means the same on the board, Home list and Quotas; review 3 F-1: board reorder, no focus event."""
    raw0 = json.dumps(use_first_data())
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                  timezone_id='Asia/Dhaka', service_workers='block')
    context.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                            f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(origin)
    stored = storage(page)
    bg = lambda loc: loc.evaluate('e => getComputedStyle(e).backgroundColor')
    size = lambda loc: loc.evaluate('e => parseFloat(getComputedStyle(e).fontSize)')
    # (a) Use first now: the headline is the plan name and the % left; the account is in the muted detail line.
    row = page.locator('#homeUseFirst .use-first-row').first
    expect(row.locator('.hx-title')).to_have_text('Falcon Plus')
    expect(row.locator('.hx-detail')).to_contain_text('Test Account A')
    assert size(row.locator('.use-first-left')) >= 20 and size(row.locator('.hx-detail')) <= 12.5
    assert size(row.locator('.hx-title')) > size(row.locator('.hx-detail'))
    expect(row.locator('.use-first-main')).to_have_text(re.compile(r'^Resets in [12]m$'))
    assert bg(row.locator('.use-first-note')) == HX_BG['ok'], bg(row.locator('.use-first-note'))  # 3.6.1: follows the board badge (D8)
    for r in page.locator('#homeUseFirst .use-first-row').all():
        assert 'Test Account' not in r.locator('.hx-title').inner_text()
    # Board rows: plan name only in the headline; the chip colour follows the state.
    rows = page.locator('#useBeforeBoard .ub-row')
    for i in range(rows.count()):
        r = rows.nth(i)
        assert 'Test Account' not in r.locator('.hx-title').inner_text(), r.inner_text()
        state = r.get_attribute('data-ub-state')
        assert bg(r.locator('.ub-state')) == HX_BG[HX_STATE[state]], (state, bg(r.locator('.ub-state')))
    # 3.6.1 (review of 3.6.0, F-A / I2): one 5-hour pool that resets soon reads teal OK on the card, the board and Home.
    soon_tone = lambda loc: loc.evaluate('e => getComputedStyle(e).backgroundColor')
    card_chip = page.locator('#homeUseFirst [data-focus-pool="ufast"] .use-first-note')
    board_chip = page.locator('#useBeforeBoard [data-focus-pool="ufast"] .ub-state')
    home_chip = page.locator('#homeProviderList [data-pool-id="ufast"] .hx-chip')
    expect(card_chip).to_have_text('OK · resets soon')
    expect(board_chip).to_have_text('OK')
    expect(home_chip).to_have_text('OK · resets soon')
    assert soon_tone(card_chip) == soon_tone(board_chip) == soon_tone(home_chip) == HX_BG['ok'], (soon_tone(card_chip), soon_tone(board_chip), soon_tone(home_chip))
    # (b) one truth: a pool the board calls under-use is amber "Use now" on Home; at limit is red on Home.
    gen = page.locator('#useBeforeBoard [data-focus-pool="ugen"]').locator('xpath=..')
    if gen.get_attribute('data-ub-state') == 'under':
        chip = page.locator('#homeProviderList [data-pool-id="ugen"] .hx-chip')
        expect(chip).to_have_text('Use now')
        assert bg(chip) == HX_BG['use']
    adv = page.locator('#homeProviderList [data-pool-id="uadv"] .home-pool-meta')
    expect(adv).to_have_text('At limit')
    assert bg(adv) == HX_BG['limit'], bg(adv)
    assert page.locator('#useBeforeBoard [data-focus-pool="uadv"]').locator('xpath=..').get_attribute('data-ub-state') == 'over'
    # (c) F-1: focus the weekly row; the 5-hour reset passes and the board reorders; no focus event, same node.
    order = lambda: page.eval_on_selector_all('#useBeforeBoard li', 'l => l.map(x => x.getAttribute("data-row-key"))')
    btn = page.locator('#useBeforeBoard [data-focus-pool="ugen"]')
    btn.focus()
    page.evaluate("window.__fe=[];for(const t of ['focusin','focusout'])document.addEventListener(t,e=>window.__fe.push(t),true);"
                  "window.__node=document.activeElement")
    before = order()
    page.clock.run_for(180000)
    after = order()
    assert before != after, ('the board must reorder in this scenario', before, after)
    assert page.evaluate('window.__fe') == [], page.evaluate('window.__fe')
    assert page.evaluate('document.activeElement === window.__node && window.__node.isConnected')
    expect(btn).to_be_focused()
    # Old reading after the reset passed: grey on the board and "Last saved" grey on Home and on the Quotas tile.
    fast = page.locator('#useBeforeBoard [data-focus-pool="ufast"]').locator('xpath=..')
    assert fast.get_attribute('data-ub-state') == 'stale'
    assert bg(fast.locator('.ub-state')) == HX_BG['old']
    last = page.locator('#homeProviderList [data-pool-id="ufast"] .home-last-saved')
    expect(last).to_have_text('Last saved')
    assert bg(last) == HX_BG['old']
    fits(page)
    # Quotas, Plans, Dates: headline then one chip; no overflow.
    page.locator('[data-tab="quotas"]').first.click()
    tile = page.locator('.cockpit-icon-grid [data-open-provider="u2"] .tile-chip')
    expect(tile).to_have_text('At limit')
    assert bg(tile) == HX_BG['limit']
    fits(page)
    page.locator('[data-tab="subscriptions"]').first.click()
    plan = page.locator('.cockpit-plan-tile[data-open-plan="u1"]')
    expect(plan.locator('.hx-title')).to_have_text('Falcon Plus')
    assert bg(plan.locator('.hx-chip')) == HX_BG['ok']
    fits(page)
    page.locator('[data-tab="deadlines"]').first.click()
    for ev in page.locator('.cockpit-event-list .eventrow').all():
        assert ev.locator('.hx-chip').count() == 1 and size(ev.locator('.hx-title')) > size(ev.locator('.hx-detail'))
    fits(page)
    assert storage(page) == stored
    assert not errors, errors
    context.close()
    print(f'PASS hierarchy {width}x{height}: headline = plan + big % left (account in muted detail), chip colour by '
          'meaning on board/Home/Quotas/Plans/Dates and the same for one pool; board reorder fires no focus event (F-1)')


def run_plan_delete_ux(browser, origin, width, height):
    """3.6.2: linked quota count/shortcut in Plan dialog, clear singular/plural delete alert, provider sheet stays open on quota delete."""
    context = browser.new_context(viewport={'width': width, 'height': height})
    page = context.new_page()
    dialogs, errors = [], []
    page.on('dialog', lambda d: (dialogs.append((d.type, d.message)), d.accept()))
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.clock.install(time=NOW)
    page.goto(origin, wait_until='networkidle')
    data = {
        'meta': {'snapshot': 'synthetic-3.6.2', 'timezone': 'Asia/Dhaka', 'version': '3.6.2', 'updated': ''},
        'subs': [
            dict(id='p1', provider='Claude', plan='Claude Pro', emails='Test Account A', status='keep',
                 renewDay='15', cancelDate='', endDate='', credit='', memo=''),
            dict(id='p2', provider='ChatGPT', plan='ChatGPT Plus', emails='Test Account B', status='keep',
                 renewDay='20', cancelDate='', endDate='', credit='', memo=''),
        ],
        'quotas': [
            dict(id='pq1', subId='p1', model='Claude Weekly', scope='synthetic', window='weekly', used='20',
                 nextReset='2026-12-16 09:00', behavior='manual', cycleHours='', project=False, verified=True,
                 note='', usageReading=dict(source='manual', recordedAt=RECENT)),
            dict(id='pq2', subId='p1', model='Claude 5h', scope='synthetic', window='5h', used='10',
                 nextReset='2026-12-12 20:00', behavior='usage-triggered', cycleHours='', project=False, verified=True,
                 note='', usageReading=dict(source='manual', recordedAt=RECENT)),
        ],
        'milestones': [],
    }
    paste_import(page, data)
    dialogs.clear()
    page.locator('[data-tab="subscriptions"]').first.click()
    page.locator('[data-open-plan="p1"]').click()
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    region = dialog.get_by_role('region', name='Linked quotas')
    expect(region).to_contain_text('Linked quotas · 2')
    expect(region.get_by_role('button', name='Manage linked quotas')).to_be_visible()
    fits(page)
    before = storage(page)
    dialog.get_by_role('button', name='Delete', exact=True).click()
    assert dialogs[-1] == ('alert', 'Reassign or delete the 2 linked quotas first.'), dialogs
    assert storage(page) == before, 'blocked plan delete changed storage'
    # Shortcut opens provider sheet directly; deleting 1st quota keeps sheet open.
    region.get_by_role('button', name='Manage linked quotas').click()
    expect(dialog).to_be_visible()
    expect(dialog.locator('[data-delete="quota"]')).to_have_count(2)
    dialog.locator('[data-delete="quota"][data-id="pq1"]').click()
    assert dialogs[-1] == ('confirm', 'Delete this local record?'), dialogs
    expect(dialog).to_be_visible()
    expect(dialog.locator('[data-delete="quota"]')).to_have_count(1)
    # Close provider sheet -> I5 focus returns to p1; check singular "1 linked quota" alert.
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    expect(page.locator('[data-open-plan="p1"]')).to_be_focused()
    page.locator('[data-open-plan="p1"]').click()
    expect(dialog.get_by_role('region', name='Linked quotas')).to_contain_text('Linked quotas · 1')
    dialog.get_by_role('button', name='Delete', exact=True).click()
    assert dialogs[-1] == ('alert', 'Reassign or delete the 1 linked quota first.'), dialogs
    # Delete remaining quota via shortcut, then delete plan.
    dialog.get_by_role('button', name='Manage linked quotas').click()
    dialog.locator('[data-delete="quota"][data-id="pq2"]').click()
    expect(dialog).to_be_visible()
    expect(dialog.locator('[data-delete="quota"]')).to_have_count(0)
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    expect(page.locator('[data-open-plan="p1"]')).to_be_focused()
    page.locator('[data-open-plan="p1"]').click()
    expect(dialog.get_by_role('region', name='Linked quotas')).to_have_count(0)
    dialog.get_by_role('button', name='Delete', exact=True).click()
    expect(dialog).to_be_hidden()
    stored = json.loads(storage(page))
    assert [s['id'] for s in stored['subs']] == ['p2'], stored['subs']
    assert stored['quotas'] == [], stored['quotas']
    context.close()
    assert not errors, errors
    print(f'PASS plan-delete-ux {width}x{height}: count+shortcut, singular/plural alert, sheet stays open on quota delete, I5 focus')


def run_v363_hardening(browser, origin, width, height):
    """3.6.3: M1-M8 + R1-R8 regression checks (D-01 through D-08)."""
    context = browser.new_context(viewport={'width': width, 'height': height})
    page = context.new_page()
    dialogs, errors = [], []
    page.on('dialog', lambda d: (dialogs.append((d.type, d.message)), d.accept()))
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.clock.install(time=NOW)
    page.goto(origin, wait_until='networkidle')
    seed = {
        'meta': {'snapshot': 'synthetic-3.6.3', 'timezone': 'Asia/Dhaka', 'version': '3.6.3', 'updated': ''},
        'subs': [
            dict(id='h1', provider='Claude', plan='Claude Pro', emails='Test Account H', status='keep',
                 renewDay='15', cancelDate='', endDate='', credit='', memo=''),
        ],
        'quotas': [
            dict(id='hq1', subId='h1', model='Weekly limit', scope='synthetic', window='weekly', used='25',
                 nextReset='2026-12-16 09:00', behavior='manual', cycleHours='', project=False, verified=True,
                 note='', usageReading=dict(source='manual', recordedAt=RECENT)),
        ],
        'milestones': [
            dict(id='hm1', title='Synthetic target', date='2026-12-15 10:00', kind='quota-target', note=''),
        ],
    }
    paste_import(page, seed)
    baseline = storage(page)

    # D-01 (R2/R6) + D04/D06/D07: invalid used, array meta, unsafe revision, bad provenance, unusable cycleHours 5e-324, blank plan, invalid renewDay (abc, true), non-string emails/title must reject.
    for mutate in [
        lambda c: c['quotas'][0].__setitem__('used', False),
        lambda c: c['quotas'][0].__setitem__('used', True),
        lambda c: c['quotas'][0].__setitem__('used', []),
        lambda c: c['quotas'][0].__setitem__('used', [50]),
        lambda c: c['quotas'][0].__setitem__('cycleHours', '5e-324'),
        lambda c: c['quotas'][0].__setitem__('usageReading', {'source': 'bogus', 'recordedAt': RECENT}),
        lambda c: c.__setitem__('meta', []),
        lambda c: c['meta'].__setitem__('revision', 'invalid revision'),
        lambda c: c['meta'].__setitem__('revision', 9007199254740992),
        lambda c: c['subs'][0].__setitem__('plan', '   '),
        lambda c: c['subs'][0].__setitem__('emails', 42),
        lambda c: c['subs'][0].__setitem__('renewDay', 'abc'),
        lambda c: c['subs'][0].__setitem__('renewDay', True),
        lambda c: c['milestones'][0].__setitem__('title', 12345),
    ]:
        cand = json.loads(json.dumps(seed))
        mutate(cand)
        dialogs.clear()
        page.locator('[data-tab="backup"]').first.click()
        page.locator('#pasteJSON').fill(json.dumps(cand))
        page.locator('button[data-action="pasteImport"]').click()
        assert storage(page) == baseline, f'invalid import mutated storage: {cand}'
        assert not any(t == 'confirm' for t, _ in dialogs), f'confirm fired on invalid import: {dialogs}'

    # D04 (R2/R5): MAX_SAFE_INTEGER-1 imports to MAX_SAFE_INTEGER, next edit wraps safely to 1, and exported MAX_SAFE_INTEGER restores cleanly.
    max_seed = json.loads(json.dumps(seed))
    max_seed['meta']['revision'] = 9007199254740990
    paste_import(page, max_seed)
    saved_max = json.loads(storage(page))
    assert saved_max['meta']['revision'] == 9007199254740991
    paste_import(page, saved_max)
    assert json.loads(storage(page))['meta']['revision'] == 1
    page.reload(wait_until='networkidle')
    assert 'Read-only recovery' not in page.locator('#appview').inner_text()

    # D01 + F05 + D05 (I3/R5): legacy backup with omitted milestone.title and renewDay "0xA" imports, reloads, and shows canonical "10" in Plan editor, while editor rejects "1e1".
    legacy = json.loads(json.dumps(seed))
    del legacy['milestones'][0]['title']
    legacy['subs'][0]['renewDay'] = '0xA'
    paste_import(page, legacy)
    assert 'title' not in json.loads(storage(page))['milestones'][0]
    assert json.loads(storage(page))['subs'][0]['renewDay'] == '0xA'
    page.reload(wait_until='networkidle')
    assert 'Read-only recovery' not in page.locator('#appview').inner_text()
    page.locator('[data-tab="subscriptions"]').first.click()
    page.locator('[data-open-plan="h1"]').click()
    page.locator('#cockpitDialog [data-edit="sub"][data-id="h1"]').click()
    assert page.locator('#sheetFields [name="renewDay"]').input_value() == '10'
    page.locator('#sheetFields [name="renewDay"]').fill('1e1')
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetError')).to_contain_text('Renewal day must be 1–31.')
    page.locator('#sheetCancel').click()
    expect(page.locator('#sheetback')).not_to_have_class(re.compile(r'\bopen\b'))
    paste_import(page, seed)
    baseline = storage(page)

    # F07 + D06 (M1/R6): >24h old 95%-used weekly reading with future reset shows "Last saved" on Next weekly reset and does NOT claim "Near limit" in Check before starting.
    stale_seed = json.loads(json.dumps(seed))
    stale_seed['quotas'][0]['used'] = '95'
    stale_seed['quotas'][0]['usageReading'] = dict(source='manual', recordedAt='2026-12-10T00:00:00.000Z')
    paste_import(page, stale_seed)
    page.locator('[data-tab="overview"]').first.click()
    expect(page.locator('#homeNextWeekly .weekly-next')).to_contain_text('Last saved')
    expect(page.locator('.quota-start-check')).not_to_contain_text('Near limit')
    expect(page.locator('.quota-start-check')).to_contain_text('Old reading')
    paste_import(page, seed)
    baseline = storage(page)

    # D08 + F08 + D09 + D10 (M6/M7/I5): nav focus, Home "All models" shortcut focus, Quotas list toggle focus, direct edit save focus, and 44px .usage-paste summary.
    page.locator('[data-tab="overview"]').first.click()
    all_btn = page.locator('#appview [data-tab="quotas"]').first
    all_btn.focus()
    page.keyboard.press('Enter')
    assert page.evaluate('() => document.activeElement && document.activeElement !== document.body && document.querySelector("#appview").contains(document.activeElement)')
    paste_sum = page.locator('.usage-paste > summary').bounding_box()
    assert paste_sum and paste_sum['height'] >= 43.5, paste_sum
    list_btn = page.locator('#appview [data-quota-list="list"]')
    list_btn.focus()
    page.keyboard.press('Enter')
    assert page.evaluate('() => document.activeElement && document.activeElement !== document.body && document.querySelector("#appview").contains(document.activeElement)')
    page.locator('#quotaList button[data-quick="hq1"]').click()
    page.locator('#sheetSave').click()
    expect(page.locator('#sheetback')).not_to_have_class(re.compile(r'\bopen\b'))
    assert page.evaluate('() => document.activeElement && document.activeElement !== document.body && document.querySelector("#appview").contains(document.activeElement)')
    qtab = page.locator('#navigation button[data-tab="quotas"]')
    qtab.focus()
    page.keyboard.press('Enter')
    assert page.evaluate('() => document.activeElement?.dataset?.tab') == 'quotas'
    btab = page.locator('#navigation button[data-tab="backup"]')
    btab.focus()
    page.keyboard.press('Enter')
    assert page.evaluate('() => document.activeElement?.dataset?.tab') == 'backup'
    baseline = storage(page)

    # D-03 (R8): malformed secret/userinfo URL must not echo into alert() via paste or file import.
    secret = 'https://alice:SYNTH_SECRET_9876@example.test/api?token=LEAK_CHECK_42'
    dialogs.clear()
    page.locator('#pasteJSON').fill(secret)
    page.locator('button[data-action="pasteImport"]').click()
    assert len(dialogs) == 1 and dialogs[0][0] == 'alert', dialogs
    for marker in ('alice', 'SYNTH_SECRET', 'LEAK_CHECK', 'https://'):
        assert marker not in dialogs[0][1], f'secret leaked in paste alert: {dialogs[0][1]}'
    dialogs.clear()
    page.locator('#filePicker').set_input_files(
        files={'name': 'bad.json', 'mimeType': 'application/json', 'buffer': secret.encode()}
    )
    page.wait_for_timeout(150)
    assert len(dialogs) == 1 and dialogs[0][0] == 'alert', dialogs
    for marker in ('alice', 'SYNTH_SECRET', 'LEAK_CHECK', 'https://'):
        assert marker not in dialogs[0][1], f'secret leaked in file alert: {dialogs[0][1]}'

    # D-02 (R3/R7): stale tab Reset and Paste Import must refuse BEFORE confirm() and preserve Tab B bytes.
    tab_b = json.loads(baseline)
    tab_b['meta']['revision'] = int(tab_b['meta'].get('revision', 0)) + 1
    tab_b['quotas'][0]['used'] = '66'
    tab_b_raw = json.dumps(tab_b)
    page.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', tab_b_raw)
    dialogs.clear()
    page.locator('button[data-action="reset"]').click()
    assert dialogs == [('alert', 'Saved data changed in another tab. Reopen the app before updating.')], dialogs
    assert storage(page) == tab_b_raw
    dialogs.clear()
    page.locator('#pasteJSON').fill(json.dumps(seed))
    page.locator('button[data-action="pasteImport"]').click()
    assert dialogs == [('alert', 'Saved data changed in another tab. Reopen the app before updating.')], dialogs
    assert storage(page) == tab_b_raw
    # F10 (R7): denied stale paste keeps textarea intact for retry.
    assert page.locator('#pasteJSON').input_value() == json.dumps(seed)

    # D-04 (M3), D-05 (M6), D-06 (M7), D-07 (M6): CSP meta, 44px hit targets, footer outside main, word-spacing.
    page.reload(wait_until='networkidle')
    csp = page.evaluate('() => document.querySelector(\'meta[http-equiv="Content-Security-Policy"]\')?.content || ""')
    assert "default-src 'self'" in csp and "object-src 'none'" in csp, csp
    assert page.evaluate('() => { const f=document.querySelector("footer"), m=document.querySelector("main"); return Boolean(f && m && !m.contains(f) && getComputedStyle(f).display !== "none"); }')
    ws = page.evaluate('() => parseFloat(getComputedStyle(document.body).wordSpacing) || 0')
    assert ws >= 1.2, f'word-spacing too small: {ws}'
    chip_box = page.locator('#versionChip').bounding_box()
    assert chip_box and chip_box['height'] >= 43.5 and chip_box['width'] >= 43.5, chip_box
    page.locator('[data-tab="backup"]').first.click()
    sum_box = page.locator('#appview details summary').first.bounding_box()
    assert sum_box and sum_box['height'] >= 43.5, sum_box
    page.locator('[data-tab="deadlines"]').first.click()
    page.locator('[data-public-resets-box] summary').click()
    ref_box = page.locator('button[data-public-resets]').bounding_box()
    assert ref_box and ref_box['height'] >= 43.5, ref_box
    fits(page)
    context.close()

    # D-02 (R7) + D09 (M6): recoveryRequired blocks #filePicker BEFORE confirm(), preserves corrupt raw bytes, and recovery button >= 44px.
    ctx2 = browser.new_context(viewport={'width': width, 'height': height})
    p2 = ctx2.new_page()
    d2, e2 = [], []
    p2.on('dialog', lambda d: (d2.append((d.type, d.message)), d.accept()))
    p2.on('pageerror', lambda err: e2.append(str(err)))
    p2.goto(origin, wait_until='networkidle')
    p2.evaluate('() => localStorage.setItem("ai-quota-control-center-v1", "{CORRUPT_RAW")')
    p2.reload(wait_until='networkidle')
    rec_box = p2.locator('button[data-action="exportRaw"]').bounding_box()
    assert rec_box and rec_box['height'] >= 43.5, rec_box
    p2.locator('#filePicker').set_input_files(
        files={'name': 'seed.json', 'mimeType': 'application/json', 'buffer': json.dumps(seed).encode()}
    )
    p2.wait_for_timeout(150)
    assert not any(t == 'confirm' for t, _ in d2), d2
    assert storage(p2) == '{CORRUPT_RAW'
    ctx2.close()

    # D-02 (R7): sharedGitHubOrigin blocks Reset and Duplicate BEFORE confirm() or STORAGE WARNING.
    ctx3 = browser.new_context(viewport={'width': width, 'height': height})
    p3 = ctx3.new_page()
    d3, e3 = [], []
    p3.on('dialog', lambda d: (d3.append((d.type, d.message)), d.accept()))
    p3.on('pageerror', lambda err: e3.append(str(err)))
    dist_html = (ROOT / 'dist' / 'index.html').read_bytes()
    def gh_route(route):
        if route.request.url.endswith('/test/'):
            route.fulfill(status=200, content_type='text/html; charset=utf-8', body=dist_html)
        else:
            route.abort()
    p3.route('https://refat247.github.io/**', gh_route)
    p3.goto('https://refat247.github.io/test/', wait_until='domcontentloaded')
    p3.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(seed))
    p3.reload(wait_until='domcontentloaded')
    p3.locator('[data-tab="backup"]').first.click()
    d3.clear()
    p3.locator('button[data-action="reset"]').click()
    assert d3 == [('alert', 'Editing is disabled on this shared GitHub Pages host. Use the dedicated Firebase web.app site.')], d3
    assert 'STORAGE WARNING' not in p3.locator('#footerVersion').inner_text()
    p3.locator('[data-tab="quotas"]').first.click()
    p3.locator('button[data-quota-list="list"]').click()
    p3.locator('details.mini-details summary').first.click()
    d3.clear()
    p3.locator('button[data-copy]').first.click()
    assert d3 == [('alert', 'Editing is disabled on this shared GitHub Pages host. Use the dedicated Firebase web.app site.')], d3
    assert 'STORAGE WARNING' not in p3.locator('#footerVersion').inner_text()
    ctx3.close()

    # D05 (R3): real two-tab Web Locks write serialization — Tab A & Tab B both submit concurrently;
    # the first acquires the lock and commits, the second sees stale state inside the lock and preserves the winner.
    ctx4 = browser.new_context(viewport={'width': width, 'height': height})
    pA = ctx4.new_page()
    pB = ctx4.new_page()
    dA, dB, e4 = [], [], []
    pA.on('dialog', lambda d: (dA.append((d.type, d.message)), d.accept()))
    pB.on('dialog', lambda d: (dB.append((d.type, d.message)), d.accept()))
    pA.on('pageerror', lambda err: e4.append(str(err)))
    pB.on('pageerror', lambda err: e4.append(str(err)))
    pA.goto(origin, wait_until='networkidle')
    pA.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(seed))
    pA.reload(wait_until='networkidle')
    pB.goto(origin, wait_until='networkidle')
    # Hold the write lock in pA so both Save clicks queue behind the exclusive lock deterministically.
    pA.evaluate("""() => {
        window.__lockReady = new Promise(resReady => {
            window.__releaseLock = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(resDone => {
                window.__releaseLock = resDone;
                resReady(true);
            }));
        });
    }""")
    pA.evaluate('() => window.__lockReady')
    for pg, val in ((pA, '41'), (pB, '82')):
        pg.locator('[data-open-provider="h1"]').first.click()
        pg.locator('#cockpitDialog button[data-quick="hq1"]').click()
        pg.locator('#sheetFields [name="used"]').fill(val)
    pA.locator('#sheetSave').click()
    pB.locator('#sheetSave').click()
    pA.wait_for_timeout(80)
    # Release lock: pA runs first and saves 41; pB enters lock next, detects stale state, alerts, and keeps 41.
    pA.evaluate('() => window.__releaseLock && window.__releaseLock()')
    pA.wait_for_timeout(200)
    winner = json.loads(storage(pA))['quotas'][0]['used']
    assert winner == '41', f'expected Tab A winner 41, got {winner}'
    assert dA == [], dA
    assert dB == [('alert', 'Saved data changed in another tab. Reopen the app before updating.')], dB
    ctx4.close()

    # Round-5 D01-D15 browser regressions (same-tab overlay snapshot, Paste/Editor ownership, legacy cycleHours=9000,
    # non-boolean verified/project, malformed meta.updated recovery, no-lock zero writes, 44px filter chips, Plans disambiguation,
    # Paste select focus preservation, Duet row key disambiguation).
    ctx5 = browser.new_context(viewport={'width': width, 'height': height})
    p5 = ctx5.new_page()
    d5, e5 = [], []
    p5.on('dialog', lambda d: (d5.append((d.type, d.message)), d.accept()))
    p5.on('pageerror', lambda err: e5.append(str(err)))
    r5_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.2', 'updated': '2026-12-12 15:00', 'revision': 5},
        'subs': [
            {
                'id': 'sA', 'provider': 'Claude', 'plan': 'Pro', 'emails': '', 'status': 'keep',
                'renewDay': '', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': '',
                'fullResets': [{'id': 'fr1', 'kind': 'full', 'expires': '2026-12-25 12:00', 'status': 'unused'}],
                'duet': {'weekly': {'limit': 5000, 'used': 500, 'reset': '2026-12-20 12:00', 'recordedAt': RECENT}, 'daily': None, 'expires': ''}
            },
            {
                'id': 'sB', 'provider': 'Claude', 'plan': 'Pro', 'emails': '', 'status': 'keep',
                'renewDay': '', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': '',
                'duet': {'weekly': {'limit': 5000, 'used': 1000, 'reset': '2026-12-21 12:00', 'recordedAt': RECENT}, 'daily': None, 'expires': ''}
            }
        ],
        'quotas': [
            {'id': 'qA', 'subId': 'sA', 'model': 'Weekly A', 'scope': 'all', 'window': 'weekly', 'used': '20',
             'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': RECENT}},
            {'id': 'qB', 'subId': 'sB', 'model': 'Weekly B', 'scope': 'all', 'window': 'weekly', 'used': '30',
             'nextReset': '2026-12-21 12:00', 'behavior': 'manual', 'cycleHours': '9000', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': RECENT}}
        ],
        'milestones': []
    }
    p5.goto(origin, wait_until='networkidle')
    p5.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r5_seed))
    p5.reload(wait_until='networkidle')
    # D13: Home filter chips >= 44px even when filters disclosed.
    p5.locator('#cockpitFilters summary').click()
    for i in range(p5.locator('.home-filter-chips .chip').count()):
        box = p5.locator('.home-filter-chips .chip').nth(i).bounding_box()
        assert box and box['height'] >= 43.5, f'Home filter chip {i} < 44px: {box}'
    # D14: Two accounts with Duet have distinct data-row-key values on the board.
    duet_keys = p5.locator('#useBeforeBoard li[data-row-key^="d:"]').evaluate_all('els => els.map(e => e.getAttribute("data-row-key"))')
    assert len(duet_keys) == 2 and len(set(duet_keys)) == 2, f'Duet row keys collided: {duet_keys}'
    # D13: Plans tab distinguishes two identical provider+plan+status accounts.
    p5.locator('[data-tab="subscriptions"]').first.click()
    plan_texts = p5.locator('.cockpit-plan-tile').all_inner_texts()
    assert len(plan_texts) == 2 and plan_texts[0] != plan_texts[1], f'Plans tiles identical: {plan_texts}'
    # D03: Legacy cycleHours: "9000" round-trips cleanly through Backup pasteImport.
    p5.locator('[data-tab="backup"]').first.click()
    d5.clear()
    p5.locator('#pasteJSON').fill(json.dumps(r5_seed))
    p5.locator('button[data-action="pasteImport"]').click()
    p5.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p5.wait_for_timeout(50)
    assert any('Import saved' in m for _, m in d5), d5
    # D04: Non-boolean verified/project ("false") rejected on import without changing storage.
    bad_bool = deepcopy(r5_seed)
    bad_bool['quotas'][0]['verified'] = 'false'
    before_bad = storage(p5)
    d5.clear()
    p5.locator('#pasteJSON').fill(json.dumps(bad_bool))
    p5.locator('button[data-action="pasteImport"]').click()
    p5.wait_for_timeout(50)
    assert any('Invalid JSON dataset' in m for _, m in d5), d5
    assert storage(p5) == before_bad
    # D14 + D02: Paste Usage select keeps focus on change AND changing target cancels queued Confirm save.
    p5.locator('[data-tab="quotas"]').first.click()
    p5.locator('#usagePanel summary').click()
    p5.locator('#usagePaste').fill('Current week (all models)\n71% used\n')
    p5.locator('[data-usage-action="preview"]').click()
    sel = p5.locator('#usageRow0')
    sel.focus()
    sel.select_option('qA')
    assert p5.evaluate('document.activeElement && document.activeElement.id') == 'usageRow0', 'Paste select lost focus'
    p5.evaluate("""() => {
        window.__lockReady2 = new Promise(r => {
            window.__releaseLock2 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLock2 = done; r(true); }));
        });
    }""")
    p5.evaluate('() => window.__lockReady2')
    p5.locator('[data-usage-action="confirm"]').click()
    p5.locator('#usageRow0').select_option('qB')
    p5.evaluate('() => window.__releaseLock2 && window.__releaseLock2()')
    p5.wait_for_timeout(120)
    after_cancel = {q['id']: q['used'] for q in json.loads(storage(p5))['quotas']}
    assert after_cancel['qA'] == '20', f'Queued Paste Usage save mutated old target qA: {after_cancel}'
    ctx5.close()

    # D05: Malformed cached meta.updated ({"toString": null}) enters Read-only recovery with zero pageerrors.
    ctx6 = browser.new_context(viewport={'width': width, 'height': height})
    p6 = ctx6.new_page()
    e6 = []
    p6.on('pageerror', lambda err: e6.append(str(err)))
    p6.goto(origin, wait_until='networkidle')
    bad_meta = deepcopy(r5_seed)
    bad_meta['meta']['updated'] = {'toString': None}
    p6.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(bad_meta))
    p6.reload(wait_until='networkidle')
    assert 'READ-ONLY RECOVERY' in p6.locator('#saveStatus').inner_text()
    assert not e6, e6
    ctx6.close()

    # D09: Without navigator.locks, app performs ZERO localStorage.setItem writes at startup or UI clicks.
    ctx7 = browser.new_context(viewport={'width': width, 'height': height})
    ctx7.add_init_script("""
        Object.defineProperty(navigator, 'locks', {configurable: true, value: undefined});
        window.__lsWrites = [];
        const origSet = Storage.prototype.setItem;
        Storage.prototype.setItem = function(k, v) { window.__lsWrites.push(k); return origSet.call(this, k, v); };
    """)
    p7 = ctx7.new_page()
    p7.goto(origin, wait_until='networkidle')
    p7.locator('#cockpitFilters summary').click()
    p7.locator('[data-home-density="comfortable"]').click()
    assert p7.evaluate('window.__lsWrites') == [], f'No-lock read-only mode wrote to localStorage: {p7.evaluate("window.__lsWrites")}'
    ctx7.close()

    # Round-6 D02-D19 browser regressions: 44x44 .sheet-close, aria-labelledby on #cockpitDialog, Quick Update with legacy cycleHours=9000,
    # whitespace renewDay -> empty input, stale 95% no Near limit, duplicate Weekly/Weekly limit pools distinct on Home, Paste Cancel focus,
    # post-write read-back failure honesty, and 5.4MB UTF-8 Bangla file import round-trip.
    ctx8 = browser.new_context(viewport={'width': width, 'height': height})
    p8 = ctx8.new_page()
    d8, e8 = [], []
    p8.on('dialog', lambda d: (d8.append((d.type, d.message)), d.accept()))
    p8.on('pageerror', lambda err: e8.append(str(err)))
    r6_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.3', 'updated': '2026-12-12 15:00', 'revision': 7},
        'subs': [
            {'id': 'r6s1', 'provider': 'Claude', 'plan': 'Pro', 'emails': '', 'status': 'keep',
             'renewDay': '   ', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''}
        ],
        'quotas': [
            {'id': 'r6q1', 'subId': 'r6s1', 'model': 'Weekly', 'scope': 'all', 'window': 'weekly', 'used': '95',
             'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '9000', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': OLD}},
            {'id': 'r6q2', 'subId': 'r6s1', 'model': 'Weekly limit', 'scope': 'all', 'window': 'weekly', 'used': '95',
             'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': OLD}}
        ],
        'milestones': []
    }
    p8.clock.install(time=NOW)
    p8.goto(origin, wait_until='networkidle')
    p8.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r6_seed))
    p8.reload(wait_until='networkidle')
    # D06: Stale 95% reading must NOT show "Near limit" on Home.
    home_card_text = p8.locator('[data-open-provider="r6s1"]').first.inner_text()
    assert 'Last saved' in home_card_text and 'Near limit' not in home_card_text, home_card_text
    # D16: Two weekly pools ("Weekly" and "Weekly limit") show distinct names on Home.
    pool_names = p8.locator('[data-open-provider="r6s1"] .home-pool-name').all_inner_texts()
    assert pool_names == ['Weekly', 'Weekly limit'], pool_names
    # D18: Dates -> All events dialog accessible name comes from #cockpitDialogTitle.
    p8.locator('[data-tab="deadlines"]').first.click()
    p8.locator('[data-open-events="all"]').click()
    assert p8.locator('#cockpitDialog').get_attribute('aria-labelledby') == 'cockpitDialogTitle'
    assert p8.locator('#cockpitDialogTitle').inner_text() == 'All tracked dates'
    close_dialog(p8)
    # D05 + D15: Plan editor shows empty renewDay for "   " AND .sheet-close is >= 44x44px.
    p8.locator('[data-tab="subscriptions"]').first.click()
    p8.locator('[data-open-plan="r6s1"]').click()
    p8.locator('#cockpitDialog [data-edit="sub"]').click()
    expect(p8.locator('#sheetback')).to_be_visible()
    assert p8.locator('#sheetFields [name="renewDay"]').input_value() == ''
    sc_box = p8.locator('#sheetClose').bounding_box()
    assert sc_box and sc_box['width'] >= 43.5 and sc_box['height'] >= 43.5, sc_box
    p8.locator('#sheetClose').click()
    expect(p8.locator('#sheetback')).to_be_hidden()
    # D04: Quick Update on legacy cycleHours="9000" quota succeeds cleanly.
    p8.locator('[data-tab="overview"]').first.click()
    p8.locator('[data-open-provider="r6s1"]').first.click()
    p8.locator('#cockpitDialog [data-quick="r6q1"]').click()
    p8.locator('#sheetFields [name="used"]').fill('40')
    p8.locator('#sheetSave').click()
    p8.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p8.wait_for_timeout(80)
    assert json.loads(storage(p8))['quotas'][0]['used'] == '40'
    close_dialog(p8)
    # D17: Paste Usage Cancel moves focus to #usagePanel summary.
    p8.locator('[data-tab="quotas"]').first.click()
    p8.locator('#usagePanel summary').click()
    p8.locator('#usagePaste').fill('Current week (all models)\n55% used\n')
    p8.locator('[data-usage-action="preview"]').click()
    p8.locator('[data-usage-action="cancel"]').click()
    assert p8.evaluate('document.activeElement && document.activeElement.tagName === "SUMMARY" && !!document.activeElement.closest("#usagePanel")'), 'Paste Cancel did not restore focus to summary'
    # D19: Large ~5.4 MB UTF-8 Bangla backup file imports cleanly via #filePicker.
    big_bangla = deepcopy(r6_seed)
    big_bangla['subs'][0]['memo'] = ('বাংলা ' * 330000)  # ~1.98M chars, ~5.3MB UTF-8
    big_bytes = json.dumps(big_bangla, ensure_ascii=False, indent=2).encode('utf-8')
    assert len(big_bytes) > 5_000_000, len(big_bytes)
    p8.locator('[data-tab="backup"]').first.click()
    d8.clear()
    p8.locator('#filePicker').set_input_files(files={'name': 'big-bn.json', 'mimeType': 'application/json', 'buffer': big_bytes})
    p8.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p8.wait_for_timeout(120)
    assert any('Import saved' in m for _, m in d8), d8
    # D02: Post-write read-back failure must NOT claim "prior browser records remain unchanged".
    d8.clear()
    p8.evaluate("""() => {
        const origGet = Storage.prototype.getItem;
        const origSet = Storage.prototype.setItem;
        let wrote = false;
        Storage.prototype.setItem = function(k, v) { origSet.call(this, k, v); if (k === 'ai-quota-control-center-v1') wrote = true; };
        Storage.prototype.getItem = function(k) { if (k === 'ai-quota-control-center-v1' && wrote) throw new Error('SYNTHETIC_READBACK_FAIL'); return origGet.call(this, k); };
    }""")
    p8.locator('#pasteJSON').fill(json.dumps(r6_seed))
    p8.locator('button[data-action="pasteImport"]').click()
    p8.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p8.wait_for_timeout(80)
    assert any('could not be read back' in m for _, m in d8), d8
    assert not any('remain unchanged' in m for _, m in d8), d8
    ctx8.close()

    # Round-7 D01-D16 browser regressions: D01 tab-switch cancels pending file import, D02 subs:[null] safe alert,
    # D04 Blocked: Unknown on blank usage, D05 fresh weekly 95% near reset agrees with Board OK (no red Near limit chip),
    # D07 legacy unknown status preserved on memo edit, D09 recovery skips version key write, D14 duplicate Custom pools
    # disambiguated on Home, D16 detailed list Delete restores focus.
    ctx9 = browser.new_context(viewport={'width': width, 'height': height})
    p9 = ctx9.new_page()
    d9, e9 = [], []
    p9.on('dialog', lambda d: (d9.append((d.type, d.message)), d.accept()))
    p9.on('pageerror', lambda err: e9.append(str(err)))
    r7_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.3', 'updated': '2026-12-12 15:00', 'revision': 9},
        'subs': [
            {'id': 'r7s1', 'provider': 'Claude', 'plan': 'Pro', 'emails': '', 'status': 'legacy-custom',
             'renewDay': '', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': 'orig',
             'fullResets': [{'id': 'r7f1', 'kind': 'full', 'expires': '2026-12-20 12:00', 'status': 'unused'}]}
        ],
        'quotas': [
            {'id': 'r7q1', 'subId': 'r7s1', 'model': 'Weekly', 'scope': 'all', 'window': 'weekly', 'used': '95',
             'nextReset': '2026-12-12 16:59', 'behavior': 'manual', 'cycleHours': '', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': RECENT}},
            {'id': 'r7q2', 'subId': 'r7s1', 'model': 'Bot', 'scope': '', 'window': 'custom', 'used': '10',
             'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': RECENT}},
            {'id': 'r7q3', 'subId': 'r7s1', 'model': 'Bot', 'scope': '', 'window': 'custom', 'used': '10',
             'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '', 'project': False, 'verified': False, 'note': '',
             'usageReading': {'source': 'manual', 'recordedAt': RECENT}}
        ],
        'milestones': []
    }
    p9.clock.install(time=NOW)
    p9.goto(origin, wait_until='networkidle')
    p9.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r7_seed))
    p9.reload(wait_until='networkidle')
    # D05: Fresh weekly 95% with 59m left is Board OK -> Home must NOT show red alert Near limit chip.
    assert p9.locator('[data-open-provider="r7s1"] .home-pool-meta.alert').count() == 0, 'fresh weekly OK showed red alert on Home'
    # D14: Two Custom pools with same model name are disambiguated on Home.
    custom_names = p9.locator('[data-open-provider="r7s1"] .home-custom-col .home-pool-name').all_inner_texts()
    assert custom_names == ['Bot · Pool 1', 'Bot · Pool 2'], custom_names
    # D07: Legacy unknown status preserved when saving unrelated memo edit.
    p9.locator('[data-tab="subscriptions"]').first.click()
    p9.locator('[data-open-plan="r7s1"]').click()
    p9.locator('#cockpitDialog [data-edit="sub"]').click()
    p9.locator('#sheetFields [name="memo"]').fill('updated memo')
    p9.locator('#sheetSave').click()
    p9.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p9.wait_for_timeout(80)
    assert json.loads(storage(p9))['subs'][0]['status'] == 'legacy-custom', json.loads(storage(p9))['subs'][0]
    # D04: Blank relevant weekly reading shows Blocked: Unknown on provider sheet.
    r7_blank = deepcopy(json.loads(storage(p9)))
    r7_blank['quotas'][0]['used'] = ''
    p9.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r7_blank))
    p9.reload(wait_until='networkidle')
    open_provider(p9, 'r7s1')
    expect(p9.locator('#cockpitDialog [data-reset-value]')).to_contain_text('Blocked (≥90% used): Unknown')
    close_dialog(p9)
    # D02: subs:[null] produces safe alert without TypeError.
    p9.locator('[data-tab="backup"]').first.click()
    d9.clear()
    p9.locator('#pasteJSON').fill('{"meta":{},"subs":[null],"quotas":[],"milestones":[]}')
    p9.locator('button[data-action="pasteImport"]').click()
    p9.wait_for_timeout(50)
    assert any('Plans, row 1' in m for _, m in d9), d9
    assert not e9, e9
    # D01: Switching away from Backup while write lock is held cancels pending pasteImport.
    before_d01 = storage(p9)
    d9.clear()
    p9.evaluate("""() => {
        window.__lockReadyR7 = new Promise(r => {
            window.__releaseLockR7 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLockR7 = done; r(true); }));
        });
    }""")
    p9.evaluate('() => window.__lockReadyR7')
    p9.locator('#pasteJSON').fill(json.dumps(r7_seed))
    p9.locator('button[data-action="pasteImport"]').click()
    p9.locator('[data-tab="overview"]').first.click()
    p9.evaluate('() => window.__releaseLockR7 && window.__releaseLockR7()')
    p9.wait_for_timeout(120)
    assert storage(p9) == before_d01, 'Leaving Backup did not cancel pending import'
    # D16: Deleting a quota in detailed Quotas list restores focus to surviving control (not body).
    p9.locator('[data-tab="quotas"]').first.click()
    p9.locator('[data-quota-list="list"]').click()
    p9.locator('article[data-quota-id="r7q2"] details.mini-details summary').click()
    p9.locator('article[data-quota-id="r7q2"] [data-delete="quota"]').click()
    p9.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p9.wait_for_timeout(80)
    assert p9.evaluate('document.activeElement && document.activeElement !== document.body && !!document.activeElement.closest("#appview")'), 'Delete in detailed list dropped focus to body'
    ctx9.close()

    # D09: Recovery startup with Web Locks must NOT write ai-quota-last-seen-version.
    ctx10 = browser.new_context(viewport={'width': width, 'height': height})
    p10 = ctx10.new_page()
    p10.goto(origin, wait_until='networkidle')
    p10.evaluate('() => { localStorage.clear(); localStorage.setItem("ai-quota-control-center-v1", "{BROKEN"); }')
    p10.reload(wait_until='networkidle')
    assert p10.evaluate('localStorage.getItem("ai-quota-last-seen-version")') is None, 'Recovery wrote version key'
    ctx10.close()

    # Round-8 regressions (D01-D09): badInput preservation, empty-Home file import + same-file reselect, Duplicate editorOpenSeq,
    # clearing passed reset drops stale reading, stale weekly excluded from weeklyPriority, cancelled plan qualifier in sheet,
    # Provider -> Edit credit pool -> Cancel restores focus, Dates account disambiguation, and Dates live tick update.
    ctx11 = browser.new_context(viewport={'width': width, 'height': height})
    p11 = ctx11.new_page()
    e11, d11 = [], []
    p11.on('pageerror', lambda err: e11.append(str(err)))
    p11.on('dialog', lambda dlg: (d11.append((dlg.type, dlg.message)), dlg.accept()))
    p11.clock.install(time=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc))  # 12:00 Dhaka
    p11.goto(origin, wait_until='networkidle')
    # D02: Empty Home -> Import backup -> valid JSON restores cleanly.
    r8_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.3', 'updated': '2026-12-12 12:00', 'revision': 1},
        'subs': [
            {'id': 'r8s1', 'provider': 'Gemini', 'plan': 'Gemini Pro', 'emails': '', 'status': 'keep',
             'renewDay': '20', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': '',
             'creditPools': [{'id': 'cp1', 'name': 'Bonus Pool', 'unit': 'usd', 'limit': 1000, 'used': 200,
                              'balance': None, 'minBalance': None, 'resetAt': '2026-12-19 12:00',
                              'windowHours': None, 'firstUseAt': '', 'expires': '', 'recordedAt': '2026-12-12T05:30:00.000Z'}]},
            {'id': 'r8s2', 'provider': 'Gemini', 'plan': 'Gemini Pro', 'emails': '', 'status': 'keep',
             'renewDay': '20', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''},
            {'id': 'r8s3', 'provider': 'Claude', 'plan': 'Cancelled Plan', 'emails': 'c@example.test', 'status': 'cancelled',
             'renewDay': '', 'cancelDate': '', 'endDate': '', 'endDateVerified': False, 'credit': '', 'memo': ''},
        ],
        'quotas': [
            {'id': 'r8q1', 'subId': 'r8s1', 'model': 'Pro Weekly', 'scope': 'all', 'window': 'weekly',
             'used': '20', 'nextReset': '2026-12-12 11:30', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:00:00.000Z'}},
            {'id': 'r8q2', 'subId': 'r8s2', 'model': 'Pro Weekly', 'scope': 'all', 'window': 'weekly',
             'used': '20', 'nextReset': '2026-12-15 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-09T05:00:00.000Z'}},
            {'id': 'r8q3', 'subId': 'r8s3', 'model': 'Cancelled Weekly', 'scope': 'all', 'window': 'weekly',
             'used': '20', 'nextReset': '2026-12-15 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
        ],
        'milestones': [
            {'id': 'r8m1', 'title': 'Soon Target', 'date': '2026-12-12 12:05', 'kind': 'quota-target', 'note': ''},
        ]
    }
    p11.locator('#appview [data-action="import"]').evaluate('el => el.dataset.ready = "1"')
    p11.locator('#filePicker').set_input_files({'name': 'empty-home.json', 'mimeType': 'application/json', 'buffer': json.dumps(r8_seed).encode('utf-8')})
    p11.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p11.wait_for_timeout(120)
    assert storage(p11) and len(json.loads(storage(p11))['subs']) == 3, f'D02 empty Home import failed: {d11}'
    assert p11.locator('#filePicker').evaluate('el => el.value') == '', 'D02 filePicker value not cleared immediately'
    # D05: 3-day-old weekly pool (r8q2) must NOT be recommended in #weeklyPriority.
    assert 'Pro Weekly' not in p11.locator('#weeklyPriority ol').inner_text() if p11.locator('#weeklyPriority ol').count() else True
    expect(p11.locator('#weeklyPriority')).to_contain_text('2 to check')
    # D06: Cancelled plan without verified end shows Last saved + plan cancelled, access end unverified in Provider sheet.
    open_provider(p11, 'r8s3')
    expect(p11.locator('#cockpitDialog [data-q-bal="r8q3"]')).to_contain_text('Last saved: 80% Left · 20% used · plan cancelled, access end unverified')
    close_dialog(p11)
    # D07: Provider sheet -> Edit credit pool -> Cancel restores focus (not document.body).
    open_provider(p11, 'r8s1')
    p11.locator('#cockpitDialog [data-edit="credit"][data-item="cp1"]').click()
    p11.locator('#sheetback.open').wait_for(state='visible')
    p11.locator('#sheetCancel').click()
    p11.locator('#sheetback').wait_for(state='hidden')
    assert p11.evaluate('document.activeElement && document.activeElement !== document.body && !!document.activeElement.closest("#appview")'), 'D07 Cancel from provider->credit editor dropped focus to body'
    # D04: Quick Update clearing passed reset (11:30 at 12:00) without touching usage must keep Last saved + Reading time unknown.
    open_provider(p11, 'r8s1')
    p11.locator('#cockpitDialog [data-quick="r8q1"]').click()
    p11.locator('#sheetback.open').wait_for(state='visible')
    if not p11.locator('#sheetFields details.quick-update-details').evaluate('d => d.open'):
        p11.locator('#sheetFields details.quick-update-details summary').click()
    p11.locator('#sheetFields [name="nextReset"]').fill('')
    p11.locator('#sheetSave').click()
    p11.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p11.wait_for_timeout(120)
    expect(p11.locator('#cockpitDialog [data-q-bal="r8q1"]')).to_contain_text('Last saved: 80% Left · 20% used')
    expect(p11.locator('#cockpitDialog .quota-reading')).to_contain_text('Reading time unknown')
    close_dialog(p11)
    # D01: Typing incomplete numeric text (badInput=true) in Full Quota used field must show #sheetError and preserve 20%.
    p11.locator('[data-tab="quotas"]').first.click()
    p11.locator('[data-quota-list="list"]').click()
    p11.locator('article[data-quota-id="r8q1"] details.mini-details summary').click()
    p11.locator('article[data-quota-id="r8q1"] [data-edit="quota"]').click()
    p11.locator('#sheetback.open').wait_for(state='visible')
    used_input = p11.locator('#sheetFields [name="used"]')
    used_input.click()
    used_input.press('Control+A')
    used_input.press_sequentially('1e')
    assert used_input.evaluate('el => el.validity.badInput') is True, 'Expected badInput=true on 1e'
    p11.locator('#sheetSave').click()
    expect(p11.locator('#sheetError')).to_be_visible()
    assert json.loads(storage(p11))['quotas'][0]['used'] == '20', 'D01 badInput wiped saved used value'
    p11.locator('#sheetCancel').click()
    p11.locator('#sheetback').wait_for(state='hidden')
    # D03: Pending Duplicate while lock held is cancelled when Full edit opens on same tab.
    before_dup = len(json.loads(storage(p11))['quotas'])
    p11.evaluate("""() => {
        window.__lockReadyR8 = new Promise(r => {
            window.__releaseLockR8 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLockR8 = done; r(true); }));
        });
    }""")
    p11.evaluate('() => window.__lockReadyR8')
    p11.locator('article[data-quota-id="r8q1"] [data-copy="r8q1"]').click()
    p11.locator('article[data-quota-id="r8q1"] [data-edit="quota"]').click()
    p11.locator('#sheetback.open').wait_for(state='visible')
    p11.evaluate('() => window.__releaseLockR8 && window.__releaseLockR8()')
    p11.wait_for_timeout(120)
    assert len(json.loads(storage(p11))['quotas']) == before_dup, 'D03 pending Duplicate committed after Full edit opened'
    p11.locator('#sheetCancel').click()
    p11.locator('#sheetback').wait_for(state='hidden')
    # D08 + D09: Dates disambiguates identical-plan renewals (Account 1 / Account 2) and updates upcoming/past counts on live tick.
    p11.locator('[data-tab="deadlines"]').first.click()
    p11.locator('[data-date-mode="all"]').click()
    dates_text = p11.locator('#datesEventList').inner_text()
    assert 'Account 1' in dates_text and 'Account 2' in dates_text, f'D08 identical-plan renewals not disambiguated: {dates_text}'
    expect(p11.locator('#datesSummary')).to_contain_text('5 upcoming · 0 past timestamps')
    expect(p11.locator('#datesEventList')).to_contain_text('Soon Target')
    p11.clock.fast_forward(6 * 60 * 1000)
    expect(p11.locator('#datesSummary')).to_contain_text('4 upcoming · 1 past timestamps')
    assert 'Soon Target' not in p11.locator('#datesEventList').inner_text()
    expect(p11.locator('#datesMoreBtns')).to_contain_text('Past · 1')
    assert not e11, e11
    ctx11.close()

    # Round-9 regressions (F01-F08): Paste 1000%/-5%/99.999%/10:75/garbage, nested resetToggle overlay ownership,
    # Provider Pin focus return, same plan+model+window scope disambiguation, Dates cached status live tick,
    # no-lock Provider Update keeps sheet open, and prototype-safe status:"constructor".
    ctx12 = browser.new_context(viewport={'width': width, 'height': height})
    p12 = ctx12.new_page()
    e12, d12 = [], []
    p12.on('pageerror', lambda err: e12.append(str(err)))
    p12.on('dialog', lambda dlg: (d12.append((dlg.type, dlg.message)), dlg.accept()))
    p12.clock.install(time=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc))  # 12:00 Dhaka
    p12.goto(origin, wait_until='networkidle')
    r9_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.3', 'updated': '2026-12-12 12:00', 'revision': 1},
        'subs': [
            {'id': 'r9s1', 'provider': 'Claude', 'plan': 'Claude Pro', 'emails': 'a@example.test', 'status': 'keep',
             'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': '',
             'fullResets': [{'id': 'fr1', 'kind': 'full', 'expires': '2026-12-20 12:00', 'status': 'unused'}]},
            {'id': 'r9s2', 'provider': 'ChatGPT', 'plan': 'ChatGPT Plus', 'emails': 'b@example.test', 'status': 'constructor',
             'renewDay': '20', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''},
        ],
        'quotas': [
            {'id': 'r9q1', 'subId': 'r9s1', 'model': 'Pro Pool', 'scope': 'API', 'window': 'weekly',
             'used': '20', 'nextReset': '2026-12-18 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
            {'id': 'r9q2', 'subId': 'r9s1', 'model': 'Pro Pool', 'scope': 'Web', 'window': 'weekly',
             'used': '20', 'nextReset': '2026-12-18 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
            {'id': 'r9q3', 'subId': 'r9s2', 'model': 'Codex Weekly', 'scope': 'Main', 'window': 'weekly',
             'used': '10', 'nextReset': '2026-12-18 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
        ],
        'milestones': []
    }
    p12.evaluate('(raw) => { localStorage.setItem("ai-quota-control-center-v1", raw); localStorage.setItem("si-public-resets-v1", JSON.stringify({fetchedAt: Date.UTC(2026,11,12,6,0), rows: []})); }', json.dumps(r9_seed))
    p12.reload(wait_until='networkidle')
    # F08: legacy status:"constructor" renders "Unknown" (never native function Object) with hx-old tone.
    p12.locator('[data-tab="subscriptions"]').first.click()
    plan_tile = p12.locator('[data-open-plan="r9s2"]')
    expect(plan_tile).to_contain_text('Unknown')
    assert 'function Object' not in plan_tile.inner_text(), plan_tile.inner_text()
    assert plan_tile.locator('.hx-chip.hx-old').count() == 1, 'F08 unknown legacy status must have hx-old tone'
    # F06: Dates tab live tick transitions announcement status to "· cached" after 5 minutes.
    p12.locator('[data-tab="deadlines"]').first.click()
    p12.locator('[data-public-resets-box] summary').click()
    assert '· cached' not in p12.locator('[data-public-reset-status]').inner_text()
    p12.clock.fast_forward(6 * 60 * 1000)
    expect(p12.locator('[data-public-reset-status]')).to_contain_text('· cached')
    # F04: Home -> Provider sheet -> Pin restores focus into #appview (never BODY).
    p12.locator('[data-tab="overview"]').first.click()
    open_provider(p12, 'r9s1')
    # F05: Provider sheet disambiguates same plan+model+window pools by scope (visible + aria-label).
    expect(p12.locator('#cockpitDialog')).to_contain_text('Pro Pool · API')
    expect(p12.locator('#cockpitDialog')).to_contain_text('Pro Pool · Web')
    assert p12.locator('#cockpitDialog [data-quick="r9q1"]').get_attribute('aria-label') == 'Update Pro Pool · API'
    assert p12.locator('#cockpitDialog [data-quick="r9q2"]').get_attribute('aria-label') == 'Update Pro Pool · Web'
    p12.locator('#cockpitDialog [data-pin-provider="r9s1"]').click()
    p12.locator('#cockpitDialog').wait_for(state='hidden')
    assert p12.evaluate('document.activeElement && document.activeElement !== document.body && !!document.activeElement.closest("#appview")'), 'F04 Pin dropped focus to BODY'
    # F03: Pending Mark used while lock held must NOT hijack a newly opened ChatGPT sheet.
    p12.evaluate("""() => {
        window.__lockReadyR9 = new Promise(r => {
            window.__releaseLockR9 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLockR9 = done; r(true); }));
        });
    }""")
    p12.evaluate('() => window.__lockReadyR9')
    open_provider(p12, 'r9s1')
    p12.locator('#cockpitDialog [data-reset-toggle="r9s1"]').click()
    p12.locator('#cockpitDialog').wait_for(state='hidden')
    open_provider(p12, 'r9s2')
    p12.evaluate('() => window.__releaseLockR9 && window.__releaseLockR9()')
    p12.wait_for_timeout(120)
    expect(p12.locator('#cockpitDialogTitle')).to_have_text('ChatGPT')
    assert json.loads(storage(p12))['subs'][0]['fullResets'][0]['status'] == 'unused', 'F03 stale Mark used committed after new sheet opened'
    close_dialog(p12)
    # F01 + F02 + F05: Paste Usage rejects 1000%/-5%, preserves 99.999%, rejects 10:75 & trailing garbage, and shows scope in target picker.
    p12.locator('[data-tab="quotas"]').first.click()
    p12.locator('.usage-paste summary').click()
    p12.locator('#usagePaste').fill('Codex weekly limit 1000% used')
    p12.locator('[data-usage-action="preview"]').click()
    expect(p12.locator('#usagePanel .notice.warn')).to_contain_text('No usage lines recognised')
    p12.locator('#usagePaste').fill('Claude weekly limit 99.999% used resets 2027-01-05 10:75')
    p12.locator('[data-usage-action="preview"]').click()
    expect(p12.locator('#usagePanel')).to_contain_text('used 99.999%')
    expect(p12.locator('#usagePanel')).to_contain_text('Reset time not understood')
    opts_text = p12.locator('#usageRow0').inner_text()
    assert 'API' in opts_text and 'Web' in opts_text, f'F05 Paste target picker missing scope: {opts_text}'
    p12.locator('#usageRow0').select_option('r9q1')
    p12.locator('[data-usage-action="confirm"]').click()
    p12.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p12.wait_for_timeout(120)
    saved_r9q1 = next(q for q in json.loads(storage(p12))['quotas'] if q['id'] == 'r9q1')
    assert saved_r9q1['used'] == '99.999', saved_r9q1
    assert saved_r9q1['nextReset'] == '2026-12-18 12:00', saved_r9q1
    assert not e12, e12
    ctx12.close()

    # F07: Without Web Locks, clicking Update in Provider sheet shows alert and keeps the Provider sheet open.
    ctx13 = browser.new_context(viewport={'width': width, 'height': height})
    ctx13.add_init_script("Object.defineProperty(navigator, 'locks', {value: undefined, configurable: true});")
    p13 = ctx13.new_page()
    d13, e13 = [], []
    p13.on('pageerror', lambda err: e13.append(str(err)))
    p13.on('dialog', lambda dlg: (d13.append((dlg.type, dlg.message)), dlg.accept()))
    p13.goto(origin, wait_until='networkidle')
    p13.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r9_seed))
    p13.reload(wait_until='networkidle')
    open_provider(p13, 'r9s1')
    p13.locator('#cockpitDialog [data-quick="r9q1"]').click()
    p13.wait_for_timeout(80)
    assert any('Web Locks' in m for _, m in d13), d13
    expect(p13.locator('#cockpitDialog')).to_be_visible()
    assert not e13, e13
    ctx13.close()

    # Round-10 regressions (D02-D05, D08-D10): padded/whitespace used in Quick Update, abandoned filePicker launch,
    # Paste confirm cancelled on detailed-list switch, mixed fresh/stale Full reset Blocked: Unknown, Home same-scope
    # duplicate ordinals, Dates offline focus preservation on Original source link, and >=44px .form-select controls.
    ctx14 = browser.new_context(viewport={'width': width, 'height': height})
    p14 = ctx14.new_page()
    d14, e14 = [], []
    p14.on('pageerror', lambda err: e14.append(str(err)))
    p14.on('dialog', lambda dlg: (d14.append((dlg.type, dlg.message)), dlg.accept()))
    p14.clock.install(time=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc))  # 12:00 Dhaka
    p14.goto(origin, wait_until='networkidle')
    r10_seed = {
        'meta': {'snapshot': 'synthetic', 'version': '3.6.3', 'updated': '2026-12-12 12:00', 'revision': 1},
        'subs': [
            {'id': 'r10s1', 'provider': 'Claude', 'plan': 'Claude Pro', 'emails': 'u@example.test', 'status': 'keep',
             'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': '',
             'fullResets': [{'id': 'r10fr1', 'kind': 'full', 'expires': '2026-12-20 12:00', 'status': 'unused'}]},
        ],
        'quotas': [
            {'id': 'r10q1', 'subId': 'r10s1', 'model': 'Identical', 'scope': 'Workspace', 'window': 'weekly',
             'used': ' 40 ', 'nextReset': '2026-12-18 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
            {'id': 'r10q2', 'subId': 'r10s1', 'model': 'Identical', 'scope': 'Workspace', 'window': 'weekly',
             'used': '   ', 'nextReset': '2026-12-18 12:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-12T05:30:00.000Z'}},
            {'id': 'r10q3', 'subId': 'r10s1', 'model': 'Session 5h', 'scope': 'Main', 'window': '5h',
             'used': '98', 'nextReset': '2026-12-12 15:00', 'behavior': 'manual', 'cycleHours': '',
             'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': '2026-12-11T23:00:00.000Z'}},
        ],
        'milestones': []
    }
    p14.evaluate('(raw) => { localStorage.setItem("ai-quota-control-center-v1", raw); localStorage.setItem("si-public-resets-v1", JSON.stringify({fetchedAt: Date.UTC(2026,11,12,6,0), rows: [{provider:"Codex",type:"Full",scope:"All",verification:"Official",announced:"2026-12-12T05:00:00.000Z",expiry:"",source:"https://example.com/reset"}]})); }', json.dumps(r10_seed))
    p14.reload(wait_until='networkidle')
    # D08: Home disambiguates same model+window+scope with Workspace #1 / Workspace #2.
    home_txt = p14.locator('#homeProviderList').inner_text()
    assert 'Workspace #1' in home_txt and 'Workspace #2' in home_txt, f'D08 Home missing same-scope ordinals: {home_txt}'
    # D05: Fresh weekly 40% + stale 5h 98% must show Blocked: Unknown (not No).
    open_provider(p14, 'r10s1')
    expect(p14.locator('#cockpitDialog [data-reset-value]')).to_contain_text('Blocked (≥90% used): Unknown')
    # D02a: Whitespace-only used ("   ") opens with blank Remaining & blank Used (never 100).
    p14.locator('#cockpitDialog [data-quick="r10q2"]').click()
    p14.locator('#sheetback.open').wait_for(state='visible')
    assert p14.locator('#sheetFields [name="remaining"]').input_value() == '', 'D02 whitespace used showed non-blank Remaining'
    assert p14.locator('#sheetFields [name="used"]').input_value() == '', 'D02 whitespace used showed non-blank Used'
    p14.locator('#sheetCancel').click()
    p14.locator('#sheetback').wait_for(state='hidden')
    # D02b: Padded legacy used (" 40 ") date-only Quick Update preserves 40% (never wipes to "").
    open_provider(p14, 'r10s1')
    p14.locator('#cockpitDialog [data-quick="r10q1"]').click()
    p14.locator('#sheetback.open').wait_for(state='visible')
    assert p14.locator('#sheetFields [name="used"]').input_value() == '40', 'D02 padded used did not canonicalize to 40'
    if not p14.locator('#sheetFields details.quick-update-details').evaluate('d => d.open'):
        p14.locator('#sheetFields details.quick-update-details summary').click()
    p14.locator('#sheetFields [name="nextReset"]').fill('2026-12-19 12:00')
    p14.locator('#sheetSave').click()
    p14.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p14.wait_for_timeout(120)
    q1_after = next(q for q in json.loads(storage(p14))['quotas'] if q['id'] == 'r10q1')
    assert str(q1_after['used']).strip() == '40', f'D02 date-only Quick Update wiped used: {q1_after}'
    close_dialog(p14)
    # D04 + D10: Paste confirm cancelled when switching to Open detailed list; detailed .form-select >= 44px.
    p14.locator('[data-tab="quotas"]').first.click()
    p14.locator('.usage-paste summary').click()
    p14.locator('#usagePaste').fill('Claude current session 37% used')
    p14.locator('[data-usage-action="preview"]').click()
    p14.evaluate("""() => {
        window.__lockReadyR10 = new Promise(r => {
            window.__releaseLockR10 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLockR10 = done; r(true); }));
        });
    }""")
    p14.evaluate('() => window.__lockReadyR10')
    p14.locator('[data-usage-action="confirm"]').click()
    p14.locator('[data-quota-list="list"]').click()
    p14.evaluate('() => window.__releaseLockR10 && window.__releaseLockR10()')
    p14.wait_for_timeout(120)
    q3_after = next(q for q in json.loads(storage(p14))['quotas'] if q['id'] == 'r10q3')
    assert str(q3_after['used']) == '98', f'D04 Paste confirm wrote after switching to detailed list: {q3_after}'
    for sel_id in ('#providerFilter', '#sortFilter'):
        box = p14.locator(sel_id).bounding_box()
        assert box and box['height'] >= 43.5, f'D10 {sel_id} height < 44px: {box}'
    # D09: Dates offline/online event keeps keyboard focus on cached Original source link.
    p14.locator('[data-tab="deadlines"]').first.click()
    p14.locator('[data-public-resets-box] summary').click()
    src_link = p14.locator('[data-public-reset-list] a').first
    src_link.focus()
    p14.evaluate("() => window.dispatchEvent(new Event('offline'))")
    assert p14.evaluate('document.activeElement && document.activeElement.tagName === "A" && document.activeElement.getAttribute("href") === "https://example.com/reset"'), 'D09 offline event lost focus on Original source link'
    # D03: Abandoned Backup picker (Backup -> Home -> Backup) ignores stale file change without reading or confirming.
    p14.locator('[data-tab="backup"]').first.click()
    before_d03 = storage(p14)
    d14.clear()
    p14.evaluate('() => { const fp = document.querySelector("#filePicker"); fp.__origClick = fp.click; fp.click = () => {}; }')
    p14.locator('#appview [data-action="import"]').click()
    p14.locator('[data-tab="overview"]').first.click()
    p14.locator('[data-tab="backup"]').first.click()
    p14.locator('#filePicker').set_input_files({'name': 'stale.json', 'mimeType': 'application/json', 'buffer': json.dumps({'meta': {}, 'subs': [], 'quotas': [], 'milestones': []}).encode('utf-8')})
    p14.wait_for_timeout(120)
    assert storage(p14) == before_d03 and not d14, f'D03 stale picker result was not ignored: {d14}'
    # F04: Malformed provider:{"toString":1} with duet:{} shows safe alert without uncaught TypeError.
    d14.clear()
    p14.locator('#pasteJSON').fill('{"meta":{},"subs":[{"id":"bad1","provider":{"toString":1},"plan":"P","duet":{}}],"quotas":[],"milestones":[]}')
    p14.locator('[data-action="pasteImport"]').click()
    p14.wait_for_timeout(80)
    assert any('Import stopped' in m or 'Invalid JSON dataset' in m for _, m in d14), f'F04 missing safe alert: {d14}'
    assert storage(p14) == before_d03
    # F07: Detailed Quotas list disambiguates duplicate model+window pools (visible + aria-label).
    p14.locator('[data-tab="quotas"]').first.click()
    p14.locator('[data-quota-list="list"]').click()
    expect(p14.locator('#quotaList')).to_contain_text('Identical · Workspace #1')
    expect(p14.locator('#quotaList')).to_contain_text('Identical · Workspace #2')
    assert p14.locator('article[data-quota-id="r10q1"] [data-quick="r10q1"]').get_attribute('aria-label') == 'Quick update Identical · Workspace #1'
    assert p14.locator('article[data-quota-id="r10q2"] [data-quick="r10q2"]').get_attribute('aria-label') == 'Quick update Identical · Workspace #2'
    # F06 + F08: Cancelled plan linked history shows Usage unknown for "   " and Edit plan save keeps #cancelledPlans open & focus visible.
    r10_cancel = deepcopy(json.loads(storage(p14)))
    r10_cancel['subs'][0]['status'] = 'cancelled'
    p14.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', json.dumps(r10_cancel))
    p14.reload(wait_until='networkidle')
    p14.locator('[data-tab="subscriptions"]').first.click()
    p14.locator('#cancelledPlans summary').click()
    p14.locator('#cancelledPlans [data-open-plan="r10s1"]').click()
    expect(p14.locator('#cockpitDialog')).to_contain_text('Usage unknown')
    assert '  % used' not in p14.locator('#cockpitDialog').inner_text()
    p14.locator('#cockpitDialog [data-edit="sub"]').click()
    p14.locator('#sheetFields [name="memo"]').fill('Updated note')
    p14.locator('#sheetSave').click()
    p14.evaluate("() => navigator.locks.request('ai-quota-control-center-v1-write', () => true)")
    p14.wait_for_timeout(120)
    assert p14.locator('#cancelledPlans').evaluate('el => el.open') is True, 'F08 #cancelledPlans collapsed after edit save'
    assert p14.evaluate('document.activeElement && document.activeElement !== document.body && !document.activeElement.closest("details:not([open])")'), 'F08 focus hidden inside closed details or body'
    assert not e14, e14
    ctx14.close()

    assert not errors and not e2 and not e3 and not e4 and not e5 and not e6 and not e8 and not e9 and not e11 and not e12 and not e13 and not e14, (errors, e2, e3, e4, e5, e6, e8, e9, e11, e12, e13, e14)
    print(f'PASS v363-hardening {width}x{height}: F01-F09 (final) + D02-D12 (R10) + F01-F08 (R9) + D01-D12 (R8) / R1-R8 guards')


def run_sw_upgrade_smoke(browser):
    """D20 (M8/R4): exact baseline commit b9210e6b4a83d2716704ebffac91f1a5b18660f2 (v3.6.2) -> exact candidate dist/ (v3.6.3) SW upgrade + offline reload."""
    import shutil, subprocess, tempfile
    BASELINE_SHA = 'b9210e6b4a83d2716704ebffac91f1a5b18660f2'
    ASSETS = ('index.html', 'sw.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png')
    dist = ROOT / 'dist'
    stage = Path(tempfile.mkdtemp(prefix='ai-quota-sw-upgrade-'))
    try:
        # Extract exact baseline v3.6.2 package from Git baseline commit.
        for f in ASSETS:
            raw = subprocess.check_output(['git', 'show', f'{BASELINE_SHA}:{f}'], cwd=ROOT)
            (stage / f).write_bytes(raw)
        with serve(stage) as origin:
            ctx = browser.new_context(viewport={'width': 390, 'height': 844})
            page = ctx.new_page()
            errs = []
            page.on('pageerror', lambda err: errs.append(str(err)))
            page.goto(origin, wait_until='networkidle')
            assert page.locator('#versionChip').inner_text().strip() == 'v3.6.2', page.locator('#versionChip').inner_text()
            # Populate user data under exact baseline v3.6.2 app and register exact baseline v3.6.2 SW.
            populated = json.dumps({
                'meta': {'snapshot': 'synthetic', 'version': '3.6.2', 'updated': '2026-12-12 15:00', 'revision': 12},
                'subs': [{'id': 'up1', 'provider': 'Claude', 'plan': 'Upgrade Test Plan', 'emails': 'u@example.test',
                          'status': 'keep', 'renewDay': '10', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''}],
                'quotas': [{'id': 'uq1', 'subId': 'up1', 'model': 'Upgrade Pool', 'scope': 'all', 'window': 'weekly',
                            'used': '33', 'nextReset': '2026-12-20 12:00', 'behavior': 'manual', 'cycleHours': '',
                            'project': False, 'verified': False, 'note': '', 'usageReading': {'source': 'manual', 'recordedAt': RECENT}}],
                'milestones': []
            })
            page.evaluate('(raw) => localStorage.setItem("ai-quota-control-center-v1", raw)', populated)
            page.reload(wait_until='networkidle')
            assert 'Upgrade Test Plan' in page.locator('#appview').inner_text()
            assert page.evaluate("""async () => {
                await navigator.serviceWorker.register('./sw.js', {updateViaCache: 'none'});
                await navigator.serviceWorker.ready;
                const keys = await caches.keys();
                return keys.includes('ai-quota-shell-v3-6-2');
            }"""), 'exact baseline v3.6.2 SW did not install'
            # Swap ALL 5 assets to exact built candidate dist/ package (fresh bytes/mtime) and trigger SW update.
            for f in ASSETS:
                (stage / f).write_bytes((dist / f).read_bytes())
            upgraded = page.evaluate("""async () => {
                const reg = await navigator.serviceWorker.getRegistration();
                await reg.update();
                for (let i = 0; i < 60; i++) {
                    const keys = await caches.keys();
                    if (keys.includes('ai-quota-shell-v3-8-0') && !keys.includes('ai-quota-shell-v3-6-2') && reg.active && navigator.serviceWorker.controller === reg.active) {
                        const c = await caches.open('ai-quota-shell-v3-8-0');
                        const cachedUrls = (await c.keys()).map(r => new URL(r.url).pathname);
                        return {keys, cachedUrls};
                    }
                    await new Promise(r => setTimeout(r, 100));
                }
                return {keys: await caches.keys(), cachedUrls: [], state: reg.installing?.state || reg.waiting?.state || reg.active?.state};
            }""")
            assert 'ai-quota-shell-v3-8-0' in upgraded['keys'] and 'ai-quota-shell-v3-6-2' not in upgraded['keys'], upgraded
            assert '/index.html' not in upgraded['cachedUrls'] and '/' in upgraded['cachedUrls'], f'duplicate HTML precache alias: {upgraded}'
            # Reload online to pick up candidate v3.8.0 HTML, verify version + byte-identical localStorage, then reload offline.
            page.reload(wait_until='networkidle')
            assert page.locator('#versionChip').inner_text().strip() == 'v3.8.0', page.locator('#versionChip').inner_text()
            assert storage(page) == populated, 'SW upgrade mutated stored data'
            ctx.set_offline(True)
            page.reload(wait_until='domcontentloaded')
            assert page.locator('#versionChip').inner_text().strip() == 'v3.8.0'
            assert 'Upgrade Test Plan' in page.locator('#appview').inner_text()
            assert storage(page) == populated
            page.goto(origin + 'index.html', wait_until='domcontentloaded')
            assert page.locator('#versionChip').inner_text().strip() == 'v3.8.0'
            assert 'Upgrade Test Plan' in page.locator('#appview').inner_text()
            assert not errs, errs
            ctx.close()
        print('PASS D20 exact baseline SW upgrade: b9210e6b (v3.6.2) -> candidate dist/ (v3.8.0) activated, old cache purged, single canonical ./ precache, data preserved offline')
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def run_v370_ux(browser, origin, width, height):
    """v3.7.0 mobile UX + Codex audit D01-D11 regression pack."""
    seed = {
        'meta': {'snapshot': 'v370-ux', 'version': '3.7.0', 'updated': '2026-12-30T10:00:00.000Z'},
        'subs': [
            {'id': 'u1', 'provider': 'Claude', 'plan': 'Claude Pro', 'emails': 'acct1@example.com', 'status': 'keep', 'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''},
        ],
        'quotas': [
            {'id': 'uq1', 'subId': 'u1', 'model': 'Shared Pool', 'scope': 'API', 'window': '5h', 'cycleHours': '', 'used': '20', 'nextReset': '2026-12-30 16:02', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:50:00.000Z', 'source': 'manual'}},
            {'id': 'uq2', 'subId': 'u1', 'model': 'Shared Pool', 'scope': 'Web', 'window': '5h', 'cycleHours': '', 'used': '30', 'nextReset': '2026-12-30 17:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:50:00.000Z', 'source': 'manual'}},
            {'id': 'uq3', 'subId': 'u1', 'model': 'Blank Pool', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '', 'nextReset': '2026-12-31', 'behavior': 'manual', 'project': False, 'verified': False, 'note': ''},
        ],
        'milestones': [],
    }
    ctx = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True)
    p = ctx.new_page()
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.clock.install(time='2026-12-30T10:00:00.000Z')  # 16:00 Dhaka
    p.goto(origin)
    p.evaluate('(d) => localStorage.setItem("ai-quota-control-center-v1", JSON.stringify(d))', seed)
    p.reload(wait_until='networkidle')
    # D08: Duplicate same-plan/model/window pools on Home Use-first have distinct visible text, Update aria-label, and Quick title.
    uf_btns = p.locator('#homeUseFirst .use-first-quick')
    expect(uf_btns).to_have_count(2)
    a0 = uf_btns.nth(0).get_attribute('aria-label')
    a1 = uf_btns.nth(1).get_attribute('aria-label')
    assert a0 != a1 and 'API' in a0 and 'Web' in a1 and '5-hour' in a0, (a0, a1)
    # D01 + D03 + D04 + D05 + D09 + D10 on direct Home 1-tap Update
    uf_btns.nth(0).click()
    expect(p.locator('#sheetback.open')).to_be_visible()
    assert 'API' in p.locator('#sheetTitle').inner_text(), p.locator('#sheetTitle').inner_text()
    # D09 (AX exact label match — proves chip text is not concatenated into textbox accessible name)
    expect(p.get_by_label('Next reset · Dhaka date or date and time', exact=True)).to_have_id('f-nextReset')
    # D10: Historical Dhaka DST wall-clock 1:1 sync
    p.locator('#f-nextReset').fill('2009-07-01 12:00')
    expect(p.locator('[data-date-picker-for="nextReset"]')).to_have_value('2009-07-01T12:00')
    # D04: Text clear clears picker; picker clear clears text; badInput on picker preserves text
    p.locator('#f-nextReset').fill('')
    expect(p.locator('[data-date-picker-for="nextReset"]')).to_have_value('')
    p.locator('[data-date-picker-for="nextReset"]').fill('2026-12-30T19:00')
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-30 19:00')
    p.locator('[data-date-picker-for="nextReset"]').focus()
    p.keyboard.press('Backspace')
    p.locator('[data-date-picker-for="nextReset"]').dispatch_event('change')
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-30 19:00')
    p.locator('[data-date-picker-for="nextReset"]').fill('')
    expect(p.locator('#f-nextReset')).to_have_value('')
    # D03: Invalid Resets-in rejected without clearing draft or pageerror
    p.locator('[data-rel-h="nextReset"]').fill('1')
    p.locator('[data-rel-m="nextReset"]').fill('60')
    p.locator('[data-apply-rel="nextReset"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    expect(p.locator('[data-rel-m="nextReset"]')).to_have_value('60')
    p.locator('[data-rel-h="nextReset"]').fill('1e20')
    p.locator('[data-rel-m="nextReset"]').fill('0')
    p.locator('[data-apply-rel="nextReset"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    assert not errs, errs
    # D01: Blank cycleHours 5h Just reset -> +5h (21:00 Dhaka), NOT 16:00
    p.locator('[data-quick-just-reset="true"]').click()
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-30 21:00')
    expect(p.locator('#sheetFields [name="used"]')).to_have_value('0')
    p.locator('#sheetCancel').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    # D02: Queued date-only Save where reset passes while Web Lock is held invalidates stale usageReading
    uf_btns.nth(0).click()
    p.locator('[data-date-nudge="24"]').click()
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-31 16:02')
    p.evaluate("""() => {
        window.__lockReadyV370 = new Promise(r => {
            window.__releaseLockV370 = null;
            navigator.locks.request('ai-quota-control-center-v1-write', () => new Promise(done => { window.__releaseLockV370 = done; r(true); }));
        });
    }""")
    p.evaluate('() => window.__lockReadyV370')
    p.locator('#sheetSave').click()
    p.clock.run_for(300000)  # advance to 16:05 Dhaka (past 16:02)
    p.evaluate('() => window.__releaseLockV370 && window.__releaseLockV370()')
    expect(p.locator('#sheetback')).not_to_be_visible()
    saved_q1 = next(q for q in json.loads(storage(p))['quotas'] if q['id'] == 'uq1')
    assert 'usageReading' not in saved_q1, f'D02 stale usageReading survived lock-time expiry: {saved_q1}'
    # R2 D01 + D05 + D06: Date-only keeps picker blank (no T09:00); blank Remaining -10% rejected; date-only +1h rejected
    p.locator('[data-tab="quotas"]').first.click()
    p.locator('[data-quota-list="list"]').click()
    p.locator('[data-quick="uq3"]').click()
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-31')
    expect(p.locator('[data-date-picker-for="nextReset"]')).to_have_value('')
    p.locator('[data-quick-rem-nudge="-10"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    expect(p.locator('#sheetFields [name="remaining"]')).to_have_value('')
    p.locator('[data-quick-rem="75"]').click()
    p.locator('[data-quick-rem-nudge="-10"]').click()
    expect(p.locator('#sheetFields [name="remaining"]')).to_have_value('65')
    p.locator('[data-date-nudge="1"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-31')
    p.locator('#f-nextReset').fill('not-a-date')
    p.locator('[data-date-nudge="24"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    expect(p.locator('#f-nextReset')).to_have_value('not-a-date')
    p.locator('#sheetCancel').click()
    # R2 D02 + D03 + D04: Custom blank-cycle Just reset rejected; blank vs literal "Pool 1" collision avoided (no Pool 0); mixed window aria-labels distinct
    seed2 = {
        'meta': {'snapshot': 'v370-r2', 'version': '3.7.0', 'updated': '2026-12-30T10:00:00.000Z'},
        'subs': [{'id': 'c1', 'provider': 'Claude', 'plan': 'Claude Pro', 'emails': 'acct1@example.com', 'status': 'keep', 'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''}],
        'quotas': [
            {'id': 'cq1', 'subId': 'c1', 'model': 'Alpha', 'scope': '', 'window': 'custom', 'cycleHours': '', 'used': '10', 'nextReset': '2026-12-30 18:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:50:00.000Z', 'source': 'manual'}},
            {'id': 'cq2', 'subId': 'c1', 'model': 'Alpha', 'scope': 'Pool 1', 'window': 'custom', 'cycleHours': '', 'used': '20', 'nextReset': '2026-12-30 19:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:50:00.000Z', 'source': 'manual'}},
            {'id': 'cq3', 'subId': 'c1', 'model': 'Alpha', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '30', 'nextReset': '2026-12-31 19:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:50:00.000Z', 'source': 'manual'}},
        ],
        'milestones': [],
    }
    p.evaluate('(d) => localStorage.setItem("ai-quota-control-center-v1", JSON.stringify(d))', seed2)
    p.reload(wait_until='networkidle')
    r2_btns = p.locator('#homeUseFirst .use-first-quick')
    expect(r2_btns).to_have_count(3)
    names = [r2_btns.nth(i).get_attribute('aria-label') for i in range(3)]
    assert len(set(names)) == 3 and 'Custom' in names[0] and 'Weekly' in names[2], names
    r2_btns.nth(0).click()
    assert 'Pool 0' not in p.locator('#sheetTitle').inner_text(), p.locator('#sheetTitle').inner_text()
    p.locator('[data-quick-just-reset="true"]').click()
    expect(p.locator('#sheetError')).to_be_visible()
    expect(p.locator('#f-nextReset')).to_have_value('2026-12-30 18:00')
    p.locator('#sheetCancel').click()
    # D07: Paste text jump while an existing Paste preview is open keeps focus inside #usagePanel (not BODY)
    p.locator('[data-tab="quotas"]').first.click()
    p.locator('.usage-paste summary').click()
    p.locator('#usagePaste').fill('Claude current session 37% used')
    p.locator('[data-usage-action="preview"]').click()
    expect(p.locator('#usagePanel .usage-preview')).to_be_visible()
    p.locator('[data-tab="overview"]').first.click()
    p.locator('#homeUseFirst .use-first-quick').first.click()
    p.locator('[data-jump-paste="true"]').click()
    expect(p.locator('#usagePanel .usage-preview')).to_be_visible()
    assert p.evaluate('() => document.activeElement && document.activeElement !== document.body && !!document.activeElement.closest("#usagePanel")'), 'D07 Paste jump dropped focus to BODY'
    # v3.7.1: expiring-soon stale prompt, Still same % confirm (no input focus), Check-before-starting Update, compact duplicate Next weekly, 2-col custom grid, ended card & Save toast
    seed3 = {
        'meta': {'snapshot': 'v371-ux', 'version': '3.7.1', 'updated': '2026-12-30T10:00:00.000Z'},
        'subs': [
            {'id': 's1', 'provider': 'Claude', 'plan': 'Claude Pro', 'emails': 'a@example.com', 'status': 'keep', 'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''},
            {'id': 's2', 'provider': 'ChatGPT', 'plan': 'ChatGPT Trial', 'emails': 'b@example.com', 'status': 'keep', 'renewDay': '15', 'cancelDate': '', 'endDate': '2026-12-31 16:00', 'endDateVerified': True, 'credit': '', 'memo': ''},
            {'id': 's3', 'provider': 'Antigravity', 'plan': 'AG Pro', 'emails': 'c@example.com', 'status': 'keep', 'renewDay': '15', 'cancelDate': '', 'endDate': '', 'credit': '', 'memo': ''},
            {'id': 's4', 'provider': 'OldPlan', 'plan': 'Ended Plan', 'emails': 'd@example.com', 'status': 'cancelled', 'renewDay': '', 'cancelDate': '', 'endDate': '2026-12-01', 'endDateVerified': True, 'credit': '', 'memo': ''},
        ],
        'quotas': [
            {'id': 'q1', 'subId': 's1', 'model': 'General', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '16', 'nextReset': '2027-01-05 09:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-30T09:55:00.000Z', 'source': 'manual'}},
            {'id': 'q1p', 'subId': 's1', 'model': 'General', 'scope': '', 'window': '5h', 'cycleHours': '', 'used': '24', 'nextReset': '2026-12-30 12:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-28T09:00:00.000Z', 'source': 'manual'}},
            {'id': 'q2', 'subId': 's2', 'model': 'Weekly', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '14', 'nextReset': '2027-01-06 09:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-28T09:00:00.000Z', 'source': 'manual'}},
            {'id': 'q3a', 'subId': 's3', 'model': 'Gemini', 'scope': '', 'window': 'custom', 'cycleHours': '', 'used': '0', 'nextReset': '', 'behavior': 'manual', 'project': False, 'verified': False, 'note': ''},
            {'id': 'q3b', 'subId': 's3', 'model': 'Claude', 'scope': '', 'window': 'custom', 'cycleHours': '', 'used': '3', 'nextReset': '', 'behavior': 'manual', 'project': False, 'verified': False, 'note': ''},
            {'id': 'q4', 'subId': 's4', 'model': 'Weekly', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '14', 'nextReset': '2026-11-30 09:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': ''},
        ],
        'milestones': [],
    }
    p.evaluate('(d) => localStorage.setItem("ai-quota-control-center-v1", JSON.stringify(d))', seed3)
    p.reload(wait_until='networkidle')
    expect(p.locator('#homeNextWeekly .weekly-next.is-compact')).to_be_visible()
    expect(p.locator('#homeProviderList .home-custom-grid')).to_have_count(1)
    expect(p.locator('#homeProviderList .home-account-card.is-ended')).to_have_count(1)
    expect(p.locator('.quota-start-check .quota-start-quick')).to_have_count(1)
    expect(p.locator('#homeUseFirst .use-first-stale-check')).to_contain_text('ChatGPT Trial')
    p.locator('#homeUseFirst .use-first-stale-check [data-quick="q2"]').click()
    expect(p.locator('#sheetback.open')).to_be_visible()
    assert p.evaluate('() => document.activeElement?.tagName') != 'INPUT', 'v3.7.1 Quick Update focused INPUT on touch device'
    # P1-04: scroll sheet down, cancel, reopen -> scrollTop must reset to 0
    p.evaluate('() => { const s = document.querySelector("#sheetback .sheet"); if (s) s.scrollTop = 300; }')
    p.locator('#sheetCancel').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    p.locator('#homeUseFirst .use-first-stale-check [data-quick="q2"]').click()
    expect(p.locator('#sheetback.open')).to_be_visible()
    assert p.evaluate('() => document.querySelector("#sheetback .sheet").scrollTop') == 0, 'P1-04 sheet scrollTop not reset on reopen'
    # P1-03: untouched stale pool Save must show generic "Changes saved", NOT "Saved · 86% left"
    p.locator('#sheetSave').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    expect(p.locator('#saveToast')).to_have_text('Changes saved')
    expect(p.locator('#homeUseFirst .use-first-stale-check')).to_have_count(1)
    # P1-02: Still 86% confirm -> tapping 50% chip resets aria-pressed="false", then tapping confirm again restores 86% & marks confirmed
    p.locator('#homeUseFirst .use-first-stale-check [data-quick="q2"]').click()
    p.locator('[data-quick-confirm-same="true"]').click()
    expect(p.locator('[data-quick-confirm-same="true"]')).to_have_attribute('aria-pressed', 'true')
    assert p.evaluate('() => document.activeElement?.tagName') != 'INPUT', 'v3.7.1 confirm-same focused INPUT'
    p.locator('[data-quick-rem="50"]').click()
    expect(p.locator('[data-quick-confirm-same="true"]')).to_have_attribute('aria-pressed', 'false')
    p.locator('[data-quick-confirm-same="true"]').click()
    expect(p.locator('[data-quick-confirm-same="true"]')).to_have_attribute('aria-pressed', 'true')
    expect(p.locator('#sheetFields [name="remaining"]')).to_have_value('86')
    p.locator('#sheetSave').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    expect(p.locator('#saveToast')).to_be_visible()
    expect(p.locator('#saveToast')).to_contain_text('Saved · 86% left')
    expect(p.locator('#homeUseFirst .use-first-row')).to_have_count(2)
    expect(p.locator('#homeUseFirst .use-first-stale-check')).to_have_count(0)
    # P1-01 + P2-07: Plans tab shows Access ends for s2, Access ended for s4 (in cancelledPlans), and live-transitions s2 from Access ends -> Access ended while keeping focus on s2
    p.locator('[data-tab="subscriptions"]').first.click()
    s2_tile = p.locator('.cockpit-plan-tile[data-open-plan="s2"]')
    expect(s2_tile).to_contain_text('Access ends 31 Dec 2026')
    expect(s2_tile).not_to_contain_text('Unknown renewal')
    p.locator('#cancelledPlans summary').click()
    expect(p.locator('.cockpit-plan-tile[data-open-plan="s4"]')).to_contain_text('Access ended')
    # R2 P1-01: open Plan details dialog live-transitions Access ends -> Access ended on tick
    s2_tile.click()
    expect(p.locator('#cockpitDialog[open] [data-plan-end-label]')).to_have_text('Access ends')
    p.clock.set_fixed_time('2026-12-31T10:05:00.000Z')  # 16:05 Dhaka, past s2 endDate 16:00
    p.clock.run_for(61000)
    expect(p.locator('#cockpitDialog[open] [data-plan-end-label]')).to_have_text('Access ended')
    expect(p.locator('#cockpitDialog[open] [data-plan-status]')).to_have_text('Access ended')
    p.locator('#cockpitDialog [data-close-cockpit]').click()
    expect(s2_tile).to_contain_text('Access ended')
    expect(s2_tile).to_be_focused()
    # R2 P1-02 + P1-03 + P2-01 + P2-02 + P2-04: passed reset + upcoming access end <=48h in stale strip, long unbroken account zero overflow, exact decimal preserve, passed-reset confirm shows "Changes saved"
    seed4 = {
        'meta': {'snapshot': 'v371-r2', 'version': '3.7.1', 'updated': '2026-12-30T10:00:00.000Z'},
        'subs': [
            {'id': 'r1', 'provider': 'Alpha', 'plan': 'Alpha Plan', 'emails': 'x' * 190 + '@example.com', 'status': 'keep', 'renewDay': '', 'cancelDate': '', 'endDate': '2027-01-01 08:00', 'endDateVerified': True, 'credit': '', 'memo': ''},
            {'id': 'r2', 'provider': 'Beta', 'plan': 'Beta Plan', 'emails': 'b@example.com', 'status': 'keep', 'renewDay': '', 'cancelDate': '', 'endDate': '2027-01-01 12:00', 'endDateVerified': True, 'credit': '', 'memo': ''},
        ],
        'quotas': [
            {'id': 'rq1', 'subId': 'r1', 'model': 'Core', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '0.000001234567890123456789', 'nextReset': '2026-12-30 10:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-28T09:00:00.000Z', 'source': 'manual'}},
            {'id': 'rq2', 'subId': 'r2', 'model': 'Core', 'scope': '', 'window': 'weekly', 'cycleHours': '', 'used': '0x10', 'nextReset': '2027-01-01 12:00', 'behavior': 'manual', 'project': False, 'verified': True, 'note': '', 'usageReading': {'recordedAt': '2026-12-28T09:00:00.000Z', 'source': 'manual'}},
        ],
        'milestones': [],
    }
    p.clock.set_fixed_time('2026-12-31T02:00:00.000Z')  # 08:00 Dhaka (rq1 reset passed, endDate 24h away)
    p.evaluate('(d) => localStorage.setItem("ai-quota-control-center-v1", JSON.stringify(d))', seed4)
    p.reload(wait_until='networkidle')
    expect(p.locator('#homeUseFirst .use-first-stale-item')).to_have_count(2)
    assert p.evaluate('() => document.documentElement.scrollWidth <= window.innerWidth'), f'R2 P2-02 long account overflow at {width}x{height}'
    p.locator('#homeUseFirst .use-first-stale-check [data-quick="rq1"]').click()
    p.locator('[data-quick-confirm-same="true"]').click()
    p.locator('#sheetSave').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    expect(p.locator('#saveToast')).to_have_text('Changes saved')
    saved_rq1 = next(q for q in json.loads(storage(p))['quotas'] if q['id'] == 'rq1')
    assert saved_rq1['used'] == '0.000001234567890123456789', f'R4 24-digit decimal precision drift: {saved_rq1["used"]}'
    # R4 P0: legacy hex syntax "0x10" (16% used) must NOT be wiped on Still 84% confirm -> Save
    p.locator('#homeUseFirst .use-first-stale-check [data-quick="rq2"]').click()
    p.locator('[data-quick-confirm-same="true"]').click()
    p.locator('#sheetSave').click()
    expect(p.locator('#sheetback')).not_to_be_visible()
    saved_rq2 = next(q for q in json.loads(storage(p))['quotas'] if q['id'] == 'rq2')
    assert saved_rq2['used'] == '0x10', f'R4 P0 legacy hex used wiped/altered: {saved_rq2["used"]}'
    assert not errs, errs
    ctx.close()
    print(f'PASS v370-ux {width}x{height}: v3.7.0 D01-D10 + R2 D01-D06 + v3.7.1 keyboard/scroll/stale-prompt/confirm-exact-and-hex/Plans-live/overflow verified')


def run_v380_quick_links(browser, origin, width, height, evidence):
    """v3.8.0 Dates tab Quick links & resources card: collapsed default, 0 network, I3, I5, I8, 44px."""
    ctx = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                              timezone_id='Asia/Dhaka', service_workers='block')
    seed = board_data()
    raw0 = json.dumps(seed)
    ctx.add_init_script(f'if (!localStorage.getItem({json.dumps(STORE)})) '
                        f'localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw0)});')
    p = ctx.new_page()
    errs, external_reqs = [], []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.on('request', lambda req: external_reqs.append(req.url) if not req.url.startswith(origin) else None)
    p.clock.install(time='2026-12-12T10:00:00.000Z')
    p.goto(origin, wait_until='networkidle')
    p.locator('[data-tab="deadlines"]').first.click()
    before_storage = storage(p)
    box = p.locator('[data-quick-links-box]')
    expect(box).to_be_visible()
    assert not box.evaluate('(el) => el.open'), 'Quick links card must be collapsed by default'
    assert not box.evaluate('(el) => el.hasAttribute("data-public-resets") || el.hasAttribute("data-public-resets-box")'), 'Must not carry public-resets attributes'
    box.locator('summary').click()
    assert box.evaluate('(el) => el.open'), 'Quick links card must open on tap'
    assert not external_reqs, f'Opening quick links triggered external requests: {external_reqs}'
    assert storage(p) == before_storage, 'Opening quick links must not mutate localStorage (I3)'
    links = box.locator('a[data-quick-link]')
    expect(links).to_have_count(13)
    meta = links.evaluate_all('''(els) => els.map(a => ({
        id: a.getAttribute('data-quick-link'),
        href: a.getAttribute('href'),
        target: a.getAttribute('target'),
        rel: a.getAttribute('rel'),
        refpol: a.getAttribute('referrerpolicy'),
        h: a.getBoundingClientRect().height
    }))''')
    for m in meta:
        assert m['href'].startswith('https://'), f'Non-HTTPS link: {m}'
        assert m['target'] == '_blank', f'Missing target=_blank: {m}'
        assert m['rel'] == 'noopener noreferrer', f'Bad rel: {m}'
        assert m['refpol'] == 'no-referrer', f'Bad referrerpolicy: {m}'
        assert m['h'] >= 43.5, f'Touch target < 44px at {width}x{height}: {m}'
    fits(p, '[data-quick-links-box]')
    # Stays open/closed across Dates filter click (full render), even when render() runs synchronously before queued toggle
    for want in (False, True):
        p.evaluate('''(want) => {
            document.querySelector('[data-quick-links-box]').open = want;
            document.querySelector('[data-date-mode="all"]').click();
        }''', want)
        assert p.locator('[data-quick-links-box]').evaluate('(el) => el.open') == want, f'Quick links open state lost on sync render() for want={want}'
    # Focus stays on the same link DOM node with 0 extra focusin events across a 30s live tick (I5)
    first_link = p.locator('[data-quick-link="claude-usage"]')
    first_link.focus()
    p.evaluate('''() => {
        window.__qlNode = document.activeElement;
        window.__qlFocusCount = 0;
        document.addEventListener('focusin', () => { window.__qlFocusCount++; });
    }''')
    p.clock.run_for(35000)
    same_node, focus_count = p.evaluate('() => [document.activeElement === window.__qlNode, window.__qlFocusCount]')
    assert same_node and focus_count == 0, f'I5 focus broken on live tick: same={same_node}, focusin={focus_count}'
    if width == 390:
        p.screenshot(path=str(evidence / f'v380-quick-links-{width}x{height}.png'), full_page=True)
    elif width == 320:
        p.screenshot(path=str(evidence / f'v380-quick-links-{width}x{height}.png'), full_page=True)
    assert storage(p) == before_storage, 'Dates interaction with quick links must not mutate localStorage (I3)'
    assert not errs, errs
    ctx.close()
    print(f'PASS v380-quick-links {width}x{height}: 13 static HTTPS links, 0 network, I3/I5/I8/44px verified')


def main():
    evidence = Path(sys.argv[1] if len(sys.argv) > 1 else 'use-before-evidence').resolve()
    assert ROOT not in evidence.parents and evidence != ROOT, 'keep screenshots outside the repository'
    evidence.mkdir(parents=True, exist_ok=True)
    dist = ROOT / 'dist'
    assert (dist / 'index.html').read_bytes() == (ROOT / 'index.html').read_bytes(), 'run npm run build:hosting first'
    with serve(dist) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=os.environ.get('CHROME_PATH') or None)
        for width, height in WIDTHS:
            run(browser, origin, width, height, evidence)
            run_regressions(browser, origin, width, height)
            run_review3(browser, origin, width, height)
            run_review4(browser, origin, width, height)
            run_review5(browser, origin, width, height)
            run_review6(browser, origin, width, height)
            run_review7(browser, origin, width, height)
            run_review8(browser, origin, width, height)
            run_android_ux(browser, origin, width, height)
            run_glance(browser, origin, width, height)
            run_backlog(browser, origin, width, height)
            run_version(browser, origin, width, height)
            run_truthful(browser, origin, width, height)
            run_use_first(browser, origin, width, height)
            run_review1(browser, origin, width, height)
            run_rubric_edge(browser, origin, width, height)
            run_hierarchy(browser, origin, width, height)
            run_plan_delete_ux(browser, origin, width, height)
            run_v363_hardening(browser, origin, width, height)
            run_v370_ux(browser, origin, width, height)
            run_v380_quick_links(browser, origin, width, height, evidence)
        run_sw_upgrade_smoke(browser)
        browser.close()


if __name__ == '__main__':
    main()
