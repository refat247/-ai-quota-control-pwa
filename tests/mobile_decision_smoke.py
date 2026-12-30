"""Check the first-screen weekly decision against the previous build using synthetic records."""

import argparse
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from time import monotonic

from playwright.sync_api import sync_playwright

from browser_smoke import fixture, STORE


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Chrome can cancel background requests as a disposable profile closes.
            pass


@contextmanager
def serve(directory):
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=directory)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()


def sample_data():
    data = fixture()
    data["subs"] = data["subs"][:5]
    for sub, (provider, plan, account) in zip(data["subs"], [
        ("ChatGPT", "ChatGPT Business", "Test Account A"),
        ("Grok", "SuperGrok", "Test Account B"),
        ("ChatGPT", "ChatGPT Plus", "Test Account C"),
        ("Claude", "Claude Pro", "Test Account D"),
        ("Gemini", "Gemini Pro", "Test Account E"),
    ]):
        sub.update(provider=provider, plan=plan, emails=account, status="keep")
    data["subs"][2].update(cancelDate="2026-12-11")
    data["subs"][3].update(endDate="2026-12-08 23:30", endDateVerified=True)
    data["quotas"] = [
        dict(data["quotas"][i], id=key, subId=f"s{sub}", model=model, used=used,
             window=window, nextReset=reset,
             usageReading={"source": "manual", "recordedAt": "2026-12-08T08:40:00.000Z"})
        for i, (key, sub, model, used, window, reset) in enumerate([
            ("earliest", 0, "Business pool", 41, "weekly", "2026-12-09 20:40"),
            ("unused", 1, "General", 0, "weekly", "2026-12-09 22:15"),
            ("shorter", 2, "General", 94, "5h", "2026-12-08 15:40"),
            ("ends-first", 3, "General", 52, "weekly", "2026-12-10 18:30"),
            ("unknown-time", 4, "Weekly", 0, "weekly", "2026-12-08"),
            ("waste-too-far", 4, "Long window", 0, "weekly", "2026-12-11 20:30"),
        ])
    ]
    return data


def open_home(browser, origin, width, height, data):
    raw = json.dumps(data, separators=(",", ":"))
    context = browser.new_context(viewport={"width": width, "height": height}, is_mobile=True,
                                  has_touch=True, timezone_id="Asia/Dhaka")
    context.add_init_script(f"if (!localStorage.getItem({json.dumps(STORE)})) "
                            f"localStorage.setItem({json.dumps(STORE)}, {json.dumps(raw)});")
    page = context.new_page()
    page.clock.install(time=datetime(2026, 12, 8, 9, 10, tzinfo=timezone.utc))
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    start = monotonic()
    page.goto(origin, wait_until="domcontentloaded")
    return context, page, raw, errors, start


def order(page):
    return page.locator("#weeklyPriority > ol > li button").evaluate_all(
        "(rows) => rows.map(row => row.dataset.openProvider)"
    )


def cancel_order(page):
    return page.locator("[data-cancel-soon] li button").evaluate_all(
        "(rows) => rows.map(row => row.dataset.openProvider)"
    )


def check_contrast(page, selector):
    ratio = page.locator(selector).first.evaluate(r"""element => {
        const rgb = value => value.match(/[\d.]+/g).map(Number);
        const luminance = value => rgb(value).slice(0, 3).map(channel => {
            const s = channel / 255;
            return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
        }).reduce((sum, value, i) => sum + value * [0.2126, 0.7152, 0.0722][i], 0);
        let background;
        for (let node = element; node; node = node.parentElement) {
            const color = getComputedStyle(node).backgroundColor;
            const channels = rgb(color);
            if (channels.length === 3 || channels[3] === 1) {
                background = color;
                break;
            }
        }
        const values = [luminance(getComputedStyle(element).color),
                        luminance(background || 'rgb(255, 255, 255)')];
        return (Math.max(...values) + 0.05) / (Math.min(...values) + 0.05);
    }""")
    assert ratio >= 4.5, (selector, ratio)
    return ratio


