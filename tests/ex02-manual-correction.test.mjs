import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';
import * as examData from '../examData.mjs';
import * as vocabulary from '../vocabularyData.mjs';
import { formatCloudSaveNotice, openFamilyStorage } from '../cloudStorage.mjs';
import { NodeDouble } from './helpers/vocabulary-page.mjs';
import { createLocks } from './helpers/local-locks.mjs';

// Fixed expectations from the owner's EX-02 acceptance criteria; DOM and RPC
// doubles exercise the page entry, not browser layout or physical printing.
const book = { id: 'b', name: '校正班', publisher: '康軒', year: 115, grade: 2, semester: 1, edition: '' };
const question = { word: '晴天', pronunciation: ['ㄑㄧㄥˊ', 'ㄊㄧㄢ'], blanks: [1],
    sources: [{ id: 'w', lesson: 1 }], target: 'zhuyin' };
const exam = { id: 'e', book, from: 1, to: 1, count: 2, seed: 'ex02', examType: 'mixed',
    createdAt: '2026-11-29T00:00:00.000Z', questions: [question, { ...question }] };
const correction = { word: '雨天', pronunciation: 'ㄩˇ ㄊㄧㄢ', blanks: [2] };
const clean = value => JSON.parse(JSON.stringify(value));
const walk = node => [node, ...node.children.flatMap(walk)];

test('EX-02 correction reuses word/zhuyin validation and preserves immutable metadata', () => {
    const original = clean(exam);
    Object.freeze(original.questions[0]); Object.freeze(original.questions); Object.freeze(original);
    const next = examData.correctExamQuestion(original, 0, { ...correction, blanks: [2, 1] });
    assert.deepEqual(next.questions[0], { ...question, ...correction, pronunciation: ['ㄩˇ', 'ㄊㄧㄢ'], blanks: [1, 2] });
    assert.notEqual(next, original);
    assert.notEqual(next.questions, original.questions);
    assert.equal(next.questions[1], original.questions[1]);
    assert.deepEqual(original, exam);
    assert.deepEqual({ ...next, questions: original.questions }, original);
    const normalized = examData.correctExamQuestion(exam, 0, { word: ' 媽媽 ', pronunciation: 'ㄇㄚˉ ㄇㄚ˙', blanks: [1] });
    assert.deepEqual(normalized.questions[0].pronunciation, ['ㄇㄚ', '˙ㄇㄚ']);
});

test('EX-02 rejects empty/invalid words and incomplete or invalid zhuyin', () => {
    for (const word of ['', '  ', null, 'abc']) {
        assert.throws(() => examData.correctExamQuestion(exam, 0, { ...correction, word }), /詞語/);
    }
    for (const pronunciation of ['', 'ㄩˇ', 'ㄩˇ ㄊㄧㄢ ㄊㄧㄢ', '雨 天', null]) {
        assert.throws(() => examData.correctExamQuestion(exam, 0, { ...correction, pronunciation }), /注音/);
    }
    // A supplementary Han character counts as one code point, not two UTF-16 units.
    assert.equal(examData.correctExamQuestion(exam, 0, { word: '𠮷天', pronunciation: 'ㄐㄧˊ ㄊㄧㄢ', blanks: [2] }).questions[0].word, '𠮷天');
    assert.throws(() => examData.correctExamQuestion(exam, 0, { word: '𠮷天', pronunciation: 'ㄐㄧˊ ㄊㄧㄢ', blanks: [3] }), /位置/);
});

test('EX-02 rejects invalid blanks and indices without mutating exam', () => {
    const before = clean(exam);
    for (const blanks of [[], [0], [3], [-1], [1.5], ['1'], [NaN], [1, 1], null]) {
        assert.throws(() => examData.correctExamQuestion(exam, 0, { ...correction, blanks }), /挖空/);
    }
    for (const index of [-1, 2, 0.5, '0', NaN]) {
        assert.throws(() => examData.correctExamQuestion(exam, index, correction), /題/);
        assert.throws(() => examData.removeExamQuestion(exam, index), /題/);
    }
    assert.deepEqual(exam, before);
});

test('EX-02 removal updates count immutably and cannot remove last question', () => {
    const next = examData.removeExamQuestion(exam, 0);
    assert.equal(next.count, 1);
    assert.deepEqual(next.questions, [exam.questions[1]]);
    assert.equal(next.questions[0], exam.questions[1]);
    assert.equal(exam.questions.length, 2);
    assert.throws(() => examData.removeExamQuestion(next, 0), /最後一題/);
});

