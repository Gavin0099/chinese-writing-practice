# Knowledge Base

## CANDIDATE / UNREVIEWED: 國字查詢失去習寫紀錄入口

- 版本整合移除了國字查詢的逐字習寫狀態欄位與查閱入口。備份仍包含原資料，還原後卻無法在查詢頁讀取或編輯。
- 修正提交 `d2687b9` 恢復入口並沿用既有本機及雲端儲存。失敗時回復已儲存的狀態，雲端 409 仍可下載未同步備份。
- 合成 v1 備份在 Chrome 和 iPhone 尺寸 WebKit 驗證舊紀錄、編輯、重開與錯誤回復。54 項 Node 測試通過。對應的紀錄見 [2026-11-15.md](2026-11-15.md)。

## CANDIDATE / UNREVIEWED: 首頁直接下載練習簿裁切

- 原因是 html2canvas 使用過窄的副本視窗，捕捉到較窄的版面。jsPDF 再固定使用 210 mm 寬，將該影像放大到 442.62 mm 高，超出 A4 底部。
- 修正提交 `75d5ae7` 以 A4 寬度擷取副本，再按 PDF 頁面的兩個維度等比縮放。
- Windows Chrome 的自訂文字、康軒課綱、單頁及多頁回歸見 [PDF 裁切工單](../work/tickets/pdf-download-crop.md)。

## CANDIDATE / UNREVIEWED: Windows clone 安裝 Git hooks

- GitHub checkout 的 `origin` 可能省略 `.git`，安裝器會把尚未登記的 URL 加入受追蹤的 identity 檔。Windows 的 `core.autocrlf` 也會將該檔轉為 CRLF，安裝器比對原始位元組時會重寫。
- 修正提交 `ce62d759600c5c94a91feee22dda01d61eb1c48a` 登記兩種 HTTPS URL，並將該檔固定為 LF。
- Windows 乾淨 clone 使用兩種 URL 安裝 hooks 後，治理檢查通過且工作樹乾淨。對應的 canonical 紀錄見 [2026-11-11.md](2026-11-11.md)。
## Preserve native handoff CWP-83828C7CD2B0 for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.
- Captured: 2026-12-11T03:08:11.049830+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Preserve native handoff CWP-83828C7CD2B0 for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.

## Verify that fresh session B recovered handoff CWP-83828C7CD2B0 from memory/2026-12-11.md for already released session 01a26311-f388-73f0-b3f3-1f98712a539a.
- Captured: 2026-12-11T03:09:46.470650+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Verify that fresh session B recovered handoff CWP-83828C7CD2B0 from memory/2026-12-11.md for already released session 01a26311-f388-73f0-b3f3-1f98712a539a.

## Preserve native handoff CWP-186A8C387F64 for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.
- Captured: 2026-12-12T16:36:44.564007+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Preserve native handoff CWP-186A8C387F64 for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.

## Verify that fresh session B recovered handoff CWP-186A8C387F64 from memory/2026-12-13.md for already released session 01a26b1c-b0c4-7420-9ff3-98a3781111a5.
- Captured: 2026-12-12T16:38:19.838707+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Verify that fresh session B recovered handoff CWP-186A8C387F64 from memory/2026-12-13.md for already released session 01a26b1c-b0c4-7420-9ff3-98a3781111a5.

## Preserve native handoff CWP-D48B54D6B22B for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.
- Captured: 2026-12-12T16:52:57.249379+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Preserve native handoff CWP-D48B54D6B22B for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.

## Verify that fresh session B recovered handoff CWP-D48B54D6B22B from memory/2026-12-13.md for already released session 01a26b2b-89b1-7bc0-8fda-ec3cb3240b5e.
- Captured: 2026-12-12T16:53:53.760690+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Verify that fresh session B recovered handoff CWP-D48B54D6B22B from memory/2026-12-13.md for already released session 01a26b2b-89b1-7bc0-8fda-ec3cb3240b5e.

## CANDIDATE / UNREVIEWED: Runtime smoke 覆寫現有工作階段指標

- Root cause: synthetic session_start 即使啟用 NO_LEDGER_WRITE，仍會在指定的 project root 寫入 `.current-session-id`，直接指向工作樹會覆寫 live 指標。
- Fix: 三個 runtime 事件在臨時專案執行，使用實際計畫、版本清單及原專案契約，避免寫入 live runtime。
- Fix commit: `4fcc8228ea322649b2b6c0b575be14e330e8c7f2`
- Test evidence: `artifacts/evidence/test-results/pr38-4fcc822-smoke.json`，exit_code=0；涵蓋成功與失敗時的 live runtime 保留。
- Daily record: `memory/2026-12-13.md`（memory_record，commit `4fcc8228ea322649b2b6c0b575be14e330e8c7f2`）。

## Preserve native handoff CWP-F3DD69B2C63A for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.
- Captured: 2026-12-13T04:58:22.156462+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Preserve native handoff CWP-F3DD69B2C63A for tests/test_curriculum_publication.py. The next session must verify the released candidate digest and confirm that curriculum source authorization is still required before publication.

