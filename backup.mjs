import { backupCounts, downloadBackupFile, exportLocalBackup, parseBackup, readBackupTarget, restoreBackup } from './backupData.mjs';

const byId = id => document.getElementById(id);
const fileInput = byId('backupFile');
const restoreButton = byId('restoreBackup');
let pending = null;
const legacyWarning = '這是舊版備份。這次還原會保留本機的孩子清單、目前孩子、批改紀錄與錯題。';

function notice(id, message, error = false, warning = false) {
    const element = byId(id);
    element.textContent = message;
    element.toggleAttribute('data-error', error);
    element.toggleAttribute('data-warning', warning);
}

function describe(backup) {
    const { books, words, exams, progress, writing, children, attempts, mistakes } = backupCounts(backup);
    const bookIds = new Set(backup.vocabulary.books.map(book => book.id));
    const orphanCount = backup.attempts?.filter(item => !bookIds.has(item.bookId)).length ?? 0;
    const orphanNotice = orphanCount
        ? '其中有 ' + orphanCount + ' 筆批改找不到原班級。紀錄會保留，但無法在班級中顯示。請另存原始備份。' : '';
    const family = backup.version === 2 ? `、${children} 位自建孩子、${attempts} 筆批改紀錄、${mistakes} 題錯題` : '';
    return `${books} 個班級、${words} 個詞語、${exams} 份考卷、${progress} 筆教學進度、${writing} 筆習寫紀錄${family}。` + orphanNotice;
}

function existingRecords() {
    try {
        const current = exportLocalBackup();
        notice('currentSummary', `目前有 ${describe(current)}`);
        return Object.values(backupCounts(current)).some(count => count > 0);
    } catch {
        notice('currentSummary', '目前資料無法完整讀取。', true);
        return true;
    }
}

function resetPreview() {
    pending = null;
    restoreButton.hidden = true;
}

byId('downloadBackup').addEventListener('click', () => {
    try {
        downloadBackupFile(exportLocalBackup());
        notice('exportNotice', '備份檔已交給瀏覽器下載。');
    } catch (error) {
        notice('exportNotice', error instanceof SyntaxError ? '目前資料無法讀取，請保留瀏覽器資料。' : error.message, true);
    }
});

fileInput.addEventListener('change', async () => {
    resetPreview();
    const file = fileInput.files[0];
    if (!file) {
        notice('restoreNotice', '');
        return;
    }
    try {
        const backup = parseBackup(await file.text());
        if (fileInput.files[0] !== file) return;
        const target = readBackupTarget();
        const replaces = existingRecords();
        const scope = backup.version === 1 ? '詞庫、考卷、教學進度與逐字習寫紀錄' : '本機學習資料和目前孩子';
        const replaceWarning = replaces ? `還原會取代目前的${scope}。` : '';
        const warning = backup.version === 1 ? legacyWarning : '';
        pending = { backup, target, replaces, scope, warning };
        notice('restoreNotice', `檔案包含 ${describe(backup)}${replaceWarning}${warning}`, false, replaces || Boolean(warning));
        restoreButton.hidden = false;
    } catch (error) {
        if (fileInput.files[0] !== file) return;
        notice('restoreNotice', error.message, true);
        fileInput.value = '';
    }
});

restoreButton.addEventListener('click', async () => {
    if (!pending || restoreButton.disabled) return;
    if (pending.replaces && !window.confirm(`要用這份備份取代目前的${pending.scope}嗎？${pending.warning}`)) return;
    restoreButton.disabled = fileInput.disabled = true;
    try {
        await restoreBackup(pending.backup, pending.target);
        existingRecords();
        notice('restoreNotice', `還原完成。已還原${pending.scope}。${pending.warning}`);
    } catch (error) {
        notice('restoreNotice', error.message, true);
    } finally {
        restoreButton.disabled = fileInput.disabled = false;
    }
    fileInput.value = '';
    resetPreview();
});

existingRecords();