const html = await readFile(new URL('../exam.html', import.meta.url), 'utf8');
const css = await readFile(new URL('../exam.css', import.meta.url), 'utf8');
const source = (await readFile(new URL('../exam.mjs', import.meta.url), 'utf8'))
    .replace(/^import\s+\{[^}]+\}\s+from\s+'[^']+';/gm, '');
class Element extends NodeDouble {
    constructor(tag) {
        super(tag);
        this.className = '';
        this.style = { setProperty: (key, value) => { this.style[key] = value; } };
        this.classList.add = name => { this.className += ` ${name}`; };
    }
    querySelector(selector) { return walk(this).slice(1).find(node => node.tag === selector); }
}
async function boot(record = exam, options = {}) {
    const state = { books: [book], words: [], exams: [clean(record), { ...clean(exam), id: 'sibling' }] };
    const values = options.values ?? new Map([[vocabulary.vocabularyStorageKey, JSON.stringify(state)]]);
    const storage = options.storage ?? { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) };
    const nodes = new Map([...html.matchAll(/<([\w-]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g)]
        .map(([, tag, attrs, id]) => { const node = new Element(tag); node.hidden = /\shidden(?:\s|$)/.test(attrs); return [id, node]; }));
    const get = id => nodes.get(id);
    await runInNewContext(`(async () => {${source}\n})()`, {
        ...vocabulary, ...examData, DOMException, URLSearchParams,
        document: { getElementById: get, createElement: tag => new Element(tag) },
        location: { search: `?id=e${options.part ? `&part=${options.part}` : ''}` }, window: { print() {} },
        openPageStorage: async () => options.cloud ?? null, cloudPageUrl: path => path, formatCloudSaveNotice,
        readVocabulary: (supplied = storage, opts) => vocabulary.readVocabulary(supplied, opts),
        updateVocabulary: update => vocabulary.updateVocabulary(update, storage, options.locks === undefined ? createLocks() : options.locks)
    });
    assert.equal(get('previewError').textContent, '');
    const forms = () => get('correctionQuestions').children;
    return { get, values, storage, forms, state,
        read: () => vocabulary.readVocabulary(storage),
        async apply(index, changes = correction) {
            const form = forms()[index];
            for (const input of walk(form).filter(node => node.tag === 'input')) {
                input.value = input.name === 'blanks' ? changes.blanks.join(', ') : changes[input.name];
            }
            await form.fire('submit');
        },
        async remove(index) { await walk(forms()[index]).find(node => node.textContent === '刪除這題').fire('click'); }
    };
}
const lists = ui => ui.get('examPages').children.map(page => walk(page).find(node => node.tag === 'ol'));
const footers = ui => ui.get('examPages').children.map(page => walk(page).find(node => node.tag === 'footer').children.map(node => node.textContent));

test('EX-02 toggle and apply update worksheet and answer without saving; invalid input retains preview', async () => {
    const ui = await boot();
    assert.equal(ui.get('correctionPanel').hidden, true);
    await ui.get('toggleCorrection').fire('click');
    assert.equal(ui.get('correctionPanel').hidden, false);
    assert.equal(ui.get('toggleCorrection').attributes.get('aria-expanded'), 'true');
    const before = ui.values.get(vocabulary.vocabularyStorageKey);
    await ui.apply(0);
    const pages = ui.get('examPages').children;
    assert.equal(pages.length, 2);
    assert.deepEqual(walk(pages[1]).filter(node => node.className === 'exam-grid').map(node => node.textContent), ['雨', '天', '晴', '天']);
    assert.equal(walk(pages[0]).filter(node => node.className.includes('exam-zhuyin-blank')).length, 2);
    assert.match(ui.get('correctionStatus').textContent, /尚未儲存/);
    assert.equal(ui.values.get(vocabulary.vocabularyStorageKey), before);
    assert.equal(ui.values.has(vocabulary.localVocabularyStorageKey), false);
    await ui.apply(0, { ...correction, pronunciation: 'ㄩˇ' });
    assert.match(ui.get('correctionStatus').textContent, /注音/);
    assert.equal(ui.get('examPages').children[0], pages[0]);
    await ui.get('toggleCorrection').fire('click');
    assert.equal(ui.get('correctionPanel').hidden, true);
});