def check_first_screen(page, target):
    box = target.bounding_box(timeout=5000)
    nav = page.locator("#navigation").bounding_box()
    assert box and nav and box["y"] >= 0 and box["y"] + box["height"] <= nav["y"], (box, nav)
    assert box["x"] >= 0 and box["x"] + box["width"] <= page.viewport_size["width"], box


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    candidate = Path(__file__).resolve().parents[1] / "dist-ocr"
    data = sample_data()
    with serve(args.baseline) as previous, serve(candidate) as local, sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=os.getenv("CHROME_PATH"))
        baseline, prior, *_ = open_home(browser, previous, 320, 568, data)
        expected = order(prior)
        assert expected == ["s3", "s0", "s1"], expected
        expected_cancel = cancel_order(prior)
        assert expected_cancel == ["s2"], expected_cancel
        baseline.close()

        for width, height in [(320, 568), (390, 700), (390, 844)]:
            baseline, prior, *_ = open_home(browser, previous, width, height, data)
            prior.screenshot(path=args.evidence / f"before-home-{width}x{height}.png")
            if width == 320:
                prior.locator('[data-tab="quotas"]').first.click()
                prior.locator('[data-quota-list="list"]').click()
                prior.screenshot(path=args.evidence / "before-quotas-320x568.png")
            baseline.close()

            context, page, raw, errors, start = open_home(browser, local, width, height, data)
            next_weekly = page.locator("#homeNextWeekly .weekly-next")
            next_weekly.wait_for(state="visible", timeout=5000)
            assert all(text in next_weekly.inner_text() for text in (
                "Next weekly reset", "ChatGPT Business", "Test Account A", "59% Left",
                "09 Dec", "08:40 pm", "Dhaka",
            )), next_weekly.inner_text()
            check_first_screen(page, next_weekly)
            accounts = page.locator("#homeProviderList .home-account-card")
            assert accounts.count() >= 2
            first_text = accounts.nth(0).inner_text()
            second_text = accounts.nth(1).inner_text()
            assert all(text in first_text for text in ("ChatGPT Business", "Test Account A", "5-hour", "Not tracked", "Weekly", "59% Left")), first_text
            assert all(text in second_text for text in ("SuperGrok", "Test Account B", "5-hour", "Not tracked", "Weekly", "100% Left")), second_text
            check_first_screen(page, accounts.nth(0))
            check_first_screen(page, accounts.nth(1))
            # Duplicate window/pool label ("Weekly" under "Weekly") must be suppressed on s4.
            s4_pool_names = page.locator('[data-sub-id="s4"] [data-window="weekly"] .home-pool-name').all_inner_texts()
            assert s4_pool_names == ["Long window"], s4_pool_names
            urgent = page.locator("#weeklyPriority > ol > li").nth(2)
            assert all(text in urgent.inner_text() for text in (
                "SuperGrok", "100% left", "High unused quota · reset within 48h",
            )), urgent.inner_text()
            start_check = page.locator(".quota-start-check")
            assert all(label in start_check.inner_text() for label in (
                "Check before starting", "Test Account C", "5-hour", "6% left", "Near limit",
            ))
            elapsed = monotonic() - start
            assert elapsed < 5, elapsed
            assert order(page) == expected
            assert cancel_order(page) == expected_cancel
            assert "Next 5-hour reset" in page.locator(".cockpit-glance").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            contrasts = [check_contrast(page, selector) for selector in (
                "#homeNextWeekly .weekly-next h3", "#homeNextWeekly .weekly-next strong",
                "#homeNextWeekly .weekly-next .priority-left", "#homeNextWeekly .weekly-next .priority-deadline",
                ".home-account-title", ".home-window-label", ".home-balance",
                "#weeklyPriority .quota-warning",
            )]
            page.screenshot(path=args.evidence / f"home-{width}x{height}.png")

            page.locator('[data-tab="quotas"]').first.click()
            assert "Used" in page.locator(".cockpit-icon-tile .meter-text").first.inner_text()
            page.locator('[data-quota-list="list"]').click()
            low = page.locator('[data-quota-id="shorter"]')
            assert all(text in low.inner_text() for text in ("94%", "Used", "6% left", "Near limit"))
            assert "Reading time unknown" in low.inner_text()
            assert "Test Account C" in low.locator("..").locator("h2").inner_text()
            contrasts += [check_contrast(page, selector) for selector in (
                ".compact-quota .quota-balance", ".compact-quota .quota-warning.near-limit",
            )]
            if width == 320:
                page.screenshot(path=args.evidence / "quotas-320x568.png")
            for quota_id in ("unknown-time", "waste-too-far"):
                assert page.locator(f'[data-quota-id="{quota_id}"] .quota-warning').count() == 0
            assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == raw
            if width == 320:
                low.locator("button[data-quick]").click()
                assert "5-hour" in page.locator("#sheetTitle").inner_text()
                page.locator('[name="used"]').fill("85")
                page.locator("#sheetSave").click()
                page.locator("#sheetback").wait_for(state="hidden")
                updated = json.loads(page.evaluate("(key) => localStorage.getItem(key)", STORE))
                saved = updated["quotas"][2]
                assert saved["used"] == "85" and saved["usageReading"]["source"] == "manual"
                assert saved["usageReading"]["recordedAt"].startswith("2026-12-08T09:10:")
                assert updated["quotas"][:2] == data["quotas"][:2]
                assert updated["quotas"][3:] == data["quotas"][3:]
            assert not errors, errors
            context.close()
            print(f"PASS {width}x{height}: first-screen answers in {elapsed:.2f}s, "
                  f"same ranking, unchanged storage, measured contrast ≥{min(contrasts):.2f}:1")

        data["quotas"][0]["used"] = ""
        context, page, *_ = open_home(browser, local, 320, 568, data)
        assert "Left unknown" in page.locator("#homeNextWeekly .weekly-next").inner_text()
        assert page.locator("#homeNextWeekly .weekly-next .quota-warning").count() == 0
        assert "Unknown" in page.locator('[data-sub-id="s0"] [data-window="weekly"]').inner_text()
        assert order(page) == ["s3", "s1", "s4"]
        context.close()
        data["quotas"][0]["used"] = 100
        context, page, *_ = open_home(browser, local, 320, 568, data)
        assert "0% Left" in page.locator("#homeNextWeekly .weekly-next").inner_text()
        assert "At limit" in page.locator("#homeNextWeekly .weekly-next").inner_text()
        assert "0% Left" in page.locator('[data-sub-id="s0"] [data-window="weekly"]').inner_text()
        assert "At limit" in page.locator('[data-sub-id="s0"] [data-window="weekly"]').inner_text()
        assert order(page) == ["s3", "s1", "s4"]
        context.close()
        print("PASS unknown and exhausted usage stay out of the priority list")
        browser.close()


if __name__ == "__main__":
    main()
