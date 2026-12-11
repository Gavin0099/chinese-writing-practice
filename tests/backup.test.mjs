import { localLocks } from './helpers/local-locks.mjs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { backupCounts, backupSections, exportBackup, parseBackup, readBackupTarget, restoreBackup as restoreLocalBackup } from '../backupData.mjs';
import { makeExam } from '../examData.mjs';
import { confirmCourse, curriculumStorageKey, progressStorageKey, readProgress, writingStorageKey } from '../learningData.mjs';
import { localVocabularyStorageKey, makeBook, makeWord, vocabularyStorageKey } from '../vocabularyData.mjs';
const restoreBackup = (backup, expected, storage) => restoreLocalBackup(backup, expected, storage, localLocks);

const at = '2026-11-11T03:20:00.000Z';

function mockStorage(initial = {}) {
    const values = new Map(Object.entries(initial).map(([key, value]) => [key, JSON.stringify(value)]));
    return { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
        removeItem: key => values.delete(key) };
}

function sampleRecords() {
    const book = makeBook({ id: 'room', name: '備份驗收班', publisher: '康軒', year: 115, grade: 2, semester: 1, edition: '測試版' });
    const words = Array.from({ length: 30 }, (_, index) => makeWord({ id: `word-${index}`, bookId: book.id,
        lesson: index % 8 + 1, word: `${String.fromCodePoint(0x4e00 + index)}天`, pronunciation: 'ㄨ ㄊㄧㄢ',
        blanks: [2], confirmed: true }));
    const exam = makeExam({ id: 'exam', createdAt: at, book, words, from: 1, to: 8, count: 15, seed: 'recovery' });
    const course = { academicYear: 115, publisher: '康軒', grade: 2, semester: 1, sourceVersion: 'fixture', expectedLessons: [8] };
    const progress = confirmCourse(readProgress(null), course, 8);
    return { [vocabularyStorageKey]: { books: [book], words, exams: [exam] }, [progressStorageKey]: progress,
        [writingStorageKey]: { 天: [{ status: 'missing_strokes', at }, { status: 'can_write', at }] } };
}

test('backup round trip restores 30 words, the saved 15-question exam, progress and writing history', async () => {
    const original = sampleRecords();
    const firstSource = original[vocabularyStorageKey].exams[0].questions[0].sources[0].id;
    const changed = original[vocabularyStorageKey].words.find(entry => entry.id === firstSource);
    changed.id = 'replacement-word';
    const from = mockStorage({ ...original, [curriculumStorageKey]: [{ contents: 'local textbook data' }] });
    const backup = exportBackup(from);
    assert.deepEqual(backupCounts(backup), { books: 1, words: 30, exams: 1, progress: 1, writing: 2 });
    const file = JSON.stringify(backup);
    assert.doesNotMatch(file, /local textbook data/);
    const to = mockStorage({ [curriculumStorageKey]: [{ contents: 'existing textbook data' }] });
    await restoreBackup(parseBackup(file), readBackupTarget(to), to);
    for (const [key, value] of Object.entries(original)) {
        assert.deepEqual(JSON.parse(to.getItem(key === vocabularyStorageKey ? localVocabularyStorageKey : key)), value);
    }
    assert.equal(to.getItem(vocabularyStorageKey), null);
    assert.deepEqual(JSON.parse(to.getItem(curriculumStorageKey)), [{ contents: 'existing textbook data' }]);
});

test('backup and cloud validation keep a long class curriculum identifier and the earlier exam snapshot', () => {
    const original = sampleRecords();
    const { books, words, exams } = original[vocabularyStorageKey];
    const previousExam = structuredClone(exams[0]);
    const version = 'b'.repeat(64);
    books[0].curriculumSourceVersion = version;
    const backup = exportBackup(mockStorage(original));
    const restored = parseBackup(JSON.stringify(backup)).vocabulary;
    assert.equal(restored.books[0].curriculumSourceVersion, version);
    assert.equal(restored.books[0].edition, '測試版');
    assert.deepEqual(restored.words, words);
    assert.deepEqual(restored.exams, [previousExam]);
    assert.throws(() => makeBook({ ...books[0], curriculumSourceVersion: '' }), /教材版本識別/);
});

