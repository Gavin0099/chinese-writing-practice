"""PRODUCT-300 isolated Chrome checks. Run python tests/product_chrome.py with
Playwright, installed Chrome and the site's normal CDN dependencies available.
No live profile, external storage, real credentials or deployed site are used.
"""
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import json
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from product_offline_chrome import check_offline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from preview import PreviewHandler  # noqa: E402

KEY = "write_practice_local_workspace_v3"
LEGACY = "write_practice_vocabulary_v2"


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


def check_lesson_grid(browser, origin):
    context = local_context(browser, origin)
    page = context.new_page()
    page.goto(origin + "/backup.html?local=1")
    page.evaluate("""() => {
        const course = {academicYear:115, publisher:'測試', grade:1, semester:1, sourceVersion:'test-v1', versionLabel:'fixture'};
        localStorage.setItem('write_practice_teaching_progress', JSON.stringify({
            activeKey:JSON.stringify([115,'測試',1,1,'test-v1']), records:[{...course,lesson:1,confirmed:true}]
        }));
        const lessons = ['木', '雨'].map((character, i) => ({
            number:i+1, status:'verified', source:'test', characters:[{character,kind:'writing'}]
        }));
        localStorage.setItem('write_practice_lookup_curricula',
            JSON.stringify([{...course, expectedLessons:[1,2], lessons}]));
    }""")
    page.goto(origin + "/index.html?local=1")
    page.click("#prepareWorksheet")
    expect(page.locator("#characters")).to_have_value("木")
    page.select_option("#gridType", "mi")
    page.select_option("#worksheetLesson", "2")
    expect(page.locator("#characters")).to_have_value("")
    expect(page.locator(".sheet-page")).to_have_count(0)
    page.click("#prepareWorksheet")
    page.select_option("#gridType", "square")
    for _ in range(2):
        page.click("#generateBtn")
        assert page.evaluate("renderedWorksheetLesson.lesson") == 2
        expect(page.locator(".char-text img").first).to_have_attribute("alt", "雨")
    page.fill("#characters", "春")
    page.select_option("#worksheetLesson", "1")
    expect(page.locator("#characters")).to_have_value("春")
    context.close()


def example_backup():
    """An independent v1 fixture with a two-lesson exam and a writing history."""
    book = dict(id="class", name="測試班", year=115, grade=1, semester=1, publisher="自編", edition="")
    at = "2026-12-01T12:00:00Z"
    words, questions = [], []
    for lesson, (word, pronunciation) in enumerate([("晴天", ["ㄑㄧㄥˊ", "ㄊㄧㄢ"]), ("大山", ["ㄉㄚˋ", "ㄕㄢ"])], 1):
        token = dict(word=word, pronunciation=pronunciation, blanks=[1])
        words.append(dict(**token, bookId="class", id=str(lesson), lesson=lesson, confirmed=True))
        questions.append(dict(**token, sources=[dict(lesson=lesson, id=str(lesson))]))
    exam = dict(book=book, id="exam", createdAt=at, count=2, to=2, seed="39", questions=questions)
    exam["from"] = 1
    return dict(format="chinese-writing-practice-backup", version=1, exportedAt=at,
                vocabulary=dict(books=[book], words=words, exams=[exam]),
                teachingProgress=dict(activeKey=None, records=[]),
                writingRecords={"晴": [dict(status="can_write", at=at)]})


def local_context(browser, origin):
    context = browser.new_context()
    context.set_default_timeout(8000)
    context.route("**/*", lambda route: route.continue_()
                  if route.request.url.startswith((origin + "/", "blob:")) else route.abort())
    return context


