import { courseKey } from './characterLookup.mjs';
import { isExamType } from './examData.mjs';
import { isWritingHistory, progressStorageKey, readProgress, writingStorageKey } from './learningData.mjs';
import { makeBook, makeWord, readVocabulary, withLocalVocabularyLock, wordIdentity } from './vocabularyData.mjs';
import { decodeWorkspace, localVocabularyStorageKey, readLocalSection, readLocalWorkspaceTarget,
    vocabularyStorageKey } from './localWorkspace.mjs';
import { compareAttempts, defaultChildId, normalizeChildId, validateAttempt, validateChildren } from './reviewData.mjs';

const format = 'chinese-writing-practice-backup';
const version = 1;
export const backupSections = {
    vocabulary: vocabularyStorageKey,
    teachingProgress: progressStorageKey,
    writingRecords: writingStorageKey
};
const isId = value => typeof value === 'string' && value.trim().length > 0;
const isDate = value => typeof value === 'string' && Number.isFinite(Date.parse(value));
const integerIn = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
const unique = values => new Set(values).size === values.length;

function readBook(book) {
    if (!isId(book?.id)) throw new Error('詞庫缺少班級識別資料。');
    return makeBook(book);
}

function readWord(entry) {
    if (!Array.isArray(entry?.pronunciation) || !entry.pronunciation.every(item => typeof item === 'string') ||
        !Array.isArray(entry.blanks) || !unique(entry.blanks) || typeof entry.confirmed !== 'boolean') {
        throw new Error('詞語缺少注音、挖空位置或確認狀態。');
    }
    return makeWord({ ...entry, pronunciation: entry.pronunciation.join(' ') });
}

function readExam(exam, bookIds) {
    if (!isId(exam?.id) || !isDate(exam.createdAt) || !bookIds.has(exam.book?.id) ||
        !integerIn(exam.from, 1, 60) || !integerIn(exam.to, exam.from, 60) || !integerIn(exam.count, 1, 60) ||
        !isId(exam.seed) || exam.seed.length > 48 || !Array.isArray(exam.questions) || exam.questions.length !== exam.count) {
        throw new Error('考卷的班級、課次或題數有誤。');
    }
    const { examType } = exam;
    if (examType !== undefined && !isExamType(examType)) throw new Error('備份的考卷測驗類型有誤。');
    const questions = exam.questions.map(question => {
        if (!Array.isArray(question?.sources) || !question.sources.length || question.sources.some(source =>
            !isId(source?.id) || !integerIn(source.lesson, exam.from, exam.to))) {
            throw new Error('考卷缺少題目來源。');
        }
        const { word, pronunciation, blanks } = readWord({ ...question, lesson: question.sources[0].lesson, confirmed: true });
        const sources = question.sources.map(({ id, lesson }) => ({ id, lesson }));
        const { target } = question;
        if (target !== undefined && !['character', 'zhuyin'].includes(target)) throw new Error('備份的考卷題目類型有誤。');
        return { word, pronunciation, blanks, sources, ...(target !== undefined && { target }) };
    });
    return { id: exam.id, createdAt: exam.createdAt, book: readBook(exam.book), from: exam.from, to: exam.to,
        count: exam.count, seed: exam.seed, questions, ...(examType !== undefined && { examType }) };
}

function readBackupVocabulary(data) {
    if (![data?.books, data?.words, data?.exams].every(Array.isArray)) throw new Error('備份缺少班級、詞語或考卷清單。');
    const books = data.books.map(readBook);
    const bookIds = new Set(books.map(book => book.id));
    if (bookIds.size !== books.length || data.words.some(word => !isId(word?.id) || !bookIds.has(word.bookId))) {
        throw new Error('詞庫有重複班級或無法對應的詞語。');
    }
    const words = data.words.map(readWord);
    if (!unique(words.map(word => word.id)) || !unique(words.map(wordIdentity))) throw new Error('備份有重複的詞語。');
    const exams = data.exams.map(exam => readExam(exam, bookIds));
    if (!unique(exams.map(exam => exam.id))) throw new Error('備份有重複的考卷。');
    return { books, words, exams };
}

