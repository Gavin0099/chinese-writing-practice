import assert from 'node:assert/strict';
import { test } from 'node:test';
import { exportBackup } from '../backupData.mjs';
import { writingStorageKey } from '../learningData.mjs';
import { createOfflineRetry, openFamilyStorage } from '../cloudStorage.mjs';

test('queued retries wait until the deadline and are cancelled by terminal outcomes or stop', () => {
    let next = 0;
    const timers = new Map();
    let calls = 0;
    const retry = createOfflineRetry(() => { calls++; }, {
        now: () => 1000,
        schedule: (fn, delay) => { const id = ++next; timers.set(id, { fn, delay }); return id; },
        cancel: id => timers.delete(id)
    });
    retry.update({ status: 'queued', nextRetryAt: 1500 });
    assert.equal(timers.size, 1);
    assert.equal(timers.get(1).delay, 500);
    retry.update({ status: 'queued', nextRetryAt: 1800 });
    assert.equal(timers.size, 1);
    assert.equal(timers.get(2).delay, 800);
    retry.update({ status: 'conflict' });
    assert.equal(timers.size, 0);
    retry.update({ status: 'queued', nextRetryAt: 1000 });
    const fired = timers.get(3).fn;
    timers.delete(3);
    fired();
    assert.equal(calls, 1);
    retry.update({ status: 'queued', nextRetryAt: 2000 });
    const cancelled = timers.get(4).fn;
    retry.stop();
    cancelled(); // A callback already dispatched must still respect stop.
    retry.update({ status: 'queued', nextRetryAt: 2000 });
    assert.equal(calls, 1);
    assert.equal(timers.size, 0);
});

test('offline save keeps a transient session failure and timed-out request queued without retrying a conflict', async () => {
    const session = { user: { id: 'retry-test' } };
    const records = new Map();
    let now = 1000, authError, invalidBackup = false, saves = 0, readUnavailable = false;
    const client = {
        auth: {
            async getSession() { return { data: { session }, error: authError }; },
            onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
        },
        rpc(name) {
            if (name === 'read_family_backup' && readUnavailable) {
                return { setHeader: () => ({ status: 503, data: null, error: { message: 'Unavailable' } }) };
            }
            if (name === 'read_family_backup') return { setHeader: () => ({
                data: invalidBackup ? { revision: 2, backup: null }
                    : { revision: 1, backup: exportBackup({ getItem: () => null }, { local: false }) }
            }) };
            assert.equal(name, 'save_family_backup');
            return { setHeader: () => ({
                abortSignal(signal) {
                    assert.ok(signal instanceof AbortSignal);
                    saves++;
                    if (saves === 1) throw new DOMException('slow', 'TimeoutError');
                    if (saves === 2) return { status: 429, data: null, error: { message: 'Throttled' } };
                    return { status: 409, data: null, error: { message: 'Conflict' } };
                }
            }) };
        }
    };
    const store = await openFamilyStorage(client, undefined, undefined, {
        offline: true, now: () => now, newId: () => 'retry-op', baseDelayMs: 20,
        locks: { request: (key, opts, fn) => (fn ?? opts)() },
        storage: { getItem: key => records.get(key), setItem: (key, value) => records.set(key, value) }
    });
    try {
        authError = { status: 503 };
        const pending = await store.setItem(writingStorageKey, JSON.stringify({
            天: [{ status: 'can_write', at: '2026-11-25T00:00:00.000Z' }]
        }));
        assert.equal(pending.status, 'queued');
        assert.equal(saves, 0);
        authError = null;
        now = pending.nextRetryAt;
        const timedOut = await store.sync();
        assert.equal(timedOut.status, 'queued');
        assert.equal(saves, 1);
        now = timedOut.nextRetryAt;
        const throttled = await store.sync();
        assert.equal(throttled.status, 'queued');
        assert.equal(saves, 2);
        now = throttled.nextRetryAt;
        readUnavailable = true;
        const verifying = await store.sync();
        assert.equal(verifying.status, 'queued');
        assert.equal(saves, 3);
        now = verifying.nextRetryAt;
        readUnavailable = false;
        assert.equal((await store.sync()).status, 'conflict');
        assert.ok(store.conflictDraft);
        assert.equal(saves, 4);
        invalidBackup = true;
        await assert.rejects(store.readLatest(), /無法讀取雲端資料/);
        assert.ok(store.conflictDraft);
    } finally {
        await store.close();
    }
});
