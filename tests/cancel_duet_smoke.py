"""Mobile Plans and Claude Duet acceptance on a real local Hosting origin."""

import argparse
import json
import os
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from mobile_decision_smoke import sample_data, serve, STORE


NOW = datetime(2026, 12, 11, 3, 22, tzinfo=timezone.utc)
WIDTHS = ((320, 568), (390, 844))


def sample():
    data = sample_data()
    data['subs'][2].update(status='cancelled', renewDay=10, endDate='2026-12-10 23:59',
                           endDateVerified=True)
    data['subs'][3].update(endDate='', endDateVerified=False)
    data['subs'][1]['cancelDate'] = '2026-12-13'
    data['subs'].append(dict(data['subs'][3], id='other-claude', emails='Other account'))
    resets = {'earliest': '2026-12-12 20:40', 'unused': '2026-12-12 20:40',
              'ends-first': '2026-12-13 18:30', 'shorter': '2026-12-11 10:00',
              'waste-too-far': '2026-12-18 20:30'}
    for row in data['quotas']:
        if row['id'] in resets:
            row['nextReset'] = resets[row['id']]
        row['usageReading'] = {'source': 'manual', 'recordedAt': '2026-12-11T03:00:00.000Z'}
    data['quotas'].append(dict(data['quotas'][2], id='plus-weekly', window='weekly'))
    return data


def storage(page):
    return page.evaluate('(key) => localStorage.getItem(key)', STORE)


def tab(page, name):
    page.locator(f'[data-tab="{name}"]').click()


def watch(page):
    dialogs, errors = [], []

    def accept(dialog):
        dialogs.append((dialog.type, dialog.message))
        dialog.accept()

    page.on('dialog', accept)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.clock.install(time=NOW)
    return dialogs, errors


def paste(page, data):
    tab(page, 'backup')
    page.locator('#pasteJSON').fill(json.dumps(data))
    page.locator('[data-action="pasteImport"]').click()


def ranking(page):
    tab(page, 'overview')
    return tuple(page.locator(selector).inner_html() for selector in (
        '#homeNextWeekly', '#weeklyPriority', '#homeProviderList'))


def open_plan(page, sub_id):
    page.locator(f'[data-open-plan="{sub_id}"]').click()
    dialog = page.locator('#cockpitDialog')
    expect(dialog).to_be_visible()
    return dialog


def assert_fits(page, selector):
    assert page.locator(selector).evaluate('(e) => e.scrollWidth <= e.clientWidth'), selector
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def history(page, evidence=None):
    tab(page, 'subscriptions')
    expect(page.locator('#cancelledPlans [data-open-plan="s2"]')).to_be_hidden()
    page.locator('#cancelledPlans summary').click()
    tile = page.locator('#cancelledPlans [data-open-plan="s2"]')
    expect(tile).to_contain_text('Access ended 10 Dec 2026')
    assert '30d left' not in tile.inner_text()
    dialog = open_plan(page, 's2')
    expect(dialog.get_by_role('region', name='Linked quota history')).to_contain_text('Linked quota history · 2')
    expect(dialog.get_by_text('Monthly renewal')).to_have_count(0)
    expect(dialog.get_by_role('button', name='Delete', exact=True)).to_have_count(0)
    assert_fits(page, '#cockpitDialog')
    if evidence:
        page.screenshot(path=evidence)
    dialog.get_by_role('button', name='Close details').click()
    expect(dialog).to_be_hidden()


def open_duet(page):
    tab(page, 'subscriptions')
    dialog = open_plan(page, 's3')
    dialog.get_by_role('button', name='Duet credit').click()
    expect(page.locator('#sheetTitle')).to_have_text('Claude Duet promo credit')
    expect(page.locator('#sheetHint')).to_contain_text('Test Account D')


def assert_credits(page, daily='$73.29 left'):
    tab(page, 'quotas')
    page.locator('[data-open-provider="s3"]').click()
    dialog = page.locator('#cockpitDialog')
    duet = dialog.get_by_role('region', name='Claude Duet promo credit')
    expect(duet).to_contain_text('$498.29 left')
    expect(duet).to_contain_text(daily)
    expect(duet.get_by_text('Recorded reset: Unknown', exact=False)).to_have_count(2)
    expect(duet).to_contain_text('09 Jan 2027')
    assert_fits(page, '#cockpitDialog')
    return dialog