function readBackupProgress(data) {
    if (!Array.isArray(data?.records)) throw new Error('備份缺少教學進度清單。');
    const { records, activeKey } = readProgress(data);
    const keys = records.map(courseKey);
    if (records.length !== data.records.length || !unique(keys) || (keys.length ? !keys.includes(activeKey) : activeKey !== null)) {
        throw new Error('備份的教學進度有誤。');
    }
    return { activeKey, records: records.map(({ academicYear, publisher, grade, semester, sourceVersion, lesson }) =>
        ({ academicYear, publisher, grade, semester, sourceVersion, lesson, confirmed: true })) };
}

function readBackupWriting(data) {
    if (!data || typeof data !== 'object' || Array.isArray(data) || Object.entries(data).some(([char, history]) =>
        !isWritingHistory(char, history))) throw new Error('備份的習寫紀錄有誤。');
    return Object.fromEntries(Object.entries(data).map(([char, history]) =>
        [char, history.map(({ status, at }) => ({ status, at }))]));
}

function readBackupCore(data) {
    return { vocabulary: readBackupVocabulary(data.vocabulary),
        teachingProgress: readBackupProgress(data.teachingProgress), writingRecords: readBackupWriting(data.writingRecords) };
}

function readBackupFamily(data, { legacy = false } = {}) {
    const children = validateChildren(data.children);
    if (!Array.isArray(data.attempts)) throw new Error('備份缺少批改紀錄。');
    const attempts = data.attempts.map(validateAttempt).sort(compareAttempts);
    if (!unique(attempts.map(attempt => attempt.id))) throw new Error('備份有重複的批改紀錄。');
    const known = new Set([defaultChildId, ...children.map(child => child.id)]);
    for (const attempt of attempts) {
        const id = normalizeChildId(attempt.childId);
        if (known.has(id)) continue;
        if (!legacy) throw new Error('備份有無法對應孩子的批改紀錄。');
        // Earlier clients could cache or recover attempts without a profile.
        children.push({ id, name: `孩子 ${id.slice(0, 8)}` });
        known.add(id);
    }
    const selected = normalizeChildId(data.activeChildId);
    if (!legacy && (data.activeChildId !== selected || !known.has(selected))) {
        throw new Error('備份的目前孩子無法對應清單。');
    }
    return { children, activeChildId: known.has(selected) ? selected : defaultChildId, attempts };
}

// v1 remains the cloud wire format, including draft downloads.
export function validateBackup(data) {
    return validateBackupVersion(data, false);
}

function validateBackupVersion(data, allowLocal) {
    if (data?.format !== format || (data.version !== version && (!allowLocal || data.version !== 2)) ||
        !isDate(data.exportedAt)) throw new Error('請選擇由本站匯出的相容備份檔。');
    try {
        return { format, version: data.version, exportedAt: data.exportedAt, ...readBackupCore(data),
            ...(data.version === 2 && readBackupFamily(data)) };
    } catch (error) {
        if (error instanceof TypeError) throw new Error('備份含有格式不正確的欄位。', { cause: error });
        throw error;
    }
}