test('EX-02 recomputes 15/12 pagination, columns, numbering and footers after correction and deletion', async () => {
    const many = { ...exam, count: 16, questions: Array.from({ length: 16 }, () => clean(question)) };
    const ui = await boot(many);
    assert.deepEqual(lists(ui).map(list => list.children.length), [15, 1, 15, 1]);
    assert.match(lists(ui)[0].className, /short-questions/);
    assert.equal(lists(ui)[0].style['--column-rows'], '8');
    await ui.apply(0, { word: '一二三四五六七八九', pronunciation: 'ㄧ ㄦˋ ㄙㄢ ㄙˋ ㄨˇ ㄌㄧㄡˋ ㄑㄧ ㄅㄚ ㄐㄧㄡˇ', blanks: [9] });
    assert.deepEqual(lists(ui).map(list => list.children.length), [12, 4, 12, 4]);
    assert.equal(lists(ui)[0].className.includes('short-questions'), false);
    assert.deepEqual(footers(ui), [['16 題', '第 1／2 頁'], ['16 題', '第 2／2 頁'], ['16 題', '第 1／2 頁'], ['16 題', '第 2／2 頁']]);
    await ui.remove(0);
    assert.deepEqual(lists(ui).map(list => list.children.length), [15, 15]);
    assert.deepEqual(lists(ui)[0].children.map(node => node.dataset.number), ['1','2','3','4','5','6','7','8','9','10','11','12','13','14','15']);
    assert.deepEqual(footers(ui), [['15 題', '第 1／1 頁'], ['15 題', '第 1／1 頁']]);
    assert.match(ui.get('examSummary').textContent, /15 題/);
});

test('EX-02 selected parts remain selected and removing last question is disabled', async () => {
    for (const part of ['questions', 'answers']) {
        const ui = await boot(exam, { part });
        await ui.remove(0);
        assert.equal(ui.get('examPages').children.length, 1);
        assert.equal(walk(ui.forms()[0]).find(node => node.textContent === '刪除這題').disabled, true);
        await ui.remove(0);
        assert.match(ui.get('correctionStatus').textContent, /最後一題/);
        assert.match(ui.get('examSummary').textContent, /1 題/);
    }
});

test('EX-02 short layout is recalculated at eight/seven questions and five/four characters', async () => {
    const ui = await boot({ ...exam, count: 8, questions: Array.from({ length: 8 }, () => clean(question)) });
    assert.match(lists(ui)[0].className, /short-questions/);
    await ui.apply(0, { word: '一二三四五', pronunciation: 'ㄧ ㄦˋ ㄙㄢ ㄙˋ ㄨˇ', blanks: [1] });
    assert.equal(lists(ui)[0].className.includes('short-questions'), false);
    await ui.apply(0);
    assert.match(lists(ui)[0].className, /short-questions/);
    await ui.remove(7);
    assert.equal(lists(ui)[0].className.includes('short-questions'), false);
    assert.equal(lists(ui)[0].children.length, 7);
});

test('EX-02 pending cloud save prevents duplicate writes and reports queued outcome honestly', async () => {
    let release;
    let writes = 0;
    let raw = JSON.stringify({ books: [book], words: [], exams: [clean(exam)] });
    const cloud = { getItem: key => { assert.equal(key, vocabulary.vocabularyStorageKey); return raw; },
        async setItem(key, value) {
            assert.equal(key, vocabulary.vocabularyStorageKey); writes++;
            await new Promise(resolve => { release = resolve; });
            raw = value; return { status: 'queued' };
        } };
    const ui = await boot(exam, { cloud }); await ui.apply(0);
    const pending = ui.get('saveCorrections').fire('click');
    assert.equal(ui.get('saveCorrections').disabled, true);
    assert.equal(ui.get('correctionPanel').inert, true);
    await ui.get('saveCorrections').fire('click');
    assert.equal(writes, 1);
    release(); await pending;
    assert.equal(JSON.parse(raw).exams[0].questions[0].word, '雨天');
    assert.match(ui.get('correctionStatus').textContent, /暫存於本機.*待連線/);
    assert.equal(ui.get('saveCorrections').disabled, false);
});

