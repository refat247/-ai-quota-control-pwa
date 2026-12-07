"""Exercise the combined Hosting build with a synthetic screenshot and disposable state."""

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


SITE = Path(__file__).resolve().parents[1] / "dist-ocr"
STORE = "ai-quota-control-center-v1"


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
    page.close()
    context.set_offline(True)
    page = context.new_page()
    page.goto(origin, wait_until="domcontentloaded", timeout=15000)
    open_quotas(page)
    assert page.evaluate("(key) => localStorage.getItem(key)", STORE) == saved
    page.get_by_role("button", name="Open detailed list · 1 models ›").click()
    expect(page.locator(".quota-card").filter(has_text="Synthetic weekly")).to_contain_text("3% used")
    assert all(method == "GET" and url.startswith((origin, "data:", "blob:"))
               for method, url in requests), requests
    assert not errors, errors
    context.close()


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
            exercise(browser, f"http://127.0.0.1:{server.server_port}/")
            browser.close()
        finally:
            server.shutdown()
    print("PASS combined Hosting: invalid image, OCR review, explicit save, offline reopen and local-only requests")


if __name__ == "__main__":
    main()