def start(chromium, directory, width, height, offline=False):
    return chromium.launch_persistent_context(
        directory, executable_path=os.environ.get('CHROME_PATH'), headless=True,
        viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
        timezone_id='Asia/Dhaka', offline=offline, accept_downloads=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    candidate = Path(__file__).resolve().parents[1] / 'dist-ocr'
    initial = sample()
    with TemporaryDirectory() as temp, sync_playwright() as playwright:
        chromium = playwright.chromium
        saved = {}
        with serve(args.baseline.resolve()) as baseline, serve(candidate) as origin:
            reference = start(chromium, Path(temp) / 'baseline', 390, 844)
            page = reference.pages[0]
            _, errors = watch(page)
            page.goto(baseline)
            paste(page, initial)
            expected = ranking(page)
            assert 'SuperGrok' in expected[0] and 'Cancel soon' in expected[1], expected[:2]
            assert not errors, errors
            reference.close()

            for width, height in WIDTHS:
                profile = Path(temp) / str(width)
                context = start(chromium, profile, width, height)
                page = context.pages[0]
                dialogs, errors = watch(page)
                page.goto(origin)
                paste(page, initial)
                prior = storage(page)
                assert ranking(page) == expected
                history(page, args.evidence / f'{width}-cancelled.png')
                assert storage(page) == prior
                open_duet(page)
                for field, value in (('weeklyLimit', '500'), ('weeklyUsed', '1.71'),
                                     ('dailyLimit', '75'), ('dailyUsed', '75.01'),
                                     ('duetExpires', '2027-01-09 13:59')):
                    page.locator(f'[name="{field}"]').fill(value)
                assert_fits(page, '.sheet')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetError')).to_contain_text('between zero and the limit')
                assert storage(page) == prior
                page.locator('[name="dailyUsed"]').fill('1.719')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetError')).to_be_visible()
                page.locator('[name="dailyUsed"]').fill('1.71')
                page.locator('[name="dailyReset"]').fill('Sat 12:04 AM')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetError')).to_contain_text('valid reset date')
                assert storage(page) == prior
                page.locator('[name="dailyReset"]').fill('')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetback')).to_be_hidden()
                data = json.loads(storage(page))
                assert data['quotas'] == initial['quotas']
                assert data['subs'][2] == initial['subs'][2]
                assert data['subs'][-1] == initial['subs'][-1]
                # Reading time is kept per window (review 3, M9); no shared duet.recordedAt is written.
                duet = data['subs'][3]['duet']
                assert 'recordedAt' not in duet, duet
                for key in ('weekly', 'daily'):
                    stamp = duet[key].pop('recordedAt')
                    assert datetime.fromisoformat(stamp.replace('Z', '+00:00')).tzinfo is not None, stamp
                assert duet == {
                    'weekly': {'limit': 50000, 'used': 171, 'reset': ''},
                    'daily': {'limit': 7500, 'used': 171, 'reset': ''},
                    'expires': '2027-01-09 13:59',
                }
                assert_credits(page)
                page.screenshot(path=args.evidence / f'{width}-duet.png')
                page.locator('#cockpitDialog [data-close-cockpit]').click()
                expect(page.locator('#cockpitDialog')).to_be_hidden()
                assert ranking(page) == expected

                open_duet(page)
                page.locator('[name="dailyUsed"]').fill('0')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetback')).to_be_hidden()
                assert_credits(page, '$0.00 / $75.00 used · $75.00 left')
                page.locator('#cockpitDialog [data-close-cockpit]').click()
                expect(page.locator('#cockpitDialog')).to_be_hidden()
                open_duet(page)
                page.locator('[name="dailyUsed"]').fill('')
                page.locator('#sheetSave').click()
                expect(page.locator('#sheetback')).to_be_hidden()

                tab(page, 'backup')
                with page.expect_download() as exported:
                    page.locator('[data-action="exportJSON"]').click()
                backup = Path(temp) / f'v-{width}.json'
                exported.value.save_as(backup)
                data = json.loads(storage(page))
                assert json.loads(backup.read_text('utf-8')) == data
                assert data['subs'][3]['duet']['daily']['used'] is None
                before = storage(page)
                invalid = deepcopy(data)
                invalid['subs'][3]['duet']['daily']['used'] = -1
                before_dialogs = len(dialogs)
                paste(page, invalid)
                assert storage(page) == before
                assert dialogs[before_dialogs:] == [('alert', 'Import stopped. Check the Claude Duet credit amounts, windows and dates.')]
                bad_file = Path(temp) / f'invalid-{width}.json'
                bad_file.write_text(json.dumps(invalid), encoding='utf-8')
                before_dialogs = len(dialogs)
                page.locator('#filePicker').set_input_files(bad_file)
                expect(page.locator('#filePicker')).to_have_value('')
                assert len(dialogs) == before_dialogs + 1 and dialogs[-1][0] == 'alert'
                assert storage(page) == before
                page.locator('#filePicker').set_input_files(backup)
                page.wait_for_function('([key, prior]) => localStorage.getItem(key) !== prior', arg=[STORE, before])
                actual = json.loads(storage(page))
                assert actual['subs'] == data['subs'] and actual['quotas'] == data['quotas']
                assert ranking(page) == expected
                page.wait_for_function('navigator.serviceWorker.controller !== null')
                assert not errors, errors
                saved[width] = storage(page)
                context.close()

        # Both HTTP servers and browser processes are closed before the offline launch.
        for width, height in WIDTHS:
            context = start(chromium, Path(temp) / str(width), width, height, offline=True)
            page = context.pages[0]
            _, errors = watch(page)
            page.goto(origin, wait_until='domcontentloaded')
            assert storage(page) == saved[width]
            assert ranking(page) == expected
            history(page)
            assert_credits(page, 'Used unknown / $75.00 limit')
            page.screenshot(path=args.evidence / f'{width}-offline.png')
            assert storage(page) == saved[width] and not errors, errors
            context.close()
            print(f'PASS {width}x{height}: cancelled history, USD validation, backup, cold offline, Home parity')


if __name__ == '__main__':
    main()
