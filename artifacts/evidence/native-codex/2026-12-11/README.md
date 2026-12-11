# 原生 Codex 收尾與跨工作階段記憶驗收

2026-12-11 在 Windows 以兩個全新的 Codex CLI 工作階段完成驗收。兩次都由 Codex 自己觸發 SessionStart 與 Stop。Owner 已選擇本工作目錄繼續工作，原目錄及原先的未提交檔案保留原位。

| 驗收項目 | 工作階段 A | 工作階段 B |
|---|---|---|
| 原生工作階段 | `01a26311-f388-73f0-b3f3-1f98712a539a` | `01a26313-3b74-7ef1-994d-f03494ff8350` |
| 身分與正式收尾 | SessionStart 1.1、候選已準備、原生 Stop、`VALID`、`RELEASED` 第 1 代 | SessionStart 1.1、候選已準備、原生 Stop、`VALID`、`RELEASED` 第 2 代 |
| 專案每日記憶 | `written`，交接標記與待辦已寫入 | `already_present`，沿用 A 的紀錄。B 有自己的正式收尾檔 |
| 原生證據 | [Stop 回執](A/receipt.json) · [釋放紀錄](A/release.json) | [Stop 回執](B/receipt.json) · [釋放紀錄](B/release.json) |

**B 的起始提示未提供答案。** 它先從專案當日記憶讀出 `CWP-83828C7CD2B0`、A 的身分、紀錄識別碼及待辦，再獨立計算候選檔 SHA-256，並比對 PLAN 的教材公開限制。A 的待辦是確認已釋放的候選檔雜湊，並確認教材來源取得授權後才可公開。[原生日誌觀察](B/cli-observations.json)記錄了讀取順序，[B 的讀回結果](blind-readback.json)保留實際答案。

兩次執行都使用 `codex exec` 的新工作階段，沒有 resume、fork、模型私有記憶或略過 hook 信任。已逐一比對候選檔、收尾文字、正式回執及完成標記的 SHA-256。每日記憶的識別碼也已依框架演算法重算。在本版框架，同一天的提交、測試摘要及下一步相同時，正式寫入器會保留既有每日紀錄。B 的獨立觀察保存在[正式收尾檔](B/canonical.json)及原生回執。

## 範圍和版本

- 已驗證的專案版本為 `84d4987f5f0320922e9adde1cec24a707fc1c7c9`，框架為 `cd489470abc0edfec4220027a7751d7de530b141`，本機 CLI 為 `0.174.0-alpha.17`。
- 本機工作分支為 `codex/governance-runtime-20261211`。工作目錄及框架來源見[驗收清單](manifest.json)。Codex 在此 Git worktree 沿用主工作目錄已信任的 hook。已用原生 app-server 的 `hooks/list` 和兩次執行結果核對。可參考 [Codex 的 hook 信任說明](https://learn.chatgpt.com/docs/hooks)。
- 本次評估 Windows 原生 Codex CLI 與專案記憶。沒有驗證其他 AI 用戶端、遠端 CI、正式部署或產品學習效果。沒有變更教材對外發布權限。

## 重查

從這個工作目錄執行以下指令。第一行讀取封存證據。第二行也會與本機保留的原始執行檔比對。兩者都不會啟動 hook 或寫入記憶。

```powershell
python -X utf8 -B artifacts/evidence/native-codex/2026-12-11/verify.py
python -X utf8 -B artifacts/evidence/native-codex/2026-12-11/verify.py --live
```

[最終測試收據](../../test-results/cwp-native-codex-ab-final-20261211.json)記錄 12 項通過，涵蓋 5 項教材守門測試、3 項摘要內容測試、1 項實際證據比對及 3 項反例。改動候選內容、原生觸發方式或盲讀條件的暫存副本都被拒絕。Stop 使用的[匯入測試報告](ingested-gate.json)來自當時的 8 項測試，含無效輸入、邊界與失敗路徑。證據回讀的 4 項測試是在兩個工作階段結束後才執行。

## 原工作目錄

新工作目錄的[記憶守門檢查](memory-guard.json)已執行，沒有阻擋項目。`missing_canonical_memory` 是保留的歷史警告。框架在兩份自動產生的記憶檔末尾保留空白行。驗收保留了寫入器的原始輸出。

原專案的前兩次嘗試分別遇到桌面程序環境與 Windows 沙箱 Git 擁有者問題。第三次在原目錄通過 5 項測試並寫出正式收尾檔。收尾摘要漏列實際檔名，框架因此只寫入稽核記憶。Stop 在退出前未能寫出預留回執。該處的 Stop 時限為 30 秒，獨立執行記憶守門檢查花了 153 秒；沒有證據可將中斷歸因於單一原因。原處的[框架診斷](original/observed-status.json)為 `EARLY_HOLD_UNKNOWN`，保留現場，沒有重播、修改所有權或補造回執。工作開始時已存在的 63 個變動檔案經 SHA-256 比對均未改變。

## 模型與用量

原生驗證依 `model_select_dispatch` 的保守預設歸為 T2。五次 CLI 啟動都要求 `gpt-6.1-terra`、medium，原生紀錄也觀察到相同模型及設定。[原目錄的嘗試](original/attempts.json)與[成功樣本清單](manifest.json)保留逐次數字。

| 範圍 | 輸入 tokens（含快取） | 其中快取輸入 | 輸出 tokens |
|---|---:|---:|---:|
| 成功的 A、B | 269,371 | 214,528 | 1,971 |
| 原目錄的三次嘗試 | 288,690 | 206,080 | 2,113 |
| 五次 CLI 合計 | 558,061 | 420,608 | 4,084 |

此表涵蓋這五次原生 CLI 呼叫，未估算費用或母對話用量。