## Verify that fresh session B recovered handoff CWP-F3DD69B2C63A from memory/2026-12-13.md for already released session 01a26dc3-a325-7653-9ae9-91a7b803474f.
- Captured: 2026-12-13T04:59:17.954673+00:00
- Approved by: governance-auto
- Risk: low
- Oversight: auto
- Summary: Verify that fresh session B recovered handoff CWP-F3DD69B2C63A from memory/2026-12-13.md for already released session 01a26dc3-a325-7653-9ae9-91a7b803474f.


## CANDIDATE / UNREVIEWED: 原生 Stop 已釋放但嚴格測試檢查未通過
- Root cause: 新副本沒有匯入本輪測試結果。原生回執仍可同時出現 exit_code 0、valid、RELEASED 和 hook_outcome.gate_blocked=true。只核對前三項會誤判。
- Fix: 在正式收尾前匯入含無效輸入、邊界與失敗路徑的測試證據，於後續工作階段使用 scripts/check_native_release.py 核對指定原生 ID、世代、綁定與實際 Gate 結果。保留已失敗的回執。
- Fix commit: cd8028d87ce8be7833c629372f83c402b934083d
- Test evidence: tests/test_native_adoption.py 的合成負例及 artifacts/evidence/native-codex/2026-12-13-nlc/summary.json，A 第 1 代拒絕，A 第 2 代與 B 復原後第 1 代通過。
- Daily record: memory/2026-12-13.md (memory_record, commit cd8028d87ce8be7833c629372f83c402b934083d)

## CANDIDATE / UNREVIEWED: 接續摘要與原生釋放狀態可能誤判通過
- Root cause: 摘要只比格式和自述旗標，沒有從指定 Git 物件重算 S2 或核對個別 Hook 信任。釋放檢查未比對候選與正式收尾內容。
- Fix: 由固定 Git 物件重算結果，逐份核對啟動與信任紀錄，檢查候選內容、框架、政策、身分、正式收尾與記憶回執。專案記憶傳遞另需在該副本確認。
- Fix commit: 5b9b146db08b0caa29502a98b5ae6bc8e6ab1a62
- Test evidence: artifacts/evidence/test-results/pr38-5b9b146-review.json，25 項通過，含不一致的雜湊、來源與信任負例。實際回執 8 份通過，A 第 1 代仍拒絕，見 artifacts/evidence/native-codex/2026-12-13-nlc/review.json。
- Daily record: memory/2026-12-13.md (memory_record, commit 5b9b146db08b0caa29502a98b5ae6bc8e6ab1a62)

## CANDIDATE / UNREVIEWED: 舊預覽和並行刪卷
- Root cause: 修改教材未使已產生的輸出失效，並行刪除可能各自使用過期快照。
- Fix: 修改後阻止舊預覽輸出，序列化並行修改並核對版本。
- Fix commit: 2f3c9d051b61a1e70ccbff9e6e3f081851343e94
- Test evidence: work/tickets/release-stabilization.md
- Daily record: memory/2026-12-13.md (memory_record, commit 2f3c9d051b61a1e70ccbff9e6e3f081851343e94)

## CANDIDATE / UNREVIEWED: 跨版本寫入及家庭資料還原
- Root cause: 舊分頁寫同一鍵時無法遵守新鎖，舊備份只涵蓋部分家庭資料。
- Fix: 獨立 v3 快照統一寫入，v2 完整家庭備份，v1 不取代孩子及批改。
- Fix commit: f5727d6c185378b0eee5d1184584c00df9de33d5
- Test evidence: artifacts/evidence/test-results/product39-f5727d6-chrome.json
- Daily record: memory/2026-12-13.md (memory_record, commit f5727d6c185378b0eee5d1184584c00df9de33d5)

## CANDIDATE / UNREVIEWED: 離線重送判斷
- Root cause: 只看 error 內的狀態可能忽略回應頂層的 HTTP 狀態。
- Fix: 將回應狀態帶入分類，區分暫時錯誤與衝突。
- Fix commit: b32baf7635b6f19805eddd7533d3833260a82db3
- Test evidence: tests/cloud-offline-retry.test.mjs，GitHub Actions 49095339493、49095339516
- Daily record: memory/2026-12-13.md (memory_record, commit b32baf7635b6f19805eddd7533d3833260a82db3)

## CANDIDATE / UNREVIEWED: 切課後沿用舊稿與批改提示
- Root cause: 切課未清除前一份草稿，還原缺原班級的舊批改時缺少可見提示。
- Fix: 換課重設草稿，同課重繪保留正確選取，匯入前後說明缺少關聯的批改，保留歷史。
- Fix commit: 6e562c4e67606dfb705955eebe0e8ad9437fce76
- Test evidence: artifacts/evidence/test-results/product39-6e562c4-chrome.json
- Daily record: memory/2026-12-13.md (memory_record, commit 6e562c4e67606dfb705955eebe0e8ad9437fce76)
