export const vocabularyStorageKey = 'write_practice_vocabulary_v1';
export const localVocabularyStorageKey = 'write_practice_vocabulary_v2';
export const legacyLocalVocabularyStorageKey = 'write_practice_vocabulary_v1';
const han = /^\p{Script=Han}{1,10}$/u;
const zhuyin = /^(?:˙[ㄅ-ㄙ]?[ㄧ-ㄩ]?[ㄚ-ㄦ]?|[ㄅ-ㄙ]?[ㄧ-ㄩ]?[ㄚ-ㄦ]?[ˊˇˋ˙]?)$/u;
const explicitFirstTone = /([ㄅ-ㄩ])[\u00af\u02c9\u0304\uffe3]$/u;

// Reads never migrate. Once v2 exists, even invalid v2 must not revive legacy data.
export function readLocalVocabularyRaw(storage = localStorage) {
    const raw = storage.getItem(localVocabularyStorageKey);
    return raw === null ? storage.getItem(legacyLocalVocabularyStorageKey) : raw;
}

export function readVocabulary(storage = localStorage, { local = true } = {}) {
    const raw = local ? readLocalVocabularyRaw(storage) : storage.getItem(vocabularyStorageKey);
    if (raw === null) return { books: [], words: [], exams: [] };
    let data;
    try {
        data = JSON.parse(raw);
    } catch {
        throw new Error('無法讀取已儲存的詞庫，請保留瀏覽器資料以便復原。');
    }
    if (![data?.books, data?.words, data?.exams].every(Array.isArray)) {
        throw new Error('無法讀取已儲存的詞庫，請保留瀏覽器資料以便復原。');
    }
    return data;
}

// Chrome can grant the next Web Lock before that renderer observes the last
// localStorage write. Keep a transient digest in the origin's LockManager, not
// in the vocabulary or backup. The marker holds no words, IDs or answers.
const markerPrefix = localVocabularyStorageKey + ':written:';
let releaseOwnMarker;

// Older tabs use the same v2 lock but do not check the last writer's digest.
// Refuse a visible mixed queue, both on entry and immediately before committing.
// A legacy client starting after the check is outside this protocol.
const writerTag = localVocabularyStorageKey + ':coordinated';
async function checkWaitingWriters(locks) {
    const { held, pending } = await locks.query();
    const clients = new Set(held.filter(lock => lock.name === writerTag).map(lock => lock.clientId).filter(Boolean));
    if ([...held, ...pending].some(lock => lock.name === localVocabularyStorageKey && !clients.has(lock.clientId))) {
        throw new Error('另一個分頁使用不同版本的詞庫。本次未寫入，請先關閉舊分頁，再重新載入並重試。');
    }
}

async function markerName(raw) {
    const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw));
    return markerPrefix + Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
}

async function waitForLocalWrite(storage, locks) {
    const deadline = performance.now() + 1000;
    while (true) {
        const { held } = await locks.query();
        const markers = held.filter(lock => lock.name.startsWith(markerPrefix));
        if (!markers.length) return;
        const raw = storage.getItem(localVocabularyStorageKey);
        if (raw !== null && markers.every(lock => lock.name === markers[0].name) &&
            await markerName(raw) === markers[0].name) return;
        // Give storage events a chance to arrive. A timeout never grants permission to write.
        if (performance.now() >= deadline) {
            throw new Error('另一分頁的詞庫變更尚未同步。本次未寫入，請重新載入後再試。');
        }
        await new Promise(resolve => setTimeout(resolve, 20));
    }
}

async function publishLocalWrite(locks, storage, next, write) {
    const marker = await markerName(next);
    await checkWaitingWriters(locks);
    // Acquire before changing storage. A failed write leaves the preceding
    // marker in place, including when a backup restore rolls back.
    return new Promise((resolve, reject) => {
        locks.request(marker, { mode: 'shared' }, () => {
            const result = write();
            releaseOwnMarker?.();
            const held = new Promise(release => {
                function changed(event) {
                    if (event.storageArea === storage && (event.key === null ||
                        (event.key === localVocabularyStorageKey && storage.getItem(event.key) !== next))) finish();
                }
                // A normal navigation still has a live document during pagehide.
                // Let document destruction release its Web Locks. Only a page
                // entering the back/forward cache needs an explicit release.
                function suspend(event) {
                    if (event.persisted) finish();
                }
                function finish() {
                    window.removeEventListener('storage', changed);
                    window.removeEventListener('pagehide', suspend);
                    releaseOwnMarker = undefined;
                    release();
                }
                releaseOwnMarker = finish;
                window.addEventListener('storage', changed);
                window.addEventListener('pagehide', suspend);
            });
            resolve(result);
            return held;
        }).catch(reject);
    });
}

// All local writers (including restore and review exams) share this origin lock.
// Never fall back to an unprotected whole-collection overwrite.
export async function withLocalVocabularyLock(operation, locks = globalThis.navigator?.locks, storage = globalThis.localStorage) {
    if (typeof locks?.request !== 'function') {
        throw new Error('此瀏覽器無法安全協調多分頁儲存（需要 Web Locks）。本次未寫入；請改用支援 Web Locks 的瀏覽器並以 HTTPS 或 localhost 開啟網站。');
    }
    // In-memory storage adapters have no other renderer or storage events.
    if (storage !== globalThis.localStorage || !globalThis.window) {
        return locks.request(localVocabularyStorageKey, { mode: 'exclusive' }, () => operation((_, write) => write()));
    }
    if (typeof locks.query !== 'function' || !globalThis.crypto?.subtle) {
        throw new Error('此瀏覽器無法確認其他分頁的詞庫版本。本次未寫入。');
    }
    return locks.request(writerTag, { mode: 'shared' }, async () => {
        await checkWaitingWriters(locks);
        return locks.request(localVocabularyStorageKey, { mode: 'exclusive' }, async () => {
            await waitForLocalWrite(storage, locks);
            return operation((next, write) => publishLocalWrite(locks, storage, next, write));
        });
    });
}