test('EX-02 correction structure and controls are explicitly hidden in print and absent from A4 pages', async () => {
    assert.match(html, /id="examControls"[\s\S]*id="toggleCorrection"[\s\S]*<\/section>/);
    assert.match(html, /id="correctionPanel" class="panel no-print"/);
    assert.match(html, /id="correctionStatus" role="status" aria-live="polite"/);
    assert.match(css, /@media print\s*\{\s*[^{}]*#examControls[^{}]*\.no-print[^{}]*#correctionPanel\s*\{\s*display: none !important/);
    const ui = await boot();
    assert.equal(walk(ui.get('examPages')).some(node => ['input', 'button', 'form', 'fieldset'].includes(node.tag)), false);
});

test('EX-02 local save re-reads under exclusive local lock and preserves legacy and concurrent unrelated edits', async () => {
    let held = false;
    const locks = { async request(key, options, callback) {
        assert.equal(key, vocabulary.localVocabularyStorageKey); assert.equal(options.mode, 'exclusive');
        held = true; try { return await callback(); } finally { held = false; }
    } };
    const ui = await boot(exam, { locks });
    const legacy = ui.values.get(vocabulary.vocabularyStorageKey);
    await ui.apply(0);
    const concurrent = { ...ui.state, books: [book, { ...book, id: 'new' }] };
    ui.values.set(vocabulary.previousLocalVocabularyStorageKey, JSON.stringify(concurrent));
    const write = ui.storage.setItem;
    ui.storage.setItem = (key, value) => { assert.equal(held, true); assert.equal(key, vocabulary.localVocabularyStorageKey); write(key, value); };
    await ui.get('saveCorrections').fire('click');
    assert.equal(ui.read().exams[0].questions[0].word, '雨天');
    assert.deepEqual(ui.read().exams[1], concurrent.exams[1]);
    assert.deepEqual(ui.read().books, concurrent.books);
    assert.equal(ui.values.get(vocabulary.vocabularyStorageKey), legacy);
    assert.match(ui.get('correctionStatus').textContent, /已儲存/);
    const reopened = await boot(null, { values: ui.values });
    assert.equal(walk(reopened.forms()[0]).find(node => node.name === 'word').value, '雨天');
});

test('EX-02 stale local tab cannot resurrect a question deleted and saved by another tab', async () => {
    const locks = createLocks();
    const tabA = await boot(exam, { locks });
    const tabB = await boot(exam, { values: tabA.values, locks });
    await tabA.remove(1);
    await tabA.get('saveCorrections').fire('click');
    assert.match(tabA.get('correctionStatus').textContent, /已儲存/);
    assert.equal(tabA.read().exams[0].count, 1);
    assert.deepEqual(tabA.read().exams[0].questions, [question]);
    const saved = tabA.values.get(vocabulary.localVocabularyStorageKey);

    await tabB.apply(0);
    await tabB.get('saveCorrections').fire('click');
    assert.equal(tabB.get('correctionStatus').textContent, '這份考卷已在其他分頁修改或刪除，請重新載入後再儲存。');
    assert.equal(tabB.get('correctionStatus').hasAttribute('data-error'), true);
    assert.equal(tabB.values.get(vocabulary.localVocabularyStorageKey), saved);
    assert.equal(tabB.read().exams[0].count, 1);
    assert.deepEqual(tabB.read().exams[0].questions, [question]);
});

test('EX-02 stale local tab cannot overwrite a correction saved by another tab', async () => {
    const locks = createLocks();
    const tabA = await boot(exam, { locks });
    const tabB = await boot(exam, { values: tabA.values, locks });
    await tabA.apply(0);
    await tabA.get('saveCorrections').fire('click');
    assert.match(tabA.get('correctionStatus').textContent, /已儲存/);
    assert.equal(tabA.read().exams[0].questions[0].word, '雨天');
    const saved = tabA.values.get(vocabulary.localVocabularyStorageKey);

    await tabB.apply(1, { word: '雪天', pronunciation: 'ㄒㄩㄝˇ ㄊㄧㄢ', blanks: [1] });
    await tabB.get('saveCorrections').fire('click');
    assert.equal(tabB.get('correctionStatus').textContent, '這份考卷已在其他分頁修改或刪除，請重新載入後再儲存。');
    assert.equal(tabB.get('correctionStatus').hasAttribute('data-error'), true);
    assert.equal(tabB.values.get(vocabulary.localVocabularyStorageKey), saved);
    assert.deepEqual(tabB.read().exams[0].questions, [
        { ...question, word: '雨天', pronunciation: ['ㄩˇ', 'ㄊㄧㄢ'], blanks: [2] }, question
    ]);
});

test('EX-02 local snapshot advances so the same tab can save a second correction', async () => {
    const ui = await boot();
    await ui.apply(0);
    await ui.get('saveCorrections').fire('click');
    assert.match(ui.get('correctionStatus').textContent, /已儲存/);
    assert.equal(ui.read().exams[0].questions[0].word, '雨天');

    await ui.apply(1, { word: '雪天', pronunciation: 'ㄒㄩㄝˇ ㄊㄧㄢ', blanks: [1] });
    await ui.get('saveCorrections').fire('click');
    assert.match(ui.get('correctionStatus').textContent, /已儲存/);
    assert.equal(ui.get('correctionStatus').hasAttribute('data-error'), false);
    assert.deepEqual(ui.read().exams[0].questions, [
        { ...question, word: '雨天', pronunciation: ['ㄩˇ', 'ㄊㄧㄢ'], blanks: [2] },
        { ...question, word: '雪天', pronunciation: ['ㄒㄩㄝˇ', 'ㄊㄧㄢ'], blanks: [1] }
    ]);
});

test('EX-02 local no-lock/quota failures retain edits for retry and never resurrect deleted exam', async () => {
    const ui = await boot(exam, { locks: null });
    await ui.apply(0);
    await ui.get('saveCorrections').fire('click');
    assert.match(ui.get('correctionStatus').textContent, /Web Locks/);
    assert.equal(ui.values.has(vocabulary.localVocabularyStorageKey), false);
    const retry = await boot(); await retry.apply(0);
    const write = retry.storage.setItem;
    retry.storage.setItem = () => { throw new DOMException('quota', 'QuotaExceededError'); };
    await retry.get('saveCorrections').fire('click');
    assert.match(retry.get('correctionStatus').textContent, /無法儲存/);
    assert.equal(retry.get('saveCorrections').disabled, false);
    retry.storage.setItem = write;
    await retry.get('saveCorrections').fire('click');
    assert.equal(retry.read().exams[0].questions[0].word, '雨天');
    await vocabulary.updateVocabulary(data => { data.exams = []; }, retry.storage, createLocks());
    await retry.get('saveCorrections').fire('click');
    assert.equal(retry.get('correctionStatus').textContent, '這份考卷已在其他分頁修改或刪除，請重新載入後再儲存。');
    assert.deepEqual(retry.read().exams, []);
});

test('EX-02 cloud saves through v1 expected-revision RPC and rejects stale correction', async () => {
    let revision = 4;
    let saved = { format: 'chinese-writing-practice-backup', version: 1, exportedAt: exam.createdAt,
        vocabulary: { books: [book], words: [], exams: [clean(exam)] },
        teachingProgress: { activeKey: null, records: [] }, writingRecords: {} };
    const requests = [];
    const client = {
        auth: { async getSession() { return { data: { session: { user: { id: 'family' }, access_token: 'fixture' } } }; },
            onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; } },
        rpc(name, args) { return { async setHeader() {
            if (name === 'read_family_backup') return { data: { revision, backup: clean(saved) } };
            assert.equal(name, 'save_family_backup'); requests.push(args.p_expected_revision);
            if (args.p_expected_revision !== revision) return { error: { code: 'PT409' } };
            saved = clean(args.p_backup); return { data: ++revision };
        } }; }
    };
    const cloud = await openFamilyStorage(client);
    const keys = [];
    const adapter = { getItem: key => cloud.getItem(key), setItem: (key, value) => { keys.push(key); return cloud.setItem(key, value); } };
    const ui = await boot(exam, { cloud: adapter, locks: null });
    await ui.apply(0); await ui.get('saveCorrections').fire('click');
    assert.equal(saved.vocabulary.exams[0].questions[0].word, '雨天');
    assert.deepEqual(keys, ['write_practice_vocabulary_v1']);
    assert.match(ui.get('correctionStatus').textContent, /已同步/);
    await ui.apply(1, { word: '雪天', pronunciation: 'ㄒㄩㄝˇ ㄊㄧㄢ', blanks: [1] });
    await ui.get('saveCorrections').fire('click');
    assert.deepEqual(saved.vocabulary.exams[0].questions, [
        { ...question, word: '雨天', pronunciation: ['ㄩˇ', 'ㄊㄧㄢ'], blanks: [2] },
        { ...question, word: '雪天', pronunciation: ['ㄒㄩㄝˇ', 'ㄊㄧㄢ'], blanks: [1] }
    ]);
    assert.match(ui.get('correctionStatus').textContent, /已同步/);
    assert.deepEqual(requests, [4, 5]);
    const before = clean(saved); revision++;
    await ui.remove(0); await ui.get('saveCorrections').fire('click');
    assert.deepEqual(saved, before);
    assert.deepEqual(requests, [4, 5, 6]);
    assert.match(ui.get('correctionStatus').textContent, /另一個裝置/);
    assert.equal(ui.get('correctionPanel').inert, false);
    cloud.close();
});