def check_writes(browser, origin):
    context = local_context(browser, origin)
    a, b, control = (context.new_page() for _ in range(3))
    for page in (a, b, control):
        page.goto(origin + "/vocabulary.html?local=1", wait_until="domcontentloaded")
        page.evaluate("""async () => {
            window.update = (await import('./vocabularyData.mjs')).updateVocabulary;
        }""")
    # Create valid data with the previous application's layout. A previous
    # client can write v2 even AFTER our newer page's final check.
    control.evaluate("""([legacy, data]) => localStorage.setItem(legacy, JSON.stringify(data))""",
                     [LEGACY, example_backup()["vocabulary"]])
    a.wait_for_function("key => localStorage.getItem(key) !== null", arg=LEGACY)
    assert a.evaluate("key => localStorage.getItem(key)", KEY) is None
    for iteration in range(10):
        control.evaluate("""async ([key, iteration]) => {
            await window.update(data => {
                const exam = data.exams[0];
                data.exams = ['a', 'b', 'keep-' + iteration].map(id => ({...exam, id}));
            });
            window.unlock = null;
            navigator.locks.request(key, () => new Promise(resolve => { window.unlock = resolve; }));
        }""", [KEY, iteration])
        control.wait_for_function("!!window.unlock")
        for page, target in ((a, "a"), (b, "b")):
            page.wait_for_function("""([key, iteration]) =>
                JSON.parse(localStorage.getItem(key))?.vocabulary.exams.at(-1).id === 'keep-' + iteration""",
                                   arg=[KEY, iteration])
            page.evaluate("""id => {
                window.result = null;
                window.update(data => {
                    data.exams = data.exams.filter(exam => exam.id !== id);
                }).then(() => {window.result = 'saved'}, err => {window.result = err.message});
            }""", target)
        control.wait_for_function("""async key =>
            (await navigator.locks.query()).pending.filter(l => l.name === key).length === 2""", arg=KEY)
        control.evaluate("window.unlock()")
        for page in (a, b):
            page.wait_for_function("window.result !== null")
            assert page.evaluate("window.result") == "saved"
        for page in (a, b, control):
            page.wait_for_function("""([key, iteration]) => {
                const left = JSON.parse(localStorage.getItem(key)).vocabulary.exams;
                return left.length === 1 && left[0].id === 'keep-' + iteration;
            }""", arg=[KEY, iteration], timeout=3000)
    old = context.new_page()
    old.goto(origin + "/backup.html?local=1")
    old.evaluate("""([legacy, data]) => {
        localStorage.setItem(legacy, JSON.stringify(data));
        localStorage.setItem('write_practice_vocabulary_v1', JSON.stringify(data));
    }""", [LEGACY, example_backup()["vocabulary"]])
    a.reload()
    assert a.evaluate("""async () => (await import('./vocabularyData.mjs')).readVocabulary()
        .exams.map(e => e.id)""") == ["keep-9"]
    context.close()


def upload(page, value):
    page.locator("#backupFile").set_input_files({
        "name": "family.json", "mimeType": "application/json",
        "buffer": json.dumps(value, ensure_ascii=False).encode()
    })
    page.locator("#restoreBackup").wait_for(state="visible")


def download(page):
    with page.expect_download() as event:
        page.locator("#downloadBackup").click()
    return json.loads(event.value.path().read_text(encoding="utf-8"))


def restore(page, value):
    upload(page, value)
    page.locator("#restoreBackup").click()
    expect(page.locator("#restoreNotice")).to_contain_text("還原完成")


