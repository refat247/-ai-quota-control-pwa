"""Exercise the combined Hosting build with a synthetic screenshot and disposable state."""

import json
import os
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


SITE = Path(__file__).resolve().parents[1] / "dist-ocr"
STORE = "ai-quota-control-center-v1"


def release_labels():
    """Labels of the in-app release history, newest first, as written in the built index.html."""
    source = (SITE / "index.html").read_text(encoding="utf-8")
    block = source.split("const releaseHistory=[", 1)[1].split("\n ];", 1)[0]
    return re.findall(r'^\s*\["([^"]+)",', block, re.M)


class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SITE, **kwargs)

    def log_message(self, *_args):
        pass

    def guess_type(self, filename):
        return "application/gzip" if filename.endswith(".gz") else super().guess_type(filename)


def screenshot(browser):
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    page.set_content("""
        <style>
          body { margin: 60px; font: 38px Arial, sans-serif; color: #000; background: #fff }
          p { margin: 26px 0 }
        </style>
        <h2>Plan limits</h2>
        <p>Weekly limit</p>
        <p>97% remaining</p>
    """)
    image = page.screenshot()
    page.close()
    return image


def open_quotas(page):
    page.locator('button[data-tab="quotas"]').first.click()
    expect(page.get_by_role("heading", name="Model quotas")).to_be_visible()


def add_test_quota(page):
    page.get_by_role("button", name="+ Add quota", exact=True).click()
    page.locator('#sheetFields [name="provider"]').fill("Gemini")
    page.locator('#sheetFields [name="plan"]').fill("Synthetic plan")
    page.locator("#sheetSave").click()
    page.locator('#sheetFields [name="model"]').fill("Synthetic weekly")
    page.locator('#sheetFields [name="window"]').select_option("weekly")
    page.locator("#sheetSave").click()
    expect(page.locator("#sheetback")).not_to_be_visible()


