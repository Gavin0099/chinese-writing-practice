# Windows 原生 Codex A/B 驗收（2026-12-13）

此次使用 Codex CLI 0.177.1，並停用 Codex 私有記憶。在獨立 primary checkout、consumer commit `c348a0586f2e1c88b1bedcb8572156b420195fb3`、framework gitlink `e63db109e926860b10e0ab52cade9ca23a2719dd` 驗證。後續 framework 版本不在本次證據範圍內。

A `01a26b1c-b0c4-7420-9ff3-98a3781111a5` 與 B `01a26b1d-c99e-7c01-affc-a209903c5c57` 的原生 SessionStart、準備、Stop 回執、有效 closeout、所有權釋放及每日記憶綁定均經檢查。B 先讀取每日記憶，再雜湊 A 的候選檔，最後提交觀察值；三個命令均成功，B 的起始提示沒有包含答案。候選 SHA-256：`e94226eef543db70dc42a80420c29a399bc8a4be16d40f2471cd83b948748971`。B 沿用 A 的同一筆每日記憶紀錄。canonical test gate 為 8 passed、0 failed、0 skipped。

初次 A 嘗試有 session ID 但未準備，未算作成功。兩次 recovery probe 均回報 `UNKNOWN/REQUEST_MISSING`；這與分別檢查到的 `RELEASED`、canonical closeout、receipt 和 completion 是不同狀態，不代表 recovery 成功。三次啟動的模型、effort 與 token 用量記於 [summary.json](summary.json)，模型與 effort 來自各自的原生 turn_context。原始對話與本機設定未納入。

此證據限於上述兩次驗收，不代表一般環境強制執行或未來工作階段必然成功。
