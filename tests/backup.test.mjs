import { localLocks } from './helpers/local-locks.mjs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { backupCounts, backupSections, exportBackup, exportLocalBackup, parseBackup, updateLocalWorkspace, validateBackup, readBackupTarget, restoreBackup as restoreLocalBackup } from '../backupData.mjs';
import { makeExam } from '../examData.mjs';
import { confirmCourse, curriculumStorageKey, progressStorageKey, readProgress, writingStorageKey } from '../learningData.mjs';
import { localVocabularyStorageKey, makeBook, makeWord, previousLocalVocabularyStorageKey, updateVocabulary, vocabularyStorageKey } from '../vocabularyData.mjs';
import { activeChildKey, childrenKey, reviewPrefix } from '../localWorkspace.mjs';
import { gradeExam, readActiveChild, readAttempts, readChildren, recentWrongTerms, saveAttempt } from '../reviewData.mjs';
const restoreBackup = (backup, expected, storage) => restoreLocalBackup(backup, expected, storage, localLocks);

const at = '2026-11-11T03:20:00.000Z';

function mockStorage(initial = {}) {
    const values = new Map(Object.entries(initial).map(([key, value]) => [key, JSON.stringify(value)]));
    return { get length() { return values.size; }, key: index => [...values.keys()][index],
        getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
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
    const restored = exportLocalBackup(to);
    assert.deepEqual(restored.vocabulary, original[vocabularyStorageKey]);
    assert.deepEqual(restored.teachingProgress, original[progressStorageKey]);
    assert.deepEqual(restored.writingRecords, original[writingStorageKey]);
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
    const stored = JSON.parse(target.getItem(localVocabularyStorageKey)).vocabulary.exams;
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

test('a failed restore leaves every section and unrelated data intact', async () => {
    const original = sampleRecords();
    const target = mockStorage({ ...original, [curriculumStorageKey]: [{ contents: 'separate' }] });
    const before = readBackupTarget(target);
    const backup = exportBackup(mockStorage());
    target.setItem = key => {
        assert.equal(key, localVocabularyStorageKey);
        throw new Error('simulated quota limit');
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

function familyRecords() {
    const original = sampleRecords();
    const exam = original[vocabularyStorageKey].exams[0];
    const children = [{ id: 'first', name: '孩子甲' }, { id: 'second', name: '孩子乙' }];
    const attempts = [gradeExam(exam, [1, 4], { id: 'first-grade', at, childId: 'first' }),
        gradeExam(exam, [5], { id: 'second-grade', at, childId: 'second' })];
    const storage = mockStorage({ ...original, [childrenKey('local')]: children,
        [reviewPrefix('local') + attempts[0].id]: attempts[0], [reviewPrefix('local') + attempts[1].id]: attempts[1],
        [childrenKey('other-account')]: [{ id: 'private', name: 'PRIVATE-PROFILE' }], apiKey: 'PRIVATE-CREDENTIAL',
        [reviewPrefix('other-account') + 'other-grade']: { ...attempts[0], id: 'other-grade' } });
    storage.setItem(activeChildKey('local'), 'second');
    return { storage, original, children, attempts };
}

test('v2 export restores the entire local family with scoped grades and mistakes, excluding settings and account data', async () => {
    const { storage, original, children, attempts } = familyRecords();
    const backup = exportLocalBackup(storage);
    assert.equal(backup.version, 2);
    assert.equal(backupSections.vocabulary, vocabularyStorageKey);
    assert.throws(() => validateBackup(backup), /相容備份檔/);
    assert.equal(exportBackup(storage).version, 1);
    const file = JSON.stringify(backup);
    assert.doesNotMatch(file, /PRIVATE|other-grade|write_practice_/);
    assert.deepEqual(backupCounts(backup), { books: 1, words: 30, exams: 1, progress: 1, writing: 2,
        children: 2, attempts: 2, mistakes: 3 });
    const target = mockStorage({ [childrenKey('other-account')]: ['other-account-entry'] });
    await restoreBackup(parseBackup(file), readBackupTarget(target), target);
    assert.equal(readActiveChild(target, 'local'), 'second');
    assert.deepEqual(readChildren(target, 'local').slice(1), children);
    assert.deepEqual(readAttempts(target, 'local'), attempts);
    assert.deepEqual([...recentWrongTerms(attempts, 'room', 'second')], [attempts[1].items[4].word]);
    assert.equal(target.getItem(childrenKey('other-account')), '["other-account-entry"]');
    assert.deepEqual(exportLocalBackup(target).writingRecords, original[writingStorageKey]);
});

test('v3 first write prefers v2 and prevents a late v2 overwrite or an old-family restore from reviving data', async () => {
    const { storage, original, attempts } = familyRecords();
    const v2 = { ...original[vocabularyStorageKey], exams: [] };
    storage.setItem(previousLocalVocabularyStorageKey, JSON.stringify(v2));
    assert.deepEqual(exportLocalBackup(storage).vocabulary.exams, []);
    assert.equal(storage.getItem(localVocabularyStorageKey), null);
    await updateVocabulary(vocabulary => { vocabulary.words = []; }, storage, localLocks);
    const expected = readBackupTarget(storage);
    const lateClient = async () => {
        storage.setItem(previousLocalVocabularyStorageKey, JSON.stringify(original[vocabularyStorageKey]));
        storage.setItem(writingStorageKey, '{}');
        storage.setItem(progressStorageKey, '{"activeKey":null,"records":[]}');
        storage.setItem(childrenKey('local'), '[]');
        storage.setItem(activeChildKey('local'), 'first');
        storage.removeItem(reviewPrefix('local') + attempts[0].id);
    };
    await localLocks.request(previousLocalVocabularyStorageKey, { mode: 'exclusive' }, lateClient);
    const saved = exportLocalBackup(storage);
    assert.deepEqual(readBackupTarget(storage), expected);
    assert.deepEqual(saved.vocabulary, { ...v2, words: [] });
    assert.deepEqual(saved.writingRecords, original[writingStorageKey]);
    assert.deepEqual(saved.teachingProgress, original[progressStorageKey]);
    assert.equal(saved.activeChildId, 'second');
    assert.deepEqual(saved.attempts, attempts);
});

test('v1 replacement preserves the pre-existing family and refuses to hide its history under absent classes', async () => {
    const { storage, children, attempts } = familyRecords();
    const v1 = exportBackup(storage);
    v1.vocabulary.exams = [];
    await restoreBackup(v1, readBackupTarget(storage), storage);
    const saved = exportLocalBackup(storage);
    assert.deepEqual(saved.children, children);
    assert.deepEqual(saved.attempts, attempts);
    assert.equal(saved.activeChildId, 'second');
    assert.deepEqual(saved.vocabulary.exams, []);
    const before = readBackupTarget(storage);
    await assert.rejects(restoreBackup(exportBackup(mockStorage()), before, storage), /缺少本機批改紀錄所屬的班級/);
    assert.deepEqual(readBackupTarget(storage), before);
});

test('corrupt or duplicate legacy data fails closed, and a stale legacy selection resolves to the default child', async () => {
    const { storage, children, attempts } = familyRecords();
    const backup = exportLocalBackup(storage);
    storage.setItem(activeChildKey('local'), 'deleted');
    assert.equal(exportLocalBackup(storage).activeChildId, 'default');
    const invalid = structuredClone(backup);
    invalid.attempts.push(attempts[0]);
    assert.throws(() => parseBackup(JSON.stringify(invalid)), /重複的批改紀錄/);
    invalid.attempts.pop();
    invalid.children.push(children[0]);
    assert.throws(() => parseBackup(JSON.stringify(invalid)), /孩子清單有無效或重複/);
    invalid.children.pop();
    invalid.activeChildId = 'deleted';
    assert.throws(() => parseBackup(JSON.stringify(invalid)), /目前孩子無法對應/);
    storage.setItem(reviewPrefix('local') + 'broken', '{}');
    const before = readBackupTarget(storage);
    assert.throws(() => exportLocalBackup(storage), /識別資料有誤/);
    await assert.rejects(updateVocabulary(() => assert.fail(), storage, localLocks), /原有資料已保留/);
    assert.deepEqual(readBackupTarget(storage), before);
    storage.setItem(localVocabularyStorageKey, '{');
    assert.throws(() => exportLocalBackup(storage), /無法讀取已儲存/);
    await restoreBackup(backup, readBackupTarget(storage), storage);
    assert.deepEqual(exportLocalBackup(storage).attempts, attempts);
});

test('an intervening family write invalidates the restore preview and a quota failure preserves the active snapshot', async () => {
    const { storage } = familyRecords();
    const backup = exportLocalBackup(storage);
    const before = readBackupTarget(storage);
    await updateLocalWorkspace(workspace => { workspace.activeChildId = 'first'; }, storage, localLocks);
    await assert.rejects(restoreBackup(backup, before, storage), /本機資料已變更/);
    const current = readBackupTarget(storage);
    storage.setItem = key => {
        assert.equal(key, localVocabularyStorageKey);
        throw new Error('simulated quota limit');
    };
    await assert.rejects(restoreBackup(backup, current, storage), /原有資料已保留/);
    assert.deepEqual(readBackupTarget(storage), current);
    assert.equal(readActiveChild(storage, 'local'), 'first');
});

test('a queued local grade refuses a change to the selected child or its displayed exam', async () => {
    const { storage, original, attempts } = familyRecords();
    const exam = original[vocabularyStorageKey].exams[0];
    const grade = gradeExam(exam, [1], { id: 'queued-grade', at, childId: 'second' });
    const queueGrade = () => saveAttempt(storage, 'local', grade, { exam, locks: localLocks });

    const activeChanged = updateLocalWorkspace(workspace => { workspace.activeChildId = 'first'; }, storage, localLocks);
    const staleChildGrade = queueGrade();
    await activeChanged;
    await assert.rejects(staleChildGrade, /其他分頁已更新目前孩子/);
    assert.deepEqual(readAttempts(storage, 'local'), attempts);

    const backup = exportLocalBackup(storage);
    backup.activeChildId = 'second';
    backup.vocabulary.exams[0].seed = 'recovered-exam';
    // Queue the explicitly confirmed restore before the form's old exam is graded.
    const restoring = restoreBackup(backup, readBackupTarget(storage), storage);
    const staleExamGrade = queueGrade();
    await restoring;
    await assert.rejects(staleExamGrade, /其他分頁已修改或刪除這份考卷/);
    assert.deepEqual(readAttempts(storage, 'local'), attempts);

    const currentExam = exportLocalBackup(storage).vocabulary.exams[0];
    await saveAttempt(storage, 'local', grade, { exam: currentExam, locks: localLocks });
    assert.equal(readAttempts(storage, 'local').filter(attempt => attempt.id === grade.id).length, 1);
});
