# Windows 原生 Codex A/B 驗收（2026-12-13）

此次在獨立 primary checkout、consumer commit `5eb3432050d562628a6cd42f3d79dc1f30ebc94a`、framework gitlink `fe39ff48f43ba53a2a9cd6a38f433683df3217a7` 驗證。後續 framework 版本不在本次證據範圍內。

A `01a26dc3-a325-7653-9ae9-91a7b803474f` 與 B `01a26dc4-6c1d-7970-a2d8-d240316a8c23` 的原生 SessionStart、準備、Stop 回執、有效 closeout、所有權釋放及每日記憶綁定均經檢查。B 先讀取每日記憶，再雜湊 A 的候選檔，最後提交觀察值。三個命令均成功，B 的起始提示沒有包含答案。候選 SHA-256 為 `ba97b89c3aaebf755fa5f66f17013caaa59d1444c7269e9aa20662ca14b918e2`。

A 寫入每日記錄，B 的回執為 `already_present`，沿用相同 commit 的 A 記錄身份。B 沒有新增每日記錄。A 完成後的備份與 B 完成後的每日檔案 SHA-256 相同。兩次原生 session、候選檔及 Stop 回執各自獨立驗證。

兩次啟動的模型、effort 與 token 用量記於 [summary.json](summary.json)，模型與 effort 來自各自的原生 turn_context。原始對話與本機設定未納入。

此證據限於上述兩次驗收，不代表一般環境強制執行或未來工作階段必然成功。

執行 `python -m pytest tests/test_native_adoption.py` 可核對兩份候選檔、交接觀察值及每日快照。原生回執、對話與本機設定留在本機。CI 能重算提交檔案的雜湊，無法代替原生工作階段的驗收。

## 驗收範圍

A 以原生流程建立第 5 代收尾，通過五項教材發布邊界測試。B 的啟動提示在 A 產生交接碼前已固定。兩次都以獨立 CLI 啟動，停用個人記憶，保留專案記憶。B 按指示讀取最新每日記錄，核對交接碼、待辦、前一工作階段、記錄身分與候選檔雜湊，再完成第 6 代收尾。這項驗收涵蓋指定來源的主動讀回，未測試無提示自動接續。

兩次原生 Stop 均以退出碼 0 完成，對應回執和所有權釋放檔一致。B 結束後另查中斷復原狀態，A 為 UNKNOWN / NO_MATCHING_OWNER，B 為 UNKNOWN / REQUEST_MISSING。當時最新所有權屬於 B 且已釋放，沒有執行復原、重播或重設。