export async function updateVocabulary(update, storage = localStorage, locks = globalThis.navigator?.locks) {
    return withLocalVocabularyLock(commit => {
        const data = readVocabulary(storage);
        update(data);
        const next = JSON.stringify(data);
        return commit(next, () => {
            storage.setItem(localVocabularyStorageKey, next);
            return data;
        });
    }, locks, storage);
}

const integerIn = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;

export function makeBook({ id, name, publisher, year, grade, semester, edition, curriculumSourceVersion }) {
    const book = { id, name: name.trim(), publisher: publisher.trim(), year: Number(year), grade: Number(grade),
        semester: Number(semester), edition: edition.trim() };
    if (!book.name || book.name.length > 40 || !book.publisher || book.publisher.length > 24 || book.edition.length > 40 ||
        !integerIn(book.year, 1, 999) || !integerIn(book.grade, 1, 6) || !integerIn(book.semester, 1, 2)) {
        throw new Error('請填寫班級名稱、出版社、學年度、年級與學期。');
    }
    if (curriculumSourceVersion !== undefined) {
        if (typeof curriculumSourceVersion !== 'string' || !curriculumSourceVersion.trim()) {
            throw new Error('班級的教材版本識別有誤。');
        }
        book.curriculumSourceVersion = curriculumSourceVersion;
    }
    return book;
}

export function bookLabel(book, { compact = false } = {}) {
    const term = book.semester === 1 ? '上' : '下';
    if (compact) return `${book.name} · ${book.year} ${book.publisher} ${book.grade}${term}`;
    return `${book.name} · ${book.year} 學年度 ${book.publisher} ${book.grade} 年級${term}學期${book.edition ? ` · ${book.edition}` : ''}`;
}

export function makeWord({ id, bookId, lesson, word, pronunciation, blanks, confirmed }) {
    const text = word.trim();
    const characters = Array.from(text);
    if (!han.test(text)) throw new Error('詞語請輸入 1 至 10 個國字。');
    const lessonNumber = Number(lesson);
    if (!integerIn(lessonNumber, 1, 60)) throw new Error('請輸入 1 至 60 之間的課次。');
    const targets = [...new Set(blanks)].sort((a, b) => a - b);
    if (!targets.length || targets.some(position => !integerIn(position, 1, characters.length))) {
        throw new Error('請選擇至少一個挖空字，位置須在詞語內。');
    }

    const reading = pronunciation.trim();
    const syllables = reading ? reading.split(/\s+/u).map(syllable => syllable.replace(explicitFirstTone, '$1')) : [];
    if ((syllables.length || confirmed) && syllables.length !== characters.length) {
        throw new Error('每個國字需要一組注音，請用空格分開，例如 ㄑㄧㄥˊ ㄊㄧㄢ。');
    }
    if (syllables.some(syllable => !zhuyin.test(syllable) || !/[ㄅ-ㄩ]/u.test(syllable))) {
        throw new Error('每個國字的注音只能包含注音符號與聲調，請檢查是否多打了其他符號。');
    }
    return { id, bookId, lesson: lessonNumber, word: text,
        pronunciation: syllables.map(syllable => syllable.endsWith('˙') ? `˙${syllable.slice(0, -1)}` : syllable),
        blanks: targets, confirmed: Boolean(confirmed) };
}

export const wordIdentity = entry => JSON.stringify([entry.bookId, entry.lesson, entry.word]);

export function saveWord(data, entry) {
    if (!data.books.some(book => book.id === entry.bookId)) throw new Error('請重新選擇班級詞庫。');
    if (data.words.some(other => other.id !== entry.id && wordIdentity(other) === wordIdentity(entry))) {
        throw new Error('同一班級和課次已有這個詞語，請編輯原本的詞語。');
    }
    const index = data.words.findIndex(other => other.id === entry.id);
    if (index < 0) data.words.push(entry);
    else data.words[index] = entry;
}

export function previewBatch(text, bookId, lesson, words) {
    const seen = new Set(words.map(wordIdentity));
    return text.split(/\r?\n/u).flatMap((line, index) => {
        if (!line.trim()) return [];
        const columns = line.split('\t');
        const [word, pronunciation = '', positions = ''] = columns;
        try {
            if (columns.length > 3) throw new Error('每行最多三欄，請檢查 Tab 分隔。');
            const blanks = positions.trim() ? positions.trim().split(/[、,，\s]+/u).map(Number) : [1];
            const entry = makeWord({ bookId, lesson, word, pronunciation, blanks, confirmed: false });
            const identity = wordIdentity(entry);
            if (seen.has(identity)) throw new Error('這課已有相同詞語。');
            seen.add(identity);
            return [{ line: index + 1, word: entry.word, entry }];
        } catch (error) {
            return [{ line: index + 1, word: word.trim(), error: error.message }];
        }
    });
}