export function downloadBackupFile(backup, draft = false) {
    const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const date = new Date(backup.exportedAt).toISOString().slice(0, 10);
    link.href = url;
    link.download = `chinese-writing-practice_backup_${draft ? 'draft_' : ''}${date}.json`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function progressRecords(saved) {
    return saved === null ? readProgress(null) : Array.isArray(saved?.records)
        ? saved : { activeKey: courseKey(saved), records: [saved] };
}

export function exportBackup(storage = localStorage, { local = true } = {}) {
    const raw = (section, key) => local
        ? readLocalSection(storage, section, () => JSON.parse(storage.getItem(key)))
        : JSON.parse(storage.getItem(key));
    return validateBackup({ format, version, exportedAt: new Date().toISOString(), vocabulary: readVocabulary(storage, { local }),
        teachingProgress: progressRecords(raw('teachingProgress', progressStorageKey)),
        writingRecords: raw('writingRecords', writingStorageKey) ?? {} });
}

export function exportLocalBackup(storage = localStorage) {
    const workspace = readWorkspace(readBackupTarget(storage));
    return validateBackupVersion({ format, version: 2, exportedAt: new Date().toISOString(), ...workspace }, true);
}

export function parseBackup(text) {
    let data;
    try {
        data = JSON.parse(text);
    } catch {
        throw new Error('無法讀取這個 JSON 檔。請重新選擇備份檔。');
    }
    return validateBackupVersion(data, true);
}

export function backupCounts(backup) {
    return { books: backup.vocabulary.books.length, words: backup.vocabulary.words.length,
        exams: backup.vocabulary.exams.length, progress: backup.teachingProgress.records.length,
        writing: Object.values(backup.writingRecords).reduce((total, records) => total + records.length, 0),
        ...(backup.version === 2 && { children: backup.children.length, attempts: backup.attempts.length,
            mistakes: backup.attempts.reduce((total, attempt) => total + attempt.items.filter(item => item.wrong).length, 0) }) };
}

export function readBackupTarget(storage = localStorage) {
    return readLocalWorkspaceTarget(storage);
}

function readLegacyFamily(target) {
    const attempts = target.attempts.map(([id, raw]) => {
        const attempt = JSON.parse(raw);
        if (attempt?.id !== id) throw new Error('這筆錯題紀錄的識別資料有誤。');
        return attempt;
    });
    return readBackupFamily({ children: target.children === null ? [] : JSON.parse(target.children),
        activeChildId: target.activeChildId ?? defaultChildId, attempts }, { legacy: true });
}

function validateWorkspaceCore(data) {
    const validated = readBackupCore(data);
    // Keep saved exam contents stable during unrelated writes. Open exam and
    // share previews use the stored record to detect concurrent edits.
    const { books, words, exams } = data.vocabulary;
    return { ...validated, vocabulary: { books, words, exams } };
}

function readWorkspace(target) {
    if (target.snapshot !== null) {
        const data = decodeWorkspace(target.snapshot);
        return { ...validateWorkspaceCore(data), ...readBackupFamily(data) };
    }
    const data = {
        vocabulary: target.vocabulary === null ? { books: [], words: [], exams: [] } : JSON.parse(target.vocabulary),
        teachingProgress: progressRecords(JSON.parse(target.teachingProgress)),
        writingRecords: target.writingRecords === null ? {} : JSON.parse(target.writingRecords)
    };
    return { ...validateWorkspaceCore(data), ...readLegacyFamily(target) };
}

function saveWorkspace(commit, workspace, expected, storage, result) {
    const next = JSON.stringify(workspace);
    return commit(next, () => {
        if (JSON.stringify(readBackupTarget(storage)) !== JSON.stringify(expected)) {
            throw new Error('本機資料已變更。請重新載入或重新選檔再試。');
        }
        try {
            // LocalStorage's single setItem is atomic even when quota rejects it.
            storage.setItem(localVocabularyStorageKey, next);
        } catch (error) {
            throw new Error('無法儲存，原有資料已保留。請檢查瀏覽器儲存空間。', { cause: error });
        }
        return result;
    });
}

export async function updateLocalWorkspace(update, storage = localStorage, locks = globalThis.navigator?.locks) {
    return withLocalVocabularyLock(commit => {
        const before = readBackupTarget(storage);
        let workspace;
        try {
            workspace = readWorkspace(before);
        } catch (error) {
            throw new Error('無法讀取已儲存的本機資料，原有資料已保留。' + error.message, { cause: error });
        }
        const result = update(workspace);
        const next = { ...validateWorkspaceCore(workspace), ...readBackupFamily(workspace) };
        return saveWorkspace(commit, next, before, storage, result);
    }, locks, storage);
}

export async function restoreBackup(backup, expected, storage = localStorage, locks = globalThis.navigator?.locks) {
    const data = validateBackupVersion(backup, true);
    return withLocalVocabularyLock(commit => {
        const before = readBackupTarget(storage);
        if (JSON.stringify(before) !== JSON.stringify(expected)) {
            throw new Error('選擇備份後，本機資料已變更。請重新選檔再確認還原。');
        }
        const family = data.version === 2 ? readBackupFamily(data) : before.snapshot === null
            ? readLegacyFamily(before) : readBackupFamily(decodeWorkspace(before.snapshot));
        if (data.version === 1) {
            const books = new Set(data.vocabulary.books.map(book => book.id));
            if (family.attempts.some(attempt => !books.has(attempt.bookId))) {
                throw new Error('這份舊版備份缺少本機批改紀錄所屬的班級。請保留目前資料，並選擇包含這些班級的備份。');
            }
        }
        return saveWorkspace(commit, { ...readBackupCore(data), ...family }, before, storage);
    }, locks, storage);
}
