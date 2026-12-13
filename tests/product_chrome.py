"""PRODUCT-300 isolated Chrome checks. Run python tests/product_chrome.py with
Playwright, installed Chrome and the site's normal CDN dependencies available.
No live profile, external storage, real credentials or deployed site are used.
"""
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from preview import PreviewHandler  # noqa: E402

KEY = "write_practice_vocabulary_v2"


class QuietPreview(PreviewHandler):
    def log_request(self, *args):
        pass


@contextmanager
def preview():
    handler = partial(QuietPreview, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def check_worksheets(browser, origin):
    context = browser.new_context(viewport={"width": 375, "height": 667})
    page = context.new_page()
    alerts = []

    def record_dialog(dialog):
        alerts.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", record_dialog)
    page.goto(origin + "/index.html?local=1", wait_until="domcontentloaded")
    page.click("#obSkipBtn")
    page.click("#toggleCustomBtn")
    page.fill("#characters", "木雨鬱明天水春")
    page.click("#generateBtn")
    assert page.locator(".sheet-page").count() == 2
    assert page.locator(".char-col").first.locator(".stroke-step").count() == 4
    assert page.locator(".char-col").nth(2).locator(".stroke-step").count() == 29
    page.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    page.fill("#characters", "春")
    assert not page.locator(".sheet-page").count()
    assert not page.is_visible("#worksheetPdf") and not page.is_visible("#worksheetPrint")
    for mode in ("square", "mi", "tian"):
        page.select_option("#gridType", mode)
        page.click("#generateBtn")
        assert page.locator(".sheet-page").count() == 1
        assert page.locator(".char-text img").first.get_attribute("alt") == "春"
        assert page.locator(".practice-cell").count() == 42
        assert page.locator(".practice-cell.tian-zi-ge").count() == (0 if mode == "square" else 42)
        assert page.locator(".grid-diagonals").count() == (48 if mode == "mi" else 0)
    # Delay the real canvas capture so the user can change the draft mid-export.
    page.set_viewport_size({"width": 1280, "height": 960})
    page.evaluate("""() => {
        const capture = window.html2canvas;
        window.html2canvas = (...args) => new Promise(resolve => {
            window.resumeCapture = () => resolve(capture(...args));
        });
    }""")
    downloads = []
    page.on("download", lambda download: downloads.append(download.suggested_filename))
    page.click("#worksheetPdf")
    page.wait_for_function("typeof window.resumeCapture === 'function'")
    page.fill("#characters", "花")
    page.evaluate("window.resumeCapture()")
    page.wait_for_function("!document.querySelector('#generateBtn').disabled")
    assert not downloads and not alerts, (downloads, alerts)
    context.close()


def check_writes(browser, origin):
    context = browser.new_context()
    a, b, control = (context.new_page() for _ in range(3))
    for page in (a, b, control):
        page.goto(origin + "/vocabulary.html?local=1", wait_until="domcontentloaded")
        page.evaluate("""async () => {
            window.update = (await import('./vocabularyData.mjs')).updateVocabulary;
        }""")
    for iteration in range(10):
        control.evaluate("""([key, iteration]) => {
            localStorage.setItem(key, JSON.stringify({books:[], words:[],
                exams:[{id:'a'}, {id:'b'}, {id:'keep-' + iteration}]}));
            window.unlock = null;
            // Hold a compatible writer open to reproduce the queued hand-off.
            navigator.locks.request(key + ':coordinated', {mode:'shared'}, () =>
                navigator.locks.request(key, () => new Promise(resolve => { window.unlock = resolve; })));
        }""", [KEY, iteration])
        control.wait_for_function("!!window.unlock")
        for page, target in ((a, "a"), (b, "b")):
            page.wait_for_function("""([key, iteration]) =>
                JSON.parse(localStorage.getItem(key)).exams.at(-1).id === 'keep-' + iteration""",
                                   arg=[KEY, iteration])
            page.evaluate("""id => {
                window.result = null;
                window.update(data => {
                    data.exams = data.exams.filter(exam => exam.id !== id);
                }).then(() => {window.result = 'saved'}, err => {window.result = err.message});
            }""", target)
        # No timing assumption about page load or which renderer runs first.
        control.wait_for_function("""async key =>
            (await navigator.locks.query()).pending.filter(l => l.name === key).length === 2""", arg=KEY)
        control.evaluate("window.unlock()")
        for page in (a, b):
            page.wait_for_function("window.result !== null")
            assert page.evaluate("window.result") == "saved"
        for page in (a, b, control):
            page.wait_for_function("""([key, iteration]) => {
                const left = JSON.parse(localStorage.getItem(key)).exams;
                return left.length === 1 && left[0].id === 'keep-' + iteration;
            }""", arg=[KEY, iteration], timeout=3000)
    # A previous v2 client can still take the same exclusive lock, but does
    # not validate digests. Refuse both a visible holder and a queued writer.
    for queued in (False, True):
        control.evaluate("""([key, queued]) => {
            window.releaseGate = null;
            const gate = () => navigator.locks.request(key, () =>
                new Promise(resolve => { window.releaseGate = resolve; }));
            if (queued) navigator.locks.request(key + ':coordinated', {mode:'shared'}, gate);
            else gate();
        }""", [KEY, queued])
        control.wait_for_function("!!window.releaseGate")
        if queued:
            b.evaluate("key => {navigator.locks.request(key, () => {});}", KEY)
            control.wait_for_function("async key => (await navigator.locks.query()).pending.some(l => l.name === key)",
                                      arg=KEY)
        a.evaluate("""() => {
            window.result = null;
            window.update(data => {data.exams = []}).then(
                () => {window.result = 'unexpected write'}, err => {window.result = err.message});
        }""")
        a.wait_for_function("window.result !== null", timeout=3000)
        assert "未寫入" in a.evaluate("window.result")
        control.evaluate("window.releaseGate()")
        control.wait_for_function("""async key => {
            const {held, pending} = await navigator.locks.query();
            return ![...held, ...pending].some(l => l.name === key);
        }""", arg=KEY)
        assert a.evaluate("key => JSON.parse(localStorage.getItem(key)).exams[0].id", KEY) == "keep-9"
    context.close()


if __name__ == "__main__":
    with preview() as origin, sync_playwright() as playwright:
        chrome = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            print("Chrome", chrome.version)
            check_worksheets(chrome, origin)
            print("Worksheet pagination, grids, mobile width and invalidation passed")
            check_writes(chrome, origin)
            print("Ten paired deletions retained. Visible legacy holder and queued writer refused")
        finally:
            chrome.close()
