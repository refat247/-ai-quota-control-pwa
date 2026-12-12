"""Use-before board, Full reset inventory and credit pools in Chromium. SYNTHETIC data only.

Run after `npm run build:hosting`:  python tests/use_before_smoke.py <evidence-dir>
The evidence directory receives screenshots of synthetic data; keep it outside the repository.
"""

import json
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
    expect(credits).to_contain_text('Minimum balance condition met')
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
        browser.close()


if __name__ == '__main__':
    main()