test('backup round trip preserves legacy, explicit character, zhuyin and mixed exam snapshots', async () => {
    const original = sampleRecords();
    const { books: [book], words, exams } = original[vocabularyStorageKey];
    exams.push({ ...exams[0], id: 'explicit-character', examType: 'character' });
    for (const examType of ['zhuyin', 'mixed']) {
        exams.push(makeExam({ id: examType, createdAt: at, book, words, from: 1, to: 8, count: 2,
            seed: 'mode-recovery', examType }));
    }

    const backup = exportBackup(mockStorage(original));
    const target = mockStorage();
    await restoreBackup(parseBackup(JSON.stringify(backup)), readBackupTarget(target), target);
    const stored = JSON.parse(target.getItem(localVocabularyStorageKey)).exams;
    assert.deepEqual(stored, exams);
    assert.equal(Object.hasOwn(stored[0], 'examType'), false);
    assert.equal(Object.hasOwn(stored[0].questions[0], 'target'), false);
    assert.deepEqual(new Set(stored[3].questions.map(question => question.target)), new Set(['character', 'zhuyin']));
});

test('backup rejects invalid exam types and targets before restoring any data', async () => {
    const storage = mockStorage(sampleRecords());
    const before = readBackupTarget(storage);
    const valid = exportBackup(storage);
    for (const examType of ['other', null, ['mixed']]) {
        const invalid = structuredClone(valid);
        invalid.vocabulary.exams[0].examType = examType;
        assert.throws(() => parseBackup(JSON.stringify(invalid)), /測驗類型/);
        await assert.rejects(() => restoreBackup(invalid, before, storage), /測驗類型/);
    }
    for (const target of ['mixed', null, ['character']]) {
        const invalid = structuredClone(valid);
        invalid.vocabulary.exams[0].questions[0].target = target;
        assert.throws(() => parseBackup(JSON.stringify(invalid)), /題目類型/);
        await assert.rejects(() => restoreBackup(invalid, before, storage), /題目類型/);
    }
    assert.deepEqual(readBackupTarget(storage), before);
});

test('rejects a bad version, incorrect blank position and dangling class before touching storage', async () => {
    const storage = mockStorage(sampleRecords());
    const before = readBackupTarget(storage);
    const backup = exportBackup(storage);
    assert.throws(() => parseBackup(JSON.stringify({ ...backup, version: 100 })), /相容備份檔/);
    assert.throws(() => parseBackup('{'), /無法讀取/);
    const invalidQuestion = structuredClone(backup);
    invalidQuestion.vocabulary.exams[0].questions[0].blanks = [3];
    await assert.rejects(() => restoreBackup(invalidQuestion, before, storage), /挖空字/);
    const invalidBook = structuredClone(backup);
    invalidBook.vocabulary.words[0].bookId = 'missing';
    await assert.rejects(() => restoreBackup(invalidBook, before, storage), /無法對應/);
    assert.deepEqual(readBackupTarget(storage), before);
});

test('a failed restore rolls back an earlier successful write and keeps unrelated data', async () => {
    const original = sampleRecords();
    const target = mockStorage({ ...original, [curriculumStorageKey]: [{ contents: 'separate' }] });
    const before = readBackupTarget(target);
    const backup = exportBackup(mockStorage());
    const write = target.setItem;
    let count = 0;
    target.setItem = (key, value) => {
        if (++count === 2) throw new Error('simulated quota limit');
        write(key, value);
    };
    await assert.rejects(() => restoreBackup(backup, before, target), /原有資料已保留/);
    assert.deepEqual(readBackupTarget(target), before);
    assert.deepEqual(JSON.parse(target.getItem(curriculumStorageKey)), [{ contents: 'separate' }]);
});

test('refuses to replace records written after the restore preview', async () => {
    const target = mockStorage();
    const before = readBackupTarget(target);
    const backup = exportBackup(mockStorage(sampleRecords()));
    target.setItem(writingStorageKey, JSON.stringify({ 天: [{ status: 'can_write', at }] }));
    await assert.rejects(() => restoreBackup(backup, before, target), /本機資料已變更/);
    assert.equal(target.getItem(vocabularyStorageKey), null);
    assert.equal(target.getItem(localVocabularyStorageKey), null);
    assert.deepEqual(JSON.parse(target.getItem(writingStorageKey)), { 天: [{ status: 'can_write', at }] });
});