def exercise(browser, origin):
    image = screenshot(browser)
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    requests, errors = [], []
    context.on("request", lambda request: requests.append((request.method, request.url)))
    context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
    page = context.new_page()
    page.goto(origin)
    assert page.evaluate("""() => new Promise(resolve => {
        if (navigator.serviceWorker.controller) return resolve(true);
        navigator.serviceWorker.addEventListener("controllerchange", () => resolve(true), {once: true});
        setTimeout(() => resolve(false), 20000);
    })"""), "Service worker did not take control"
    open_quotas(page)
    add_test_quota(page)
    open_quotas(page)
    before = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    page.get_by_role("button", name="Scan screenshot", exact=True).click()
    picker = page.locator("#ocr-file")
    picker.set_input_files({"name": "invalid.png", "mimeType": "image/png", "buffer": b"invalid"})
    expect(page.locator("#ocr-status")).to_contain_text("OCR could not complete")
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == before
    page.go_back()
    expect(page.locator("#ocr-review")).not_to_be_visible()
    assert page.url == origin
    expect(page.get_by_role("button", name="Scan screenshot", exact=True)).to_be_focused()
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == before

    page.get_by_role("button", name="Scan screenshot", exact=True).click()
    picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": image})
    expect(page.locator("#ocr-status")).to_contain_text("Read complete", timeout=75000)
    expect(page.locator("#ocr-save")).to_be_disabled()
    page.locator("#ocr-account").select_option(label="Gemini · Synthetic plan")
    row = page.locator("#ocr-quotas > div").filter(has=page.get_by_text("Weekly limit", exact=True))
    expect(row.locator("[data-ocr-percent]")).to_have_value("97")
    row.locator("[data-ocr-pool]").select_option(label="Synthetic weekly · weekly")
    expect(page.locator("#ocr-save")).to_be_disabled()
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == before
    page.locator("#ocr-confirm").check()
    page.get_by_role("button", name="Confirm & save").click()
    expect(page.locator("#ocr-status")).to_have_text("Saved and verified in this browser.")
    for target in ("#ocr-status", "#ocr-close"):
        expect(page.locator(target)).to_be_in_viewport(ratio=1)
    expect(page.locator("#ocr-status")).to_be_focused()

    saved = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    dataset = json.loads(saved)
    assert len(dataset["subs"]) == len(dataset["quotas"]) == 1
    assert dataset["quotas"][0]["used"] == "3"
    assert dataset["quotas"][0]["nextReset"] == ""
    page.locator("#ocr-close").click()
    expect(page.locator("#ocr-review")).not_to_be_visible()
    dataset["subs"][0]["emails"] = "Account A"
    dataset["subs"].append(dict(dataset["subs"][0], id="account-b", emails="Account B"))
    dataset["quotas"][0]["used"] = "12"
    dataset["quotas"].append(dict(dataset["quotas"][0], id="quota-b", subId="account-b", used="80"))
    page.locator('#navigation [data-tab="backup"]').click()
    page.on("dialog", lambda dialog: dialog.accept())
    page.locator("#pasteJSON").fill(json.dumps(dataset))
    page.locator('[data-action="pasteImport"]').click()
    page.wait_for_function(
        """(key) => {
            const raw = localStorage.getItem(key);
            if (!raw) return false;
            const parsed = JSON.parse(raw);
            return Array.isArray(parsed.subs) && parsed.subs.length === 2;
        }""",
        arg=STORE,
    )
    expected = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    open_quotas(page)
    page.locator('[data-quota-list="list"]').click()
    quota_id=dataset["quotas"][0]["id"]
    quick=page.locator(f'#quotaList [data-quick="{quota_id}"]')
    quick.click()
    expect(page.locator("#sheetTitle")).to_contain_text("Account A")
    page.locator('#editForm [name="remaining"]').fill("103")
    page.locator("#sheetSave").click()
    expect(page.locator("#sheetError")).to_be_visible()
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == expected
    page.locator('#editForm [name="remaining"]').fill("90")
    expect(page.locator('#editForm [name="used"]')).to_have_value("10")
    page.locator("#sheetSave").click()
    expect(page.locator("#sheetback")).not_to_be_visible()
    expected = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    assert [q["used"] for q in json.loads(expected)["quotas"]] == ["10", "80"]

    def open_pinned_scan():
        quick.click()
        page.locator("#sheetback .ocr-launch").click()
        expect(page.locator("#ocr-intro")).to_contain_text("Account A")

    open_pinned_scan()
    page.go_back()
    expect(page.locator("#ocr-review")).not_to_be_visible()
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == expected
    open_pinned_scan()
    picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": image})
    expect(page.locator("#ocr-status")).to_contain_text("Read complete", timeout=75000)
    expect(page.locator("#ocr-account")).to_be_disabled()
    row = page.locator("#ocr-quotas > div")
    expect(row.locator("[data-ocr-pool]")).to_have_value(quota_id)
    expect(row.locator("[data-ocr-pool]")).to_be_disabled()
    expect(row.locator("[data-ocr-percent]")).to_have_value("97")
    expect(page.locator("#ocr-plan-extras")).not_to_be_visible()
    expect(page.locator("#ocr-save")).to_be_disabled()
    page.locator("#ocr-confirm").check()
    page.locator("#ocr-save").click()
    expect(page.locator("#ocr-status")).to_have_text("Saved and verified in this browser.")
    saved = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    account_a, account_b = json.loads(saved)["quotas"]
    assert [account_a["used"], account_b["used"]] == ["3", "80"]
    assert account_a["usageReading"]["source"] == "screenshot"
    assert account_a["usageReading"]["recordedAt"].endswith("Z")
    assert account_b == json.loads(expected)["quotas"][1]
    page.close()
    context.set_offline(True)
    page = context.new_page()
    page.goto(origin, wait_until="domcontentloaded", timeout=15000)
    open_quotas(page)
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == saved
    page.get_by_role("button", name="Open detailed list · 2 models ›").click()
    for pool_id, used in [(quota_id, 3), ("quota-b", 80)]:
        card = page.locator(f'.quota-card[data-quota-id="{pool_id}"]')
        expect(card.locator('.cockpit-ring')).to_have_attribute(
            "aria-label", f"Synthetic weekly weekly: {used} percent used"
        )
        expect(card).to_contain_text(f"{100 - used}% left")
    expect(page.locator(f'[data-quota-id="{quota_id}"] .quota-reading')).to_contain_text("Screenshot")
    assert all(method == "GET" and url.startswith((origin, "data:", "blob:"))
               for method, url in requests), requests
    page.locator('#navigation [data-tab="backup"]').click()
    build = page.locator("#buildRevision")
    revision = build.get_attribute("title")
    assert len(revision) == 40 and all(char in "0123456789abcdef" for char in revision)
    expect(build).to_have_text(revision[:12])
    check_btn = page.locator("#checkUpdateBtn")
    expect(check_btn).to_be_visible()
    check_btn.click()
    expect(page.locator("#swUpdateStatus")).to_have_text("Offline")
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == saved
    page.get_by_text("What’s new · release history", exact=True).click()
    entries = page.locator('[aria-labelledby="buildVersionTitle"] dt')
    # The expected list is read from the built source, so a new release entry cannot leave this check stale (review 7).
    labels = release_labels()
    # Newest first: the first entry is the running version; older entries keep their order below new releases.
    version = json.load(open(SITE.parent / "package.json", encoding="utf-8"))["version"]
    assert labels[0].startswith(version + " "), labels[:2]
    k = labels.index("PWA polish · Option 1")
    assert len(labels) >= 32 and labels[k:k + 4] == ["PWA polish · Option 1", "PR #34", "PR #31", "PR #33"], labels[:k + 4]
    expect(entries).to_have_count(len(labels))
    expect(entries).to_have_text(labels)
    expect(page.get_by_text("PR #30", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.get_by_text("1 · Original offline HTML", exact=True)).to_be_visible()
    context.set_offline(False)
    check_btn.click()
    expect(page.locator("#swUpdateStatus")).to_have_text("Up to date")
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == saved
    assert not errors, errors
    context.close()


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
            origin = f"http://127.0.0.1:{server.server_port}/"
            exercise(browser, origin)
            public_reset_feed(browser, origin)
            browser.close()
        finally:
            server.shutdown()
    print("PASS combined Hosting: invalid image, OCR review, explicit save, offline reopen and local-only requests")


def public_reset_feed(browser, origin):
    context = browser.new_context(viewport={"width": 320, "height": 568}, service_workers="block")
    page = context.new_page()
    endpoint = "https://si-resets.com/api/v1/trackers"
    payload = {"data": [{"id": "claude", "latest_reset": {
        "announced_at": "2026-11-10T21:59:58Z", "usable_until": "2026-12-10T22:00:00Z",
        "scope": "Pro <script>", "reset_type": "banked", "verification": "curated",
        "source": {"url": "javascript:alert(1)"}
    }}]}
    page.route(endpoint, lambda route: route.fulfill(json=payload, headers={"Access-Control-Allow-Origin": "*"}))
    page.goto(origin)
    home = page.locator("#weeklyPriority").inner_text()
    state = page.evaluate("(key) => localStorage.getItem(key)", STORE)
    page.locator('#navigation [data-tab="deadlines"]').click()
    # The announcements section is collapsed by default and opens from its heading (owner request).
    box = page.locator("[data-public-resets-box]")
    expect(box).not_to_have_attribute("open", "")
    box.locator("summary").click()
    expect(box).to_have_attribute("open", "")
    page.locator("[data-public-resets]").click()
    feed = page.locator("[data-public-reset-list]")
    expect(feed).to_contain_text("Pro <script>")
    expect(feed).to_contain_text("11/12/2026")
    expect(feed.locator("a, script")).to_have_count(0)
    page.wait_for_function("() => Boolean(localStorage.getItem('si-public-resets-v1'))")
    cached = page.evaluate("localStorage.getItem('si-public-resets-v1')")
    context.set_offline(True)
    page.locator("[data-public-resets]").click()
    expect(page.locator("[data-public-reset-status]")).to_contain_text("Refresh unavailable")
    assert page.evaluate("localStorage.getItem('si-public-resets-v1')") == cached
    context.set_offline(False)
    page.unroute(endpoint)
    page.route(endpoint, lambda route: route.abort())
    page.locator("[data-public-resets]").click()
    expect(page.locator("[data-public-reset-status]")).to_contain_text("cached")
    assert page.evaluate("localStorage.getItem('si-public-resets-v1')") == cached
    page.reload()
    page.locator('#navigation [data-tab="deadlines"]').click()
    expect(feed).to_contain_text("Claude")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('#navigation [data-tab="overview"]').click()
    assert page.locator("#weeklyPriority").inner_text() == home
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == state
    context.close()
    print("PASS public feed, untrusted content, cached failure and unchanged quota/Home")


if __name__ == "__main__":
    main()
