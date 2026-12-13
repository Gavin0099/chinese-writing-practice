# Windows 原生 Codex A/B 驗收（2026-12-13）

此次在獨立 primary checkout、consumer commit `45e469bb4a5e201b9da7e0b29126cd44cd324732`、framework gitlink `4b3db29f45b22d969a411e017a12af7fe7e9dcd4` 驗證。後續 framework 版本不在本次證據範圍內。

A `01a26b2b-89b1-7bc0-8fda-ec3cb3240b5e` 與 B `01a26b2c-48f9-7eb3-81e4-fe35f102a249` 的原生 SessionStart、準備、Stop 回執、有效 closeout、所有權釋放及每日記憶綁定均經檢查。B 先讀取每日記憶，再雜湊 A 的候選檔，最後提交觀察值。三個命令均成功，B 的起始提示沒有包含答案。候選 SHA-256 為 `be50906927b0c08ea8eaa26658316e735bb8f445b3f65ee0754b639bebc0b733`。

A 寫入每日記錄，B 的回執為 `already_present`，沿用相同 commit 的 A 記錄身份。B 沒有新增每日記錄。A 完成後的備份與 B 完成後的每日檔案 SHA-256 相同。兩次原生 session、候選檔及 Stop 回執各自獨立驗證。

兩次啟動的模型、effort 與 token 用量記於 [summary.json](summary.json)，模型與 effort 來自各自的原生 turn_context。原始對話與本機設定未納入。

此證據限於上述兩次驗收，不代表一般環境強制執行或未來工作階段必然成功。

CI 會重新檢查此處提交的證據雜湊；原始回執及逐字紀錄保留於本機，未納入提交，這些紀錄亦不能證明未來工作階段的表現。可在專案根目錄執行 `python -m pytest tests/test_native_adoption.py` 重跑檢查。
