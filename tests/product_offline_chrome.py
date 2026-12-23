"""Exercise the public page, IndexedDB and timers against a local revisioned test double."""
from playwright.sync_api import expect

# Persist only synthetic server state between page loads. No external requests.
SDK = """
export function createClient() {
    const store = localStorage;
    const user = { id: 'fixture', is_anonymous: false };
    const session = { user };
    const revision = () => Number(store.testRevision || 0);
    function request(name, args) {
        if (name === 'read_family_backup') {
            return {data: {revision: revision(), backup: JSON.parse(store.testBackup || 'null')}};
        }
        if (name !== 'save_family_backup') throw new Error('unexpected request: ' + name);
        store.testCalls = String(Number(store.testCalls || 0) + 1);
        if (store.testFailure === 'before') throw new TypeError('Failed to fetch');
        if (args.p_expected_revision !== revision()) return {error: {code: 'PT409', status: 409}};
        store.testRevision = String(revision() + 1);
        store.testBackup = JSON.stringify({...args.p_backup, exportedAt: new Date().toISOString()});
        if (store.testFailure === 'after') throw new TypeError('Failed to fetch');
        return {data: revision()};
    }
    return {
        auth: {
            getSession: async () => ({data: {session}}),
            onAuthStateChange: () => ({data: {subscription: {unsubscribe() {}}}})
        },
        rpc(name, args) {
            return {
                setHeader() { return this; },
                abortSignal() { return this; },
                then(ok, fail) { return Promise.resolve().then(() => request(name, args)).then(ok, fail); }
            };
        }
    };
}
"""

READ = """() => new Promise((resolve, reject) => {
    const request = indexedDB.open('offline-queue');
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
        const db = request.result;
        const read = db.transaction('queue').objectStore('queue').get('offline-family-sync:fixture');
        read.onsuccess = () => { resolve(JSON.parse(read.result)); db.close(); };
        read.onerror = () => reject(read.error);
    };
})"""


def check_offline(browser, origin):
    def route(request):
        url = request.request.url
        if url.startswith(origin + "/"):
            request.continue_()
        elif url.startswith("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@"):
            request.fulfill(content_type="text/javascript", body=SDK, headers={"Access-Control-Allow-Origin": "*"})
        else:
            request.abort()

    for scenario in ("offline", "lost-response", "conflict"):
        context = browser.new_context()
        context.set_default_timeout(8000)
        context.route("**/*", route)
        context.add_init_script("""
            localStorage.setItem('write_practice_supabase_settings',
                JSON.stringify({url: location.origin, key: 'example-only'}));
            Object.defineProperty(navigator, 'onLine', {get: () => localStorage.testFailure !== 'before'});
        """)
        url = origin + "/vocabulary.html?cloud=1&offline=1"
        p = context.new_page()
        p.goto(url)
        p.locator("#bookDetails").evaluate("el => el.open=true")
        p.locator("#bookForm [name=name]").fill("測試班")
        p.locator("#bookForm [name=publisher]").fill("自編")
        p.locator("#bookForm [name=year]").fill("115")
        p.evaluate("mode => { localStorage.testFailure = mode; }", "after" if scenario == "lost-response" else "before")
        p.locator("#bookForm button[type=submit]").click()
        expect(p.locator(".cloud-mode-status").first).to_contain_text("離線待同步")
        state = p.evaluate(READ)
        assert len(state["queue"]["pending"]) == 1
        payload = state["queue"]["pending"][0]["payload"]
        assert payload["version"] == 1 and "children" not in payload and "attempts" not in payload
        assert payload["vocabulary"]["books"][0]["name"] == "測試班"
        p.close()
        q = context.new_page()
        q.goto(url)
        expect(q.locator("#bookSelect")).to_contain_text("測試班")
        if scenario == "conflict":
            q.evaluate("""pending => {
                localStorage.testRevision = '1';
                pending.vocabulary.books[0].name = '另一部裝置';
                localStorage.testBackup = JSON.stringify(pending);
            }""", payload)
        # No online event. A reopened page must re-arm the persisted retry.
        q.evaluate("localStorage.removeItem('testFailure')")
        status = q.locator(".cloud-mode-status").first
        if scenario == "conflict":
            expect(status).to_contain_text("版本衝突", timeout=12000)
            q.reload()
            expect(status).to_contain_text("版本衝突")
            draft = q.evaluate(READ)["queue"]["conflictDraft"]
            assert draft["payload"]["vocabulary"]["books"][0]["name"] == "測試班"
            prompts = []

            def cancel(dialog):
                prompts.append(dialog.message)
                dialog.dismiss()

            q.on("dialog", cancel)
            for label in ("以本機草稿覆蓋雲端資料", "放棄這筆衝突草稿"):
                button = q.get_by_role("button", name=label)
                button.click()
                expect(button).to_be_enabled()
                assert q.evaluate(READ)["queue"]["conflictDraft"] == draft
            assert len(prompts) == 2 and all("雲端版本 1" in prompt for prompt in prompts)
            expected = "另一部裝置"
        else:
            expect(status).to_contain_text("（已同步）", timeout=12000)
            q.reload()
            expect(q.locator("#bookSelect")).to_contain_text("測試班")
            queue = q.evaluate(READ)["queue"]
            assert not queue["pending"] and not queue["conflictDraft"]
            expected = "測試班"
        assert q.evaluate("localStorage.testRevision") == "1"
        assert q.evaluate("JSON.parse(localStorage.testBackup).vocabulary.books[0].name") == expected
        assert int(q.evaluate("localStorage.testCalls")) >= 2
        print("IndexedDB and controlled RPC:", scenario, "passed", flush=True)
        context.close()