test('Option A unchanged v1 backup restores into v2 under its lock even when legacy data is identical', async () => {
    const original = sampleRecords(), storage = mockStorage(original);
    const backup = parseBackup(JSON.stringify(exportBackup(storage)));
    const expected = readBackupTarget(storage), legacy = storage.getItem(vocabularyStorageKey);
    assert.equal(backupSections.vocabulary, 'write_practice_vocabulary_v1');
    assert.equal(backup.version, 1);
    assert.deepEqual(Object.keys(backup), ['format', 'version', 'exportedAt', 'vocabulary', 'teachingProgress', 'writingRecords']);
    assert.doesNotMatch(JSON.stringify(backup), /write_practice_vocabulary_v2/);
    assert.equal(storage.getItem(localVocabularyStorageKey), null);
    let held = false;
    const getItem = storage.getItem, setItem = storage.setItem;
    storage.getItem = key => { assert.equal(held, true); return getItem(key); };
    storage.setItem = (key, value) => {
        assert.equal(held, true);
        assert.equal(key, 'write_practice_vocabulary_v2');
        setItem(key, value);
    };
    await restoreLocalBackup(backup, expected, storage, { async request(key, options, operation) {
        assert.equal(key, 'write_practice_vocabulary_v2');
        assert.deepEqual(options, { mode: 'exclusive' });
        held = true;
        try { return await operation(); } finally { held = false; }
    } });
    storage.getItem = getItem;
    assert.equal(storage.getItem(vocabularyStorageKey), legacy);
    assert.deepEqual(JSON.parse(storage.getItem(localVocabularyStorageKey)), original[vocabularyStorageKey]);
});

test('Option A v1 backup restored into v2 stays authoritative after an unlocked old-tab v1 write', async () => {
    const records = sampleRecords(), storage = mockStorage(records);
    const legacy = storage.getItem(vocabularyStorageKey);
    const backup = exportBackup(storage);
    backup.vocabulary.exams = [];
    await restoreBackup(parseBackup(JSON.stringify(backup)), readBackupTarget(storage), storage);
    assert.equal(storage.getItem(vocabularyStorageKey), legacy);
    const v2 = storage.getItem(localVocabularyStorageKey);
    assert.deepEqual(JSON.parse(v2), backup.vocabulary);
    const expected = readBackupTarget(storage);
    storage.setItem(vocabularyStorageKey, JSON.stringify({ books: [], words: [], exams: records[vocabularyStorageKey].exams }));
    assert.deepEqual(readBackupTarget(storage), expected);
    assert.equal(storage.getItem(localVocabularyStorageKey), v2);
    const exported = exportBackup(storage);
    assert.deepEqual(exported, { ...backup, exportedAt: exported.exportedAt });
    // Ignored v1 writes must not invalidate a current v2 restore preview.
    await restoreBackup(backup, expected, storage);
    assert.equal(storage.getItem(localVocabularyStorageKey), v2);
});

test('Option A failed restore restores the physical v2 destination and never writes legacy v1', async () => {
    for (const hasV2 of [false, true]) {
        const records = sampleRecords();
        const storage = mockStorage({ ...records, ...(hasV2 && { [localVocabularyStorageKey]: records[vocabularyStorageKey] }) });
        const expected = readBackupTarget(storage);
        const legacy = storage.getItem(vocabularyStorageKey), previous = storage.getItem(localVocabularyStorageKey);
        const backup = exportBackup(mockStorage(records));
        backup.vocabulary = { books: [], words: [], exams: [] };
        // Vocabulary shrinks (or creates a small v2); writing history grows, so
        // the space-saving order commits v2 before the injected later failure.
        backup.writingRecords = { 天: Array.from({ length: 100 }, () => ({ status: 'can_write', at })) };
        const setItem = storage.setItem;
        let failed = false, vocabularyWritten = false;
        storage.setItem = (key, value) => {
            assert.notEqual(key, 'write_practice_vocabulary_v1');
            if (key === 'write_practice_vocabulary_v2') vocabularyWritten = true;
            else if (!failed) {
                assert.equal(vocabularyWritten, true, 'failure must occur after the v2 write');
                failed = true;
                throw new Error('quota after vocabulary write');
            }
            return setItem(key, value);
        };
        await assert.rejects(restoreBackup(backup, expected, storage), /原有資料已保留/);
        assert.equal(failed, true);
        assert.equal(storage.getItem(localVocabularyStorageKey), previous);
        assert.equal(storage.getItem(vocabularyStorageKey), legacy);
        assert.deepEqual(readBackupTarget(storage), expected);
    }
});