def check_family(browser, origin):
    source = local_context(browser, origin)
    p = source.new_page()
    p.on("dialog", lambda dialog: dialog.accept())
    backup = origin + "/backup.html?local=1"
    review = origin + "/review.html?local=1"
    p.goto(backup)
    # Another user's records must never leak into a local backup.
    p.evaluate("""() => {
        localStorage.setItem('write_practice_children_v1:other', '[{"id":"Z","name":"OTHER_OWNER"}]');
        localStorage.setItem('write_practice_review_v1:other:Z', 'OTHER_OWNER');
    }""")
    restore(p, example_backup())
    p.goto(review)
    for index, (name, word) in enumerate([("哥哥", "晴天"), ("妹妹", "大山")]):
        p.locator("#childDetails").evaluate("el => el.open=true")
        p.locator("#childForm [name=name]").fill(name)
        p.locator("#childForm button").click()
        expect(p.locator("#reviewChild option:checked")).to_have_text(name)
        p.locator("#reviewQuestions input").nth(index).check()
        p.locator("#saveReviewGrade").click()
        expect(p.locator("#reviewHistory")).to_contain_text(word)
    p.goto(backup)
    full = download(p)
    assert full["version"] == 2 and "OTHER_OWNER" not in json.dumps(full)
    assert len(full["children"]) == 2 and len(full["attempts"]) == 2
    assert full["vocabulary"] == example_backup()["vocabulary"]
    assert full["writingRecords"] == example_backup()["writingRecords"]
    assert [item["word"] for attempt in full["attempts"] for item in attempt["items"] if item["wrong"]] == ["晴天", "大山"]
    source.close()

    dest = local_context(browser, origin)
    q = dest.new_page()
    q.on("dialog", lambda dialog: dialog.accept())
    q.goto(backup)
    # An orphaned older record must remain recoverable and visibly disclosed.
    orphan = json.loads(json.dumps(full))
    orphan["attempts"][0]["bookId"] = "former-class"
    upload(q, orphan)
    expect(q.locator("#restoreNotice")).to_contain_text("1 筆批改找不到原班級")
    q.reload()
    restore(q, full)
    q.reload()
    again = download(q)
    assert {**again, "exportedAt": None} == {**full, "exportedAt": None}
    q.goto(review)
    expect(q.locator("#reviewChild option:checked")).to_have_text("妹妹")
    expect(q.locator("#reviewHistory")).to_contain_text("大山")
    expect(q.locator("#reviewHistory")).not_to_contain_text("晴天")
    # Hold the writer while switching children. A fast grade/retake must
    # never use the previous child while the new selection is in flight.
    other = dest.new_page()
    other.goto(backup)
    other.evaluate("k => {navigator.locks.request(k, () => new Promise(r => {window.unlock = r}))}", KEY)
    other.wait_for_function("!!window.unlock")
    q.locator("#reviewChild").select_option(label="哥哥")
    expect(q.locator("#reviewWorkspace")).to_have_attribute("aria-busy", "true")
    expect(q.locator("#saveReviewGrade")).to_be_disabled()
    expect(q.locator("#retakeSubmit")).to_be_disabled()
    q.evaluate("document.querySelector('#gradeExamForm').requestSubmit()")
    other.evaluate("window.unlock()")
    expect(q.locator("#reviewChild option:checked")).to_have_text("哥哥")
    expect(q.locator("#reviewHistory")).to_contain_text("晴天")
    expect(q.locator("#reviewHistory")).not_to_contain_text("大山")
    q.wait_for_function("([k, oldId]) => JSON.parse(localStorage.getItem(k)).activeChildId !== oldId",
                        arg=[KEY, full["activeChildId"]])
    q.goto(backup)
    before = download(q)
    assert before["attempts"] == full["attempts"]
    upload(q, example_backup())
    expect(q.locator("#restoreNotice")).to_contain_text("孩子")
    q.locator("#restoreBackup").click()
    expect(q.locator("#restoreNotice")).to_contain_text("還原完成")
    after = download(q)
    assert all(after[k] == before[k] for k in ("activeChildId", "children", "attempts"))
    # A newer change after preview must invalidate even a well-formed file.
    upload(q, full)
    other.evaluate("""async () => {
        const {updateVocabulary} = await import('./vocabularyData.mjs');
        await updateVocabulary(data => { data.books[0].name = '另一頁'; });
    }""")
    q.wait_for_function("k => JSON.parse(localStorage.getItem(k)).vocabulary.books[0].name === '另一頁'", arg=KEY)
    q.locator("#restoreBackup").click()
    expect(q.locator("#restoreNotice")).to_contain_text("變更")
    current = q.evaluate("key => localStorage.getItem(key)", KEY)
    upload(q, full)
    q.evaluate("""key => {
        const set = Storage.prototype.setItem;
        Storage.prototype.setItem = function(k, value) {
            if (k === key) throw new DOMException('full', 'QuotaExceededError');
            return set.call(this, k, value);
        };
    }""", KEY)
    q.locator("#restoreBackup").click()
    expect(q.locator("#restoreNotice")).to_contain_text("保留")
    assert current == q.evaluate("key => localStorage.getItem(key)", KEY)
    dest.close()


if __name__ == "__main__":
    with preview() as origin, sync_playwright() as playwright:
        chrome = playwright.chromium.launch(channel=None if "--chromium" in sys.argv else "chrome", headless=True)
        try:
            print("Browser", chrome.version, flush=True)
            if "--storage-only" not in sys.argv:
                check_worksheets(chrome, origin)
                print("Worksheet pagination, grids, mobile width and invalidation passed", flush=True)
            check_lesson_grid(chrome, origin)
            print("Lesson switches and repeated previews preserved the correct draft", flush=True)
            check_writes(chrome, origin)
            print("Ten paired deletions retained, v1/v2 late writes isolated", flush=True)
            check_family(chrome, origin)
            print("Two-child grading, v2 round trip, v1 preservation, stale preview and quota failure passed")
            check_offline(chrome, origin)
        finally:
            chrome.close()
