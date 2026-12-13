export const vocabularyStorageKey = 'write_practice_vocabulary_v1';
export const legacyLocalVocabularyStorageKey = vocabularyStorageKey;
export const previousLocalVocabularyStorageKey = 'write_practice_vocabulary_v2';
export const localVocabularyStorageKey = 'write_practice_local_workspace_v3';
export const progressStorageKey = 'write_practice_teaching_progress';
export const writingStorageKey = 'write_practice_writing_records';
export const localOwner = 'local';
export const reviewPrefix = owner => `write_practice_review_v1:${encodeURIComponent(owner)}:`;
export const childrenKey = owner => `write_practice_children_v1:${encodeURIComponent(owner)}`;
export const activeChildKey = owner => `write_practice_active_child_v1:${encodeURIComponent(owner)}`;

export const workspaceSections = ['vocabulary', 'teachingProgress', 'writingRecords', 'children', 'activeChildId', 'attempts'];

export function decodeWorkspace(raw) {
    try {
        const data = JSON.parse(raw);
        if (data && workspaceSections.every(section => Object.hasOwn(data, section) && data[section] !== null)) return data;
    } catch {
        // An existing but unreadable snapshot must never revive legacy data.
    }
    throw new Error('無法讀取已儲存的本機資料，請保留瀏覽器資料以便復原。');
}

export function readLegacyVocabularyRaw(storage) {
    return storage.getItem(previousLocalVocabularyStorageKey) ?? storage.getItem(legacyLocalVocabularyStorageKey);
}

export function readLegacyAttemptTarget(storage, owner) {
    const prefix = reviewPrefix(owner);
    const entries = [];
    for (let index = 0; index < storage.length; index++) {
        const key = storage.key(index);
        if (key?.startsWith(prefix)) entries.push([key.slice(prefix.length), storage.getItem(key)]);
    }
    return entries.sort(([a], [b]) => a.localeCompare(b));
}

export function readLocalWorkspaceTarget(storage) {
    const snapshot = storage.getItem(localVocabularyStorageKey);
    if (snapshot !== null) return { snapshot };
    return { snapshot, vocabulary: readLegacyVocabularyRaw(storage),
        teachingProgress: storage.getItem(progressStorageKey), writingRecords: storage.getItem(writingStorageKey),
        children: storage.getItem(childrenKey(localOwner)), activeChildId: storage.getItem(activeChildKey(localOwner)),
        attempts: readLegacyAttemptTarget(storage, localOwner) };
}

export function readLocalSection(storage, section, readLegacy) {
    const raw = storage.getItem(localVocabularyStorageKey);
    return raw === null ? readLegacy() : decodeWorkspace(raw)[section];
}
